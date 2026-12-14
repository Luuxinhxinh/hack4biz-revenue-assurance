"""Generate Deliverable 5: Wireframe / UI Mockup (.md + .docx) matching the implemented Next.js MVP."""

from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))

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

OUT_DIR = REPO_ROOT / "deliverables" / "05_Wireframe_UI_Mockup"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SCREENS = [
    {
        "id": "SCR-01",
        "title": "Global Header, Merchant Switcher, Navigation Tabs & PDPL Privacy Banner",
        "components": "src/app/page.tsx, PrivacyToggleBanner.tsx",
        "apis": "GET /api/merchants",
        "purpose": "Provides tenant-scoped merchant selection across all 40 merchants (16 household businesses + 24 companies), 5 primary workflow tabs, a Demo Privacy Mask toggle (Law 91/2025/QH15), and a VI/EN language switch for AI and channel advisory.",
        "wireframe": (
            "+-------------------------------------------------------------------------------------+\n"
            "| [VP] Revenue Assurance & Đối soát dòng tiền      Hộ kinh doanh: [MCH-015 v]         |\n"
            "| [Tổng quan] [Hàng đợi xử lý] [Đồng ý vốn & PDPL] [Nhật ký kiểm toán] [Tư vấn kênh] |\n"
            "+-------------------------------------------------------------------------------------+\n"
            "| [PDPL Privacy ON · Demo Mode] Tên/SĐT che [MASKED_BUYER]   [VI|EN] [Che PII: BẬT]   |\n"
            "+-------------------------------------------------------------------------------------+"
        ),
        "controls": "Strict merchant_id switching clears selected order, approval modal, and Copilot chat history so one merchant's data never appears under another.",
    },
    {
        "id": "SCR-02",
        "title": "Overview Dashboard & Non-Sales / AML Separation",
        "components": "OverviewDashboard.tsx",
        "apis": "GET /api/merchants/{id}/overview, GET /api/merchants/{id}/non-sales",
        "purpose": "Delivers the Analyze capability: match rate %, GMV vs. contractual net vs. settled cash, effective fee %, average settlement speed (business days), open exposure ageing (0–7d, 8–30d, >30d), and explicit separation of non-sales credits (bank interest, fees, BO SUNG VON AML top-ups, and unlinked period adjustments).",
        "wireframe": (
            "+-------------------+-------------------+-------------------+-------------------+\n"
            "| Tỷ lệ khớp: 85.0% | Thực nhận HĐ      | Rủi ro thất thoát | Tiền khách thừa   |\n"
            "| 51/60 đơn sạch    | 44,800,000 đ      | +1,700,000 đ      | -922,807 đ (P0)   |\n"
            "+-------------------+-------------------+-------------------+-------------------+\n"
            "| Tuổi nợ (0-7d / 8-30d / >30d)         | Tiền ngoài bán hàng & Tín hiệu AML    |\n"
            "| [===] 0-7d  [=====] 8-30d  [===] >30d | BO SUNG VON (AML), TRA LAI, PHI DV    |\n"
            "+---------------------------------------+---------------------------------------+"
        ),
        "controls": "Never mixes owner capital top-ups (BO SUNG VON LUU DONG) or unlinked marketplace ad adjustments (-13.6M VND across dataset) into order-level match rates.",
    },
    {
        "id": "SCR-03",
        "title": "Priority Triage Queue (Customer-Money-First P0) & 4 Demo Quick-Jump Bar",
        "components": "TriageQueue.tsx",
        "apis": "GET /api/merchants/{id}/orders?only_exceptions=true|false",
        "purpose": "Pins P0 Customer-Money-First exceptions (DUPLICATE_CAPTURE, CANCEL_NOT_REFUNDED) to the top above P1 At-Risk receivables and P3 Bookkeeping-only items, with 4 one-click Quick-Jump buttons for mandatory demonstration situations.",
        "wireframe": (
            "+--------------------------------------------------------------------------+\n"
            "| Quick-Jump Demo: [ORD-00047 COD] [ORD-00373 P0] [ORD-02186 Wait] [00219] |\n"
            "| Filter: [x] Chỉ hiện ngoại lệ                                            |\n"
            "+----------+-------+---------------------+-------------+-------------------+\n"
            "| Mã đơn   | Mức   | Nguyên nhân         | Lệch mở     | Duyệt             |\n"
            "| ORD-00373| [P0]  | DUPLICATE_CAPTURE   | -922,807 đ  | L2 Maker-Checker  |\n"
            "| ORD-00047| [P1]  | COD_NOT_REMITTED    | +418,460 đ  | L1 Single         |\n"
            "+----------+-------+---------------------+-------------+-------------------+"
        ),
        "controls": "Default PII masking applied on every row; IN_TRANSIT orders are excluded from exceptions when 'Chỉ hiện ngoại lệ' is checked.",
    },
    {
        "id": "SCR-04",
        "title": "Order Forensic Drawer (Appendix A Breakdown & No-Action Wait Gate)",
        "components": "ForensicDrawer.tsx",
        "apis": "GET /api/merchants/{id}/orders/{order_id}",
        "purpose": "Slide-over evidence panel displaying PDPL privacy notice, Appendix A fee/commission/withholding breakdown, expected payout & grace deadline dates, linked audit IDs (CTR/PAY/STL/BNK/SHP/JNL/TKT), and 'Tạo đề xuất xử lý' trigger.",
        "wireframe": (
            "+--------------------------------------------------+\n"
            "| ORD-02186  [NONE] [IN_TRANSIT]             [Đóng]|\n"
            "| [PDPL Notice: Thông tin người mua đã ẩn danh]    |\n"
            "| Expected: 2026-12-02 · Grace: 2026-12-03         |\n"
            "| GMV -> Processing Fee -> Contractual Net: 120,990|\n"
            "| Audit IDs: [CTR-0210] [SHP-000136]               |\n"
            "| [Chờ — Chưa cần xử lý (IN_TRANSIT)]              |\n"
            "|           [Đóng]  [Tạo đề xuất xử lý (DISABLED)] |\n"
            "+--------------------------------------------------+"
        ),
        "controls": "For IN_TRANSIT (ORD-02186) and NONE, the proposal button is visibly disabled and backed by HTTP 409 Conflict on the backend.",
    },
    {
        "id": "SCR-05",
        "title": "L1 / L2 Maker-Checker Approval Modal",
        "components": "ApprovalModal.tsx",
        "apis": "POST /api/merchants/{id}/approvals, POST /api/merchants/{id}/approvals/{pid}/approve",
        "purpose": "Enforces §6.4 Proposal-Only governance: routes <= 1,000,000 VND non-book claims to L1 Single Named Approver (ORD-00047) and > 1,000,000 VND OR any book/GL edit to L2 Dual Maker-Checker (ORD-00373, ORD-00219/220, ORD-01801).",
        "wireframe": (
            "+--------------------------------------------------+\n"
            "| Phê duyệt đề xuất · ORD-00373 (PROPOSAL_ONLY)    |\n"
            "| Cấp duyệt: [L2 MAKER-CHECKER (Sửa sổ GL 3387)]   |\n"
            "| Bước 1 (Maker):   [Nguyen Maker]   [✓ Đã duyệt]  |\n"
            "| Bước 2 (Checker): [Tran Checker ]  [Phê duyệt L2]|\n"
            "| * Backend trả 403 nếu Checker trùng tên Maker    |\n"
            "+--------------------------------------------------+"
        ),
        "controls": "Never executes refunds or GL postings automatically; every transition writes an immutable UTC+7 record into audit_logs.",
    },
    {
        "id": "SCR-06",
        "title": "PDPL Merchant Consent Gate & Financing Readiness",
        "components": "ConsentModal.tsx",
        "apis": "POST /api/merchants/{id}/consent, GET /api/merchants/{id}/financing-readiness",
        "purpose": "Locks verified revenue metrics behind an explicit opt-in consent gate (HTTP 403 Consent Required until granted), displaying exact sharing scope and zero buyer PII before exposing credit-readiness metrics to VPBank RMs.",
        "wireframe": (
            "+--------------------------------------------------+\n"
            "| Chia sẻ dữ liệu vốn & Kiểm soát đồng ý (PDPL)    |\n"
            "| [x] Tôi đồng ý chia sẻ chỉ số doanh thu xác minh |\n"
            "|     (không kèm thông tin cá nhân người mua)      |\n"
            "| Người xác nhận: [Chủ hộ MCH-015] [Xác nhận]      |\n"
            "+--------------------------------------------------+\n"
            "| Sau khi đồng ý -> Mở khóa: Match Rate, Net VND   |\n"
            "+--------------------------------------------------+"
        ),
        "controls": "Records consent_id (CNS-*), scope, purpose, granted_by, and timestamp in both merchant_consents and audit_logs.",
    },
    {
        "id": "SCR-07",
        "title": "Channel Advisor & Honest §6.3 VPBank Comparison Cards",
        "components": "ChannelAdvisorView.tsx, VpbankComparisonCard.tsx",
        "apis": "GET /api/merchants/{id}/channels?language=vi|en&use_ai_summary=true|false",
        "purpose": "Benchmarks every payment rail (orders, GMV, match rate, effective fee %, settlement speed, open exposure), issues KEEP / CHANGE_PROVIDER / ADD / DROP recommendations, and pairs non-VPBank setups with closest VPBank products (MerchantQR, SoftPOS, POS/SmartPOS, EcomPay Gateway).",
        "wireframe": (
            "+-----------------------------------------------------------------------+\n"
            "| Phân tích hiệu quả kênh — Organic Góc Bếp   [Mode: live] [Tóm tắt AI] |\n"
            "+-----------------------------------------------------------------------+\n"
            "| Kênh·NCC      | Đơn | GMV       | Khớp  | Phí   | Tốc độ | Lệch mở    |\n"
            "| WEB · JNT COD | 6   | 1,158,000 | 83.3% | 7.39% | 7.0 BD | +418,460 đ |\n"
            "| [CHANGE_PROVIDER] Rủi ro đối tác COD cao -> chuyển QR/trả trước       |\n"
            "+-----------------------------------------------------------------------+\n"
            "| Phương án thay thế VPBank (§6.3) [GIẢ ĐỊNH MINH HỌA — KHÔNG PHẢI...] |\n"
            "| +-----------------------------+  +----------------------------------+ |\n"
            "| | VPBank MerchantQR           |  | VPBank EcomPay Gateway           | |\n"
            "| | QR động chống nhầm mã đơn   |  | Gom WEB thẻ/ví/QR + idempotent   | |\n"
            "| +-----------------------------+  +----------------------------------+ |\n"
            "+-----------------------------------------------------------------------+"
        ),
        "controls": "Never reuses sandbox contract fees for VPBank (uses_sandbox_contract_fee=false) and keeps marketplace rankings honest (KEEP Shopee/TikTok on MCH-011).",
    },
    {
        "id": "SCR-08",
        "title": "RevAssure AI Agent Sidebar (Copilot Chat & Order Explainer / Draft Claim)",
        "components": "CopilotChat.tsx, AiExplainPanel.tsx",
        "apis": "POST /api/merchants/{id}/chat, POST /orders/{oid}/explain, POST /orders/{oid}/draft-claim",
        "purpose": "Persistent right-hand AI workspace with 2 tabs: (1) Tenant-scoped Copilot Chat with bilingual auto-matching, starter chips, citations, and refusal banners; (2) Order Explainer & Masked Claim Drafter synced to the active order.",
        "wireframe": (
            "+-----------------------------------+\n"
            "| RevAssure AI Agent  [Gemini+Guard]|\n"
            "| [Copilot Chat] [Giải thích & Nháp]|\n"
            "+-----------------------------------+\n"
            "| Phạm vi: MCH-018     [PII Masked] |\n"
            "| Chip: [Đơn giữ tiền khách?]       |\n"
            "| +-------------------------------+ |\n"
            "| | [Guardrail Refusal]           | |\n"
            "| | PROPOSAL_ONLY_POLICY          | |\n"
            "| | Citations: [ORD-00047]        | |\n"
            "| +-------------------------------+ |\n"
            "| [Nhập câu hỏi (VI/EN)...]  [Gửi]  |\n"
            "+-----------------------------------+"
        ),
        "controls": "Clears chat state on merchant switch; blocks draft-claim on IN_TRANSIT; displays live vs. fallback mode transparently.",
    },
]


