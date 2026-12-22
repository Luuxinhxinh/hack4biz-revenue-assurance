"""Deterministic Appendix A forecasting & 22-code root-cause classifier."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from .calendar import (
    CUTOFF_DATE,
    business_days_overdue,
    explain_payout_date,
    grace_deadline,
    is_overdue,
)
from .contracts import (
    compute_contractual_breakdown,
    compute_processing_fee,
    find_effective_contracts,
    previous_contract,
    select_contract_and_rail,
)

PRIORITY_TIER_MAP = {
    "DUPLICATE_CAPTURE": "P0",
    "CANCEL_NOT_REFUNDED": "P0",
    "CHARGEBACK": "P1",
    "COD_NOT_REMITTED": "P1",
    "SETTLEMENT_LATE": "P1",
    "PROVIDER_HOLD": "P1",
    "FEE_OVERCHARGE": "P1",
    "SHIPPING_OMITTED": "P1",
    "PAYOUT_NETTING": "P1",
    "FALSE_PAYMENT_SUCCESS": "P1",
    "PARTIAL_PAYMENT": "P1",
    "CASH_DRAWER_SHORT": "P1",
    "ORDER_MAPPING_ERROR": "P2",
    "TRANSFER_UNMATCHED": "P2",
    "REFUND_NOT_SYNCED": "P3",
    "FEE_NOT_ACCRUED": "P3",
    "STALE_FEE_SCHEDULE": "P3",
    "PLATFORM_SUBSIDY_MISSING": "P3",
    "COMMISSION_NOT_ACCRUED": "P3",
    "WITHHOLDING_NOT_ACCRUED": "P3",
    "IN_TRANSIT": "NONE",
    "NONE": "NONE",
}

BOOK_MODIFICATION_CODES = {
    "DUPLICATE_CAPTURE",
    "CANCEL_NOT_REFUNDED",
    "CHARGEBACK",
    "REFUND_NOT_SYNCED",
    "FALSE_PAYMENT_SUCCESS",
    "PARTIAL_PAYMENT",
    "CASH_DRAWER_SHORT",
    "ORDER_MAPPING_ERROR",
    "TRANSFER_UNMATCHED",
    "FEE_NOT_ACCRUED",
    "STALE_FEE_SCHEDULE",
    "PLATFORM_SUBSIDY_MISSING",
    "COMMISSION_NOT_ACCRUED",
    "WITHHOLDING_NOT_ACCRUED",
}


def _settlement_summary(slines: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize settlement lines for one order."""
    sale_vnd = sum(s["amount_vnd"] for s in slines if s["line_type"] == "sale")
    subsidy_vnd = sum(s["amount_vnd"] for s in slines if s["line_type"] == "platform_subsidy")
    payment_fee_vnd = sum(-s["amount_vnd"] for s in slines if s["line_type"] == "payment_fee")
    commission_vnd = sum(-s["amount_vnd"] for s in slines if s["line_type"] == "commission")
    withholding_vnd = sum(-s["amount_vnd"] for s in slines if s["line_type"] == "withholding")
    shipping_fee_vnd = sum(-s["amount_vnd"] for s in slines if s["line_type"] == "shipping_fee")
    refund_vnd = sum(-s["amount_vnd"] for s in slines if s["line_type"] == "refund")
    penalty_vnd = sum(-s["amount_vnd"] for s in slines if s["line_type"] == "penalty")
    net_settled_vnd = sum(s["amount_vnd"] for s in slines)
    bank_landed = any(s.get("bank_landed") for s in slines)
    settlement_dates = sorted({s["settlement_date"] for s in slines if s.get("settlement_date")})
    return {
        "has_lines": len(slines) > 0,
        "sale_vnd": sale_vnd,
        "subsidy_vnd": subsidy_vnd,
        "payment_fee_vnd": payment_fee_vnd,
        "commission_vnd": commission_vnd,
        "withholding_vnd": withholding_vnd,
        "shipping_fee_vnd": shipping_fee_vnd,
        "refund_vnd": refund_vnd,
        "penalty_vnd": penalty_vnd,
        "net_settled_vnd": net_settled_vnd,
        "bank_landed": bank_landed,
        "first_settlement_date": settlement_dates[0] if settlement_dates else None,
        "settlement_ids": sorted({s["settlement_id"] for s in slines}),
        "statement_line_ids": sorted({s["statement_line_id"] for s in slines if s.get("statement_line_id")}),
    }


