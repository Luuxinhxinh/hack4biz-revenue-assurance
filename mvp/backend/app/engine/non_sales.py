"""Structural separation of non-sales bank statement lines, AML owner top-ups, and unlinked period adjustments."""

from __future__ import annotations

from typing import Any


def classify_bank_statement_rows(
    bank_rows: list[dict[str, Any]],
    merchants_by_id: dict[str, dict[str, Any]],
    settlements_by_e2e: dict[str, dict[str, Any]],
    order_refs_by_merchant: dict[str, dict[str, dict[str, Any]]],
) -> dict[str, Any]:
    """
    Classify every bank_statement row structurally (never keying on description wording).
    Returns:
      - classified_rows: list of enriched bank rows with category
      - payouts_by_e2e: {end_to_end_id: bank_row}
      - chargebacks_by_order_id: {order_id: [bank_row, ...]}
      - direct_transfers_by_merchant: {merchant_id: [bank_row, ...]}
      - non_sales_by_merchant: {merchant_id: [bank_row, ...]}
    """
    classified_rows: list[dict[str, Any]] = []
    payouts_by_e2e: dict[str, dict[str, Any]] = {}
    chargebacks_by_order_id: dict[str, list[dict[str, Any]]] = {}
    direct_transfers_by_merchant: dict[str, list[dict[str, Any]]] = {}
    non_sales_by_merchant: dict[str, list[dict[str, Any]]] = {}

    for row in bank_rows:
        mid = row["merchant_id"]
        m = merchants_by_id.get(mid, {})
        m_bank = m.get("bank_name", "")
        m_acc = m.get("bank_account_name", "")
        e2e = (row.get("end_to_end_id") or "").strip()
        amt = row["amount_vnd"]
        cp = (row.get("counterparty") or "").strip()

        enriched = dict(row)
        if e2e and e2e in settlements_by_e2e:
            cat = "SETTLEMENT_PAYOUT"
            payouts_by_e2e[e2e] = enriched
        elif amt < 0 and not e2e and cp == m_bank:
            cat = "BANK_FEE"
            non_sales_by_merchant.setdefault(mid, []).append(enriched)
        elif amt > 0 and not e2e and cp == m_bank:
            cat = "INTEREST"
            non_sales_by_merchant.setdefault(mid, []).append(enriched)
        elif amt > 0 and not e2e and cp == m_acc:
            cat = "OWNER_TOPUP"
            enriched["aml_signal"] = True
            non_sales_by_merchant.setdefault(mid, []).append(enriched)
        elif amt < 0 and not e2e and cp != m_bank:
            cat = "CHARGEBACK_DEBIT"
            # Relational join on channel_order_ref token (reference key, NOT wording match on 'CHARGEBACK')
            m_refs = order_refs_by_merchant.get(mid, {})
            desc_tokens = (row.get("description") or "").replace(",", " ").split()
            matched_order_id = None
            for tok in desc_tokens:
                if tok.strip() in m_refs:
                    matched_order_id = m_refs[tok.strip()]["order_id"]
                    break
            enriched["matched_order_id"] = matched_order_id
            if matched_order_id:
                chargebacks_by_order_id.setdefault(matched_order_id, []).append(enriched)
        else:
            cat = "DIRECT_TRANSFER"
            direct_transfers_by_merchant.setdefault(mid, []).append(enriched)

        enriched["bank_category"] = cat
        classified_rows.append(enriched)

    return {
        "classified_rows": classified_rows,
        "payouts_by_e2e": payouts_by_e2e,
        "chargebacks_by_order_id": chargebacks_by_order_id,
        "direct_transfers_by_merchant": direct_transfers_by_merchant,
        "non_sales_by_merchant": non_sales_by_merchant,
    }


def extract_period_adjustments(
    settlement_lines: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    """
    Isolate unlinked period-level settlement lines (line_type == 'adjustment' and blank channel_order_ref).
    These are period expenses (e.g. ads) and must NEVER be allocated onto individual matched orders.
    """
    by_merchant: dict[str, list[dict[str, Any]]] = {}
    for sl in settlement_lines:
        if sl["line_type"] == "adjustment" and not (sl.get("channel_order_ref") or "").strip():
            by_merchant.setdefault(sl["merchant_id"], []).append(sl)
    return by_merchant
