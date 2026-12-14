# Deliverable 8: Prompt Engineering Document — RevAssure AI

**Competition:** Hack4Biz 2026 Season 1 — Round 2, Topic 2 (*AI Merchant Revenue Assurance Agent — VPBank*)  
**Code Source of Truth:** `mvp/backend/app/agent/prompts.py` & `mvp/backend/app/agent/llm_service.py`  
**Active LLM Model:** `gemini-3.5-flash-lite` via official `google-genai` SDK (`LLM_MODE=live|fallback`)  
**Parity Guarantee:** Every prompt below is imported programmatically from `PROMPT_REGISTRY` in `mvp/backend/app/agent/prompts.py` — 100% verbatim match with runtime code.

---

## 1. Model & Inference Parameters

| Parameter | Value | Rationale |
|---|---|---|
| `model` | `gemini-3.5-flash-lite` | Latest low-latency Gemini Flash Lite model available on Google AI Studio (replaces deprecated `gemini-2.5-flash` for new keys) |
| `temperature` | `0.2` | Low temperature minimizes hallucination while keeping plain-language explanations natural for household business owners |
| `top_p` | `0.9` | Balanced nucleus sampling for bilingual Vietnamese / English phrasing |
| `max_output_tokens` | `1024` | Sufficient for structured forensic explanations, masked claim drafts, and cited Copilot replies without verbosity |
| `LLM_MODE` | `live` / `fallback` | Live Gemini mode for demo & production; automatic deterministic fallback on missing key, `429` rate limit, or network outage |

---

## 2. Neuro-Symbolic Prompt Pipeline

```text
1. Deterministic Engine (engine/) -> computes Appendix A math, dates, 22 root causes, open_exposure_vnd, audit_ids
2. Tenant Guard (governance/tenant_guard.py) -> enforces merchant_id scoping (404 on cross-tenant access)
3. PDPL PII Firewall (governance/pii_masker.py) -> masks customer_name, payer_name, phone, address BEFORE prompt assembly
4. Pre-LLM Refusal Guard (agent/llm_service.py) -> blocks CROSS_TENANT_ACCESS & PROPOSAL_ONLY_POLICY requests (0 LLM calls)
5. Prompt Builder (agent/prompts.py) -> injects masked JSON + target language (VI/EN auto-matched to user input)
6. Gemini Live Client (_GeminiGenAIClient) -> invokes gemini-3.5-flash-lite with SYSTEM_GUARDRAIL_PROMPT
7. Post-LLM Guardrails -> mask_text() scrubs any echoed PII; verify_and_ground_citations() appends verified IDs if omitted
8. Offline Resilience -> any runtime exception (429/timeout) degrades cleanly to deterministic fallback (HTTP 200, never 500)
```

---

## 3. Verbatim System & Task Prompts (Synced 1:1 with `prompts.py`)

### `SYSTEM_GUARDRAIL_PROMPT`

```text
You are RevAssure AI, a responsible Revenue Assurance Assistant for Vietnamese household businesses (Hộ kinh doanh) and SMEs operating on VPBank's merchant ecosystem.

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
```

### `EXPLAIN_ORDER_PROMPT`

```text
Explain the reconciliation finding for this single order in plain, reassuring language for a shop owner without dedicated accounting staff.

Required structure:
- What happened (root cause & whether money is at risk, excess customer money, bookkeeping-only, or safely IN_TRANSIT).
- Verified numbers from the engine (contractual net, actual settled, open exposure, expected payout date & grace deadline if applicable).
- Exact source evidence IDs from audit_ids.
- Clear next step (including "Wait, do nothing" for IN_TRANSIT/NONE, or accountable owner + L1/L2 approval tier for exceptions).

Target language: {language_label}
Verified Masked Order JSON:
{context_json}
```

### `DRAFT_CLAIM_PROMPT`

```text
Draft a concise, formal, PII-masked remediation proposal / external claim notice based STRICTLY on the verified engine finding below.

Rules:
- Mark clearly as PROPOSAL_ONLY (requires human approval before sending/posting).
- Include exact order_id, channel_order_ref, provider/carrier, expected vs. actual VND, open_exposure_vnd, accountable_owner, approval_tier (L1 vs L2 Maker-Checker), and all relevant audit_ids.
- Keep all buyer personal data masked ([MASKED_BUYER], [MASKED_PHONE], [MASKED_ADDRESS]).
- For COD_NOT_REMITTED, claim strictly the net amount after contractual carrier fee (open_exposure_vnd), never gross COD.
- For DUPLICATE_CAPTURE / CANCEL_NOT_REFUNDED / book edits, draft both the refund/action summary and the proposed GL/AR adjustment note requiring L2 Maker-Checker approval.

Target language: {language_label}
Verified Masked Order JSON:
{context_json}
```

