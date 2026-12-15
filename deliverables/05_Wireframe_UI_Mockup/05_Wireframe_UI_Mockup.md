# Deliverable 5: Wireframe / UI Mockup — RevAssure AI

**Competition:** Hack4Biz 2026 Season 1 — Round 2, Topic 2 (*AI Merchant Revenue Assurance Agent — VPBank*)  
**Implemented Frontend:** Next.js 15 (App Router, React 19, TypeScript, Tailwind CSS v4) in `mvp/frontend/`  
**Design System:** VPBank Emerald (`#008446` / `#006837` / `#e6f4ec`), Slate neutrals (`#f8fafc` / `#1e293b`), tabular numerals (`.tabular-nums`) for VND precision, and clear semantic badges (`P0` Crimson, `P1` Amber, `IN_TRANSIT` Neutral, `KEEP` Emerald).

---

## End-to-End Working Journey Map

```text
SCR-01 (Merchant Select + PDPL Banner) -> SCR-02 (Overview & AML Separation)
   -> SCR-03 (P0 Triage Queue + 4 Demo Quick-Jump) -> SCR-04 (Forensic Drawer / Appendix A)
   -> SCR-05 (L1/L2 Maker-Checker Approval) & SCR-06 (PDPL Consent Gate)
   -> SCR-07 (Channel Advisor & §6.3 VPBank Cards) + SCR-08 (AI Copilot & Masked Draft Sidebar)
```

---

## SCR-01: Global Header, Merchant Switcher, Navigation Tabs & PDPL Privacy Banner
- **Components:** `src/app/page.tsx, PrivacyToggleBanner.tsx`
- **Bound APIs:** `GET /api/merchants`
- **Purpose:** Provides tenant-scoped merchant selection across all 40 merchants (16 household businesses + 24 companies), 5 primary workflow tabs, a Demo Privacy Mask toggle (Law 91/2025/QH15), and a VI/EN language switch for AI and channel advisory.
- **Governance / UX Controls:** Strict merchant_id switching clears selected order, approval modal, and Copilot chat history so one merchant's data never appears under another.

```text
+-------------------------------------------------------------------------------------+
| [VP] Revenue Assurance & Đối soát dòng tiền      Hộ kinh doanh: [MCH-015 v]         |
| [Tổng quan] [Hàng đợi xử lý] [Đồng ý vốn & PDPL] [Nhật ký kiểm toán] [Tư vấn kênh] |
+-------------------------------------------------------------------------------------+
| [PDPL Privacy ON · Demo Mode] Tên/SĐT che [MASKED_BUYER]   [VI|EN] [Che PII: BẬT]   |
+-------------------------------------------------------------------------------------+
```

## SCR-02: Overview Dashboard & Non-Sales / AML Separation
- **Components:** `OverviewDashboard.tsx`
- **Bound APIs:** `GET /api/merchants/{id}/overview, GET /api/merchants/{id}/non-sales`
- **Purpose:** Delivers the Analyze capability: match rate %, GMV vs. contractual net vs. settled cash, effective fee %, average settlement speed (business days), open exposure ageing (0–7d, 8–30d, >30d), and explicit separation of non-sales credits (bank interest, fees, BO SUNG VON AML top-ups, and unlinked period adjustments).
- **Governance / UX Controls:** Never mixes owner capital top-ups (BO SUNG VON LUU DONG) or unlinked marketplace ad adjustments (-13.6M VND across dataset) into order-level match rates.

```text
+-------------------+-------------------+-------------------+-------------------+
| Tỷ lệ khớp: 85.0% | Thực nhận HĐ      | Rủi ro thất thoát | Tiền khách thừa   |
| 51/60 đơn sạch    | 44,800,000 đ      | +1,700,000 đ      | -922,807 đ (P0)   |
+-------------------+-------------------+-------------------+-------------------+
| Tuổi nợ (0-7d / 8-30d / >30d)         | Tiền ngoài bán hàng & Tín hiệu AML    |
| [===] 0-7d  [=====] 8-30d  [===] >30d | BO SUNG VON (AML), TRA LAI, PHI DV    |
+---------------------------------------+---------------------------------------+
```

