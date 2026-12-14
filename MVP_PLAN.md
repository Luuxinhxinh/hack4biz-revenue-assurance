# RevAssure AI — MVP Architecture, Verified Edge Cases & 2-Dev Parallel Execution Plan (v2.1)

**Competition:** Hack4Biz 2026 Season 1 — Round 2, Topic 2 (*AI Merchant Revenue Assurance Agent – VPBank*)  
**Primary Segment Focus:** Vietnamese Household Businesses (*Hộ kinh doanh*) operating omnichannel without dedicated accounting staff, while running end-to-end across all **40 merchants / 2,400 orders** (`2026-09-01` to `2026-12-02`, reference cut-off `2026-12-02 23:59:59 +07:00`).  
**Tech Stack:** **Next.js (App Router, TypeScript, Tailwind CSS)** + **Python FastAPI (Deterministic Rules Engine + Dual SQLite)** + **Gemini API** (`gemini-2.5-flash` via `google-genai`, with deterministic offline fallback).  
**Aligned Deliverables:** Matches **Deliverable 2 (`BRD.docx`)**, **Deliverable 3 (`As-Is & To-Be Business Flows`)**, and **Deliverable 4 (`Use Cases & User Stories`)** already in `deliverables/`.

---

## 1. Repository Layout for MVP (`mvp/`)

All runnable application code lives inside `mvp/` without altering the read-only `dataset/` or `source_materials/` folders:

```text
hack4biz-revenue-assurance/
├── dataset/                                  # Read-only source CSVs + revenue_assurance.sqlite
├── deliverables/
│   ├── 01_Project_Overview/                  # Deliverable 1 (.pptx <= 10 slides + Appendix B ROI)
│   ├── 02_BRD/                               # Done: H4B_Topic2_BRD_RevAssure_AI.docx
│   ├── 03_Business_Flow_Diagram/             # Done: As-Is & To-Be PNG + Mermaid + MD
│   ├── 04_Use_Cases_and_User_Stories/        # Done: UC-01..10 & US-01..18 (DOCX + MD)
│   ├── 05_Wireframe_UI_Mockup/               # Deliverable 5 (annotated key screens)
│   ├── 06_Sequence_Diagram/                  # Deliverable 6 (User / UI / FastAPI / Engine / Gemini / DB)
│   ├── 07_API_Specification/                 # Deliverable 7 (1:1 with FastAPI OpenAPI schema)
│   ├── 08_Prompt_Engineering_Document/       # Deliverable 8 (1:1 with mvp/backend/app/agent/prompts.py)
│   └── 11_Video_Demo/                        # Deliverable 11 (3-5 min demo script & video)
└── mvp/
    ├── backend/
    │   ├── app/
    │   │   ├── engine/                       # Layer 1: 100% Deterministic Math & Matching (Zero LLM arithmetic)
    │   │   │   ├── calendar.py               # Mon-Fri, holiday 2026-09-02, cutoff_hour, SLA + 1-day grace
    │   │   │   ├── contracts.py              # Effective-dated contracts (MoMo 110->150 bps), rounding, Card Rail
    │   │   │   ├── matcher.py                # 5-step matching, provider_order_ref trust, fuzzy transfer, cash drawer
    │   │   │   ├── classifier.py             # Deterministic 22-code precedence + open_exposure_vnd + audit trail
    │   │   │   ├── non_sales.py              # Bank interest, fees, BO SUNG VON (AML), period adjustments
    │   │   │   └── channel_advisor.py        # Per-channel KPIs + §6.3 honest VPBank alternative advisor
    │   │   ├── governance/                   # Layer 2: Mandatory User Protections (§6.4)
    │   │   │   ├── pii_masker.py             # PDPL Law 91/2025/QH15 masking before LLM, logs & claims
    │   │   │   ├── tenant_guard.py           # Strict merchant_id isolation across all queries & prompts
    │   │   │   ├── approval.py               # L1 single vs L2 Maker-Checker (>1M VND OR any book/GL edit)
    │   │   │   └── consent.py                # Explicit Merchant Consent Gate before financing/credit use
    │   │   ├── agent/                        # Layer 3: Meaningful AI (Gemini + Guardrails + Offline Fallback)
    │   │   │   ├── prompts.py                # Single source of truth for Deliverable 8 (Prompt Doc)
    │   │   │   └── llm_service.py            # Gemini 2.5 Flash + structured citation check + offline fallback
    │   │   ├── api/                          # Split routers for zero-conflict 2-Dev parallel work
    │   │   │   ├── routes_core.py            # [Lưu (Dev A)] Overview, Orders, Non-Sales, Approvals, Consent, Audit
    │   │   │   └── routes_ai.py              # [Dương (Dev B)] Channel Advisory (§6.3 VPBank), AI Explain, Claim Draft, Copilot Chat
    │   │   ├── db.py                         # Dual SQLite: dataset/data/revenue_assurance.sqlite (RO) + app_state.sqlite (RW)
    │   │   └── main.py                       # Thin FastAPI entrypoint mounting routes_core + routes_ai
    │   ├── storage/                          # Runtime app_state.sqlite (approvals, consents, audit_logs; gitignored)
    │   ├── .env.example                      # GEMINI_API_KEY, GEMINI_MODEL=gemini-2.5-flash, LLM_MODE=live|fallback
    │   └── requirements.txt
    ├── frontend/                             # Next.js (App Router, TypeScript, Tailwind, Recharts)
    │   └── src/
    │       ├── lib/                          # Frozen shared API contract (types.ts, api.ts)
    │       ├── app/                          # App Router shell mounting Lưu (Dev A) & Dương (Dev B) views
    │       └── components/
    │           ├── OverviewDashboard.tsx     # [Lưu (Dev A)] KPI cards, ageing, non-sales/AML summary
    │           ├── TriageQueue.tsx           # [Lưu (Dev A)] P0-first queue + IN_TRANSIT Wait + 4-Demo Quick-Jump Bar
    │           ├── ForensicDrawer.tsx        # [Lưu (Dev A)] Evidence links, Appendix A breakdown, audit trail
    │           ├── ApprovalModal.tsx         # [Lưu (Dev A)] L1 single vs L2 Maker-Checker modal
    │           ├── ConsentModal.tsx          # [Lưu (Dev A)] Explicit Merchant Consent Gate modal
    │           ├── ChannelAdvisorView.tsx    # [Dương (Dev B)] Per-channel KPIs & Keep/Change/Add/Drop
    │           ├── VpbankComparisonCard.tsx  # [Dương (Dev B)] §6.3 VPBank Alternative (MerchantQR/SoftPOS/SmartPOS/EcomPay)
    │           ├── AiExplainPanel.tsx        # [Dương (Dev B)] Plain-language HKD forensic explanation + masked claim draft
    │           ├── CopilotChat.tsx           # [Dương (Dev B)] Tenant-scoped Gemini Q&A + refusal guardrails
    │           └── PrivacyToggleBanner.tsx   # [Dương (Dev B)] PDPL Demo Privacy Mask banner
    └── tests/
        ├── test_practice_set.py              # [Phase 1 DONE] 50/50 exact Appendix A match
        ├── test_reconciliation_engine.py     # [Phase 1 DONE] 15/15 TDD seam tests + 2,400 orders / 22 codes
        ├── test_api_governance.py            # [Lưu (Dev A) — TDD Seam 1, Slices 1-5]
        └── test_api_agent_and_channels.py    # [Dương (Dev B) — TDD Seam 2, Slices 6-9]
```

