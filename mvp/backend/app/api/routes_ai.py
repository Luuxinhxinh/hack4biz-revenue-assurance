"""AI Advisor, Agent Investigation & Channel Optimization FastAPI routes (session-isolated)."""

from __future__ import annotations

import re
import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from ..agent.agent_loop import investigate_order
from ..agent.llm_service import AIService, NON_ACTIONABLE_CODES
from ..agent.tools import build_merchant_agent_insights, trace_cross_order_allocation
from ..engine.channel_advisor import analyze_merchant_channels, normalize_language
from ..engine.reconciler import ReconciliationEngine
from ..governance.approval import latest_agent_review, list_audit_logs
from ..governance.pii_masker import mask_order_payload
from ..governance.session import SessionContext, current_session, enforce_session_merchant
from ..governance.tenant_guard import require_merchant, require_merchant_order
from .routes_core import get_state_conn

_ORDER_ID_RE = re.compile(r"\bORD-\d+\b", re.IGNORECASE)

router = APIRouter(tags=["ai"])

_default_engine: ReconciliationEngine | None = None
_default_ai_service: AIService | None = None


def get_engine(request: Request) -> ReconciliationEngine:
    global _default_engine
    app_engine = getattr(request.app.state, "engine", None)
    if app_engine is not None:
        return app_engine
    if _default_engine is None:
        _default_engine = ReconciliationEngine()
    return _default_engine


def get_ai_service(request: Request) -> AIService:
    global _default_ai_service
    svc = getattr(request.app.state, "ai_service", None)
    if svc is not None:
        return svc
    if _default_ai_service is None:
        _default_ai_service = AIService()
    return _default_ai_service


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


class ExplainOrderRequest(BaseModel):
    language: str = Field(default="vi")


class DraftClaimRequest(BaseModel):
    language: str = Field(default="vi")


class InvestigateOrderRequest(BaseModel):
    language: str = Field(default="vi")


class CopilotChatRequest(BaseModel):
    message: str = Field(..., min_length=1)
    language: str | None = Field(default=None)


@router.get("/api/merchants/{merchant_id}/channels")
def get_merchant_channels(
    merchant_id: str,
    language: str = "vi",
    use_ai_summary: bool = False,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
    session: SessionContext = Depends(current_session),
    ai_service: AIService = Depends(get_ai_service),
) -> dict[str, Any]:
    enforce_session_merchant(session, merchant_id, conn=conn, allow_rm=False)
    require_merchant(engine, merchant_id)
    lang = normalize_language(language)
    report = analyze_merchant_channels(engine, merchant_id, language=lang)
    advisory = ai_service.advise_channels(report, language=lang, use_llm=use_ai_summary)
    report["ai_summary"] = advisory["summary"]
    report["llm_mode_used"] = advisory["llm_mode_used"]
    return report


@router.post("/api/merchants/{merchant_id}/orders/{order_id}/explain")
def post_explain_order(
    merchant_id: str,
    order_id: str,
    body: ExplainOrderRequest | None = None,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
    session: SessionContext = Depends(current_session),
    ai_service: AIService = Depends(get_ai_service),
) -> dict[str, Any]:
    enforce_session_merchant(session, merchant_id, conn=conn, allow_rm=False)
    finding = require_merchant_order(engine, merchant_id, order_id)
    lang = normalize_language(body.language if body else "vi")
    raw_pii = _collect_order_raw_pii(engine, order_id)
    enriched = dict(finding)
    if finding.get("root_cause_code") in {"ORDER_MAPPING_ERROR", "TRANSFER_UNMATCHED"}:
        trace = trace_cross_order_allocation(engine, merchant_id, order_id)
        if trace:
            enriched["cross_order_trace"] = trace
    masked = mask_order_payload(enriched, extra_pii_values=raw_pii)
    return ai_service.explain_order(masked, language=lang, raw_pii_values=raw_pii)


@router.post("/api/merchants/{merchant_id}/orders/{order_id}/draft-claim")
def post_draft_claim(
    merchant_id: str,
    order_id: str,
    body: DraftClaimRequest | None = None,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
    session: SessionContext = Depends(current_session),
    ai_service: AIService = Depends(get_ai_service),
) -> dict[str, Any]:
    enforce_session_merchant(session, merchant_id, conn=conn, allow_rm=False)
    finding = require_merchant_order(engine, merchant_id, order_id)
    code = finding.get("root_cause_code", "")
    if code in NON_ACTIONABLE_CODES or not finding.get("is_exception", False):
        raise HTTPException(
            status_code=409,
            detail=(
                f"No Action, Wait rule: order '{order_id}' has root_cause_code '{code}' "
                f"and cannot generate a claim/remediation draft."
            ),
        )
    lang = normalize_language(body.language if body else "vi")
    raw_pii = _collect_order_raw_pii(engine, order_id)
    masked = mask_order_payload(finding, extra_pii_values=raw_pii)
    return ai_service.draft_claim(masked, language=lang, raw_pii_values=raw_pii)


