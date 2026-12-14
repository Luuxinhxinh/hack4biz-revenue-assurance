"""Generate Deliverable 1: Project Overview (.pptx, strictly <= 10 slides incl. Section 8.2 ROI)."""

from __future__ import annotations

from pathlib import Path
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Inches, Pt

REPO_ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = REPO_ROOT / "deliverables" / "01_Project_Overview"
OUT_DIR.mkdir(parents=True, exist_ok=True)

VP_GREEN = RGBColor(0x00, 0x84, 0x46)
VP_DARK = RGBColor(0x00, 0x68, 0x37)
VP_SOFT = RGBColor(0xE6, 0xF4, 0xEC)
SLATE_NAVY = RGBColor(0x0F, 0x17, 0x2A)
SLATE_TEXT = RGBColor(0x33, 0x41, 0x55)
SLATE_MUTED = RGBColor(0x64, 0x74, 0x8B)
SLATE_BG = RGBColor(0xF8, 0xFA, 0xFC)
BORDER_GRAY = RGBColor(0xCB, 0xD5, 0xE1)
RED_DARK = RGBColor(0xB9, 0x1C, 0x1C)
RED_SOFT = RGBColor(0xFE, 0xF2, 0xF2)
AMBER_DARK = RGBColor(0xB4, 0x53, 0x09)
AMBER_SOFT = RGBColor(0xFF, 0xFB, 0xEB)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)


def _new_prs() -> Presentation:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    return prs


def _add_header(slide, tag: str, title: str, subtitle: str, page_num: int) -> None:
    # Top accent bar
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(0.10))
    bar.fill.solid()
    bar.fill.fore_color.rgb = VP_GREEN
    bar.line.fill.background()

    # Tag pill
    tb_tag = slide.shapes.add_textbox(Inches(0.6), Inches(0.24), Inches(6.0), Inches(0.28))
    p_tag = tb_tag.text_frame.paragraphs[0]
    r_tag = p_tag.add_run()
    r_tag.text = tag.upper()
    r_tag.font.name = "Calibri"
    r_tag.font.size = Pt(10)
    r_tag.font.bold = True
    r_tag.font.color.rgb = VP_GREEN

    # Title
    tb_title = slide.shapes.add_textbox(Inches(0.6), Inches(0.50), Inches(11.6), Inches(0.48))
    p_t = tb_title.text_frame.paragraphs[0]
    r_t = p_t.add_run()
    r_t.text = title
    r_t.font.name = "Calibri"
    r_t.font.size = Pt(24)
    r_t.font.bold = True
    r_t.font.color.rgb = SLATE_NAVY

    # Subtitle
    tb_sub = slide.shapes.add_textbox(Inches(0.6), Inches(0.96), Inches(11.6), Inches(0.32))
    p_s = tb_sub.text_frame.paragraphs[0]
    r_s = p_s.add_run()
    r_s.text = subtitle
    r_s.font.name = "Calibri"
    r_s.font.size = Pt(12)
    r_s.font.color.rgb = SLATE_MUTED

    # Divider
    div = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.6), Inches(1.30), Inches(12.133), Inches(0.02))
    div.fill.solid()
    div.fill.fore_color.rgb = BORDER_GRAY
    div.line.fill.background()

    # Footer
    tb_ft = slide.shapes.add_textbox(Inches(0.6), Inches(7.10), Inches(9.0), Inches(0.28))
    p_f = tb_ft.text_frame.paragraphs[0]
    r_f = p_f.add_run()
    r_f.text = "RevAssure AI — Hack4Biz 2026 Season 1, Round 2 Topic 2 (VPBank)"
    r_f.font.name = "Calibri"
    r_f.font.size = Pt(9.5)
    r_f.font.color.rgb = SLATE_MUTED

    tb_pg = slide.shapes.add_textbox(Inches(11.7), Inches(7.10), Inches(1.03), Inches(0.28))
    p_p = tb_pg.text_frame.paragraphs[0]
    p_p.alignment = PP_ALIGN.RIGHT
    r_p = p_p.add_run()
    r_p.text = f"{page_num} / 10"
    r_p.font.name = "Calibri"
    r_p.font.size = Pt(9.5)
    r_p.font.bold = True
    r_p.font.color.rgb = VP_GREEN


def _add_card(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    title: str,
    bullets: list[str],
    bg: RGBColor = SLATE_BG,
    border: RGBColor = BORDER_GRAY,
    title_color: RGBColor = SLATE_NAVY,
    body_size: float = 11.5,
) -> None:
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(width), Inches(height))
    card.fill.solid()
    card.fill.fore_color.rgb = bg
    card.line.color.rgb = border
    card.line.width = Pt(1.2)
    card.adjustments[0] = 0.04

    tf = card.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    tf.margin_left = Inches(0.18)
    tf.margin_right = Inches(0.18)
    tf.margin_top = Inches(0.14)
    tf.margin_bottom = Inches(0.10)

    p0 = tf.paragraphs[0]
    p0.space_after = Pt(6)
    r0 = p0.add_run()
    r0.text = title
    r0.font.name = "Calibri"
    r0.font.size = Pt(13.5)
    r0.font.bold = True
    r0.font.color.rgb = title_color

    for b in bullets:
        pb = tf.add_paragraph()
        pb.space_after = Pt(4)
        rb = pb.add_run()
        rb.text = f"• {b}"
        rb.font.name = "Calibri"
        rb.font.size = Pt(body_size)
        rb.font.color.rgb = SLATE_TEXT