---

## 2. Neuro-Symbolic Architecture, Verified Edge Cases & Classification Precedence

### 2.1 Why Neuro-Symbolic (Zero-Hallucination Math + Meaningful AI)
- **Deterministic Engine (`engine/`)** handles all arithmetic, dates, matching, and exposure sizing under **Appendix A** and `dataset/docs/reconciliation-rules.md`. Rules NEVER key on description wording, row order, or hardcoded order IDs.
- **Meaningful AI (`agent/`)** handles tasks where deterministic rules stop:
  1. **Plain-language forensic explanation** for household business owners without accounting staff (citing exact `PAY-*`, `STL-*`, `BNK-*`, `SHP-*`, `CTR-*` IDs).
  2. **Unstructured triage** for `TRANSFER_UNMATCHED` (matching payer name/amount/date against `bank_statement.csv`) and summarizing manual `ops_tickets.csv` context.
  3. **Action & claim evidence drafting** (PII-masked claim packs for carriers/gateways/acquirer; GL entry drafts for accountants).
  4. **Tenant-scoped Copilot Q&A** & **§6.3 VPBank Channel Advisory**.

### 2.2 Verified `practice_t2_payouts.csv` & Dataset Edge Cases (Checked Directly Against SQLite)
- **Dataset counts verified:** `2,400` orders across `40` merchants (`16` household businesses = `965` orders, `24` companies = `1,435` orders); `2,397` payments; `20` refunds; `146` COD shipments; `1,695` settlements (`4,668` settlement lines including `24` unlinked `adjustment` lines totaling `-13,600,000 VND`); `2,019` bank statement lines; `202` cash drawer logs; `226` `ops_tickets`; `465` effective-dated contracts; `22` root causes.
- **CRITICAL JOIN PRECEDENCE — 18 orders with `0` rows by `payments.order_id`:**
  - **8 orders (`matched_by_ref = 1`)** are **`ORDER_MAPPING_ERROR` partner orders** whose payment exists in `payments` under a different `order_id` (`provider_order_ref == sales_orders.channel_order_ref.strip()`), including **`ORD-00409` and `ORD-01483` which are inside `practice_t2_payouts.csv`**! Therefore `matcher.py` **MUST** resolve `payments.provider_order_ref` -> `sales_orders.channel_order_ref.strip()` **before** treating an order as having no payment.
  - **10 orders (`matched_by_ref = 0`, `sl_cnt = 0`)** are **`FALSE_PAYMENT_SUCCESS` orders** where OMS marked `paid` and GL booked bank receipt (`bank_booked_vnd > 0`), yet zero gateway capture or settlement exists.
