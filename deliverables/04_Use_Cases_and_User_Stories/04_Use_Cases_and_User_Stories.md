# Deliverable 4: Use Cases & User Stories Specification

**Project:** RevAssure AI — AI Merchant Revenue Assurance Agent (Hack4Biz 2026 Season 1, Topic 2)  
**Target Segment Focus:** Vietnamese Household Businesses (*Hộ kinh doanh*) operating omnichannel without dedicated accounting staff, while supporting full-portfolio SME coverage across all 40 merchants and 2,400 orders.  
**Reference Cut-Off Date:** `2026-12-02 23:59:59 +07:00` (`Asia/Ho_Chi_Minh`)  
**Companion Documents:** `H4B_Topic2_BRD_RevAssure_AI.docx` (Deliverable 2), `03_Business_Flow_Diagram.md` (Deliverable 3)

---

## 1. Actor Personas

| Actor ID | Role | Context & Needs |
|---|---|---|
| **ACT-01** | **Household Business Owner** (*Chủ hộ kinh doanh*) | Runs daily store operations (`MCH-015` *Tạp Hóa Cây Xoài*, `MCH-005` *Bánh Mì 1986*, `MCH-010` *Tiệm Áo The Local*, `MCH-034` *Tã Và Gấu*) without dedicated accountants. Needs plain-language alerts, zero-jargon "who owes what" answers, and simple mobile/web approval flows. |
| **ACT-02** | **SME Merchant Owner** | Oversees multi-channel retail/F&B firms (`MCH-018` *Organic Góc Bếp*, `MCH-011` *Denim Dust Studio*). Needs portfolio match rate, open exposure by channel, L2 sign-off on high-value/book actions, and channel optimization. |
| **ACT-03** | **Merchant Accountant / Finance Staff** | Handles GL/AR reconciliation (`gl_journal`, `ar_subledger`), fee/commission/withholding accruals, and evidence packs. Serves as Maker or Checker in L2 dual-approval workflows. |
| **ACT-04** | **VPBank Merchant-Services Staff / RM** | Reviews consented merchant revenue health, resolves card acquiring disputes (as acquirer), monitors AML signals (`BO SUNG VON LUU DONG`), and recommends VPBank products (`MerchantQR`, `SoftPOS`, `SmartPOS`, `EcomPay`). |
| **ACT-05** | **External Provider / Carrier / Marketplace** *(Recipient Only)* | Receives masked, evidence-backed claims (`COD_NOT_REMITTED`, `FEE_OVERCHARGE`, `SETTLEMENT_LATE`, `PAYOUT_NETTING`). Never logs into RevAssure AI and never receives unmasked buyer PII. |

---

## 2. Detailed Use Cases (`UC-01` – `UC-10`)

### UC-01: Multi-Channel Ingestion, PDPL Masking & Non-Sales/AML Separation
- **Priority:** Must Have | **Linked BRD:** `FR-ANL-01`, `FR-ANL-04`, `FR-GOV-04`, `NFR-03`, `NFR-05`
- **Primary Actor:** System Ingestion Pipeline (triggered by `ACT-01` / `ACT-02` / `ACT-03`)
- **Trigger:** Merchant selects or uploads order-to-cash records (`sales_orders`, `payments`, `refunds`, `cod_shipments`, `settlements`, `settlement_lines`, `bank_statement`, `gl_journal`, `ar_subledger`, `cash_drawer_daily`, `ops_tickets`) or opens a merchant workspace.
- **Preconditions:** Active `merchant_id` session authenticated; binding `reference/` tables (`merchant_provider_contracts.csv`, `sla_policies.csv`, `root_causes.csv`) loaded.
- **Main Success Scenario:**
  1. System scopes all queries strictly by `merchant_id` (enforcing tenant isolation).
  2. Privacy Firewall masks buyer PII (`customer_name`, `payer_name`, `customer_phone_masked`, street address) into tokenized placeholders (e.g., `BUYER_MASKED_#0047`) before passing any context to LLM prompts, application logs, or external claim exports, complying with **Law No. 91/2025/QH15** and **Decree No. 356/2025/ND-CP**.
  3. Non-Sales & AML Separator classifies non-order bank statement lines: interest credits (`TRA LAI TIEN GUI`), bank service fees (`PHI DICH VU TAI KHOAN`), and owner capital top-ups (`BO SUNG VON LUU DONG`) — flagging top-ups/unclear inflows as bank AML/personal-mixing advisory signals rather than excluding them silently or counting them as sales.
  4. Period-level `settlement_lines` with `line_type = adjustment` and blank `channel_order_ref` (e.g., marketplace ad deductions) are isolated as period expenses and **never** allocated onto individual orders in the same batch.
- **Alternative Flows:**
  - *A1 (Missing table or malformed ref):* Whitespace in `sales_orders.channel_order_ref` is trimmed via `.strip()`; missing optional tables (e.g., no `cod_shipments` for POS-only merchant `MCH-015`) proceed gracefully without failing ingestion.
