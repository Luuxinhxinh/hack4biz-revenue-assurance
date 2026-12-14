# RevAssure AI — MVP Architecture, Verified Edge Cases & Team Execution Plan

**Competition:** Hack4Biz 2026 Season 1 — Round 2, Topic 2 (*AI Merchant Revenue Assurance Agent – VPBank*)  
**Primary Segment Focus:** Vietnamese Household Businesses (*Hộ kinh doanh*) operating omnichannel without dedicated accounting staff, while running end-to-end across all **40 merchants / 2,400 orders** (`2026-09-01` to `2026-12-02`, reference cut-off `2026-12-02 23:59:59 +07:00`).  
**Tech Stack:** **Next.js (App Router, TypeScript, Tailwind CSS)** + **Python FastAPI (Deterministic Rules Engine + Dual SQLite)** + **Gemini API** (with OpenAI / deterministic offline fallback).  
**Aligned Deliverables:** Matches **Deliverable 2 (`BRD.docx`)**, **Deliverable 3 (`As-Is & To-Be Business Flows`)**, and **Deliverable 4 (`Use Cases & User Stories`)** already in `deliverables/`.

---

## 1. Repository Layout for MVP (`mvp/`)

All runnable application code lives inside `mvp/` without altering the read-only `dataset/` or `source_materials/` folders:

```text
hack4biz-revenue-assurance/
├── dataset/                                  # Read-only source CSVs + revenue_assurance.sqlite
├── deliverables/
│   ├── 02_BRD/                               # Done
│   ├── 03_Business_Flow_Diagram/             # Done
│   ├── 04_Use_Cases_and_User_Stories/        # Done
│   ├── 07_API_Specification/                 # Deliverable 7 (must match FastAPI OpenAPI)
│   └── 08_Prompt_Engineering_Document/       # Deliverable 8 (must match mvp/backend/app/agent/prompts.py)
└── mvp/
    ├── backend/
    │   ├── app/
    │   │   ├── engine/                       # Layer 1: 100% Deterministic Math & Matching (Zero LLM arithmetic)
    │   │   │   ├── calendar.py               # Mon-Fri, holiday 2026-09-02, cutoff_hour, SLA + 1-day grace
    │   │   │   ├── contracts.py              # Effective-dated contracts (MoMo 110->150 bps), rounding, Card Rail
    │   │   │   ├── matcher.py                # 5-step matching, provider_order_ref trust, fuzzy transfer, cash drawer
    │   │   │   ├── classifier.py             # All 22 root_causes.csv codes + open_exposure_vnd + audit trail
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
    │   │   ├── api/                          # FastAPI routes (Analyze, Forecast, Evaluate, Recommend, Approvals, Consent, Chat)
    │   │   ├── db.py                         # Dual SQLite: dataset/data/revenue_assurance.sqlite (RO) + app_state.sqlite (RW)
    │   │   └── main.py                       # FastAPI entrypoint
    │   ├── storage/                          # Runtime app_state.sqlite (approvals, consents, audit_logs; gitignored)
    │   └── requirements.txt
    ├── frontend/                             # Next.js (App Router, TypeScript, Tailwind, Recharts)
    │   └── src/
    │       ├── app/                          # 4 core views + Quick-Jump bar for 4 demo situations
    │       └── components/                   # KPI Cards, Triage Queue, Forensic Drawer, Maker-Checker Modal, AI Chat
    └── tests/                                # Pytest suite: 50/50 practice set + 4 demos + §6.4 security tests
```

---

## 2. Neuro-Symbolic Architecture & Verified Data Edge Cases

### 2.1 Why Neuro-Symbolic (Zero-Hallucination Math + Meaningful AI)
- **Deterministic Engine (`engine/`)** handles all arithmetic, dates, matching, and exposure sizing under **Appendix A** and `dataset/docs/reconciliation-rules.md`. Rules NEVER key on description wording, row order, or hardcoded order IDs.
- **Meaningful AI (`agent/`)** handles tasks where deterministic rules stop:
  1. **Plain-language forensic explanation** for household business owners without accounting staff (citing exact `PAY-*`, `STL-*`, `BNK-*`, `SHP-*`, `CTR-*` IDs).
  2. **Unstructured triage** for `TRANSFER_UNMATCHED` (matching payer name/amount/date against `bank_statement.csv`) and summarizing manual `ops_tickets.csv` context.
  3. **Action & claim evidence drafting** (PII-masked claim packs for carriers/gateways/acquirer; GL entry drafts for accountants).
  4. **Tenant-scoped Copilot Q&A** & **§6.3 VPBank Channel Advisory**.

