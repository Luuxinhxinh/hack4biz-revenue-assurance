"""Generate high-resolution (300 DPI) As-Is and To-Be Business Flow swimlane diagrams."""

from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Polygon

OUT_DIR = Path(r"C:\Users\ADMIN\.gemini\antigravity\scratch\hack4biz-revenue-assurance\deliverables\03_Business_Flow_Diagram")
OUT_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams["font.family"] = "DejaVu Sans"


def draw_box(ax, x, y, w, h, title, body, fc="#FFFFFF", ec="#1E293B", title_color="#0F172A",
             body_color="#334155", lw=1.6, badge=None, badge_fc="#1E293B", title_fs=8.8, body_fs=7.4):
    box = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.002,rounding_size=0.010",
        facecolor=fc, edgecolor=ec, linewidth=lw, zorder=3
    )
    ax.add_patch(box)

    if badge:
        bw = min(w * 0.72, max(0.060, len(badge) * 0.0052 + 0.014))
        bh = 0.022
        bx = x + 0.008
        by = y + h - bh * 0.55
        bpatch = FancyBboxPatch(
            (bx, by), bw, bh,
            boxstyle="round,pad=0.002,rounding_size=0.007",
            facecolor=badge_fc, edgecolor="none", zorder=4
        )
        ax.add_patch(bpatch)
        ax.text(bx + bw / 2, by + bh / 2, badge, color="#FFFFFF", fontsize=6.6,
                fontweight="bold", ha="center", va="center", zorder=5)
        title_y = y + h - 0.024
    else:
        title_y = y + h - 0.016

    ax.text(x + w / 2, title_y, title, color=title_color, fontsize=title_fs,
            fontweight="bold", ha="center", va="top", zorder=4)
    ax.text(x + w / 2, title_y - 0.023, body, color=body_color, fontsize=body_fs,
            ha="center", va="top", linespacing=1.26, zorder=4)


def draw_diamond(ax, cx, cy, w, h, title, fc="#ECFDF5", ec="#008446", fs=8.2):
    pts = [(cx, cy + h / 2), (cx + w / 2, cy), (cx, cy - h / 2), (cx - w / 2, cy)]
    poly = Polygon(pts, closed=True, facecolor=fc, edgecolor=ec, linewidth=1.8, zorder=3)
    ax.add_patch(poly)
    ax.text(cx, cy, title, color="#064E3B", fontsize=fs, fontweight="bold",
            ha="center", va="center", linespacing=1.2, zorder=4)


def draw_arrow(ax, p1, p2, color="#334155", lw=1.4, label=None, label_pos=None,
               rad=0.0, ls="-", label_color="#1E293B"):
    arrow = FancyArrowPatch(
        p1, p2,
        connectionstyle=f"arc3,rad={rad}",
        arrowstyle="-|>,head_length=5.5,head_width=3.5",
        color=color, linewidth=lw, linestyle=ls, zorder=2
    )
    ax.add_patch(arrow)
    if label:
        lx, ly = label_pos if label_pos else ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2 + 0.014)
        ax.text(
            lx, ly, label, fontsize=7.2, fontweight="bold", color=label_color,
            ha="center", va="center", zorder=5,
            bbox=dict(boxstyle="round,pad=0.18", facecolor="#FFFFFF", edgecolor=color, linewidth=0.7, alpha=0.95)
        )


def draw_swimlane(ax, y_bot, height, label, header_fc="#1E293B", lane_fc="#F8FAFC"):
    lane = FancyBboxPatch(
        (0.012, y_bot), 0.976, height,
        boxstyle="round,pad=0.0,rounding_size=0.008",
        facecolor=lane_fc, edgecolor="#CBD5E1", linewidth=1.0, zorder=1
    )
    ax.add_patch(lane)
    hdr = FancyBboxPatch(
        (0.012, y_bot), 0.036, height,
        boxstyle="round,pad=0.0,rounding_size=0.008",
        facecolor=header_fc, edgecolor=header_fc, linewidth=1.0, zorder=2
    )
    ax.add_patch(hdr)
    ax.text(0.030, y_bot + height / 2, label, color="#FFFFFF", fontsize=8.8,
            fontweight="bold", rotation=90, ha="center", va="center", zorder=3)


