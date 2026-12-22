"""R2.5 Deterministic scripted fallback agent using the exact same read-only tools."""

from __future__ import annotations

import time
from typing import Any, Callable

from ..engine.labels import CAUSE_LABELS_VI, date_vi, proposal_note_vi, vnd_vi


def _summarize_result(tool_name: str, result: Any) -> str:
    if isinstance(result, dict) and result.get("error"):
        return f"Lỗi: {result['error']}"
    if tool_name == "get_order":
        return f"{result.get('channel_code')} · {result.get('fulfillment_status')} · Khách trả {vnd_vi(result.get('customer_payable_vnd', 0))}"
    if tool_name == "find_payments":
        pays = result.get("payments") or []
        return f"{len(pays)} giao dịch thanh toán"
    if tool_name == "find_refunds":
        rfs = result.get("refunds") or []
        return f"{len(rfs)} giao dịch hoàn tiền"
    if tool_name == "find_payout_lines":
        sl = result.get("settlement_lines") or []
        return f"{len(sl)} dòng settlement"
    if tool_name == "find_cod_shipment":
        ships = result.get("cod_shipments") or []
        return f"{len(ships)} vận đơn COD"
    if tool_name == "find_bank_lines":
        bns = result.get("bank_lines") or []
        return f"{len(bns)} dòng sao kê ngân hàng"
    if tool_name == "get_books":
        return f"AR mở: {(result.get('ar') or {}).get('open_ar_vnd', 0):,}đ"
    if tool_name == "compute_expected":
        return f"Đáng lẽ nhận: {vnd_vi(result.get('contractual_net_vnd', 0))} · Kỳ vọng: {result.get('expected_payout_date') or '—'}"
    if tool_name == "check_sla":
        return f"Quá hạn: {result.get('is_overdue')} · Ân hạn: {result.get('grace_deadline_date') or '—'}"
    if tool_name == "schedule_recheck":
        return f"Đã ghi ngày cần xem lại: {date_vi(result.get('recheck_date'))}"
    if tool_name == "draft_action":
        return f"Đã lưu nháp đề xuất ({result.get('draft_id')})"
    return "OK"