### 2.2 Verified `practice_t2_payouts.csv` & Dataset Edge Cases (Checked Directly Against SQLite)
- **Dataset counts verified:** `2,400` orders across `40` merchants (`16` household businesses = `965` orders, `24` companies = `1,435` orders); `2,397` payments; `20` refunds; `146` COD shipments; `1,695` settlements (`4,668` settlement lines including `24` unlinked `adjustment` lines totaling `-13,600,000 VND`); `2,019` bank statement lines; `202` cash drawer logs; `226` `ops_tickets`; `465` effective-dated contracts; `22` root causes.
- **Integer fee rounding:** `fee = (amount * bps + 5000) // 10000` (with VAT formula `(base * vat_rate_bps) // (10000 + vat_rate_bps)` where `vat_registered = 1`).
- **Contract version step-up:** `MOMO` `percent_bps` increases from `110` (`<= 2026-10-14`) to `150` (`>= 2026-10-15`) — must filter by transaction date.
- **Card rail ambiguity (`ORD-00223`, `MCH-028`):** Payment `PAY-000219` (`286,000 VND`, `ONEPAY`, `CARD`) was charged `25,034 VND`, matching neither `CARD_DOM` (`5,034 VND` at `176 bps`) nor `CARD_INT` (`7,865 VND` at `275 bps`).
  - *Practice-set validation mode:* return blank `contractual_net_vnd` (expected payout date `2026-09-11`), matching `practice_t2_payouts.csv` **50/50**.
  - *Production / MVP exposure mode:* fall back to `CARD_DOM` (`5,034 VND`) per `reconciliation-rules.md`, flag `rail_assumption = default_domestic_rail`, and surface `FEE_OVERCHARGE` (`+20,000 VND` exposure).
- **Non-captured payment statuses (`partial`, `failed`, `pending`, `held`):** Return blank `(contractual_net_vnd, expected_payout_date)` in practice-set mode (`ORD-00060`, `ORD-00085`, `ORD-00186`, `ORD-00365`, `ORD-00380`, `ORD-00512`, `ORD-01580`, `ORD-01866`), while internally computing indicative SLA dates in MVP mode to detect `PARTIAL_PAYMENT`, `FALSE_PAYMENT_SUCCESS`, `TRANSFER_UNMATCHED`, and `PROVIDER_HOLD`.
- **Non-sales & AML bank statement separation:** Exclude/tag `TRA LAI TIEN GUI` (160 rows, `12,750,000 VND`), `PHI DICH VU TAI KHOAN` (120 rows, `-2,673,000 VND`), `BO SUNG VON LUU DONG` (4 owner top-ups totaling `320,000,000 VND`, including household `MCH-036` and `MCH-018`), `CHARGEBACK` debits (15 rows, `-4,715,000 VND`), and unlinked `adjustment` lines (`-13,600,000 VND`).
- **Cash drawer shortage allocation:** Group `cash_drawer_daily.csv` negative `variance_vnd` by `(merchant_id, business_date)` and deterministically attribute order-level CSV exposure to the cash order with max `customer_payable_vnd` (tie-break max `order_id`).

---

## 3. Mandatory User Protections (§6.4) — Enforced in `governance/`

1. **Proposal-Only Agent:** Zero backend routes or tools execute refunds, chargeback responses, journal entries, write-offs, or external claims directly. Every action stops as a `PendingProposal`.
2. **Two-Tier Human Approval (L1 vs. L2 Maker-Checker):**
   - **L1 (Single Named Approver):** Actions `<= 1,000,000 VND` with **no** GL/book modification.
   - **L2 (Dual Named Approvers — Maker + Independent Checker):** Mandatory whenever `abs(amount_vnd) > 1,000,000` **OR** the action modifies the books/GL/AR (`is_book_change = true`). Backend rejects `checker_name == maker_name`.
