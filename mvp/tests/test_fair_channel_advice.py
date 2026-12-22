"""Providers are judged on their own faults, the ranking is comparable, and verified revenue is really verified."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.engine.channel_advisor import (  # noqa: E402
    PROVIDER_FAULT_CODES,
    SETUP_FAULT_CODES,
    analyze_merchant_channels,
)
from app.engine.reconciler import ReconciliationEngine  # noqa: E402
from app.main import create_app  # noqa: E402

ACTIONS = {"KEEP", "CHANGE_PROVIDER", "ADD", "DROP"}  # the four choices in section 6.2


@pytest.fixture(scope="module")
def engine() -> ReconciliationEngine:
    return ReconciliationEngine()


@pytest.fixture(scope="module")
def reports(engine):
    return {m["merchant_id"]: analyze_merchant_channels(engine, m["merchant_id"]) for m in engine.list_merchants()}


def _pairs(report):
    by_key = {(m["channel_code"], m["provider_code"], m["method_code"]): m for m in report["channel_metrics"]}
    for r in report["recommendations"]:
        key = (r["channel_code"], r["provider_code"], r["method_code"])
        if key in by_key:
            yield by_key[key], r


# --- who is to blame -----------------------------------------------------------


def test_only_faults_of_the_provider_or_payment_setup_can_trigger_a_change(reports):
    changes = 0
    for mid, rep in reports.items():
        for m, r in _pairs(rep):
            if r["action"] not in ("CHANGE_PROVIDER", "DROP"):
                continue
            changes += 1
            codes = PROVIDER_FAULT_CODES | (SETUP_FAULT_CODES if m["method_code"] in ("VIETQR", "TRANSFER") else set())
            if m["method_code"] == "CASH":
                codes = {"CASH_DRAWER_SHORT"}
            faults = sum(n for c, n in m["root_cause_counts"].items() if c in codes)
            assert faults >= 2, (mid, r)
            assert faults / m["orders"] >= 0.2 or m["root_cause_counts"].get("COD_NOT_REMITTED", 0) >= 2, (mid, r)
    assert changes > 0


def test_bookkeeping_errors_of_the_shop_are_not_blamed_on_the_provider(reports):
    m, r = next(p for p in _pairs(reports["MCH-018"]) if p[0]["provider_code"] == "ONEPAY" and p[0]["channel_code"] == "WEB")
    assert (m["provider_fault_orders"], m["exception_orders"], m["orders"]) == (2, 3, 8)
    assert r["action"] == "CHANGE_PROVIDER"
    assert "2/8" in r["rationale"] and "3/8" not in r["rationale"]
    m, r = next(p for p in _pairs(reports["MCH-011"]) if p[0]["provider_code"] == "MOMO")
    assert m["provider_fault_orders"] == 0
    assert r["action"] == "KEEP"
    ranked = next(x for x in reports["MCH-011"]["ranked_options"] if x["provider_code"] == "MOMO")
    assert ranked["error_rate_pct"] == 0


# --- the advice is one of the four allowed choices and says what to do next ------


def test_actions_are_the_four_choices_of_the_case(reports):
    for rep in reports.values():
        assert {r["action"] for r in rep["recommendations"]} <= ACTIONS
        for m, r in _pairs(rep):
            assert r["needs_more_data"] is (m["orders"] < 5 and m["channel_code"] not in {"SHOPEE", "TIKTOK", "LAZADA", "GRAB", "SFOOD"})


def test_a_change_says_what_to_change_to_and_on_which_condition(reports):
    for mid, rep in reports.items():
        for _, r in _pairs(rep):
            if r["action"] == "CHANGE_PROVIDER":
                assert r["next_step"], (mid, r)
                assert "VPBank" in r["next_step"] or "hãng" in r["next_step"]
    _, r = next(p for p in _pairs(reports["MCH-018"]) if p[1]["action"] == "CHANGE_PROVIDER")
    for part in ("2,08%", "2,5 ngày", "EcomPay", "MOMO"):
        assert part in r["next_step"], part


def test_the_headline_names_the_provider_to_change(reports):
    text = reports["MCH-018"]["headline"]["text"]
    assert "ONEPAY" in text and "COD" in text


# --- ranking -----------------------------------------------------------------------


def test_ranking_compares_like_with_like_and_leaves_cash_and_thin_data_unranked(reports):
    for mid, rep in reports.items():
        groups: dict[str, list] = {}
        for o in rep["ranked_options"]:
            groups.setdefault(o["group"], []).append(o)
        assert set(groups) <= {"COUNTER", "ONLINE", "MARKETPLACE"}
        for name, options in groups.items():
            ranked = [o for o in options if o["rank"] is not None]
            scores = [o["total_score"] for o in ranked]
            assert [o["rank"] for o in ranked] == [scores.index(s) + 1 for s in scores], (mid, name)
            assert [o["total_score"] for o in ranked] == sorted((o["total_score"] for o in ranked), reverse=True)
            for o in options:
                if o["method_code"] == "CASH" or o["orders"] < 5 or not o["speed_sample_orders"]:
                    assert o["rank"] is None and o["not_ranked_reason"], (mid, o)
                else:
                    assert o["not_ranked_reason"] is None


def test_vpbank_is_never_ranked_without_a_tariff(reports):
    for rep in reports.values():
        assert not [o for o in rep["ranked_options"] if "VPB" in o["provider_code"].upper()]
        assert all(a["vpbank_fee_pct"] is None for a in rep["vpbank_alternatives"])


# --- verified revenue for the bank ---------------------------------------------------


def test_verified_revenue_leaves_out_what_a_bank_would_not_accept(engine):
    for m in engine.list_merchants():
        mid = m["merchant_id"]
        v = engine.get_verified_revenue(mid)
        rows = {r["order_id"]: r for r in engine.results_by_merchant[mid]}
        assert v["verified_gmv_vnd"] + sum(v["excluded"].values()) == v["gross_gmv_vnd"] == sum(r["gmv_vnd"] for r in rows.values())
        for order_id in v["verified_order_ids"]:
            r = rows[order_id]
            assert r["fulfillment_status"] == "delivered"
            assert r["actual_settled_vnd"] > 0
            assert r["root_cause_code"] not in {"CHARGEBACK", "IN_TRANSIT", "PARTIAL_PAYMENT", "TRANSFER_UNMATCHED", "ORDER_MAPPING_ERROR"}


def test_customer_money_held_is_not_part_of_verified_receipts(engine):
    v = engine.get_verified_revenue("MCH-011")
    rows = {r["order_id"]: r for r in engine.results_by_merchant["MCH-011"]}
    assert "ORD-00373" in v["verified_order_ids"]  # the sale is real, the second charge is not revenue
    held = 922_807
    assert v["verified_received_vnd"] == sum(rows[o]["actual_settled_vnd"] for o in v["verified_order_ids"]) - held


def test_financing_view_shares_the_verified_figures_and_says_what_was_left_out(engine, tmp_path):
    client = TestClient(create_app(state_db_path=tmp_path / "s.sqlite", engine=engine))
    body = {"merchant_id": "MCH-034", "role": "owner", "display_name": "Lan"}
    headers = {"Authorization": f"Bearer {client.post('/api/session', json=body).json()['token']}"}
    client.post("/api/merchants/MCH-034/consent", json={}, headers=headers)
    metrics = client.get("/api/merchants/MCH-034/financing-readiness", headers=headers).json()["verified_revenue_metrics"]
    v = engine.get_verified_revenue("MCH-034")
    assert metrics["gross_gmv_vnd"] == 23_988_000
    assert metrics["verified_gmv_vnd"] == v["verified_gmv_vnd"] < 23_988_000 - 1_024_000 + 1
    assert metrics["verified_settled_vnd"] == v["verified_received_vnd"]
    assert metrics["excluded_from_verified_vnd"] == v["excluded"]
    assert metrics["excluded_from_verified_vnd"]["cancelled_or_returned"] == 1_024_000
    assert "verified_order_ids" not in metrics


def test_channels_with_the_same_score_share_the_same_rank(reports):
    ties = 0
    for merchant_id, report in reports.items():
        ranked = [o for o in report["ranked_options"] if o["rank"]]
        by_group: dict[str, dict[float, set[int]]] = {}
        for o in ranked:
            by_group.setdefault(o["group"], {}).setdefault(o["total_score"], set()).add(o["rank"])
        for scores in by_group.values():
            assert all(len(ranks) == 1 for ranks in scores.values()), (merchant_id, scores)
        ties += len(ranked) - sum(len(s) for s in by_group.values())
    assert ties > 0  # the data does contain ties, so the rule is really exercised
