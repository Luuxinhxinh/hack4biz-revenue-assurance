# Deliverable 3: Business Flow Diagram (As-Is & To-Be)

**Project:** RevAssure AI — AI Merchant Revenue Assurance Agent (Hack4Biz 2026 Season 1, Topic 2)  
**Primary Segment:** Vietnamese Household Businesses (*Hộ kinh doanh*) without dedicated accounting staff, supporting full omnichannel SME portfolios (`POS`, `WEB`, `SHOPEE`, `TIKTOK`, `LAZADA`, `SFOOD`, `GRAB`)  
**Reference Cut-Off:** `2026-12-02 23:59:59 +07:00` (`Asia/Ho_Chi_Minh`)

---

## 1. Visual Diagrams (High-Resolution Swimlanes)

- **As-Is Business Flow:** [`As_Is_Business_Flow.png`](./As_Is_Business_Flow.png) | Mermaid source: [`business_flow_as_is.mmd`](./business_flow_as_is.mmd)
- **To-Be Business Flow:** [`To_Be_Business_Flow.png`](./To_Be_Business_Flow.png) | Mermaid source: [`business_flow_to_be.mmd`](./business_flow_to_be.mmd)

---

## 2. As-Is Business Flow (Stages 1–8 Baseline)

The As-Is workflow reflects Appendix C of the Round 2 Case Study adapted to Vietnamese household businesses and retail SMEs operating without specialized reconciliation software:

1. **Stage 1 — Sell & Collect:** Orders are captured across POS terminals, websites, e-commerce marketplaces (Shopee, TikTok Shop, Lazada), food delivery apps (GrabFood, ShopeeFood), and COD carriers (GHN, GHTK, J&T). Each channel assigns distinct references (`channel_order_ref`) and settlement cycles.
2. **Stage 2 — Daily Close:** The cashier counts physical drawer cash while the shop owner checks bank app SMS/notifications. Only cash and instant VietQR/bank transfers can be verified the same day. Personal transfers and capital top-ups (`BO SUNG VON LUU DONG`) often co-mingle in the same account.
3. **Stage 3 — Reconcile (Manual Excel):** Weekly or monthly (~6 hours/merchant/week per Appendix B default), someone exports OMS sales, marketplace payouts, and bank statements into Excel. Lump-sum payouts lack order breakdown, whitespace or typos break `VLOOKUP`, and contract rate changes (such as MoMo increasing from 110 bps to 150 bps on `2026-10-15`) go unnoticed.
4. **Stage 4 — Detect Differences:** Variances surface weeks late. Money still inside its contractual settlement SLA (`IN_TRANSIT`) is frequently mistaken for lost money, while bookkeeping omissions (unbooked gateway fees, commissions, or simulated marketplace `withholding_bps`) leave open AR balances even when cash has arrived.
5. **Stage 5 — Find the Cause:** The owner or cashier calls or messages banks, payment gateways, carriers, or marketplace account managers via Zalo/hotline without unified evidence.
6. **Stage 6–7 — Remediate & Track:** Claims and customer refunds are requested ad hoc over email or Zalo. Unrefunded cancellations and duplicate captures trigger consumer complaints; carrier COD delays (`COD_NOT_REMITTED`) and fee overcharges (`FEE_OVERCHARGE`) are often dropped before recovery.
7. **Stage 8 — Report & Tax:** Unreconciled books diverge from bank cash, creating inaccurate revenue and e-invoice exposure under Decree No. 70/2025/ND-CP and Decree No. 141/2026/ND-CP.

### As-Is Mermaid Source

```mermaid
flowchart LR
    subgraph L1["1. Customer & Sales Channels (POS / Web / COD / Marketplaces)"]
        A1["Stage 1: Sell & Collect"]
        A2["Payment captured via Cash, VietQR, Card, E-Wallet, Transfer, COD, Escrow"]
    end
    subgraph L2["2. Household Business Owner / Cashier"]
        B1["Stage 2: Daily Close"]
        B2["Pain: Personal & business funds mixed"]
        B3["Stage 3: Weekly/Monthly Excel (~6 hrs/wk)"]
        B4["Stage 4: Spot Variance Late (IN_TRANSIT confused with loss)"]
        B5["Stage 5: Manual Cause Hunt (Zalo/Hotline)"]
        B6["Stage 6-7: Ad-Hoc Claims & Dropped Cases"]
        B7["Stage 8: Wrong Revenue & Tax Risk"]
    end
    subgraph L3["3. Providers, Marketplaces & COD Carriers"]
        C1["Lump-Sum Payouts & Unlinked Adjustments"]
        C2["Unremitted COD / Holds / Chargebacks"]
    end
    subgraph L4["4. Bank Statement & Bank RM Support"]
        D1["Noisy Bank Credits (Sales + Interest + Fees + Top-Ups)"]
        D2["Bank RM Blind Spot (High Cost-to-Serve)"]
    end
    A1 --> A2 --> B1 --> B2 --> B3 --> B4 --> B5 --> B6 --> B7
    A2 --> C1 --> B3
    C1 --> D1 --> B3
    C2 --> B4
    B5 --> D2 --> B6
```

---

## 3. To-Be Business Flow (**RevAssure AI** Neuro-Symbolic Architecture)

**RevAssure AI** automates **Stages 3 through 7** while preserving human accountability and regulatory compliance:

