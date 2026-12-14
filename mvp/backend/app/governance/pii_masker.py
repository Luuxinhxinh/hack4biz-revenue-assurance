"""PDPL (Vietnam Law No. 91/2025/QH15) PII masking firewall for order and evidence payloads."""

from __future__ import annotations

import copy
import re
from typing import Any

_PII_FIELD_PLACEHOLDERS: dict[str, str] = {
    "customer_name": "[MASKED_BUYER]",
    "payer_name": "[MASKED_BUYER]",
    "customer_phone_masked": "[MASKED_PHONE]",
    "phone": "[MASKED_PHONE]",
    "address": "[MASKED_ADDRESS]",
    "ship_address": "[MASKED_ADDRESS]",
    "contact_email": "[MASKED_EMAIL]",
    "email": "[MASKED_EMAIL]",
    "bank_account_no": "[MASKED_ACCOUNT]",
    "bank_account_name": "[MASKED_NAME]",
}

_EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
_VN_PHONE_RE = re.compile(r"(?<!\w)(?:\+84|0)[35789]\d{8}(?!\w)")
_MASKED_PHONE_RE = re.compile(r"(?<!\w)0\d{2}\*{2,4}\d{2,4}(?!\w)")


def mask_text(text: str, raw_pii_values: list[str] | None = None) -> str:
    """Scrub known raw PII strings plus conservative phone/email patterns from free text."""
    if not text:
        return text
    out = text
    if raw_pii_values:
        # Sort longest-first to avoid partial replacement leaving fragments
        unique = sorted(
            {v.strip() for v in raw_pii_values if isinstance(v, str) and len(v.strip()) >= 3},
            key=len,
            reverse=True,
        )
        for val in unique:
            pattern = re.compile(re.escape(val), re.IGNORECASE)
            out = pattern.sub("[MASKED_PII]", out)
    out = _EMAIL_RE.sub("[MASKED_EMAIL]", out)
    out = _VN_PHONE_RE.sub("[MASKED_PHONE]", out)
    out = _MASKED_PHONE_RE.sub("[MASKED_PHONE]", out)
    return out


def _collect_pii_values(obj: Any, collected: list[str]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in _PII_FIELD_PLACEHOLDERS and isinstance(v, str) and v.strip():
                collected.append(v.strip())
            else:
                _collect_pii_values(v, collected)
    elif isinstance(obj, list):
        for item in obj:
            _collect_pii_values(item, collected)


def _scrub_node(obj: Any, raw_pii_values: list[str]) -> Any:
    if isinstance(obj, dict):
        out: dict[str, Any] = {}
        for k, v in obj.items():
            if k in _PII_FIELD_PLACEHOLDERS and isinstance(v, str) and v.strip():
                out[k] = _PII_FIELD_PLACEHOLDERS[k]
            else:
                out[k] = _scrub_node(v, raw_pii_values)
        return out
    if isinstance(obj, list):
        return [_scrub_node(item, raw_pii_values) for item in obj]
    if isinstance(obj, str):
        return mask_text(obj, raw_pii_values)
    return obj


def mask_order_payload(payload: dict[str, Any], extra_pii_values: list[str] | None = None) -> dict[str, Any]:
    """Return a deep copy of payload with buyer PII fields masked and raw values scrubbed from text."""
    copied = copy.deepcopy(payload)
    collected: list[str] = list(extra_pii_values) if extra_pii_values else []
    _collect_pii_values(copied, collected)
    return _scrub_node(copied, collected)