def _add_table(
    slide,
    left: float,
    top: float,
    width: float,
    height: float,
    headers: list[str],
    rows: list[list[str]],
    col_widths: list[float],
    header_bg: RGBColor = SLATE_NAVY,
    font_size: float = 10.5,
) -> None:
    tbl_shape = slide.shapes.add_table(len(rows) + 1, len(headers), Inches(left), Inches(top), Inches(width), Inches(height))
    tbl = tbl_shape.table
    for idx, cw in enumerate(col_widths):
        tbl.columns[idx].width = Inches(cw)

    for j, h in enumerate(headers):
        cell = tbl.cell(0, j)
        cell.fill.solid()
        cell.fill.fore_color.rgb = header_bg
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        r = p.add_run()
        r.text = h
        r.font.name = "Calibri"
        r.font.size = Pt(font_size)
        r.font.bold = True
        r.font.color.rgb = WHITE

    for i, row_data in enumerate(rows):
        bg = WHITE if i % 2 == 0 else SLATE_BG
        for j, val in enumerate(row_data):
            cell = tbl.cell(i + 1, j)
            cell.fill.solid()
            cell.fill.fore_color.rgb = bg
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            r = p.add_run()
            r.text = str(val)
            r.font.name = "Calibri"
            r.font.size = Pt(font_size)
            r.font.bold = (j == 0)
            r.font.color.rgb = SLATE_NAVY if j == 0 else SLATE_TEXT


def compute_financial_scenarios() -> dict[str, dict]:
    """Compute exact 3-year business case (Section 8.2) using Appendix B defaults."""
    # Appendix B binding defaults:
    # horizon = 3 yrs, discount_rate = 12%/yr, FTE = 1,760 hrs/yr,
    # adoption = [20%, 50%, 80%], current reconciliation = 6 hrs/merchant/wk (312 hrs/yr)
    target_base = 5000  # Illustrative VPBank pilot merchant cohort
    adoption = [0.20, 0.50, 0.80]
    active_merchants = [int(target_base * a) for a in adoption]  # [1000, 2500, 4000]

    capex_y0 = 3200.0  # Million VND
    opex_annual = [1400.0, 1800.0, 2200.0]  # Million VND (Y1, Y2, Y3)
    discount_rate = 0.12

    # Bank benefit per adopted merchant/year (Million VND):
    # = RM cost-to-serve reduction + incremental CASA deposit margin & payment service revenue
    per_merchant_bank_m = {"Low": 2.7, "Base": 4.3, "High": 6.2}
    # Merchant reconciliation hours saved/yr (out of 312 hrs/yr):
    hours_saved_pct = {"Low": 0.65, "Base": 0.80, "High": 0.90}

    out: dict[str, dict] = {}
    for name, rate in per_merchant_bank_m.items():
        benefits = [round(m * rate, 1) for m in active_merchants]
        net_cf = [round(b - o, 1) for b, o in zip(benefits, opex_annual)]
        total_benefit = round(sum(benefits), 1)
        total_cost = round(capex_y0 + sum(opex_annual), 1)
        roi_pct = round(((total_benefit - total_cost) / total_cost) * 100.0, 1)
        npv = round(
            -capex_y0 + sum(cf / ((1 + discount_rate) ** yr) for yr, cf in enumerate(net_cf, start=1)),
            1,
        )
        # Cumulative payback
        cum = -capex_y0
        payback = "> 3.0 yrs"
        for yr, cf in enumerate(net_cf, start=1):
            prev = cum
            cum += cf
            if cum >= 0 and prev < 0:
                frac = abs(prev) / cf
                payback = f"{(yr - 1) + frac:.1f} yrs"
                break
        hrs_saved_y3 = int(active_merchants[2] * 312 * hours_saved_pct[name])
        ftes_saved_y3 = round(hrs_saved_y3 / 1760.0, 1)
        out[name] = {
            "active_merchants": active_merchants,
            "benefits": benefits,
            "opex": opex_annual,
            "net_cf": net_cf,
            "total_benefit": total_benefit,
            "total_cost": total_cost,
            "roi_pct": roi_pct,
            "npv": npv,
            "payback": payback,
            "hrs_saved_y3": hrs_saved_y3,
            "ftes_saved_y3": ftes_saved_y3,
        }
    return out