def build_markdown() -> Path:
    lines: list[str] = [
        "# Deliverable 5: Wireframe / UI Mockup — RevAssure AI",
        "",
        "**Competition:** Hack4Biz 2026 Season 1 — Round 2, Topic 2 (*AI Merchant Revenue Assurance Agent — VPBank*)  ",
        "**Implemented Frontend:** Next.js 15 (App Router, React 19, TypeScript, Tailwind CSS v4) in `mvp/frontend/`  ",
        "**Design System:** VPBank Emerald (`#008446` / `#006837` / `#e6f4ec`), Slate neutrals (`#f8fafc` / `#1e293b`), tabular numerals (`.tabular-nums`) for VND precision, and clear semantic badges (`P0` Crimson, `P1` Amber, `IN_TRANSIT` Neutral, `KEEP` Emerald).",
        "",
        "---",
        "",
        "## End-to-End Working Journey Map",
        "",
        "```text",
        "SCR-01 (Merchant Select + PDPL Banner) -> SCR-02 (Overview & AML Separation)",
        "   -> SCR-03 (P0 Triage Queue + 4 Demo Quick-Jump) -> SCR-04 (Forensic Drawer / Appendix A)",
        "   -> SCR-05 (L1/L2 Maker-Checker Approval) & SCR-06 (PDPL Consent Gate)",
        "   -> SCR-07 (Channel Advisor & §6.3 VPBank Cards) + SCR-08 (AI Copilot & Masked Draft Sidebar)",
        "```",
        "",
        "---",
        "",
    ]

    for s in SCREENS:
        lines.extend([
            f"## {s['id']}: {s['title']}",
            f"- **Components:** `{s['components']}`",
            f"- **Bound APIs:** `{s['apis']}`",
            f"- **Purpose:** {s['purpose']}",
            f"- **Governance / UX Controls:** {s['controls']}",
            "",
            "```text",
            s["wireframe"],
            "```",
            "",
        ])

    md_path = OUT_DIR / "05_Wireframe_UI_Mockup.md"
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return md_path


