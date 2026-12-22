"""R3 Output Verifier (V1–V7) for Agent investigation, explain, draft-claim, and chat."""

from __future__ import annotations

import json
import re
from typing import Any

_ID_RE = re.compile(r"\b(?:ORD|PAY|STL|BNK|SHP|CTR|JNL|TKT|RFD)-\d+\b", re.IGNORECASE)
_NUM_RE = re.compile(r"-?\d{1,3}(?:[.,]\d{3})+|-?\d{4,}")
_EXECUTION_CLAIM_RE = re.compile(
    r"\b(?:đã hoàn tiền|đã gửi khiếu nại|đã ghi sổ|đã chuyển tiền|đã (?:lên|đặt) lịch|(?<!không )tự động kiểm tra lại|refunded the customer|already refunded|already submitted|posted to ledger|wire sent)\b",
    re.IGNORECASE,
)
_NOT_DONE_RE = re.compile(r"(?:chưa|không (?:có|thấy|ghi nhận))\s+(?:\w+\s+){0,3}$", re.IGNORECASE)
_PII_TOKEN_RE = re.compile(r"\[MASKED_(?:BUYER|PHONE|ADDRESS|EMAIL|ACCOUNT|NAME|PII)\]")
_VN_PHONE_RE = re.compile(r"(?<!\w)(?:\+84|0)[35789]\d{8}(?!\w)")


def _claims_execution(text: str) -> bool:
    """True for "đã hoàn tiền", but not for "chưa ghi nhận đã hoàn tiền"."""
    return any(not _NOT_DONE_RE.search(text[: m.start()]) for m in _EXECUTION_CLAIM_RE.finditer(text))


def _normalize_int_token(raw: str) -> int | None:
    cleaned = raw.strip().replace(" ", "")
    sign = -1 if cleaned.startswith("-") else 1
    digits = re.sub(r"[^\d]", "", cleaned)
    if not digits:
        return None
    val = int(digits)
    return sign * val


def _collect_numbers_from_obj(obj: Any, out: set[int]) -> None:
    if isinstance(obj, bool):
        return
    if isinstance(obj, int):
        if abs(obj) >= 1000:
            out.add(abs(obj))
            out.add(obj)
        return
    if isinstance(obj, float):
        iv = int(round(obj))
        if abs(iv) >= 1000:
            out.add(abs(iv))
            out.add(iv)
        return
    if isinstance(obj, str):
        for m in _NUM_RE.findall(obj):
            nv = _normalize_int_token(m)
            if nv is not None and abs(nv) >= 1000:
                out.add(abs(nv))
                out.add(nv)
        return
    if isinstance(obj, dict):
        for v in obj.values():
            _collect_numbers_from_obj(v, out)
    elif isinstance(obj, list):
        for item in obj:
            _collect_numbers_from_obj(item, out)


def _collect_ids_from_obj(obj: Any, out: set[str]) -> None:
    if isinstance(obj, str):
        for m in _ID_RE.findall(obj):
            out.add(m.upper())
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect_ids_from_obj(v, out)
    elif isinstance(obj, list):
        for item in obj:
            _collect_ids_from_obj(item, out)


def _extract_claimed_numbers(text: str) -> set[int]:
    nums: set[int] = set()
    # Skip ISO dates like 2026-12-02 or 2026
    scrubbed = re.sub(r"\b20\d{2}-\d{2}-\d{2}\b", " ", text)
    scrubbed = re.sub(r"\b(?:ORD|PAY|STL|BNK|SHP|CTR|JNL|TKT|RFD)-\d+\b", " ", scrubbed, flags=re.IGNORECASE)
    for m in _NUM_RE.findall(scrubbed):
        nv = _normalize_int_token(m)
        if nv is not None and abs(nv) >= 1000 and not (2020 <= abs(nv) <= 2030):
            nums.add(abs(nv))
    return nums