## SCR-03: Priority Triage Queue (Customer-Money-First P0) & 4 Demo Quick-Jump Bar
- **Components:** `TriageQueue.tsx`
- **Bound APIs:** `GET /api/merchants/{id}/orders?only_exceptions=true|false`
- **Purpose:** Pins P0 Customer-Money-First exceptions (DUPLICATE_CAPTURE, CANCEL_NOT_REFUNDED) to the top above P1 At-Risk receivables and P3 Bookkeeping-only items, with 4 one-click Quick-Jump buttons for mandatory demonstration situations.
- **Governance / UX Controls:** Default PII masking applied on every row; IN_TRANSIT orders are excluded from exceptions when 'Chỉ hiện ngoại lệ' is checked.

```text
+--------------------------------------------------------------------------+
| Quick-Jump Demo: [ORD-00047 COD] [ORD-00373 P0] [ORD-02186 Wait] [00219] |
| Filter: [x] Chỉ hiện ngoại lệ                                            |
+----------+-------+---------------------+-------------+-------------------+
| Mã đơn   | Mức   | Nguyên nhân         | Lệch mở     | Duyệt             |
| ORD-00373| [P0]  | DUPLICATE_CAPTURE   | -922,807 đ  | L2 Maker-Checker  |
| ORD-00047| [P1]  | COD_NOT_REMITTED    | +418,460 đ  | L1 Single         |
+----------+-------+---------------------+-------------+-------------------+
```

## SCR-04: Order Forensic Drawer (Appendix A Breakdown & No-Action Wait Gate)
- **Components:** `ForensicDrawer.tsx`
- **Bound APIs:** `GET /api/merchants/{id}/orders/{order_id}`
- **Purpose:** Slide-over evidence panel displaying PDPL privacy notice, Appendix A fee/commission/withholding breakdown, expected payout & grace deadline dates, linked audit IDs (CTR/PAY/STL/BNK/SHP/JNL/TKT), and 'Tạo đề xuất xử lý' trigger.
- **Governance / UX Controls:** For IN_TRANSIT (ORD-02186) and NONE, the proposal button is visibly disabled and backed by HTTP 409 Conflict on the backend.

```text
+--------------------------------------------------+
| ORD-02186  [NONE] [IN_TRANSIT]             [Đóng]|
| [PDPL Notice: Thông tin người mua đã ẩn danh]    |
| Expected: 2026-12-02 · Grace: 2026-12-03         |
| GMV -> Processing Fee -> Contractual Net: 120,990|
| Audit IDs: [CTR-0210] [SHP-000136]               |
| [Chờ — Chưa cần xử lý (IN_TRANSIT)]              |
|           [Đóng]  [Tạo đề xuất xử lý (DISABLED)] |
+--------------------------------------------------+
```

## SCR-05: L1 / L2 Maker-Checker Approval Modal
- **Components:** `ApprovalModal.tsx`
- **Bound APIs:** `POST /api/merchants/{id}/approvals, POST /api/merchants/{id}/approvals/{pid}/approve`
- **Purpose:** Enforces §6.4 Proposal-Only governance: routes <= 1,000,000 VND non-book claims to L1 Single Named Approver (ORD-00047) and > 1,000,000 VND OR any book/GL edit to L2 Dual Maker-Checker (ORD-00373, ORD-00219/220, ORD-01801).
- **Governance / UX Controls:** Never executes refunds or GL postings automatically; every transition writes an immutable UTC+7 record into audit_logs.

```text
+--------------------------------------------------+
| Phê duyệt đề xuất · ORD-00373 (PROPOSAL_ONLY)    |
| Cấp duyệt: [L2 MAKER-CHECKER (Sửa sổ GL 3387)]   |
| Bước 1 (Maker):   [Nguyen Maker]   [✓ Đã duyệt]  |
| Bước 2 (Checker): [Tran Checker ]  [Phê duyệt L2]|
| * Backend trả 403 nếu Checker trùng tên Maker    |
+--------------------------------------------------+
```

