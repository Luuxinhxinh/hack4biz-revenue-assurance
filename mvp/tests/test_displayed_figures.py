"""Figures shown to the shop: money received, payout date, amount to approve, fee-schedule rule, evidence."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.engine.calendar import explain_payout_date  # noqa: E402
from app.engine.classifier import classify_order  # noqa: E402
from app.engine.contracts import compute_processing_fee  # noqa: E402
from app.engine.evidence import build_source_records  # noqa: E402
from app.engine.matcher import build_matched_evidence  # noqa: E402
from app.engine.reconciler import ReconciliationEngine  # noqa: E402

DEMO = {
    "ORD-00047": ("COD_NOT_REMITTED", 418_460, 418_460, "2026-09-14"),
    "ORD-00373": ("DUPLICATE_CAPTURE", -922_807, 931_000, "2026-09-15"),
    "ORD-02186": ("IN_TRANSIT", 0, 0, "2026-12-02"),
    "ORD-01801": ("CANCEL_NOT_REFUNDED", -898_048, 1_024_000, None),
}


@pytest.fixture(scope="module")
def engine() -> ReconciliationEngine:
    return ReconciliationEngine()


def _by_code(engine, code):
    rows = [r for r in engine.results if r["root_cause_code"] == code]
    assert rows
    return rows


@pytest.mark.parametrize("order_id", DEMO)
def test_demo_cases_keep_their_finding_and_show_what_the_customer_gets_back(engine, order_id):
    code, exposure, action, date = DEMO[order_id]
    f = engine.results_by_order[order_id]
    assert (f["root_cause_code"], f["open_exposure_vnd"], f["action_amount_vnd"]) == (code, exposure, action)
    if date:
        assert f["expected_payout_date"] == date


def test_refund_amount_is_what_the_customer_paid_not_what_the_shop_kept_after_fees(engine):
    pays = engine.matched["payments_for_order"]
    for f in _by_code(engine, "CANCEL_NOT_REFUNDED"):
        assert f["action_amount_vnd"] == sum(p["amount_vnd"] for p in pays[f["order_id"]] if p["status"] == "success")
        assert f["action_amount_vnd"] >= -f["open_exposure_vnd"] > 0
    for f in _by_code(engine, "DUPLICATE_CAPTURE"):
        captures = sorted(p["amount_vnd"] for p in pays[f["order_id"]] if p["status"] == "success")
        assert f["action_amount_vnd"] == sum(captures[1:])
        assert f["requires_dual_approval"] is True


# --- money received ---------------------------------------------------------


def test_a_transfer_that_reached_the_bank_counts_as_received(engine):
    for f in _by_code(engine, "TRANSFER_UNMATCHED"):
        bank = engine.matched["transfer_matches"][f["order_id"]]["bank_row"]
        assert f["actual_settled_vnd"] == bank["amount_vnd"] > 0


def test_a_chargeback_and_a_till_shortage_reduce_what_was_received(engine):
    for f in _by_code(engine, "CHARGEBACK"):
        assert f["actual_settled_vnd"] == f["settlement_summary"]["net_settled_vnd"] - f["open_exposure_vnd"]
    for f in _by_code(engine, "CASH_DRAWER_SHORT"):
        assert f["actual_settled_vnd"] == f["ar_subledger"]["cash_booked_vnd"] - f["open_exposure_vnd"]


def test_till_shortage_text_matches_how_it_is_assigned(engine):
    for f in _by_code(engine, "CASH_DRAWER_SHORT"):
        assert "largest" not in f["reason_detail"]
        assert "only cash order" in f["reason_detail"]


# --- payout date (Appendix A: no date without a successful capture) ----------


def test_no_contract_date_without_a_successful_capture_or_confirmed_cod(engine):
    checked = 0
    for f in engine.results:
        pays = engine.matched["payments_for_order"].get(f["order_id"], [])
        confirmed = any(p["status"] in ("success", "collected_by_carrier") for p in pays) or (
            any(c["delivered_at"] for c in engine.matched["cod_by_order"].get(f["order_id"], []))
        )
        if confirmed:
            assert f["indicative_payout_date"] is None
        else:
            checked += 1
            assert f["expected_payout_date"] is None, f["order_id"]
    assert checked >= 64  # 63 unconfirmed payments plus one COD parcel not delivered yet


def test_a_held_payment_is_still_followed_up_against_an_internal_date(engine):
    for f in _by_code(engine, "PROVIDER_HOLD"):
        assert f["indicative_payout_date"] and f["grace_deadline_date"]
        assert f["days_overdue"] > 0


def test_ageing_still_covers_every_open_difference(engine):
    for m in engine.list_merchants():
        s = engine.get_merchant_overview(m["merchant_id"])["summary"]
        assert sum(s["ageing_vnd"].values()) == s["positive_exposure_at_risk_vnd"] + s["excess_customer_money_vnd"]


# --- how the date was worked out ---------------------------------------------


def test_the_two_required_cod_cases_explain_holiday_and_weekend(engine):
    basis = engine.results_by_order["ORD-00047"]["payout_date_basis"]
    assert basis == {
        "start_event": "ORDER_PLACED", "start_at": "2026-09-02T11:05:28+07:00", "cutoff_hour": basis["cutoff_hour"],
        "shift_reason": "HOLIDAY", "base_date": "2026-09-03", "sla_business_days": 7,
        "payout_date": "2026-09-14", "grace_business_days": 1, "grace_deadline_date": "2026-09-15",
    }
    basis = engine.results_by_order["ORD-02186"]["payout_date_basis"]
    assert (basis["shift_reason"], basis["base_date"], basis["payout_date"]) == ("WEEKEND", "2026-11-23", "2026-12-02")
    assert engine.results_by_order["ORD-00373"]["payout_date_basis"]["start_event"] == "PAYMENT_COMPLETED"


@pytest.mark.parametrize(
    ("at", "reason", "base"),
    [
        ("2026-09-07T10:00:00+07:00", None, "2026-09-07"),
        ("2026-09-07T18:00:00+07:00", "AFTER_CUTOFF", "2026-09-08"),
        ("2026-09-05T10:00:00+07:00", "WEEKEND", "2026-09-07"),
        ("2026-09-02T10:00:00+07:00", "HOLIDAY", "2026-09-03"),
    ],
)
def test_date_explanation_for_each_kind_of_start_day(at, reason, base):
    got = explain_payout_date(at, 17, 1)
    assert (got["shift_reason"], got["base_date"]) == (reason, base)


def test_explained_date_always_equals_the_date_used(engine):
    for f in engine.results:
        basis = f["payout_date_basis"]
        used = f["expected_payout_date"] or f["indicative_payout_date"]
        assert (basis or {}).get("payout_date") == used
        if basis:
            assert basis["grace_deadline_date"] == f["grace_deadline_date"]


# --- stale fee schedule comes from the contracts, not from a provider name ----


def test_stale_fee_schedule_follows_the_contract_history_not_the_provider_name(engine):
    order_id = "ORD-01247"
    tables = copy.deepcopy(engine.tables)
    for name in ("payments", "merchant_provider_contracts", "settlement_lines", "settlements"):
        for row in tables[name]:
            if row.get("provider_code") == "MOMO":
                row["provider_code"] = "WALLET_X"
    from app.engine.contracts import build_contract_index

    order = next(o for o in tables["sales_orders"] if o["order_id"] == order_id)
    renamed = classify_order(
        order, build_matched_evidence(tables), build_contract_index(tables["merchant_provider_contracts"]),
        engine.root_causes_by_code,
    )
    assert renamed["root_cause_code"] == "STALE_FEE_SCHEDULE"
    assert "WALLET_X" in renamed["reason_detail"]


def test_stale_fee_orders_are_the_ones_booked_at_the_previous_contract_fee(engine):
    rows = _by_code(engine, "STALE_FEE_SCHEDULE")
    assert len(rows) == 15
    for f in rows:
        contracts = engine.contract_idx[(f["merchant_id"], f["provider_code"], f["method_code"])]
        current = next(c for c in contracts if c["contract_id"] == f["audit_ids"]["contract_id"])
        older = [c for c in contracts if (c["effective_to"] or "9999") < current["effective_from"]]
        previous = max(older, key=lambda c: c["effective_from"])
        assert f["ar_subledger"]["fee_booked_vnd"] == compute_processing_fee(f["customer_payable_vnd"], previous)


# --- row order must not matter -------------------------------------------------


def test_result_does_not_depend_on_the_order_of_payment_rows(engine):
    tables = copy.deepcopy(engine.tables)
    tables["payments"].reverse()
    matched = build_matched_evidence(tables)
    for f in _by_code(engine, "DUPLICATE_CAPTURE"):
        again = classify_order(
            matched["orders_by_id"][f["order_id"]], matched, engine.contract_idx, engine.root_causes_by_code
        )
        for key in ("expected_payout_date", "contractual_net_vnd", "open_exposure_vnd", "action_amount_vnd"):
            assert again[key] == f[key], (f["order_id"], key)


# --- source records -------------------------------------------------------------


def test_cod_case_records_show_collection_and_missing_remittance(engine):
    rows = build_source_records(engine, "ORD-00047")
    shipment = next(r for r in rows if r["kind"] == "SHIPMENT")
    assert shipment["record_id"] == "SHP-000003"
    assert shipment["amount_vnd"] == 436_000
    assert shipment["status"] == "pending"
    assert shipment["dates"]["delivered_at"].startswith("2026-09-03")
    assert shipment["dates"]["remitted_at"] is None
    assert not [r for r in rows if r["kind"] in ("PAYOUT", "BANK_LINE")]


def test_duplicate_case_records_show_both_captures_and_no_refund(engine):
    rows = build_source_records(engine, "ORD-00373")
    captures = [r for r in rows if r["kind"] == "PAYMENT"]
    assert [c["amount_vnd"] for c in captures] == [931_000, 931_000]
    assert len({c["dates"]["completed_at"] for c in captures}) == 2
    assert not [r for r in rows if r["kind"] == "REFUND"]


def test_records_cover_every_id_and_never_carry_buyer_details(engine):
    hidden = {"payer_name", "customer_name", "ship_address", "customer_phone_masked", "counterparty", "description"}
    for f in engine.results[::7]:
        rows = build_source_records(engine, f["order_id"])
        listed = {r["record_id"] for r in rows}
        wanted = {
            i for key, v in f["audit_ids"].items() if key != "settlement_ids"
            for i in (v if isinstance(v, list) else [v]) if i
        }
        assert wanted <= listed, f["order_id"]
        assert not [k for r in rows for k in r if k in hidden]


# --- wording of the payout date ----------------------------------------------------


def test_payout_text_explains_the_required_cases(engine):
    from app.engine.labels import payout_text_vi

    text = payout_text_vi(engine.results_by_order["ORD-00047"])
    for part in ("02/09/2026", "ngày nghỉ lễ", "03/09/2026", "7 ngày làm việc", "14/09/2026", "15/09/2026"):
        assert part in text, part
    text = payout_text_vi(engine.results_by_order["ORD-02186"])
    for part in ("21/11/2026", "cuối tuần", "23/11/2026", "02/12/2026", "03/12/2026"):
        assert part in text, part


def test_text_never_promises_a_date_that_does_not_apply(engine):
    from app.agent.llm_service import _fallback_explain
    from app.engine.labels import payout_text_vi

    for f in engine.results:
        text = payout_text_vi(f)
        if f["expected_payout_date"] is None:
            assert "Ngày tiền về theo hợp đồng" not in text, f["order_id"]
            assert "Dự kiến về" not in _fallback_explain(f, "vi")
        assert "chưa có." not in text and "None" not in text


def test_order_detail_sends_records_and_date_text(engine, tmp_path):
    from fastapi.testclient import TestClient

    from app.main import create_app

    client = TestClient(create_app(state_db_path=tmp_path / "s.sqlite", engine=engine))
    body = {"merchant_id": "MCH-018", "role": "owner", "display_name": "Lan"}
    headers = {"Authorization": f"Bearer {client.post('/api/session', json=body).json()['token']}"}
    detail = client.get("/api/merchants/MCH-018/orders/ORD-00047", headers=headers).json()
    assert "ngày nghỉ lễ" in detail["payout_text"]
    assert {r["kind"] for r in detail["source_records"]} >= {"ORDER", "CONTRACT", "PAYMENT", "SHIPMENT", "JOURNAL"}


def test_bank_credit_is_marked_shared_only_when_it_pays_other_orders_too(engine):
    from app.engine.evidence import build_source_records

    def bank(order_id):
        return next(r for r in build_source_records(engine, order_id) if r["kind"] == "BANK_LINE")

    # BNK-000512 is exactly the two captures of ORD-00373 less fees.
    assert bank("ORD-00373")["covers_many_orders"] is False
    shared = [
        r for o in engine.results_by_order for r in build_source_records(engine, o)
        if r["kind"] == "BANK_LINE" and r["covers_many_orders"]
    ]
    assert shared


def test_money_the_shop_is_owed_adds_up_for_every_shop_and_channel(engine):
    """Owed = received + on its way + not fully received - customers' money still held."""
    for m in engine.list_merchants():
        ov = engine.get_merchant_overview(m["merchant_id"])
        s = ov["summary"]
        assert s["entitled_vnd"] == (
            s["total_settled_vnd"] + s["in_transit_vnd"] + s["positive_exposure_at_risk_vnd"] - s["excess_customer_money_vnd"]
        )
        for key, total in (
            ("entitled_vnd", s["entitled_vnd"]),
            ("at_risk_vnd", s["positive_exposure_at_risk_vnd"]),
            ("customer_money_vnd", s["excess_customer_money_vnd"]),
        ):
            assert sum(c[key] for c in ov["channels"]) == total


def test_cancelled_order_does_not_count_as_money_the_shop_is_owed(engine):
    ov = engine.get_merchant_overview("MCH-034")
    # Contract net of all orders is 22.855.644, of which 898.048 belongs to the cancelled ORD-01801.
    assert ov["summary"]["entitled_vnd"] == 22_855_644 - 898_048
    tiktok = next(c for c in ov["channels"] if c["channel_code"] == "TIKTOK")
    assert tiktok["customer_money_vnd"] == 898_048


def test_advertising_offsets_show_only_in_the_month_they_were_taken(engine):
    whole = engine.get_merchant_non_sales("MCH-011")["period_adjustments"]
    assert all(a["settlement_date"] for a in whole)
    by_month = [
        a["line_id"]
        for start, end in (("2026-09-01", "2026-09-30"), ("2026-10-01", "2026-10-31"), ("2026-11-01", "2026-12-31"))
        for a in engine.get_merchant_non_sales("MCH-011", start_date=start, end_date=end)["period_adjustments"]
    ]
    assert sorted(by_month) == sorted(a["line_id"] for a in whole)