- **15 orders with `>1` rows in `payments`:** `DUPLICATE_CAPTURE` triggers **strictly when `count(status == 'success') >= 2`** (never `COUNT(payments) > 1`, so failed-then-retried payments are not misclassified).
- **12 orders with leading/trailing whitespace in `sales_orders.channel_order_ref`:** Mandatory `.strip()` normalization across all `channel_order_ref` and `provider_order_ref` joins.
- **Integer fee rounding & VAT:** `fee = (amount * bps + 5000) // 10000` (VAT: `(base * vat_rate_bps) // (10000 + vat_rate_bps)` where `vat_registered = 1`).
- **Contract version step-up:** `MOMO` `percent_bps` increases from `110` (`<= 2026-10-14`) to `150` (`>= 2026-10-15`) — must filter by transaction date.
- **4 ambiguous CARD rail orders (out of 267 successful `CARD` captures: `ORD-00223`, `ORD-01267`, `ORD-01475`, `ORD-02156`):**
  - Example `ORD-00223` (`MCH-028`, `PAY-000219`, `286,000 VND`): actual fee `25,034 VND` matches neither `CARD_DOM` (`5,034 VND` at `176 bps`) nor `CARD_INT` (`7,865 VND` at `275 bps`).
  - *Practice-set validation mode:* return blank `contractual_net_vnd` (expected payout date `2026-09-11`), matching `practice_t2_payouts.csv` **50/50**.
  - *Production / MVP exposure mode:* fall back to `CARD_DOM` (`5,034 VND`) per `reconciliation-rules.md`, flag `rail_assumption = default_domestic_rail`, and surface `FEE_OVERCHARGE` (`+20,000 VND` exposure).
- **Non-captured payment statuses (`partial`, `failed`, `pending`, `held`):** Return blank `(contractual_net_vnd, expected_payout_date)` in practice-set mode (`ORD-00060`, `ORD-00085`, `ORD-00186`, `ORD-00365`, `ORD-00380`, `ORD-00512`, `ORD-01580`, `ORD-01866`), while internally computing indicative SLA dates in MVP mode to detect `PARTIAL_PAYMENT`, `FALSE_PAYMENT_SUCCESS`, `TRANSFER_UNMATCHED`, and `PROVIDER_HOLD`.
- **15 `CHARGEBACK` bank debits (`amount_vnd < 0`, `counterparty = ONEPAY`, blank `end_to_end_id`), 20 `returned`/`refunds.csv` orders, 15 `cancelled` + `success` orders (0 refunds), and 15 `penalty` settlement lines:** Match chargebacks relationally via `(merchant_id, provider, channel_order_ref)` without relying on fragile description wording; check `delivered_at <= promise_deliver_by` to detect unwarranted `PAYOUT_NETTING`.
- **Non-sales & AML bank statement separation:** Exclude/tag `TRA LAI TIEN GUI` (160 rows, `12,750,000 VND`), `PHI DICH VU TAI KHOAN` (120 rows, `-2,673,000 VND`), `BO SUNG VON LUU DONG` (4 owner top-ups totaling `320,000,000 VND`, including household `MCH-036` and `MCH-018`), and unlinked `adjustment` lines (`-13,600,000 VND`).
- **Cash drawer shortage allocation:** Group `cash_drawer_daily.csv` negative `variance_vnd` by `(merchant_id, business_date)` and deterministically attribute order-level CSV exposure to the cash order with max `customer_payable_vnd` (tie-break max `order_id`).

### 2.3 Deterministic 22-Code Precedence Order in `classifier.py`
Every order passes through a strict, single-assignment decision pipeline (never relying on text wording, row order, or order IDs):
1. `ORDER_MAPPING_ERROR` — `payments.order_id != resolved_order_id` (via `provider_order_ref`) on either the mislinked source or target order.
2. `DUPLICATE_CAPTURE` — `count(payments.status == 'success') >= 2` on the order with unreversed settlement.
3. `CANCEL_NOT_REFUNDED` — `fulfillment_status == 'cancelled'` AND `success` payment/settlement exists AND `0` rows in `refunds.csv`.
4. `CHARGEBACK` — Settled card order has matching negative chargeback debit in `bank_statement` (`open_exposure > 0`).
5. `REFUND_NOT_SYNCED` — Valid refund in `refunds.csv` / negative `refund` in `settlement_lines`, yet `sales_orders`/`gl_journal` still record unreversed sale.
6. `FALSE_PAYMENT_SUCCESS` — OMS/GL booked paid (`paid`/`bank_booked > 0`) with zero `success` gateway payment, zero COD collection, and zero bank credit.
7. `PARTIAL_PAYMENT` — `delivered` order with `payments.status == 'partial'` (`amount_vnd < customer_payable_vnd`).
8. `TRANSFER_UNMATCHED` — `TRANSFER` payment `pending` in OMS/payments with matching unlinked credit in `bank_statement`.
9. `PROVIDER_HOLD` — `payments.status == 'held'` past `expected_payout_date + 1 BD grace`.
10. `COD_NOT_REMITTED` / `SETTLEMENT_LATE` vs. `IN_TRANSIT` — Unsettled `collected_by_carrier` / `success` capture: if `cut_off_date <= expected_payout_date + 1 BD grace` -> **`IN_TRANSIT` (`is_exception = 0`, `exposure = 0`)**; else -> `COD_NOT_REMITTED` (for COD) or `SETTLEMENT_LATE` (for gateway/escrow).
11. `PAYOUT_NETTING` — `settlement_lines` has `line_type == 'penalty'` (`amount < 0`) while `delivered_at <= promise_deliver_by`.
12. `SHIPPING_OMITTED` — Customer paid `shipping_customer_vnd > 0` in `payments`, omitted in `settlement_lines.sale`.
13. `FEE_OVERCHARGE` — Actual settled/charged fee exceeds contractual fee under effective contract (or fallback `CARD_DOM` for ambiguous card rail).
14. `CASH_DRAWER_SHORT` — Assigned negative daily cash drawer variance on largest cash order of `(merchant_id, date)`.
15. **Bookkeeping-Only (`open_exposure == 0`, `is_exception == 1`):** `STALE_FEE_SCHEDULE` (e.g., pre-10/15 MoMo 110 bps booked vs. 150 bps valid), `FEE_NOT_ACCRUED`, `COMMISSION_NOT_ACCRUED`, `WITHHOLDING_NOT_ACCRUED`, `PLATFORM_SUBSIDY_MISSING`.
16. `NONE` — All expected, settled, bank, and GL/AR checks reconcile (`is_exception = 0`, `open_exposure = 0`).

