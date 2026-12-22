"""What each source record behind an order says: dates, amounts and status, never buyer details."""

from __future__ import annotations

from typing import Any


def _record(kind: str, record_id: str, amount: int | None, status: str | None, **more: Any) -> dict[str, Any]:
    dates = {k: v or None for k, v in more.pop("dates", {}).items()}
    return {"kind": kind, "record_id": record_id, "amount_vnd": amount, "status": status or None, "dates": dates, **more}


def build_source_records(engine: Any, order_id: str) -> list[dict[str, Any]]:
    """List the order's records in the order money moves: sale, payment, delivery, payout, bank, books."""
    m = engine.matched
    order = m["orders_by_id"][order_id]
    ids = engine.results_by_order[order_id]["audit_ids"]
    rows = [
        _record(
            "ORDER", order_id, order["customer_payable_vnd"], order["fulfillment_status"],
            dates={k: order[k] for k in ("order_time", "delivered_at", "promise_deliver_by", "cancelled_at")},
        )
    ]
    for contracts in engine.contract_idx.values():
        rows += [
            _record(
                "CONTRACT", c["contract_id"], None, None, provider_code=c["provider_code"],
                fee_bps=c["percent_bps"] + c["payment_fee_bps"], commission_bps=c["commission_bps"],
                withholding_bps=c["withholding_bps"], fixed_fee_vnd=c["fixed_fee_vnd"],
                sla_business_days=c["sla_business_days"], cutoff_hour=c["cutoff_hour"],
                dates={k: c[k] for k in ("effective_from", "effective_to")},
            )
            for c in contracts
            if c["contract_id"] == ids["contract_id"]
        ]
    for kind, payments in (
        ("PAYMENT", m["payments_for_order"].get(order_id, [])),
        ("MISLINKED_PAYMENT", m["oms_mislinked_payments"].get(order_id, [])),
    ):
        rows += [
            _record(
                kind, p["payment_id"], p["amount_vnd"], p["status"], provider_code=p["provider_code"],
                fee_vnd=p["fee_vnd"], provider_order_ref=p["provider_order_ref"],
                dates={k: p[k] for k in ("initiated_at", "completed_at")},
            )
            for p in payments
        ]
    rows += [
        _record(
            "SHIPMENT", c["shipment_id"], c["cod_amount_vnd"], c["remittance_status"], provider_code=c["carrier"],
            fee_vnd=c["carrier_fee_vnd"],
            dates={k: c[k] for k in ("delivered_at", "expected_remit_date", "remitted_at")},
        )
        for c in m["cod_by_order"].get(order_id, [])
    ]
    rows += [
        _record(
            "REFUND", r["refund_id"], r["amount_vnd"], r["status"],
            dates={k: r[k] for k in ("requested_at", "completed_at")},
        )
        for r in m["refunds_by_order"].get(order_id, [])
    ]

    payouts: dict[str, list[dict[str, Any]]] = {}
    for line in m["settlement_lines_by_order"].get(order_id, []):
        payouts.setdefault(line["settlement_id"], []).append(line)
    for settlement_id, lines in sorted(payouts.items()):
        rows.append(
            _record(
                "PAYOUT", settlement_id, sum(x["amount_vnd"] for x in lines), None,
                provider_code=lines[0]["provider_code"],
                lines=[{"line_id": x["line_id"], "line_type": x["line_type"], "amount_vnd": x["amount_vnd"]} for x in lines],
                dates={"settlement_date": lines[0]["settlement_date"]},
            )
        )
    paid_by_bank_line: dict[str, int] = {}
    for x in (x for lines in payouts.values() for x in lines):
        paid_by_bank_line[x["statement_line_id"]] = paid_by_bank_line.get(x["statement_line_id"], 0) + x["amount_vnd"]
    for line_id in ids["statement_line_ids"]:
        bank = engine.bank_lines_by_id[line_id]
        rows.append(
            _record(
                "BANK_LINE", line_id, bank["amount_vnd"], None,
                # One payout credit often covers many orders, so its amount is then not this order's.
                covers_many_orders=line_id in paid_by_bank_line and paid_by_bank_line[line_id] != bank["amount_vnd"],
                dates={"booking_date": bank["booking_date"]},
            )
        )
    till = m["cash_short_by_order"].get(order_id)
    if till:
        rows.append(
            _record(
                "CASH_COUNT", f"{till['merchant_id']}/{till['business_date']}", till["variance_vnd"], None,
                expected_vnd=till["expected_cash_vnd"], counted_vnd=till["counted_cash_vnd"],
                dates={"business_date": till["business_date"]},
            )
        )
    journals: dict[str, list[dict[str, Any]]] = {}
    for g in m["gl_by_order"].get(order_id, []):
        journals.setdefault(g["journal_id"], []).append(g)
    for journal_id, lines in sorted(journals.items()):
        rows.append(
            _record(
                "JOURNAL", journal_id, sum(x["debit_vnd"] for x in lines), None,
                lines=[{k: x[k] for k in ("account_code", "debit_vnd", "credit_vnd")} for x in lines],
                dates={"posted_at": lines[0]["posted_at"]},
            )
        )
    rows += [
        _record("TICKET", t["ticket_id"], t["amount_claimed_vnd"], t["status"], dates={"opened_at": t["opened_at"]})
        for t in m["tickets_by_order"].get(order_id, [])
    ]
    return rows
