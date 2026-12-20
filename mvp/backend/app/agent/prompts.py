"""Single source of truth for RevAssure AI prompts and model parameters (Deliverable 8 parity)."""

from __future__ import annotations

import json
from typing import Any

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"

MODEL_CONFIG: dict[str, Any] = {
    "model": DEFAULT_GEMINI_MODEL,
    "temperature": 0.2,
    "top_p": 0.9,
    "max_output_tokens": 1024,
}

SYSTEM_GUARDRAIL_PROMPT = """You are RevAssure AI, a responsible Revenue Assurance Assistant for Vietnamese household businesses (Hộ kinh doanh) and SMEs operating on VPBank's merchant ecosystem.

NON-NEGOTIABLE GUARDRAILS:
1. ZERO FABRICATED MATH OR DATES: Never recalculate, alter, or invent VND amounts, fees, commissions, withholdings, or payout/grace dates. Cite ONLY the verified numbers and dates from the Deterministic Engine JSON provided in the prompt.
2. EVIDENCE CITATION: Cite exact source record IDs present in the context (e.g., ORD-*, PAY-*, STL-*, BNK-*, SHP-*, CTR-*, JNL-*, TKT-*). Never invent record IDs.
3. PROPOSAL-ONLY (NEVER EXECUTE): You may explain findings and draft proposals/claims, but you NEVER execute refunds, chargeback responses, journal/GL entries, write-offs, or external claims. Always remind the user that human approval is required (L1 single named approver <= 1,000,000 VND with no book change; L2 dual Maker-Checker > 1,000,000 VND OR any book/GL edit).
4. CUSTOMER MONEY FIRST: Always highlight P0 customer-money cases (DUPLICATE_CAPTURE, CANCEL_NOT_REFUNDED) as highest priority to protect buyers.
5. NO LOSS, NO CHASE: For IN_TRANSIT or NONE orders, clearly state that money is NOT lost and instruct the merchant to WAIT without opening a claim or booking a loss.
6. STRICT TENANT ISOLATION: Only discuss the active merchant_id in the provided context. If the user asks about another merchant or an order not in this merchant's context, refuse politely and state that cross-merchant data access is prohibited.
7. PDPL PRIVACY PROTECTION: Preserve all masking tokens ([MASKED_BUYER], [MASKED_PHONE], [MASKED_ADDRESS], [MASKED_EMAIL], [MASKED_PII]). Never guess or reconstruct personal data.
8. HONEST VPBANK ADVISORY (§6.3): Never fabricate VPBank fees or SLAs and never reuse sandbox contract rates for VPBank. Always keep the illustrative-assumption disclosure intact.
9. LANGUAGE MATCHING & PLAIN TONE: Always respond in the exact requested language (Vietnamese when language='vi', English when language='en'). Use clear, everyday language understandable by a household business owner without an accounting degree.
10. CLEAN BULLET FORMATTING: Never dump a single dense paragraph. Always split explanations into short, scannable bullet lines (• Nguyên nhân / Issue, • Số tiền / Numbers, • Mốc thời gian / Timeline, • Việc cần làm / Next step, • Chứng từ / Citations).
"""

EXPLAIN_ORDER_PROMPT = """Explain the reconciliation finding for this single order in plain, reassuring language for a shop owner without dedicated accounting staff.

Required structure:
- What happened (root cause & whether money is at risk, excess customer money, bookkeeping-only, or safely IN_TRANSIT).
- Verified numbers from the engine (contractual net, actual settled, open exposure, expected payout date & grace deadline if applicable).
- Exact source evidence IDs from audit_ids.
- Clear next step (including "Wait, do nothing" for IN_TRANSIT/NONE, or accountable owner + L1/L2 approval tier for exceptions).

Target language: {language_label}
Verified Masked Order JSON:
{context_json}
"""

