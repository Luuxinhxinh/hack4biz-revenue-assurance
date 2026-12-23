"""5-step deterministic evidence-based matcher across orders, payments, settlements, bank, books, and cash drawer."""

from __future__ import annotations

from datetime import date, datetime
from difflib import SequenceMatcher
from typing import Any

from .calendar import add_business_days
from .non_sales import classify_bank_statement_rows, extract_period_adjustments


def _norm_name(s: str) -> str:
    return " ".join((s or "").upper().strip().split())


def _name_similarity(a: str, b: str) -> float:
    na, nb = _norm_name(a), _norm_name(b)
    if not na or not nb:
        return 0.0
    if na in nb or nb in na:
        return 1.0
    return SequenceMatcher(None, na, nb).ratio()


def build_matched_evidence(tables: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """
    Execute the 5-step evidence-based join across all 2,400 orders:
      1) settlements.bank_reference <-> bank_statement.end_to_end_id
      2) payments.provider_order_ref <-> sales_orders.channel_order_ref.strip() RESOLVED FIRST
         (detecting ORDER_MAPPING_ERROR on both OMS-mislinked source and true target orders)
      3) settlement_lines <-> payments via provider_txn_id OR (merchant_id, channel_order_ref.strip())
      4) refunds, cod_shipments, ar_subledger, gl_journal, ops_tickets, chargeback_debits
      5) 1-to-1 fuzzy matching for TRANSFER_UNMATCHED & daily cash_drawer_daily variance allocation
    """
    merchants_by_id = {m["merchant_id"]: m for m in tables["merchants"]}
    orders_by_id = {o["order_id"]: o for o in tables["sales_orders"]}

    order_refs_by_merchant: dict[str, dict[str, dict[str, Any]]] = {}
    for o in tables["sales_orders"]:
        order_refs_by_merchant.setdefault(o["merchant_id"], {})[o["channel_order_ref"]] = o

    settlements_by_id = {s["settlement_id"]: s for s in tables["settlements"]}
    settlements_by_e2e = {
        s["bank_reference"]: s for s in tables["settlements"] if s.get("bank_reference")
    }

    bank_info = classify_bank_statement_rows(
        tables["bank_statement"],
        merchants_by_id,
        settlements_by_e2e,
        order_refs_by_merchant,
    )
    payouts_by_e2e = bank_info["payouts_by_e2e"]
    period_adjustments = extract_period_adjustments(tables["settlement_lines"])

    # Step 2: Resolve payments via provider_order_ref FIRST
    payments_for_order: dict[str, list[dict[str, Any]]] = {oid: [] for oid in orders_by_id}
    oms_mislinked_payments: dict[str, list[dict[str, Any]]] = {}  # mislinked source order_id -> [payment]
    mapping_conflicts_by_order: dict[str, dict[str, Any]] = {}

    for p in tables["payments"]:
        mid = p["merchant_id"]
        oms_oid = p["order_id"]
        prov_ref = p.get("provider_order_ref", "").strip()
        ref_order = order_refs_by_merchant.get(mid, {}).get(prov_ref) if prov_ref else None
        resolved_oid = ref_order["order_id"] if ref_order else oms_oid

        p_copy = dict(p)
        p_copy["resolved_order_id"] = resolved_oid

        if resolved_oid != oms_oid:
            p_copy["is_mapping_conflict"] = True
            oms_mislinked_payments.setdefault(oms_oid, []).append(p_copy)
            payments_for_order.setdefault(resolved_oid, []).append(p_copy)
            mapping_conflicts_by_order[oms_oid] = {
                "role": "mislinked_source",
                "payment": p_copy,
                "partner_order_id": resolved_oid,
            }
            mapping_conflicts_by_order[resolved_oid] = {
                "role": "true_target",
                "payment": p_copy,
                "partner_order_id": oms_oid,
            }
        else:
            p_copy["is_mapping_conflict"] = False
            payments_for_order.setdefault(resolved_oid, []).append(p_copy)

    # "The first capture" means first in time, whatever order the rows arrive in.
    for plist in payments_for_order.values():
        plist.sort(key=lambda p: (p.get("completed_at") or p["initiated_at"], p["payment_id"]))

    # Map provider_txn_id -> resolved_order_id
    txn_to_order: dict[str, str] = {}
    for oid, plist in payments_for_order.items():
        for p in plist:
            if p.get("provider_txn_id"):
                txn_to_order[p["provider_txn_id"]] = oid

    # Step 3: Link non-adjustment settlement_lines to resolved orders
    settlement_lines_by_order: dict[str, list[dict[str, Any]]] = {oid: [] for oid in orders_by_id}
    for sl in tables["settlement_lines"]:
        if sl["line_type"] == "adjustment" and not sl["channel_order_ref"]:
            continue
        mid = sl["merchant_id"]
        txn_id = (sl.get("provider_txn_id") or "").strip()
        ref = sl["channel_order_ref"]
        oid = txn_to_order.get(txn_id)
        if not oid and ref:
            o = order_refs_by_merchant.get(mid, {}).get(ref)
            if o:
                oid = o["order_id"]
        if oid:
            sl_copy = dict(sl)
            stl = settlements_by_id.get(sl["settlement_id"], {})
            e2e = stl.get("bank_reference", "")
            sl_copy["settlement_date"] = stl.get("settlement_date", "")
            sl_copy["bank_reference"] = e2e
            sl_copy["bank_landed"] = e2e in payouts_by_e2e
            sl_copy["statement_line_id"] = payouts_by_e2e[e2e]["statement_line_id"] if e2e in payouts_by_e2e else None
            settlement_lines_by_order[oid].append(sl_copy)

    # Step 4: Link refunds, cod_shipments, ar_subledger, gl_journal, ops_tickets
    refunds_by_order: dict[str, list[dict[str, Any]]] = {}
    for r in tables["refunds"]:
        refunds_by_order.setdefault(r["order_id"], []).append(r)

    cod_by_order: dict[str, list[dict[str, Any]]] = {}
    for c in tables["cod_shipments"]:
        cod_by_order.setdefault(c["order_id"], []).append(c)

    ar_by_order = {a["order_id"]: a for a in tables["ar_subledger"]}

    gl_by_order: dict[str, list[dict[str, Any]]] = {}
    for g in tables["gl_journal"]:
        gl_by_order.setdefault(g["order_id"], []).append(g)

    tickets_by_order: dict[str, list[dict[str, Any]]] = {}
    for t in tables["ops_tickets"]:
        tickets_by_order.setdefault(t["order_id"], []).append(t)

    # Step 5a: Strict single-candidate 1-to-1 matcher for TRANSFER_UNMATCHED (R14)
    from .params import get_param

    transfer_window_bd = int(get_param("transfer_match_window_bd"))
    transfer_matches: dict[str, dict[str, Any]] = {}
    ambiguous_transfer_candidates: dict[str, list[dict[str, Any]]] = {}
    used_bank_ids: set[str] = set()

    for oid, o in orders_by_id.items():
        plist = payments_for_order.get(oid, [])
        pending_tr = [p for p in plist if p["method_code"] == "TRANSFER" and p["status"] == "pending"]
        if not pending_tr:
            continue
        mid = o["merchant_id"]
        o_date = datetime.fromisoformat(o["order_time"]).date()
        max_date = add_business_days(o_date, transfer_window_bd)
        payer = pending_tr[0].get("payer_name", "")
        cands: list[tuple[float, dict[str, Any]]] = []
        for b in bank_info["direct_transfers_by_merchant"].get(mid, []):
            b_date = date.fromisoformat(b["booking_date"])
            if b["amount_vnd"] == o["customer_payable_vnd"] and o_date <= b_date <= max_date:
                sim = _name_similarity(payer, b.get("counterparty", ""))
                date_bonus = 0.2 if b_date == o_date else 0.1
                score = round(sim + date_bonus, 4)
                cands.append((score, b))
        if len(cands) == 1:
            score, b = cands[0]
            if b["statement_line_id"] not in used_bank_ids:
                used_bank_ids.add(b["statement_line_id"])
                transfer_matches[oid] = {"bank_row": b, "match_score": min(1.0, score)}
        elif len(cands) >= 2:
            ambiguous_transfer_candidates[oid] = [
                {
                    "statement_line_id": b["statement_line_id"],
                    "booking_date": b["booking_date"],
                    "amount_vnd": b["amount_vnd"],
                    "counterparty": b.get("counterparty"),
                    "name_similarity_note": round(score, 4),
                }
                for score, b in cands
            ]

    # An offset has no order and no date of its own: it belongs to the day the payout was settled.
    for adjustments in period_adjustments.values():
        for adj in adjustments:
            adj["settlement_date"] = settlements_by_id.get(adj["settlement_id"], {}).get("settlement_date", "")

    # Step 5b: Cash drawer shortage attribution (R14 — no max-order/order_id tie-break)
    # Assign to an order ONLY when there is exactly 1 CASH order on (merchant_id, business_date).
    # Otherwise keep at merchant-day level in unassigned_cash_shortages_by_merchant for human review.
    cash_orders_by_m_date: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for oid, o in orders_by_id.items():
        plist = payments_for_order.get(oid, [])
        if any(p["method_code"] == "CASH" and p["status"] == "success" for p in plist):
            bdate = o["order_time"][:10]
            cash_orders_by_m_date.setdefault((o["merchant_id"], bdate), []).append(o)

    cash_short_by_order: dict[str, dict[str, Any]] = {}
    unassigned_cash_shortages_by_merchant: dict[str, list[dict[str, Any]]] = {}
    for cd in tables["cash_drawer_daily"]:
        if cd["variance_vnd"] < 0:
            cands = cash_orders_by_m_date.get((cd["merchant_id"], cd["business_date"]), [])
            if len(cands) == 1:
                cash_short_by_order[cands[0]["order_id"]] = cd
            else:
                unassigned_cash_shortages_by_merchant.setdefault(cd["merchant_id"], []).append({
                    **cd,
                    "candidate_order_ids": sorted(o["order_id"] for o in cands),
                    "needs_human_review": True,
                })

    return {
        "merchants_by_id": merchants_by_id,
        "orders_by_id": orders_by_id,
        "payments_for_order": payments_for_order,
        "oms_mislinked_payments": oms_mislinked_payments,
        "mapping_conflicts_by_order": mapping_conflicts_by_order,
        "settlements_by_id": settlements_by_id,
        "settlement_lines_by_order": settlement_lines_by_order,
        "refunds_by_order": refunds_by_order,
        "cod_by_order": cod_by_order,
        "ar_by_order": ar_by_order,
        "gl_by_order": gl_by_order,
        "tickets_by_order": tickets_by_order,
        "chargebacks_by_order_id": bank_info["chargebacks_by_order_id"],
        "transfer_matches": transfer_matches,
        "ambiguous_transfer_candidates": ambiguous_transfer_candidates,
        "cash_short_by_order": cash_short_by_order,
        "unassigned_cash_shortages_by_merchant": unassigned_cash_shortages_by_merchant,
        "non_sales_by_merchant": bank_info["non_sales_by_merchant"],
        "period_adjustments_by_merchant": period_adjustments,
        "bank_classified_rows": bank_info["classified_rows"],
    }