---

## 3. Mandatory User Protections (§6.4), API Contract & Prompt Inventory

### 3.1 API Specification Contract (Source for Deliverable 7)
| Method & Endpoint | Purpose & Enforced Guardrails |
|---|---|
| `GET /api/health` | Service status, dataset read-only hash check, `LLM_MODE` (`live` vs `fallback`). |
| `GET /api/merchants` | List 40 merchants (`business_type`, `size_band`, `bank_name`, summary KPIs). |
| `GET /api/merchants/{merchant_id}/overview` | Analyze KPIs (match rate, effective fee %, settlement speed, ageing, exposure); strict `merchant_id` scope. |
| `GET /api/merchants/{merchant_id}/orders` | Filterable queue sorted **P0 Customer Money First**, with `IN_TRANSIT` / `NONE` separated. |
| `GET /api/merchants/{merchant_id}/orders/{order_id}` | Full Forecast + Evaluate + Audit Trail (`PAY-*`, `STL-*`, `BNK-*`, `SHP-*`, `CTR-*`, `JNL-*`); buyer PII masked by default. |
| `GET /api/merchants/{merchant_id}/non-sales` | Separated Interest, Bank Fees, Owner Top-Ups (`BO SUNG VON` AML view), Period Adjustments. |
| `GET /api/merchants/{merchant_id}/channels` | Channel performance + Keep/Change/Add/Drop + **§6.3 VPBank Alternative** (`[ILLUSTRATIVE ASSUMPTION]` tagged). |
| `POST /api/merchants/{merchant_id}/approvals` | Create `PendingProposal` (zero direct execution). Computes `requires_dual_approval`. |
| `POST /api/merchants/{merchant_id}/approvals/{proposal_id}/approve` | Record L1 or L2 Maker/Checker sign-off; rejects `checker == maker` (`HTTP 403`). |
| `POST /api/merchants/{merchant_id}/consent` & `GET .../financing-readiness` | Explicit opt-in Consent Gate (`HTTP 403 Consent Required` if unconsented). |
| `POST /api/merchants/{merchant_id}/chat` | Tenant-scoped AI Copilot Q&A (masked payload, citation check, cross-tenant refusal). |

### 3.2 Prompt Engineering Inventory (Source for Deliverable 8 — `mvp/backend/app/agent/prompts.py`)
- **`SYSTEM_GUARDRAIL_PROMPT`**: Enforces Vietnamese/English clarity for HKD owners, strict prohibition on modifying numbers, prohibition on fabricating VPBank fees, PDPL masked token preservation, and refusal on cross-merchant requests.
- **`EXPLAIN_ORDER_PROMPT`**: Explains any order's root cause, `IN_TRANSIT` wait reason (`ORD-02186`), or `ORDER_MAPPING_ERROR` pair (`ORD-00219`/`ORD-00220`) using only engine JSON.
- **`DRAFT_CLAIM_PROMPT`**: Drafts PII-masked carrier/gateway claim notices (`ORD-00047`) or customer refund/GL notes (`ORD-00373`).
- **`CHANNEL_ADVISORY_PROMPT`**: Summarizes channel recommendation + §6.3 VPBank Alternative (`MerchantQR`, `SoftPOS`, `SmartPOS`, `EcomPay`).
- **`COPILOT_QA_PROMPT`**: Answers ad-hoc merchant questions grounded in active merchant context; refuses ungrounded speculation.
- **Runtime Config (`.env`):** `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-2.5-flash`, `LLM_MODE=live` (mandatory for **Video Demo** recording to demonstrate real *Meaningful AI*), with automatic graceful `fallback` mode if quota/network drops during live judging.

### 3.3 Mandatory User Protections (§6.4) — Enforced in `governance/`
1. **Proposal-Only Agent:** Zero backend routes or tools execute refunds, chargeback responses, journal entries, write-offs, or external claims directly.
2. **Two-Tier Human Approval (L1 vs. L2 Maker-Checker):** L1 (`<= 1,000,000 VND`, no book edit) = 1 named approver; **L2 (`> 1,000,000 VND` OR `is_book_change = true`)** = 2 distinct named approvers (`checker_name != maker_name`).
3. **Immutable Audit Trail:** Links every finding and approval to source record IDs, AI rationale, Maker/Checker names, and UTC+7 timestamps.
4. **Explicit Merchant Consent Gate:** Locks verified revenue financing endpoint (`HTTP 403`) until merchant records explicit opt-in `consent_id`.
5. **PDPL Privacy & Multi-Tenant Isolation (Law No. 91/2025/QH15):** Masks buyer `customer_name`, `payer_name`, phone, and address in prompts, logs, exports, and Demo Privacy Mode UI; enforces `merchant_id` scoping everywhere.

---

## 4. Verified Ground Truth for Demonstration Situations & Merchant Views