3. **Immutable Audit Trail:** Every finding and approval records `order_id`, `root_cause_code`, source record IDs, AI explanation hash/text, `maker_name`, `checker_name`, and UTC+7 timestamp.
4. **Explicit Merchant Consent Gate:** Verified revenue summary / financing readiness export remains locked until the merchant explicitly records opt-in consent (`consent_id`, scope, timestamp).
5. **PDPL Privacy & Multi-Tenant Isolation (Law No. 91/2025/QH15):**
   - Mask `customer_name`, `payer_name`, phone, and address before any prompt, log, claim export, or Demo Privacy Mode UI render.
   - Enforce `merchant_id` scoping at SQL, API, and LLM context boundaries (one merchant's data never appears in another merchant's view or prompt).

---

## 4. Verified Ground Truth for Demonstration Situations & Merchant Views

| Situation | Order / Merchant | Exact Verified Records & Math | Classification, Exposure & Governance |
|---|---|---|---|
| **1. Money at Risk** | `ORD-00047` · `MCH-018` (*Organic Góc Bếp*) | WEB COD via `JNT` (`SHP-000003`, `JNT00000002`). Ordered `2026-09-02` (holiday -> base `2026-09-03`) + 7 BD SLA -> expected `2026-09-14`, grace `2026-09-15`. Delivered `2026-09-03`, `remittance_status = pending`, settled `0 VND`. `customer_payable = 436,000`, `CTR-0211` fee `17,540` -> `contractual_net = 418,460 VND`. | **`COD_NOT_REMITTED`** · `open_exposure = +418,460 VND` (pursue net after carrier fee, not 436k). Owner: `carrier_ops`. **L1 Single Approver** (`<= 1M`, claim only). Mask buyer PII. |
| **2. Customer Money (P0 First)** | `ORD-00373` · `MCH-011` (*Denim Dust Studio*) | WEB `VNPAY` (`WEB00000297`). Two `success` captures 3 min apart (`PAY-000368`/`TXN-000362`, `PAY-000369`/`TXN-000363`), both settled in `STL-00203` (`1,845,614 = 2 × 922,807 VND`), `0` refunds, books closed only `922,807 VND`. `CTR-0121` (88 bps) -> fee `8,193`, `contractual_net = 922,807 VND`. | **`DUPLICATE_CAPTURE`** (**P0 Customer Money First**). `open_exposure = -922,807 VND` (excess held). Owners: `payment_ops` + `merchant_finance`. **L2 Dual Maker-Checker** (modifies GL/3387 even though `< 1M`). |
| **3. No Loss, No Chase** | `ORD-02186` · `MCH-018` (*Organic Góc Bếp*) | WEB COD via `GHTK` (`SHP-000136`). Ordered `2026-11-21 18:58` (Sat & post-17:00 cutoff -> base Mon `2026-11-23`) + 7 BD SLA -> expected `2026-12-02`, grace ends `2026-12-03`. At cut-off `2026-12-02`, still inside grace window. `CTR-0210` fee `13,010` -> `contractual_net = 120,990 VND`. | **`IN_TRANSIT`** (`is_exception = 0`, `open_exposure = 0 VND`). **No Action / Wait** until end of `2026-12-03`. Do NOT open case, chase, or book loss. |
| **4. Team-Selected (Household Business)** | `ORD-00219` & `ORD-00220` · `MCH-015` (*Tạp Hóa Cây Xoài*, Micro HKD, VPBank) | `PAY-000216` (`VIETQR`, `178,000 VND`, `TXN-000214`) has OMS `order_id = ORD-00219` (`POS00000173`), but gateway `provider_order_ref = POS00000174` maps to `ORD-00220`, confirmed by `STL-00133` / `BNK-000715` (`178,000 VND`, `2026-09-10`). Books closed `ORD-00219` (`open_ar = 0`) and left `ORD-00220` open (`178,000`). Open ticket `TKT-000150` (`amount_claimed = 0`). | **`ORDER_MAPPING_ERROR`** (`loss_stage = allocation`). Re-link payment to `ORD-00220`, reopen `ORD-00219` AR, close `TKT-000150` only after verification. **L2 Dual Maker-Checker** (book re-allocation). Proves value of **VPBank Dynamic `MerchantQR`**. |