## SCR-06: PDPL Merchant Consent Gate & Financing Readiness
- **Components:** `ConsentModal.tsx`
- **Bound APIs:** `POST /api/merchants/{id}/consent, GET /api/merchants/{id}/financing-readiness`
- **Purpose:** Locks verified revenue metrics behind an explicit opt-in consent gate (HTTP 403 Consent Required until granted), displaying exact sharing scope and zero buyer PII before exposing credit-readiness metrics to VPBank RMs.
- **Governance / UX Controls:** Records consent_id (CNS-*), scope, purpose, granted_by, and timestamp in both merchant_consents and audit_logs.

```text
+--------------------------------------------------+
| Chia sẻ dữ liệu vốn & Kiểm soát đồng ý (PDPL)    |
| [x] Tôi đồng ý chia sẻ chỉ số doanh thu xác minh |
|     (không kèm thông tin cá nhân người mua)      |
| Người xác nhận: [Chủ hộ MCH-015] [Xác nhận]      |
+--------------------------------------------------+
| Sau khi đồng ý -> Mở khóa: Match Rate, Net VND   |
+--------------------------------------------------+
```

## SCR-07: Channel Advisor & Honest §6.3 VPBank Comparison Cards
- **Components:** `ChannelAdvisorView.tsx, VpbankComparisonCard.tsx`
- **Bound APIs:** `GET /api/merchants/{id}/channels?language=vi|en&use_ai_summary=true|false`
- **Purpose:** Benchmarks every payment rail (orders, GMV, match rate, effective fee %, settlement speed, open exposure), issues KEEP / CHANGE_PROVIDER / ADD / DROP recommendations, and pairs non-VPBank setups with closest VPBank products (MerchantQR, SoftPOS, POS/SmartPOS, EcomPay Gateway).
- **Governance / UX Controls:** Never reuses sandbox contract fees for VPBank (uses_sandbox_contract_fee=false) and keeps marketplace rankings honest (KEEP Shopee/TikTok on MCH-011).

```text
+-----------------------------------------------------------------------+
| Phân tích hiệu quả kênh — Organic Góc Bếp   [Mode: live] [Tóm tắt AI] |
+-----------------------------------------------------------------------+
| Kênh·NCC      | Đơn | GMV       | Khớp  | Phí   | Tốc độ | Lệch mở    |
| WEB · JNT COD | 6   | 1,158,000 | 83.3% | 7.39% | 7.0 BD | +418,460 đ |
| [CHANGE_PROVIDER] Rủi ro đối tác COD cao -> chuyển QR/trả trước       |
+-----------------------------------------------------------------------+
| Phương án thay thế VPBank (§6.3) [GIẢ ĐỊNH MINH HỌA — KHÔNG PHẢI...] |
| +-----------------------------+  +----------------------------------+ |
| | VPBank MerchantQR           |  | VPBank EcomPay Gateway           | |
| | QR động chống nhầm mã đơn   |  | Gom WEB thẻ/ví/QR + idempotent   | |
| +-----------------------------+  +----------------------------------+ |
+-----------------------------------------------------------------------+
```

## SCR-08: RevAssure AI Agent Sidebar (Copilot Chat & Order Explainer / Draft Claim)
- **Components:** `CopilotChat.tsx, AiExplainPanel.tsx`
- **Bound APIs:** `POST /api/merchants/{id}/chat, POST /orders/{oid}/explain, POST /orders/{oid}/draft-claim`
- **Purpose:** Persistent right-hand AI workspace with 2 tabs: (1) Tenant-scoped Copilot Chat with bilingual auto-matching, starter chips, citations, and refusal banners; (2) Order Explainer & Masked Claim Drafter synced to the active order.
- **Governance / UX Controls:** Clears chat state on merchant switch; blocks draft-claim on IN_TRANSIT; displays live vs. fallback mode transparently.

```text
+-----------------------------------+
| RevAssure AI Agent  [Gemini+Guard]|
| [Copilot Chat] [Giải thích & Nháp]|
+-----------------------------------+
| Phạm vi: MCH-018     [PII Masked] |
| Chip: [Đơn giữ tiền khách?]       |
| +-------------------------------+ |
| | [Guardrail Refusal]           | |
| | PROPOSAL_ONLY_POLICY          | |
| | Citations: [ORD-00047]        | |
| +-------------------------------+ |
| [Nhập câu hỏi (VI/EN)...]  [Gửi]  |
+-----------------------------------+
```