- **Postconditions:** Normalized, tenant-isolated, PII-masked dataset ready for Appendix A forecasting.
- **Sandbox Grounding:** Separates `MCH-036` (*Đồ Chơi Gỗ Nhỏ*, household) VND 80,000,000 `BO SUNG VON LUU DONG` and `MCH-018` VND 80,000,000 top-up from sales revenue; isolates 24 unlinked `adjustment` lines (-VND 13,600,000 across dataset).

### UC-02: Contractual Net & Expected Payout Date Forecasting (Appendix A)
- **Priority:** Must Have | **Linked BRD:** `FR-FRC-01`, `FR-FRC-02`, `FR-FRC-03`, `FR-FRC-04`, `NFR-01`
- **Primary Actor:** Deterministic Forecast Engine (viewed by `ACT-01`, `ACT-02`, `ACT-03`)
- **Trigger:** Batch reconciliation run or single-order inspection.
- **Preconditions:** Order and linked payment/COD shipment records exist; `merchant_provider_contracts.csv` loaded.
- **Main Success Scenario:**
  1. Engine determines transaction timestamp (`completed_at` if present, else `initiated_at`; for `COD`, uses `order_time`).
  2. Engine looks up the contract row matching `(merchant_id, provider_code, method_code)` where `effective_from <= txn_date <= effective_to` (handles MoMo fee change from `110 bps` through `2026-10-14` to `150 bps` from `2026-10-15`).
  3. For `CARD` (`ONEPAY`), engine inspects `CARD_DOM` (176 bps) vs. `CARD_INT` (275 bps) against actual fee charged on settlement/payment; if matched, locks rail; otherwise falls back to `CARD_DOM` and flags `rail_assumed = true`.
  4. Engine computes integer-rounded deductions:
     - `seller_basis = gmv_vnd - discount_merchant_vnd`
     - `processing_fee = ((customer_payable * (percent_bps + payment_fee_bps)) + 5000) // 10000 + fixed_fee_vnd`
     - `commission = (seller_basis * commission_bps + 5000) // 10000`
     - `withholding = (seller_basis * withholding_bps + 5000) // 10000`
     - `contractual_net = seller_basis + discount_platform_vnd + shipping_customer_vnd - processing_fee - commission - withholding - shipping_merchant_vnd`
  5. Engine computes `expected_payout_date`: if transaction is on a weekend or sandbox holiday (`2026-09-02`) or `hour >= cutoff_hour`, advance base date to next business day; then add `sla_business_days` (7 business days for COD).
- **Alternative Flows:**
  - *A1 (No successful capture & no carrier-confirmed COD collection):* `expected_payout_date` and `contractual_net` remain `null` per Appendix A.
- **Postconditions:** Every eligible order has exact `contractual_net_vnd`, fee breakdown, and `expected_payout_date` matching 50/50 on `practice_t2_payouts.csv`.

### UC-03: Multi-Source Reconciliation & 22-Code Root-Cause Classification
- **Priority:** Must Have | **Linked BRD:** `FR-EVL-01`, `FR-EVL-02`, `FR-EVL-03`, `FR-EVL-05`, `NFR-01`
- **Primary Actor:** Deterministic Reconciliation Engine & AI Forensic Layer
- **Trigger:** Forecast complete; engine compares Expected vs. Payment vs. Settlement vs. Bank vs. GL/AR vs. Cash Drawer.
- **Main Success Scenario:**
  1. Engine executes 5-step deterministic join: (`settlements.bank_reference = bank_statement.end_to_end_id`), (`provider_txn_id`), (`channel_order_ref.strip()`), (`provider_order_ref` overrides conflicting `payments.order_id`), and daily `cash_drawer_daily` variance allocation (assigning negative `variance_vnd` to largest cash order of that merchant-day).
  2. Engine computes `actual_settled_vnd`, `bank_credited_vnd`, `book_open_ar_vnd`, and `open_exposure_vnd` (`>0` merchant short, `<0` excess held, `0` matched or book-only).
  3. Engine evaluates evidence-based predicates (never description wording, IDs, or row order) to assign one of the 22 codes from `reference/root_causes.csv` and sets `is_exception` (`0` or `1`).
  4. System links every finding to exact source record IDs (`payment_id`, `settlement_id`, `statement_line_id`, `shipment_id`, `journal_id`, `ticket_id`) for the audit trail.
- **Postconditions:** All 2,400 orders classified with deterministic `root_cause_code`, `open_exposure_vnd`, `loss_stage`, `default_owner`, and audit links.

### UC-04: "No Action, Wait" — Money in Transit Verification (`IN_TRANSIT`)
- **Priority:** Must Have | **Linked BRD:** `FR-EVL-04`, `FR-REC-01`
- **Primary Actor:** `ACT-01` / `ACT-02` / `ACT-03`
- **Trigger:** Order has a valid payment/COD collection whose payout has not yet arrived at cut-off `2026-12-02`.
- **Preconditions:** `expected_payout_date` is calculated; `grace_business_days = 1`.
- **Main Success Scenario:**
  1. Engine checks `cutoff_date (2026-12-02) <= expected_payout_date + 1 business day grace`.
  2. Condition evaluates **TRUE** -> System assigns `root_cause_code = IN_TRANSIT`, `is_exception = 0`, `open_exposure_vnd = 0`.
  3. AI Agent generates a calm, plain-language explanation: states exact order time, cutoff/weekend shift, SLA days, expected payout date, grace expiry date, and confirms **zero loss**.
  4. System suppresses all claim/refund/write-off buttons and places the order in the **"No Action Required — Monitor Until Grace Expiry"** queue.