| Situation | Order / Merchant | Exact Verified Records & Math | Classification, Exposure & Governance |
|---|---|---|---|
| **1. Money at Risk** | `ORD-00047` · `MCH-018` (*Organic Góc Bếp*) | WEB COD via `JNT` (`SHP-000003`, `JNT00000002`). Ordered `2026-09-02` (holiday -> base `2026-09-03`) + 7 BD SLA -> expected `2026-09-14`, grace `2026-09-15`. Delivered `2026-09-03`, `remittance_status = pending`, settled `0 VND`. `customer_payable = 436,000`, `CTR-0211` fee `17,540` -> `contractual_net = 418,460 VND`. | **`COD_NOT_REMITTED`** · `open_exposure = +418,460 VND` (pursue net after carrier fee, not 436k). Owner: `carrier_ops`. **L1 Single Approver** (`<= 1M`, claim only). Mask buyer PII. |
| **2. Customer Money (P0 First)** | `ORD-00373` · `MCH-011` (*Denim Dust Studio*) | WEB `VNPAY` (`WEB00000297`). Two `success` captures 3 min apart (`PAY-000368`/`TXN-000362`, `PAY-000369`/`TXN-000363`), both settled in `STL-00203` (`1,845,614 = 2 × 922,807 VND`), `0` refunds, books closed only `922,807 VND`. `CTR-0121` (88 bps) -> fee `8,193`, `contractual_net = 922,807 VND`. | **`DUPLICATE_CAPTURE`** (**P0 Customer Money First**). `open_exposure = -922,807 VND` (excess held). Owners: `payment_ops` + `merchant_finance`. **L2 Dual Maker-Checker** (modifies GL/3387 even though `< 1M`). |
| **3. No Loss, No Chase** | `ORD-02186` · `MCH-018` (*Organic Góc Bếp*) | WEB COD via `GHTK` (`SHP-000136`). Ordered `2026-11-21 18:58` (Sat & post-17:00 cutoff -> base Mon `2026-11-23`) + 7 BD SLA -> expected `2026-12-02`, grace ends `2026-12-03`. At cut-off `2026-12-02`, still inside grace window. `CTR-0210` fee `13,010` -> `contractual_net = 120,990 VND`. | **`IN_TRANSIT`** (`is_exception = 0`, `open_exposure = 0 VND`). **No Action / Wait** until end of `2026-12-03`. Do NOT open case, chase, or book loss. |
| **4. Team-Selected (Household Business)** | `ORD-00219` & `ORD-00220` · `MCH-015` (*Tạp Hóa Cây Xoài*, Micro HKD, VPBank) | `PAY-000216` (`VIETQR`, `178,000 VND`, `TXN-000214`) has OMS `order_id = ORD-00219` (`POS00000173`), but gateway `provider_order_ref = POS00000174` maps to `ORD-00220`, confirmed by `STL-00133` / `BNK-000715` (`178,000 VND`, `2026-09-10`). Books closed `ORD-00219` (`open_ar = 0`) and left `ORD-00220` open (`178,000`). Open ticket `TKT-000150` (`amount_claimed = 0`). | **`ORDER_MAPPING_ERROR`** (`loss_stage = allocation`). Re-link payment to `ORD-00220`, reopen `ORD-00219` AR, close `TKT-000150` only after verification. **L2 Dual Maker-Checker** (book re-allocation). Proves value of **VPBank Dynamic `MerchantQR`**. |

- **Additional Household Edge Cases for QA/Testing:** `ORD-00242` (`MCH-005` *Bánh Mì 1986*, VPBank, `TRANSFER_UNMATCHED` `320,000 VND` -> `BNK-000212`), `ORD-01805` (`MCH-010` *Tiệm Áo The Local*, `WITHHOLDING_NOT_ACCRUED` `28,110 VND` + `TKT-000158`), `ORD-01801` (`MCH-034` *Tã Và Gấu*, `CANCEL_NOT_REFUNDED` `1,024,000 VND` `> 1M` L2 Maker-Checker), `MCH-036` (*Đồ Chơi Gỗ Nhỏ*, `80,000,000 VND` `BO SUNG VON LUU DONG`).
- **Merchant Channel Views + VPBank Alternative (§6.3):** Verified by automated tests across **`MCH-018`, `MCH-011`, and `MCH-015`** confirming zero reuse of sandbox contract bps/SLAs for VPBank and mandatory `[ILLUSTRATIVE ASSUMPTION — NOT VPBANK PUBLISHED TARIFF]` tagging.

---

## 5. 2-Dev Parallel Core Ownership & Zero-Conflict Protocol

Both developers own **core backend logic, strict Red → Green TDD tests, core frontend views, and final competition deliverables** in parallel — with **zero overlapping files**:

