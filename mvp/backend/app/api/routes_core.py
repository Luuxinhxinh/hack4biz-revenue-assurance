"""Core Revenue Assurance & Governance FastAPI routes (tenant-isolated, PDPL-masked)."""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field

from ..db import init_state_db
from ..engine.reconciler import ReconciliationEngine
from ..governance.approval import (
    approve_proposal,
    create_proposal,
    list_audit_logs,
    list_proposals,
)
from ..governance.consent import grant_consent, require_financing_consent
from ..governance.pii_masker import mask_order_payload
from ..governance.tenant_guard import require_merchant, require_merchant_order

router = APIRouter(tags=["core"])

_default_engine: ReconciliationEngine | None = None
_default_state_conn: sqlite3.Connection | None = None


def get_engine(request: Request) -> ReconciliationEngine:
    global _default_engine
    app_engine = getattr(request.app.state, "engine", None)
    if app_engine is not None:
        return app_engine
    if _default_engine is None:
        _default_engine = ReconciliationEngine()
    return _default_engine


def get_state_conn(request: Request) -> sqlite3.Connection:
    global _default_state_conn
    conn = getattr(request.app.state, "state_conn", None)
    if conn is not None:
        return conn
    if _default_state_conn is None:
        _default_state_conn = init_state_db()
    return _default_state_conn


def _collect_order_raw_pii(engine: ReconciliationEngine, order_id: str) -> list[str]:
    raw: list[str] = []
    order = engine.matched.get("orders_by_id", {}).get(order_id)
    if order:
        for field in ("customer_name", "customer_phone_masked", "address", "ship_address"):
            val = order.get(field)
            if isinstance(val, str) and val.strip():
                raw.append(val.strip())
    for p in engine.matched.get("payments_for_order", {}).get(order_id, []):
        val = p.get("payer_name")
        if isinstance(val, str) and val.strip():
            raw.append(val.strip())
    return raw


def _mask_finding(engine: ReconciliationEngine, finding: dict[str, Any]) -> dict[str, Any]:
    raw_pii = _collect_order_raw_pii(engine, finding["order_id"])
    return mask_order_payload(finding, extra_pii_values=raw_pii)


class CreateApprovalRequest(BaseModel):
    order_id: str = Field(..., min_length=1)
    requested_by: str = Field(default="ops_analyst", min_length=1)
    note: str = Field(default="")


class ApproveProposalRequest(BaseModel):
    approver_name: str = Field(..., min_length=1)
    note: str = Field(default="")


class GrantConsentRequest(BaseModel):
    scope: str = Field(default="financing_readiness", min_length=1)
    purpose: str = Field(
        default="Share aggregated verified revenue metrics for financing review",
        min_length=1,
    )
    granted_by: str = Field(..., min_length=1)


@router.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "revenue-assurance-core"}


@router.get("/api/merchants")
def get_merchants(engine: ReconciliationEngine = Depends(get_engine)) -> dict[str, Any]:
    merchants = engine.list_merchants()
    return {"count": len(merchants), "merchants": merchants}


@router.get("/api/merchants/{merchant_id}/overview")
def get_overview(
    merchant_id: str,
    engine: ReconciliationEngine = Depends(get_engine),
) -> dict[str, Any]:
    require_merchant(engine, merchant_id)
    return engine.get_merchant_overview(merchant_id)


@router.get("/api/merchants/{merchant_id}/orders")
def get_orders(
    merchant_id: str,
    only_exceptions: bool = False,
    engine: ReconciliationEngine = Depends(get_engine),
) -> dict[str, Any]:
    require_merchant(engine, merchant_id)
    rows = engine.list_merchant_orders(merchant_id, only_exceptions=only_exceptions)
    masked = [_mask_finding(engine, r) for r in rows]
    return {"merchant_id": merchant_id, "count": len(masked), "orders": masked}