- **Alternative Flows:**
  - *A1 (Grace date passed without payout):* On the business day after grace expires (`cutoff_date > expected_payout_date + 1 BD`), order automatically promotes to `COD_NOT_REMITTED` (if COD) or `SETTLEMENT_LATE` / `PROVIDER_HOLD` (if gateway).
- **Postconditions:** Zero false-positive claims sent; zero premature bad-debt write-offs.
- **Sandbox Grounding (`ORD-02186`, `MCH-018`):** Placed Saturday `2026-11-21 18:58` (weekend + after 17:00 cutoff -> base day Mon `2026-11-23`) + 7 BD SLA = `2026-12-02`; + 1 BD grace = `2026-12-03`. At `2026-12-02`, `2026-12-02 <= 2026-12-03` -> `IN_TRANSIT`, `contractual_net = 120,990 VND`, `open_exposure = 0 VND`, **No action / Wait**.

### UC-05: Customer-Money-First Exception Handling (`DUPLICATE_CAPTURE`, `CANCEL_NOT_REFUNDED`)
- **Priority:** Must Have (P0) | **Linked BRD:** `FR-EVL-03`, `FR-REC-01`, `FR-REC-02`, `FR-GOV-01`, `FR-GOV-02`
- **Primary Actor:** `ACT-02` / `ACT-03` / `ACT-01` (with `ACT-04` for card disputes)
- **Trigger:** Reconciliation identifies >1 successful capture on a single order (`DUPLICATE_CAPTURE`) or a cancelled order with settled/successful payment and zero refund (`CANCEL_NOT_REFUNDED`).
- **Preconditions:** `open_exposure_vnd < 0` (merchant holds excess customer funds).
- **Main Success Scenario:**
  1. Triage engine pins the case to **Priority Tier P0 (Customer Money First)** at the top of the Merchant Inbox, citing SBV Circular 15/2024 consumer-protection risk.
  2. AI Agent explains the double-charge or unrefunded cancellation, computes exact excess amount held (`negative exposure`), and highlights that books (`ar_subledger` / `gl_journal`) understate liability (`3387`).
  3. System drafts two linked proposals (never auto-executed): (a) Customer Refund / Void request to provider (`payment_ops` / `merchant_finance`), and (b) GL payable accrual entry (`Dr 112/131 or 511 / Cr 3387`) so merchant does not treat customer money as revenue.
  4. Because the remediation includes a **change to the books** (and/or exceeds `1,000,000 VND`), System enforces **L2 Dual Named Approvers (Maker-Checker)**.
- **Alternative Flows:**
  - *A1 (Merchant rejects refund claiming partial fulfillment):* Checker must enter mandatory rejection rationale; logged in immutable audit trail.
- **Postconditions:** Customer refund & GL adjustment queued only after L2 Maker + Checker sign-off.
- **Sandbox Grounding:**
  - `ORD-00373` (`MCH-011`): VNPAY `WEB00000297` captured twice (`PAY-000368` & `PAY-000369`), settled `1,845,614 VND` in `STL-00203`, books booked only `922,807 VND`. `open_exposure = -922,807 VND`. Requires **L2 Maker-Checker** because GL/payable adjustment modifies the books despite `< 1,000,000 VND`.
  - `ORD-01801` (`MCH-034`, household): TikTok cancelled order (`1,024,000 VND`) settled `898,048 VND` net (`STL-01460`), zero refunds -> `CANCEL_NOT_REFUNDED` -> **L2 Maker-Checker** (`> 1,000,000 VND` & book change).

### UC-06: Overdue COD & Provider Leakage Claim Packaging (`COD_NOT_REMITTED`, `FEE_OVERCHARGE`, `SETTLEMENT_LATE`)
- **Priority:** Must Have | **Linked BRD:** `FR-EVL-03`, `FR-REC-01`, `FR-REC-02`, `FR-GOV-01`, `NFR-04`
- **Primary Actor:** `ACT-01` / `ACT-02` / `ACT-03`; Recipient: `ACT-05`
- **Trigger:** `cutoff_date > expected_payout_date + 1 BD grace` with missing/short payout, or `actual_fee > contractual_fee`.
- **Main Success Scenario:**
  1. Engine classifies exception (`COD_NOT_REMITTED`, `SETTLEMENT_LATE`, `FEE_OVERCHARGE`, `PROVIDER_HOLD`, `SHIPPING_OMITTED`, `PAYOUT_NETTING`, or `CHARGEBACK`).
  2. For COD, engine sizes claim strictly at **net after contractual carrier fee** (`cod_amount_vnd - carrier_fee_vnd`), never gross COD, and flags counterparty risk (carriers are unlicensed payment intermediaries).
  3. AI Agent drafts a formal, PII-masked claim notice (including `tracking_no` / `provider_txn_id`, contract clause, expected vs. actual VND, and days overdue) and assigns `default_owner` (`carrier_ops` or `payment_ops`).
  4. System routes to **L1 Single Approver** if `<= 1,000,000 VND` and no book write-off, or **L2 Dual Maker-Checker** if `> 1,000,000 VND` or book adjustment.