def build_pptx() -> Path:
    prs = _new_prs()
    blank = prs.slide_layouts[6]
    fin = compute_financial_scenarios()

    # ------------------------------------------------------------------
    # SLIDE 1: COVER
    # ------------------------------------------------------------------
    s1 = prs.slides.add_slide(blank)
    hero = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(7.5))
    hero.fill.solid()
    hero.fill.fore_color.rgb = SLATE_NAVY
    hero.line.fill.background()

    accent = s1.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(0.28), Inches(7.5))
    accent.fill.solid()
    accent.fill.fore_color.rgb = VP_GREEN
    accent.line.fill.background()

    tb = s1.shapes.add_textbox(Inches(0.9), Inches(1.4), Inches(11.4), Inches(4.5))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.space_after = Pt(12)
    r1 = p1.add_run()
    r1.text = "HACK4BIZ 2026 SEASON 1 — ROUND 2, TOPIC 2 (VPBANK)"
    r1.font.name = "Calibri"
    r1.font.size = Pt(14)
    r1.font.bold = True
    r1.font.color.rgb = RGBColor(0x34, 0xD3, 0x99)

    p2 = tf.add_paragraph()
    p2.space_after = Pt(14)
    r2 = p2.add_run()
    r2.text = "RevAssure AI\nAI Merchant Revenue Assurance Agent"
    r2.font.name = "Calibri"
    r2.font.size = Pt(40)
    r2.font.bold = True
    r2.font.color.rgb = WHITE

    p3 = tf.add_paragraph()
    p3.space_after = Pt(24)
    r3 = p3.add_run()
    r3.text = (
        "Neuro-Symbolic Revenue Reconciliation, Leakage Forensics, Honest VPBank Channel Advisory, "
        "& Human Maker-Checker Governance for Vietnamese Household Businesses and SMEs."
    )
    r3.font.name = "Calibri"
    r3.font.size = Pt(16)
    r3.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    for idx, (lbl, val) in enumerate([
        ("Target Segment", "Vietnamese Hộ Kinh Doanh + 40 SMEs / 2,400 Orders"),
        ("Core Stack", "Next.js 15 + FastAPI + Dual SQLite + Gemini 3.5 Flash Lite"),
        ("Verified Gates", "50/50 Practice Set · 45/45 Pytest · 11/11 Vitest"),
    ]):
        _add_card(
            s1,
            left=0.9 + idx * 3.95,
            top=5.35,
            width=3.70,
            height=1.25,
            title=lbl,
            bullets=[val],
            bg=RGBColor(0x1E, 0x29, 0x3B),
            border=VP_GREEN,
            title_color=RGBColor(0x34, 0xD3, 0x99),
            body_size=11,
        )

    # ------------------------------------------------------------------
    # SLIDE 2: PROBLEM & TARGET SEGMENT
    # ------------------------------------------------------------------
    s2 = prs.slides.add_slide(blank)
    _add_header(
        s2,
        "1. Context & Target Segment",
        "Omnichannel Leakage Hurts Vietnamese Merchants — While Delays Trigger False Alarms",
        "Primary Focus: Vietnamese Household Businesses (Hộ kinh doanh) without dedicated accounting staff, scaling across all 40 SMEs.",
        2,
    )
    _add_card(
        s2, 0.6, 1.55, 5.9, 2.55,
        "Real Revenue Leakage & Customer Harm",
        [
            "Unremitted COD (e.g., ORD-00047 J&T 56 BD overdue) & carrier counterparty risk.",
            "Hidden fee overcharges, mid-period rate hikes (MoMo 110 -> 150 bps), & omitted shipping.",
            "Customer-money risks: double captures (ORD-00373) & unrefunded cancellations (ORD-01801).",
            "Conflicting OMS vs. gateway IDs (ORD-00219/220) & cash drawer shortages.",
        ],
        bg=RED_SOFT, border=RED_DARK, title_color=RED_DARK, body_size=11.5,
    )
    _add_card(
        s2, 6.8, 1.55, 5.9, 2.55,
        "Harmless Delays & Bank Blind Spots",
        [
            "Money within contractual SLA + 1 BD grace (IN_TRANSIT, e.g., ORD-02186) mistaken for loss.",
            "Bookkeeping-only omissions (withholding_bps=150, unaccrued fees) leave AR open after payout.",
            "Manual ~6 hrs/merchant/week Excel VLOOKUP fails on whitespace & lump-sum batches.",
            "Non-sales credits (BO SUNG VON AML, bank interest, ad adjustments) distort clean sales.",
        ],
        bg=AMBER_SOFT, border=AMBER_DARK, title_color=AMBER_DARK, body_size=11.5,
    )
    _add_card(
        s2, 0.6, 4.35, 12.1, 2.45,
        "Why Focus on Household Businesses (16 HKDs / 965 Orders) + Full 40-Merchant Coverage?",
        [
            "Zero dedicated accounting staff: HKD owners need plain-Vietnamese 'what happened & who owes what' answers without accounting jargon.",
            "Higher operational vulnerability: mixed personal/capital funds (80M VND top-ups on MCH-036/018), static QR mismatches (MCH-015), & Decree 70/2025 e-invoice exposure.",
            "Strategic fit with VPBank: clean verified cash flow unlocks MerchantQR, SoftPOS (zero POS hardware CapEx), and consent-gated working-capital credit.",
        ],
        bg=VP_SOFT, border=VP_GREEN, title_color=VP_DARK, body_size=11.8,
    )

    # ------------------------------------------------------------------
    # SLIDE 3: NEURO-SYMBOLIC SOLUTION
    # ------------------------------------------------------------------
    s3 = prs.slides.add_slide(blank)
    _add_header(
        s3,
        "2. Solution Architecture",
        "Neuro-Symbolic 3-Layer Design: Zero-Hallucination Math + Meaningful AI",
        "Separating deterministic financial arithmetic from AI reasoning ensures 100% Appendix A accuracy and auditable explanations.",
        3,
    )
    _add_card(
        s3, 0.6, 1.55, 3.85, 5.2,
        "Layer 1: Deterministic Rules Engine",
        [
            "Zero LLM arithmetic — 100% Python.",
            "Effective-dated contracts (MoMo 110->150 bps) & integer VND rounding.",
            "Sandbox calendar: Mon–Fri excl. 2026-09-02, cutoff hours, SLA + 1 BD grace.",
            "5-step join trusting provider_order_ref over OMS order_id.",
            "Strict 16-tier classifier covering all 22 root_causes.csv codes.",
            "Separates non-sales bank lines & unlinked period adjustments (-13.6M VND).",
        ],
        bg=SLATE_BG, border=RGBColor(0x02, 0x84, 0xC7), title_color=RGBColor(0x03, 0x69, 0xA1), body_size=11.0,
    )
    _add_card(
        s3, 4.74, 1.55, 3.85, 5.2,
        "Layer 2: Mandatory Governance (§6.4)",
        [
            "Proposal-Only Agent: zero auto-refunds, claims, write-offs, or GL edits.",
            "L1 Single Approver: <= 1M VND claims without book modifications.",
            "L2 Dual Maker-Checker: > 1M VND OR any book/GL edit (blocks self-approval HTTP 403).",
            "No Action, Wait Gate: HTTP 409 blocks claims on IN_TRANSIT / NONE.",
            "PDPL Firewall (Law 91/2025/QH15): masks buyer PII before LLM, logs, & UI.",
            "Strict merchant_id isolation & explicit Consent Gate (HTTP 403 -> 200).",
        ],
        bg=VP_SOFT, border=VP_GREEN, title_color=VP_DARK, body_size=11.0,
    )
    _add_card(
        s3, 8.88, 1.55, 3.85, 5.2,
        "Layer 3: Meaningful AI (Gemini + Fallback)",
        [
            "Powered by gemini-3.5-flash-lite with automatic offline fallback (zero 500s).",
            "Plain-language explanations in matched input language (VI or EN).",
            "Unstructured fuzzy matching for TRANSFER_UNMATCHED & ops_tickets.",
            "Masked PROPOSAL_ONLY claim & GL adjustment drafting.",
            "Tenant-scoped Copilot Q&A refusing cross-merchant & auto-execute prompts.",
            "Honest §6.3 VPBank Advisor (never reuses sandbox contract fees).",
        ],
        bg=AMBER_SOFT, border=AMBER_DARK, title_color=AMBER_DARK, body_size=11.0,
    )

    # ------------------------------------------------------------------
    # SLIDE 4: END-TO-END WORKFLOW
    # ------------------------------------------------------------------
    s4 = prs.slides.add_slide(blank)
    _add_header(
        s4,
        "3. End-to-End Workflow",
        "From Raw Omnichannel Data to Responsible Human-Approved Action",
        "Covers Analyze -> Forecast -> Evaluate -> Recommend across all 40 merchants and 2,400 orders in < 0.4 seconds.",
        4,
    )
    steps = [
        ("1. Analyze", "KPIs per merchant & channel: match rate, effective fee %, payout speed, ageing, non-sales/AML separation.", SLATE_BG, BORDER_GRAY),
        ("2. Forecast", "Appendix A contractual_net_vnd & expected_payout_date from effective contracts, card rails, & holidays.", SLATE_BG, RGBColor(0x02, 0x84, 0xC7)),
        ("3. Evaluate", "5-step evidence match across OMS, Payment, Settlement, Bank, GL/AR, Cash Drawer -> 22 root causes + exposure.", SLATE_BG, RGBColor(0x02, 0x84, 0xC7)),
        ("4. Recommend", "No-Action Wait gate for IN_TRANSIT; P0 Customer-Money-First queue; masked drafts & §6.3 VPBank advisor.", AMBER_SOFT, AMBER_DARK),
        ("5. Approve & Audit", "L1 or L2 Maker-Checker human sign-off, explicit Consent Gate for financing, & immutable audit_logs.", VP_SOFT, VP_GREEN),
    ]
    for i, (st, sd, sbg, sbd) in enumerate(steps):
        _add_card(s4, 0.6 + i * 2.45, 1.70, 2.30, 3.30, st, [sd], bg=sbg, border=sbd, body_size=11.2)

    _add_card(
        s4, 0.6, 5.25, 12.1, 1.55,
        "Where AI Acts vs. Where Humans Approve (Rubric Alignment)",
        [
            "AI Acts: Explains complex variances in everyday Vietnamese/English, assists fuzzy bank transfer matching, drafts PII-masked claims, and compares payment rails.",
            "Human Approves: Named L1/L2 approvers authorize every claim/refund/GL correction; merchant explicitly opts in before verified revenue informs VPBank credit.",
        ],
        bg=WHITE, border=VP_GREEN, title_color=VP_DARK, body_size=11.2,
    )

    # ------------------------------------------------------------------
    # SLIDE 5: SYSTEM ARCHITECTURE & TECH STACK
    # ------------------------------------------------------------------
    s5 = prs.slides.add_slide(blank)
    _add_header(
        s5,
        "4. System Architecture & Tech Stack",
        "Production-Clean Separation: Read-Only Sandbox DB, Stateful Governance, & Next.js UI",
        "15 REST endpoints (11 Core Governance + 4 AI/Channel) powering a responsive 5-tab + AI Copilot workspace.",
        5,
    )
    _add_table(
        s5, 0.6, 1.55, 12.1, 3.7,
        headers=["Layer", "Technology / Module", "Key Responsibilities"],
        rows=[
            ["Frontend UI", "Next.js 15, React 19, TypeScript, Tailwind CSS v4", "OverviewDashboard, TriageQueue (4 Demo Quick-Jump), ForensicDrawer, ApprovalModal, ConsentModal, ChannelAdvisorView, VpbankComparisonCard, AiExplainPanel, CopilotChat, PrivacyToggleBanner."],
            ["API & Governance", "FastAPI + Pydantic v2 (routes_core.py, routes_ai.py)", "Tenant isolation (404), PDPL masking, L1/L2 Maker-Checker (403 self-approve block), IN_TRANSIT guard (409), Consent Gate (403->200)."],
            ["Deterministic Engine", "Python 3.12 (engine/*, 0 external math deps)", "Appendix A contracts/calendar, 5-step matcher, 22-code classifier, non-sales/AML separator, §6.3 channel advisor."],
            ["AI & Resilience", "google-genai (gemini-3.5-flash-lite) + Fallback", "Prompts synced 1:1 with Deliverable 8, citation verifier, output PII scrubber, automatic offline fallback on 429/outage."],
            ["Dual SQLite Storage", "revenue_assurance.sqlite (RO) + app_state.sqlite (RW)", "Never mutates source sandbox DB; persists approval_proposals, merchant_consents, and append-only audit_logs."],
        ],
        col_widths=[1.8, 3.5, 6.8],
        header_bg=SLATE_NAVY,
        font_size=10.2,
    )
    _add_card(
        s5, 0.6, 5.45, 12.1, 1.35,
        "Reproducible Local Setup & Quality Gates",
        [
            "Backend: `uvicorn app.main:app --app-dir mvp/backend --port 8000` (45/45 pytest passing in ~6s, incl. 50/50 practice_t2_payouts.csv).",
            "Frontend: `npm run dev` on port 3000 (11/11 Vitest unit/integration tests passing; `next build` clean with zero errors).",
        ],
        bg=VP_SOFT, border=VP_GREEN, title_color=VP_DARK, body_size=11.0,
    )

    # ------------------------------------------------------------------
    # SLIDE 6: RESPONSIBLE AI & MANDATORY USER PROTECTIONS (§6.4)
    # ------------------------------------------------------------------
    s6 = prs.slides.add_slide(blank)
    _add_header(
        s6,
        "5. Responsible AI & Governance (§6.4)",
        "Five Hard-Enforced Guardrails Built Into Every API Route & Prompt",
        "Compliance is enforced in Python governance code and verified by automated security tests — never left to prompt instructions alone.",
        6,
    )
    _add_table(
        s6, 0.6, 1.55, 12.1, 4.1,
        headers=["§6.4 Requirement", "Hard Enforcement Mechanism", "Verified Test Proof"],
        rows=[
            ["1. Proposal-Only Agent", "Zero endpoints/tools execute refunds, claims, write-offs, or GL postings. All outputs carry execution_mode='PROPOSAL_ONLY'.", "test_slice3_l1_proposal..., test_slice8...refuses_direct_execution"],
            ["2. Named L1 / L2 Maker-Checker", "L1 (1 named approver) <= 1M VND no-book; L2 (2 distinct approvers) > 1M VND OR any book/GL edit. HTTP 403 if Checker == Maker.", "test_slice4_l2_maker_checker_enforces_segregation_of_duties"],
            ["3. Immutable Audit Trail", "Every finding, proposal, approval, and consent logs source audit_ids, AI rationale, actor, and UTC+7 timestamp in audit_logs.", "GET /api/merchants/{id}/audit verified across Slices 3–5"],
            ["4. Explicit Merchant Consent Gate", "GET /financing-readiness returns HTTP 403 Consent Required until merchant grants explicit opt-in consent (CNS-*).", "test_slice5_consent_gate_blocks_until_granted_with_zero_pii"],
            ["5. PDPL Privacy & Tenant Isolation", "mask_order_payload() masks buyer PII before LLM/logs/UI; require_merchant_order() & Chat guard block cross-tenant access.", "test_slice1, test_slice7_explain_order_masks_all_pii, test_slice8"],
        ],
        col_widths=[2.5, 6.2, 3.4],
        header_bg=VP_DARK,
        font_size=10.2,
    )
    _add_card(
        s6, 0.6, 5.85, 12.1, 0.95,
        "Zero-Penalty Design Guarantee",
        ["No silent money movement, no IN_TRANSIT booked as loss (HTTP 409 blocked), no cross-merchant leakage, and no hardcoded IDs/wording."],
        bg=RED_SOFT, border=RED_DARK, title_color=RED_DARK, body_size=11.0,
    )

    # ------------------------------------------------------------------
    # SLIDE 7: VERIFIED MVP PROOF (4 DEMO SITUATIONS)
    # ------------------------------------------------------------------
    s7 = prs.slides.add_slide(blank)
    _add_header(
        s7,
        "6. Verified MVP Results",
        "100% Deterministic Accuracy on Practice Set & 4 Mandatory Demo Situations",
        "Full portfolio coverage: 40 merchants, 2,400 orders, all 22 official root_cause_code values reconciled cleanly.",
        7,
    )
    _add_table(
        s7, 0.6, 1.55, 12.1, 3.9,
        headers=["Situation", "Order · Merchant", "Verified Evidence & Appendix A Math", "Classification, Exposure & Approval"],
        rows=[
            ["1. Money at Risk", "ORD-00047\nMCH-018", "Web COD JNT (SHP-000003). Ordered holiday 02/09 -> base 03/09 + 7 BD -> exp 14/09, grace 15/09. Net after carrier fee = 418,460 VND.", "COD_NOT_REMITTED · +418,460 VND\ncarrier_ops · L1 Single Approver\n(Buyer PII masked)"],
            ["2. Customer Money\n(P0 First)", "ORD-00373\nMCH-011", "Web VNPAY captured twice (PAY-000368/369), settled 1,845,614 VND in STL-00203; books recorded 1x (922,807 VND).", "DUPLICATE_CAPTURE (P0) · -922,807 VND\npayment_ops · L2 Maker-Checker\n(Modifies GL 3387 despite < 1M)"],
            ["3. No Loss, No Chase", "ORD-02186\nMCH-018", "Web COD GHTK placed Sat 21/11 18:58 -> base Mon 23/11 + 7 BD -> exp 02/12, grace 03/12. Within grace at cut-off.", "IN_TRANSIT (is_exception=0) · 0 VND\nNo Action / Wait until 2026-12-03\n(Claim/Draft blocked HTTP 409)"],
            ["4. Team-Selected\n(HKD Showcase)", "ORD-00219/220\nMCH-015", "PAY-000216 (VIETQR 178k) mislinked by OMS to ORD-00219, while provider_order_ref & STL-00133 confirm ORD-00220 (+ TKT-000150).", "ORDER_MAPPING_ERROR · +178k / 0 VND\npayment_ops · L2 Maker-Checker\n(Proves VPBank MerchantQR value)"],
        ],
        col_widths=[1.8, 1.35, 5.25, 3.7],
        header_bg=SLATE_NAVY,
        font_size=9.8,
    )
    _add_card(
        s7, 0.6, 5.65, 12.1, 1.15,
        "Additional Verified Edge Cases & Automated Portfolio Checks",
        [
            "50/50 exact match on practice_t2_payouts.csv; ambiguous card rail (ORD-00223) flagged; MoMo 110->150 bps fee step-up (ORD-01247 vs ORD-01348) separated; 80M VND BO SUNG VON AML top-ups (MCH-036/018) & -13.6M VND period adjustments isolated.",
        ],
        bg=VP_SOFT, border=VP_GREEN, title_color=VP_DARK, body_size=10.8,
    )

    # ------------------------------------------------------------------
    # SLIDE 8: VPBANK CHANNEL ADVISORY (§6.3)
    # ------------------------------------------------------------------
    s8 = prs.slides.add_slide(blank)
    _add_header(
        s8,
        "7. VPBank Value & §6.3 Channel Strategy",
        "Honest Channel Recommendations Paired With VPBank Acceptance Products",
        "Maps non-VPBank setups to MerchantQR, SoftPOS, POS/SmartPOS, and EcomPay Gateway — never reusing sandbox contract fees.",
        8,
    )
    _add_table(
        s8, 0.6, 1.55, 12.1, 3.4,
        headers=["Merchant View", "Current Setup & Issues", "Honest Channel Advice", "Closest VPBank Alternative (§6.3) & Winning Levers"],
        rows=[
            ["MCH-018\nOrganic Góc Bếp\n(Small Co., TPBank)", "59 orders across POS & WEB; J&T/GHN COD overdue (+1.16M VND exposure); VietQR 0% fee & 0 errors.", "CHANGE_PROVIDER / DROP high-risk COD; steer buyers to prepaid QR & consolidated online gateway.", "MerchantQR + EcomPay Gateway + POS/SmartPOS: Idempotent webhooks prevent duplicate captures; itemized payouts & dynamic QR speed reconciliation."],
            ["MCH-011\nDenim Dust Studio\n(Med Co., VCB)", "59 orders dominated by TikTok (21.4M) & Shopee (10.6M); WEB has VNPAY duplicate & J&T COD overdue.", "KEEP Shopee & TikTok for buyer acquisition; switch risky WEB COD & consolidate WEB gateways.", "EcomPay Gateway + MerchantQR: Honest note that VPBank complements (not replaces) marketplaces; wins WEB via itemized shipping/fee files & transparent MDR."],
            ["MCH-015\nTạp Hóa Cây Xoài\n(Micro HKD, VPBank)", "61 POS orders; suffers ORDER_MAPPING_ERROR (ORD-00219/220), TRANSFER_UNMATCHED, & ONEPAY chargeback.", "CHANGE_PROVIDER from static QR/manual transfer & third-party POS card to dynamic order-linked VPBank rails.", "MerchantQR (Dynamic) + SoftPOS (Tap to Phone): Eliminates mapping errors automatically; SoftPOS gives micro HKDs NFC card acceptance with 0 hardware CapEx."],
        ],
        col_widths=[1.75, 2.95, 2.9, 4.5],
        header_bg=VP_DARK,
        font_size=9.5,
    )
    _add_card(
        s8, 0.6, 5.15, 12.1, 1.65,
        "VPBank Strategic Value & §6.3 Disclosure Compliance",
        [
            "Mandatory Disclosure: VPBank fees & SLAs are not in the sandbox snapshot (read 2026-12-07); all comparison notes carry `[GIẢ ĐỊNH MINH HỌA — KHÔNG PHẢI BIỂU PHÍ VPBANK]` and never copy sandbox contract rates.",
            "Bank Business Impact: Shorter RM handling time, higher sticky SME CASA balances, lower merchant churn, and consent-gated verified cash-flow lending pipeline.",
        ],
        bg=AMBER_SOFT, border=AMBER_DARK, title_color=AMBER_DARK, body_size=10.8,
    )

    # ------------------------------------------------------------------
    # SLIDE 9: FINANCIAL BUSINESS CASE (SECTION 8.2 — CAPEX / OPEX / BENEFITS)
    # ------------------------------------------------------------------
    s9 = prs.slides.add_slide(blank)
    _add_header(
        s9,
        "8. Financial Metrics (Section 8.2)",
        "3-Year Business Case: CapEx, OpEx, & Quantified Benefits (Appendix B)",
        "Built strictly on Appendix B defaults (3-yr horizon, 12% discount rate, 1,760 hrs/FTE, Y1 20% / Y2 50% / Y3 80% adoption, 6 hrs/wk reconciliation).",
        9,
    )
    _add_card(
        s9, 0.6, 1.50, 5.85, 2.50,
        "Appendix B Binding Parameters & Cohort Assumptions",
        [
            "Horizon: 3 years post go-live | Discount rate: 12% / year | FTE: 1,760 hrs/yr.",
            "Current manual reconciliation: 6 hrs / merchant / week (312 hrs/merchant/yr).",
            "Illustrative VPBank Cohort [Assumption]: 5,000 target HKD/SME merchants -> Y1 1,000 (20%), Y2 2,500 (50%), Y3 4,000 (80%).",
            "Note: Sandbox synthetic data is NOT used as market size; figures below are labeled illustrative model assumptions.",
        ],
        bg=SLATE_BG, border=BORDER_GRAY, title_color=SLATE_NAVY, body_size=10.5,
    )
    _add_card(
        s9, 6.75, 1.50, 5.95, 2.50,
        "Investment & Value Drivers (Million VND)",
        [
            "CapEx (Year 0): 3,200M VND (Deterministic engine, VPBank API/QR connectors, Maker-Checker & PDPL compliance).",
            "Annual OpEx (Y1/Y2/Y3): 1,400M / 1,800M / 2,200M VND (Cloud infra, Gemini 3.5 Flash Lite tokens, L2 ops support).",
            "Bank Benefits / active merchant / yr: Low 2.7M | Base 4.3M | High 6.2M (RM cost-to-serve savings + CASA & fee uplift).",
            f"Merchant Productivity (Y3 Base): {fin['Base']['hrs_saved_y3']:,} hrs/yr saved (~{fin['Base']['ftes_saved_y3']} FTEs) across 4,000 merchants.",
        ],
        bg=VP_SOFT, border=VP_GREEN, title_color=VP_DARK, body_size=10.5,
    )
    base = fin["Base"]
    _add_table(
        s9, 0.6, 4.22, 12.1, 2.55,
        headers=["Base Case Cash Flow (Million VND)", "Year 0 (Build)", "Year 1 (20% · 1,000)", "Year 2 (50% · 2,500)", "Year 3 (80% · 4,000)", "3-Year Total"],
        rows=[
            ["CapEx (One-Time Build)", "3,200.0", "0.0", "0.0", "0.0", "3,200.0"],
            ["OpEx (Cloud, LLM, Support)", "0.0", "1,400.0", "1,800.0", "2,200.0", "5,400.0"],
            ["Expected Bank Benefits (RM + CASA + Fees)", "0.0", f"{base['benefits'][0]:,.1f}", f"{base['benefits'][1]:,.1f}", f"{base['benefits'][2]:,.1f}", f"{base['total_benefit']:,.1f}"],
            ["Net Cash Flow", "-3,200.0", f"{base['net_cf'][0]:+,.1f}", f"{base['net_cf'][1]:+,.1f}", f"{base['net_cf'][2]:+,.1f}", f"{base['total_benefit'] - base['total_cost']:+,.1f}"],
        ],
        col_widths=[3.4, 1.55, 1.85, 1.85, 1.85, 1.6],
        header_bg=SLATE_NAVY,
        font_size=10.2,
    )

    # ------------------------------------------------------------------
    # SLIDE 10: 3-YEAR ROI SCENARIOS & ROADMAP
    # ------------------------------------------------------------------
    s10 = prs.slides.add_slide(blank)
    _add_header(
        s10,
        "9. ROI Scenarios & Roadmap",
        "Low / Base / High 3-Year ROI (12% Discount Rate) & Phased Rollout",
        "Positive NPV and sub-2-year payback across all three scenarios, scaling from deterministic reconciliation to consented financing.",
        10,
    )
    _add_table(
        s10, 0.6, 1.55, 12.1, 2.35,
        headers=["Scenario (3-Yr)", "Bank Value / Merchant / Yr", "Total Cost (CapEx+OpEx)", "Total Bank Benefits", "Net Profit", "NPV (@12%)", "3-Yr ROI", "Payback"],
        rows=[
            [
                "Low (Conservative)",
                "2.7M VND",
                f"{fin['Low']['total_cost']:,.0f}M",
                f"{fin['Low']['total_benefit']:,.0f}M",
                f"{fin['Low']['total_benefit'] - fin['Low']['total_cost']:+,.0f}M",
                f"{fin['Low']['npv']:+,.0f}M",
                f"{fin['Low']['roi_pct']:.0f}%",
                fin["Low"]["payback"],
            ],
            [
                "Base (Expected)",
                "4.3M VND",
                f"{fin['Base']['total_cost']:,.0f}M",
                f"{fin['Base']['total_benefit']:,.0f}M",
                f"{fin['Base']['total_benefit'] - fin['Base']['total_cost']:+,.0f}M",
                f"{fin['Base']['npv']:+,.0f}M",
                f"{fin['Base']['roi_pct']:.0f}%",
                fin["Base"]["payback"],
            ],
            [
                "High (Upside)",
                "6.2M VND",
                f"{fin['High']['total_cost']:,.0f}M",
                f"{fin['High']['total_benefit']:,.0f}M",
                f"{fin['High']['total_benefit'] - fin['High']['total_cost']:+,.0f}M",
                f"{fin['High']['npv']:+,.0f}M",
                f"{fin['High']['roi_pct']:.0f}%",
                fin["High"]["payback"],
            ],
        ],
        col_widths=[1.85, 1.75, 1.75, 1.6, 1.35, 1.35, 1.2, 1.25],
        header_bg=VP_DARK,
        font_size=10.2,
    )

    phases = [
        ("Phase 1: Round 2 MVP (Now)", [
            "40 merchants / 2,400 orders reconciled (50/50 practice set).",
            "L1/L2 Maker-Checker, PDPL mask, Consent Gate, & Gemini Live/Fallback.",
        ], VP_SOFT, VP_GREEN),
        ("Phase 2: Pilot Integration (Y1)", [
            "Connect KiotViet/Sapo POS APIs & VPBank MerchantQR / NEOBiz.",
            "Auto-reconcile dynamic VietQR arrivals & carrier COD webhooks.",
        ], SLATE_BG, RGBColor(0x02, 0x84, 0xC7)),
        ("Phase 3: Consented Credit & Tax (Y2–Y3)", [
            "Merchant-consented cash-flow loans, marketplace payout advances, & overdrafts.",
            "Stage 8 clean revenue export aligned with Decree 70/2025 e-invoices.",
        ], AMBER_SOFT, AMBER_DARK),
    ]
    for i, (pt, pb, pbg, pbd) in enumerate(phases):
        _add_card(s10, 0.6 + i * 4.1, 4.20, 3.9, 2.55, pt, pb, bg=pbg, border=pbd, body_size=11.0)

    out_path = OUT_DIR / "H4B_Topic2_Project_Overview_RevAssure_AI.pptx"
    prs.save(out_path)
    return out_path


if __name__ == "__main__":
    p = build_pptx()
    print(f"Generated: {p}")
