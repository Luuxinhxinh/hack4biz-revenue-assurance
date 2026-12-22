"""Read-only, tenant-scoped Agent analysis tools for deep merchant investigation.

All functions in this module:
- Are strictly read-only (0 write operations, 0 GL edits, 0 payment executions).
- Scope every lookup to a single explicit ``merchant_id`` (strict tenant isolation).
- Mask all outputs through ``mask_order_payload`` before returning to any LLM prompt.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from ..engine.reconciler import ReconciliationEngine
from ..governance.pii_masker import mask_order_payload

_NON_ACTIONABLE = {"IN_TRANSIT", "NONE"}


def detect_merchant_patterns(
    engine: ReconciliationEngine,
    merchant_id: str,
) -> dict[str, Any]:
    """Group all exceptions within a single merchant by (provider, root_cause) + AML signals."""
    orders = engine.list_merchant_orders(merchant_id, only_exceptions=True)
    grouped: dict[tuple[str, str], dict[str, Any]] = {}

    for o in orders:
        prov = o.get("provider_code") or o.get("channel_code") or "UNKNOWN"
        rc = o.get("root_cause_code") or "UNKNOWN"
        key = (prov, rc)
        if key not in grouped:
            rc_meta = engine.root_causes_by_code.get(rc, {})
            grouped[key] = {
                "provider_code": prov,
                "root_cause_code": rc,
                "priority_tier": o.get("priority_tier"),
                "owner": o.get("default_owner") or "merchant_finance",
                "recommended_action_vi": rc_meta.get("default_action_vi") or o.get("proposed_action") or "",
                "count": 0,
                "total_open_exposure_vnd": 0,
                "total_action_amount_vnd": 0,
                "earliest_order_date": o.get("order_time", "")[:10],
                "latest_order_date": o.get("order_time", "")[:10],
                "order_ids": [],
            }
        bucket = grouped[key]
        bucket["count"] += 1
        bucket["total_open_exposure_vnd"] += int(o.get("open_exposure_vnd") or 0)
        bucket["total_action_amount_vnd"] += int(o.get("action_amount_vnd") or 0)
        odate = (o.get("order_time") or "")[:10]
        if odate and (not bucket["earliest_order_date"] or odate < bucket["earliest_order_date"]):
            bucket["earliest_order_date"] = odate
        if odate and odate > bucket["latest_order_date"]:
            bucket["latest_order_date"] = odate
        bucket["order_ids"].append(o["order_id"])

    clusters = sorted(
        grouped.values(),
        key=lambda c: (-c["count"], -abs(c["total_open_exposure_vnd"]), c["provider_code"]),
    )

    non_sales = engine.get_merchant_non_sales(merchant_id)
    aml_lines = [
        {
            "statement_line_id": ln.get("statement_line_id"),
            "amount_vnd": ln.get("amount_vnd"),
            "value_date": ln.get("value_date"),
            "description": ln.get("description"),
        }
        for ln in non_sales.get("non_sales_bank_lines", [])
        if ln.get("aml_signal") is True
        or ln.get("category") == "OWNER_TOPUP"
        or "OWNER_TOPUP" in f"{ln.get('category', '')} {ln.get('description', '')}".upper()
    ]

    return {
        "merchant_id": merchant_id,
        "total_exception_orders": len(orders),
        "pattern_clusters": clusters[:8],
        "aml_signals": {
            "count": len(aml_lines),
            "total_vnd": sum(int(x.get("amount_vnd") or 0) for x in aml_lines),
            "lines": aml_lines[:5],
        },
    }


def trace_cross_order_allocation(
    engine: ReconciliationEngine,
    merchant_id: str,
    order_id: str,
) -> dict[str, Any] | None:
    """Trace mislinked payments across orders strictly inside the same merchant."""
    target = engine.get_order_finding(merchant_id, order_id)
    if not target:
        return None

    audit = target.get("audit_ids") or {}
    target_pays = set(audit.get("payment_ids") or [])
    mislinked_pays = set(audit.get("mislinked_payment_ids") or [])
    probe_pays = target_pays | mislinked_pays

    if not probe_pays and target.get("root_cause_code") not in {"ORDER_MAPPING_ERROR", "TRANSFER_UNMATCHED"}:
        return None

    merchant_orders = engine.list_merchant_orders(merchant_id, only_exceptions=False)
    related: list[dict[str, Any]] = []
    for other in merchant_orders:
        if other["order_id"] == order_id:
            continue
        o_audit = other.get("audit_ids") or {}
        other_pays = set(o_audit.get("payment_ids") or []) | set(o_audit.get("mislinked_payment_ids") or [])
        shared = sorted(probe_pays & other_pays)
        if shared:
            related.append({
                "order_id": other["order_id"],
                "root_cause_code": other.get("root_cause_code"),
                "open_exposure_vnd": other.get("open_exposure_vnd"),
                "shared_payment_ids": shared,
            })

    if not related and not mislinked_pays:
        return None

    return {
        "order_id": order_id,
        "merchant_id": merchant_id,
        "root_cause_code": target.get("root_cause_code"),
        "mislinked_payment_ids": sorted(mislinked_pays),
        "related_orders_same_merchant": related,
    }


def build_batch_action_plan(
    engine: ReconciliationEngine,
    merchant_id: str,
) -> dict[str, Any]:
    """Group actionable orders into L1/L2 remediation batches, excluding IN_TRANSIT and NONE."""
    all_orders = engine.list_merchant_orders(merchant_id, only_exceptions=False)
    actionable = [
        o for o in all_orders
        if o.get("is_exception") and o.get("root_cause_code") not in _NON_ACTIONABLE
    ]
    excluded_in_transit = [
        o["order_id"] for o in all_orders if o.get("root_cause_code") == "IN_TRANSIT"
    ]

    p0_customer_money = [o for o in actionable if o.get("priority_tier") == "P0"]
    l2_dual_orders = [o for o in actionable if o.get("requires_dual_approval")]
    l1_single_orders = [o for o in actionable if not o.get("requires_dual_approval")]

    by_owner: dict[str, dict[str, Any]] = defaultdict(
        lambda: {"owner": "", "count": 0, "total_action_vnd": 0, "order_ids": []}
    )
    for o in actionable:
        owner = o.get("default_owner") or "merchant_finance"
        b = by_owner[owner]
        b["owner"] = owner
        b["count"] += 1
        b["total_action_vnd"] += int(o.get("action_amount_vnd") or 0)
        b["order_ids"].append(o["order_id"])

    return {
        "merchant_id": merchant_id,
        "actionable_count": len(actionable),
        "excluded_in_transit_count": len(excluded_in_transit),
        "excluded_in_transit_sample": excluded_in_transit[:5],
        "p0_customer_money_count": len(p0_customer_money),
        "p0_order_ids": [o["order_id"] for o in p0_customer_money[:6]],
        "l2_maker_checker_count": len(l2_dual_orders),
        "l1_single_count": len(l1_single_orders),
        "batches_by_owner": sorted(
            by_owner.values(),
            key=lambda x: (-x["count"], -x["total_action_vnd"]),
        ),
    }


def build_merchant_agent_insights(
    engine: ReconciliationEngine,
    merchant_id: str,
    mentioned_order_ids: list[str] | None = None,
    raw_pii_values: list[str] | None = None,
) -> dict[str, Any]:
    """Assemble PII-masked deep analysis insights for a single merchant."""
    patterns = detect_merchant_patterns(engine, merchant_id)
    batch_plan = build_batch_action_plan(engine, merchant_id)
    traces: list[dict[str, Any]] = []
    for oid in mentioned_order_ids or []:
        tr = trace_cross_order_allocation(engine, merchant_id, oid)
        if tr:
            traces.append(tr)

    payload = {
        "patterns": patterns,
        "batch_plan": batch_plan,
        "cross_order_traces": traces,
    }
    return mask_order_payload(payload, extra_pii_values=raw_pii_values)


def build_scoped_toolset(
    engine: ReconciliationEngine,
    conn: Any,
    merchant_id: str,
) -> dict[str, Any]:
    """R2.2: Closure-locked read-only/draft-only tools bound to a single merchant_id.

    The LLM never supplies merchant_id. Orders belonging to any other merchant return
    ``{"error": "NOT_FOUND"}``. Zero execution tools exist (no send/refund/post/close).
    """
    import json
    from datetime import datetime, timezone
    from uuid import uuid4

    from ..engine.calendar import CUTOFF_DATE, business_days_overdue, grace_deadline, is_overdue
    from ..engine.classifier import forecast_order_entitlement

    def _check_order(order_id: str) -> dict[str, Any] | None:
        o = engine.matched.get("orders_by_id", {}).get(order_id)
        if not o or o.get("merchant_id") != merchant_id:
            return None
        return o

    def _raw_pii(order_id: str) -> list[str]:
        raw: list[str] = []
        o = _check_order(order_id)
        if o:
            for f in ("customer_name", "customer_phone_masked", "address", "ship_address"):
                v = o.get(f)
                if isinstance(v, str) and v.strip():
                    raw.append(v.strip())
        for p in engine.matched.get("payments_for_order", {}).get(order_id, []):
            v = p.get("payer_name")
            if isinstance(v, str) and v.strip():
                raw.append(v.strip())
        return raw

    def get_order(order_id: str) -> dict[str, Any]:
        o = _check_order(order_id)
        if not o:
            return {"error": "NOT_FOUND"}
        return mask_order_payload({
            "order_id": o["order_id"],
            "channel_code": o.get("channel_code"),
            "channel_order_ref": o.get("channel_order_ref"),
            "fulfillment_status": o.get("fulfillment_status"),
            "order_time": o.get("order_time"),
            "promise_deliver_by": o.get("promise_deliver_by") or None,
            "delivered_time": o.get("delivered_at") or None,
            "cancelled_time": o.get("cancelled_at") or None,
            "oms_payment_status": o.get("oms_payment_status"),
            "gmv_vnd": o.get("gmv_vnd"),
            "discount_merchant_vnd": o.get("discount_merchant_vnd"),
            "discount_platform_vnd": o.get("discount_platform_vnd"),
            "shipping_customer_vnd": o.get("shipping_customer_vnd"),
            "shipping_merchant_vnd": o.get("shipping_merchant_vnd"),
            "customer_payable_vnd": o.get("customer_payable_vnd"),
        }, extra_pii_values=_raw_pii(order_id))

    def find_payments(order_id: str) -> dict[str, Any]:
        if not _check_order(order_id):
            return {"error": "NOT_FOUND"}
        pays = engine.matched.get("payments_for_order", {}).get(order_id, [])
        mislinked = engine.matched.get("oms_mislinked_payments", {}).get(order_id, [])
        ok = [p for p in pays if p.get("status") == "success"]
        return mask_order_payload({
            "order_id": order_id,
            "payments": list(pays),
            # Ready-made totals, so the agent never has to add amounts up itself.
            "success_count": len(ok),
            "success_amount_total_vnd": sum(int(p.get("amount_vnd") or 0) for p in ok),
            "success_net_total_vnd": sum(int(p.get("net_vnd") or 0) for p in ok),
            "mislinked_payments": list(mislinked),
        }, extra_pii_values=_raw_pii(order_id))

    def find_refunds(order_id: str) -> dict[str, Any]:
        if not _check_order(order_id):
            return {"error": "NOT_FOUND"}
        return mask_order_payload({
            "order_id": order_id,
            "refunds": list(engine.matched.get("refunds_by_order", {}).get(order_id, [])),
        }, extra_pii_values=_raw_pii(order_id))

    def find_payout_lines(order_id: str) -> dict[str, Any]:
        if not _check_order(order_id):
            return {"error": "NOT_FOUND"}
        slines = list(engine.matched.get("settlement_lines_by_order", {}).get(order_id, []))
        net_settled_total = sum(int(s.get("amount_vnd") or 0) for s in slines)
        return mask_order_payload({
            "order_id": order_id,
            "settlement_lines": slines,
            "net_settled_total_vnd": net_settled_total,
        }, extra_pii_values=_raw_pii(order_id))

    def find_cod_shipment(order_id: str) -> dict[str, Any]:
        if not _check_order(order_id):
            return {"error": "NOT_FOUND"}
        return mask_order_payload({
            "order_id": order_id,
            "cod_shipments": list(engine.matched.get("cod_by_order", {}).get(order_id, [])),
        }, extra_pii_values=_raw_pii(order_id))

    def find_bank_lines(order_id: str) -> dict[str, Any]:
        if not _check_order(order_id):
            return {"error": "NOT_FOUND"}
        cb = list(engine.matched.get("chargebacks_by_order_id", {}).get(order_id, []))
        tm = engine.matched.get("transfer_matches", {}).get(order_id)
        slines = engine.matched.get("settlement_lines_by_order", {}).get(order_id, [])
        st_ids = {s.get("settlement_id") for s in slines if s.get("settlement_id")}
        bank_lines: list[dict[str, Any]] = list(cb)
        if tm and tm.get("bank_row"):
            bank_lines.append(tm["bank_row"])
        for row in engine.matched.get("bank_classified_rows", []):
            if row.get("merchant_id") != merchant_id:
                continue
            if row.get("matched_order_id") == order_id:
                if row not in bank_lines:
                    bank_lines.append(row)
            elif row.get("bank_category") == "SETTLEMENT_PAYOUT" and row.get("end_to_end_id"):
                for sid in st_ids:
                    st = engine.matched.get("settlements_by_id", {}).get(sid)
                    if st and st.get("bank_reference") == row.get("end_to_end_id") and row not in bank_lines:
                        bank_lines.append(row)
        # Account numbers, balances and counterparty names are not evidence, so they never leave here.
        safe_fields = ("statement_line_id", "bank_category", "value_date", "amount_vnd", "description", "end_to_end_id")
        return mask_order_payload({
            "order_id": order_id,
            "bank_lines": [{f: row.get(f) for f in safe_fields} for row in bank_lines],
            "note": "Dòng SETTLEMENT_PAYOUT là payout gộp, có thể gồm nhiều đơn; tiền của riêng đơn này xem find_payout_lines.",
        }, extra_pii_values=_raw_pii(order_id))

    def get_books(order_id: str) -> dict[str, Any]:
        if not _check_order(order_id):
            return {"error": "NOT_FOUND"}
        return mask_order_payload({
            "order_id": order_id,
            "ar": engine.matched.get("ar_by_order", {}).get(order_id),
            "gl_lines": list(engine.matched.get("gl_by_order", {}).get(order_id, [])),
        }, extra_pii_values=_raw_pii(order_id))

    def get_tickets(order_id: str) -> dict[str, Any]:
        if not _check_order(order_id):
            return {"error": "NOT_FOUND"}
        return mask_order_payload({
            "order_id": order_id,
            "tickets": list(engine.matched.get("tickets_by_order", {}).get(order_id, [])),
        }, extra_pii_values=_raw_pii(order_id))

    def _differences(order_id: str, o: dict[str, Any], fc: dict[str, Any]) -> dict[str, Any]:
        """Plain subtractions, so the model never does arithmetic. Holds no verdict."""
        pays = engine.matched.get("payments_for_order", {}).get(order_id, [])
        slines = engine.matched.get("settlement_lines_by_order", {}).get(order_id, [])
        paid = sum(int(p.get("amount_vnd") or 0) for p in pays if p.get("status") != "failed")
        out: dict[str, Any] = {"paid_minus_payable_vnd": paid - int(o.get("customer_payable_vnd") or 0)}
        bd = fc.get("breakdown") or {}
        if slines and fc.get("contractual_net_vnd") is not None:
            settled = sum(int(s.get("amount_vnd") or 0) for s in slines)
            fee = -sum(int(s.get("amount_vnd") or 0) for s in slines if s.get("line_type") == "payment_fee")
            out["settled_minus_contract_vnd"] = settled - int(fc["contractual_net_vnd"])
            out["fee_charged_minus_contract_vnd"] = fee - int(bd.get("processing_fee_vnd") or 0)
        return out

    def compute_expected(order_id: str) -> dict[str, Any]:
        o = _check_order(order_id)
        if not o:
            return {"error": "NOT_FOUND"}
        fc = forecast_order_entitlement(
            o,
            engine.matched.get("payments_for_order", {}).get(order_id, []),
            engine.matched.get("settlement_lines_by_order", {}).get(order_id, []),
            engine.matched.get("cod_by_order", {}).get(order_id, []),
            engine.contract_idx,
        )
        return mask_order_payload({**fc, "differences": _differences(order_id, o, fc)}, extra_pii_values=_raw_pii(order_id))

    def check_sla(order_id: str) -> dict[str, Any]:
        o = _check_order(order_id)
        if not o:
            return {"error": "NOT_FOUND"}
        from datetime import date

        fc = forecast_order_entitlement(
            o,
            engine.matched.get("payments_for_order", {}).get(order_id, []),
            engine.matched.get("settlement_lines_by_order", {}).get(order_id, []),
            engine.matched.get("cod_by_order", {}).get(order_id, []),
            engine.contract_idx,
        )
        exp_str = fc["expected_payout_date"] or fc["indicative_payout_date"]
        if not exp_str:
            return {
                "order_id": order_id,
                "cutoff_date": str(CUTOFF_DATE),
                "expected_payout_date": None,
                "grace_deadline_date": None,
                "in_grace": False,
                "is_overdue": False,
                "days_overdue": 0,
            }
        exp_d = date.fromisoformat(exp_str)
        grace_d = grace_deadline(exp_d)
        overdue = is_overdue(exp_d, CUTOFF_DATE)
        return {
            "order_id": order_id,
            "cutoff_date": str(CUTOFF_DATE),
            "expected_payout_date": fc["expected_payout_date"],
            # Set only when the provider holds the money or the payment is unconfirmed (no contract date applies).
            "indicative_payout_date": fc["indicative_payout_date"],
            "grace_deadline_date": str(grace_d),
            "in_grace": not overdue and CUTOFF_DATE <= grace_d,
            "is_overdue": overdue,
            "days_overdue": business_days_overdue(exp_d, CUTOFF_DATE),
        }

    def draft_action(order_id: str, items: list[dict[str, Any]]) -> dict[str, Any]:
        if not _check_order(order_id):
            return {"error": "NOT_FOUND"}
        draft_id = f"DRF-{uuid4().hex[:10].upper()}"
        now_iso = datetime.now(timezone.utc).isoformat()
        if conn is not None:
            conn.execute(
                "INSERT INTO agent_drafts (draft_id, merchant_id, order_id, items_json, created_at) VALUES (?, ?, ?, ?, ?)",
                (draft_id, merchant_id, order_id, json.dumps(items, ensure_ascii=False), now_iso),
            )
            conn.commit()
        return {"draft_id": draft_id, "order_id": order_id, "status": "DRAFT_SAVED", "items_count": len(items)}

    def schedule_recheck(order_id: str, recheck_date: str, note: str = "") -> dict[str, Any]:
        if not _check_order(order_id):
            return {"error": "NOT_FOUND"}
        schedule_id = f"SCH-{uuid4().hex[:10].upper()}"
        now_iso = datetime.now(timezone.utc).isoformat()
        if conn is not None:
            conn.execute(
                "INSERT INTO recheck_schedules (schedule_id, merchant_id, order_id, recheck_date, note, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (schedule_id, merchant_id, order_id, recheck_date, note, now_iso),
            )
            conn.commit()
        return {
            "schedule_id": schedule_id, "order_id": order_id, "recheck_date": recheck_date,
            # Only a date for the shop to look again. Nothing in this app runs on that day by itself.
            "status": "DATE_NOTED", "runs_automatically": False,
        }

    return {
        "get_order": get_order,
        "find_payments": find_payments,
        "find_refunds": find_refunds,
        "find_payout_lines": find_payout_lines,
        "find_cod_shipment": find_cod_shipment,
        "find_bank_lines": find_bank_lines,
        "get_books": get_books,
        "get_tickets": get_tickets,
        "compute_expected": compute_expected,
        "check_sla": check_sla,
        "draft_action": draft_action,
        "schedule_recheck": schedule_recheck,
    }