def build_docx() -> Path:
    doc = init_document("Deliverable 5 — Wireframe / UI Mockup | RevAssure AI")
    add_cover_page(
        doc,
        doc_tag="Hack4Biz 2026 Season 1 — Round 2, Topic 2 (Deliverable 5)",
        title="Wireframe & UI Mockup Specification",
        subtitle="RevAssure AI — 8 Key Screens of the End-to-End Revenue Assurance & VPBank Advisory Journey",
        meta_rows=[
            ("Frontend Stack", "Next.js 15 (App Router), React 19, TypeScript, Tailwind CSS v4 (mvp/frontend/)"),
            ("Design System", "VPBank Emerald (#008446 / #006837), Slate neutrals, tabular-nums VND alignment"),
            ("Primary Personas", "Vietnamese Household Business Owners (no accountant), SME Owners, Finance Staff, VPBank RMs"),
            ("Automated UI Tests", "11/11 Vitest + React Testing Library passing (luu_core.test.tsx + duong_ai.test.tsx)"),
            ("Production Build", "Verified clean via `npm run build` (zero TypeScript/ESLint errors)"),
        ],
    )

    add_h1(doc, "1. User Journey & Component-to-API Architecture")
    add_para(
        doc,
        "The RevAssure AI interface is organized into a 12-column responsive layout: a 9-column main workspace with 5 clear tabs "
        "(Tổng quan, Hàng đợi xử lý, Đồng ý vốn & PDPL, Nhật ký kiểm toán, Tư vấn kênh & VPBank) paired with a persistent 3-column "
        "RevAssure AI Agent sidebar (Copilot Chat + Order Explainer & Masked Claim Drafter) and a top PDPL Privacy & VI/EN Language bar.",
    )
    add_styled_table(
        doc,
        headers=["Screen ID", "Screen Name", "Implemented Components", "Live FastAPI Endpoints"],
        rows=[[s["id"], s["title"], s["components"], s["apis"]] for s in SCREENS],
        col_widths=[0.75, 2.05, 1.95, 2.15],
        header_bg="008446",
        font_size=8.2,
    )

    add_h1(doc, "2. Screen-by-Screen Wireframe Blueprints & Controls")
    for s in SCREENS:
        add_h2(doc, f"{s['id']} — {s['title']}")
        add_bullet(doc, s["components"], bold_prefix="Components: ")
        add_bullet(doc, s["apis"], bold_prefix="Bound APIs: ")
        add_bullet(doc, s["purpose"], bold_prefix="User Goal: ")
        add_bullet(doc, s["controls"], bold_prefix="Governance / Guardrail: ")
        add_callout(doc, title=f"Wireframe Layout ({s['id']})", body=s["wireframe"], border_hex="1E293B", bg_hex="F8FAFC")

    docx_path = OUT_DIR / "H4B_Topic2_Wireframe_UI_Mockup_RevAssure_AI.docx"
    doc.save(docx_path)
    return docx_path


if __name__ == "__main__":
    p_md = build_markdown()
    p_docx = build_docx()
    print(f"Generated: {p_md}")
    print(f"Generated: {p_docx}")