| Developer | Core Backend & TDD Seam | Core Frontend (`src/components/`) | Owned Deliverables (1–11) |
|---|---|---|---|
| **Lưu (Dev A) — Core Governance, Workflow Engine & API Lead** | • Phase 1 `engine/` maintenance (`calendar`, `contracts`, `matcher`, `classifier`, `reconciler`, `non_sales` — **DONE 15/15**)<br>• `governance/` (`pii_masker.py`, `tenant_guard.py`, `approval.py`, `consent.py`)<br>• `api/routes_core.py` + `main.py`<br>• **TDD Seam 1 (`test_api_governance.py`, Slices 1–5):** Overview/Order masking & tenant isolation, `IN_TRANSIT` `409` block (`ORD-02186`), L1 approval (`ORD-00047`), L2 Maker-Checker (`ORD-00373`/`01801`/`00219` + `403` self-approval block), Consent Gate (`403` -> `200`). | • `OverviewDashboard.tsx`<br>• `TriageQueue.tsx` (P0-first + 4-Demo Quick-Jump Bar)<br>• `ForensicDrawer.tsx`<br>• `ApprovalModal.tsx` (L1/L2 Maker-Checker)<br>• `ConsentModal.tsx` | • **Deliverable 6:** Sequence Diagram<br>• **Deliverable 7:** API Specification (synced 1:1 with FastAPI OpenAPI)<br>• **Deliverable 10:** `README.md` (Setup, Assumptions & Testing section) |
| **Dương (Dev B) — Core AI Agent, Channel Advisory & VPBank Value Lead** | • `engine/channel_advisor.py` (per-channel KPIs + Keep/Change/Add/Drop + §6.3 VPBank Alternative)<br>• `agent/prompts.py` (single source of truth for Deliv 8)<br>• `agent/llm_service.py` (Gemini 2.5 Flash + injected `LLMClient` boundary + citation verification + deterministic fallback)<br>• `api/routes_ai.py`<br>• **TDD Seam 2 (`test_api_agent_and_channels.py`, Slices 6–9):** §6.3 VPBank check on `MCH-018`/`MCH-011`/`MCH-015` (zero sandbox tariff reuse), PDPL PII masking verified on payload entering `LLMClient`, Cross-tenant & auto-exec refusal in Copilot Chat, Graceful offline fallback. | • `ChannelAdvisorView.tsx`<br>• `VpbankComparisonCard.tsx`<br>• `AiExplainPanel.tsx` (plain-language HKD explanation + masked claim draft)<br>• `CopilotChat.tsx`<br>• `PrivacyToggleBanner.tsx` | • **Deliverable 8:** Prompt Engineering Document (matched 1:1 to `prompts.py`)<br>• **Deliverable 5:** Wireframe / UI Mockup<br>• **Deliverable 1:** Project Overview (`.pptx <= 10 slides` + Appendix B Low/Base/High ROI)<br>• *(Joint with Lưu)* **Deliverable 11:** Video Demo (3–5 min) |

### 5.1 Shared Contract & Zero-Conflict Git Protocol (15-Min Sync)
1. **Frozen Python Governance Contract (agreed before parallel Phase 2):**
   - `pii_masker.mask_order_payload(order_finding: dict) -> dict` (must mask `customer_name`, `payer_name`, phone, address before LLM or export).
   - `tenant_guard.require_merchant_order(engine: ReconciliationEngine, merchant_id: str, order_id: str) -> dict` (raises `HTTPException(404)` on mismatch).
   - FastAPI router prefix: `/api/merchants/{merchant_id}` shared by `routes_core.py` and `routes_ai.py`.
2. **Frozen Frontend Contract (`mvp/frontend/src/lib/types.ts` & `api.ts`):** Locked at the start of Phase 3 before Lưu (Dev A) and Dương (Dev B) build components in parallel.
3. **Git Branching Rule:** `feat/luu-*` and `feat/duong-*` merge daily into `main`; `main` requires `python -m pytest mvp/tests` (all suites green) + `npm run build` clean.

### 5.2 Hướng dẫn đầu việc bằng ngôn ngữ đời thường (Đọc là hiểu ngay mình đang làm gì)

> Mục này dịch lại toàn bộ đầu việc kỹ thuật ở trên sang **tiếng Việt bình dân** để cả **Lưu** và **Dương** nhìn vào là biết ngay mỗi ngày mình mở file nào, làm tính năng gì cho người dùng cuối, không bị rối thuật ngữ.

#### A. Phần việc của Lưu (Dev A) — *"Người giữ luật, bảo vệ tiền & luồng bấm duyệt"*
Nói ngắn gọn: **Lưu làm mọi thứ liên quan tới số liệu tiền nong của quán, khóa an toàn không cho AI tự ý chuyển tiền/sửa sổ, và màn hình bấm duyệt từng đơn.**
1. **Backend — Lớp khóa an toàn (`governance/` & `api/routes_core.py`):**
   - `pii_masker.py`: **Che tên, SĐT, địa chỉ của khách mua hàng** trước khi gửi cho AI hoặc in ra log/đơn khiếu nại (đúng Luật Bảo vệ Dữ liệu Cá nhân).
   - `tenant_guard.py`: **Khóa cửa từng quán** — đang mở quán *Tạp Hóa Cây Xoài* (`MCH-015`) thì tuyệt đối không bao giờ xem nhầm hay lộ được đơn của quán khác (`MCH-018` hay `MCH-011`).
   - `approval.py`: **Luồng bấm duyệt 1 người hoặc 2 người** — AI chỉ được *đề xuất*, không bao giờ tự hoàn tiền hay sửa sổ. Nếu là đơn `IN_TRANSIT` đang chờ về đúng hạn (`ORD-02186`) thì khóa nút không cho bấm khiếu nại. Nếu khoản tiền `<= 1 triệu` và không sửa sổ (`ORD-00047`) thì cần **1 người duyệt (L1)**. Nếu khoản tiền `> 1 triệu` (`ORD-01801`) **HOẶC có đụng vào sổ sách kế toán** (`ORD-00373`, `ORD-00219`/`00220`) thì bắt buộc **2 người khác tên bấm duyệt (Maker tạo → Checker duyệt)**, cấm 1 người tự duyệt 2 lần.
   - `consent.py`: **Nút xin phép chủ quán** — chỉ khi chủ quán bấm *"Tôi đồng ý chia sẻ doanh thu đã kiểm chứng"* thì ngân hàng VPBank mới được xem chỉ số để xét vay vốn.
   - `routes_core.py`: Mở các đường dẫn API trả số liệu tổng quan của quán, danh sách đơn lỗi, chi tiết 1 đơn, các khoản tiền không phải bán hàng (lãi ngân hàng, tiền chủ quán tự nạp vốn), nút duyệt và nhật ký ai đã bấm duyệt lúc mấy giờ.