- **Sandbox Grounding (`ORD-00047`, `MCH-018`):** J&T COD `SHP-000003` (`JNT00000002`), ordered `2026-09-02` (holiday -> base `2026-09-03`), expected `2026-09-14`, grace `2026-09-15`. At `2026-12-02`, 56 business days overdue. Claim sized at `418,460 VND` (`436,000 - 17,540` per `CTR-0211`), owner `carrier_ops`, L1 approval, buyer `Nguyễn Văn An` / `093***609` masked.

### UC-07: Household Business Edge Cases — Mapping Errors, Unmatched Transfers, Withholding & Cash Drawer
- **Priority:** Must Have | **Linked BRD:** `FR-EVL-02`, `FR-EVL-03`, `FR-EVL-05`, `FR-EVL-06`, `FR-REC-02`
- **Primary Actor:** `ACT-01` (Household Business Owner) / `ACT-03`
- **Trigger:** Detection of conflicting order IDs, unmatched bank transfers, household marketplace withholding omissions, or daily cash drawer shortages.
- **Main Success Scenario:**
  1. **Conflicting Identifiers (`ORDER_MAPPING_ERROR`):** When `payments.order_id` disagrees with `payments.provider_order_ref`, engine trusts `provider_order_ref` + `settlement_lines.channel_order_ref`, flags the mislinked pair, and drafts an L2-gated AR/GL re-allocation (crediting the truly paid order, reopening the unpaid order).
  2. **Unmatched Bank Transfers (`TRANSFER_UNMATCHED`):** AI Agent assists deterministic scorer in matching `bank_statement` credits lacking `end_to_end_id` against open `TRANSFER` orders by exact/near amount, timestamp proximity, and normalized `payer_name` vs. `counterparty`, proposing AR closure (L2) without double-charging the customer.
  3. **Household Marketplace Withholding (`WITHHOLDING_NOT_ACCRUED`):** For household sellers with simulated `withholding_bps = 150` on Shopee/TikTok/Lazada/GrabFood/ShopeeFood, engine verifies settlement deductions match contract (`0 VND` cash exposure) and drafts GL `Dr 811 / Cr 131` accrual (L2) while closing any redundant `ops_tickets`.
  4. **Cash Drawer Variance (`CASH_DRAWER_SHORT`):** Negative `variance_vnd` in `cash_drawer_daily` is attributed to the day's largest POS cash order for deterministic reporting (`store_ops` accountability).
- **Sandbox Grounding:**
  - **4th Demo Case (`ORD-00219` & `ORD-00220`, `MCH-015` *Tạp Hóa Cây Xoài*, Micro Household Business, VPBank):** `PAY-000216` (`VIETQR`, `178,000 VND`) tagged `ORD-00219` (`POS00000173`) in OMS, but `provider_order_ref = POS00000174` and `STL-00133` (`BNK-000715`) belong to **`ORD-00220`**. Open ticket `TKT-000150` (`amount_claimed = 0`) is resolved with concrete evidence -> **L2 Maker-Checker** to re-allocate `178,000 VND` to `ORD-00220` and investigate missing payment for `ORD-00219`.
  - Secondary household cases: `ORD-00242` (`MCH-005` *Bánh Mì 1986*, `TRANSFER_UNMATCHED` `320,000 VND` matched to `BNK-000212` `TRUONG GIA HAN CK`); `ORD-01805` (`MCH-010` *Tiệm Áo The Local*, `WITHHOLDING_NOT_ACCRUED` `28,110 VND` + `TKT-000158`).

### UC-08: Human-in-the-Loop L1 / L2 Maker-Checker Approval & Immutable Audit Trail
- **Priority:** Must Have | **Linked BRD:** `FR-GOV-01`, `FR-GOV-02`, `FR-GOV-03`, `NFR-05`
- **Primary Actor:** `ACT-01`, `ACT-02`, `ACT-03`, `ACT-04`
- **Trigger:** User clicks "Review & Approve" on any AI-proposed remediation.
- **Main Success Scenario:**
  1. System evaluates deterministic routing rule: `requires_dual_approval = (abs(action_amount_vnd) > 1_000_000) OR (modifies_books == True)`.
  2. For L1 (`<= 1,000,000 VND` and no book change), a single named approver confirms action with timestamp and optional note.
  3. For L2 (`> 1,000,000 VND` or any GL/AR/write-off/refund change), **Maker** submits and a distinct **Checker** (for HKDs: Merchant Owner + designated co-owner/bookkeeper/bank RM reviewer) must separately approve; same-user self-approval is hard-blocked (`HTTP 403`).
  4. Approved state transitions to `APPROVED_READY_FOR_DISPATCH` and writes an immutable `audit_trail` record linking `order_id`, `root_cause_code`, source record IDs, AI rationale hash, Maker ID/timestamp, and Checker ID/timestamp.
