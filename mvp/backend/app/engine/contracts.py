"""Effective-dated contract resolution, Appendix A integer fee math, and Card Rail selection."""

from __future__ import annotations

from typing import Any


def round_bps(amount_vnd: int, bps: int) -> int:
    """Round fee to nearest integer VND per reconciliation-rules.md: (amount * bps + 5000) // 10000."""
    if bps == 0 or amount_vnd == 0:
        return 0
    return (amount_vnd * bps + 5000) // 10000


def calc_vat(base_vnd: int, vat_rate_bps: int) -> int:
    """Extract VAT from tax-inclusive price, floored: (base * rate) // (10000 + rate)."""
    if vat_rate_bps <= 0 or base_vnd <= 0:
        return 0
    return (base_vnd * vat_rate_bps) // (10000 + vat_rate_bps)


def build_contract_index(
    contracts: list[dict[str, Any]],
) -> dict[tuple[str, str, str], list[dict[str, Any]]]:
    idx: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for c in contracts:
        key = (c["merchant_id"], c["provider_code"], c["method_code"])
        idx.setdefault(key, []).append(c)
    return idx


def find_effective_contracts(
    contract_idx: dict[tuple[str, str, str], list[dict[str, Any]]],
    merchant_id: str,
    provider_code: str,
    method_code: str,
    txn_date_str: str,
) -> list[dict[str, Any]]:
    """Return all contract rows effective on txn_date_str (YYYY-MM-DD)."""
    rows = contract_idx.get((merchant_id, provider_code, method_code), [])
    matches = []
    for c in rows:
        eff_from = c["effective_from"]
        eff_to = c["effective_to"] or "9999-12-31"
        if eff_from <= txn_date_str <= eff_to:
            matches.append(c)
    return matches


def previous_contract(
    contract_idx: dict[tuple[str, str, str], list[dict[str, Any]]],
    merchant_id: str,
    provider_code: str,
    method_code: str,
    contract_id: str,
) -> tuple[dict[str, Any], dict[str, Any]] | None:
    """Return (current, previous) when the contract replaced an older one on the same rail."""
    rows = contract_idx.get((merchant_id, provider_code, method_code), [])
    current = next((c for c in rows if c["contract_id"] == contract_id), None)
    if current is None:
        return None
    older = [
        c for c in rows
        if c["rail_code"] == current["rail_code"] and c["effective_from"] < current["effective_from"]
    ]
    return (current, max(older, key=lambda c: c["effective_from"])) if older else None


def compute_processing_fee(customer_paid_vnd: int, contract: dict[str, Any]) -> int:
    """Processing fee applies (percent_bps + payment_fee_bps) to customer_paid_vnd + fixed_fee_vnd."""
    total_bps = contract["percent_bps"] + contract["payment_fee_bps"]
    return round_bps(customer_paid_vnd, total_bps) + contract["fixed_fee_vnd"]


def select_contract_and_rail(
    candidates: list[dict[str, Any]],
    customer_paid_vnd: int,
    actual_charged_fee_vnd: int | None,
    practice_mode: bool = False,
) -> tuple[dict[str, Any] | None, str | None, bool]:
    """
    Resolve single effective contract and card rail.
    If multiple rails exist (CARD_DOM vs CARD_INT), match against actual_charged_fee_vnd.
    If neither matches:
      - practice_mode=True  -> return (None, None, True) so contractual_net is left blank
      - practice_mode=False -> default to CARD_DOM per reconciliation-rules.md with rail_assumed=True
    """
    if not candidates:
        return None, None, False
    if len(candidates) == 1:
        c = candidates[0]
        return c, c["rail_code"], False

    # Multiple rails (CARD_DOM / CARD_INT)
    if actual_charged_fee_vnd is not None:
        for c in candidates:
            if compute_processing_fee(customer_paid_vnd, c) == actual_charged_fee_vnd:
                return c, c["rail_code"], False

    # Fallback when ambiguous
    if practice_mode:
        return None, None, True

    dom = next((c for c in candidates if c["rail_code"] == "CARD_DOM"), candidates[0])
    return dom, dom["rail_code"], True


def compute_contractual_breakdown(
    order: dict[str, Any],
    contract: dict[str, Any],
    customer_paid_override: int | None = None,
) -> dict[str, int | str]:
    """Compute Appendix A contractual entitlement breakdown for one order."""
    seller_basis = order["gmv_vnd"] - order["discount_merchant_vnd"]
    customer_paid = (
        customer_paid_override
        if customer_paid_override is not None
        else order["customer_payable_vnd"]
    )
    processing_fee = compute_processing_fee(customer_paid, contract)
    commission = round_bps(seller_basis, contract["commission_bps"])
    withholding = round_bps(seller_basis, contract["withholding_bps"])
    shipping_merchant = order["shipping_merchant_vnd"]
    contractual_net = (
        seller_basis
        + order["discount_platform_vnd"]
        + order["shipping_customer_vnd"]
        - processing_fee
        - commission
        - withholding
        - shipping_merchant
    )
    return {
        "contract_id": contract["contract_id"],
        "rail_code": contract["rail_code"],
        "seller_basis_vnd": seller_basis,
        "customer_paid_vnd": customer_paid,
        "processing_fee_vnd": processing_fee,
        "commission_vnd": commission,
        "withholding_vnd": withholding,
        "shipping_merchant_vnd": shipping_merchant,
        "contractual_net_vnd": contractual_net,
    }