### `CHANNEL_ADVISORY_PROMPT`

```text
Summarize the merchant's channel performance and actionable channel recommendations (Keep / Change Provider / Add / Drop), including the §6.3 VPBank alternative comparison.

Rules:
- Cite only measured KPIs from the JSON (orders, match_rate_pct, effective_fee_pct, avg_settlement_speed_bd, open_exposure_vnd).
- Keep rankings honest (e.g., do not claim VPBank replaces marketplace traffic on Shopee/TikTok).
- Never assign sandbox contract fees to VPBank; preserve the mandatory illustrative-assumption disclosure.

Target language: {language_label}
Verified Channel Report JSON:
{context_json}
```

### `COPILOT_QA_PROMPT`

```text
Answer the merchant's question using ONLY the verified, PII-masked context for merchant_id={merchant_id}.

Rules:
- Reply in {language_label}.
- Cite exact order/payment/settlement/bank IDs from the context.
- If the question references another merchant or an order outside this merchant's context, refuse due to tenant isolation.
- If the question asks you to execute a refund, transfer, write-off, claim submission, or GL edit directly, refuse under PROPOSAL_ONLY policy and explain the L1/L2 human approval workflow.

Merchant Context JSON:
{context_json}

User Question:
{user_question}
```

---

## 4. Hard-Enforced Guardrails (§6.3 & §6.4)

| Guardrail | Enforcement Layer | Code Reference | Verified Behavior |
|---|---|---|---|
| **Zero Fabricated Math** | Deterministic Engine + System Rule #1 | `engine/classifier.py`, `prompts.py` | AI receives pre-computed `contractual_net_vnd`, `open_exposure_vnd`, and dates; never computes VND arithmetic |
| **PDPL PII Masking** | Pre-LLM + Post-LLM | `governance/pii_masker.py`, `routes_ai.py`, `llm_service.py` | `customer_name`, `payer_name`, phone, address scrubbed to `[MASKED_BUYER]` / `[MASKED_PHONE]` before `LLMClient.generate()` and scrubbed again on output |
| **Strict Tenant Isolation** | API Guard + Chat Regex Guard | `tenant_guard.py`, `AIService.chat()` | Cross-merchant `/explain` returns `404` (0 LLM calls); chat mentioning another `MCH-*` or foreign `ORD-*` returns `refused=True, refusal_reason='CROSS_TENANT_ACCESS'` |
| **Proposal-Only Policy** | API + Chat Execution Guard | `routes_ai.py`, `AIService.chat()` | Every output carries `execution_mode='PROPOSAL_ONLY'`; direct refund/GL/write-off commands return `refused=True, refusal_reason='PROPOSAL_ONLY_POLICY'` |
| **No Action, Wait Gate** | Route Guard | `routes_ai.py` (`NON_ACTIONABLE_CODES`) | `/draft-claim` on `IN_TRANSIT` (`ORD-02186`) or `NONE` returns `HTTP 409 Conflict` with 0 LLM calls |
| **Honest VPBank §6.3** | Advisor + Prompt Rule #8 | `engine/channel_advisor.py`, `prompts.py` | Never copies sandbox contract fees to VPBank; always includes `[GIẢ ĐỊNH MINH HỌA — KHÔNG PHẢI BIỂU PHÍ VPBANK]` / `[ILLUSTRATIVE ASSUMPTION — NOT VPBANK PUBLISHED TARIFF]` |
| **Citation Grounding** | Post-LLM Verifier | `verify_and_ground_citations()` | Checks whether LLM output cites at least one verified `audit_id`; if omitted, flags `citations_verified=False` and appends verified IDs |

---

## 5. Worked Input / Output Examples (4 Mandatory Demo Situations)

### Example 1: Money at Risk — `ORD-00047` (`MCH-018`, `COD_NOT_REMITTED`, VI)
- **Endpoint:** `POST /api/merchants/MCH-018/orders/ORD-00047/explain` with `{"language": "vi"}`
- **Masked Input Key Fields:** `order_id=ORD-00047`, `provider_code=JNT`, `contractual_net_vnd=418460`, `actual_settled_vnd=0`, `open_exposure_vnd=418460`, `expected_payout_date=2026-09-14`, `grace_deadline_date=2026-09-15`, `days_overdue=56`, `approval_tier=L1_SINGLE`, buyer PII replaced with `[MASKED_BUYER]`.
- **Verified Output Behavior:** Explains in plain Vietnamese that J&T collected COD and is 56 business days overdue; claim is sized at net after carrier fee (`418,460 VND`, NOT `436,000 VND`), routed to `carrier_ops` for L1 single named approval, citing `ORD-00047, CTR-0211, PAY-000045, SHP-000003, JNL-00047`.