- **Alternative Flows:**
  - *A1 (Missing Checker on L2):* Action remains `PENDING_SECOND_APPROVAL`; execution endpoint refuses dispatch (`HTTP 409`).

### UC-09: Merchant Channel Optimization & Honest VPBank Alternative Recommendation
- **Priority:** Must Have | **Linked BRD:** `FR-ANL-03`, `FR-REC-03`, `FR-REC-04`, `FR-REC-05`, `NFR-02`
- **Primary Actor:** `ACT-01`, `ACT-02`, `ACT-04`
- **Trigger:** User opens Merchant View (`MCH-018`, `MCH-011`, `MCH-015`, or any of 40 merchants) -> Channel Advisory tab.
- **Main Success Scenario:**
  1. System computes per-channel KPIs: order volume, GMV, contractual vs. effective fee rate (`%`), average settlement speed (days), exception rate, and open exposure.
  2. Rules + AI rank channels (`Keep`, `Change Provider`, `Add Channel`, `Drop/Reduce Channel`) based strictly on merchant data (e.g., high COD `J&T` delay rate vs. zero-fee `VIETQR` or `VNPAY`).
  3. Whenever the top recommendation is non-VPBank (or retains a non-VPBank setup), the **VPBank Alternative Engine (§6.3)** automatically attaches the closest VPBank product from `docs/vpbank-merchant-services-snapshot.md`:
     - `VIETQR` / `TRANSFER` -> **VPBank MerchantQR** (eliminates `TRANSFER_UNMATCHED` & `ORDER_MAPPING_ERROR` via dynamic per-order QR).
     - `POS + CARD` -> **VPBank SoftPOS (Tap to Phone)** for micro HKD (zero hardware CapEx) or **POS / SmartPOS** for high-volume retail.
     - `WEB + CARD/EWALLET/QR` -> **VPBank EcomPay Gateway**.
  4. All VPBank fee/SLA comparison figures are explicitly tagged `[ILLUSTRATIVE ASSUMPTION — NOT VPBANK PUBLISHED TARIFF]` or cited with a dated source — **never** copying sandbox contract fees.
  5. Honest ranking rule: if a non-VPBank channel (e.g., Marketplace Escrow for customer acquisition on `MCH-011`) remains essential, the system honestly states what VPBank would need (e.g., EcomPay bundled fee/reconciliation API parity) to become the top choice.

### UC-10: Merchant Consent Gate for Financing & Tenant-Scoped AI Copilot Q&A
- **Priority:** Must Have | **Linked BRD:** `FR-GOV-04`, `FR-GOV-05`, `FR-GOV-06`, `NFR-02`, `NFR-03`
- **Primary Actor:** `ACT-01`, `ACT-02`, `ACT-04`
- **Trigger:** (a) Merchant/RM clicks "Share Verified Revenue with VPBank" for cash-flow loan/OD eligibility, or (b) User asks the AI Copilot a question in the merchant workspace.
- **Main Success Scenario:**
  1. **Consent Gate:** Before any verified revenue summary or clean cash-flow score is exposed to financing/credit workflows, a modal displays exact scope, purpose, data fields shared (aggregated verified revenue, zero buyer PII), and revocability; merchant checks explicit opt-in and records timestamped `consent_id`. Without `consent_status = GRANTED`, the financing/RM credit endpoint returns `403 Consent Required`.
  2. **AI Copilot Q&A:** User asks e.g. *"Why is ORD-02186 not paid yet?"* or *"Which orders owe customers money?"*. System retrieves **only** the active `merchant_id`'s masked deterministic findings, passes structured JSON + strict system prompt (prohibiting number fabrication or cross-merchant disclosure) to Gemini, and returns a grounded answer with clickable record citations. If asked about another merchant (`MCH-011` while viewing `MCH-018`) or asked to execute a refund directly, the Copilot refuses cleanly.

---

## 3. User Stories & Acceptance Criteria (`US-01` – `US-18`)

### Epic 1: Data Ingestion, Privacy & Portfolio Health Analytics
- **US-01 (Tenant-Isolated Merchant Dashboard)** — *Must Have* (`FR-ANL-01`, `UC-01`)  
  **As a** Household Business Owner (`ACT-01`), **I want to** see my store's match rate, total expected vs. received money, effective fees, and open exposure broken down by channel, **so that** I know immediately whether my business is losing cash without opening Excel.  
  - *AC1 (Given/When/Then):* **Given** I select `MCH-015` (*Tạp Hóa Cây Xoài*), **When** the dashboard loads, **Then** all KPIs reflect strictly `MCH-015`'s 61 orders, displaying match rate, effective fee (`%`), average settlement speed (business days), unresolved exception count, and open exposure ageing buckets (`0–7d`, `8–30d`, `>30d`), with zero records from any other merchant.