@router.post("/api/merchants/{merchant_id}/orders/{order_id}/investigate")
def post_investigate_order(
    merchant_id: str,
    order_id: str,
    body: InvestigateOrderRequest | None = None,
    request: Request = None,  # type: ignore[assignment]
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
    session: SessionContext = Depends(current_session),
) -> dict[str, Any]:
    """R2.6: Run independent tool-calling Agent investigation + R3 verifier + audit log."""
    enforce_session_merchant(session, merchant_id, conn=conn, allow_rm=False)
    finding = require_merchant_order(engine, merchant_id, order_id)
    if finding.get("root_cause_code") == "NONE":
        raise HTTPException(
            status_code=409,
            detail=f"Order '{order_id}' is already fully reconciled (NONE); no investigation needed.",
        )
    lang = normalize_language(body.language if body else "vi")
    raw_pii = _collect_order_raw_pii(engine, order_id)
    agent_client = getattr(request.app.state, "agent_client", None) if request is not None else None
    force_mode = getattr(request.app.state, "agent_force_mode", None) if request is not None else None
    return investigate_order(
        engine=engine,
        conn=conn,
        merchant_id=merchant_id,
        order_id=order_id,
        engine_finding=finding,
        actor=session.display_name,
        language=lang,
        agent_client=agent_client,
        raw_pii_values=raw_pii,
        force_mode=force_mode,
    )


@router.get("/api/merchants/{merchant_id}/orders/{order_id}/investigations")
def get_order_investigations(
    merchant_id: str,
    order_id: str,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
    session: SessionContext = Depends(current_session),
) -> dict[str, Any]:
    """R2.6: Return previous AGENT_INVESTIGATION audit log entries for this order."""
    enforce_session_merchant(session, merchant_id, conn=conn, allow_rm=False)
    finding = require_merchant_order(engine, merchant_id, order_id)
    logs = [
        lg for lg in list_audit_logs(conn, merchant_id)
        if lg["event_type"] == "AGENT_INVESTIGATION" and lg["order_id"] == order_id
    ]
    return {
        "merchant_id": merchant_id,
        "order_id": order_id,
        "count": len(logs),
        "agent_review": latest_agent_review(
            conn, merchant_id, order_id, int(finding.get("action_amount_vnd") or 0)
        ),
        "investigations": logs,
    }


@router.post("/api/merchants/{merchant_id}/chat")
def post_copilot_chat(
    merchant_id: str,
    body: CopilotChatRequest,
    engine: ReconciliationEngine = Depends(get_engine),
    conn: sqlite3.Connection = Depends(get_state_conn),
    session: SessionContext = Depends(current_session),
    ai_service: AIService = Depends(get_ai_service),
) -> dict[str, Any]:
    enforce_session_merchant(session, merchant_id, conn=conn, allow_rm=False)
    require_merchant(engine, merchant_id)
    # R11: authoritative merchant_id comes strictly from the session
    scoped_mid = session.merchant_id or merchant_id

    merchant_orders = engine.list_merchant_orders(scoped_mid, only_exceptions=False)
    merchant_order_ids = {o["order_id"] for o in merchant_orders}

    mentioned_ids = {o.upper() for o in _ORDER_ID_RE.findall(body.message)}
    in_tenant_mentioned = [
        o for o in merchant_orders if o["order_id"] in mentioned_ids
    ]
    priority_exceptions = [o for o in merchant_orders if o["is_exception"]][:10]

    raw_pii: list[str] = []
    for o in in_tenant_mentioned + priority_exceptions:
        raw_pii.extend(_collect_order_raw_pii(engine, o["order_id"]))

    overview = engine.get_merchant_overview(scoped_mid)
    # These totals still count cancelled orders; the assistant quotes entitled_vnd, as the screen does.
    overview["summary"].pop("total_contractual_net_vnd", None)
    for channel in overview["channels"]:
        channel.pop("contractual_net_vnd", None)
    agent_insights = build_merchant_agent_insights(
        engine,
        scoped_mid,
        mentioned_order_ids=[o["order_id"] for o in in_tenant_mentioned],
        raw_pii_values=raw_pii,
    )
    masked_context = {
        "overview": mask_order_payload(overview, extra_pii_values=raw_pii),
        "mentioned_orders": [
            mask_order_payload(o, extra_pii_values=raw_pii) for o in in_tenant_mentioned
        ],
        "priority_orders": [
            mask_order_payload(o, extra_pii_values=raw_pii) for o in priority_exceptions
        ],
        "agent_insights": agent_insights,
    }

    return ai_service.chat(
        merchant_id=scoped_mid,
        user_question=body.message,
        merchant_order_ids=merchant_order_ids,
        masked_context=masked_context,
        language=body.language,
        raw_pii_values=raw_pii,
    )
