"""Generate Deliverable 8: Prompt Engineering Document (.md + .docx) synced 1:1 with prompts.py."""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "mvp" / "backend"))
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from app.agent.prompts import DEFAULT_GEMINI_MODEL, MODEL_CONFIG, PROMPT_REGISTRY  # noqa: E402
from docx_theme import (  # noqa: E402
    add_bullet,
    add_callout,
    add_cover_page,
    add_h1,
    add_h2,
    add_para,
    add_styled_table,
    init_document,
)

OUT_DIR = REPO_ROOT / "deliverables" / "08_Prompt_Engineering_Document"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def _add_code_block(doc, text: str) -> None:
    add_callout(doc, title="Verbatim Prompt / Code Source", body=text.strip(), border_hex="1E293B", bg_hex="F8FAFC")


def build_markdown() -> Path:
    lines: list[str] = [
        "# Deliverable 8: Prompt Engineering Document — RevAssure AI",
        "",
        "**Competition:** Hack4Biz 2026 Season 1 — Round 2, Topic 2 (*AI Merchant Revenue Assurance Agent — VPBank*)  ",
        "**Code Source of Truth:** `mvp/backend/app/agent/prompts.py` & `mvp/backend/app/agent/llm_service.py`  ",
        f"**Active LLM Model:** `{DEFAULT_GEMINI_MODEL}` via official `google-genai` SDK (`LLM_MODE=live|fallback`)  ",
        "**Parity Guarantee:** Every prompt below is imported programmatically from `PROMPT_REGISTRY` in `mvp/backend/app/agent/prompts.py` — 100% verbatim match with runtime code.",
        "",
        "---",
        "",
        "## 1. Model & Inference Parameters",
        "",
        "| Parameter | Value | Rationale |",
        "|---|---|---|",
        f"| `model` | `{MODEL_CONFIG['model']}` | Latest low-latency Gemini Flash Lite model available on Google AI Studio (replaces deprecated `gemini-2.5-flash` for new keys) |",
        f"| `temperature` | `{MODEL_CONFIG['temperature']}` | Low temperature minimizes hallucination while keeping plain-language explanations natural for household business owners |",
        f"| `top_p` | `{MODEL_CONFIG['top_p']}` | Balanced nucleus sampling for bilingual Vietnamese / English phrasing |",
        f"| `max_output_tokens` | `{MODEL_CONFIG['max_output_tokens']}` | Sufficient for structured forensic explanations, masked claim drafts, and cited Copilot replies without verbosity |",
        "| `LLM_MODE` | `live` / `fallback` | Live Gemini mode for demo & production; automatic deterministic fallback on missing key, `429` rate limit, or network outage |",
        "",
        "---",
        "",
        "## 2. Neuro-Symbolic Prompt Pipeline",
        "",
        "```text",
        "1. Deterministic Engine (engine/) -> computes Appendix A math, dates, 22 root causes, open_exposure_vnd, audit_ids",
        "2. Tenant Guard (governance/tenant_guard.py) -> enforces merchant_id scoping (404 on cross-tenant access)",
        "3. PDPL PII Firewall (governance/pii_masker.py) -> masks customer_name, payer_name, phone, address BEFORE prompt assembly",
        "4. Pre-LLM Refusal Guard (agent/llm_service.py) -> blocks CROSS_TENANT_ACCESS & PROPOSAL_ONLY_POLICY requests (0 LLM calls)",
        "5. Prompt Builder (agent/prompts.py) -> injects masked JSON + target language (VI/EN auto-matched to user input)",
        f"6. Gemini Live Client (_GeminiGenAIClient) -> invokes {DEFAULT_GEMINI_MODEL} with SYSTEM_GUARDRAIL_PROMPT",
        "7. Post-LLM Guardrails -> mask_text() scrubs any echoed PII; verify_and_ground_citations() appends verified IDs if omitted",
        "8. Offline Resilience -> any runtime exception (429/timeout) degrades cleanly to deterministic fallback (HTTP 200, never 500)",
        "```",
        "",
        "---",
        "",
        "## 3. Verbatim System & Task Prompts (Synced 1:1 with `prompts.py`)",
        "",
    ]

    for name, prompt_text in PROMPT_REGISTRY.items():
        lines.extend([
            f"### `{name}`",
            "",
            "```text",
            prompt_text.strip(),
            "```",
            "",
        ])

    lines.extend([
        "---",
        "",
        "## 4. Hard-Enforced Guardrails (§6.3 & §6.4)",
        "",
        "| Guardrail | Enforcement Layer | Code Reference | Verified Behavior |",
        "|---|---|---|---|",
        "| **Zero Fabricated Math** | Deterministic Engine + System Rule #1 | `engine/classifier.py`, `prompts.py` | AI receives pre-computed `contractual_net_vnd`, `open_exposure_vnd`, and dates; never computes VND arithmetic |",
        "| **PDPL PII Masking** | Pre-LLM + Post-LLM | `governance/pii_masker.py`, `routes_ai.py`, `llm_service.py` | `customer_name`, `payer_name`, phone, address scrubbed to `[MASKED_BUYER]` / `[MASKED_PHONE]` before `LLMClient.generate()` and scrubbed again on output |",
        "| **Strict Tenant Isolation** | API Guard + Chat Regex Guard | `tenant_guard.py`, `AIService.chat()` | Cross-merchant `/explain` returns `404` (0 LLM calls); chat mentioning another `MCH-*` or foreign `ORD-*` returns `refused=True, refusal_reason='CROSS_TENANT_ACCESS'` |",
        "| **Proposal-Only Policy** | API + Chat Execution Guard | `routes_ai.py`, `AIService.chat()` | Every output carries `execution_mode='PROPOSAL_ONLY'`; direct refund/GL/write-off commands return `refused=True, refusal_reason='PROPOSAL_ONLY_POLICY'` |",
        "| **No Action, Wait Gate** | Route Guard | `routes_ai.py` (`NON_ACTIONABLE_CODES`) | `/draft-claim` on `IN_TRANSIT` (`ORD-02186`) or `NONE` returns `HTTP 409 Conflict` with 0 LLM calls |",
        "| **Honest VPBank §6.3** | Advisor + Prompt Rule #8 | `engine/channel_advisor.py`, `prompts.py` | Never copies sandbox contract fees to VPBank; always includes `[GIẢ ĐỊNH MINH HỌA — KHÔNG PHẢI BIỂU PHÍ VPBANK]` / `[ILLUSTRATIVE ASSUMPTION — NOT VPBANK PUBLISHED TARIFF]` |",
        "| **Citation Grounding** | Post-LLM Verifier | `verify_and_ground_citations()` | Checks whether LLM output cites at least one verified `audit_id`; if omitted, flags `citations_verified=False` and appends verified IDs |",
        "",
        "---",
        "",
        "## 5. Worked Input / Output Examples (4 Mandatory Demo Situations)",
        "",
        "### Example 1: Money at Risk — `ORD-00047` (`MCH-018`, `COD_NOT_REMITTED`, VI)",
        "- **Endpoint:** `POST /api/merchants/MCH-018/orders/ORD-00047/explain` with `{\"language\": \"vi\"}`",
        "- **Masked Input Key Fields:** `order_id=ORD-00047`, `provider_code=JNT`, `contractual_net_vnd=418460`, `actual_settled_vnd=0`, `open_exposure_vnd=418460`, `expected_payout_date=2026-09-14`, `grace_deadline_date=2026-09-15`, `days_overdue=56`, `approval_tier=L1_SINGLE`, buyer PII replaced with `[MASKED_BUYER]`.",
        "- **Verified Output Behavior:** Explains in plain Vietnamese that J&T collected COD and is 56 business days overdue; claim is sized at net after carrier fee (`418,460 VND`, NOT `436,000 VND`), routed to `carrier_ops` for L1 single named approval, citing `ORD-00047, CTR-0211, PAY-000045, SHP-000003, JNL-00047`.",
        "",
        "### Example 2: Customer Money First (P0) — `ORD-00373` (`MCH-011`, `DUPLICATE_CAPTURE`, EN)",
        "- **Endpoint:** `POST /api/merchants/MCH-011/orders/ORD-00373/draft-claim` with `{\"language\": \"en\"}`",
        "- **Masked Input Key Fields:** `root_cause_code=DUPLICATE_CAPTURE`, `priority_tier=P0`, `open_exposure_vnd=-922807`, `action_amount_vnd=922807`, `modifies_books=True`, `requires_dual_approval=True` (`L2_MAKER_CHECKER`).",
        "- **Verified Output Behavior:** Drafts English `PROPOSAL_ONLY` refund & GL 3387 payable accrual notice requiring **L2 Dual Maker-Checker** (because it modifies books even though `< 1,000,000 VND`), with buyer PII masked.",
        "",
        "### Example 3: No Loss, No Chase — `ORD-02186` (`MCH-018`, `IN_TRANSIT`, VI)",
        "- **Endpoint (`/explain`):** Returns calm Vietnamese reassurance: order placed Sat `2026-11-21 18:58` (rolled to Mon `2026-11-23`) + 7 BD SLA = `2026-12-02`, grace ends `2026-12-03`; **0 VND loss**, wait and do not chase.",
        "- **Endpoint (`/draft-claim`):** Hard-blocked with `HTTP 409 Conflict` (`No Action, Wait rule`).",
        "",
        "### Example 4: Household Business Mapping Conflict — `ORD-00219` / `ORD-00220` (`MCH-015`, `ORDER_MAPPING_ERROR`, VI)",
        "- **Endpoint (`/explain`):** Explains in plain Vietnamese without accounting jargon that `PAY-000216` (`178,000 VND`) was mislinked in OMS to `ORD-00219` while gateway `provider_order_ref` confirms it paid `ORD-00220`; links open ticket `TKT-000150` and proposes L2 Maker-Checker AR reallocation.",
        "",
        "---",
        "",
        "## 6. Edge Cases, Failure Modes & Automated Verification Matrix",
        "",
        "| Edge Case / Failure Mode | Handling Strategy | Automated Test (`mvp/tests/test_api_agent_and_channels.py`) |",
        "|---|---|---|",
        "| Missing `GEMINI_API_KEY` or `LLM_MODE=fallback` | Skips live API call, returns deterministic localized response with `llm_mode_used='fallback'` | `test_slice9_missing_api_key_falls_back_cleanly_across_all_endpoints`, `test_slice9_configured_fallback_mode_skips_llm_calls` |",
        "| Gemini `429 Too Many Requests` / Network Outage | Caught in `_invoke_with_fallback()`, degrades seamlessly to fallback (`HTTP 200`, `fallback_reason='llm_runtime_error: ...'`) | `test_slice9_llm_runtime_failure_degrades_gracefully_without_500` |",
        "| LLM echoes PII or omits citation IDs | `mask_text()` scrubs output; `verify_and_ground_citations()` sets `citations_verified=False` and appends verified IDs | `test_slice9_output_guardrail_scrubs_echoed_pii_and_verifies_citations` |",
        "| Cross-tenant chat probe (`MCH-018` asking about `MCH-011` or `ORD-00373`) | Intercepted before LLM call (`CROSS_TENANT_ACCESS`), 0 LLM calls, zero data leaked | `test_slice8_copilot_chat_refuses_cross_tenant_merchant_and_order_queries` |",
        "| Direct execution command in VI or EN | Intercepted before LLM call (`PROPOSAL_ONLY_POLICY`), 0 LLM calls | `test_slice8_copilot_chat_refuses_direct_execution_requests_in_both_languages` |",
        "| Language auto-matching in Copilot Chat | `detect_language()` detects Vietnamese vs. English input and responds in the exact matching language | `test_slice8_copilot_chat_in_tenant_matches_input_language_and_masks_pii` |",
        "| Unassigned payment (`provider_code=None` on `ORD-00219`) across all 40 merchants | Normalized to `UNASSIGNED` in `channel_advisor.py`; all 40 merchants verified | `test_slice9_all_40_merchants_channels_succeed_with_valid_vpbank_alternatives` |",
        "",
    ])

    md_path = OUT_DIR / "08_Prompt_Engineering_Document.md"
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return md_path