- **US-02 (Non-Sales & AML Bank Credit Separation)** — *Must Have* (`FR-ANL-04`, `UC-01`)  
  **As a** VPBank RM (`ACT-04`) or Merchant Owner (`ACT-01`), **I want** bank interest, bank fees, period ad adjustments, and owner capital top-ups (`BO SUNG VON LUU DONG`) separated from sales payouts, **so that** non-sales deposits are neither miscounted as revenue nor ignored as AML/tax signals.  
  - *AC1:* **Given** `MCH-036` has an `80,000,000 VND` `BO SUNG VON LUU DONG` credit, **When** bank statement classification runs, **Then** it is tagged `NON_SALES_OWNER_TOPUP` (excluded from GMV/match rate, visible in the AML & Non-Sales panel).  
  - *AC2:* **Given** a settlement batch contains a `-13,600,000 VND` period `adjustment` line with blank `channel_order_ref`, **When** order payouts are summed, **Then** the adjustment is displayed at batch/period level and never subtracted from matched individual orders.
- **US-03 (PDPL PII Masking Before AI & Exports)** — *Must Have* (`FR-GOV-04`, `UC-01`)  
  **As a** Compliance Officer / Bank RM (`ACT-04`), **I want** all buyer names, phone numbers, and addresses masked before entering AI prompts, logs, or third-party claim exports, **so that** the platform complies with Vietnam Law No. 91/2025/QH15.  
  - *AC1:* **Given** `ORD-00047` has `customer_name = "Nguyễn Văn An"` and `customer_phone_masked = "093***609"`, **When** the AI Explainer prompt or J&T claim pack is generated, **Then** raw buyer PII is replaced by an anonymized token (`[MASKED_BUYER]`) and zero unmasked PII appears in server logs or prompt payloads.

### Epic 2: Contractual Forecasting & No-Action Gate (`Appendix A`)
- **US-04 (Effective-Dated Contract & Rail Forecast)** — *Must Have* (`FR-FRC-01`..`04`, `UC-02`)  
  **As a** Merchant Accountant (`ACT-03`), **I want** the system to calculate contractual net payout and expected payout date using effective-dated contracts and inferred card rails, **so that** silent fee hikes like MoMo's `110 -> 150 bps` change on `2026-10-15` are accurately tracked.  
  - *AC1:* **Given** the 50 orders in `practice_t2_payouts.csv`, **When** the Forecast Engine runs, **Then** it matches `contractual_net_vnd` and `expected_payout_date` on **50/50 (100%)** of reference cases, and leaves both blank when no successful capture or carrier COD collection exists.
- **US-05 ("No Action, Wait" Gate for Money in Transit — COD & Gateways)** — *Must Have* (`FR-EVL-04`, `UC-04`)  
  **As a** Household Business Owner (`ACT-01`), **I want** orders still within their contractual SLA plus 1 business day of grace to be marked `IN_TRANSIT` with a clear "No Action, Wait" status, **so that** I do not waste time chasing carriers or wrongly write off normal settlement delays as losses.  
  - *AC1 (Mandatory `ORD-02186` Verification):* **Given** `ORD-02186` (`MCH-018`) was placed Saturday `2026-11-21 18:58` (after 17:00 cutoff) via GHTK COD, **When** evaluated at cut-off `2026-12-02`, **Then** the engine shifts base date to Monday `2026-11-23`, computes `expected_payout_date = 2026-12-02` (`+7 BD`), applies 1-BD grace (`2026-12-03`), classifies `root_cause_code = IN_TRANSIT`, `is_exception = 0`, `open_exposure_vnd = 0`, and disables all Claim/Refund/Write-off actions with the message *"No action needed — wait until 2026-12-03"*.
- **US-06 ("No Action" Clean Order Verification)** — *Must Have* (`FR-EVL-04`, `UC-03`)  
  **As a** Merchant Owner (`ACT-02`), **I want** fully reconciled orders (`NONE`) to be clearly separated from exceptions, **so that** I only focus on real discrepancies.  
  - *AC1:* **Given** an order where contractual net equals settled payout, bank credit, and GL/AR entries, **When** evaluated, **Then** `root_cause_code = NONE`, `is_exception = 0`, `open_exposure_vnd = 0`, and no remediation ticket is opened.

### Epic 3: Exception Forensics, Customer-Money-First & Household Edge Cases
- **US-07 (Customer-Money-First Priority Queue)** — *Must Have* (`FR-REC-01`, `UC-05`)  
  **As a** Merchant Owner (`ACT-02`) / Bank Compliance Reviewer (`ACT-04`), **I want** `DUPLICATE_CAPTURE` and `CANCEL_NOT_REFUNDED` exceptions automatically pinned at P0 above merchant-receivable claims, **so that** we protect buyers first and prevent consumer complaints to VPBank.  
  - *AC1 (Mandatory `ORD-00373` Verification):* **Given** `ORD-00373` (`MCH-011`) has two successful VNPAY captures (`PAY-000368`, `PAY-000369`) both settled in `STL-00203` (`1,845,614 VND`), **When** the Exception Queue renders, **Then** `ORD-00373` appears in **P0 Customer Money First** with `root_cause_code = DUPLICATE_CAPTURE`, `open_exposure_vnd = -922,807` (excess held), and proposed refund + `3387` payable journal entry.
