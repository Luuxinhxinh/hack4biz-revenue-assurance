"""R2 Agent investigation loop with read-only tools, max 10 tool calls, R3 verifier & audit log."""

from __future__ import annotations

import json
import os
import time
from typing import Any

from ..engine.params import get_param
from ..engine.reconciler import ReconciliationEngine
from ..governance.approval import write_audit_log
from .gemini_agent import GeminiToolAgent
from .gemini_gateway import GeminiGateway, GeminiUnavailable, load_backend_env, load_gemini_keys, load_model_chain
from .prompts import AGENT_INVESTIGATION_PROMPT, DEFAULT_GEMINI_MODEL
from .scripted_agent import _summarize_result, run_scripted_investigation
from .tools import build_scoped_toolset
from ..governance.pii_masker import mask_text
from .verifier import verify_agent_result


_RULE_HINTS = {
    "CODE_MISMATCH": (
        "root_cause_code chưa khớp với kiểm tra độc lập. Đọc lại bằng chứng, so với định nghĩa từng mã, "
        "gọi thêm công cụ nếu còn thiếu."
    ),
    "EXPOSURE_MISMATCH": (
        "exposure_vnd chưa khớp với kiểm tra độc lập. Xem lại bảng QUY ƯỚC exposure_vnd: lấy số net hay số gộp, dấu âm hay dương."
    ),
    "EXECUTION_CLAIM": "explanation_vi viết như thể hành động đã được thực hiện. Chỉ được đề xuất.",
    "PII_LEAK": "explanation_vi có thông tin người mua hoặc nhãn che. Bỏ đi.",
}


def _feedback_for_agent(verifier_out: dict[str, Any], agent_code: str) -> list[str]:
    """Say what is wrong without revealing the engine's code or amount."""
    problems: list[str] = []
    for chk in verifier_out["checks"]:
        if chk["passed"]:
            continue
        code = chk["code"]
        if code in _RULE_HINTS:
            problems.append(_RULE_HINTS[code])
        elif code == "UNSUPPORTED_NUMBER":
            problems.append(f"Có số không xuất hiện trong kết quả công cụ. {chk['detail']}")
        elif code == "UNKNOWN_EVIDENCE":
            problems.append(f"Có mã chứng từ không xuất hiện trong kết quả công cụ. {chk['detail']}")
        elif code == "ACTION_ON_NO_LOSS" and agent_code in {"IN_TRANSIT", "NONE"}:
            problems.append(f"Mã {agent_code} thì proposed_actions phải là mảng rỗng [].")
    return problems