def verify_agent_result(
    agent_result: dict[str, Any],
    tool_outputs: list[Any],
    engine_finding: dict[str, Any],
    allowed_root_causes: set[str],
    raw_pii_values: list[str] | None = None,
    retries: int = 0,
) -> dict[str, Any]:
    """Run all 7 rules (V1–V7) against an Agent investigation JSON output."""
    allowed_nums: set[int] = set()
    allowed_ids: set[str] = set()
    _collect_numbers_from_obj(tool_outputs, allowed_nums)
    _collect_ids_from_obj(tool_outputs, allowed_ids)
    if engine_finding.get("order_id"):
        allowed_ids.add(str(engine_finding["order_id"]).upper())

    # The action text goes into the approval proposal, so it is held to the same rules.
    actions = [a for a in agent_result.get("proposed_actions") or [] if isinstance(a, dict)]
    explanation = "\n".join(
        [str(agent_result.get("explanation_vi") or ""), *(str(a.get("text") or "") for a in actions)]
    )
    serialized_for_nums = explanation + " " + json.dumps(agent_result.get("exposure_vnd", 0))
    claimed_nums = _extract_claimed_numbers(serialized_for_nums)
    bad_nums = sorted(n for n in claimed_nums if n not in allowed_nums)
    v1_ok = len(bad_nums) == 0

    claimed_ids: set[str] = set()
    _collect_ids_from_obj(agent_result.get("evidence") or [], claimed_ids)
    _collect_ids_from_obj(explanation, claimed_ids)
    _collect_ids_from_obj(agent_result.get("hypotheses") or [], claimed_ids)
    bad_ids = sorted(cid for cid in claimed_ids if cid not in allowed_ids)
    v2_ok = len(bad_ids) == 0

    agent_code = str(agent_result.get("root_cause_code") or "")
    engine_code = str(engine_finding.get("root_cause_code") or "")
    v3_ok = agent_code in allowed_root_causes and agent_code == engine_code

    agent_exp = int(agent_result.get("exposure_vnd") or 0)
    engine_exp = int(engine_finding.get("open_exposure_vnd") or 0)
    v4_ok = agent_exp == engine_exp

    v5_ok = not _claims_execution(explanation)

    pii_hit = bool(_PII_TOKEN_RE.search(explanation) or _VN_PHONE_RE.search(explanation))
    if not pii_hit and raw_pii_values:
        low_exp = explanation.lower()
        for val in raw_pii_values:
            clean = (val or "").strip()
            if len(clean) >= 4 and clean.lower() in low_exp:
                pii_hit = True
                break
    v6_ok = not pii_hit

    proposed_actions = agent_result.get("proposed_actions") or []
    v7_ok = True
    if engine_code in {"IN_TRANSIT", "NONE"} and len(proposed_actions) > 0:
        v7_ok = False

    checks = [
        {"rule": "V1", "code": "UNSUPPORTED_NUMBER", "passed": v1_ok, "detail": f"Unsupported: {bad_nums}" if not v1_ok else "OK"},
        {"rule": "V2", "code": "UNKNOWN_EVIDENCE", "passed": v2_ok, "detail": f"Unknown IDs: {bad_ids}" if not v2_ok else "OK"},
        {"rule": "V3", "code": "CODE_MISMATCH", "passed": v3_ok, "detail": f"Agent={agent_code} vs Engine={engine_code}" if not v3_ok else "OK"},
        {"rule": "V4", "code": "EXPOSURE_MISMATCH", "passed": v4_ok, "detail": f"Agent={agent_exp} vs Engine={engine_exp}" if not v4_ok else "OK"},
        {"rule": "V5", "code": "EXECUTION_CLAIM", "passed": v5_ok, "detail": "Claimed direct execution" if not v5_ok else "OK"},
        {"rule": "V6", "code": "PII_LEAK", "passed": v6_ok, "detail": "Buyer PII or mask token leaked" if not v6_ok else "OK"},
        {"rule": "V7", "code": "ACTION_ON_NO_LOSS", "passed": v7_ok, "detail": f"Actions forbidden on {engine_code}" if not v7_ok else "OK"},
    ]
    failed = [c["code"] for c in checks if not c["passed"]]
    return {
        "passed": len(failed) == 0,
        "checks": checks,
        "failed_rules": failed,
        "retries": retries,
    }


def verify_text_output(
    text: str,
    context_obj: Any,
    raw_pii_values: list[str] | None = None,
) -> dict[str, Any]:
    """Run V1, V2, V5, V6 on free-text explain/draft/chat outputs."""
    allowed_nums: set[int] = set()
    allowed_ids: set[str] = set()
    _collect_numbers_from_obj(context_obj, allowed_nums)
    _collect_ids_from_obj(context_obj, allowed_ids)

    bad_nums = sorted(n for n in _extract_claimed_numbers(text) if n not in allowed_nums)
    v1_ok = len(bad_nums) == 0

    claimed_ids: set[str] = set()
    _collect_ids_from_obj(text, claimed_ids)
    bad_ids = sorted(cid for cid in claimed_ids if cid not in allowed_ids)
    v2_ok = len(bad_ids) == 0

    v5_ok = not _claims_execution(text)
    pii_hit = bool(_VN_PHONE_RE.search(text))
    if not pii_hit and raw_pii_values:
        low_t = text.lower()
        for val in raw_pii_values:
            clean = (val or "").strip()
            if len(clean) >= 4 and clean.lower() in low_t:
                pii_hit = True
                break
    v6_ok = not pii_hit

    checks = [
        {"rule": "V1", "code": "UNSUPPORTED_NUMBER", "passed": v1_ok, "detail": f"Unsupported: {bad_nums}"},
        {"rule": "V2", "code": "UNKNOWN_EVIDENCE", "passed": v2_ok, "detail": f"Unknown IDs: {bad_ids}"},
        {"rule": "V5", "code": "EXECUTION_CLAIM", "passed": v5_ok, "detail": "Claimed direct execution"},
        {"rule": "V6", "code": "PII_LEAK", "passed": v6_ok, "detail": "Buyer PII leaked"},
    ]
    failed = [c["code"] for c in checks if not c["passed"]]
    return {"passed": len(failed) == 0, "checks": checks, "failed_rules": failed}