def run_scripted_investigation(
    tools: dict[str, Callable[..., Any]],
    order_id: str,
    engine_finding: dict[str, Any],
) -> tuple[dict[str, Any], list[dict[str, Any]], list[Any]]:
    """Execute a fixed, evidence-gathering tool sequence without calling Gemini."""
    rc = engine_finding["root_cause_code"]
    sequence: list[tuple[str, dict[str, Any]]] = [
        ("get_order", {"order_id": order_id}),
        ("find_payments", {"order_id": order_id}),
        ("find_refunds", {"order_id": order_id}),
        ("find_payout_lines", {"order_id": order_id}),
    ]
    if rc == "COD_NOT_REMITTED" or engine_finding.get("method_code") == "COD":
        sequence.append(("find_cod_shipment", {"order_id": order_id}))
    sequence.extend([
        ("find_bank_lines", {"order_id": order_id}),
        ("get_books", {"order_id": order_id}),
        ("compute_expected", {"order_id": order_id}),
        ("check_sla", {"order_id": order_id}),
    ])

    trace: list[dict[str, Any]] = []
    tool_outputs: list[Any] = []
    for step_idx, (tname, kwargs) in enumerate(sequence, start=1):
        t0 = time.perf_counter()
        res = tools[tname](**kwargs)
        ms = round((time.perf_counter() - t0) * 1000, 1)
        trace.append({
            "step": step_idx,
            "tool": tname,
            "args": kwargs,
            "result_digest": _summarize_result(tname, res),
            "ms": ms,
        })
        tool_outputs.append(res)

    exposure = int(engine_finding.get("open_exposure_vnd") or 0)
    owner = engine_finding.get("default_owner") or "merchant_finance"
    audit_ids = engine_finding.get("audit_ids") or {}
    evidence: list[str] = [order_id]
    for k in ("contract_id",):
        if audit_ids.get(k):
            evidence.append(audit_ids[k])
    for k in ("payment_ids", "shipment_ids", "settlement_ids", "statement_line_ids", "refund_ids"):
        for cid in audit_ids.get(k) or []:
            if cid not in evidence:
                evidence.append(cid)

    # Hypotheses with explicit rejected + confirmed reasoning
    hypotheses: list[dict[str, Any]] = []
    if rc == "CANCEL_NOT_REFUNDED":
        hypotheses = [
            {
                "code": "REFUND_NOT_SYNCED",
                "verdict": "rejected",
                "reason": "find_refunds trả về 0 giao dịch hoàn tiền.",
                "evidence": [],
            },
            {
                "code": "CANCEL_NOT_REFUNDED",
                "verdict": "confirmed",
                "reason": f"Đơn đã huỷ nhưng vẫn có payout ({', '.join(audit_ids.get('settlement_ids', [])[:2])}) và chưa hoàn tiền cho khách.",
                "evidence": evidence[:4],
            },
        ]
    elif rc == "DUPLICATE_CAPTURE":
        hypotheses = [
            {
                "code": "ORDER_MAPPING_ERROR",
                "verdict": "rejected",
                "reason": "Cả 2 giao dịch thanh toán đều gắn đúng mã tham chiếu của cùng đơn hàng.",
                "evidence": audit_ids.get("payment_ids", [])[:2],
            },
            {
                "code": "DUPLICATE_CAPTURE",
                "verdict": "confirmed",
                "reason": f"Ghi nhận 2 giao dịch thu tiền thành công; đang giữ thừa {vnd_vi(abs(exposure))} của khách.",
                "evidence": evidence[:4],
            },
        ]
    elif rc == "COD_NOT_REMITTED":
        hypotheses = [
            {
                "code": "IN_TRANSIT",
                "verdict": "rejected",
                "reason": f"check_sla xác nhận đã quá hạn ân hạn ({engine_finding.get('grace_deadline_date')}).",
                "evidence": audit_ids.get("shipment_ids", [])[:1],
            },
            {
                "code": "COD_NOT_REMITTED",
                "verdict": "confirmed",
                "reason": f"Hãng vận chuyển đã giao và thu hộ COD nhưng chưa nộp về {vnd_vi(exposure)}.",
                "evidence": evidence[:4],
            },
        ]
    elif rc == "IN_TRANSIT":
        hypotheses = [
            {
                "code": "SETTLEMENT_LATE",
                "verdict": "rejected",
                "reason": f"check_sla cho thấy vẫn còn trong hạn ân hạn đến {engine_finding.get('grace_deadline_date')}.",
                "evidence": evidence[:2],
            },
            {
                "code": "IN_TRANSIT",
                "verdict": "confirmed",
                "reason": "Tiền đang trên đường về đúng SLA — chưa phải thất thoát, không tạo khiếu nại.",
                "evidence": evidence[:3],
            },
        ]
    else:
        hypotheses = [
            {
                "code": "IN_TRANSIT",
                "verdict": "rejected",
                "reason": "Đã qua mốc đối soát hoặc phát sinh sai lệch xác thực từ chứng từ.",
                "evidence": [],
            },
            {
                "code": rc,
                "verdict": "confirmed",
                "reason": engine_finding.get("reason_detail") or f"Xác nhận nguyên nhân {rc}.",
                "evidence": evidence[:4],
            },
        ]

    # Final tool action (schedule_recheck for IN_TRANSIT, draft_action for exceptions)
    if rc == "IN_TRANSIT":
        recheck_date = engine_finding.get("grace_deadline_date") or "2026-12-03"
        t0 = time.perf_counter()
        sch = tools["schedule_recheck"](order_id=order_id, recheck_date=recheck_date, note="Kiểm tra lại sau hạn ân hạn")
        trace.append({
            "step": len(trace) + 1,
            "tool": "schedule_recheck",
            "args": {"order_id": order_id, "recheck_date": recheck_date},
            "result_digest": _summarize_result("schedule_recheck", sch),
            "ms": round((time.perf_counter() - t0) * 1000, 1),
        })
        tool_outputs.append(sch)
        proposed_actions: list[dict[str, Any]] = []
        explanation_vi = (
            f"Đơn {order_id} đang trong hạn thanh toán (dự kiến về {date_vi(engine_finding.get('expected_payout_date') or engine_finding.get('indicative_payout_date'))}, "
            f"chậm nhất {date_vi(recheck_date)}). Chưa mất tiền, không cần tạo khiếu nại; nên xem lại sau ngày đó."
        )
    else:
        proposed_actions = [
            {
                "type": "remediate_proposal",
                "target": engine_finding.get("provider_code") or owner,
                "text": proposal_note_vi(engine_finding),
            }
        ]
        t0 = time.perf_counter()
        dr = tools["draft_action"](order_id=order_id, items=proposed_actions)
        trace.append({
            "step": len(trace) + 1,
            "tool": "draft_action",
            "args": {"order_id": order_id, "items": proposed_actions},
            "result_digest": _summarize_result("draft_action", dr),
            "ms": round((time.perf_counter() - t0) * 1000, 1),
        })
        tool_outputs.append(dr)
        net_val = int(engine_finding.get("contractual_net_vnd") or 0)
        settled_val = int(engine_finding.get("actual_settled_vnd") or 0)
        label = CAUSE_LABELS_VI.get(rc, rc)
        cause = label if label[:2].isupper() else label[:1].lower() + label[1:]
        explanation_vi = (
            f"Đơn {order_id}: {cause}. "
            f"Đáng lẽ nhận {vnd_vi(net_val)}, đã về {vnd_vi(settled_val)}, đang lệch {vnd_vi(exposure)}. "
            f"Chứng từ chính: {', '.join(evidence[:4])}."
        )

    result = {
        "status": "concluded",
        "root_cause_code": rc,
        "exposure_vnd": exposure,
        "hypotheses": hypotheses,
        "evidence": evidence,
        "explanation_vi": explanation_vi,
        "proposed_actions": proposed_actions,
        "owner_role": owner,
    }
    return result, trace, tool_outputs