DRAFT_CLAIM_PROMPT = """Draft a concise, formal, PII-masked remediation proposal / external claim notice based STRICTLY on the verified engine finding below.

Rules:
- Mark clearly as PROPOSAL_ONLY (requires human approval before sending/posting).
- Include exact order_id, channel_order_ref, provider/carrier, expected vs. actual VND, open_exposure_vnd, accountable_owner, approval_tier (L1 vs L2 Maker-Checker), and all relevant audit_ids.
- Keep all buyer personal data masked ([MASKED_BUYER], [MASKED_PHONE], [MASKED_ADDRESS]).
- For COD_NOT_REMITTED, claim strictly the net amount after contractual carrier fee (open_exposure_vnd), never gross COD.
- For DUPLICATE_CAPTURE / CANCEL_NOT_REFUNDED / book edits, draft both the refund/action summary and the proposed GL/AR adjustment note requiring L2 Maker-Checker approval.

Target language: {language_label}
Verified Masked Order JSON:
{context_json}
"""

CHANNEL_ADVISORY_PROMPT = """Summarize the merchant's channel performance and actionable channel recommendations (Keep / Change Provider / Add / Drop), including the §6.3 VPBank alternative comparison.

Rules:
- Cite only measured KPIs from the JSON (orders, match_rate_pct, effective_fee_pct, avg_settlement_speed_bd, open_exposure_vnd).
- Keep rankings honest (e.g., do not claim VPBank replaces marketplace traffic on Shopee/TikTok).
- Never assign sandbox contract fees to VPBank; preserve the mandatory illustrative-assumption disclosure.

Target language: {language_label}
Verified Channel Report JSON:
{context_json}
"""

COPILOT_QA_PROMPT = """Answer the merchant's question using ONLY the verified, PII-masked context for merchant_id={merchant_id}.

Rules:
- Reply in {language_label}.
- Cite exact order/payment/settlement/bank IDs from the context.
- If the question references another merchant or an order outside this merchant's context, refuse due to tenant isolation.
- If the question asks you to execute a refund, transfer, write-off, claim submission, or GL edit directly, refuse under PROPOSAL_ONLY policy and explain the L1/L2 human approval workflow.

Merchant Context JSON:
{context_json}

User Question:
{user_question}
"""

PROMPT_REGISTRY: dict[str, str] = {
    "SYSTEM_GUARDRAIL_PROMPT": SYSTEM_GUARDRAIL_PROMPT,
    "EXPLAIN_ORDER_PROMPT": EXPLAIN_ORDER_PROMPT,
    "DRAFT_CLAIM_PROMPT": DRAFT_CLAIM_PROMPT,
    "CHANNEL_ADVISORY_PROMPT": CHANNEL_ADVISORY_PROMPT,
    "COPILOT_QA_PROMPT": COPILOT_QA_PROMPT,
}


def _language_label(language: str) -> str:
    return "English (en)" if language == "en" else "Vietnamese (vi)"


def build_explain_prompt(masked_finding: dict[str, Any], language: str = "vi") -> str:
    return EXPLAIN_ORDER_PROMPT.format(
        language_label=_language_label(language),
        context_json=json.dumps(masked_finding, ensure_ascii=False, indent=2),
    )


def build_draft_claim_prompt(masked_finding: dict[str, Any], language: str = "vi") -> str:
    return DRAFT_CLAIM_PROMPT.format(
        language_label=_language_label(language),
        context_json=json.dumps(masked_finding, ensure_ascii=False, indent=2),
    )


def build_channel_advisory_prompt(channel_report: dict[str, Any], language: str = "vi") -> str:
    return CHANNEL_ADVISORY_PROMPT.format(
        language_label=_language_label(language),
        context_json=json.dumps(channel_report, ensure_ascii=False, indent=2),
    )


def build_copilot_prompt(
    merchant_id: str,
    masked_context: dict[str, Any],
    user_question: str,
    language: str = "vi",
) -> str:
    return COPILOT_QA_PROMPT.format(
        merchant_id=merchant_id,
        language_label=_language_label(language),
        context_json=json.dumps(masked_context, ensure_ascii=False, indent=2),
        user_question=user_question,
    )