@router.get("/api/merchants/{merchant_id}/orders/{order_id}")
def get_order_detail(
    merchant_id: str,
    order_id: str,
    engine: ReconciliationEngine = Depends(get_engine),
) -> dict[str, Any]:
    finding = require_merchant_order(engine, merchant_id, order_id)
    return _mask_finding(engine, finding)


@router.get("/api/merchants/{merchant_id}/non-sales")
def get_non_sales(
    merchant_id: str,
    engine: ReconciliationEngine = Depends(get_engine),
) -> dict[str, Any]:
    require_merchant(engine, merchant_id)
    data = engine.get_merchant_non_sales(merchant_id)
    return mask_order_payload(data)


@router.post("/api/merchants/{merchant_id}/approvals")
def post_approval_proposal(
    merchant_id: str,
    body: CreateApprovalRequest,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
) -> dict[str, Any]:
    finding = require_merchant_order(engine, merchant_id, body.order_id)
    masked = _mask_finding(engine, finding)
    return create_proposal(conn, masked, requested_by=body.requested_by, note=body.note)


@router.get("/api/merchants/{merchant_id}/approvals")
def get_approval_proposals(
    merchant_id: str,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
) -> dict[str, Any]:
    require_merchant(engine, merchant_id)
    proposals = list_proposals(conn, merchant_id)
    return {"merchant_id": merchant_id, "count": len(proposals), "proposals": proposals}


@router.post("/api/merchants/{merchant_id}/approvals/{proposal_id}/approve")
def post_approve_proposal(
    merchant_id: str,
    proposal_id: str,
    body: ApproveProposalRequest,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
) -> dict[str, Any]:
    require_merchant(engine, merchant_id)
    return approve_proposal(
        conn,
        merchant_id=merchant_id,
        proposal_id=proposal_id,
        approver_name=body.approver_name,
        note=body.note,
    )


@router.post("/api/merchants/{merchant_id}/consent")
def post_merchant_consent(
    merchant_id: str,
    body: GrantConsentRequest,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
) -> dict[str, Any]:
    require_merchant(engine, merchant_id)
    return grant_consent(
        conn,
        merchant_id=merchant_id,
        scope=body.scope,
        purpose=body.purpose,
        granted_by=body.granted_by,
    )


@router.get("/api/merchants/{merchant_id}/financing-readiness")
def get_financing_readiness(
    merchant_id: str,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
) -> dict[str, Any]:
    merchant = require_merchant(engine, merchant_id)
    consent = require_financing_consent(conn, merchant_id)
    overview = engine.get_merchant_overview(merchant_id)
    summary = overview["summary"]
    return {
        "merchant_id": merchant_id,
        "business_type": merchant["business_type"],
        "size_band": merchant["size_band"],
        "consent": {
            "consent_id": consent["consent_id"],
            "scope": consent["scope"],
            "granted_by": consent["granted_by"],
            "granted_at": consent["granted_at"],
            "status": consent["status"],
        },
        "verified_revenue_metrics": {
            "total_orders": summary["total_orders"],
            "match_rate_pct": summary["match_rate_pct"],
            "verified_gmv_vnd": summary["total_gmv_vnd"],
            "verified_contractual_net_vnd": summary["total_contractual_net_vnd"],
            "verified_settled_vnd": summary["total_settled_vnd"],
            "effective_fee_pct": summary["effective_fee_pct"],
            "avg_settlement_speed_bd": summary["avg_settlement_speed_bd"],
            "open_exposure_vnd": summary["net_open_exposure_vnd"],
            "non_sales_credits_excluded_vnd": summary["non_sales_credit_vnd"],
        },
        "pii_included": False,
    }


@router.get("/api/merchants/{merchant_id}/audit")
def get_merchant_audit(
    merchant_id: str,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
) -> dict[str, Any]:
    require_merchant(engine, merchant_id)
    logs = list_audit_logs(conn, merchant_id)
    return {"merchant_id": merchant_id, "count": len(logs), "audit_logs": logs}
