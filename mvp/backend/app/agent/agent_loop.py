"""R2 Agent investigation loop with read-only tools, max 10 tool calls, R3 verifier & audit log."""

from __future__ import annotations

import json
import os
import re
import time
from typing import Any

from ..engine.params import get_param
from ..engine.reconciler import ReconciliationEngine
from ..governance.approval import write_audit_log
from .prompts import AGENT_INVESTIGATION_PROMPT, DEFAULT_GEMINI_MODEL, MODEL_CONFIG
from .scripted_agent import _summarize_result, run_scripted_investigation
from .tools import build_scoped_toolset
from .verifier import verify_agent_result


def _extract_json_block(text: str) -> dict[str, Any] | None:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.DOTALL).strip()
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        m = re.search(r"\{[\s\S]*\}", cleaned)
        if not m:
            return None
        try:
            parsed = json.loads(m.group(0))
            return parsed if isinstance(parsed, dict) else None
        except Exception:
            return None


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
    tools = build_scoped_toolset(engine, conn, merchant_id)
    max_calls = int(get_param("agent_max_tool_calls"))
    allowed_codes = set(engine.root_causes_by_code.keys())
    model_name = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)

    mode_cfg = (force_mode or os.getenv("LLM_MODE", "fallback")).strip().lower()
    use_scripted = agent_client is None and (mode_cfg != "live" or not os.getenv("GEMINI_API_KEY", "").strip())

    trace: list[dict[str, Any]] = []
    tool_outputs: list[Any] = []
    agent_result: dict[str, Any] | None = None
    mode_used = "scripted"
    verifier_out: dict[str, Any]
    retries = 0

    if use_scripted:
        agent_result, trace, tool_outputs = run_scripted_investigation(tools, order_id, engine_finding)
        verifier_out = verify_agent_result(
            agent_result=agent_result,
            tool_outputs=tool_outputs,
            engine_finding=engine_finding,
            allowed_root_causes=allowed_codes,
            raw_pii_values=raw_pii_values,
            retries=0,
        )
    elif agent_client is not None:
        # Injected fake/custom agent client for TDD and deterministic verification
        mode_used = "live"
        rc_catalog = [
            {
                "code": code,
                "name_vi": meta.get("name_vi"),
                "default_owner": meta.get("default_owner"),
            }
            for code, meta in engine.root_causes_by_code.items()
        ]
        system_prompt = AGENT_INVESTIGATION_PROMPT.format(
            merchant_id=merchant_id,
            order_id=order_id,
            max_tool_calls=max_calls,
            root_causes_json=json.dumps(rc_catalog, ensure_ascii=False),
        )
        history: list[dict[str, Any]] = [{"role": "system", "content": system_prompt}]
        calls_used = 0
        final_candidate: dict[str, Any] | None = None

        while calls_used < max_calls:
            step_resp = agent_client.step(history, list(tools.keys()))
            if not isinstance(step_resp, dict):
                break
            if "tool_call" in step_resp and step_resp["tool_call"]:
                tc = step_resp["tool_call"]
                tname = str(tc.get("name") or "")
                targs = dict(tc.get("args") or {})
                calls_used += 1
                if tname not in tools:
                    res: Any = {"error": f"UNKNOWN_TOOL:{tname}"}
                else:
                    t0 = time.perf_counter()
                    res = tools[tname](**targs)
                    ms = round((time.perf_counter() - t0) * 1000, 1)
                    trace.append({
                        "step": calls_used,
                        "tool": tname,
                        "args": targs,
                        "result_digest": _summarize_result(tname, res),
                        "ms": ms,
                    })
                tool_outputs.append(res)
                history.append({"role": "tool", "name": tname, "result": res})
                continue
            if "final" in step_resp and step_resp["final"]:
                final_candidate = step_resp["final"]
                break
            break

        if final_candidate is None:
            agent_result = {
                "status": "needs_human",
                "root_cause_code": None,
                "exposure_vnd": None,
                "hypotheses": [],
                "evidence": [],
                "explanation_vi": f"Agent đạt giới hạn {max_calls} lần gọi công cụ mà chưa kết luận; chuyển người kiểm tra.",
                "proposed_actions": [],
                "owner_role": engine_finding.get("default_owner"),
            }
            verifier_out = {
                "passed": False,
                "checks": [{"rule": "LOOP", "code": "MAX_TOOL_CALLS", "passed": False, "detail": f"Exceeded {max_calls} calls"}],
                "failed_rules": ["MAX_TOOL_CALLS"],
                "retries": 0,
            }
        else:
            verifier_out = verify_agent_result(
                agent_result=final_candidate,
                tool_outputs=tool_outputs,
                engine_finding=engine_finding,
                allowed_root_causes=allowed_codes,
                raw_pii_values=raw_pii_values,
                retries=0,
            )
            if not verifier_out["passed"]:
                retries = 1
                history.append({"role": "verifier_feedback", "failed_rules": verifier_out["failed_rules"]})
                retry_resp = agent_client.step(history, list(tools.keys()))
                retry_final = retry_resp.get("final") if isinstance(retry_resp, dict) else None
                if retry_final:
                    final_candidate = retry_final
                    verifier_out = verify_agent_result(
                        agent_result=final_candidate,
                        tool_outputs=tool_outputs,
                        engine_finding=engine_finding,
                        allowed_root_causes=allowed_codes,
                        raw_pii_values=raw_pii_values,
                        retries=1,
                    )
            if not verifier_out["passed"]:
                final_candidate = dict(final_candidate)
                final_candidate["status"] = "needs_human"
                final_candidate["engine_comparison"] = {
                    "root_cause_code": engine_finding.get("root_cause_code"),
                    "open_exposure_vnd": engine_finding.get("open_exposure_vnd"),
                }
            agent_result = final_candidate
    else:
        # Live Gemini execution via google-genai; safely falls back to scripted on error/timeout
        try:
            from google import genai
            from google.genai import types

            api_key = os.getenv("GEMINI_API_KEY", "").strip()
            client = genai.Client(api_key=api_key)
            # Gather evidence first using the exact same scoped read-only tools (logged in trace)
            _, trace, tool_outputs = run_scripted_investigation(tools, order_id, engine_finding)
            evidence_pack = {t["tool"]: out for t, out in zip(trace, tool_outputs) if t["tool"] not in {"draft_action", "schedule_recheck"}}
            rc_catalog = [
                {"code": code, "name_vi": meta.get("name_vi"), "default_owner": meta.get("default_owner")}
                for code, meta in engine.root_causes_by_code.items()
            ]
            system_prompt = AGENT_INVESTIGATION_PROMPT.format(
                merchant_id=merchant_id,
                order_id=order_id,
                max_tool_calls=max_calls,
                root_causes_json=json.dumps(rc_catalog, ensure_ascii=False),
            )
            prompt = (
                f"Investigate order {order_id} for merchant {merchant_id} using ONLY these tool results "
                f"(NO engine conclusions provided). Language: {language}.\n"
                f"Tool Results JSON:\n{json.dumps(evidence_pack, ensure_ascii=False)}"
            )
            cfg = types.GenerateContentConfig(
                system_instruction=system_prompt,
                temperature=float(MODEL_CONFIG["temperature"]),
                top_p=float(MODEL_CONFIG["top_p"]),
                max_output_tokens=int(MODEL_CONFIG["max_output_tokens"]),
                response_mime_type="application/json",
            )
            resp = client.models.generate_content(model=model_name, contents=prompt, config=cfg)
            parsed = _extract_json_block(getattr(resp, "text", "") or "")
            if not parsed:
                raise RuntimeError("Invalid JSON from Gemini agent")
            mode_used = "live"
            verifier_out = verify_agent_result(
                agent_result=parsed,
                tool_outputs=tool_outputs,
                engine_finding=engine_finding,
                allowed_root_causes=allowed_codes,
                raw_pii_values=raw_pii_values,
                retries=0,
            )
            if not verifier_out["passed"]:
                parsed["status"] = "needs_human"
                parsed["engine_comparison"] = {
                    "root_cause_code": engine_finding.get("root_cause_code"),
                    "open_exposure_vnd": engine_finding.get("open_exposure_vnd"),
                }
            agent_result = parsed
        except Exception:
            agent_result, trace, tool_outputs = run_scripted_investigation(tools, order_id, engine_finding)
            mode_used = "scripted"
            verifier_out = verify_agent_result(
                agent_result=agent_result,
                tool_outputs=tool_outputs,
                engine_finding=engine_finding,
                allowed_root_causes=allowed_codes,
                raw_pii_values=raw_pii_values,
                retries=0,
            )

    response = {
        **agent_result,
        "merchant_id": merchant_id,
        "order_id": order_id,
        "mode": mode_used,
        "model": model_name if mode_used == "live" else "scripted_fallback",
        "approval_tier": engine_finding.get("approval_tier"),
        "requires_dual_approval": engine_finding.get("requires_dual_approval"),
        "verifier": verifier_out,
        "trace": trace,
    }

    if conn is not None:
        write_audit_log(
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
                "verifier_passed": verifier_out["passed"],
                "failed_rules": verifier_out["failed_rules"],
                "steps": len(trace),
                "trace": trace,
                "hypotheses": response.get("hypotheses", []),
            },
        )
    return response