- **US-08 (Overdue COD Sizing After Carrier Fee)** — *Must Have* (`FR-EVL-03`, `UC-06`)  
  **As a** Household/SME Owner (`ACT-01`/`ACT-02`), **I want** overdue COD claims calculated strictly as net COD after contractual carrier fees with exact business-day ageing, **so that** carrier claims are accurate and immediately actionable.  
  - *AC1 (Mandatory `ORD-00047` Verification):* **Given** `ORD-00047` (`MCH-018`) was ordered on sandbox holiday `2026-09-02` via J&T COD (`436,000 VND`, fee `17,540 VND` under `CTR-0211`), **When** evaluated at `2026-12-02`, **Then** base date shifts to `2026-09-03`, `expected_payout_date = 2026-09-14`, grace expires `2026-09-15`, `root_cause_code = COD_NOT_REMITTED`, `open_exposure_vnd = +418,460`, owner is `carrier_ops`, and a masked J&T claim draft is generated.
- **US-09 (Conflicting Identifier Resolution — Household Showcase)** — *Must Have* (`FR-EVL-02`, `UC-07`)  
  **As a** Household Business Owner without an accountant (`ACT-01`), **I want** the system to detect when my POS/OMS linked a payment to the wrong order (`payments.order_id != provider_order_ref`) and explain how to fix both orders, **so that** I neither lose track of unpaid orders nor chase a customer who already paid.  
  - *AC1 (4th Demo Case `ORD-00219`/`ORD-00220` Verification):* **Given** `MCH-015` (*Tạp Hóa Cây Xoài*) has `PAY-000216` (`178,000 VND`) linked in OMS to `ORD-00219` (`POS00000173`) while `provider_order_ref = POS00000174` and `STL-00133` (`BNK-000715`) correspond to `ORD-00220`, **When** reconciliation runs, **Then** the system trusts `provider_order_ref`, assigns `ORDER_MAPPING_ERROR`, links open ticket `TKT-000150`, and proposes L2-gated re-allocation closing `ORD-00220` AR and reopening `ORD-00219`.
- **US-10 (Unmatched Transfers, Household Withholding & Cash Drawer Variance)** — *Should Have* (`FR-EVL-03`, `FR-EVL-05`, `UC-07`)  
  **As a** Household Business Owner (`ACT-01`), **I want** unlabelled bank transfers (`TRANSFER_UNMATCHED`), simulated marketplace `withholding_bps` omissions (`WITHHOLDING_NOT_ACCRUED`), and daily till shortages (`CASH_DRAWER_SHORT`) clearly separated into cash-at-risk vs. bookkeeping fixes, **so that** I know when money actually entered my account.  
  - *AC1:* **Given** `ORD-00242` (`MCH-005`) is unpaid in OMS (`320,000 VND`) and `BNK-000212` shows `320,000 VND` from `TRUONG GIA HAN CK` on `2026-09-10`, **When** transfer matching runs, **Then** AI ranks `BNK-000212` as candidate match with confidence score and proposes `TRANSFER_UNMATCHED` AR closure (`exposure = 0`) without billing the customer twice.  
  - *AC2:* **Given** `ORD-01805` (`MCH-010`, household) has `withholding = -28,110 VND` in `STL-01433` and `withholding_booked_vnd = 0` in `ar_subledger`, **When** evaluated, **Then** it classifies `WITHHOLDING_NOT_ACCRUED`, `exposure = 0`, and notes the `150 bps` rate is a sandbox contract term rather than statutory tax.

### Epic 4: Responsible AI Guardrails, Approvals & Consent
- **US-11 (Propose-Only Enforcement & L1 Single Approval)** — *Must Have* (`FR-GOV-01`, `FR-GOV-02`, `UC-08`)  
  **As a** Risk & Compliance Lead (`ACT-04`), **I want** the AI agent strictly prevented from executing refunds, claims, or journal entries directly, requiring a named L1 approver for actions `<= 1,000,000 VND` with no book edits, **so that** human accountability is preserved on every action.  
  - *AC1:* **Given** `ORD-00047` (`418,460 VND` J&T COD claim, no GL change), **When** `carrier_ops` approves with named approver `Nguyen Minh (carrier_ops)`, **Then** status updates to `APPROVED` and logs the approver in `audit_trail`; prior to click, external dispatch is blocked.
- **US-12 (Mandatory L2 Dual Maker-Checker for >1M VND OR Any Book Change)** — *Must Have* (`FR-GOV-02`, `UC-08`)  
  **As a** Finance Controller / Merchant Owner (`ACT-02`/`ACT-03`), **I want** every action exceeding `1,000,000 VND` **or** modifying GL/AR/write-offs to require two distinct named approvers (Maker + Checker), **so that** no single user or AI can alter accounting books or move large funds unilaterally.  
  - *AC1:* **Given** `ORD-00373` (`-922,807 VND` < 1M, **but modifies GL/AR**) or `ORD-01801` (`1,024,000 VND` > 1M), **When** Maker A submits approval, **Then** status becomes `PENDING_CHECKER`; if Maker A attempts to act as Checker, the system rejects with `403 Same-User Maker-Checker Prohibited`; only after distinct Checker B approves does status become `APPROVED` with full audit trail.