def generate_as_is():
    fig, ax = plt.subplots(figsize=(19, 10.8), dpi=300)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor("#FFFFFF")

    # Title Banner
    ax.text(0.015, 0.968, "AS-IS BUSINESS FLOW — MANUAL OMNICHANNEL RECONCILIATION (VIETNAMESE HOUSEHOLD BUSINESS / SME)",
            fontsize=13.5, fontweight="bold", color="#0F172A", ha="left", va="center")
    ax.text(0.015, 0.942, "Baseline Order-to-Cash Stages 1-8 (Appendix C): Fragmented channels, manual ~6 hrs/week Excel VLOOKUP, late detection, & unrecovered leakage",
            fontsize=9.2, color="#475569", ha="left", va="center")

    # Swimlanes (top to bottom)
    draw_swimlane(ax, 0.72, 0.19, "1. SALES CHANNELS\n& CUSTOMERS", header_fc="#334155", lane_fc="#F8FAFC")
    draw_swimlane(ax, 0.44, 0.26, "2. MERCHANT OWNER /\nCASHIER (NO ACCOUNTANT)", header_fc="#0F172A", lane_fc="#FFFFFF")
    draw_swimlane(ax, 0.22, 0.20, "3. PROVIDERS, CARRIERS\n& MARKETPLACES", header_fc="#B45309", lane_fc="#FFFBEB")
    draw_swimlane(ax, 0.05, 0.15, "4. BANK STATEMENT\n& BANK RM SUPPORT", header_fc="#475569", lane_fc="#F1F5F9")

    # Lane 1 Nodes
    draw_box(ax, 0.065, 0.745, 0.175, 0.14,
             "Stage 1: Sell & Collect",
             "POS, Web, Shopee, TikTok,\nLazada, GrabFood, SFood.\nEach channel uses its own\norder IDs & fee rules.",
             fc="#EFF6FF", ec="#0284C7", badge="STAGE 1", badge_fc="#0284C7")
    draw_box(ax, 0.275, 0.745, 0.195, 0.14,
             "Multi-Rail Payment Capture",
             "Cash, VietQR, Card (OnePay),\nE-Wallet (MoMo/ZaloPay),\nBank Transfer, COD, Escrow.\nSome OMS order_id mislinked.",
             fc="#EFF6FF", ec="#0284C7", badge="CAPTURE", badge_fc="#0284C7")
    draw_box(ax, 0.765, 0.745, 0.205, 0.14,
             "Customer Friction Risk",
             "Unrefunded cancellations or\ndouble-charged orders go\nunnoticed -> consumer\ncomplaints & chargebacks.",
             fc="#FEF2F2", ec="#DC2626", badge="PAIN: CONSUMER", badge_fc="#DC2626")

    # Lane 2 Nodes (with clean horizontal gaps for arrows)
    draw_box(ax, 0.060, 0.470, 0.155, 0.195,
             "Stage 2: Daily Close",
             "Cashier counts till drawer;\nowner checks bank app.\nOnly cash & instant QR\nare checked same day.\nPersonal funds mixed.",
             fc="#FFFFFF", ec="#475569", badge="STAGE 2", badge_fc="#475569")
    draw_box(ax, 0.240, 0.470, 0.172, 0.195,
             "Stage 3: Excel VLOOKUP",
             "Weekly/monthly (~6 hrs/wk)\nmanual matching of OMS,\npayouts & bank lines.\nNo contract version check\n(e.g. MoMo 110->150 bps).",
             fc="#FEF2F2", ec="#DC2626", badge="PAIN: ~6 HRS/WK", badge_fc="#DC2626")
    draw_box(ax, 0.437, 0.470, 0.172, 0.195,
             "Stage 4: Spot Variance Late",
             "Mismatches found weeks late.\nMoney in transit (SLA)\nconfused with actual loss;\nbookkeeping fees/withholding\nomitted from AR.",
             fc="#FEF2F2", ec="#DC2626", badge="PAIN: FALSE ALARMS", badge_fc="#DC2626")
    draw_box(ax, 0.634, 0.470, 0.160, 0.195,
             "Stage 5-6: Ad-Hoc Hunt",
             "Owner texts Zalo groups,\ncalls carrier/gateway.\nEvidence assembled by hand;\nunclear who owns the fix.",
             fc="#FEF2F2", ec="#DC2626", badge="PAIN: ZALO / MANUAL", badge_fc="#DC2626")
    draw_box(ax, 0.819, 0.470, 0.158, 0.195,
             "Stage 7-8: Dropped & Tax Risk",
             "Open claims forgotten before\npayout recovery. Books\ndiverge from cash -> wrong\nrevenue & Decree 70 tax risk.",
             fc="#FEF2F2", ec="#DC2626", badge="PAIN: LEAKAGE", badge_fc="#DC2626")

    # Lane 3 Nodes
    draw_box(ax, 0.240, 0.242, 0.215, 0.145,
             "Lump-Sum Payout Batches",
             "Net settlement arrives without\norder breakdown; whitespace/typos\nin refs; period ad adjustments\n(-13.6M VND) confuse totals.",
             fc="#FFFBEB", ec="#D97706", badge="FRAGMENTED DATA", badge_fc="#D97706")
    draw_box(ax, 0.485, 0.242, 0.220, 0.145,
             "Carrier COD Delays & Holds",
             "Unlicensed COD carriers hold\nremittances past 7-day SLA;\nprovider holds & overcharges\nhidden inside net payouts.",
             fc="#FEF2F2", ec="#DC2626", badge="COUNTERPARTY RISK", badge_fc="#DC2626")

    # Lane 4 Nodes
    draw_box(ax, 0.240, 0.068, 0.285, 0.112,
             "Noisy Bank Statement Credits & Debits",
             "Mixes payouts, direct transfers without order IDs, interest,\nbank fees, & owner capital top-ups (BO SUNG VON).\nOwner cannot tell clean revenue from non-sales cash.",
             fc="#F8FAFC", ec="#475569", badge="BANK STATEMENT", badge_fc="#475569")
    draw_box(ax, 0.610, 0.068, 0.365, 0.112,
             "Bank RM & Support Blind Spot",
             "Bank sees only lump-sum credits, never order-level context.\nHelping merchants reconcile is manual & slow; cannot safely verify\nrevenue for cash-flow loans or recommend optimal payment rails.",
             fc="#FEF2F2", ec="#DC2626", badge="PAIN: HIGH COST-TO-SERVE", badge_fc="#DC2626")

    # Arrows
    draw_arrow(ax, (0.242, 0.815), (0.273, 0.815), color="#0284C7")
    draw_arrow(ax, (0.273, 0.785), (0.140, 0.668), color="#334155")
    draw_arrow(ax, (0.350, 0.743), (0.350, 0.390), color="#D97706")
    draw_arrow(ax, (0.472, 0.815), (0.763, 0.815), color="#DC2626", ls="--", label="Double charge / Unrefunded cancel")
    draw_arrow(ax, (0.217, 0.568), (0.238, 0.568), color="#334155")
    draw_arrow(ax, (0.326, 0.390), (0.326, 0.468), color="#D97706")
    draw_arrow(ax, (0.382, 0.182), (0.280, 0.468), color="#475569", rad=0.22)
    draw_arrow(ax, (0.414, 0.568), (0.435, 0.568), color="#DC2626")
    draw_arrow(ax, (0.595, 0.390), (0.523, 0.468), color="#DC2626")
    draw_arrow(ax, (0.611, 0.568), (0.632, 0.568), color="#DC2626")
    draw_arrow(ax, (0.796, 0.568), (0.817, 0.568), color="#DC2626")
    draw_arrow(ax, (0.745, 0.468), (0.795, 0.182), color="#DC2626", rad=-0.06, label="Manual Zalo/call escalation", label_pos=(0.825, 0.315))
    draw_arrow(ax, (0.898, 0.668), (0.898, 0.743), color="#DC2626", ls="--")

    # Legend
    ax.text(0.015, 0.018, "Legend:   [Blue] Channel/Capture   |   [Red] As-Is Bottleneck / Leakage / Compliance Risk   |   [Amber] Fragmented External Payouts   |   [Slate] Bank & Cash Records",
            fontsize=8.0, fontweight="bold", color="#334155", ha="left", va="center")

    fig.tight_layout(pad=0.3)
    out_path = OUT_DIR / "As_Is_Business_Flow.png"
    fig.savefig(out_path, dpi=300, bbox_inches="tight", facecolor="#FFFFFF")
    plt.close(fig)
    return out_path


