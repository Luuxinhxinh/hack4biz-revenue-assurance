"""Full-portfolio Reconciliation Engine orchestrating Analyze, Forecast, Evaluate & Recommend."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from ..db import load_dataset_tables
from .calendar import CUTOFF_DATE, count_business_days_between
from .classifier import classify_order, forecast_order_entitlement
from .contracts import build_contract_index
from .matcher import build_matched_evidence


TIER_RANK = {"P0": 0, "P1": 1, "P2": 2, "P3": 3, "NONE": 4}


class ReconciliationEngine:
    """Deterministic engine running end-to-end across all 40 merchants and 2,400 orders."""

    def __init__(self, db_path: Path | None = None):
        self.tables = load_dataset_tables(db_path)
        self.contract_idx = build_contract_index(self.tables["merchant_provider_contracts"])
        self.root_causes_by_code = {
            r["root_cause_code"]: r for r in self.tables["root_causes"]
        }
        self.matched = build_matched_evidence(self.tables)
        self.results: list[dict[str, Any]] = []
        self.results_by_order: dict[str, dict[str, Any]] = {}
        self.results_by_merchant: dict[str, list[dict[str, Any]]] = {}
        self._run_all()

    def _run_all(self) -> None:
        for order in self.tables["sales_orders"]:
            res = classify_order(
                order, self.matched, self.contract_idx, self.root_causes_by_code
            )
            self.results.append(res)
            self.results_by_order[res["order_id"]] = res
            self.results_by_merchant.setdefault(res["merchant_id"], []).append(res)

    def evaluate_practice_set(self, practice_rows: list[dict[str, str]]) -> list[dict[str, Any]]:
        """Evaluate exact practice_set rows in practice_mode=True for Appendix A verification."""
        out = []
        for row in practice_rows:
            oid = row["order_id"].strip()
            order = self.matched["orders_by_id"][oid]
            payments = self.matched["payments_for_order"].get(oid, [])
            slines = self.matched["settlement_lines_by_order"].get(oid, [])
            cods = self.matched["cod_by_order"].get(oid, [])
            fc = forecast_order_entitlement(
                order, payments, slines, cods, self.contract_idx, practice_mode=True
            )
            out.append({
                "order_id": oid,
                "expected_net": int(row["contractual_net_vnd"]) if row["contractual_net_vnd"] else None,
                "actual_net": fc["contractual_net_vnd"],
                "expected_date": row["expected_payout_date"] or None,
                "actual_date": fc["expected_payout_date"],
            })
        return out

    def list_merchants(self) -> list[dict[str, Any]]:
        """List all merchants sorted by merchant_id."""
        return sorted(
            self.matched["merchants_by_id"].values(),
            key=lambda m: m["merchant_id"],
        )

    def get_merchant_non_sales(self, merchant_id: str) -> dict[str, Any]:
        """Return separated non-sales bank lines (incl. AML top-ups) and unlinked period adjustments."""
        return {
            "merchant_id": merchant_id,
            "non_sales_bank_lines": list(self.matched["non_sales_by_merchant"].get(merchant_id, [])),
            "period_adjustments": list(self.matched["period_adjustments_by_merchant"].get(merchant_id, [])),
        }

    def get_order_finding(self, merchant_id: str, order_id: str) -> dict[str, Any] | None:
        """Return reconciliation finding for order_id strictly scoped to merchant_id."""
        finding = self.results_by_order.get(order_id)
        if not finding or finding["merchant_id"] != merchant_id:
            return None
        return finding

    def list_merchant_orders(
        self, merchant_id: str, only_exceptions: bool = False
    ) -> list[dict[str, Any]]:
        """List orders for merchant_id sorted Customer-Money-First (P0 -> P1 -> P2 -> P3 -> NONE)."""
        rows = self.results_by_merchant.get(merchant_id, [])
        if only_exceptions:
            rows = [r for r in rows if r["is_exception"]]
        return sorted(
            rows,
            key=lambda r: (
                TIER_RANK.get(r["priority_tier"], 9),
                0 if r["root_cause_code"] == "IN_TRANSIT" else 1,
                -abs(r["open_exposure_vnd"]),
                r["order_id"],
            ),
        )

    def get_merchant_overview(self, merchant_id: str) -> dict[str, Any]:
        """Compute Analyze KPIs (match rate, deductions, effective fee, speed, ageing, exposure) for one merchant."""
        m = self.matched["merchants_by_id"][merchant_id]
        orders = self.results_by_merchant.get(merchant_id, [])
        total_orders = len(orders)
        clean_or_transit = sum(1 for r in orders if not r["is_exception"])
        exceptions = [r for r in orders if r["is_exception"]]

        total_gmv = sum(r["gmv_vnd"] for r in orders)
        total_customer_payable = sum(r["customer_payable_vnd"] for r in orders)
        total_contractual_net = sum(r["contractual_net_vnd"] or 0 for r in orders)
        total_settled = sum(r["actual_settled_vnd"] for r in orders)

        total_deductions = 0
        for r in orders:
            bd = r["breakdown"]
            if bd:
                total_deductions += (
                    bd["processing_fee_vnd"]
                    + bd["commission_vnd"]
                    + bd["withholding_vnd"]
                    + bd["shipping_merchant_vnd"]
                )
        effective_fee_pct = round(
            (total_deductions / total_customer_payable * 100) if total_customer_payable else 0.0, 2
        )

        # Settlement speed in business days (for orders that have settled)
        speeds = []
        for r in orders:
            s_date = r["settlement_summary"]["first_settlement_date"]
            if s_date:
                o_d = date.fromisoformat(r["order_time"][:10])
                s_d = date.fromisoformat(s_date)
                speeds.append(count_business_days_between(o_d, s_d))
        avg_speed_bd = round(sum(speeds) / len(speeds), 2) if speeds else 0.0

        # Open exposure & ageing
        positive_exposure = sum(r["open_exposure_vnd"] for r in exceptions if r["open_exposure_vnd"] > 0)
        excess_customer_money = sum(abs(r["open_exposure_vnd"]) for r in exceptions if r["open_exposure_vnd"] < 0)
        net_exposure = sum(r["open_exposure_vnd"] for r in exceptions)

        ageing = {"0_7d": 0, "8_30d": 0, "over_30d": 0}
        for r in exceptions:
            if r["open_exposure_vnd"] == 0:
                continue
            ref_d = date.fromisoformat(r["expected_payout_date"] or r["order_time"][:10])
            age_days = max(0, (CUTOFF_DATE - ref_d).days)
            amt = abs(r["open_exposure_vnd"])
            if age_days <= 7:
                ageing["0_7d"] += amt
            elif age_days <= 30:
                ageing["8_30d"] += amt
            else:
                ageing["over_30d"] += amt

        non_sales = self.matched["non_sales_by_merchant"].get(merchant_id, [])
        period_adj = self.matched["period_adjustments_by_merchant"].get(merchant_id, [])

        # Channel breakdown
        by_channel: dict[str, dict[str, Any]] = {}
        for r in orders:
            ch = r["channel_code"]
            c_obj = by_channel.setdefault(ch, {
                "channel_code": ch,
                "orders": 0,
                "clean_orders": 0,
                "exceptions": 0,
                "gmv_vnd": 0,
                "customer_payable_vnd": 0,
                "contractual_net_vnd": 0,
                "deductions_vnd": 0,
                "open_exposure_vnd": 0,
            })
            c_obj["orders"] += 1
            c_obj["clean_orders"] += 0 if r["is_exception"] else 1
            c_obj["exceptions"] += 1 if r["is_exception"] else 0
            c_obj["gmv_vnd"] += r["gmv_vnd"]
            c_obj["customer_payable_vnd"] += r["customer_payable_vnd"]
            c_obj["contractual_net_vnd"] += r["contractual_net_vnd"] or 0
            if r["breakdown"]:
                c_obj["deductions_vnd"] += (
                    r["breakdown"]["processing_fee_vnd"]
                    + r["breakdown"]["commission_vnd"]
                    + r["breakdown"]["withholding_vnd"]
                    + r["breakdown"]["shipping_merchant_vnd"]
                )
            c_obj["open_exposure_vnd"] += r["open_exposure_vnd"]

        for c_obj in by_channel.values():
            c_obj["match_rate_pct"] = round(
                (c_obj["clean_orders"] / c_obj["orders"] * 100) if c_obj["orders"] else 0.0, 1
            )
            c_obj["effective_fee_pct"] = round(
                (c_obj["deductions_vnd"] / c_obj["customer_payable_vnd"] * 100) if c_obj["customer_payable_vnd"] else 0.0, 2
            )

        return {
            "merchant": m,
            "summary": {
                "total_orders": total_orders,
                "clean_or_transit_orders": clean_or_transit,
                "exception_orders": len(exceptions),
                "match_rate_pct": round((clean_or_transit / total_orders * 100) if total_orders else 0.0, 1),
                "total_gmv_vnd": total_gmv,
                "total_customer_payable_vnd": total_customer_payable,
                "total_contractual_net_vnd": total_contractual_net,
                "total_settled_vnd": total_settled,
                "total_deductions_vnd": total_deductions,
                "effective_fee_pct": effective_fee_pct,
                "avg_settlement_speed_bd": avg_speed_bd,
                "positive_exposure_at_risk_vnd": positive_exposure,
                "excess_customer_money_vnd": excess_customer_money,
                "net_open_exposure_vnd": net_exposure,
                "ageing_vnd": ageing,
                "non_sales_credit_vnd": sum(x["amount_vnd"] for x in non_sales if x["amount_vnd"] > 0),
                "non_sales_bank_fee_vnd": sum(abs(x["amount_vnd"]) for x in non_sales if x["amount_vnd"] < 0),
                "period_adjustments_vnd": sum(x["amount_vnd"] for x in period_adj),
            },
            "channels": sorted(by_channel.values(), key=lambda x: x["gmv_vnd"], reverse=True),
        }