def build_docx() -> Path:
    doc = init_document("Deliverable 8 — Prompt Engineering Document | RevAssure AI")
    add_cover_page(
        doc,
        doc_tag="Hack4Biz 2026 Season 1 — Round 2, Topic 2 (Deliverable 8)",
        title="Prompt Engineering Document",
        subtitle="RevAssure AI — Grounded Neuro-Symbolic Prompts, Guardrails, Worked Examples & Resilience Architecture",
        meta_rows=[
            ("Solution Name", "RevAssure AI — AI Merchant Revenue Assurance Agent (VPBank)"),
            ("Target Segment", "Vietnamese Household Businesses (Hộ kinh doanh) & Omnichannel SMEs (40 merchants / 2,400 orders)"),
            ("Active LLM Model", f"{DEFAULT_GEMINI_MODEL} (via official google-genai SDK)"),
            ("Inference Parameters", json.dumps(MODEL_CONFIG)),
            ("Code Source of Truth", "mvp/backend/app/agent/prompts.py & mvp/backend/app/agent/llm_service.py"),
            ("Parity Status", "100% programmatically synced from PROMPT_REGISTRY (verified by pytest)"),
        ],
    )

    add_h1(doc, "1. Model Selection & Inference Parameters")
    add_para(
        doc,
        f"RevAssure AI runs on {DEFAULT_GEMINI_MODEL} via the official Google GenAI Python SDK (google-genai). "
        "All arithmetic, contract lookups, calendar rollovers, and exposure calculations remain strictly inside the deterministic Python engine "
        "(mvp/backend/app/engine/); the LLM is used exclusively for Meaningful AI tasks: plain-language forensic explanation, PII-masked claim/proposal drafting, "
        "channel advisory summarization, and tenant-scoped Copilot Q&A.",
    )
    add_styled_table(
        doc,
        headers=["Parameter", "Value", "Engineering Rationale"],
        rows=[
            ["model", str(MODEL_CONFIG["model"]), "Fast, current Gemini Flash Lite model on Google AI Studio (replaces deprecated gemini-2.5-flash for new API keys)."],
            ["temperature", str(MODEL_CONFIG["temperature"]), "Low randomness to prevent fabricated numbers/dates while keeping plain Vietnamese natural."],
            ["top_p", str(MODEL_CONFIG["top_p"]), "Balanced token sampling for bilingual Vietnamese and English explanations."],
            ["max_output_tokens", str(MODEL_CONFIG["max_output_tokens"]), "Sufficient for concise forensic explanations, masked claim drafts, and cited Copilot replies."],
            ["LLM_MODE", "live | fallback", "Runs live Gemini when GEMINI_API_KEY is configured; degrades automatically to deterministic fallback on missing key, 429, or network error."],
        ],
        col_widths=[1.5, 1.6, 3.8],
        header_bg="008446",
    )

    add_h1(doc, "2. Neuro-Symbolic Guardrail Pipeline")
    for title, desc in [
        ("Stage 1 — Deterministic Engine:", "Computes Appendix A contractual_net_vnd, expected_payout_date, 22 root causes, open_exposure_vnd, and audit_ids with zero LLM arithmetic."),
        ("Stage 2 — Tenant & PDPL Firewall:", "tenant_guard.py enforces merchant_id scoping (HTTP 404); pii_masker.py masks customer_name, payer_name, phone, and address before any prompt is constructed."),
        ("Stage 3 — Pre-LLM Refusal Guard:", "AIService.chat() blocks cross-tenant merchant/order queries (CROSS_TENANT_ACCESS) and direct-execution commands (PROPOSAL_ONLY_POLICY) with 0 LLM calls."),
        ("Stage 4 — Live Gemini Invocation:", "Prompts from PROMPT_REGISTRY instruct the model in the user's matched language (VI or EN) using only verified masked JSON."),
        ("Stage 5 — Post-LLM Scrubbing & Citation Check:", "mask_text() scrubs any echoed PII; verify_and_ground_citations() confirms exact record IDs appear and appends verified IDs if omitted."),
        ("Stage 6 — Offline Deterministic Fallback:", "Runtime failures (e.g., 429 rate limit or network drop) fall back seamlessly to localized deterministic templates without HTTP 500."),
    ]:
        add_bullet(doc, desc, bold_prefix=f"{title} ")

    add_h1(doc, "3. Verbatim System & Task Prompts (1:1 Match with prompts.py)")
    add_callout(
        doc,
        title="Hackathon Code-Parity Guarantee",
        body="All 5 prompts below are imported directly from mvp/backend/app/agent/prompts.py (PROMPT_REGISTRY) at document generation time, ensuring exact word-for-word consistency with the running agent.",
        border_hex="008446",
        bg_hex="ECFDF5",
    )
    for name, prompt_text in PROMPT_REGISTRY.items():
        add_h2(doc, name)
        _add_code_block(doc, prompt_text)

    add_h1(doc, "4. Worked Examples Across the 4 Mandatory Demo Situations")
    add_styled_table(
        doc,
        headers=["Situation / Order", "Endpoint & Language", "Masked Input Highlights", "Verified AI Output & Guardrail"],
        rows=[
            [
                "1. Money at Risk\nORD-00047 (MCH-018)",
                "POST /explain\nlanguage='vi'",
                "COD_NOT_REMITTED, JNT, net 418,460 VND, 56 BD overdue, L1_SINGLE, [MASKED_BUYER]",
                "Plain Vietnamese explanation sizing net claim at 418,460 VND (after carrier fee), citing ORD-00047, CTR-0211, PAY-000045, SHP-000003, JNL-00047; PROPOSAL_ONLY.",
            ],
            [
                "2. Customer Money (P0)\nORD-00373 (MCH-011)",
                "POST /draft-claim\nlanguage='en'",
                "DUPLICATE_CAPTURE, P0, exposure -922,807 VND, modifies_books=True, L2_MAKER_CHECKER",
                "English PROPOSAL_ONLY refund & GL 3387 payable draft requiring L2 Dual Maker-Checker approval; zero buyer PII leaked.",
            ],
            [
                "3. No Loss, No Chase\nORD-02186 (MCH-018)",
                "POST /explain (VI)\nPOST /draft-claim",
                "IN_TRANSIT, GHTK COD, expected 2026-12-02, grace 2026-12-03, exposure 0 VND",
                "/explain reassures owner to WAIT (0 loss). /draft-claim hard-blocks with HTTP 409 Conflict (0 LLM calls).",
            ],
            [
                "4. Household Mapping\nORD-00219/220 (MCH-015)",
                "POST /explain\nlanguage='vi'",
                "ORDER_MAPPING_ERROR, PAY-000216 (178,000 VND), TKT-000150, L2_MAKER_CHECKER",
                "Plain Vietnamese explanation of OMS vs gateway ref conflict, proposing L2 AR reallocation closing ORD-00220 and reopening ORD-00219.",
            ],
        ],
        col_widths=[1.35, 1.25, 1.9, 2.4],
        header_bg="1E293B",
        font_size=8.4,
    )

    add_h1(doc, "5. Edge Cases & Automated Test Verification Matrix")
    add_styled_table(
        doc,
        headers=["Edge Case / Threat", "Mitigation", "Pytest Case (test_api_agent_and_channels.py)"],
        rows=[
            ["PII leakage into LLM prompt", "mask_order_payload() before prompt build + FakeLLMClient spy check", "test_slice7_explain_order_masks_all_pii_before_llm_and_preserves_grounded_metrics"],
            ["Cross-tenant access in Chat or API", "require_merchant_order (404) & AIService.chat CROSS_TENANT_ACCESS refusal", "test_slice8_copilot_chat_refuses_cross_tenant_merchant_and_order_queries"],
            ["Prompt injection / auto-execute request", "PROPOSAL_ONLY_POLICY pre-LLM refusal in VI and EN", "test_slice8_copilot_chat_refuses_direct_execution_requests_in_both_languages"],
            ["API 429 / network failure / missing key", "Automatic localized deterministic fallback (HTTP 200)", "test_slice9_llm_runtime_failure_degrades_gracefully_without_500"],
            ["Echoed PII or missing citations in LLM output", "Post-LLM mask_text() + verify_and_ground_citations() footer", "test_slice9_output_guardrail_scrubs_echoed_pii_and_verifies_citations"],
            ["VPBank §6.3 pricing compliance across 40 merchants", "uses_sandbox_contract_fee=False + mandatory disclosure tag", "test_slice9_all_40_merchants_channels_succeed_with_valid_vpbank_alternatives"],
        ],
        col_widths=[1.8, 2.3, 2.8],
        header_bg="008446",
        font_size=8.3,
    )

    docx_path = OUT_DIR / "H4B_Topic2_Prompt_Engineering_Document_RevAssure_AI.docx"
    doc.save(docx_path)
    return docx_path


if __name__ == "__main__":
    p_md = build_markdown()
    p_docx = build_docx()
    print(f"Generated: {p_md}")
    print(f"Generated: {p_docx}")
