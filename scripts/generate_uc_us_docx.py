"""Generate Deliverable 4: H4B_Topic2_Use_Cases_and_User_Stories.docx"""

from pathlib import Path
from docx_theme import (
    init_document, add_cover_page, add_h1, add_h2, add_h3,
    add_para, add_bullet, add_callout, add_styled_table
)

OUT_PATH = Path(r"C:\Users\ADMIN\.gemini\antigravity\scratch\hack4biz-revenue-assurance\deliverables\04_Use_Cases_and_User_Stories\H4B_Topic2_Use_Cases_and_User_Stories.docx")
OUT_PATH.parent.mkdir(parents=True, exist_ok=True)


def build():
    doc = init_document(
        header_text="Deliverable 4: Use Cases & User Stories | RevAssure AI",
        footer_left="Hack4Biz 2026 Season 1 — Topic 2: AI Merchant Revenue Assurance Agent"
    )

    add_cover_page(
        doc,
        doc_tag="Hack4Biz 2026 Season 1 — Round 2 Submission (Deliverable 4)",
        title="Use Cases & User Stories Specification",
        subtitle="RevAssure AI — Omnichannel Revenue Assurance Agent for Vietnamese Household Businesses & SMEs (VPBank Merchant Services)",
        meta_rows=[
            ["Document Title", "Use Cases & User Stories (UC-01 to UC-10; US-01 to US-18)"],
            ["Version & Date", "v1.0 — 2026-12-14 (Reference Sandbox Cut-Off: 2026-12-02 23:59:59 +07:00)"],
            ["Primary Segment Focus", "Vietnamese Household Businesses (Hộ kinh doanh) without dedicated accountants (full 40-merchant / 2,400-order MVP coverage)"],
            ["Architecture Alignment", "Next.js (TypeScript) + Python FastAPI Deterministic Engine (SQLite) + Gemini API (with offline/fallback)"],
            ["Companion Deliverables", "Deliverable 2: H4B_Topic2_BRD_RevAssure_AI.docx | Deliverable 3: Business Flow Diagrams"]
        ]
    )

    # Section 1: Actor Personas
    add_h1(doc, "1. System Actors & User Personas")
    add_para(doc, "Every interaction in RevAssure AI maps explicitly to the five target stakeholder groups defined in Case Study Section 3, adapted for simplified Household Business operations alongside full SME/Bank governance.")
    add_styled_table(
        doc,
        headers=["Actor ID", "Persona / Role", "Primary Context & Needs", "Representative Sandbox Entities"],
        rows=[
            ["ACT-01", "Household Business Owner (Chủ hộ kinh doanh)", "Operates store without dedicated accounting staff. Needs plain-language mismatch answers, clear No-Action vs. Chase indicators, and simple mobile-friendly approvals.", "MCH-015 (Tạp Hóa Cây Xoài), MCH-005 (Bánh Mì 1986), MCH-010, MCH-034, MCH-036"],
            ["ACT-02", "SME Merchant Owner", "Oversees multi-channel sales (POS/Web/Marketplaces). Needs portfolio match rate, open exposure by channel, L2 sign-off on >1M/book edits, and rail optimization.", "MCH-018 (Organic Góc Bếp), MCH-011 (Denim Dust Studio)"],
            ["ACT-03", "Merchant Accountant / Finance", "Reconciles GL/AR (131, 112, 642, 6422, 811, 3387), accrues fees/withholding, prepares masked claims, and acts as Maker or Checker.", "SME finance teams (merchant_finance, bank_recon)"],
            ["ACT-04", "VPBank Merchant-Services Staff & RM", "Monitors consented merchant revenue health, handles card acquiring disputes, reviews AML top-up alerts, and recommends MerchantQR / SoftPOS / SmartPOS / EcomPay.", "VPBank RM / Acquiring Ops (payment_ops)"],
            ["ACT-05", "Providers, Marketplaces & Carriers (Recipients Only)", "Non-user recipients of structured, PII-masked claim packs (COD_NOT_REMITTED, FEE_OVERCHARGE, SETTLEMENT_LATE, PAYOUT_NETTING).", "J&T, GHTK, GHN, VNPAY, MoMo, OnePay, Shopee, TikTok"]
        ],
        col_widths=[0.8, 1.5, 2.8, 1.8]
    )

    # Section 2: Use Cases
    add_h1(doc, "2. Detailed Use Case Specifications (UC-01 to UC-10)")
    add_callout(
        doc,
        "Mandatory Case Study Coverage",
        "These 10 Use Cases trace directly to BRD functional requirements (FR-*), cover all 22 root causes in reference/root_causes.csv, enforce 'No Action, Wait' on IN_TRANSIT orders (UC-04 / ORD-02186), prioritize Customer Money First (UC-05 / ORD-00373), enforce L2 Maker-Checker on >1M VND OR any book change (UC-08), and showcase Household Business edge cases (UC-07 / ORD-00219 & ORD-00220)."
    )

    use_cases = [
        ("UC-01: Multi-Channel Ingestion, PDPL Masking & Non-Sales/AML Separation",
         "Priority: Must Have | Actors: System, ACT-01/02/03 | BRD: FR-ANL-01, FR-ANL-04, FR-GOV-04, NFR-03, NFR-05",
         [
             "Trigger: Merchant opens workspace or triggers ingestion of 14 order-to-cash tables and 4 reference tables.",
             "Main Flow: (1) Enforce strict merchant_id tenant scoping. (2) PDPL Firewall masks buyer names, phones, and addresses (Law 91/2025/QH15 & Decree 356/2025/ND-CP) before prompts/logs/exports. (3) Separate bank interest (TRA LAI TIEN GUI), account fees (PHI DICH VU TAI KHOAN), and owner capital top-ups (BO SUNG VON LUU DONG) into Non-Sales/AML panel. (4) Isolate unlinked settlement_lines (line_type=adjustment) as period expenses, never allocated onto individual orders.",
             "Alt Flow: Whitespace in channel_order_ref is trimmed via .strip(); missing optional tables (e.g., COD for POS-only stores) do not block processing.",
             "Sandbox Grounding: Separates MCH-036 (household) VND 80M top-up and MCH-018 VND 80M top-up from sales; isolates 24 unlinked adjustments (-VND 13,600,000)."
         ]),
        ("UC-02: Contractual Net & Expected Payout Date Forecasting (Appendix A)",
         "Priority: Must Have | Actors: Deterministic Forecast Engine (viewed by ACT-01/02/03) | BRD: FR-FRC-01..04, NFR-01",
         [
             "Trigger: Batch reconciliation run or order detail inspection.",
             "Main Flow: (1) Resolve transaction timestamp (completed_at or initiated_at; order_time for COD). (2) Match effective-dated contract row (MoMo 110 bps <= 2026-10-14; 150 bps >= 2026-10-15). (3) Infer ONEPAY card rail (CARD_DOM 176 bps vs. CARD_INT 275 bps) from actual fee charged, defaulting to CARD_DOM with rail_assumed flag if unmatched. (4) Compute integer-rounded fees (amt*bps+5000)//10000 and contractual_net_vnd. (5) Shift base date past weekends, holiday 2026-09-02, and cutoff_hour; add sla_business_days (7 BD for COD).",
             "Alt Flow: Orders with no successful capture and no carrier-confirmed COD collection leave contractual_net and expected_payout_date null.",
             "Verification: Matches 50/50 (100%) reference rows in practice_t2_payouts.csv."
         ]),
        ("UC-03: Multi-Source Reconciliation & 22-Code Root-Cause Classification",
         "Priority: Must Have | Actors: Deterministic Engine & AI Forensic Layer | BRD: FR-EVL-01..05, NFR-01",
         [
             "Trigger: Forecast output available.",
             "Main Flow: (1) Execute 5-step join: bank_reference=end_to_end_id, provider_txn_id, stripped channel_order_ref, provider_order_ref overriding payments.order_id, and cash_drawer_daily negative variance allocation to largest cash order of that merchant-day. (2) Compare Expected vs. Payment vs. Settlement vs. Bank vs. GL/AR. (3) Assign exact root_cause_code (22 codes), is_exception (0/1), open_exposure_vnd (+ short / - excess / 0 matched or book-only), and audit trail IDs.",
             "Guardrail: Rules strictly rely on financial and timestamp evidence — never description wording, IDs, or row order."
         ]),
        ("UC-04: 'No Action, Wait' — Money in Transit Verification (IN_TRANSIT)",
         "Priority: Must Have | Actors: ACT-01, ACT-02, ACT-03 | BRD: FR-EVL-04, FR-REC-01",
         [
             "Trigger: Valid capture/COD collection has no bank payout as of cut-off 2026-12-02.",
             "Main Flow: (1) Evaluate cutoff_date (2026-12-02) <= expected_payout_date + 1 BD grace. (2) If TRUE, classify root_cause_code = IN_TRANSIT, is_exception = 0, open_exposure_vnd = 0. (3) AI Agent explains SLA calendar shift clearly and disables all Claim/Refund/Write-off actions ('Wait & Monitor').",
             "Alt Flow: Once cutoff_date > expected_payout_date + 1 BD without payout, order auto-promotes to COD_NOT_REMITTED or SETTLEMENT_LATE.",
             "Sandbox Grounding (ORD-02186, MCH-018): Ordered Sat 2026-11-21 18:58 (weekend + after 17:00 cutoff -> base Mon 2026-11-23) + 7 BD = 2026-12-02; + 1 BD grace = 2026-12-03. Classified IN_TRANSIT (120,990 VND net; 0 VND exposure) -> No action needed."
         ]),
        ("UC-05: Customer-Money-First Exception Handling (DUPLICATE_CAPTURE & CANCEL_NOT_REFUNDED)",
         "Priority: Must Have (P0) | Actors: ACT-02, ACT-03, ACT-01, ACT-04 | BRD: FR-EVL-03, FR-REC-01..02, FR-GOV-01..02",
         [
             "Trigger: Duplicate successful capture or cancelled order paid with zero refund.",
             "Main Flow: (1) Pin case to P0 Customer Money First above merchant-receivable claims (SBV Circular 15/2024 protection). (2) AI explains excess customer funds held (open_exposure < 0). (3) Draft refund/void proposal + GL payable accrual (Cr 3387) without auto-executing. (4) Route to L2 Dual Maker-Checker because GL/books are modified (even when amount < 1M VND).",
             "Sandbox Grounding: ORD-00373 (MCH-011) VNPAY double capture PAY-000368 & PAY-000369 settled 1,845,614 VND in STL-00203 -> open_exposure = -922,807 VND -> L2 Maker-Checker. Also ORD-01801 (MCH-034, household) cancelled TikTok 1,024,000 VND -> L2 Maker-Checker."
         ]),
        ("UC-06: Overdue COD & Provider Leakage Claim Packaging",
         "Priority: Must Have | Actors: ACT-01/02/03; Recipient: ACT-05 | BRD: FR-EVL-03, FR-REC-01..02, NFR-04",
         [
             "Trigger: cutoff_date > expected_payout_date + 1 BD grace with unpaid/short payout, or fee overcharge.",
             "Main Flow: (1) Size COD claims strictly at net after carrier fee (cod_amount - carrier_fee), never gross COD. (2) Flag counterparty risk (unlicensed carriers). (3) AI drafts PII-masked claim dossier citing tracking_no/txn_id and contract terms, assigned to default_owner (carrier_ops/payment_ops). (4) Route to L1 (<=1M, no book change) or L2 (>1M or book change).",
             "Sandbox Grounding (ORD-00047, MCH-018): J&T COD SHP-000003 ordered 2026-09-02 (holiday -> base 2026-09-03) -> expected 2026-09-14, grace 2026-09-15. At 2026-12-02: COD_NOT_REMITTED, open_exposure = +418,460 VND (436,000 - 17,540), owner carrier_ops, L1 single approver, PII masked."
         ]),
        ("UC-07: Household Business Edge Cases (Mapping Error, Unmatched Transfer, Withholding, Cash Short)",
         "Priority: Must Have | Actors: ACT-01, ACT-03 | BRD: FR-EVL-02, FR-EVL-03, FR-EVL-05, FR-EVL-06",
         [
             "Trigger: Conflicting OMS/gateway order IDs, unreferenced bank transfers, household marketplace withholding omissions, or negative cash_drawer_daily variance.",
             "Main Flow: (1) ORDER_MAPPING_ERROR: Trust payments.provider_order_ref over payments.order_id, validate against settlement_lines & bank_statement, and propose L2 GL re-allocation. (2) TRANSFER_UNMATCHED: AI fuzzy-matches unlinked bank credits by amount, date, and normalized payer name. (3) WITHHOLDING_NOT_ACCRUED: Verify simulated 150 bps deduction matches contract (0 cash exposure) and propose GL 811 accrual. (4) CASH_DRAWER_SHORT: Attribute shortage to largest POS cash order of that day.",
             "Sandbox Grounding (4th Demo Showcase): ORD-00219 & ORD-00220 at MCH-015 (Tạp Hóa Cây Xoài, Micro HKD, VPBank): PAY-000216 (VIETQR 178,000 VND) mislinked to ORD-00219 (POS00000173) while provider_order_ref=POS00000174 & STL-00133 (BNK-000715) pay ORD-00220; resolves open ticket TKT-000150 via L2 Maker-Checker. Also ORD-00242 (MCH-005, TRANSFER_UNMATCHED 320,000 VND) & ORD-01805 (MCH-010, WITHHOLDING_NOT_ACCRUED 28,110 VND)."
         ]),
        ("UC-08: Human-in-the-Loop L1 / L2 Maker-Checker Approval & Audit Trail",
         "Priority: Must Have | Actors: ACT-01, ACT-02, ACT-03, ACT-04 | BRD: FR-GOV-01..03, NFR-05",
         [
             "Trigger: User reviews any AI-proposed remediation.",
             "Main Flow: (1) Evaluate requires_dual_approval = (abs(amount) > 1,000,000) OR (modifies_books == True). (2) L1 requires 1 named approver. (3) L2 requires distinct Maker + Checker; self-approval blocked (HTTP 403). (4) Write immutable audit_trail entry linking order_id, root_cause_code, source record IDs, AI rationale, and named approvers.",
             "Alt Flow: Unapproved or single-approved L2 items cannot dispatch (HTTP 409)."
         ]),
        ("UC-09: Merchant Channel Optimization & Honest VPBank Alternative (§6.3)",
         "Priority: Must Have | Actors: ACT-01, ACT-02, ACT-04 | BRD: FR-ANL-03, FR-REC-03..05, NFR-02",
         [
             "Trigger: User opens Merchant View -> Channel Advisory (mandatory for MCH-018, MCH-011, and HKD MCH-015).",
             "Main Flow: (1) Compute per-channel effective fee %, settlement speed, exception rate, and exposure. (2) Recommend Keep / Change Provider / Add / Drop based strictly on merchant performance. (3) Whenever a non-VPBank service is recommended or retained, attach closest VPBank service (MerchantQR, SoftPOS, SmartPOS, EcomPay), honest comparison, and upgrade path. (4) Explicitly label any VPBank fee/SLA figure as [ILLUSTRATIVE ASSUMPTION — NOT VPBANK PUBLISHED TARIFF] or dated source — never copying sandbox fees."
         ]),
        ("UC-10: Merchant Consent Gate for Financing & Tenant-Scoped AI Copilot",
         "Priority: Must Have | Actors: ACT-01, ACT-02, ACT-04 | BRD: FR-GOV-04..06, NFR-02..03",
         [
             "Trigger: Financing data share request or natural-language query in AI Copilot.",
             "Main Flow: (1) Consent Gate displays exact aggregated revenue scope (zero buyer PII) and blocks VPBank financing/RM credit export (HTTP 403) until explicit opt-in consent_id is logged. (2) AI Copilot answers merchant-scoped questions using deterministic findings + Gemini, citing exact IDs, and refusing cross-merchant queries or direct execution requests."
         ])
    ]

    for title, meta, bullets in use_cases:
        add_h2(doc, title)
        add_para(doc, meta, bold_prefix="Scope: ", space_after=3)
        for b in bullets:
            parts = b.split(": ", 1)
            if len(parts) == 2:
                add_bullet(doc, parts[1], bold_prefix=parts[0] + ": ")
            else:
                add_bullet(doc, b)

    # Section 3: User Stories
    add_h1(doc, "3. User Stories & Gherkin Acceptance Criteria (US-01 to US-18)")
    add_para(doc, "All 18 user stories follow INVEST principles, map to BRD functional requirements, and include verifiable Given / When / Then acceptance criteria.")

    stories = [
        ["US-01", "ACT-01 (HKD Owner)", "See match rate, effective fees, settlement speed, and exposure ageing per channel for my store only.", "Must", "FR-ANL-01 / UC-01", "Given MCH-015 selected, When dashboard loads, Then only MCH-015's 61 orders appear with ageing buckets (0-7d, 8-30d, >30d) and zero cross-tenant leakage."],
        ["US-02", "ACT-04 (VPBank RM)", "Separate bank interest, bank fees, period adjustments, and owner top-ups from sales revenue.", "Must", "FR-ANL-04 / UC-01", "Given MCH-036 VND 80M BO SUNG VON and -13.6M period adjustments, When classified, Then top-ups show in AML/Non-Sales panel and adjustments never dilute matched orders."],
        ["US-03", "ACT-04 (Compliance)", "Mask buyer names, phones, and addresses before LLM prompts, logs, or claim exports.", "Must", "FR-GOV-04 / UC-01", "Given ORD-00047 buyer Nguyễn Văn An / 093***609, When AI prompt or J&T claim pack builds, Then PII is replaced with [MASKED_BUYER] per Law 91/2025/QH15."],
        ["US-04", "ACT-03 (Accountant)", "Forecast contractual net and expected payout date using effective-dated contracts and card rail rules.", "Must", "FR-FRC-01..04 / UC-02", "Given the 50 orders in practice_t2_payouts.csv (incl. MoMo 110->150 bps hike), When Forecast Engine runs, Then it achieves 50/50 (100%) exact match."],
        ["US-05", "ACT-01 (HKD Owner)", "Classify within-SLA unpaid orders as IN_TRANSIT ('No Action, Wait') instead of losses.", "Must", "FR-EVL-04 / UC-04", "Given ORD-02186 (Sat 2026-11-21 18:58 GHTK COD -> base Mon 23 + 7 BD = 2026-12-02 + 1 BD grace = 2026-12-03), When evaluated at 2026-12-02, Then IN_TRANSIT, exposure=0, Claim/Write-off buttons disabled."],
        ["US-06", "ACT-02 (SME Owner)", "Separate clean reconciled orders (NONE) from active exceptions.", "Must", "FR-EVL-04 / UC-03", "Given an order matching contract, settlement, bank, and GL/AR, When evaluated, Then root_cause=NONE, is_exception=0, and no ticket is opened."],
        ["US-07", "ACT-02 / ACT-04", "Prioritize P0 Customer Money First cases (DUPLICATE_CAPTURE, CANCEL_NOT_REFUNDED) at top of queue.", "Must", "FR-REC-01 / UC-05", "Given ORD-00373 (VNPAY double capture settled 1,845,614 VND in STL-00203), When queue renders, Then ORD-00373 sits in P0 with exposure=-922,807 VND and refund+3387 proposal."],
        ["US-08", "ACT-01 / ACT-02", "Size overdue COD claims at net after carrier fee with exact business-day ageing.", "Must", "FR-EVL-03 / UC-06", "Given ORD-00047 (2026-09-02 holiday -> base 09-03 -> expected 09-14 -> grace 09-15), When evaluated at 2026-12-02, Then COD_NOT_REMITTED, exposure=+418,460 VND, owner carrier_ops."],
        ["US-09", "ACT-01 (HKD Owner)", "Detect conflicting OMS vs. gateway order IDs and fix both orders safely.", "Must", "FR-EVL-02 / UC-07", "Given MCH-015 PAY-000216 linked to ORD-00219 while provider_order_ref=POS00000174 & STL-00133 pay ORD-00220, Then ORDER_MAPPING_ERROR is flagged with TKT-000150 and L2 re-allocation proposal."],
        ["US-10", "ACT-01 (HKD Owner)", "Separate unmatched transfers, household withholding, and cash drawer shorts into cash vs. book fixes.", "Should", "FR-EVL-03,05 / UC-07", "Given ORD-00242 matched to BNK-000212 (320k) and ORD-01805 TikTok withholding (28,110 VND), Then exposure=0 book/recon fixes are proposed without chasing customers."],
        ["US-11", "ACT-04 (Risk Lead)", "Prevent AI auto-execution and enforce L1 named approval on <=1M VND non-book claims.", "Must", "FR-GOV-01..02 / UC-08", "Given ORD-00047 (418,460 VND claim, no GL edit), When named L1 approver signs off, Then state moves to APPROVED and writes audit_trail."],
        ["US-12", "ACT-02 / ACT-03", "Enforce L2 Dual Maker-Checker for >1M VND OR any change to the books/GL.", "Must", "FR-GOV-02 / UC-08", "Given ORD-00373 (-922,807 VND book edit) or ORD-01801 (1,024,000 VND), When Maker approves, Then state stays PENDING_CHECKER; same-user Checker returns HTTP 403; distinct Checker completes L2."],
        ["US-13", "ACT-04 (Auditor)", "Trace every finding and action to exact source IDs and approver timestamps.", "Must", "FR-GOV-03 / UC-08", "Given any case in Audit Drawer, When opened, Then order_id, payment_id, settlement_id, bank statement ID, contract_id, and Maker/Checker logs are shown."],
        ["US-14", "ACT-01 (HKD Owner)", "Require explicit opt-in consent before verified revenue feeds VPBank financing.", "Must", "FR-GOV-05 / UC-10", "Given consent_status=NOT_GRANTED, When financing/credit endpoint is called, Then HTTP 403 is returned until merchant submits timestamped consent_id."],
        ["US-15", "ACT-01 / ACT-02", "Compare channel fees, settlement speeds, and exposure to recommend Keep/Change/Add/Drop.", "Must", "FR-REC-03 / UC-09", "Given MCH-018's 10 providers (incl. overdue COD & 176-275 bps cards vs. 0% VIETQR), When Channel Advisory opens, Then ranked channel shifts appear."],
        ["US-16", "ACT-04 (VPBank RM)", "Show closest VPBank service and honest comparison whenever non-VPBank setup is recommended.", "Must", "FR-REC-04..05 / UC-09", "Given MCH-018, MCH-011, or MCH-015, When VPBank panel opens, Then MerchantQR/SoftPOS/SmartPOS/EcomPay comparison shows with [ILLUSTRATIVE ASSUMPTION] tags (never sandbox fees)."],
        ["US-17", "ACT-01 (HKD Owner)", "Ask AI Copilot plain-language questions about my orders with grounded citations.", "Should", "FR-GOV-06 / UC-10", "Given active MCH-018 session, When user asks about ORD-00047/02186, Then Gemini cites exact VND & dates; queries for MCH-011 are refused."],
        ["US-18", "Demo Presenter", "Gracefully fall back to deterministic explanation templates if Gemini API is offline.", "Could", "NFR-07 / UC-10", "Given missing/rate-limited LLM key, When explanation runs, Then deterministic template renders cleanly with 'Fallback Mode' badge."]
    ]

    add_styled_table(
        doc,
        headers=["ID", "As a...", "I want to...", "Priority", "BRD / UC", "Key Acceptance Criteria (Given / When / Then)"],
        rows=stories,
        col_widths=[0.55, 0.95, 1.55, 0.55, 0.95, 2.35],
        header_bg="008446",
        font_size=8.2
    )

    doc.save(str(OUT_PATH))
    print(f"Saved: {OUT_PATH}")


if __name__ == "__main__":
    build()