def forecast_order_entitlement(
    order: dict[str, Any],
    payments: list[dict[str, Any]],
    slines: list[dict[str, Any]],
    cod_shipments: list[dict[str, Any]],
    contract_idx: dict[tuple[str, str, str], list[dict[str, Any]]],
    practice_mode: bool = False,
) -> dict[str, Any]:
    """
    Compute Appendix A contractual_net_vnd and expected_payout_date for one order.
    In practice_mode=True:
      - Returns (None, None) when there is no successful capture or carrier-confirmed COD collection.
      - Returns (None, expected_payout_date) when card rail is ambiguous (fee matches neither DOM nor INT).
    In practice_mode=False (MVP mode):
      - Falls back to CARD_DOM when card rail is ambiguous (rail_assumed=True).
      - Without a successful capture or confirmed COD, Appendix A gives no expected_payout_date. The date the
        money would have arrived is returned separately as indicative_payout_date, for internal follow-up only.
    """
    mid = order["merchant_id"]
    success_pays = [p for p in payments if p["status"] in ("success", "collected_by_carrier")]
    # Pick primary payment (earliest success/collected, else first payment if any)
    primary_pay = success_pays[0] if success_pays else (payments[0] if payments else None)
    stl_sum = _settlement_summary(slines)

    if not primary_pay:
        return {
            "eligible_for_payout": False,
            "contract_id": None,
            "rail_code": None,
            "rail_assumed": False,
            "contractual_net_vnd": None,
            "expected_payout_date": None,
            "indicative_payout_date": None,
            "payout_date_basis": None,
            "grace_deadline_date": None,
            "txn_timestamp": None,
            "breakdown": None,
        }

    is_cod = primary_pay["method_code"] == "COD"
    has_confirmed_collection = (
        any(p["status"] == "success" for p in payments)
        or (is_cod and (primary_pay["status"] == "collected_by_carrier" or any(c["delivered_at"] for c in cod_shipments)))
    )

    if practice_mode and not has_confirmed_collection:
        return {
            "eligible_for_payout": False,
            "contract_id": None,
            "rail_code": None,
            "rail_assumed": False,
            "contractual_net_vnd": None,
            "expected_payout_date": None,
            "indicative_payout_date": None,
            "payout_date_basis": None,
            "grace_deadline_date": None,
            "txn_timestamp": None,
            "breakdown": None,
        }

    txn_ts = order["order_time"] if is_cod else (primary_pay.get("completed_at") or primary_pay["initiated_at"])
    txn_date = txn_ts[:10]
    candidates = find_effective_contracts(
        contract_idx, mid, primary_pay["provider_code"], primary_pay["method_code"], txn_date
    )

    # Determine actual processing fee for Card Rail selection
    actual_fee: int | None = None
    if stl_sum["has_lines"] and stl_sum["payment_fee_vnd"] > 0:
        # If duplicate capture, divide settled fee or check primary payment fee
        actual_fee = primary_pay["fee_vnd"] if len(success_pays) > 1 else stl_sum["payment_fee_vnd"]
    elif primary_pay["fee_vnd"] > 0:
        actual_fee = primary_pay["fee_vnd"]

    contract, rail_code, rail_assumed = select_contract_and_rail(
        candidates,
        order["customer_payable_vnd"],
        actual_fee,
        practice_mode=practice_mode,
    )

    # Expected payout date uses SLA & cutoff from effective contract (even if card rail fee is ambiguous)
    date_contract = contract or (candidates[0] if candidates else None)
    basis: dict[str, Any] | None = None
    if date_contract:
        sla_days = 7 if is_cod else date_contract["sla_business_days"]
        basis = {
            "start_event": "ORDER_PLACED" if is_cod else "PAYMENT_COMPLETED",
            **explain_payout_date(txn_ts, date_contract["cutoff_hour"], sla_days),
        }
    payout_date = basis["payout_date"] if basis else None
    dates = {
        "expected_payout_date": payout_date if has_confirmed_collection else None,
        "indicative_payout_date": None if has_confirmed_collection else payout_date,
        "payout_date_basis": basis,
        "grace_deadline_date": basis["grace_deadline_date"] if basis else None,
    }

    if contract is None:
        return {
            "eligible_for_payout": has_confirmed_collection,
            "contract_id": None,
            "rail_code": None,
            "rail_assumed": rail_assumed,
            "contractual_net_vnd": None,
            **dates,
            "txn_timestamp": txn_ts,
            "breakdown": None,
        }

    paid_override = primary_pay["amount_vnd"] if primary_pay["status"] == "partial" else None
    breakdown = compute_contractual_breakdown(order, contract, customer_paid_override=paid_override)
    return {
        "eligible_for_payout": has_confirmed_collection,
        "contract_id": breakdown["contract_id"],
        "rail_code": breakdown["rail_code"],
        "rail_assumed": rail_assumed,
        "contractual_net_vnd": breakdown["contractual_net_vnd"],
        **dates,
        "txn_timestamp": txn_ts,
        "breakdown": breakdown,
    }