def generate_to_be():
    fig, ax = plt.subplots(figsize=(20.5, 11.8), dpi=300)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    fig.patch.set_facecolor("#FFFFFF")

    # Title Banner
    ax.text(0.015, 0.972, "TO-BE BUSINESS FLOW — REVASSURE AI (NEURO-SYMBOLIC AGENT + HUMAN MAKER-CHECKER GOVERNANCE)",
            fontsize=13.5, fontweight="bold", color="#0F172A", ha="left", va="center")
    ax.text(0.015, 0.948, "End-to-End Automated Stages 3-7 for Household Businesses & SMEs: Deterministic Appendix A math, AI forensics, No-Action Wait gate, & L1/L2 Human Approval",
            fontsize=9.2, color="#008446", fontweight="bold", ha="left", va="center")

    # Swimlanes (top to bottom)
    draw_swimlane(ax, 0.76, 0.165, "1. DATA SOURCES &\nPDPL FIREWALL", header_fc="#1E293B", lane_fc="#F8FAFC")
    draw_swimlane(ax, 0.54, 0.20, "2. DETERMINISTIC\nRULES ENGINE", header_fc="#0284C7", lane_fc="#F0F9FF")
    draw_swimlane(ax, 0.30, 0.22, "3. AI AGENT LAYER\n(GEMINI + GUARDRAILS)", header_fc="#D97706", lane_fc="#FFFBEB")
    draw_swimlane(ax, 0.06, 0.22, "4. HUMAN APPROVAL,\nCONSENT & AUDIT", header_fc="#008446", lane_fc="#ECFDF5")

    # Lane 1: Sources & Firewall
    draw_box(ax, 0.062, 0.782, 0.255, 0.125,
             "Omnichannel Ingestion (Read-Only)",
             "OMS/POS, Payments, Refunds, COD Waybills,\nSettlements + Lines, Bank Statement, GL/AR,\nCash Drawer, Ops Tickets, Contracts & SLA.",
             fc="#FFFFFF", ec="#1E293B", badge="STAGE 1-2 INPUT", badge_fc="#1E293B")
    draw_box(ax, 0.355, 0.782, 0.285, 0.125,
             "PDPL Privacy & Tenant Isolation Firewall",
             "Law 91/2025/QH15 & Decree 356/2025/ND-CP:\nMask buyer names, phones & addresses before LLM/logs.\nStrict merchant_id scoping (zero cross-tenant leaks).",
             fc="#FEF2F2", ec="#DC2626", badge="PRIVACY GUARDRAIL", badge_fc="#DC2626")
    draw_box(ax, 0.680, 0.782, 0.295, 0.125,
             "Non-Sales & AML Signal Separator",
             "Separate Bank Interest (TRA LAI), Account Fees (PHI DV),\nPeriod Adjustments (unlinked ads), & Owner Top-Ups\n(BO SUNG VON) for AML visibility — never false sales.",
             fc="#EFF6FF", ec="#0284C7", badge="DETERMINISTIC", badge_fc="#0284C7")

    # Lane 2: Deterministic Engine
    draw_box(ax, 0.062, 0.562, 0.285, 0.155,
             "Appendix A Forecast Engine",
             "Apply effective-dated contracts (e.g. MoMo 110->150 bps),\ninteger bps rounding, & Card Rail check (Dom vs Int).\nCompute contractual_net_vnd & expected_payout_date\n(Holiday 02/09, Cutoff hour, SLA + 1-day Grace).",
             fc="#FFFFFF", ec="#0284C7", badge="DETERMINISTIC MATH", badge_fc="#0284C7")
    draw_box(ax, 0.382, 0.562, 0.290, 0.155,
             "5-Step Evidence-Based Matcher",
             "1) Bank E2E = Settlement ref; 2) TXN ID match;\n3) Strip() channel_order_ref; 4) Trust provider_order_ref\nover OMS order_id; 5) Cash drawer variance allocation.\nCompare Expected vs Payment vs Settlement vs Bank vs GL.",
             fc="#FFFFFF", ec="#0284C7", badge="DETERMINISTIC MATCH", badge_fc="#0284C7")
    draw_box(ax, 0.708, 0.562, 0.267, 0.155,
             "22-Code Classifier & Exposure",
             "Assign root_cause_code (22 taxonomy codes), is_exception,\nopen_exposure_vnd (+ short / - excess / 0 book-only),\nand owner team. Zero heuristics on wording or row order.",
             fc="#FFFFFF", ec="#0284C7", badge="ROOT CAUSE + AUDIT", badge_fc="#0284C7")

    # Lane 3: AI Agent Layer
    draw_box(ax, 0.060, 0.328, 0.212, 0.168,
             "No-Action Gate: IN_TRANSIT / NONE",
             "Within SLA + 1-day Grace (e.g. ORD-02186):\nis_exception = 0, exposure = 0.\nWait & monitor only — NO claim,\nNO chase, NO false loss booked.",
             fc="#F1F5F9", ec="#64748B", badge="NO ACTION / WAIT", badge_fc="#64748B")
    draw_box(ax, 0.300, 0.328, 0.222, 0.168,
             "P0 Customer-Money-First Triage",
             "Rank DUPLICATE_CAPTURE (ORD-00373)\n& CANCEL_NOT_REFUNDED first\n(consumer protection & SBV deadlines),\nthen At-Risk COD/Holds, Allocation, & Books.",
             fc="#FEF2F2", ec="#DC2626", badge="AI PRIORITY + P0", badge_fc="#DC2626")
    draw_box(ax, 0.550, 0.328, 0.210, 0.168,
             "AI Forensic & Fuzzy Match",
             "Gemini explains root cause in plain\nVietnamese/English for HKD owners;\nfuzzy-matches TRANSFER_UNMATCHED\n& reads ops_tickets; cites source IDs.",
             fc="#FFFBEB", ec="#D97706", badge="AI ACTS (EXPLAIN)", badge_fc="#D97706")
    draw_box(ax, 0.788, 0.328, 0.190, 0.168,
             "Draft Action & VPBank Advisor",
             "Drafts claim/refund/GL proposal\n(NEVER executes). Benchmarks channels\n& adds honest VPBank MerchantQR /\nSoftPOS / SmartPOS / EcomPay.",
             fc="#FFFBEB", ec="#D97706", badge="AI ACTS (PROPOSE)", badge_fc="#D97706")

    # Lane 4: Human Approval, Consent & Audit
    draw_diamond(ax, 0.145, 0.168, 0.148, 0.148,
                 "Amount > 1M VND\nOR Modifies\nGL / Books?",
                 fc="#FFFFFF", ec="#008446", fs=7.8)
    draw_box(ax, 0.258, 0.088, 0.162, 0.160,
             "L1 Single Approver",
             "1 named human approves\nclaims <= 1M VND without\nbook edits (e.g. ORD-00047\nJ&T COD 418,460 VND).",
             fc="#FFFFFF", ec="#008446", badge="HUMAN APPROVES L1", badge_fc="#008446")
    draw_box(ax, 0.445, 0.088, 0.175, 0.160,
             "L2 Dual Maker-Checker",
             "2 named approvers required\nfor > 1M VND OR any book/GL\nchange (e.g. ORD-00373\n922,807 VND & ORD-00219/220).",
             fc="#FEF2F2", ec="#DC2626", badge="HUMAN APPROVES L2", badge_fc="#DC2626")
    draw_box(ax, 0.645, 0.088, 0.150, 0.160,
             "Merchant Consent Gate",
             "Explicit opt-in logged\nbefore verified revenue\nfeeds VPBank credit,\nOD, or payout advances.",
             fc="#FFFFFF", ec="#008446", badge="CONSENT GATE", badge_fc="#008446")
    draw_box(ax, 0.820, 0.088, 0.158, 0.160,
             "Audit Trail & Dispatch",
             "Immutable log (records +\nAI rationale + approvers).\nMasked pack sent to\nCarrier / Gateway / NEOBiz.",
             fc="#F8FAFC", ec="#1E293B", badge="AUDIT & OUTPUT", badge_fc="#1E293B")

    # Flow Arrows
    draw_arrow(ax, (0.319, 0.844), (0.353, 0.844), color="#DC2626")
    draw_arrow(ax, (0.642, 0.844), (0.678, 0.844), color="#0284C7")
    draw_arrow(ax, (0.827, 0.780), (0.204, 0.719), color="#0284C7", rad=0.05)
    draw_arrow(ax, (0.349, 0.640), (0.380, 0.640), color="#0284C7")
    draw_arrow(ax, (0.674, 0.640), (0.706, 0.640), color="#0284C7")

    # Classifier to AI layer branches
    draw_arrow(ax, (0.755, 0.560), (0.170, 0.498), color="#64748B", rad=0.05,
               label="Within SLA+Grace / Clean", label_pos=(0.440, 0.528), label_color="#475569")
    draw_arrow(ax, (0.841, 0.560), (0.415, 0.498), color="#DC2626", rad=-0.04,
               label="Exception Detected", label_pos=(0.680, 0.528), label_color="#991B1B")

    # AI Layer flow
    draw_arrow(ax, (0.524, 0.412), (0.548, 0.412), color="#D97706")
    draw_arrow(ax, (0.762, 0.412), (0.786, 0.412), color="#D97706")

    # AI Proposal to Human Approval Gate
    draw_arrow(ax, (0.835, 0.326), (0.145, 0.244), color="#008446", rad=0.02,
               label="Proposed Actions Only (Zero Auto-Execution)", label_pos=(0.555, 0.295), label_color="#065F46")
    draw_arrow(ax, (0.219, 0.168), (0.256, 0.168), color="#008446", label="NO", label_pos=(0.237, 0.192), label_color="#065F46")
    draw_arrow(ax, (0.145, 0.094), (0.532, 0.086), color="#DC2626", rad=0.08,
               label="YES (>1M or Book Change)", label_pos=(0.340, 0.042), label_color="#991B1B")

    # Approved & Consent to Audit/Dispatch
    draw_arrow(ax, (0.422, 0.168), (0.443, 0.168), color="#008446", ls=":")
    draw_arrow(ax, (0.622, 0.168), (0.643, 0.168), color="#008446", ls=":")
    draw_arrow(ax, (0.797, 0.168), (0.818, 0.168), color="#008446")
    draw_arrow(ax, (0.900, 0.326), (0.900, 0.250), color="#008446", label="Channel Advisory", label_pos=(0.900, 0.288), label_color="#065F46")

    # No-Action wait straight to audit along top of Lane 4 gap (cleanly separated from YES arc)
    ax.plot([0.166, 0.166, 0.855, 0.855], [0.328, 0.274, 0.274, 0.252],
            color="#64748B", lw=1.4, ls="--", zorder=2)
    draw_arrow(ax, (0.855, 0.262), (0.855, 0.248), color="#64748B", ls="--")
    ax.text(0.260, 0.274, "Audit Wait State (No Chase / No Loss)", fontsize=7.1, fontweight="bold",
            color="#475569", ha="center", va="center", zorder=5,
            bbox=dict(boxstyle="round,pad=0.16", facecolor="#FFFFFF", edgecolor="#64748B", linewidth=0.7))

    # Legend
    ax.text(0.015, 0.015, "Legend:   [Blue] Deterministic Rules (Appendix A + 5-Step Match)   |   [Amber] AI Agent Acts (Explain / Fuzzy-Match / Draft / Advise)   |   [Green] Human Approval & Consent   |   [Red] Guardrail / P0 / L2 Maker-Checker   |   [Gray] No Action / Wait",
            fontsize=7.8, fontweight="bold", color="#334155", ha="left", va="center")

    fig.tight_layout(pad=0.3)
    out_path = OUT_DIR / "To_Be_Business_Flow.png"
    fig.savefig(out_path, dpi=300, bbox_inches="tight", facecolor="#FFFFFF")
    plt.close(fig)
    return out_path


if __name__ == "__main__":
    p1 = generate_as_is()
    p2 = generate_to_be()
    print(f"Generated: {p1}")
    print(f"Generated: {p2}")
