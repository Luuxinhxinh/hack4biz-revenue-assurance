"""Strict per-merchant tenant isolation guards for API routes and AI tools."""

from __future__ import annotations

from typing import Any

from fastapi import HTTPException

from ..engine.reconciler import ReconciliationEngine


def require_merchant(engine: ReconciliationEngine, merchant_id: str) -> dict[str, Any]:
    """Return merchant record or raise HTTP 404 if unknown."""
    merchants = engine.matched.get("merchants_by_id", {})
    merchant = merchants.get(merchant_id)
    if merchant is None:
        raise HTTPException(status_code=404, detail=f"Merchant '{merchant_id}' not found")
    return merchant


def require_merchant_order(
    engine: ReconciliationEngine, merchant_id: str, order_id: str
) -> dict[str, Any]:
    """Return order finding strictly scoped to merchant_id or raise HTTP 404."""
    require_merchant(engine, merchant_id)
    finding = engine.get_order_finding(merchant_id, order_id)
    if finding is None:
        raise HTTPException(
            status_code=404,
            detail=f"Order '{order_id}' not found for merchant '{merchant_id}'",
        )
    return finding
