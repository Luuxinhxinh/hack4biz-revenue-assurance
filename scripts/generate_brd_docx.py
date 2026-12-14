"""Generate Deliverable 2: H4B_Topic2_BRD_RevAssure_AI.docx (Business Requirements Document)."""

from pathlib import Path
from docx_theme import (
    init_document, add_cover_page, add_h1, add_h2, add_h3,
    add_para, add_bullet, add_callout, add_styled_table, add_image_with_caption
)

ROOT = Path(r"C:\Users\ADMIN\.gemini\antigravity\scratch\hack4biz-revenue-assurance")
OUT_PATH = ROOT / "deliverables" / "02_BRD" / "H4B_Topic2_BRD_RevAssure_AI.docx"
AS_IS_IMG = ROOT / "deliverables" / "03_Business_Flow_Diagram" / "As_Is_Business_Flow.png"
TO_BE_IMG = ROOT / "deliverables" / "03_Business_Flow_Diagram" / "To_Be_Business_Flow.png"
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)


def build():
    doc = init_document(
        header_text="Deliverable 2: Business Requirements Document (BRD) | RevAssure AI",
        footer_left="Hack4Biz 2026 Season 1 — Topic 2: AI Merchant Revenue Assurance Agent"
    )

    add_cover_page(
        doc,
        doc_tag="Hack4Biz 2026 Season 1 — Round 2 Submission (Deliverable 2)",
        title="Business Requirements Document (BRD)\nRevAssure AI",
        subtitle="AI Merchant Revenue Assurance Agent for Vietnamese Household Businesses & Omnichannel SMEs — Engineered for VPBank Merchant Services",
        meta_rows=[
            ["Product Name", "RevAssure AI (Omnichannel Revenue Assurance & VPBank Channel Advisor)"],
            ["Competition Track", "Hack4Biz 2026 Season 1 — Round 2, Topic 2 (Official Case Study vLight)"],
            ["Version & Date", "v1.0 — 2026-12-14 (Reference Sandbox Cut-Off: 2026-12-02 23:59:59 +07:00)"],
            ["Target Segment Focus", "Vietnamese Household Businesses (Hộ kinh doanh) without dedicated accounting staff (full 40-merchant / 2,400-order MVP coverage)"],
            ["Planned Tech Stack", "Next.js (TypeScript) + Python FastAPI (Deterministic Rules Engine + SQLite) + Gemini API (with offline deterministic fallback)"],
            ["Companion Deliverables", "Deliverable 3: Business Flow Diagrams (As-Is & To-Be) | Deliverable 4: Use Cases & User Stories (UC-01..10, US-01..18)"]
        ]
    )

    # =========================================================================
    # SECTION 1: EXECUTIVE SUMMARY & CHALLENGE ALIGNMENT
    # =========================================================================
    add_h1(doc, "1. Executive Summary & Challenge Alignment")
    add_para(
        doc,
        "Vietnamese household businesses (hộ kinh doanh) and retail SMEs collect revenue across fragmented rails — cash drawers, VietQR, bank transfers, POS cards, e-wallets, websites, Cash-on-Delivery (COD) carriers, and e-commerce marketplaces. Strong sales frequently mask silent revenue leakage (overdue COD remittances, gateway fee overcharges, unrefunded cancellations, mislinked order IDs) while harmless timing lags (money within contractual settlement SLA) trigger panic or manual chasing. Conversely, banks such as VPBank see only lump-sum credits on statements without order context, making merchant reconciliation support manual, costly, and slow."
    )
    add_para(
        doc,
        "RevAssure AI solves this through a neuro-symbolic architecture: a 100% deterministic financial rules engine computes contractual entitlements and payout dates under Appendix A, while an AI forensic layer (Gemini with strict PDPL privacy masking) explains variances in plain language, fuzzy-matches ambiguous transfers, ranks customer-money risks first, drafts evidence-backed remediations, and recommends optimal collection rails including honest comparisons against VPBank Merchant Services — never executing fund movements or accounting entries without explicit human approval."
    )

    add_h2(doc, "1.1 Direct Alignment to Case Study Challenge Questions")
    add_styled_table(
        doc,
        headers=["Case Study Question (Page 1)", "How RevAssure AI Answers It", "Primary System Capability & Demo Proof"],
        rows=[
            ["1. How much should the merchant receive for each order, and when?", "Applies effective-dated contract terms (bps, fixed fees, commissions, simulated withholding), integer VND rounding, card rail inference, holiday/cutoff calendar, and SLA.", "Forecast Engine (FR-FRC-01..04); verified 50/50 on practice_t2_payouts.csv; e.g., ORD-00047 net 418,460 VND due 2026-09-14."],
            ["2. Which orders have a difference, and is it a delay, a loss, an excess, or a bookkeeping issue?", "Compares expected vs. payment, settlement, bank statement, cash drawer, and GL/AR; separates IN_TRANSIT (delay) from at_risk/realized (loss), excess (customer money), allocation, and accounting-only.", "Evaluate Engine (FR-EVL-01..05); e.g., ORD-02186 = IN_TRANSIT (delay, 0 exposure); ORD-00373 = DUPLICATE_CAPTURE (-922,807 VND excess)."],
            ["3. What caused it, who should fix it, and how much money is at stake?", "Assigns one of 22 standardized root_cause_code values, sizes signed open_exposure_vnd (+ short / - excess / 0 book-only) with record-level audit citations, and routes to default_owner.", "Root-Cause Classifier & Forensic AI (FR-EVL-03, FR-GOV-06); e.g., ORD-00047 = COD_NOT_REMITTED, carrier_ops, +418,460 VND."],
            ["4. What should be done, by whom, with what evidence and approval, and where is no action needed?", "Prioritizes Customer Money First (P0), enforces No Action / Wait for IN_TRANSIT/NONE, drafts masked claim/refund/GL proposals, and gates execution via L1 (<=1M, no book edit) or L2 Maker-Checker (>1M or any book edit).", "Recommend & Governance Gates (FR-REC-01..02, FR-GOV-01..03); e.g., ORD-02186 = Wait; ORD-00373 = L2 Maker-Checker."],
            ["5. Which collection channels serve the merchant best?", "Benchmarks effective fee %, settlement speed, exception rate, and open exposure per channel; prescribes Keep/Change/Add/Drop plus honest VPBank alternatives (MerchantQR, SoftPOS, SmartPOS, EcomPay).", "Channel Advisor & §6.3 VPBank Engine (FR-REC-03..05); applied to MCH-018, MCH-011, and household showcase MCH-015."]
        ],
        col_widths=[1.8, 2.9, 2.2],
        header_bg="008446",
        font_size=8.4
    )

    add_h2(doc, "1.2 Summary of the Four Demonstration Situations")
    add_styled_table(
        doc,
        headers=["Situation", "Order / Merchant", "Verified Findings & Rules", "Required Action & Governance"],
        rows=[
            ["1. Money at Risk (Mandatory)", "ORD-00047\nMCH-018 (Organic Góc Bếp)", "WEB COD via J&T (SHP-000003). Ordered 2026-09-02 (holiday -> base 09-03) + 7 BD SLA -> due 09-14 (grace 09-15). Delivered 09-03; pending at 12-02. Net = 436,000 - 17,540 = 418,460 VND.", "COD_NOT_REMITTED; open_exposure = +418,460 VND (pursue net after carrier fee); owner carrier_ops; L1 single named approver; buyer PII masked."],
            ["2. Customer Money (Mandatory)", "ORD-00373\nMCH-011 (Denim Dust Studio)", "WEB VNPAY (WEB00000297). Two successful captures 3 min apart (PAY-000368 & PAY-000369), both settled in STL-00203 (1,845,614 = 2 x 922,807 VND); 0 refunds; books recorded 1x.", "DUPLICATE_CAPTURE (P0 Customer Money First); open_exposure = -922,807 VND; owners payment_ops + merchant_finance; L2 Maker-Checker (modifies GL/3387 even though <1M VND)."],
            ["3. No Loss, No Chase (Mandatory)", "ORD-02186\nMCH-018 (Organic Góc Bếp)", "WEB COD via GHTK (SHP-000136). Ordered Sat 2026-11-21 18:58 (weekend + after 17:00 cutoff -> base Mon 11-23) + 7 BD = 2026-12-02; + 1 BD grace = 2026-12-03. Net = 120,990 VND.", "IN_TRANSIT (is_exception = 0, open_exposure = 0 VND). No action needed — wait & monitor until 2026-12-03; zero claim or loss entry."],
            ["4. Household Showcase (Team-Selected)", "ORD-00219 & ORD-00220\nMCH-015 (Tạp Hóa Cây Xoài — Micro HKD, VPBank)", "Conflicting IDs + no accounting staff + open ticket TKT-000150. PAY-000216 (VIETQR 178k) tagged ORD-00219 (POS00000173) in OMS, but gateway ref POS00000174 & STL-00133 (BNK-000715) pay ORD-00220.", "ORDER_MAPPING_ERROR (allocation); trust provider_order_ref; L2 Maker-Checker to re-allocate payment to ORD-00220 and reopen ORD-00219; proves value of VPBank Dynamic MerchantQR."]
        ],
        col_widths=[1.15, 1.35, 2.35, 2.05],
        header_bg="1E293B",
        font_size=8.3
    )

    # =========================================================================
    # SECTION 2: MARKET CONTEXT, TARGET SEGMENT & PROBLEM STATEMENT
    # =========================================================================
    add_h1(doc, "2. Market Context, Target Segment Focus & Problem Statement")
    add_callout(
        doc,
        "Data Integrity Rule — Strict Separation of Evidence Buckets",
        "Per Part C Assessment Criteria (30% Business Analysis weight), Section 2.1 cites strictly credible, dated external market research. Section 2.2 reports strictly observations from the synthetic hackathon dataset (which is NOT market evidence). Section 6.4 labels all illustrative product/financial assumptions.",
        border_hex="B45309", bg_hex="FFFBEB"
    )

    add_h2(doc, "2.1 Credible, Dated Market Research (External Sources)")
    add_styled_table(
        doc,
        headers=["Domain", "Verified Market Fact & Quantitative Metric", "Primary Source & Date"],
        rows=[
            ["Household Business Scale", "~5.0–5.2 million household businesses (hộ kinh doanh) operate in Vietnam, contributing ~30% of GDP and generating 8.5M+ recorded jobs — outnumbering ~1.0–1.2M formal enterprises by roughly 4–5x, yet mostly operating without formal accounting staff.", "Ministry of Finance (MoF) / GSO / Resolution 68-NQ/TW (2024–2026)"],
            ["Cashless & VietQR Surge", "Cashless payment value reached ~28x Vietnam's GDP by end-2025; non-cash volume grew >42% YoY; individual payment accounts exceeded 232 million (~89% of population aged 15+). QR payment value spiked +124.1% YoY and volume +51% YoY in 2025 via NAPAS VietQR.", "State Bank of Vietnam (SBV) & NAPAS Annual Reports (2025–2026)"],
            ["Omnichannel E-Commerce & COD Risk", "Vietnam online retail reached USD 25B+ in 2024 and USD 26–28B projected in 2025 (+25.5% YoY; 9–10% of retail). Top 4 platforms hit VND 429.7T GMV in 2025 (+34.75% YoY; Shopee 56.04%, TikTok Shop 41.31%), while active shops fell 7.4% (~601,800) amid rising fees. COD still accounts for ~67% of e-commerce order volume (wallets ~18%, cards ~11%, transfers ~3%).", "MoIT / VECOM / Metric.vn (2025); PCMI Vietnam E-Commerce Payments (2024–2025)"],
            ["Personal Data Protection", "Law on Personal Data Protection (Law No. 91/2025/QH15) & Decree No. 356/2025/ND-CP took effect 1 January 2026 (replacing Decree 13/2023/ND-CP), mandating strict masking, minimization, and consent for buyer PII processed by third parties or AI models.", "National Assembly of Vietnam / Government Decree 356/2025/ND-CP (Effective 2026-01-01)"],
            ["Payment Dispute Deadlines", "Payment service providers must resolve complaints within max 30 working days and reimburse non-customer-fault losses within max 5 working days, with >= 60 days customer inquiry window.", "SBV Circular No. 15/2024/TT-NHNN & Circular No. 18/2024/TT-NHNN (2024)"],
            ["Household Tax & E-Invoice Shift", "B2C household businesses at/above VND 1 billion/year revenue must issue cash-register-connected e-invoices; Decree 141/2026/ND-CP aligned the VAT/PIT exemption threshold to VND 1B/year — making accurate bank-to-sales revenue records urgent.", "Decree No. 70/2025/ND-CP & Decree No. 141/2026/ND-CP (2025–2026)"],
            ["VPBank Merchant Ecosystem", "Publicly offers MerchantQR (VietQR + Visa/MC/UnionPay + cross-border QR), SoftPOS (Tap to Phone / NEO Accept on Android NFC), POS/SmartPOS, EcomPay Gateway, and NEOBiz (with native Maker-Checker).", "VPBank Official Snapshot (docs/vpbank-merchant-services-snapshot.md, read 2026-12-07) & VPBank disclosures"]
        ],
        col_widths=[1.3, 3.6, 2.0],
        header_bg="1E293B",
        font_size=8.2
    )

    add_h2(doc, "2.2 Sandbox Dataset Observations (Synthetic — Not Market Evidence)")
    add_para(
        doc,
        "The provided synthetic sandbox (40 merchants, 2,400 orders, 36,705 total public rows from 2026-09-01 to 2026-12-02; total GMV VND 1,572,463,000) deliberately over-samples exceptions to stress-test reconciliation logic. Exception frequencies observed here must NOT be extrapolated as production market probabilities:"
    )
    add_bullet(doc, "16 merchants (40%) are Household Businesses (12 micro, 4 small; 100% vat_registered = 0) generating 965 orders (536 POS, 346 Marketplace, 83 Web; VND 521,227,000 GMV). Only 2 of 16 currently bank with VPBank (MCH-015, MCH-005); 14 bank with competitors (Techcombank, VietinBank, Vietcombank, MSB, BIDV, TPBank, Sacombank, ACB).", bold_prefix="Household Segment Composition: ")
    add_bullet(doc, "24 merchants (60%) are Companies (17 small, 7 medium) generating 1,435 orders (635 POS, 433 Web, 367 Marketplace; VND 1,051,236,000 GMV), including mandatory demo merchants MCH-018 (59 orders, VND 13.51M GMV, TPBank) and MCH-011 (59 orders, VND 57.44M GMV, Vietcombank).", bold_prefix="Company Segment Composition: ")
    add_bullet(doc, "465 contract rows include MoMo's mid-period tariff step-up (110 bps through 2026-10-14 -> 150 bps from 2026-10-15) and simulated 150 bps marketplace withholding_bps for household sellers (explicitly a sandbox contract term, not statutory tax). Bank statements contain 160 interest credits (VND 12.75M), 120 account fee debits (-VND 2.67M), 4 owner capital top-ups (VND 320M including household MCH-036 and company MCH-018), 15 chargeback debits (-VND 4.72M), and 25 direct transfers (VND 9.60M). Settlement lines include 24 unlinked period adjustments (-VND 13.60M).", bold_prefix="Structural Reconciliation Noise: ")

    add_h2(doc, "2.3 Target Segment Selection & Justification")
    add_para(
        doc,
        "We focus product positioning and UX simplicity on Vietnamese Household Businesses (Hộ kinh doanh) operating omnichannel without dedicated accounting staff, while engineering the RevAssure AI engine to run end-to-end across all 40 merchants (both Household and Company segments, including MCH-018 and MCH-011). Four strategic drivers justify this focus:"
    )
    add_bullet(doc, "5M+ household businesses drive ~30% of GDP yet lack ERP or accounting teams; owners spend ~6 hours/week manually checking bank SMS against POS/marketplace payouts.", bold_prefix="1. Massive Underserved White Space: ")
    add_bullet(doc, "Decree 70/2025/ND-CP and Decree 141/2026/ND-CP compel growing B2C household shops (>= VND 1B/year) to formalize POS/digital revenue records.", bold_prefix="2. 2026 Regulatory Catalyst: ")
    add_bullet(doc, "Household shops suffer disproportionately from unlabelled transfers (TRANSFER_UNMATCHED), POS/QR mapping errors (ORD-00219/00220), and marketplace withholding omissions (WITHHOLDING_NOT_ACCRUED) — problems directly solved by VPBank MerchantQR (zero-fee dynamic QR) and SoftPOS (zero hardware CapEx).", bold_prefix="3. Direct Product-Market Fit with VPBank: ")
    add_bullet(doc, "Only 12.5% (2/16) of sandbox household merchants bank with VPBank; offering automated revenue assurance inside NEOBiz creates a high-conversion wedge to capture primary CASA accounts and consent-gated micro-lending.", bold_prefix="4. High-ROI Banking Acquisition Wedge: ")

    add_h2(doc, "2.4 Problem Statement & Cost of Inaction")
    add_styled_table(
        doc,
        headers=["Problem ID", "Core Pain Point", "Business & Banking Impact"],
        rows=[
            ["PROB-01", "Opaque contractual entitlements & mid-period fee changes", "Merchants cannot verify net payouts after dynamic bps, fixed fees, commissions, card rails, and contract updates (e.g., MoMo 110->150 bps)."],
            ["PROB-02", "Confusion of money-in-transit with actual revenue loss", "Weekend/holiday/cutoff shifts cause owners to chase normal SLA payouts (ORD-02186) while missing truly overdue COD or provider holds (ORD-00047)."],
            ["PROB-03", "Unprioritized consumer-money liabilities & weak governance", "Double captures (ORD-00373) and unrefunded cancellations (ORD-01801) expose merchants and acquiring banks to SBV Circular 15/18 complaints and chargebacks."],
            ["PROB-04", "Manual, fragmented forensics across 7+ data sources", "Conflicting IDs (ORD-00219/220), whitespace typos, unlabelled transfers (ORD-00242), and owner top-ups waste ~6 hrs/week and distort tax/credit records."],
            ["PROB-05", "Bank RM blind spots & suboptimal merchant payment mixes", "VPBank RMs lack order-level visibility to diagnose leakage quickly, justify channel upgrades (MerchantQR/SoftPOS), or underwrite cash-flow credit safely."]
        ],
        col_widths=[0.95, 2.35, 3.6],
        header_bg="1E293B",
        font_size=8.4
    )

    # =========================================================================
    # SECTION 3: STAKEHOLDERS, PERSONAS & OPERATING MODEL
    # =========================================================================
    add_h1(doc, "3. Stakeholders, Personas & Operating Model")
    add_para(
        doc,
        "RevAssure AI serves five stakeholder personas (Case Study §3) and routes proposed exceptions to six operational accountability teams defined in FOR_TEAMS.md and reference/root_causes.csv."
    )
    add_styled_table(
        doc,
        headers=["Stakeholder / Team", "Primary Role in RevAssure AI", "Approval & Guardrail Responsibility"],
        rows=[
            ["Household Business Owner (ACT-01)", "Reviews plain-language alerts, confirms L1 actions, acts as Maker or Checker in simplified HKD dual-control, grants financing consent.", "Cannot self-approve L2 (>1M VND or book change); requires designated 2nd named approver (co-owner, external bookkeeper, or RM reviewer)."],
            ["SME Owner & Accountant (ACT-02, ACT-03)", "Oversees multi-channel KPIs, prepares/verifies GL/AR corrections (merchant_finance, bank_recon), submits masked claims.", "Maker-Checker separation enforced by user ID; GL/AR edits always trigger L2 dual approval."],
            ["VPBank Merchant-Services & RM (ACT-04)", "Handles card acquiring disputes (payment_ops for bank rail), monitors AML top-up flags, advises VPBank upgrades, reviews consented revenue.", "Zero access to unconsented financing metrics; never sees another merchant's tenant data."],
            ["Operational Owner Teams (6)", "carrier_ops (COD), payment_ops (gateways/cards), marketplace_ops (penalties), merchant_finance (books/refunds), bank_recon (transfers), store_ops (cash drawer).", "Every exception row binds explicitly to one accountable team."],
            ["Providers, Platforms & Carriers (ACT-05)", "External recipients of masked, evidenced claim dossiers (J&T, GHTK, GHN, VNPAY, MoMo, OnePay, Shopee, TikTok).", "Non-users; receive zero unmasked buyer PII per Law No. 91/2025/QH15."]
        ],
        col_widths=[1.75, 2.75, 2.4],
        header_bg="1E293B",
        font_size=8.3
    )

    # =========================================================================
    # SECTION 4: AS-IS & TO-BE BUSINESS PROCESSES
    # =========================================================================
    add_h1(doc, "4. As-Is & To-Be Business Processes (Deliverable 3 Integration)")
    add_para(
        doc,
        "The As-Is workflow across Stages 1–8 (Appendix C) traps household owners in manual weekly spreadsheets (~6 hours/week), late variance discovery, and unrecovered COD/provider leakage. RevAssure AI's To-Be process automates Stages 3–7 via a strict neuro-symbolic split: Deterministic Rules handle all arithmetic and joins, AI handles forensic explanation, fuzzy matching, and drafting, and Humans retain 100% authority over approvals and consent."
    )

    add_image_with_caption(
        doc, AS_IS_IMG, 6.85,
        "Figure 4.1: As-Is Business Flow — Manual Omnichannel Reconciliation & Pain Points (Deliverable 3)."
    )
    add_image_with_caption(
        doc, TO_BE_IMG, 6.85,
        "Figure 4.2: To-Be Business Flow — RevAssure AI Neuro-Symbolic Workflow with No-Action Gate & L1/L2 Maker-Checker (Deliverable 3)."
    )

    add_h2(doc, "4.1 Stage-by-Stage Process Transformation (Stages 1–8)")
    add_styled_table(
        doc,
        headers=["Stage", "As-Is Bottleneck", "To-Be Process (RevAssure AI)", "Execution Owner (Rules / AI / Human)"],
        rows=[
            ["1–2. Sell, Collect & Daily Close", "Fragmented POS/Web/Marketplace refs; cash drawer shorts; personal/top-up cash mixed in one account.", "Read-only ingestion, cash_drawer_daily variance attribution, non-sales/AML separation; recommends Dynamic MerchantQR / SoftPOS.", "Deterministic Engine + Human Channel Adoption"],
            ["3. Reconcile", "Manual Excel VLOOKUP; whitespace & wrong order_id break joins; outdated fee rates.", "5-step deterministic matcher (.strip(), provider_order_ref priority, E2E bank link) + effective-dated contracts.", "Deterministic Engine + AI Fuzzy Transfer Match"],
            ["4. Detect Differences", "IN_TRANSIT confused with loss; silent MoMo fee hike (110->150 bps) & withholding missed.", "IN_TRANSIT No-Action Gate (is_exception=0); 22-code classifier; signed open_exposure_vnd.", "Deterministic Classifier + AI Plain-Language Gate"],
            ["5. Find the Cause", "Manual Zalo/phone calls to bank, carrier, and marketplace without unified evidence.", "Instant cross-table forensic trace linking OMS, payment, settlement, bank, GL/AR, and ops_tickets.", "AI Forensic Explainer (grounded citations)"],
            ["6. Remediate", "Unclear owner; delayed customer refunds; risk of unauthorized GL or payout changes.", "P0 Customer-Money-First ranking; AI drafts masked claim/refund/GL proposals; L1 / L2 Maker-Checker gates.", "AI Proposes -> Human Approves (L1 / L2)"],
            ["7. Track & Close", "Cases dropped; SBV Circular 15/18 & card-scheme deadlines missed.", "Ageing buckets, SLA countdowns, ticket-to-cash verification, and immutable audit trail.", "System Tracking + Human Closure Sign-Off"],
            ["8. Report & Tax (Roadmap)", "Books diverge from cash; unverified revenue blocks affordable bank financing.", "Clean ledger for Decree 70/141 e-invoicing + explicit Merchant Consent Gate for VPBank credit.", "Merchant Consent Gate (MVP) -> Credit (Roadmap)"]
        ],
        col_widths=[1.05, 1.85, 2.45, 1.55],
        header_bg="008446",
        font_size=8.2
    )

    # =========================================================================
    # SECTION 5: BUSINESS REQUIREMENTS, PRIORITIZATION & TRACEABILITY
    # =========================================================================
    add_h1(doc, "5. Business Requirements, Prioritization & Traceability Matrix")
    add_h2(doc, "5.1 Functional Requirements (FR)")
    fr_rows = [
        ["FR-ANL-01", "Portfolio & Channel Analytics", "Compute per-merchant & per-channel match rate, gross/net volume, deductions, effective fee %, avg settlement speed (BD), unresolved count, open exposure, and ageing buckets (0-7d, 8-30d, >30d).", "Must"],
        ["FR-ANL-02", "Household vs. Company Filtering", "Support segment views (household micro/small vs. company small/medium) while strictly isolating active merchant tenant data in merchant workspaces.", "Must"],
        ["FR-ANL-03", "Channel Fee & Speed Benchmarking", "Compare each active provider/rail on effective bps, SLA adherence, and exception exposure to drive Channel Recommendations.", "Must"],
        ["FR-ANL-04", "Non-Sales & AML Signal Separation", "Separate bank interest (TRA LAI), account fees (PHI DV), owner top-ups (BO SUNG VON — AML flag), and unlinked period settlement adjustments from sales revenue.", "Must"],
        ["FR-FRC-01", "Effective-Dated Contract Lookup", "Resolve contract terms by (merchant_id, provider_code, method_code) effective on transaction date (handling MoMo 110->150 bps shift on 2026-10-15).", "Must"],
        ["FR-FRC-02", "Appendix A Contractual Net Math", "Compute seller_basis, integer-rounded processing fee ((cust_pay*(pct+pay_fee)+5000)//10000 + fixed), commission, withholding, and contractual_net_vnd.", "Must"],
        ["FR-FRC-03", "Card Rail Inference", "Select CARD_DOM (176 bps) vs. CARD_INT (275 bps) when fee matches charged fee; fallback to CARD_DOM with rail_assumed flag if unmatched.", "Must"],
        ["FR-FRC-04", "Calendar, Cutoff & Expected Payout Date", "Apply Mon-Fri business days excluding 2026-09-02 holiday, cutoff_hour rollover, and sla_business_days (7 BD COD from order_time; null if no capture/COD collect).", "Must"],
        ["FR-EVL-01", "5-Step Deterministic Evidence Join", "Join settlements->bank via E2E ID; lines->payments via provider_txn_id; lines->orders via stripped channel_order_ref; trust provider_order_ref over payments.order_id.", "Must"],
        ["FR-EVL-02", "Conflicting ID & Misallocation Detection", "Detect ORDER_MAPPING_ERROR when OMS order_id diverges from gateway/settlement ref and reconcile both paired orders (e.g., ORD-00219/00220).", "Must"],
        ["FR-EVL-03", "22-Code Root-Cause & Exposure Sizing", "Classify every order into reference/root_causes.csv (22 codes), compute signed open_exposure_vnd (+ short / - excess / 0 book-only), and assign default_owner.", "Must"],
        ["FR-EVL-04", "No-Action / IN_TRANSIT Gate", "Mark orders within expected_payout_date + 1 BD grace as IN_TRANSIT (is_exception=0, exposure=0) and block claim/write-off actions.", "Must"],
        ["FR-EVL-05", "Cash Drawer & Ops Ticket Reconciliation", "Attribute negative cash_drawer_daily variance to largest daily cash order; verify ops_tickets against settlement/bank cash flows (never treat tickets as ground truth).", "Should"],
        ["FR-EVL-06", "AI Fuzzy Transfer & Forensic Synthesis", "Use AI + scoring to match unreferenced bank transfers (TRANSFER_UNMATCHED) and generate plain-language Vietnamese/English explanations citing exact IDs.", "Must"],
        ["FR-REC-01", "Customer-Money-First Prioritization", "Sort queue P0 (DUPLICATE_CAPTURE, CANCEL_NOT_REFUNDED) -> P1 (COD/Hold/Overcharge/Chargeback) -> P2 (Allocation/Transfer) -> P3 (Bookkeeping-Only).", "Must"],
        ["FR-REC-02", "Action Proposal Drafting (No Execution)", "Generate proportionate action proposals (masked claim email/pack, refund request, GL journal debit/credit) without executing external APIs or ledger posts.", "Must"],
        ["FR-REC-03", "Merchant Channel Recommendation", "Output Keep / Change Provider / Add / Drop channel recommendations supported by merchant-specific fee, speed, and risk metrics.", "Must"],
        ["FR-REC-04", "Mandatory VPBank Alternative (§6.3)", "Attach closest VPBank service (MerchantQR, SoftPOS, SmartPOS, EcomPay) whenever top/retained setup is non-VPBank, explaining comparison & upgrade criteria.", "Must"],
        ["FR-REC-05", "VPBank Tariff Integrity Guardrail", "Never reuse sandbox contract fees for VPBank; label all illustrative benchmarks explicitly or cite dated external sources.", "Must"],
        ["FR-GOV-01", "Zero Autonomous Financial/Book Execution", "Hard-block any unapproved refund, chargeback response, write-off, claim dispatch, or GL posting in backend API.", "Must"],
        ["FR-GOV-02", "L1 / L2 Maker-Checker Approval Routing", "Require 1 named approver for <=1M VND non-book claims; enforce 2 distinct named approvers (Maker + Checker) for >1M VND OR any change to the books.", "Must"],
        ["FR-GOV-03", "Immutable Audit Trail", "Persist append-only audit log linking every finding and decision to source record IDs, contract ID, AI rationale hash, and Maker/Checker timestamps.", "Must"],
        ["FR-GOV-04", "PDPL PII Masking & Tenant Isolation", "Mask buyer names, phones, and addresses before LLM calls, logs, and exports (Law 91/2025/QH15); block cross-merchant data retrieval.", "Must"],
        ["FR-GOV-05", "Explicit Merchant Consent Gate", "Require timestamped opt-in consent_id before verified revenue metrics are accessible to VPBank financing or credit-scoring endpoints.", "Must"],
        ["FR-GOV-06", "Grounded AI Copilot Q&A", "Answer merchant-scoped questions using verified engine outputs, citing record IDs and refusing ungrounded speculation or cross-tenant queries.", "Should"]
    ]
    add_styled_table(doc, headers=["Req ID", "Requirement Title", "Specification", "MoSCoW"],
                     rows=fr_rows, col_widths=[0.85, 1.65, 3.85, 0.55], header_bg="1E293B", font_size=8.0)

    add_h2(doc, "5.2 Non-Functional Requirements (NFR)")
    nfr_rows = [
        ["NFR-01", "Deterministic Math Accuracy", "100% match (50/50) on practice_t2_payouts.csv contractual_net_vnd and expected_payout_date; zero floating-point rounding drift."],
        ["NFR-02", "AI Reliability & Grounding", "Structured JSON outputs validated against schema; AI never alters numeric VND fields computed by rules engine; zero fabricated VPBank tariffs."],
        ["NFR-03", "Privacy & PDPL Compliance", "100% buyer PII redacted in LLM payloads, server logs, exports, and demo video per Law No. 91/2025/QH15 & Decree 356/2025/ND-CP."],
        ["NFR-04", "Regulatory SLA Visibility", "Flag payment disputes approaching 30-working-day resolution / 60-day inquiry windows (SBV Circular 15/2024 & 18/2024) and carrier COD grace breaches."],
        ["NFR-05", "Multi-Tenant Security", "Strict merchant_id filtering on all SQLite queries, API endpoints, and Copilot context retrieval."],
        ["NFR-06", "Performance & Responsiveness", "Full 2,400-order batch reconciliation <= 5 seconds in Python FastAPI; single-order explanation <= 3 seconds."],
        ["NFR-07", "Offline / Demo Resilience", "Graceful fallback to deterministic template explanations when Gemini API key is absent or rate-limited during live Hackathon judging."]
    ]
    add_styled_table(doc, headers=["NFR ID", "Quality Attribute", "Target & Verification Standard"],
                     rows=nfr_rows, col_widths=[0.85, 1.75, 4.3], header_bg="008446", font_size=8.2)

    add_h2(doc, "5.3 End-to-End Traceability Matrix (Problem -> FR -> UC/US -> MVP Component)")
    trace_rows = [
        ["PROB-01 (Opaque Fees)", "FR-FRC-01..03, FR-ANL-03", "UC-02 / US-04", "FastAPI Appendix A Contract & Forecast Engine"],
        ["PROB-02 (Transit vs Loss)", "FR-FRC-04, FR-EVL-04", "UC-04 / US-05, US-06", "Calendar/SLA Engine + Next.js No-Action Wait Badge"],
        ["PROB-03 (Customer Money & Risk)", "FR-REC-01..02, FR-GOV-01..02", "UC-05, UC-08 / US-07, US-11, US-12", "P0 Priority Queue + L1/L2 Maker-Checker Approval API"],
        ["PROB-04 (Manual Forensics)", "FR-ANL-04, FR-EVL-01..06, FR-GOV-06", "UC-01, UC-03, UC-06, UC-07 / US-01..03, US-08..10, US-17", "5-Step Matcher + PDPL Firewall + Gemini Forensic Explainer"],
        ["PROB-05 (Bank Blind Spot)", "FR-REC-03..05, FR-GOV-05", "UC-09, UC-10 / US-14, US-15, US-16", "Channel Advisor + §6.3 VPBank Panel + Consent Gate"]
    ]
    add_styled_table(doc, headers=["Problem ID", "BRD Requirements", "Use Cases / User Stories", "Planned MVP Component (FastAPI / Next.js / Gemini)"],
                     rows=trace_rows, col_widths=[1.4, 1.75, 1.75, 2.0], header_bg="1E293B", font_size=8.2)

    # =========================================================================
    # SECTION 6: BUSINESS RULES, METHODOLOGY, TOLERANCES & PARAMETERS
    # =========================================================================
    add_h1(doc, "6. Business Rules, Methodology, Tolerances & Parameters")
    add_h2(doc, "6.1 Binding Contract & Payout Rules (Appendix A)")
    add_bullet(doc, "Cut-off timestamp: 2026-12-02 23:59:59 +07:00 (Asia/Ho_Chi_Minh). Business days: Monday–Friday excluding 2026-09-02.", bold_prefix="Sandbox Calendar: ")
    add_bullet(doc, "seller_basis_vnd = gmv_vnd - discount_merchant_vnd; customer_payable_vnd = seller_basis_vnd - discount_platform_vnd + shipping_customer_vnd.", bold_prefix="Order Basis: ")
    add_bullet(doc, "Percentage fees round to nearest integer VND via (amount * bps + 5000) // 10000. Processing fee applies (percent_bps + payment_fee_bps) to customer_payable_vnd plus fixed_fee_vnd. Commission and withholding apply to seller_basis_vnd.", bold_prefix="Integer Fee Math: ")
    add_bullet(doc, "contractual_net_vnd = seller_basis_vnd + discount_platform_vnd + shipping_customer_vnd - processing_fee - commission - withholding - shipping_merchant_vnd.", bold_prefix="Contractual Net: ")
    add_bullet(doc, "Start from transaction time (or order_time for COD); if non-business day or hour >= cutoff_hour, roll to next business day; add sla_business_days (7 BD for COD). Overdue iff cut-off date > expected_payout_date + 1 BD grace. COD claims pursue net after carrier fee.", bold_prefix="Expected Payout & Grace: ")

    add_h2(doc, "6.2 Evidence-First Investigation Method (Anti-Shortcut Standard)")
    add_para(
        doc,
        "Consistent with Part C Assessment Criteria, RevAssure AI strictly forbids rules keyed to text description wording, row order, or synthetic order IDs. All 2,400 orders are evaluated through a deterministic 5-step evidence chain: (1) settlements.bank_reference = bank_statement.end_to_end_id; (2) settlement_lines.provider_txn_id = payments.provider_txn_id; (3) settlement_lines.channel_order_ref = sales_orders.channel_order_ref.strip(); (4) payments.provider_order_ref overrides conflicting payments.order_id; (5) daily cash_drawer_daily shortages (included in MVP, not excluded, to protect HKD cashiers/owners) map deterministically to the largest cash order of that merchant-day. Period-level adjustment lines and non-sales bank entries (interest, bank fees, owner top-ups) are separated before order scoring."
    )

    add_h2(doc, "6.3 Complete 22-Code Root-Cause Taxonomy & Priority Tiers")
    rc_rows = [
        ["DUPLICATE_CAPTURE", "P0", "excess", "payment_ops", "1", "Customer charged/settled twice on one order; refund + CR 3387 (L2)."],
        ["CANCEL_NOT_REFUNDED", "P0", "excess", "merchant_finance", "1", "Cancelled order with successful capture and zero refund; refund + GL reversal (L2)."],
        ["CHARGEBACK", "P1", "realized", "payment_ops", "1", "Settled payout later debited for card dispute + fee; submit evidence within scheme deadline."],
        ["COD_NOT_REMITTED", "P1", "at_risk", "carrier_ops", "1", "Delivered COD unremitted past SLA + 1 BD grace; pursue net after carrier fee."],
        ["SETTLEMENT_LATE", "P1", "at_risk", "payment_ops", "1", "Gateway capture unpaid past SLA + grace without hold; trace with provider."],
        ["PROVIDER_HOLD", "P1", "at_risk", "payment_ops", "1", "Gateway holding funds past grace; submit KYC/delivery docs to release."],
        ["FEE_OVERCHARGE", "P1", "at_risk", "payment_ops", "1", "Actual settled fee exceeds effective contract bps/fixed; claim excess difference."],
        ["SHIPPING_OMITTED", "P1", "at_risk", "payment_ops", "1", "Customer paid shipping in payment log, omitted from settlement payout."],
        ["PAYOUT_NETTING", "P1", "at_risk", "marketplace_ops", "1", "Penalty deducted on order despite on-time delivery vs. promise_deliver_by."],
        ["FALSE_PAYMENT_SUCCESS", "P1", "at_risk", "payment_ops", "1", "OMS/GL marked paid, zero gateway success or bank credit; reopen AR/recover."],
        ["PARTIAL_PAYMENT", "P1", "at_risk", "merchant_finance", "1", "Delivered order partially paid; collect balance or approve discount adjustment."],
        ["CASH_DRAWER_SHORT", "P1", "realized", "store_ops", "1", "Daily cash count < POS expected cash; assign to largest cash order of day for audit."],
        ["ORDER_MAPPING_ERROR", "P2", "allocation", "payment_ops", "1", "OMS order_id conflicts with provider_order_ref; re-link & adjust paired AR (L2)."],
        ["TRANSFER_UNMATCHED", "P2", "unapplied", "bank_recon", "1", "Bank transfer credited without order ref; match by amount/date/payer; clear AR."],
        ["REFUND_NOT_SYNCED", "P3", "accounting", "merchant_finance", "1", "Provider refunded & deducted payout, but OMS/GL still show sale; reverse revenue/VAT."],
        ["FEE_NOT_ACCRUED", "P3", "accounting", "merchant_finance", "1", "Settlement fee matches contract & net arrived, but GL 642 omitted; post accrual (L2)."],
        ["STALE_FEE_SCHEDULE", "P3", "accounting", "merchant_finance", "1", "Internal books used old pre-10/15 MoMo 110 bps vs. valid 150 bps; accrue diff (L2)."],
        ["PLATFORM_SUBSIDY_MISSING", "P3", "accounting", "merchant_finance", "1", "Payout includes platform subsidy omitted in GL 511/3387; book subsidy (L2)."],
        ["COMMISSION_NOT_ACCRUED", "P3", "accounting", "merchant_finance", "1", "Marketplace commission deducted accurately, omitted in GL 6422; accrue (L2)."],
        ["WITHHOLDING_NOT_ACCRUED", "P3", "accounting", "merchant_finance", "1", "Household simulated 150 bps withholding deducted accurately, omitted in GL 811; accrue (L2)."],
        ["IN_TRANSIT", "None", "in_transit", "—", "0", "Unpaid capture/COD still within expected_payout_date + 1 BD grace. NO ACTION, WAIT."],
        ["NONE", "None", "none", "—", "0", "Contractual net, settlement, bank credit, and GL/AR fully reconciled. NO ACTION."]
    ]
    add_styled_table(doc, headers=["root_cause_code", "Tier", "Loss Stage", "Default Owner", "Exc", "Operational Rule & Action Summary"],
                     rows=rc_rows, col_widths=[1.45, 0.45, 0.75, 1.05, 0.35, 2.85], header_bg="1E293B", font_size=7.8)

    add_h2(doc, "6.4 Business Rules, Tolerances, Thresholds & Appendix B Parameters")
    param_rows = [
        ["Contract Rounding Tolerance", "0 VND (strict integer match) after Appendix A formula; +/- 1 VND diagnostic flag only", "Sandbox uses exact integer rounding (amt*bps+5000)//10000; strict 0 VND prevents hiding small recurring overcharges.", "Appendix A & docs/reconciliation-rules.md (Binding)"],
        ["Grace Period After Expected Payout", "1 business day (grace_business_days = 1)", "Prevents false alarms from normal interbank clearing lag.", "Appendix A & reference/sla_policies.csv (Binding)"],
        ["L1 vs. L2 Maker-Checker Threshold", "L1: <= 1,000,000 VND AND no book/GL change. L2 (2 named approvers): > 1,000,000 VND OR any change to books/GL/write-off.", "Mandatory sandbox control (§6.4) protecting high-value cash and accounting integrity (e.g., ORD-00373 requires L2).", "Case Study §6.4 & Page 11 (Binding)"],
        ["COD Counterparty Early Warning", "Pre-overdue alert at T+5 BD (2 BD before SLA) for pending COD", "Carriers are not licensed payment intermediaries (Page 10); early flagging mitigates carrier default risk.", "Operational Design Assumption (Page 10 note)"],
        ["Transfer Fuzzy Match Window", "Exact amount (0 VND diff), booking_date within [order_date, +3 BD], Jaro-Winkler/token name >= 0.75", "Balances high recall on unreferenced HKD bank transfers (ORD-00242) with low false-positive risk; always requires human check.", "Design Assumption (Method §5.2)"],
        ["Payment Dispute & Chargeback SLA", "Customer inquiry >= 60 days; resolution <= 30 working days; reimbursement <= 5 working days", "Aligns agent countdown alerts with Vietnamese non-cash payment regulations.", "SBV Circular 15/2024 & 18/2024/TT-NHNN"],
        ["VPBank Channel Comparison Basis", "No published VPBank fees/SLAs in package -> tag benchmarks [ILLUSTRATIVE ASSUMPTION — NOT VPBANK PUBLISHED TARIFF]", "Complies strictly with §6.3: never reuse sandbox fees for VPBank; keep ranking honest.", "Case Study §6.3 & VPBank Snapshot (07/12/2026)"],
        ["Financial Model Horizon & Discount", "Horizon: 3 years post go-live; Discount rate: 12% per year", "Standard project valuation baseline for Slides Section 8.2.", "Appendix B Default"],
        ["FTE & Reconciliation Time Baseline", "1,760 productive hrs/FTE/year; Baseline reconciliation: ~6 hrs/merchant/week", "Quantifies labor hours saved for household owners & accountants in ROI model.", "Appendix B Default"],
        ["Target Base Adoption Curve", "Year 1: 20%, Year 2: 50%, Year 3: 80% of target merchant base", "Feeds Low / Base / High ROI scenarios in Project Overview deck.", "Appendix B Default"]
    ]
    add_styled_table(doc, headers=["Parameter / Threshold", "Configured Value", "Business Rationale", "Source / Assumption Tag"],
                     rows=param_rows, col_widths=[1.45, 1.85, 2.1, 1.5], header_bg="008446", font_size=8.0)

    add_h2(doc, "6.5 Meaningful AI Architecture & Guardrails")
    add_bullet(doc, "LLMs never perform arithmetic, date math, or contract lookups. Deterministic Python computes all VND values and joins; Gemini receives structured, masked JSON evidence to synthesize plain-language HKD explanations, fuzzy-match transfers, triage ops_tickets, and draft claim/channel narratives.", bold_prefix="Neuro-Symbolic Separation: ")
    add_bullet(doc, "Before any prompt leaves the backend, buyer customer_name, payer_name, phones, and addresses are replaced with tokens; JSON schema validation rejects hallucinated order IDs or mismatched VND totals; when evidence is missing, the Copilot explicitly states uncertainty rather than guessing.", bold_prefix="Hallucination & Privacy Controls: ")

    # =========================================================================
    # SECTION 7: MVP SCOPE, EXCLUSIONS, ASSUMPTIONS & RISK REGISTER
    # =========================================================================
    add_h1(doc, "7. MVP Scope, Exclusions, Assumptions & Risk Register")
    add_h2(doc, "7.1 MVP Scope vs. Phase 2 Roadmap")
    add_styled_table(
        doc,
        headers=["Area", "In-Scope for Round 2 MVP (Stages 3–7)", "Out-of-Scope / Phase 2 Roadmap (Stage 8+)"],
        rows=[
            ["Data & Integrations", "Full 40-merchant / 2,400-order SQLite & CSV ingestion; simulated provider, carrier, marketplace, and bank feeds.", "Live production APIs (KiotViet, Sapo, Shopee/TikTok Open API, real-time VPBank NEOBiz webhooks)."],
            ["Reconciliation & AI", "Appendix A forecasting (50/50 practice match), 22-code classifier, P0 triage, IN_TRANSIT gate, Gemini forensic explainer & Copilot.", "Autonomous ML anomaly scoring on multi-year historical merchant cohorts."],
            ["Governance & Controls", "Propose-only agent, L1/L2 Maker-Checker, immutable audit trail, PDPL masking, tenant isolation, explicit Merchant Consent Gate.", "Live payment gateway refund execution, automated core-banking GL posting."],
            ["Banking & Credit Value", "Channel Advisory + honest §6.3 VPBank Alternative comparisons (MerchantQR, SoftPOS, SmartPOS, EcomPay).", "Live disbursement of cash-flow loans, marketplace payout advances, or overdrafts using consented verified revenue (Page 11)."]
        ],
        col_widths=[1.35, 3.05, 2.5],
        header_bg="1E293B",
        font_size=8.3
    )

    add_h2(doc, "7.2 Explicit Assumptions Register")
    assump_rows = [
        ["A-01", "Simulated Provider & Carrier Feeds", "All sandbox provider names, bps fees, and SLA terms are binding contract rules for evaluation only, not real commercial pricing."],
        ["A-02", "VPBank Illustrative Comparisons", "Because VPBank public snapshot (07/12/2026) omits tariffs/SLAs, any numeric fee/SLA delta shown in Channel Advisory is an explicit illustrative assumption."],
        ["A-03", "Household Business L2 Reviewer", "Since household merchants lack internal accountants, L2 Maker-Checker pairs the HKD Owner with a designated co-owner, external bookkeeper, or VPBank RM reviewer."],
        ["A-04", "Card Rail Fallback Assumption", "When ONEPAY fee matches neither CARD_DOM (176 bps) nor CARD_INT (275 bps), engine defaults to CARD_DOM to size exposure and flags rail_assumed = true."],
        ["A-05", "Cash Drawer Shortage Attribution", "Negative daily cash_drawer_daily variance is attributed to the day's highest customer_payable_vnd cash order (tie-break max order_id) per reconciliation-rules.md."]
    ]
    add_styled_table(doc, headers=["ID", "Assumption", "Details & Scope Impact"],
                     rows=assump_rows, col_widths=[0.6, 1.8, 4.5], header_bg="1E293B", font_size=8.2)

    add_h2(doc, "7.3 Risk & Mitigation Register")
    risk_rows = [
        ["R-01", "LLM Hallucinating VND Amounts or Dates", "High", "Deterministic Python computes all math; LLM prompts receive read-only JSON totals and post-check asserts cited numbers match engine output."],
        ["R-02", "False-Positive Chasing of IN_TRANSIT Funds", "High", "Hard IN_TRANSIT gate (is_exception=0) disables claim/write-off buttons until cut-off > expected_payout_date + 1 BD grace."],
        ["R-03", "Unauthorized Refunds or Book Edits", "Critical", "Agent has zero write/transfer tools; backend enforces L1/L2 Maker-Checker HTTP 403/409 locks and immutable audit logging."],
        ["R-04", "Buyer PII Leakage in Prompts / Logs / Video", "Critical", "PDPL Privacy Firewall strips names, phones, and addresses before LLM invocation, logger output, and third-party claim exports (Law 91/2025/QH15)."],
        ["R-05", "Cross-Merchant Data Leakage", "Critical", "Every SQL query, API endpoint, and Copilot retrieval vector requires authenticated merchant_id filter."],
        ["R-06", "Over-Stating COD Claims at Gross Amount", "Medium", "Engine enforces net-after-carrier-fee claim sizing (e.g., ORD-00047 = 418,460 VND, not 436,000 VND)."],
        ["R-07", "Gemini API Quota / Network Failure in Live Demo", "Medium", "Automatic fallback to deterministic structured explanation templates guarantees uninterrupted live demo."]
    ]
    add_styled_table(doc, headers=["ID", "Risk", "Severity", "Built-In Mitigation"],
                     rows=risk_rows, col_widths=[0.55, 1.85, 0.7, 3.8], header_bg="B91C1C", font_size=8.1)

    # =========================================================================
    # SECTION 8: SUCCESS METRICS & DUAL VALUE PROPOSITION
    # =========================================================================
    add_h1(doc, "8. Success Metrics & Expected Benefits (Merchant + VPBank)")
    kpi_rows = [
        ["Engine Accuracy", "Contractual net & payout date accuracy on practice_t2_payouts.csv", "100% (50 / 50 exact match)"],
        ["Governance Safety", "Unapproved financial/book executions or cross-tenant/PII leaks", "0 incidents (hard architectural block)"],
        ["Household Merchant Value", "Weekly reconciliation effort reduction (baseline ~6 hrs/week)", ">= 80% time reduction (< 1 hr/week)"],
        ["Customer Protection", "Resolution SLA on P0 DUPLICATE_CAPTURE & CANCEL_NOT_REFUNDED", "100% flagged Day-0; well inside SBV 30-BD cap"],
        ["Leakage Recovery", "Recovery rate on overdue COD, fee overcharges & omitted shipping", ">= 75% of actionable exposure packaged with evidence"],
        ["VPBank Merchant Services", "RM inquiry handling time & cost-to-serve per merchant ticket", ">= 60% faster diagnosis via shared audit trail"],
        ["VPBank Commercial Growth", "Adoption of MerchantQR / SoftPOS & consented CASA / credit pipeline", "Higher CASA retention, lower churn, verified credit leads"]
    ]
    add_styled_table(doc, headers=["Dimension", "KPI Metric", "Target Outcome"],
                     rows=kpi_rows, col_widths=[1.5, 3.1, 2.3], header_bg="008446", font_size=8.3)

    # =========================================================================
    # SECTION 9: USE CASES & USER STORIES SUMMARY CATALOG
    # =========================================================================
    add_h1(doc, "9. Use Cases & User Stories Summary Catalog (Cross-Reference to Deliverable 4)")
    add_para(
        doc,
        "Full step-by-step Use Case specifications (UC-01 to UC-10) and all 18 INVEST User Stories with Given/When/Then acceptance criteria (US-01 to US-18) are maintained in Deliverable 4 (H4B_Topic2_Use_Cases_and_User_Stories.docx). Table 9.1 provides the executive summary index."
    )
    uc_summary = [
        ["UC-01", "Multi-Channel Ingestion, PDPL Masking & Non-Sales/AML Separation", "FR-ANL-01, FR-ANL-04, FR-GOV-04", "US-01, US-02, US-03"],
        ["UC-02", "Contractual Net & Expected Payout Date Forecasting (Appendix A)", "FR-FRC-01..04", "US-04"],
        ["UC-03", "Multi-Source Reconciliation & 22-Code Root-Cause Classification", "FR-EVL-01..05", "US-06"],
        ["UC-04", "'No Action, Wait' — Money in Transit Verification (IN_TRANSIT: ORD-02186)", "FR-EVL-04, FR-REC-01", "US-05"],
        ["UC-05", "Customer-Money-First Handling (DUPLICATE_CAPTURE: ORD-00373; CANCEL: ORD-01801)", "FR-REC-01..02, FR-GOV-02", "US-07"],
        ["UC-06", "Overdue COD & Provider Leakage Claim Packaging (COD_NOT_REMITTED: ORD-00047)", "FR-EVL-03, FR-REC-01..02", "US-08"],
        ["UC-07", "Household Edge Cases (ORDER_MAPPING_ERROR: ORD-00219/220, Transfer, Withholding, Cash)", "FR-EVL-02,03,05", "US-09, US-10"],
        ["UC-08", "Human-in-the-Loop L1 / L2 Maker-Checker Approval & Immutable Audit Trail", "FR-GOV-01..03", "US-11, US-12, US-13"],
        ["UC-09", "Merchant Channel Optimization & Honest VPBank Alternative (§6.3)", "FR-ANL-03, FR-REC-03..05", "US-15, US-16"],
        ["UC-10", "Merchant Consent Gate for Financing & Tenant-Scoped AI Copilot Q&A", "FR-GOV-04..06", "US-14, US-17, US-18"]
    ]
    add_styled_table(doc, headers=["UC ID", "Use Case Title & Key Sandbox Anchor", "Linked BRD Req", "Linked User Stories"],
                     rows=uc_summary, col_widths=[0.65, 3.65, 1.4, 1.2], header_bg="1E293B", font_size=8.2)

    doc.save(str(OUT_PATH))
    print(f"Saved: {OUT_PATH}")


if __name__ == "__main__":
    build()