def _normalize_final(final: dict[str, Any]) -> dict[str, Any]:
    """Make a model answer safe to verify and render, whatever types it sent."""
    out = dict(final)
    try:
        out["exposure_vnd"] = int(round(float(out.get("exposure_vnd") or 0)))
    except (TypeError, ValueError):
        out["exposure_vnd"] = 0
    if out.get("status") not in {"concluded", "needs_human", "cross_merchant"}:
        out["status"] = "needs_human"
    out["evidence"] = [str(x) for x in out.get("evidence") or [] if x]
    for key in ("hypotheses", "proposed_actions"):
        value = out.get(key)
        out[key] = [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []
    out["explanation_vi"] = str(out.get("explanation_vi") or "")
    return out


def _call_tool(tools: dict[str, Any], name: str, args: dict[str, Any]) -> Any:
    if name not in tools:
        return {"error": "UNKNOWN_TOOL"}
    try:
        return tools[name](**args)
    except (TypeError, ValueError):
        return {"error": "BAD_ARGUMENTS"}


def _run_agent_loop(
    agent_client: Any,
    tools: dict[str, Any],
    history: list[dict[str, Any]],
    max_calls: int,
    trace: list[dict[str, Any]],
    tool_outputs: list[Any],
) -> dict[str, Any] | None:
    """Let the model pick tools until it concludes. After ``max_calls`` it gets one turn to conclude."""
    while True:
        names = list(tools.keys()) if len(trace) < max_calls else []
        reply = agent_client.step(history, names)
        if not isinstance(reply, dict):
            return None
        call = reply.get("tool_call")
        if call and names:
            name = str(call.get("name") or "")
            args = dict(call.get("args") or {})
            t0 = time.perf_counter()
            result = _call_tool(tools, name, args)
            trace.append({
                "step": len(trace) + 1,
                "tool": name,
                "args": args,
                "result_digest": _summarize_result(name, result),
                "ms": round((time.perf_counter() - t0) * 1000, 1),
            })
            tool_outputs.append(result)
            history.append({"role": "tool", "name": name, "result": result})
            continue
        final = reply.get("final")
        return _normalize_final(final) if isinstance(final, dict) and final else None


def investigate_order(
    engine: ReconciliationEngine,
    conn: Any,
    merchant_id: str,
    order_id: str,
    engine_finding: dict[str, Any],
    actor: str = "agent_investigator",
    language: str = "vi",
    agent_client: Any | None = None,
    raw_pii_values: list[str] | None = None,
    force_mode: str | None = None,
) -> dict[str, Any]:
    """Run independent tool-calling investigation on one order, verify via R3, and audit log.

    The agent never receives engine conclusions (root_cause_code / open_exposure_vnd / reason_detail).
    Approval tier (L1/L2) is always computed server-side from ``engine_finding``.
    """
    load_backend_env()
    tools = build_scoped_toolset(engine, conn, merchant_id)
    max_calls = int(get_param("agent_max_tool_calls"))
    allowed_codes = set(engine.root_causes_by_code.keys())

    trace: list[dict[str, Any]] = []
    tool_outputs: list[Any] = []
    retries = 0
    model_name = os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL
    gateway: GeminiGateway | None = None
    fallback_reason: str | None = None

    if agent_client is None:
        mode_cfg = (force_mode or os.getenv("LLM_MODE", "fallback")).strip().lower()
        keys = load_gemini_keys()
        if mode_cfg != "live":
            fallback_reason = "CONFIGURED_SCRIPTED"
        elif not keys:
            fallback_reason = "NO_API_KEY"
        else:
            gateway = GeminiGateway(keys, load_model_chain())
            agent_client = GeminiToolAgent(gateway, sorted(allowed_codes))

    def verify(result: dict[str, Any], retry_count: int) -> dict[str, Any]:
        return verify_agent_result(
            agent_result=result,
            tool_outputs=tool_outputs,
            engine_finding=engine_finding,
            allowed_root_causes=allowed_codes,
            raw_pii_values=raw_pii_values,
            retries=retry_count,
        )

    agent_result: dict[str, Any] | None = None
    verifier_out: dict[str, Any] = {}

    if agent_client is not None:
        rc_catalog = [
            {
                "code": code,
                "name_vi": meta.get("name_vi"),
                "definition_vi": meta.get("definition_vi"),
                "default_owner": meta.get("default_owner"),
            }
            for code, meta in engine.root_causes_by_code.items()
        ]
        # Only the order id and the public catalog go in. The engine conclusion never does.
        history: list[dict[str, Any]] = [
            {
                "role": "system",
                "content": AGENT_INVESTIGATION_PROMPT.format(
                    merchant_id=merchant_id,
                    order_id=order_id,
                    max_tool_calls=max_calls,
                    root_causes_json=json.dumps(rc_catalog, ensure_ascii=False),
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Điều tra đơn {order_id}. "
                    f"Viết explanation_vi và reason bằng {'tiếng Anh' if language == 'en' else 'tiếng Việt'}."
                ),
            },
        ]
        try:
            agent_result = _run_agent_loop(agent_client, tools, history, max_calls, trace, tool_outputs)
            if agent_result is not None:
                verifier_out = verify(agent_result, 0)
                if not verifier_out["passed"]:
                    retries = 1
                    history.append({
                        "role": "verifier_feedback",
                        "failed_rules": verifier_out["failed_rules"],
                        "problems": _feedback_for_agent(verifier_out, str(agent_result.get("root_cause_code") or "")),
                    })
                    try:
                        second = _run_agent_loop(agent_client, tools, history, max_calls, trace, tool_outputs)
                    except GeminiUnavailable:
                        second = None  # keep the first answer; it goes to a human below
                    agent_result = second or agent_result
                    verifier_out = verify(agent_result, retries)
                if not verifier_out["passed"]:
                    agent_result["status"] = "needs_human"
                    agent_result["engine_comparison"] = {
                        "root_cause_code": engine_finding.get("root_cause_code"),
                        "open_exposure_vnd": engine_finding.get("open_exposure_vnd"),
                    }
            else:
                agent_result = {
                    "status": "needs_human",
                    "root_cause_code": None,
                    "exposure_vnd": None,
                    "hypotheses": [],
                    "evidence": [],
                    "explanation_vi": f"Agent chưa kết luận được sau {len(trace)} lần gọi công cụ (tối đa {max_calls}); chuyển người kiểm tra.",
                    "proposed_actions": [],
                    "owner_role": engine_finding.get("default_owner"),
                }
                verifier_out = {
                    "passed": False,
                    "checks": [{"rule": "LOOP", "code": "MAX_TOOL_CALLS", "passed": False, "detail": f"{len(trace)}/{max_calls} calls, no conclusion"}],
                    "failed_rules": ["MAX_TOOL_CALLS"],
                    "retries": 0,
                }
        except GeminiUnavailable as exc:
            fallback_reason = exc.reason
            agent_result = None

    mode_used = "live"
    if agent_result is None:
        mode_used = "scripted"
        agent_result, trace, tool_outputs = run_scripted_investigation(tools, order_id, engine_finding)
        verifier_out = verify(agent_result, 0)
    elif gateway is not None:
        model_name = gateway.model

    response = {
        **agent_result,
        "merchant_id": merchant_id,
        "order_id": order_id,
        "mode": mode_used,
        "model": model_name if mode_used == "live" else "scripted_fallback",
        "approval_tier": engine_finding.get("approval_tier"),
        "requires_dual_approval": engine_finding.get("requires_dual_approval"),
        "fallback_reason": fallback_reason,
        "llm_usage": gateway.usage() if gateway is not None else None,
        "verifier": verifier_out,
        "trace": trace,
    }

    if conn is not None:
        entry = write_audit_log(
            conn,
            merchant_id=merchant_id,
            order_id=order_id,
            event_type="AGENT_INVESTIGATION",
            actor=actor,
            details={
                "status": response.get("status"),
                "root_cause_code": response.get("root_cause_code"),
                "exposure_vnd": response.get("exposure_vnd"),
                "mode": mode_used,
                "model": response["model"],
                "fallback_reason": fallback_reason,
                "llm_usage": response["llm_usage"],
                "verifier_passed": verifier_out["passed"],
                "failed_rules": verifier_out["failed_rules"],
                "failed_details": [c["detail"] for c in verifier_out["checks"] if not c["passed"]],
                "steps": len(trace),
                "trace": trace,
                "hypotheses": response.get("hypotheses", []),
                "evidence": response.get("evidence", []),
                "explanation_vi": mask_text(response.get("explanation_vi") or "", raw_pii_values),
                "proposed_actions": [
                    {**a, "text": mask_text(str(a.get("text") or ""), raw_pii_values)}
                    for a in response.get("proposed_actions") or []
                ],
            },
        )
        response["investigation_id"] = entry["audit_id"]
    return response