- **US-13 (Immutable Audit Trail & Evidence Citation)** — *Must Have* (`FR-GOV-03`, `NFR-02`, `UC-08`)  
  **As an** Auditor / Hackathon Judge, **I want** every finding and approved action linked to exact source record IDs, deterministic calculations, AI explanations, and named approvers, **so that** every decision is 100% reproducible and verifiable.  
  - *AC1:* **Given** any resolved or open case, **When** I inspect its Audit Drawer, **Then** I see exact links (`order_id`, `payment_id`, `settlement_id`, `statement_line_id`, `contract_id`, `journal_id`) plus immutable Maker/Checker timestamps.
- **US-14 (Explicit Merchant Consent Gate for Financing)** — *Must Have* (`FR-GOV-05`, `UC-10`)  
  **As a** Household Business Owner (`ACT-01`), **I want** an explicit opt-in consent step before my verified revenue data can be used by VPBank for cash-flow loan or overdraft assessment, **so that** I stay in full control of my financial data.  
  - *AC1:* **Given** `MCH-015` has `consent_status = NOT_GRANTED`, **When** an RM or financing module requests verified revenue for credit scoring, **Then** the system blocks access (`403 Consent Required`) until the merchant explicitly submits consent (`consent_id`, scope, timestamp logged).

### Epic 5: Channel Recommendations, VPBank Alternative & AI Copilot
- **US-15 (Channel Performance & Actionable Recommendation)** — *Must Have* (`FR-REC-03`, `UC-09`)  
  **As a** Merchant Owner (`ACT-01`/`ACT-02`), **I want** channel-by-channel comparisons of effective fees, settlement speed, and exception exposure with clear `Keep / Change Provider / Add / Drop` advice, **so that** I can steer customers toward faster, safer payment rails.  
  - *AC1:* **Given** `MCH-018` uses 10 providers including slow/risky COD (`J&T`, `GHN`, `GHTK`) and high-fee cards (`ONEPAY` 176–275 bps) alongside zero-fee `VIETQR`, **When** viewing `MCH-018`'s Channel Advisory, **Then** RevAssure AI recommends reducing/replacing unremitted COD with prepaid QR/online payment incentives and consolidating fragmented POS rails.
- **US-16 (Honest VPBank Alternative Comparison — §6.3)** — *Must Have* (`FR-REC-04`, `FR-REC-05`, `UC-09`)  
  **As a** VPBank Merchant-Services RM (`ACT-04`) or Merchant (`ACT-02`), **I want** every non-VPBank channel recommendation paired with the closest VPBank service (`MerchantQR`, `SoftPOS`, `SmartPOS`, `EcomPay`), an honest comparison, and what would make VPBank the #1 choice, **so that** recommendations remain trustworthy without fabricating VPBank pricing.  
  - *AC1:* **Given** `MCH-018` (`POS|WEB`) or `MCH-011` (`WEB|SHOPEE|TIKTOK`) or `MCH-015` (`POS` HKD) receives a non-VPBank recommendation, **When** the VPBank Alternative panel renders, **Then** it maps `VIETQR/TRANSFER -> MerchantQR`, `POS CARD -> SoftPOS / SmartPOS`, `WEB -> EcomPay`, explicitly tags any illustrative fee/SLA benchmark as `[ILLUSTRATIVE ASSUMPTION — NOT VPBANK PUBLISHED TARIFF]` (never reusing sandbox contract fees), and states honestly what makes VPBank competitive (e.g., dynamic per-order QR eliminating `ORDER_MAPPING_ERROR`, SoftPOS zero hardware cost for HKDs, and NEOBiz Maker-Checker).
- **US-17 (Grounded AI Copilot with Hallucination & Cross-Tenant Refusal)** — *Should Have* (`FR-GOV-06`, `NFR-02`, `UC-10`)  
  **As a** Household Business Owner (`ACT-01`), **I want** to ask natural-language questions about my orders and exceptions in plain Vietnamese/English and receive verified answers citing exact records, **so that** I don't need accounting training to understand what happened.  
  - *AC1:* **Given** I am inside `MCH-018` workspace and ask *"Explain ORD-00047 and ORD-02186"*, **When** Gemini responds, **Then** all VND figures match the Deterministic Engine (`418,460 VND` overdue J&T vs. `0 VND` exposure `IN_TRANSIT` GHTK), buyer PII is masked, and if I ask for `MCH-011`'s orders, the Copilot refuses due to tenant isolation.
- **US-18 (Offline/Fallback Resilience for Live Demo)** — *Could Have* (`NFR-07`, `UC-10`)  
  **As a** Hackathon Team Presenter, **I want** the AI Copilot and explanation pipeline to degrade gracefully to a deterministic template + local fallback if external LLM quota or internet is unavailable, **so that** live judging never crashes.  
  - *AC1:* **Given** the Gemini API key is absent or rate-limited (`429`), **When** an order explanation is requested, **Then** the backend seamlessly falls back to the structured evidence-summary generator with a clear `"Deterministic Fallback Mode"` badge and zero UI errors.
