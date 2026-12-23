"""Core Revenue Assurance & Governance FastAPI routes (session-isolated, PDPL-masked)."""

from __future__ import annotations

import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from ..db import init_state_db
from ..engine.params import list_rules_table
from ..engine.evidence import build_source_records
from ..engine.labels import payout_text_vi
from ..engine.reconciler import ReconciliationEngine
from ..governance.approval import (
    approve_proposal,
    create_proposal,
    list_audit_logs,
    list_proposals,
    reject_proposal,
)
from ..governance.consent import get_latest_consent, grant_consent, require_financing_consent
from ..governance.pii_masker import mask_order_payload
from ..governance.session import (
    SessionContext,
    create_session_token,
    current_session,
    enforce_session_merchant,
)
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


class CreateSessionRequest(BaseModel):
    merchant_id: str | None = Field(default=None)
    role: str = Field(default="owner", min_length=1)
    display_name: str = Field(..., min_length=1)


class CreateApprovalRequest(BaseModel):
    order_id: str = Field(..., min_length=1)
    requested_by: str | None = Field(default=None)
    note: str = Field(default="")


class ApproveProposalRequest(BaseModel):
    approver_name: str | None = Field(default=None)
    note: str = Field(default="")


class RejectProposalRequest(BaseModel):
    note: str = Field(default="")


class GrantConsentRequest(BaseModel):
    scope: str = Field(default="financing_readiness", min_length=1)
    purpose: str = Field(
        default="Share aggregated verified revenue metrics for financing review",
        min_length=1,
    )
    granted_by: str | None = Field(default=None)


@router.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "revenue-assurance-core"}


@router.get("/api/rules")
def get_rules() -> dict[str, Any]:
    """R14: Expose all business parameters, thresholds, units, reasons, and sources."""
    rules = list_rules_table()
    return {"count": len(rules), "rules": rules}


def _public_profile(m: dict[str, Any]) -> dict[str, Any]:
    """Enough to recognise a shop: no tax code, bank account, address or contact."""
    return {
        "merchant_id": m["merchant_id"],
        "trade_name": m.get("trade_name") or m.get("legal_name") or m["merchant_id"],
        "business_type": m.get("business_type"),
        "size_band": m.get("size_band"),
    }


@router.get("/api/demo/merchants")
def get_demo_merchant_catalog(
    engine: ReconciliationEngine = Depends(get_engine),
) -> dict[str, Any]:
    """Public minimal catalog for the demo login screen (no financial or order data)."""
    merchants = [_public_profile(m) for m in engine.list_merchants()]
    return {"count": len(merchants), "merchants": merchants}


@router.post("/api/session")
def post_create_session(
    body: CreateSessionRequest,
    engine: ReconciliationEngine = Depends(get_engine),
) -> dict[str, Any]:
    """R11: Issue an HMAC-signed demo session token locked to a single merchant_id + role."""
    role = body.role.strip().lower()
    if role in {"owner", "approver"}:
        if not body.merchant_id:
            raise HTTPException(status_code=400, detail="merchant_id is required for owner/approver.")
        require_merchant(engine, body.merchant_id)
    return create_session_token(
        merchant_id=body.merchant_id,
        role=role,
        display_name=body.display_name,
    )


@router.get("/api/merchants")
def get_merchants(
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
    session: SessionContext = Depends(current_session),
) -> dict[str, Any]:
    all_merchants = engine.list_merchants()
    if session.role == "rm":
        consented = [
            _public_profile(m) for m in all_merchants
            if get_latest_consent(conn, m["merchant_id"], "financing_readiness") is not None
        ]
        return {"count": len(consented), "merchants": consented}
    mine = [m for m in all_merchants if m["merchant_id"] == session.merchant_id]
    return {"count": len(mine), "merchants": mine}


@router.get("/api/merchants/{merchant_id}/overview")
def get_overview(
    merchant_id: str,
    start_date: str | None = None,
    end_date: str | None = None,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
    session: SessionContext = Depends(current_session),
) -> dict[str, Any]:
    enforce_session_merchant(session, merchant_id, conn=conn, allow_rm=False)
    require_merchant(engine, merchant_id)
    return engine.get_merchant_overview(merchant_id, start_date=start_date, end_date=end_date)


@router.get("/api/merchants/{merchant_id}/revenue-summary")
def get_merchant_revenue_summary(
    merchant_id: str,
    start_date: str | None = Query(default=None, alias="from"),
    end_date: str | None = Query(default=None, alias="to"),
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
    session: SessionContext = Depends(current_session),
) -> dict[str, Any]:
    enforce_session_merchant(session, merchant_id, conn=conn, allow_rm=False)
    require_merchant(engine, merchant_id)
    return engine.get_revenue_summary(merchant_id, start_date=start_date, end_date=end_date)


@router.get("/api/merchants/{merchant_id}/orders")
def get_orders(
    merchant_id: str,
    only_exceptions: bool = False,
    start_date: str | None = None,
    end_date: str | None = None,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
    session: SessionContext = Depends(current_session),
) -> dict[str, Any]:
    enforce_session_merchant(session, merchant_id, conn=conn, allow_rm=False)
    require_merchant(engine, merchant_id)
    rows = engine.list_merchant_orders(
        merchant_id,
        only_exceptions=only_exceptions,
        start_date=start_date,
        end_date=end_date,
    )
    masked = [_mask_finding(engine, r) for r in rows]
    return {"merchant_id": merchant_id, "count": len(masked), "orders": masked}