| Swimlane / Layer | Component | Responsibility Division | Key Controls & Evidence Rules |
|---|---|---|---|
| **1. Data Sources & Firewall** | Ingestion + PDPL Firewall + Non-Sales/AML Separator | **Deterministic System** | Enforces Law No. 91/2025/QH15 & Decree 356/2025/ND-CP: masks buyer `customer_name`, `payer_name`, phone, and address before LLM/logs; enforces strict `merchant_id` tenant isolation; separates `TRA LAI TIEN GUI`, `PHI DICH VU TAI KHOAN`, `BO SUNG VON LUU DONG` (AML signal), and period-level `adjustment` lines. |
| **2. Deterministic Rules Engine** | Appendix A Forecast + 5-Step Matcher + 22-Code Classifier | **Deterministic Rules (Zero LLM Math)** | Evaluates effective-dated contracts (`merchant_provider_contracts.csv`), integer rounding `(amt * bps + 5000) // 10000`, card rail inference (domestic vs. international), Vietnam sandbox calendar (holiday `2026-09-02`, cutoff hours, SLA + 1 business day grace). Trusts `provider_order_ref` over OMS `order_id`. |
| **3. AI Agent Layer** | No-Action Gate, P0 Triage, Forensic Explainer, & VPBank Advisor | **AI Acts (Meaningful AI)** | Routes `IN_TRANSIT` / `NONE` to **No Action, Wait** (`is_exception = 0`); ranks **P0 Customer Money First** (`DUPLICATE_CAPTURE`, `CANCEL_NOT_REFUNDED`); fuzzy-matches `TRANSFER_UNMATCHED` and triages `ops_tickets`; generates plain-language explanations with record citations; recommends channels + honest VPBank alternatives (`MerchantQR`, `SoftPOS`, `SmartPOS`, `EcomPay`). |
| **4. Human Approval & Consent** | L1 Single Approver, L2 Maker-Checker, Consent Gate | **Human Approves (Responsible AI)** | **Agent proposes only — never executes refunds, claims, write-offs, or GL entries.** L1 (1 named approver) for actions `<= 1,000,000 VND` with no book change. **L2 Dual Maker-Checker** (2 named approvers) mandatory for `> 1,000,000 VND` **OR** any change to the books/GL. Separate explicit **Merchant Consent Gate** before verified revenue feeds VPBank financing. |
| **5. Execution & Audit** | Masked Dispatch & Immutable Audit Trail | **System + Human Audit** | Exports masked evidence packs to carriers/gateways/acquirer, posts approved journal corrections, surfaces VPBank RM insights, and logs `finding -> source records -> AI rationale -> approvers`. |

---

## 4. Stage-by-Stage As-Is vs. To-Be Transformation

| Stage (Appendix C) | As-Is Bottleneck | To-Be Solution (**RevAssure AI**) | Where AI Acts vs. Human Approves |
|---|---|---|---|
| **1–2. Sell, Collect & Daily Close** | Multiple unconnected rails; cash till variances and unlabelled transfers mix with personal/capital inflows. | Read-only ingestion + `cash_drawer_daily` check + recommendation to adopt VPBank Dynamic `MerchantQR` / `SoftPOS` to eliminate mapping errors. | System ingests & masks PII; Owner approves channel adoption. |
| **3. Reconcile** | ~6 hrs/week manual Excel VLOOKUP; whitespace & wrong `order_id` break joins; stale contract rates. | Automated 5-step deterministic matching + effective-dated contract engine (`100%` practice-set precision). | Deterministic engine runs math; AI fuzzy-matches ambiguous bank transfers (`ORD-00242`). |
| **4. Detect Differences** | `IN_TRANSIT` mistaken for loss; silent fee hikes (`110->150 bps`) and unbooked withholding missed. | Explicit `IN_TRANSIT` **No-Action Gate** (`ORD-02186`); `open_exposure_vnd` separated from bookkeeping-only exceptions. | Rules classify 22 codes; AI explains why `IN_TRANSIT` requires waiting, not chasing. |
| **5. Find the Cause** | Manual Zalo calls across banks, carriers, and marketplaces; no single source of truth. | Instant forensic trace linking OMS -> Payment -> Settlement -> Bank -> GL/AR -> `ops_tickets`. | AI synthesizes cross-table evidence into plain Vietnamese/English for HKD owners. |
| **6. Remediate** | Unclear ownership; customer refunds delayed; unauthorized edits risk errors. | Ranked remediation queue (**P0 Customer Money First**: `ORD-00373`), pre-filled claim/GL drafts, routed to `default_owner`. | AI drafts proposal; **Human Approves (L1 or L2 Maker-Checker)** before execution. |
| **7. Track & Close** | Claims abandoned; chargeback & SBV Circular 15/18 deadlines missed. | Live ageing, SBV/card-scheme SLA countdowns, ticket verification against cash flows, immutable audit trail. | System tracks deadlines; Human confirms closure upon bank settlement. |
| **8. Report & Tax (Roadmap)** | Inaccurate revenue & Decree 70/141 tax exposure; bank cannot underwrite unverified cash flow. | Verified revenue ledger ready for e-invoice alignment and **consent-gated** VPBank NEOBiz cash-flow financing. | Merchant signs explicit **Consent Gate** before bank credit usage. |