- **Additional Household Edge Cases for QA/Testing:** `ORD-00242` (`MCH-005` *Bánh Mì 1986*, VPBank, `TRANSFER_UNMATCHED` `320,000 VND` -> `BNK-000212`), `ORD-01805` (`MCH-010` *Tiệm Áo The Local*, `WITHHOLDING_NOT_ACCRUED` `28,110 VND` + `TKT-000158`), `ORD-01801` (`MCH-034` *Tã Và Gấu*, `CANCEL_NOT_REFUNDED` `1,024,000 VND` `> 1M` L2 Maker-Checker), `MCH-036` (*Đồ Chơi Gỗ Nhỏ*, `80,000,000 VND` `BO SUNG VON LUU DONG`).
- **Merchant Channel Views + VPBank Alternative (§6.3):** Implemented for `MCH-018`, `MCH-011`, and `MCH-015`/`MCH-005`. All VPBank comparison fees/SLAs must cite dated public sources or carry explicit `[ILLUSTRATIVE ASSUMPTION — NOT VPBANK PUBLISHED TARIFF]` tags (never reuse sandbox contract rates for VPBank).

---

## 5. Team Work Breakdown (4 Parallel Tracks)

| Track | Scope & Owned Files | Definition of Done |
|---|---|---|
| **Dev 1 — Data & Core Reconciliation Engine** | `mvp/backend/app/engine/*`, `mvp/tests/test_practice_set.py` | 100% pass (**50/50**) on `dataset/practice_set/practice_t2_payouts.csv`; full 2,400-order run classifying all 22 `root_causes.csv` codes with exact `open_exposure_vnd` and audit lineage. |
| **Dev 2 — Governance, FastAPI & AI Agent** | `mvp/backend/app/governance/*`, `mvp/backend/app/agent/*`, `mvp/backend/app/api/*`, `deliverables/07_API_Specification/`, `deliverables/08_Prompt_Engineering_Document/` | Working FastAPI + dual SQLite state; hard-enforced §6.4 guardrails; Gemini integration + offline deterministic fallback; API Spec (Deliv 7) & Prompt Doc (Deliv 8) matched 1:1 to actual code. |
| **Dev 3 — Next.js Frontend & HKD UX** | `mvp/frontend/*` | Clean 4-view UI: (1) Portfolio & Merchant Analyze Dashboard, (2) Priority Triage Queue + 4 Demo Quick-Jump Bar, (3) Order Forensic Drawer + L1/L2 Maker-Checker Modal + Consent Gate, (4) Channel Advisor (§6.3 VPBank) + Ask AI Copilot + Demo Privacy Mask toggle. |
| **Dev 4 — QA, README & Video Demo** | `mvp/tests/*`, `README.md`, `deliverables/11_Video_Demo/` | Automated pytest suite for 4 demo situations, household edge cases, and security/guardrail invariants; reproducible setup & Testing section in `README.md` (Deliv 10); 3–5 min video demo from final commit hash (Deliv 11). |

---

## 6. Implementation Phases & Acceptance Gates

- **Phase 1 — Core Engine & Practice Verification (Priority #1):** Build `engine/` (`calendar.py`, `contracts.py`, `matcher.py`, `classifier.py`, `non_sales.py`) and pass **50/50** on `practice_t2_payouts.csv` + exact verification of `ORD-00047`, `ORD-00373`, `ORD-02186`, and `ORD-00219`/`ORD-00220`.
- **Phase 2 — Governance, FastAPI & Gemini Agent:** Build `governance/`, `agent/`, `channel_advisor.py`, and REST APIs; verify L1/L2 Maker-Checker enforcement, PII masking, tenant isolation, and Consent Gate via pytest.
- **Phase 3 — Next.js Frontend & End-to-End Integration:** Build UI connected live to FastAPI; pass `npm run build`; manually verify full E2E user journey across all 4 demo orders and merchant views (`MCH-018`, `MCH-011`, `MCH-015`).
- **Phase 4 — Sync Code-Linked Deliverables:** Export Deliverable 7 (API Spec), Deliverable 8 (Prompt Engineering Doc verified line-by-line against `prompts.py`), Deliverable 10 (`README.md` Testing section), and Deliverable 11 (Video Demo), keeping `deliverables/01_Project_Overview/`, `05_Wireframe_UI_Mockup/`, `06_Sequence_Diagram/` aligned.
