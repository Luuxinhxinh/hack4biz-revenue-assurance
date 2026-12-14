"""Behavioral integration tests through ReconciliationEngine public seams (TDD)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND_DIR))

from app.engine.reconciler import ReconciliationEngine  # noqa: E402


@pytest.fixture(scope="module")
def engine() -> ReconciliationEngine:
    return ReconciliationEngine()


def test_overdue_cod_order_returns_net_claim_after_carrier_fee(engine: ReconciliationEngine):
    finding = engine.get_order_finding("MCH-018", "ORD-00047")
    assert finding is not None
    assert finding["root_cause_code"] == "COD_NOT_REMITTED"
    assert finding["is_exception"] is True
    assert finding["contractual_net_vnd"] == 418460
    assert finding["expected_payout_date"] == "2026-09-14"
    assert finding["open_exposure_vnd"] == 418460
    assert finding["default_owner"] == "carrier_ops"
    assert finding["requires_dual_approval"] is False


def test_get_order_finding_enforces_merchant_tenant_isolation(engine: ReconciliationEngine):
    # ORD-00373 belongs to MCH-011; querying through MCH-018's seam must return None
    assert engine.get_order_finding("MCH-018", "ORD-00373") is None


def test_customer_money_duplicate_capture_ranks_first_and_requires_l2_book_approval(engine: ReconciliationEngine):
    exceptions = engine.list_merchant_orders("MCH-011", only_exceptions=True)
    assert len(exceptions) > 0
    assert exceptions[0]["priority_tier"] == "P0"

    f373 = engine.get_order_finding("MCH-011", "ORD-00373")
    assert f373 is not None
    assert f373["root_cause_code"] == "DUPLICATE_CAPTURE"
    assert f373["priority_tier"] == "P0"
    assert f373["contractual_net_vnd"] == 922807
    assert f373["open_exposure_vnd"] == -922807
    assert f373["requires_dual_approval"] is True  # modifies GL/3387 even though < 1M VND


def test_within_grace_cod_order_is_in_transit_with_zero_exposure_and_excluded_from_exceptions(engine: ReconciliationEngine):
    f2186 = engine.get_order_finding("MCH-018", "ORD-02186")
    assert f2186 is not None
    assert f2186["root_cause_code"] == "IN_TRANSIT"
    assert f2186["is_exception"] is False
    assert f2186["contractual_net_vnd"] == 120990
    assert f2186["expected_payout_date"] == "2026-12-02"
    assert f2186["open_exposure_vnd"] == 0

    m18_exceptions = engine.list_merchant_orders("MCH-018", only_exceptions=True)
    assert all(r["order_id"] != "ORD-02186" for r in m18_exceptions)


def test_household_conflicting_identifiers_flag_both_paired_orders_for_l2_approval(engine: ReconciliationEngine):
    f219 = engine.get_order_finding("MCH-015", "ORD-00219")
    f220 = engine.get_order_finding("MCH-015", "ORD-00220")
    assert f219 is not None and f220 is not None
    assert f219["root_cause_code"] == "ORDER_MAPPING_ERROR"
    assert f219["open_exposure_vnd"] == 178000
    assert f219["requires_dual_approval"] is True
    assert "TKT-000150" in f219["audit_ids"]["ticket_ids"]
    assert f220["root_cause_code"] == "ORDER_MAPPING_ERROR"
    assert f220["open_exposure_vnd"] == 0
    assert f220["requires_dual_approval"] is True


def test_ambiguous_card_rail_defaults_to_domestic_and_detects_overcharge(engine: ReconciliationEngine):
    f223 = engine.get_order_finding("MCH-028", "ORD-00223")
    assert f223 is not None
    assert f223["rail_assumed"] is True
    assert f223["rail_code"] == "CARD_DOM"
    assert f223["root_cause_code"] == "FEE_OVERCHARGE"
    assert f223["open_exposure_vnd"] == 20000


def test_household_unmatched_bank_transfer_links_statement_without_double_billing(engine: ReconciliationEngine):
    f242 = engine.get_order_finding("MCH-005", "ORD-00242")
    assert f242 is not None
    assert f242["root_cause_code"] == "TRANSFER_UNMATCHED"
    assert "BNK-000212" in f242["audit_ids"]["statement_line_ids"]
    assert f242["open_exposure_vnd"] == 0


def test_household_marketplace_withholding_omission_is_bookkeeping_only(engine: ReconciliationEngine):
    f1805 = engine.get_order_finding("MCH-010", "ORD-01805")
    assert f1805 is not None
    assert f1805["root_cause_code"] == "WITHHOLDING_NOT_ACCRUED"
    assert f1805["open_exposure_vnd"] == 0
    assert f1805["requires_dual_approval"] is True


def test_household_cancelled_order_over_1m_requires_l2_maker_checker(engine: ReconciliationEngine):
    f1801 = engine.get_order_finding("MCH-034", "ORD-01801")
    assert f1801 is not None
    assert f1801["root_cause_code"] == "CANCEL_NOT_REFUNDED"
    assert f1801["priority_tier"] == "P0"
    assert f1801["open_exposure_vnd"] == -898048
    assert f1801["requires_dual_approval"] is True


def test_momo_mid_period_fee_hike_separates_stale_schedule_from_unaccrued_fee(engine: ReconciliationEngine):
    f1247 = engine.get_order_finding("MCH-032", "ORD-01247")
    f1348 = engine.get_order_finding("MCH-015", "ORD-01348")
    assert f1247 is not None and f1348 is not None
    assert f1247["root_cause_code"] == "STALE_FEE_SCHEDULE"
    assert f1247["open_exposure_vnd"] == 0
    assert f1348["root_cause_code"] == "FEE_NOT_ACCRUED"
    assert f1348["open_exposure_vnd"] == 0


def test_household_owner_topup_is_separated_as_aml_non_sales_signal(engine: ReconciliationEngine):
    ns = engine.get_merchant_non_sales("MCH-036")
    topups = [x for x in ns["non_sales_bank_lines"] if x["bank_category"] == "OWNER_TOPUP"]
    assert len(topups) == 1
    assert topups[0]["amount_vnd"] == 80_000_000
    assert topups[0].get("aml_signal") is True


def test_unlinked_period_adjustments_are_isolated_from_orders_across_portfolio(engine: ReconciliationEngine):
    merchants = engine.list_merchants()
    assert len(merchants) == 40
    total_adj = sum(
        adj["amount_vnd"]
        for m in merchants
        for adj in engine.get_merchant_non_sales(m["merchant_id"])["period_adjustments"]
    )
    assert total_adj == -13_600_000


def test_merchant_overview_reports_clean_sales_separately_from_non_sales_credits(engine: ReconciliationEngine):
    ov = engine.get_merchant_overview("MCH-018")
    assert ov["summary"]["total_orders"] == 59
    assert ov["summary"]["non_sales_credit_vnd"] >= 80_000_000
    assert 0.0 <= ov["summary"]["match_rate_pct"] <= 100.0


def test_full_portfolio_reconciles_all_40_merchants_and_22_official_root_causes_under_5s():
    import csv
    import time

    t0 = time.perf_counter()
    fresh_engine = ReconciliationEngine()
    elapsed = time.perf_counter() - t0
    assert elapsed < 5.0

    merchants = fresh_engine.list_merchants()
    assert len(merchants) == 40
    assert sum(1 for m in merchants if m["business_type"] == "household") == 16

    all_findings = [
        finding
        for m in merchants
        for finding in fresh_engine.list_merchant_orders(m["merchant_id"], only_exceptions=False)
    ]
    assert len(all_findings) == 2400

    # Independent source of truth: load official 22 codes directly from reference/root_causes.csv
    rc_path = REPO_ROOT / "dataset" / "reference" / "root_causes.csv"
    with open(rc_path, encoding="utf-8-sig") as f:
        official_codes = {row["root_cause_code"].strip() for row in csv.DictReader(f)}

    observed_codes = {f["root_cause_code"] for f in all_findings}
    assert observed_codes == official_codes