@router.get("/api/merchants/{merchant_id}/orders/{order_id}")
def get_order_detail(
    merchant_id: str,
    order_id: str,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
    session: SessionContext = Depends(current_session),
) -> dict[str, Any]:
    enforce_session_merchant(session, merchant_id, conn=conn, allow_rm=False)
    finding = require_merchant_order(engine, merchant_id, order_id)
    return _mask_finding(engine, {
        **finding,
        "payout_text": payout_text_vi(finding),
        "source_records": build_source_records(engine, order_id),
    })


@router.get("/api/merchants/{merchant_id}/non-sales")
def get_non_sales(
    merchant_id: str,
    start_date: str | None = None,
    end_date: str | None = None,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
    session: SessionContext = Depends(current_session),
) -> dict[str, Any]:
    enforce_session_merchant(session, merchant_id, conn=conn, allow_rm=False)
    require_merchant(engine, merchant_id)
    data = engine.get_merchant_non_sales(merchant_id, start_date=start_date, end_date=end_date)
    return mask_order_payload(data)


@router.post("/api/merchants/{merchant_id}/approvals")
def post_approval_proposal(
    merchant_id: str,
    body: CreateApprovalRequest,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
    session: SessionContext = Depends(current_session),
) -> dict[str, Any]:
    enforce_session_merchant(session, merchant_id, conn=conn, allow_rm=False)
    finding = require_merchant_order(engine, merchant_id, body.order_id)
    masked = _mask_finding(engine, finding)
    # Names always come from the signed session, never from the request body.
    return create_proposal(conn, masked, requested_by=session.display_name, note=body.note)


@router.get("/api/merchants/{merchant_id}/approvals")
def get_approval_proposals(
    merchant_id: str,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
    session: SessionContext = Depends(current_session),
) -> dict[str, Any]:
    enforce_session_merchant(session, merchant_id, conn=conn, allow_rm=False)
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
    session: SessionContext = Depends(current_session),
) -> dict[str, Any]:
    enforce_session_merchant(session, merchant_id, conn=conn, allow_rm=False)
    require_merchant(engine, merchant_id)
    # R11: approver identity comes strictly from the authenticated session display_name
    return approve_proposal(
        conn,
        merchant_id=merchant_id,
        proposal_id=proposal_id,
        approver_name=session.display_name,
        note=body.note,
    )


@router.post("/api/merchants/{merchant_id}/approvals/{proposal_id}/reject")
def post_reject_proposal(
    merchant_id: str,
    proposal_id: str,
    body: RejectProposalRequest,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
    session: SessionContext = Depends(current_session),
) -> dict[str, Any]:
    enforce_session_merchant(session, merchant_id, conn=conn, allow_rm=False)
    require_merchant(engine, merchant_id)
    return reject_proposal(
        conn,
        merchant_id=merchant_id,
        proposal_id=proposal_id,
        approver_name=session.display_name,
        note=body.note,
    )


@router.post("/api/merchants/{merchant_id}/consent")
def post_merchant_consent(
    merchant_id: str,
    body: GrantConsentRequest,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
    session: SessionContext = Depends(current_session),
) -> dict[str, Any]:
    enforce_session_merchant(session, merchant_id, conn=conn, allow_rm=False)
    require_merchant(engine, merchant_id)
    return grant_consent(
        conn,
        merchant_id=merchant_id,
        scope=body.scope,
        purpose=body.purpose,
        granted_by=session.display_name,
    )


@router.get("/api/merchants/{merchant_id}/financing-readiness")
def get_financing_readiness(
    merchant_id: str,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
    session: SessionContext = Depends(current_session),
) -> dict[str, Any]:
    enforce_session_merchant(session, merchant_id, conn=conn, allow_rm=True)
    merchant = require_merchant(engine, merchant_id)
    consent = require_financing_consent(conn, merchant_id)
    overview = engine.get_merchant_overview(merchant_id)
    summary = overview["summary"]
    verified = engine.get_verified_revenue(merchant_id)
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
            "gross_gmv_vnd": verified["gross_gmv_vnd"],
            "verified_orders": len(verified["verified_order_ids"]),
            "verified_gmv_vnd": verified["verified_gmv_vnd"],
            "verified_contractual_net_vnd": verified["verified_contractual_net_vnd"],
            "verified_settled_vnd": verified["verified_received_vnd"],
            "excluded_from_verified_vnd": verified["excluded"],
            "effective_fee_pct": summary["effective_fee_pct"],
            "avg_settlement_speed_bd": summary["avg_settlement_speed_bd"],
            "open_exposure_vnd": summary["net_open_exposure_vnd"],
            "at_risk_vnd": summary["positive_exposure_at_risk_vnd"],
            "customer_money_held_vnd": summary["excess_customer_money_vnd"],
            "non_sales_credits_excluded_vnd": summary["non_sales_credit_vnd"],
        },
        "pii_included": False,
    }


@router.get("/api/merchants/{merchant_id}/audit")
def get_merchant_audit(
    merchant_id: str,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
    session: SessionContext = Depends(current_session),
) -> dict[str, Any]:
    enforce_session_merchant(session, merchant_id, conn=conn, allow_rm=False)
    require_merchant(engine, merchant_id)
    logs = list_audit_logs(conn, merchant_id)
    return {"merchant_id": merchant_id, "count": len(logs), "audit_logs": logs}