def classify_order(
    order: dict[str, Any],
    matched: dict[str, Any],
    contract_idx: dict[tuple[str, str, str], list[dict[str, Any]]],
    root_causes_by_code: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Classify a single order across all 22 root_cause_code values using strict deterministic precedence."""
    oid = order["order_id"]
    payments = matched["payments_for_order"].get(oid, [])
    mislinked_src = matched["oms_mislinked_payments"].get(oid, [])
    mapping_conflict = matched["mapping_conflicts_by_order"].get(oid)
    slines = matched["settlement_lines_by_order"].get(oid, [])
    refunds = matched["refunds_by_order"].get(oid, [])
    cods = matched["cod_by_order"].get(oid, [])
    ar = matched["ar_by_order"].get(oid, {})
    gls = matched["gl_by_order"].get(oid, [])
    tickets = matched["tickets_by_order"].get(oid, [])
    chargebacks = matched["chargebacks_by_order_id"].get(oid, [])
    transfer_match = matched["transfer_matches"].get(oid)
    cash_short = matched["cash_short_by_order"].get(oid)

    forecast = forecast_order_entitlement(
        order, payments, slines, cods, contract_idx, practice_mode=False
    )
    stl_sum = _settlement_summary(slines)
    bd = forecast["breakdown"]
    contractual_net = forecast["contractual_net_vnd"] or 0
    # Held payments have no contract date, only an internal one to chase the provider by.
    exp_date_str = forecast["expected_payout_date"] or forecast["indicative_payout_date"]
    exp_date = date.fromisoformat(exp_date_str) if exp_date_str else None

    success_pays = [p for p in payments if p["status"] == "success"]
    is_cash = any(p["method_code"] == "CASH" for p in payments)
    is_cod = any(p["method_code"] == "COD" for p in payments) or len(cods) > 0
    is_transfer = any(p["method_code"] == "TRANSFER" for p in payments)

    # Money the merchant really has: payout or till cash, plus matched transfers, less chargebacks and shortages.
    if is_cash:
        actual_received_vnd = ar.get("cash_booked_vnd", 0) - (abs(cash_short["variance_vnd"]) if cash_short else 0)
    else:
        actual_received_vnd = stl_sum["net_settled_vnd"] - sum(abs(c["amount_vnd"]) for c in chargebacks)
        if transfer_match and not stl_sum["has_lines"]:
            actual_received_vnd += transfer_match["bank_row"]["amount_vnd"]

    root_code = "NONE"
    open_exposure = 0
    reason_detail = ""
    proposed_action = "No action required."
    modifies_books = False
    action_amount = 0

    # --- Strict 16-step precedence ---
    # 1. ORDER_MAPPING_ERROR
    if mapping_conflict is not None:
        root_code = "ORDER_MAPPING_ERROR"
        role = mapping_conflict["role"]
        partner = mapping_conflict["partner_order_id"]
        pay = mapping_conflict["payment"]
        modifies_books = True
        if role == "mislinked_source":
            open_exposure = order["customer_payable_vnd"]
            action_amount = pay["amount_vnd"]
            reason_detail = (
                f"OMS linked {pay['payment_id']} ({pay['amount_vnd']:,} VND) to {oid}, "
                f"but gateway provider_order_ref={pay['provider_order_ref']} maps to {partner}."
            )
            proposed_action = (
                f"Re-link {pay['payment_id']} to {partner}, reopen AR on {oid} "
                f"({order['customer_payable_vnd']:,} VND), and investigate missing collection."
            )
        else:
            open_exposure = 0
            action_amount = pay["amount_vnd"]
            reason_detail = (
                f"Payment {pay['payment_id']} ({pay['amount_vnd']:,} VND) actually paid {oid} "
                f"(confirmed via provider_order_ref={pay['provider_order_ref']}), "
                f"but OMS misallocated it to {partner}, leaving {oid} AR open."
            )
            proposed_action = (
                f"Re-allocate settlement & bank credit from {partner} to close {oid} AR ({pay['amount_vnd']:,} VND)."
            )

    # 2. DUPLICATE_CAPTURE
    elif len(success_pays) >= 2:
        root_code = "DUPLICATE_CAPTURE"
        modifies_books = True
        excess = max(0, stl_sum["net_settled_vnd"] - contractual_net) if stl_sum["has_lines"] else sum(p["net_vnd"] for p in success_pays[1:])
        open_exposure = -excess
        # The customer gets back what was charged twice; the gateway fee is a separate matter.
        action_amount = sum(p["amount_vnd"] for p in success_pays[1:])
        reason_detail = (
            f"{len(success_pays)} successful captures ({', '.join(p['payment_id'] for p in success_pays)}) "
            f"for one order; settled {stl_sum['net_settled_vnd']:,} VND vs contractual net {contractual_net:,} VND."
        )
        proposed_action = (
            f"Refund/void duplicate capture ({action_amount:,} VND) to customer and accrue payable on GL 3387."
        )

    # 3. CANCEL_NOT_REFUNDED
    elif order["fulfillment_status"] == "cancelled" and len(success_pays) >= 1 and len(refunds) == 0:
        root_code = "CANCEL_NOT_REFUNDED"
        modifies_books = True
        held_amt = stl_sum["net_settled_vnd"] if stl_sum["has_lines"] else success_pays[0]["net_vnd"]
        open_exposure = -held_amt
        action_amount = sum(p["amount_vnd"] for p in success_pays)
        reason_detail = (
            f"Order cancelled ({order['cancelled_at'][:10]}) yet payment {success_pays[0]['payment_id']} "
            f"captured {success_pays[0]['amount_vnd']:,} VND with 0 refunds."
        )
        proposed_action = (
            f"Initiate customer refund ({action_amount:,} VND; net settled {held_amt:,} VND) "
            f"and reverse revenue/VAT on GL."
        )

    # 4. CHARGEBACK
    elif len(chargebacks) > 0:
        root_code = "CHARGEBACK"
        modifies_books = True
        cb_debit = sum(abs(c["amount_vnd"]) for c in chargebacks)
        open_exposure = cb_debit
        action_amount = cb_debit
        reason_detail = (
            f"Settled card order debited {cb_debit:,} VND on bank statement "
            f"({', '.join(c['statement_line_id'] for c in chargebacks)}) after payout."
        )
        proposed_action = (
            f"Compile delivery & invoice dossier for card-scheme dispute within deadline; provision {cb_debit:,} VND."
        )

    # 5. REFUND_NOT_SYNCED
    elif (len(refunds) > 0 or stl_sum["refund_vnd"] > 0) and (
        ar.get("revenue_511_vnd", 0) > 0 and ar.get("open_ar_vnd", 0) == 0 and order["oms_payment_status"] == "paid"
    ):
        root_code = "REFUND_NOT_SYNCED"
        modifies_books = True
        ref_amt = sum(r["amount_vnd"] for r in refunds) or stl_sum["refund_vnd"]
        open_exposure = 0
        action_amount = ref_amt
        reason_detail = (
            f"Provider completed refund of {ref_amt:,} VND and deducted payout, "
            f"but OMS status remains '{order['oms_payment_status']}' and GL 511/3331 was never reversed."
        )
        proposed_action = f"Post refund reversal (GL 511 / 3331) for {ref_amt:,} VND and reconcile non-refundable gateway fee."

    # 6. FALSE_PAYMENT_SUCCESS
    elif (
        (len(payments) == 0 or all(p["status"] == "failed" for p in payments))
        and not mislinked_src
        and (order["oms_payment_status"] == "paid" or ar.get("bank_booked_vnd", 0) > 0 or ar.get("cash_booked_vnd", 0) > 0)
        and not stl_sum["has_lines"]
    ):
        root_code = "FALSE_PAYMENT_SUCCESS"
        modifies_books = True
        open_exposure = order["customer_payable_vnd"]
        action_amount = open_exposure
        reason_detail = (
            f"OMS marked order paid and books recorded receipt, but payment gateway shows no successful capture "
            f"and no bank/settlement inflow exists."
        )
        proposed_action = (
            f"Verify POS terminal log; reopen AR ({open_exposure:,} VND) to collect from customer or write off."
        )

    # 7. PARTIAL_PAYMENT
    elif any(p["status"] == "partial" for p in payments):
        root_code = "PARTIAL_PAYMENT"
        modifies_books = True
        paid_amt = sum(p["amount_vnd"] for p in payments if p["status"] == "partial")
        short_amt = max(0, order["customer_payable_vnd"] - paid_amt)
        open_exposure = short_amt
        action_amount = short_amt
        reason_detail = (
            f"Delivered order collected only {paid_amt:,} VND out of {order['customer_payable_vnd']:,} VND payable."
        )
        proposed_action = f"Collect remaining {short_amt:,} VND from customer or approve discount adjustment."

    # 8. TRANSFER_UNMATCHED
    elif is_transfer and any(p["status"] == "pending" for p in payments) and transfer_match is not None:
        root_code = "TRANSFER_UNMATCHED"
        modifies_books = True
        b = transfer_match["bank_row"]
        open_exposure = 0
        action_amount = b["amount_vnd"]
        reason_detail = (
            f"Transfer payment pending in OMS, matched to bank credit {b['statement_line_id']} "
            f"({b['amount_vnd']:,} VND on {b['booking_date']}, score {transfer_match['match_score']:.2f})."
        )
        proposed_action = f"Link {b['statement_line_id']} to {oid} and close AR ({b['amount_vnd']:,} VND). Do not re-bill buyer."

    # 9. PROVIDER_HOLD vs IN_TRANSIT
    elif any(p["status"] == "held" for p in payments):
        if exp_date and is_overdue(exp_date, CUTOFF_DATE, 1):
            root_code = "PROVIDER_HOLD"
            open_exposure = contractual_net
            action_amount = contractual_net
            reason_detail = (
                f"Capture held by {payments[0]['provider_code']} past expected payout {exp_date_str} + 1 BD grace "
                f"(reason: {payments[0].get('failure_reason') or 'provider review'})."
            )
            proposed_action = f"Submit fulfillment/KYC evidence to release {contractual_net:,} VND."
        else:
            root_code = "IN_TRANSIT"
            open_exposure = 0
            reason_detail = f"Held transaction still within SLA + grace window ({exp_date_str}). Wait & monitor."
            proposed_action = "No action, wait until grace deadline expires."

    # 10. Unpaid COD / Gateway -> IN_TRANSIT vs COD_NOT_REMITTED / SETTLEMENT_LATE
    elif not is_cash and not stl_sum["has_lines"] and (
        len(success_pays) >= 1 or (is_cod and (any(p["status"] == "collected_by_carrier" for p in payments) or len(cods) > 0))
    ):
        if exp_date and not is_overdue(exp_date, CUTOFF_DATE, 1):
            root_code = "IN_TRANSIT"
            open_exposure = 0
            reason_detail = (
                f"Expected payout {exp_date_str} + 1 BD grace ({grace_deadline(exp_date, 1).isoformat()}) "
                f"has not passed at cut-off 2026-12-02."
            )
            proposed_action = f"No action needed — wait until {grace_deadline(exp_date, 1).isoformat()}."
        elif is_cod:
            root_code = "COD_NOT_REMITTED"
            open_exposure = contractual_net
            action_amount = contractual_net
            ov_days = business_days_overdue(exp_date, CUTOFF_DATE, 1) if exp_date else 0
            carrier = cods[0]["carrier"] if cods else payments[0]["provider_code"]
            reason_detail = (
                f"COD collected by {carrier}, expected {exp_date_str} (grace ended {grace_deadline(exp_date, 1).isoformat() if exp_date else ''}), "
                f"{ov_days} BD overdue at 2026-12-02. Net after carrier fee = {contractual_net:,} VND."
            )
            proposed_action = f"Send masked COD remittance claim to {carrier} for {contractual_net:,} VND."
        else:
            root_code = "SETTLEMENT_LATE"
            open_exposure = contractual_net
            action_amount = contractual_net
            ov_days = business_days_overdue(exp_date, CUTOFF_DATE, 1) if exp_date else 0
            reason_detail = (
                f"Successful capture on {payments[0]['provider_code']} unpaid after expected {exp_date_str} + grace "
                f"({ov_days} BD overdue)."
            )
            proposed_action = f"Open settlement trace with {payments[0]['provider_code']} for {contractual_net:,} VND."

    # 11. PAYOUT_NETTING (unwarranted late-delivery penalty despite on-time delivery)
    elif stl_sum["penalty_vnd"] > 0 and order.get("delivered_at") and order.get("promise_deliver_by") and order["delivered_at"] <= order["promise_deliver_by"]:
        root_code = "PAYOUT_NETTING"
        open_exposure = stl_sum["penalty_vnd"]
        action_amount = open_exposure
        reason_detail = (
            f"Marketplace deducted penalty of {open_exposure:,} VND despite on-time delivery "
            f"({order['delivered_at'][:16]} <= promise {order['promise_deliver_by'][:16]})."
        )
        proposed_action = f"Dispute penalty with timestamp proof to recover {open_exposure:,} VND."

    # 12. SHIPPING_OMITTED
    elif (
        stl_sum["has_lines"]
        and order["shipping_customer_vnd"] > 0
        and bd is not None
        and stl_sum["sale_vnd"] == bd["seller_basis_vnd"]
    ):
        root_code = "SHIPPING_OMITTED"
        open_exposure = order["shipping_customer_vnd"]
        action_amount = open_exposure
        reason_detail = (
            f"Buyer paid {order['customer_payable_vnd']:,} VND (incl. {open_exposure:,} VND shipping), "
            f"but settlement sale line credited only {stl_sum['sale_vnd']:,} VND."
        )
        proposed_action = f"Claim omitted customer shipping fee ({open_exposure:,} VND) from payment provider."

    # 13. FEE_OVERCHARGE
    elif (
        bd is not None
        and (
            (stl_sum["has_lines"] and stl_sum["payment_fee_vnd"] > bd["processing_fee_vnd"])
            or (not stl_sum["has_lines"] and payments and payments[0]["fee_vnd"] > bd["processing_fee_vnd"])
        )
    ):
        root_code = "FEE_OVERCHARGE"
        charged_fee = stl_sum["payment_fee_vnd"] if stl_sum["has_lines"] else payments[0]["fee_vnd"]
        overcharge = charged_fee - bd["processing_fee_vnd"]
        open_exposure = overcharge
        action_amount = overcharge
        reason_detail = (
            f"Charged processing fee {charged_fee:,} VND exceeds effective contract fee "
            f"{bd['processing_fee_vnd']:,} VND ({bd['contract_id']})."
        )
        proposed_action = f"Split contractual fee vs excess and claim {overcharge:,} VND overcharge from provider."

    # 14. CASH_DRAWER_SHORT
    elif cash_short is not None:
        root_code = "CASH_DRAWER_SHORT"
        modifies_books = True
        short_amt = abs(cash_short["variance_vnd"])
        open_exposure = short_amt
        action_amount = short_amt
        reason_detail = (
            f"Daily till count on {cash_short['business_date']} short by {short_amt:,} VND "
            f"(expected {cash_short['expected_cash_vnd']:,} vs counted {cash_short['counted_cash_vnd']:,}); "
            f"this was the only cash order that day."
        )
        proposed_action = f"Verify cashier shift log for {cash_short['business_date']} and recover/record {short_amt:,} VND shortage."

    # 15. Bookkeeping-only discrepancies (exposure == 0, is_exception == 1)
    elif bd is not None and stl_sum["has_lines"]:
        # 15a. STALE_FEE_SCHEDULE: settled at the current contract fee, booked at the fee it replaced
        history = (
            previous_contract(
                contract_idx, order["merchant_id"], payments[0]["provider_code"], payments[0]["method_code"],
                bd["contract_id"],
            )
            if payments
            else None
        )
        old_fee = compute_processing_fee(bd["customer_paid_vnd"], history[1]) if history else None
        if (
            old_fee
            and old_fee < bd["processing_fee_vnd"] == stl_sum["payment_fee_vnd"]
            and ar.get("fee_booked_vnd", 0) == old_fee
            and ar.get("open_ar_vnd", 0) > 0
        ):
            root_code = "STALE_FEE_SCHEDULE"
            modifies_books = True
            diff = bd["processing_fee_vnd"] - old_fee
            action_amount = diff
            current, previous = history
            prov, since = payments[0]["provider_code"], current["effective_from"]
            reason_detail = (
                f"{prov} fee changed on {since} (contract {previous['contract_id']} -> {current['contract_id']}); "
                f"settlement correctly charged {bd['processing_fee_vnd']:,} VND, "
                f"but books accrued the previous fee {old_fee:,} VND leaving {diff:,} VND open AR."
            )
            proposed_action = f"Update internal {prov} fee schedule from {since} and accrue {diff:,} VND to GL 642."

        # 15b. PLATFORM_SUBSIDY_MISSING
        elif order["discount_platform_vnd"] > 0 and stl_sum["subsidy_vnd"] > 0 and ar.get("liability_3387_vnd", 0) > 0:
            root_code = "PLATFORM_SUBSIDY_MISSING"
            modifies_books = True
            action_amount = ar["liability_3387_vnd"]
            reason_detail = (
                f"Settlement included {stl_sum['subsidy_vnd']:,} VND platform subsidy, but books parked "
                f"{ar['liability_3387_vnd']:,} VND in GL 3387 instead of recognizing subsidy revenue."
            )
            proposed_action = f"Reclassify {ar['liability_3387_vnd']:,} VND from GL 3387 to subsidy revenue (GL 511)."

        # 15c. FEE_NOT_ACCRUED
        elif bd["processing_fee_vnd"] > 0 and stl_sum["payment_fee_vnd"] == bd["processing_fee_vnd"] and ar.get("fee_booked_vnd", 0) < bd["processing_fee_vnd"] and ar.get("open_ar_vnd", 0) > 0:
            root_code = "FEE_NOT_ACCRUED"
            modifies_books = True
            diff = bd["processing_fee_vnd"] - ar.get("fee_booked_vnd", 0)
            action_amount = diff
            reason_detail = (
                f"Settlement deducted contractual processing fee ({bd['processing_fee_vnd']:,} VND) and net cash arrived, "
                f"but GL 642 omitted fee leaving {diff:,} VND open AR."
            )
            proposed_action = f"Accrue {diff:,} VND gateway fee on GL 642 and clear AR 131. Do not claim provider."

        # 15d. COMMISSION_NOT_ACCRUED
        elif bd["commission_vnd"] > 0 and stl_sum["commission_vnd"] == bd["commission_vnd"] and ar.get("commission_booked_vnd", 0) < bd["commission_vnd"] and ar.get("open_ar_vnd", 0) > 0:
            root_code = "COMMISSION_NOT_ACCRUED"
            modifies_books = True
            diff = bd["commission_vnd"] - ar.get("commission_booked_vnd", 0)
            action_amount = diff
            reason_detail = (
                f"Marketplace commission ({bd['commission_vnd']:,} VND) matches contract and settled cleanly, "
                f"but GL 6422 omitted commission leaving {diff:,} VND open AR."
            )
            proposed_action = f"Accrue {diff:,} VND commission on GL 6422 and close AR 131."

        # 15e. WITHHOLDING_NOT_ACCRUED
        elif bd["withholding_vnd"] > 0 and stl_sum["withholding_vnd"] == bd["withholding_vnd"] and ar.get("withholding_booked_vnd", 0) < bd["withholding_vnd"] and ar.get("open_ar_vnd", 0) > 0:
            root_code = "WITHHOLDING_NOT_ACCRUED"
            modifies_books = True
            diff = bd["withholding_vnd"] - ar.get("withholding_booked_vnd", 0)
            action_amount = diff
            reason_detail = (
                f"Simulated contract withholding ({bd['withholding_vnd']:,} VND) matches payout line, "
                f"but GL 811 omitted deduction leaving {diff:,} VND open AR."
            )
            proposed_action = f"Accrue {diff:,} VND payout withholding on GL 811 (sandbox contract term) and close AR 131."

    # Build final metadata & audit trail
    rc_meta = root_causes_by_code[root_code]
    is_exc = bool(rc_meta["is_exception"])
    requires_dual = bool(is_exc and (abs(action_amount) > 1_000_000 or modifies_books))

    ov_bd = business_days_overdue(exp_date, CUTOFF_DATE, 1) if (exp_date and root_code in ("COD_NOT_REMITTED", "SETTLEMENT_LATE", "PROVIDER_HOLD")) else 0

    audit_ids = {
        "order_id": oid,
        "contract_id": forecast["contract_id"],
        "payment_ids": [p["payment_id"] for p in payments],
        "mislinked_payment_ids": [p["payment_id"] for p in mislinked_src],
        "shipment_ids": [c["shipment_id"] for c in cods],
        "refund_ids": [r["refund_id"] for r in refunds],
        "settlement_ids": stl_sum["settlement_ids"],
        "statement_line_ids": stl_sum["statement_line_ids"] + [c["statement_line_id"] for c in chargebacks] + ([transfer_match["bank_row"]["statement_line_id"]] if transfer_match else []),
        "journal_ids": sorted({g["journal_id"] for g in gls}),
        "ticket_ids": [t["ticket_id"] for t in tickets],
    }

    return {
        "order_id": oid,
        "merchant_id": order["merchant_id"],
        "channel_code": order["channel_code"],
        "channel_order_ref": order["channel_order_ref"],
        "order_time": order["order_time"],
        "fulfillment_status": order["fulfillment_status"],
        "provider_code": payments[0]["provider_code"] if payments else (cods[0]["carrier"] if cods else None),
        "method_code": payments[0]["method_code"] if payments else ("COD" if cods else None),
        "rail_code": forecast["rail_code"],
        "rail_assumed": forecast["rail_assumed"],
        "gmv_vnd": order["gmv_vnd"],
        "customer_payable_vnd": order["customer_payable_vnd"],
        "contractual_net_vnd": forecast["contractual_net_vnd"],
        "actual_settled_vnd": actual_received_vnd,
        "expected_payout_date": forecast["expected_payout_date"],
        "indicative_payout_date": forecast["indicative_payout_date"],
        "payout_date_basis": forecast["payout_date_basis"],
        "grace_deadline_date": forecast["grace_deadline_date"],
        "days_overdue": ov_bd,
        "root_cause_code": root_code,
        "is_exception": is_exc,
        "loss_stage": rc_meta["loss_stage"],
        "priority_tier": PRIORITY_TIER_MAP[root_code],
        "default_owner": rc_meta["default_owner"] or "none",
        "open_exposure_vnd": open_exposure,
        "action_amount_vnd": action_amount,
        "modifies_books": modifies_books,
        "requires_dual_approval": requires_dual,
        "approval_tier": ("NONE" if not is_exc else ("L2_MAKER_CHECKER" if requires_dual else "L1_SINGLE")),
        "reason_detail": reason_detail or rc_meta["definition_vi"],
        "proposed_action": proposed_action,
        "breakdown": bd,
        "settlement_summary": stl_sum,
        "ar_subledger": ar,
        "tickets": tickets,
        "audit_ids": audit_ids,
    }
