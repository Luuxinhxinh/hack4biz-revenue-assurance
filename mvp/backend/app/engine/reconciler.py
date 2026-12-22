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


# The sale or its payment still needs a person to confirm it, so it is not verified revenue yet.
_UNCONFIRMED_SALE_CODES = {
    "CASH_DRAWER_SHORT",
    "CHARGEBACK",
    "FALSE_PAYMENT_SUCCESS",
    "ORDER_MAPPING_ERROR",
    "PARTIAL_PAYMENT",
    "TRANSFER_UNMATCHED",
}


def _entitled(received: int, in_transit: int, at_risk: int, customer_money: int) -> int:
    """What the shop should end up with. Unlike the contract net, a cancelled order adds nothing."""
    return received + in_transit + at_risk - customer_money


def _due_date(r: dict[str, Any]) -> str:
    """Start of ageing: contract date, else the internal follow-up date, else the order date."""
    return r["expected_payout_date"] or r["indicative_payout_date"] or r["order_time"][:10]


class ReconciliationEngine:
    """Deterministic engine running end-to-end across all 40 merchants and 2,400 orders."""

    def __init__(self, db_path: Path | None = None):
        self.tables = load_dataset_tables(db_path)
        self.contract_idx = build_contract_index(self.tables["merchant_provider_contracts"])
        self.root_causes_by_code = {
            r["root_cause_code"]: r for r in self.tables["root_causes"]
        }
        self.matched = build_matched_evidence(self.tables)
        self.bank_lines_by_id = {b["statement_line_id"]: b for b in self.tables["bank_statement"]}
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

    @staticmethod
    def _in_date_range(
        value: str | None, start_date: str | None, end_date: str | None
    ) -> bool:
        if not start_date and not end_date:
            return True
        d_str = (value or "")[:10]
        if not d_str:
            return False
        if start_date and d_str < start_date:
            return False
        if end_date and d_str > end_date:
            return False
        return True

    def get_merchant_non_sales(
        self,
        merchant_id: str,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        """Return separated non-sales bank lines (incl. AML top-ups) and unlinked period adjustments."""
        bank_lines = [
            ln
            for ln in self.matched["non_sales_by_merchant"].get(merchant_id, [])
            if self._in_date_range(ln.get("value_date"), start_date, end_date)
        ]
        adjustments = [
            adj
            for adj in self.matched["period_adjustments_by_merchant"].get(merchant_id, [])
            if not (start_date or end_date) or self._in_date_range(adj["settlement_date"], start_date, end_date)
        ]
        unassigned_cash = [
            cd
            for cd in self.matched.get("unassigned_cash_shortages_by_merchant", {}).get(merchant_id, [])
            if self._in_date_range(cd.get("business_date"), start_date, end_date)
        ]
        return {
            "merchant_id": merchant_id,
            "non_sales_bank_lines": bank_lines,
            "period_adjustments": adjustments,
            "unassigned_cash_shortages": unassigned_cash,
        }

    def get_order_finding(self, merchant_id: str, order_id: str) -> dict[str, Any] | None:
        """Return reconciliation finding for order_id strictly scoped to merchant_id."""
        finding = self.results_by_order.get(order_id)
        if not finding or finding["merchant_id"] != merchant_id:
            return None
        return finding

    def list_merchant_orders(
        self,
        merchant_id: str,
        only_exceptions: bool = False,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> list[dict[str, Any]]:
        """List orders for merchant_id sorted Customer-Money-First (P0 -> P1 -> P2 -> P3 -> NONE)."""
        rows = [
            r
            for r in self.results_by_merchant.get(merchant_id, [])
            if self._in_date_range(r.get("order_time"), start_date, end_date)
        ]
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

    def get_merchant_overview(
        self,
        merchant_id: str,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        """Compute Analyze KPIs (match rate, deductions, effective fee, speed, ageing, exposure) for one merchant."""
        m = self.matched["merchants_by_id"][merchant_id]
        orders = [
            r
            for r in self.results_by_merchant.get(merchant_id, [])
            if self._in_date_range(r.get("order_time"), start_date, end_date)
        ]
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

        # R13: IN_TRANSIT tracking (strictly separate from risk/loss)
        in_transit_rows = [r for r in orders if r["root_cause_code"] == "IN_TRANSIT"]
        in_transit_vnd = sum(r["contractual_net_vnd"] or 0 for r in in_transit_rows)
        recheck_dates = sorted(
            r["grace_deadline_date"] for r in in_transit_rows if r.get("grace_deadline_date")
        )
        next_recheck_date = recheck_dates[0] if recheck_dates else None

        # Open exposure & ageing (using params.py thresholds — R14)
        from .params import get_param

        age_short = int(get_param("ageing_bucket_short_days"))
        age_med = int(get_param("ageing_bucket_medium_days"))
        positive_exposure = sum(r["open_exposure_vnd"] for r in exceptions if r["open_exposure_vnd"] > 0)
        excess_customer_money = sum(abs(r["open_exposure_vnd"]) for r in exceptions if r["open_exposure_vnd"] < 0)
        net_exposure = sum(r["open_exposure_vnd"] for r in exceptions)

        ageing = {"0_7d": 0, "8_30d": 0, "over_30d": 0}
        for r in exceptions:
            if r["open_exposure_vnd"] == 0:
                continue
            ref_d = date.fromisoformat(_due_date(r))
            age_days = max(0, (CUTOFF_DATE - ref_d).days)
            amt = abs(r["open_exposure_vnd"])
            if age_days <= age_short:
                ageing["0_7d"] += amt
            elif age_days <= age_med:
                ageing["8_30d"] += amt
            else:
                ageing["over_30d"] += amt

        non_sales_data = self.get_merchant_non_sales(merchant_id, start_date=start_date, end_date=end_date)
        non_sales = non_sales_data["non_sales_bank_lines"]
        period_adj = non_sales_data["period_adjustments"]

        # Channel breakdown (with R13 avg_settlement_speed_bd, ageing_vnd, in_transit_vnd)
        by_channel: dict[str, dict[str, Any]] = {}
        ch_speeds: dict[str, list[int]] = {}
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
                "received_vnd": 0,
                "deductions_vnd": 0,
                "open_exposure_vnd": 0,
                "at_risk_vnd": 0,
                "customer_money_vnd": 0,
                "in_transit_vnd": 0,
                "ageing_vnd": {"0_7d": 0, "8_30d": 0, "over_30d": 0},
            })
            c_obj["orders"] += 1
            c_obj["clean_orders"] += 0 if r["is_exception"] else 1
            c_obj["exceptions"] += 1 if r["is_exception"] else 0
            c_obj["gmv_vnd"] += r["gmv_vnd"]
            c_obj["customer_payable_vnd"] += r["customer_payable_vnd"]
            c_obj["contractual_net_vnd"] += r["contractual_net_vnd"] or 0
            c_obj["received_vnd"] += r["actual_settled_vnd"]
            if r["root_cause_code"] == "IN_TRANSIT":
                c_obj["in_transit_vnd"] += r["contractual_net_vnd"] or 0
            if r["breakdown"]:
                c_obj["deductions_vnd"] += (
                    r["breakdown"]["processing_fee_vnd"]
                    + r["breakdown"]["commission_vnd"]
                    + r["breakdown"]["withholding_vnd"]
                    + r["breakdown"]["shipping_merchant_vnd"]
                )
            c_obj["open_exposure_vnd"] += r["open_exposure_vnd"]
            if r["is_exception"]:
                c_obj["at_risk_vnd"] += max(0, r["open_exposure_vnd"])
                c_obj["customer_money_vnd"] += max(0, -r["open_exposure_vnd"])
            if r["is_exception"] and r["open_exposure_vnd"] != 0:
                ref_d = date.fromisoformat(_due_date(r))
                age_days = max(0, (CUTOFF_DATE - ref_d).days)
                amt = abs(r["open_exposure_vnd"])
                if age_days <= age_short:
                    c_obj["ageing_vnd"]["0_7d"] += amt
                elif age_days <= age_med:
                    c_obj["ageing_vnd"]["8_30d"] += amt
                else:
                    c_obj["ageing_vnd"]["over_30d"] += amt
            s_date = r["settlement_summary"]["first_settlement_date"]
            if s_date:
                o_d = date.fromisoformat(r["order_time"][:10])
                s_d = date.fromisoformat(s_date)
                ch_speeds.setdefault(ch, []).append(count_business_days_between(o_d, s_d))

        for ch, c_obj in by_channel.items():
            c_obj["entitled_vnd"] = _entitled(
                c_obj["received_vnd"], c_obj["in_transit_vnd"], c_obj["at_risk_vnd"], c_obj["customer_money_vnd"]
            )
            c_obj["match_rate_pct"] = round(
                (c_obj["clean_orders"] / c_obj["orders"] * 100) if c_obj["orders"] else 0.0, 1
            )
            c_obj["effective_fee_pct"] = round(
                (c_obj["deductions_vnd"] / c_obj["customer_payable_vnd"] * 100) if c_obj["customer_payable_vnd"] else 0.0, 2
            )
            sp = ch_speeds.get(ch, [])
            c_obj["avg_settlement_speed_bd"] = round(sum(sp) / len(sp), 2) if sp else 0.0

        return {
            "merchant": m,
            "summary": {
                "total_orders": total_orders,
                "clean_or_transit_orders": clean_or_transit,
                "exception_orders": len(exceptions),
                "in_transit_orders": len(in_transit_rows),
                "in_transit_vnd": in_transit_vnd,
                "next_recheck_date": next_recheck_date,
                "match_rate_pct": round((clean_or_transit / total_orders * 100) if total_orders else 0.0, 1),
                "total_gmv_vnd": total_gmv,
                "total_customer_payable_vnd": total_customer_payable,
                "total_contractual_net_vnd": total_contractual_net,
                "entitled_vnd": _entitled(total_settled, in_transit_vnd, positive_exposure, excess_customer_money),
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

    def get_verified_revenue(self, merchant_id: str) -> dict[str, Any]:
        """Sales a bank can rely on: delivered, paid in full, money received, nothing in dispute.

        Every other order goes into exactly one excluded group, so the parts add up to gross sales.
        """
        excluded = {"cancelled_or_returned": 0, "money_not_received": 0, "needs_confirmation": 0}
        verified: list[dict[str, Any]] = []
        orders = self.results_by_merchant.get(merchant_id, [])
        for r in orders:
            if r["fulfillment_status"] in {"cancelled", "returned"}:
                excluded["cancelled_or_returned"] += r["gmv_vnd"]
            elif r["root_cause_code"] in _UNCONFIRMED_SALE_CODES:
                excluded["needs_confirmation"] += r["gmv_vnd"]
            elif r["fulfillment_status"] != "delivered" or r["actual_settled_vnd"] <= 0:
                excluded["money_not_received"] += r["gmv_vnd"]
            else:
                verified.append(r)
        return {
            "gross_gmv_vnd": sum(r["gmv_vnd"] for r in orders),
            "verified_gmv_vnd": sum(r["gmv_vnd"] for r in verified),
            "verified_contractual_net_vnd": sum(r["contractual_net_vnd"] or 0 for r in verified),
            # A second charge that must go back to the customer is not the shop's money.
            "verified_received_vnd": sum(r["actual_settled_vnd"] + min(0, r["open_exposure_vnd"]) for r in verified),
            "verified_order_ids": [r["order_id"] for r in verified],
            "excluded": excluded,
        }

    def get_revenue_summary(
        self,
        merchant_id: str,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict[str, Any]:
        """R7: Consolidated omnichannel revenue summary separating non-sales inflows."""
        orders = [
            r
            for r in self.results_by_merchant.get(merchant_id, [])
            if self._in_date_range(r.get("order_time"), start_date, end_date)
        ]
        by_ch: dict[str, dict[str, Any]] = {}
        for r in orders:
            ch = r["channel_code"]
            row = by_ch.setdefault(ch, {
                "channel_code": ch,
                "orders": 0,
                "gmv_vnd": 0,
                "customer_paid_vnd": 0,
                "contractual_net_vnd": 0,
                "received_vnd": 0,
                "pending_in_grace_vnd": 0,
                "at_risk_vnd": 0,
                "customer_money_held_vnd": 0,
                "deductions": {
                    "processing_fee_vnd": 0,
                    "commission_vnd": 0,
                    "withholding_contract_sample_vnd": 0,
                    "shipping_merchant_vnd": 0,
                },
            })
            row["orders"] += 1
            row["gmv_vnd"] += r["gmv_vnd"]
            row["customer_paid_vnd"] += r["customer_payable_vnd"]
            row["contractual_net_vnd"] += r["contractual_net_vnd"] or 0
            row["received_vnd"] += r["actual_settled_vnd"]
            if r["root_cause_code"] == "IN_TRANSIT":
                row["pending_in_grace_vnd"] += r["contractual_net_vnd"] or 0
            if r["is_exception"]:
                if r["open_exposure_vnd"] > 0:
                    row["at_risk_vnd"] += r["open_exposure_vnd"]
                elif r["open_exposure_vnd"] < 0:
                    row["customer_money_held_vnd"] += abs(r["open_exposure_vnd"])
            bd = r["breakdown"]
            if bd:
                row["deductions"]["processing_fee_vnd"] += bd["processing_fee_vnd"]
                row["deductions"]["commission_vnd"] += bd["commission_vnd"]
                row["deductions"]["withholding_contract_sample_vnd"] += bd["withholding_vnd"]
                row["deductions"]["shipping_merchant_vnd"] += bd["shipping_merchant_vnd"]

        channels = sorted(by_ch.values(), key=lambda x: -x["gmv_vnd"])
        totals = {
            "orders": sum(c["orders"] for c in channels),
            "gmv_vnd": sum(c["gmv_vnd"] for c in channels),
            "customer_paid_vnd": sum(c["customer_paid_vnd"] for c in channels),
            "contractual_net_vnd": sum(c["contractual_net_vnd"] for c in channels),
            "received_vnd": sum(c["received_vnd"] for c in channels),
            "pending_in_grace_vnd": sum(c["pending_in_grace_vnd"] for c in channels),
            "at_risk_vnd": sum(c["at_risk_vnd"] for c in channels),
            "customer_money_held_vnd": sum(c["customer_money_held_vnd"] for c in channels),
            "deductions": {
                "processing_fee_vnd": sum(c["deductions"]["processing_fee_vnd"] for c in channels),
                "commission_vnd": sum(c["deductions"]["commission_vnd"] for c in channels),
                "withholding_contract_sample_vnd": sum(c["deductions"]["withholding_contract_sample_vnd"] for c in channels),
                "shipping_merchant_vnd": sum(c["deductions"]["shipping_merchant_vnd"] for c in channels),
            },
        }
        ns = self.get_merchant_non_sales(merchant_id, start_date=start_date, end_date=end_date)
        ns_lines = ns["non_sales_bank_lines"]
        interest_vnd = sum(x["amount_vnd"] for x in ns_lines if x.get("bank_category") == "INTEREST")
        bank_fee_vnd = sum(abs(x["amount_vnd"]) for x in ns_lines if x.get("bank_category") == "BANK_FEE")
        owner_topup_vnd = sum(x["amount_vnd"] for x in ns_lines if x.get("bank_category") == "OWNER_TOPUP")
        adj_vnd = sum(x["amount_vnd"] for x in ns["period_adjustments"])

        return {
            "merchant_id": merchant_id,
            "from": start_date or "2026-09-01",
            "to": end_date or str(CUTOFF_DATE),
            "channels": channels,
            "totals": totals,
            "non_sales": {
                "interest_vnd": interest_vnd,
                "bank_fee_vnd": bank_fee_vnd,
                "owner_topup_vnd": owner_topup_vnd,
                "period_adjustments_vnd": adj_vnd,
            },
            "note": "Số liệu tham khảo để đối chiếu. Không phải tư vấn thuế. Khoản withholding là điều khoản hợp đồng giả lập (không phải thuế suất pháp định).",
        }