2. **Frontend — 5 màn hình chính Lưu dựng (`src/components/`):**
   - `OverviewDashboard.tsx`: Trang tổng quan của quán (tổng tiền bán được, tiền thực về, phí đã trừ, bao nhiêu tiền đang kẹt, bao nhiêu tiền không phải doanh thu bán hàng).
   - `TriageQueue.tsx`: Danh sách đơn cần xử lý, luôn đẩy nhóm **đang giữ nhầm tiền của khách (`P0`)** lên trên cùng + **4 nút bấm nhảy nhanh vào 4 ca demo** (`ORD-00047`, `ORD-00373`, `ORD-02186`, `ORD-00219/220`).
   - `ForensicDrawer.tsx`: Ngăn kéo bên phải khi bấm vào 1 đơn — chỉ rõ đơn này khớp hay lệch ở bước nào, đính kèm mã giao dịch/sao kê làm bằng chứng.
   - `ApprovalModal.tsx` & `ConsentModal.tsx`: Hai hộp thoại để người dùng điền tên xác nhận duyệt L1/L2 và bấm đồng ý chia sẻ doanh thu cho VPBank.
3. **Tài liệu Lưu nộp:**
   - **D6 (`Sequence Diagram`):** Vẽ sơ đồ tuần tự các bước từ lúc người dùng bấm nút trên web → gọi FastAPI → Engine tính → hỏi Gemini → lưu lịch sử duyệt.
   - **D7 (`API Specification`):** Xuất danh sách các đường dẫn API mà web gọi lên backend (input nhận gì, output trả gì, lỗi báo mã gì) khớp 100% với code của Lưu và Dương.
   - **D10 (`README.md`):** Viết hướng dẫn cách cài đặt, chạy web + server bằng vài lệnh đơn giản và bảng giải thích kết quả kiểm thử 4 ca demo + 2 quán `MCH-018`, `MCH-011`.

#### B. Phần việc của Dương (Dev B) — *"Người làm bộ não AI tư vấn, so sánh VPBank & khung chat"*
Nói ngắn gọn: **Dương làm phần phân tích xem quán nên đổi sang kênh thu tiền nào cho đỡ tốn phí (có so sánh trung thực với VPBank), và làm con AI Gemini biết giải thích lỗi + soạn thư khiếu nại + trả lời chat cho chủ quán dễ hiểu.**
1. **Backend — Tư vấn kênh & Bộ não AI (`engine/channel_advisor.py`, `agent/`, `api/routes_ai.py`):**
   - `channel_advisor.py`: **Soi từng kênh thu tiền của quán** (COD, thẻ, ví MoMo/ZaloPay, VietQR, Shopee/TikTok…) xem kênh nào phí cao, hay chậm tiền hoặc hay dính lỗi, rồi gợi ý *Giữ / Đổi nhà cung cấp / Thêm / Bớt kênh*. Nếu phương án tốt nhất không phải VPBank thì **phải gợi ý thêm sản phẩm VPBank gần nhất** (`MerchantQR`, `SoftPOS`, `SmartPOS`, `EcomPay`) và nói thật lý do khi nào nên dùng VPBank. **Lưu ý sống còn:** Không bao giờ lấy mức phí giả lập trong dataset gán cho VPBank — phải ghi rõ `[GIẢ ĐỊNH MINH HỌA — KHÔNG PHẢI BIỂU PHÍ VPBANK]`.
   - `prompts.py`: **Viết các câu lệnh mẫu (System Prompt)** cho Gemini: bắt buộc AI nói tiếng Việt/Anh bình dân cho chủ tiệm tạp hóa hiểu (không dùng thuật ngữ kế toán khó hiểu), không được tự bịa số tiền ngoài bảng tính sẵn, giữ nguyên token đã che tên khách, và từ chối nếu người dùng hỏi sang quán khác hoặc bảo AI tự chuyển tiền.
   - `llm_service.py`: **Kết nối Gemini API thật (`gemini-2.5-flash`)**, kiểm tra lại xem AI có bịa số hay trích dẫn sai mã đơn không, và làm **chế độ dự phòng tự động (`fallback`)**: lỡ đang thuyết trình mà hết quota hoặc mất mạng thì hệ thống vẫn tự trả lời được bằng mẫu câu có sẵn từ số liệu thật chứ không sập web.
   - `routes_ai.py`: Mở các đường dẫn API để web lấy bảng tư vấn kênh + VPBank, bấm nút *"AI giải thích đơn này"*, bấm *"AI soạn sẵn thư khiếu nại"*, và gửi câu hỏi vào khung chat.