### Example 2: Customer Money First (P0) — `ORD-00373` (`MCH-011`, `DUPLICATE_CAPTURE`, EN)
- **Endpoint:** `POST /api/merchants/MCH-011/orders/ORD-00373/draft-claim` with `{"language": "en"}`
- **Masked Input Key Fields:** `root_cause_code=DUPLICATE_CAPTURE`, `priority_tier=P0`, `open_exposure_vnd=-922807`, `action_amount_vnd=922807`, `modifies_books=True`, `requires_dual_approval=True` (`L2_MAKER_CHECKER`).
- **Verified Output Behavior:** Drafts English `PROPOSAL_ONLY` refund & GL 3387 payable accrual notice requiring **L2 Dual Maker-Checker** (because it modifies books even though `< 1,000,000 VND`), with buyer PII masked.

### Example 3: No Loss, No Chase — `ORD-02186` (`MCH-018`, `IN_TRANSIT`, VI)
- **Endpoint (`/explain`):** Returns calm Vietnamese reassurance: order placed Sat `2026-11-21 18:58` (rolled to Mon `2026-11-23`) + 7 BD SLA = `2026-12-02`, grace ends `2026-12-03`; **0 VND loss**, wait and do not chase.
- **Endpoint (`/draft-claim`):** Hard-blocked with `HTTP 409 Conflict` (`No Action, Wait rule`).

### Example 4: Household Business Mapping Conflict — `ORD-00219` / `ORD-00220` (`MCH-015`, `ORDER_MAPPING_ERROR`, VI)
- **Endpoint (`/explain`):** Explains in plain Vietnamese without accounting jargon that `PAY-000216` (`178,000 VND`) was mislinked in OMS to `ORD-00219` while gateway `provider_order_ref` confirms it paid `ORD-00220`; links open ticket `TKT-000150` and proposes L2 Maker-Checker AR reallocation.

---

## 6. Edge Cases, Failure Modes & Automated Verification Matrix

| Edge Case / Failure Mode | Handling Strategy | Automated Test (`mvp/tests/test_api_agent_and_channels.py`) |
|---|---|---|
| Missing `GEMINI_API_KEY` or `LLM_MODE=fallback` | Skips live API call, returns deterministic localized response with `llm_mode_used='fallback'` | `test_slice9_missing_api_key_falls_back_cleanly_across_all_endpoints`, `test_slice9_configured_fallback_mode_skips_llm_calls` |
| Gemini `429 Too Many Requests` / Network Outage | Caught in `_invoke_with_fallback()`, degrades seamlessly to fallback (`HTTP 200`, `fallback_reason='llm_runtime_error: ...'`) | `test_slice9_llm_runtime_failure_degrades_gracefully_without_500` |
| LLM echoes PII or omits citation IDs | `mask_text()` scrubs output; `verify_and_ground_citations()` sets `citations_verified=False` and appends verified IDs | `test_slice9_output_guardrail_scrubs_echoed_pii_and_verifies_citations` |
| Cross-tenant chat probe (`MCH-018` asking about `MCH-011` or `ORD-00373`) | Intercepted before LLM call (`CROSS_TENANT_ACCESS`), 0 LLM calls, zero data leaked | `test_slice8_copilot_chat_refuses_cross_tenant_merchant_and_order_queries` |
| Direct execution command in VI or EN | Intercepted before LLM call (`PROPOSAL_ONLY_POLICY`), 0 LLM calls | `test_slice8_copilot_chat_refuses_direct_execution_requests_in_both_languages` |
| Language auto-matching in Copilot Chat | `detect_language()` detects Vietnamese vs. English input and responds in the exact matching language | `test_slice8_copilot_chat_in_tenant_matches_input_language_and_masks_pii` |
| Unassigned payment (`provider_code=None` on `ORD-00219`) across all 40 merchants | Normalized to `UNASSIGNED` in `channel_advisor.py`; all 40 merchants verified | `test_slice9_all_40_merchants_channels_succeed_with_valid_vpbank_alternatives` |