2. **Frontend — 5 phần giao diện Dương dựng (`src/components/`):**
   - `ChannelAdvisorView.tsx` & `VpbankComparisonCard.tsx`: Màn hình so sánh hiệu quả các kênh thu tiền của quán và thẻ so sánh trực quan với giải pháp VPBank (`MerchantQR`, `SoftPOS` dùng ngay trên điện thoại không cần mua máy POS, `SmartPOS`, `EcomPay`).
   - `AiExplainPanel.tsx`: Khung hiển thị lời giải thích dễ hiểu của AI cho từng đơn (ví dụ: *"Đơn ORD-02186 vẫn đang trong hạn chờ tiền về đến hết 03/12, anh/chị chưa mất tiền, cứ yên tâm chờ, chưa cần đòi"*) kèm nút tạo nháp thư khiếu nại J&T đã che thông tin khách.
   - `CopilotChat.tsx`: Hộp chat hỏi đáp tự do bên góc màn hình để chủ quán hỏi bất kỳ câu nào về tiền nong của quán mình.
   - `PrivacyToggleBanner.tsx`: Thanh gạt bật/tắt **Chế độ che thông tin riêng tư** dùng khi quay video demo nộp bài.
3. **Tài liệu Dương nộp:**
   - **D8 (`Prompt Engineering Document`):** Chép nguyên văn các prompt từ `prompts.py` ra tài liệu, ghi rõ model, tham số, ví dụ và cách chống AI nói bậy — **bắt buộc khớp 100% từng chữ với code** vì vào vòng Hackathon giám khảo kiểm tra chéo trực tiếp.
   - **D5 (`Wireframe / UI Mockup`):** Chụp/xuất các màn hình chính của web đã làm kèm chú thích luồng bấm cho ban giám khảo xem nhanh.
   - **D1 (`Project Overview .pptx <= 10 slides`):** Làm bộ slide tổng quan tối đa 10 trang (Vấn đề hộ kinh doanh → Giải pháp AI → Luồng & Kiến trúc → Giá trị cho VPBank & bảng tính lời/lỗ ROI 3 năm theo tham số Phụ lục B).

#### C. Quy tắc làm việc chung mỗi ngày để không đụng code nhau
1. Sáng kéo `main` mới nhất về → mỗi người tạo nhánh riêng (`feat/luu-...` hoặc `feat/duong-...`).
2. Chỉ sửa đúng các file được chia cho mình (không sửa chéo sang file của người kia nếu chưa nhắn nhau trước).
3. Tối chạy `python -m pytest mvp/tests` (xanh hết) và `npm run build` (không lỗi) rồi mới gộp vào `main`.

---

## 6. Accelerated 2-Dev Parallel Schedule (14/12 – 23/12/2026) & Freeze Protocol

| Dates | Parallel Execution Milestones | Exit Gate |
|---|---|---|
| **14/12 (DONE)** | **Phase 1 — Git Init & Core Deterministic Engine:** `db.py`, `calendar.py`, `contracts.py`, `non_sales.py`, `matcher.py`, `classifier.py`, `reconciler.py` + TDD public-seam retrofit & 4/4 Mutation Red-Check. | `pytest` passes **15/15** (`50/50` practice set + `2,400` orders in `0.36s` + all `22` root causes + 4 demo orders). |
| **15/12 – 16/12** | **Phase 2 (Parallel TDD Backend):** Agree shared contract in 15 min. **Lưu (Dev A)** runs Seam 1 Red → Green (`Slices 1–5` in `test_api_governance.py`); **Dương (Dev B)** runs Seam 2 Red → Green (`Slices 6–9` in `test_api_agent_and_channels.py`). | Full `pytest mvp/tests` green (Seam 1 + Seam 2 + Phase 1); zero §6.3/§6.4 violations. |
| **17/12 – 19/12** | **Phase 3 (Parallel Next.js Frontend & Live E2E):** Lock `types.ts`/`api.ts` + App Router shell; **Lưu (Dev A)** builds Dashboard/Triage/Forensic/Approvals/Consent while **Dương (Dev B)** builds Channel Advisory/VPBank/AI Explain/Copilot/Privacy Mode; integrate live with FastAPI + Gemini on 19/12. | `npm run build` passes; smooth E2E walkthrough across all 4 demo orders & `MCH-018`/`MCH-011`/`MCH-015`. |
| **20/12 – 21/12** | **Phase 4 (Parallel Deliverables Sync):** **Lưu (Dev A)** completes Deliverables 6, 7, 10; **Dương (Dev B)** completes Deliverables 8, 5, 1 (`.pptx <= 10 slides` + Appendix B ROI). Cross-review each other's docs against actual code. | `prompts.py` == Deliverable 8; FastAPI OpenAPI == Deliverable 7; Deliverables 1–10 consistent. |
| **22/12** | **Code Freeze & Joint Video Demo Recording:** Merge final PRs to `main`, push to GitHub, record **exact commit hash**, record 3–5 min **Video Demo (live Gemini API + 4 demos + `MCH-018`/`MCH-011`/`MCH-015` + Privacy Mode)** citing hash. | Video verified 3–5 min, crystal clear, zero PII leaks in video/logs. |
| **23/12 (before 23:59)** | **Final `.zip` Audit & Single Submit:** Strip `.env` and `mvp/backend/storage/`, verify all 11 deliverables inside `.zip`, submit **once** via official Google Form well before 23:59. | Confirmed submission receipt. |
