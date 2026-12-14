# RevAssure AI — Kiến trúc MVP, Các Ca Đặc Biệt Đã Kiểm Chứng & Kế Hoạch 2 Dev Song Song (v2.2)

**Cuộc thi:** Hack4Biz 2026 Mùa 1 — Vòng 2, Chủ đề 2 (*AI Merchant Revenue Assurance Agent – VPBank*)  
**Phân khúc trọng tâm:** Hộ kinh doanh Việt Nam bán đa kênh không có kế toán chuyên trách, đồng thời chạy trọn vẹn trên toàn bộ **40 cửa hàng / 2.400 đơn hàng** (`01/09/2026` – `02/12/2026`, mốc chốt số liệu `2026-12-02 23:59:59 +07:00`).  
**Công nghệ sử dụng:** **Next.js (App Router, TypeScript, Tailwind CSS)** + **Python FastAPI (Bộ máy đối soát chuẩn xác + SQLite kép)** + **Gemini API** (`gemini-2.5-flash` qua `google-genai`, kèm chế độ dự phòng tự động khi mất mạng).  
**Tài liệu đã đồng bộ sẵn trong `deliverables/`:** **Deliverable 2 (`BRD.docx`)**, **Deliverable 3 (`Sơ đồ luồng nghiệp vụ As-Is & To-Be`)**, và **Deliverable 4 (`Use Cases & User Stories`)**.

---

## 1. Cấu trúc thư mục mã nguồn MVP (`mvp/`)

Toàn bộ mã nguồn ứng dụng chạy thực tế nằm gọn trong `mvp/`, tuyệt đối không sửa đổi dữ liệu gốc chỉ-đọc ở `dataset/` và `source_materials/`:

```text
hack4biz-revenue-assurance/
├── dataset/                                  # Dữ liệu gốc chỉ-đọc (CSV + revenue_assurance.sqlite)
├── deliverables/
│   ├── 01_Project_Overview/                  # Deliverable 1 (Slide .pptx <= 10 trang + tính ROI Phụ lục B)
│   ├── 02_BRD/                               # ĐÃ XONG: H4B_Topic2_BRD_RevAssure_AI.docx
│   ├── 03_Business_Flow_Diagram/             # ĐÃ XONG: Sơ đồ As-Is & To-Be (PNG + Mermaid + MD)
│   ├── 04_Use_Cases_and_User_Stories/        # ĐÃ XONG: UC-01..10 & US-01..18 (DOCX + MD)
│   ├── 05_Wireframe_UI_Mockup/               # Deliverable 5 (Ảnh màn hình giao diện kèm chú thích)
│   ├── 06_Sequence_Diagram/                  # Deliverable 6 (Sơ đồ tuần tự User / Web / API / Engine / AI / DB)
│   ├── 07_API_Specification/                 # Deliverable 7 (Khớp 1:1 với OpenAPI của FastAPI)
│   ├── 08_Prompt_Engineering_Document/       # Deliverable 8 (Khớp 1:1 với mvp/backend/app/agent/prompts.py)
│   └── 11_Video_Demo/                        # Deliverable 11 (Kịch bản & Video Demo 3-5 phút)
└── mvp/
    ├── backend/
    │   ├── app/
    │   │   ├── engine/                       # Tầng 1: Tính toán & đối soát 100% theo luật (AI không tự tính tiền)
    │   │   │   ├── calendar.py               # Lịch T2-T6, trừ lễ 02/09/2026, giờ cutoff, SLA + 1 ngày ân hạn
    │   │   │   ├── contracts.py              # Hợp đồng theo ngày hiệu lực (MoMo 110->150 bps), làm tròn VND, tuyến thẻ
    │   │   │   ├── matcher.py                # Nối dữ liệu 5 bước, tin provider_order_ref, ghép chuyển khoản & thiếu quỹ
    │   │   │   ├── classifier.py             # Phân loại đơn trị 16 bậc cho 22 mã nguyên nhân + tính số tiền lệch
    │   │   │   ├── non_sales.py              # Tách lãi ngân hàng, phí tài khoản, vốn bổ sung (AML) & adjustment theo kỳ
    │   │   │   └── channel_advisor.py        # [Dương (Dev B)] Chỉ số theo kênh + tư vấn giải pháp VPBank (§6.3)
    │   │   ├── governance/                   # [Lưu (Dev A)] Tầng 2: Chốt chặn bảo vệ người dùng bắt buộc (§6.4)
    │   │   │   ├── pii_masker.py             # Che tên, SĐT, địa chỉ khách mua hàng theo Luật BVDLCN 91/2025/QH15
    │   │   │   ├── tenant_guard.py           # Khóa chặt dữ liệu theo từng merchant_id, cấm xem chéo quán
    │   │   │   ├── approval.py               # Duyệt 1 người (L1) vs 2 người (L2 Maker-Checker khi >1M hoặc sửa sổ)
    │   │   │   └── consent.py                # Cổng xin phép chủ quán trước khi dùng doanh thu xét vay vốn
    │   │   ├── agent/                        # [Dương (Dev B)] Tầng 3: AI giải thích & tư vấn có kiểm soát
    │   │   │   ├── prompts.py                # Nguồn chuẩn duy nhất dùng để xuất Deliverable 8 (Prompt Doc)
    │   │   │   └── llm_service.py            # Kết nối Gemini 2.5 Flash + kiểm tra trích dẫn + fallback offline
    │   │   ├── api/                          # Chia đôi router để 2 người code song song không đụng file
    │   │   │   ├── routes_core.py            # [Lưu (Dev A)] Tổng quan, Đơn hàng, Tiền ngoài bán hàng, Duyệt, Đồng ý, Audit
    │   │   │   └── routes_ai.py              # [Dương (Dev B)] Tư vấn kênh (§6.3 VPBank), AI giải thích, Nháp khiếu nại, Chat
    │   │   ├── db.py                         # SQLite kép: dataset/data/revenue_assurance.sqlite (chỉ đọc) + app_state.sqlite (ghi)
    │   │   └── main.py                       # File khởi chạy FastAPI gắn routes_core + routes_ai
    │   ├── storage/                          # Lưu app_state.sqlite lúc chạy (duyệt, đồng ý, audit_logs; đã gitignore)
    │   ├── .env.example                      # Cấu hình GEMINI_API_KEY, GEMINI_MODEL=gemini-2.5-flash, LLM_MODE=live|fallback
    │   └── requirements.txt
    ├── frontend/                             # Giao diện Next.js (App Router, TypeScript, Tailwind, Recharts)
    │   └── src/
    │       ├── lib/                          # Hợp đồng API dùng chung đã chốt (types.ts, api.ts)
    │       ├── app/                          # Khung trang chính ghép màn hình của Lưu (Dev A) & Dương (Dev B)
    │       └── components/
    │           ├── OverviewDashboard.tsx     # [Lưu (Dev A)] Thẻ chỉ số KPI, tuổi nợ, tiền ngoài bán hàng / AML
    │           ├── TriageQueue.tsx           # [Lưu (Dev A)] Hàng đợi ưu tiên tiền khách (P0) + 4 nút nhảy nhanh ca demo
    │           ├── ForensicDrawer.tsx        # [Lưu (Dev A)] Ngăn kéo xem chứng từ khớp/lệch, số hợp đồng & audit trail
    │           ├── ApprovalModal.tsx         # [Lưu (Dev A)] Hộp thoại bấm duyệt L1 / L2 Maker-Checker
    │           ├── ConsentModal.tsx          # [Lưu (Dev A)] Hộp thoại xin phép chủ quán chia sẻ doanh thu
    │           ├── ChannelAdvisorView.tsx    # [Dương (Dev B)] Bảng so sánh phí, tốc độ & khuyến nghị đổi kênh
    │           ├── VpbankComparisonCard.tsx  # [Dương (Dev B)] Thẻ so sánh giải pháp VPBank (MerchantQR/SoftPOS/SmartPOS/EcomPay)
    │           ├── AiExplainPanel.tsx        # [Dương (Dev B)] Khung AI giải thích bình dân + soạn thư khiếu nại đã che PII
    │           ├── CopilotChat.tsx           # [Dương (Dev B)] Khung chat hỏi đáp AI theo phạm vi từng quán
    │           └── PrivacyToggleBanner.tsx   # [Dương (Dev B)] Thanh bật/tắt chế độ che dữ liệu riêng tư khi quay demo
    └── tests/
        ├── test_practice_set.py              # [Phase 1 ĐÃ XONG] Khớp 50/50 đơn tập luyện tập Phụ lục A
        ├── test_reconciliation_engine.py     # [Phase 1 ĐÃ XONG] 15/15 test TDD + 2.400 đơn / đủ 22 mã lỗi
        ├── test_api_governance.py            # [Lưu (Dev A) — TDD Seam 1, Slices 1-5]
        └── test_api_agent_and_channels.py    # [Dương (Dev B) — TDD Seam 2, Slices 6-9]
```

---

## 2. Kiến trúc Neuro-Symbolic, Các Ca Đặc Biệt Đã Kiểm Chứng & Thứ Tự Phân Loại

### 2.1 Tại sao tách đôi Engine Luật & AI (Toán chuẩn 100% + AI có giá trị thật)
- **Bộ máy Luật xác định (`engine/`):** Thực hiện toàn bộ phép tính tiền, lịch ngày làm việc, nối khóa đa bảng và tính số tiền lệch (`open_exposure_vnd`) theo **Phụ lục A** và `dataset/docs/reconciliation-rules.md`. Tuyệt đối **không** viết luật dựa vào câu chữ diễn giải, thứ tự dòng hay mã đơn cố định.
- **Tầng AI có ý nghĩa (`agent/`):** Chỉ làm những phần mà công thức cứng không làm tốt:
  1. **Giải thích bình dân** cho chủ hộ kinh doanh không có kế toán hiểu ngay nguyên nhân và trích dẫn đúng mã chứng từ (`PAY-*`, `STL-*`, `BNK-*`, `SHP-*`, `CTR-*`).
  2. **Xử lý dữ liệu phi cấu trúc:** Hỗ trợ ghép chuyển khoản chưa rõ mã đơn (`TRANSFER_UNMATCHED`) và tóm tắt ngữ cảnh từ phiếu kiểm tra tay (`ops_tickets.csv`).
  3. **Soạn sẵn nháp hành động & hồ sơ khiếu nại** (đã che thông tin cá nhân khách hàng) hoặc nháp bút toán kế toán.
  4. **Trợ lý hỏi đáp theo từng quán (Copilot)** & **Tư vấn kênh thu tiền kèm giải pháp VPBank (§6.3)**.

### 2.2 Các Edge Case đã kiểm chứng trực tiếp trên SQLite (`revenue_assurance.sqlite`)
- **Quy mô dữ liệu xác thực:** `2.400` đơn hàng của `40` cửa hàng (`16` hộ kinh doanh = `965` đơn; `24` công ty = `1.435` đơn); `2.397` giao dịch payment; `20` hoàn tiền; `146` vận đơn COD; `1.695` đợt quyết toán (`4.668` dòng payout, trong đó có `24` dòng `adjustment` không gắn đơn tổng `-13.600.000đ`); `2.019` dòng sao kê ngân hàng; `202` biên bản kiểm quỹ; `226` `ops_tickets`; `465` dòng hợp đồng theo ngày hiệu lực; `22` mã nguyên nhân.
- **THỨ TỰ NỐI KHÓA SỐNG CÒN — 18 đơn có `0` dòng khi tìm theo `payments.order_id`:**
  - **8 đơn (`matched_by_ref = 1`)** thực chất là **đơn đối tác trong ca gắn nhầm mã (`ORDER_MAPPING_ERROR`)** — giao dịch thanh toán nằm ở đơn khác nhưng `provider_order_ref` trùng với `sales_orders.channel_order_ref.strip()`, trong đó có **`ORD-00409` và `ORD-01483` nằm ngay trong tập luyện tập `practice_t2_payouts.csv`**. Vì vậy `matcher.py` **bắt buộc** nối `payments.provider_order_ref` với `sales_orders.channel_order_ref.strip()` **trước** rồi mới kết luận đơn thiếu thanh toán.
  - **10 đơn (`matched_by_ref = 0`, `sl_cnt = 0`)** là **`FALSE_PAYMENT_SUCCESS`** — OMS ghi đã thu và sổ cái đã hạch toán tiền về (`bank_booked_vnd > 0`), nhưng cổng thanh toán không có giao dịch thành công và sao kê không có tiền vào.
- **15 đơn có `>1` dòng trong `payments`:** Chỉ kết luận `DUPLICATE_CAPTURE` khi **`count(status == 'success') >= 2`** (không đếm tổng dòng, tránh bắt nhầm ca giao dịch lỗi rồi khách thanh toán lại thành công).
- **12 đơn có khoảng trắng thừa đầu/cuối trong `sales_orders.channel_order_ref`:** Luôn chuẩn hóa `.strip()` trước khi nối khóa.
- **Làm tròn phí nguyên VND & VAT:** `phi = (so_tien * bps + 5000) // 10000` (VAT cho đơn vị có `vat_registered = 1`: `(co_so * vat_rate_bps) // (10000 + vat_rate_bps)`).
- **Thay đổi biểu phí giữa kỳ:** Phí `MOMO` tăng từ `110 bps` (đến hết `2026-10-14`) lên `150 bps` (từ `2026-10-15`) — phải lọc hợp đồng theo đúng ngày giao dịch.
- **4 ca thẻ (`CARD`) mập mờ tuyến nội địa/quốc tế (trong 267 giao dịch thẻ thành công: `ORD-00223`, `ORD-01267`, `ORD-01475`, `ORD-02156`):**
  - Ví dụ `ORD-00223` (`MCH-028`, `PAY-000219`, `286.000đ`): phí thực thu `25.034đ` không khớp `CARD_DOM` (`5.034đ` ở mức `176 bps`) lẫn `CARD_INT` (`7.865đ` ở mức `275 bps`).
  - *Chế độ chấm tập luyện tập:* trả trống `contractual_net_vnd` (giữ `expected_payout_date = 2026-09-11`), khớp **50/50** với `practice_t2_payouts.csv`.
  - *Chế độ MVP tính rủi ro:* mặc định lấy `CARD_DOM` (`5.034đ`) theo `reconciliation-rules.md`, gắn cờ `rail_assumed = True` và phát hiện `FEE_OVERCHARGE` (`+20.000đ` tiền lệch).
- **Các trạng thái chưa thu tiền (`partial`, `failed`, `pending`, `held`):** Trả trống ở chế độ tập luyện tập (`ORD-00060`, `ORD-00085`, `ORD-00186`, `ORD-00365`, `ORD-00380`, `ORD-00512`, `ORD-01580`, `ORD-01866`), nhưng trong MVP vẫn tính lịch dự kiến nội bộ để bắt `PARTIAL_PAYMENT`, `FALSE_PAYMENT_SUCCESS`, `TRANSFER_UNMATCHED` và `PROVIDER_HOLD`.
- **15 khoản trừ `CHARGEBACK` trên sao kê (`amount_vnd < 0`, `counterparty = ONEPAY`, `end_to_end_id` trống), 20 đơn hoàn tiền `returned`/`refunds.csv`, 15 đơn `cancelled` đã thu tiền chưa hoàn, và 15 dòng phạt `penalty`:** Nối `CHARGEBACK` bằng khóa quan hệ `(merchant_id, provider, channel_order_ref)` (không phụ thuộc câu chữ); kiểm tra `delivered_at <= promise_deliver_by` để bắt phạt oan `PAYOUT_NETTING`.
- **Tách tiền ngoài doanh thu bán hàng & tín hiệu AML:** Tách riêng `TRA LAI TIEN GUI` (160 dòng, `12.750.000đ`), `PHI DICH VU TAI KHOAN` (120 dòng, `-2.673.000đ`), `BO SUNG VON LUU DONG` (4 lần chủ góp/bổ sung vốn tổng `320.000.000đ`, gồm hộ kinh doanh `MCH-036` và `MCH-018`), và các dòng `adjustment` không gắn đơn (`-13.600.000đ`).
- **Phân bổ thiếu quỹ tiền mặt (`cash_drawer_daily.csv`):** Nhóm `variance_vnd < 0` theo `(merchant_id, business_date)` và gán cho đơn tiền mặt có `customer_payable_vnd` lớn nhất trong ngày (nếu bằng nhau lấy `order_id` lớn nhất).

### 2.3 Thứ tự ưu tiên phân loại 16 bậc cho đủ 22 mã `root_cause_code` trong `classifier.py`
Mỗi đơn hàng đi qua đúng 1 chuỗi kiểm tra đơn trị (không chồng lấn, không dùng từ khóa diễn giải):
1. `ORDER_MAPPING_ERROR` — `payments.order_id != resolved_order_id` (theo `provider_order_ref`) trên cả 2 đơn của cặp bị gắn nhầm.
2. `DUPLICATE_CAPTURE` — `count(payments.status == 'success') >= 2` trên cùng 1 đơn và bị quyết toán thừa.
3. `CANCEL_NOT_REFUNDED` — `fulfillment_status == 'cancelled'`, có giao dịch `success` nhưng `0` dòng trong `refunds.csv`.
4. `CHARGEBACK` — Đơn thẻ đã về tiền sau đó bị ghi nợ tranh chấp trên `bank_statement`.
5. `REFUND_NOT_SYNCED` — Cổng đã hoàn tiền / trừ payout nhưng `sales_orders`/`gl_journal` vẫn treo doanh thu và VAT chưa đảo.
6. `FALSE_PAYMENT_SUCCESS` — OMS/sổ ghi đã thu tiền nhưng không có giao dịch thành công trên cổng lẫn tiền về sao kê.
7. `PARTIAL_PAYMENT` — Đơn đã giao nhưng khách mới thanh toán một phần (`status == 'partial'`).
8. `TRANSFER_UNMATCHED` — Đơn chuyển khoản còn `pending`, khớp được với khoản tiền vào chưa gắn mã đơn trên `bank_statement`.
9. `PROVIDER_HOLD` — Giao dịch bị `held` và đã quá `expected_payout_date + 1 ngày ân hạn` (nếu chưa quá hạn thì là `IN_TRANSIT`).
10. `COD_NOT_REMITTED` / `SETTLEMENT_LATE` so với `IN_TRANSIT` — Đơn đã thu hộ COD / thu thành công chưa có payout: nếu `cut_off_date <= expected_payout_date + 1 ngày ân hạn` → **`IN_TRANSIT` (`is_exception = False`, `exposure = 0`)**; ngược lại quá hạn → `COD_NOT_REMITTED` (nếu COD) hoặc `SETTLEMENT_LATE` (nếu cổng/sàn).
11. `PAYOUT_NETTING` — Dòng `penalty` bị trừ tiền dù `delivered_at <= promise_deliver_by` (giao đúng hạn).
12. `SHIPPING_OMITTED` — Khách trả ship (`shipping_customer_vnd > 0`) nhưng dòng `sale` trong settlement chỉ trả tiền hàng.
13. `FEE_OVERCHARGE` — Phí thực trừ vượt quá biểu phí hợp đồng hiệu lực (hoặc thẻ mập mờ fallback về `CARD_DOM`).
14. `CASH_DRAWER_SHORT` — Đơn tiền mặt lớn nhất ngày được gán khoản thiếu quỹ kiểm kê cuối ca.
15. **Nhóm sai sổ sách (`open_exposure_vnd = 0`, `is_exception = True`):** `STALE_FEE_SCHEDULE` (MoMo sau 15/10 hạch toán biểu cũ 110 bps), `PLATFORM_SUBSIDY_MISSING`, `FEE_NOT_ACCRUED`, `COMMISSION_NOT_ACCRUED`, `WITHHOLDING_NOT_ACCRUED`.
16. `NONE` — Đơn, phí hợp đồng, payout, sao kê và sổ sách khớp hoàn toàn (`is_exception = False`, `open_exposure_vnd = 0`).

---

## 3. Chốt Chặn Bảo Vệ Người Dùng (§6.4), Danh Sách API & Bộ Prompt

### 3.1 Hợp đồng API FastAPI (Nguồn chuẩn cho Deliverable 7)
| Method & Endpoint | Chức năng & Ràng buộc an toàn |
|---|---|
| `GET /api/health` | Kiểm tra trạng thái server, xác minh DB chỉ-đọc và chế độ `LLM_MODE` (`live` vs `fallback`). |
| `GET /api/merchants` | Danh sách 40 cửa hàng (lọc `household` / `company`, ngân hàng, chỉ số tổng hợp). |
| `GET /api/merchants/{merchant_id}/overview` | Chỉ số Analyze (tỷ lệ khớp, phí hiệu dụng, tốc độ về tiền, tuổi nợ, tiền lệch) khóa theo `merchant_id`. |
| `GET /api/merchants/{merchant_id}/orders` | Hàng đợi đơn hàng xếp **P0 Tiền Khách Hàng lên đầu**, tách biệt `IN_TRANSIT` / `NONE`. |
| `GET /api/merchants/{merchant_id}/orders/{order_id}` | Chi tiết đối soát + dự báo Phụ lục A + chuỗi chứng từ (`PAY-*`, `STL-*`, `BNK-*`, `SHP-*`, `CTR-*`, `JNL-*`); mặc định che PII. |
| `GET /api/merchants/{merchant_id}/non-sales` | Lãi tiền gửi, phí ngân hàng, tiền chủ nạp vốn (`BO SUNG VON` AML) và `adjustment` theo kỳ. |
| `GET /api/merchants/{merchant_id}/channels` | Hiệu quả từng kênh + Khuyến nghị kênh + **Giải pháp VPBank thay thế (§6.3)** gắn nhãn `[GIẢ ĐỊNH MINH HỌA]`. |
| `POST /api/merchants/{merchant_id}/approvals` | Tạo `PendingProposal` (tuyệt đối không tự thực thi); tự tính L1 hay L2; chặn `409` nếu là `IN_TRANSIT`. |
| `POST /api/merchants/{merchant_id}/approvals/{proposal_id}/approve` | Ghi nhận duyệt L1 hoặc L2 Maker/Checker; trả `403` nếu Checker trùng tên Maker. |
| `POST /api/merchants/{merchant_id}/consent` & `GET .../financing-readiness` | Cổng đồng ý của chủ quán (`403 Consent Required` nếu chưa bấm đồng ý). |
| `POST /api/merchants/{merchant_id}/chat` | Trợ lý AI hỏi đáp theo từng quán (dữ liệu đã che PII, kiểm tra trích dẫn, từ chối hỏi chéo quán). |

### 3.2 Danh mục Prompt (Nguồn chuẩn cho Deliverable 8 — `mvp/backend/app/agent/prompts.py`)
- **`SYSTEM_GUARDRAIL_PROMPT`**: Ép AI giải thích rõ ràng bằng ngôn ngữ bình dân cho chủ hộ kinh doanh, cấm tự sửa con số tiền/ngày từ Engine, cấm bịa biểu phí VPBank, giữ nguyên token che PII, và từ chối nếu bị hỏi chéo quán hoặc yêu cầu tự chuyển tiền.
- **`EXPLAIN_ORDER_PROMPT`**: Giải thích từng đơn lệch, ca `IN_TRANSIT` chưa cần đòi (`ORD-02186`), hoặc cặp gắn nhầm mã (`ORD-00219`/`ORD-00220`) dựa trên JSON từ Engine.
- **`DRAFT_CLAIM_PROMPT`**: Soạn mẫu khiếu nại gửi hãng vận chuyển/cổng thanh toán đã che PII (`ORD-00047`) hoặc phiếu hoàn tiền/hạch toán (`ORD-00373`).
- **`CHANNEL_ADVISORY_PROMPT`**: Tóm tắt gợi ý tối ưu kênh thu tiền + so sánh trung thực VPBank (`MerchantQR`, `SoftPOS`, `SmartPOS`, `EcomPay`).
- **`COPILOT_QA_PROMPT`**: Trả lời câu hỏi tự do của chủ quán chỉ dựa trên dữ liệu đã xác minh của đúng quán đó.
- **Cấu hình chạy (`.env`):** `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-2.5-flash`, `LLM_MODE=live` (bắt buộc bật `live` khi quay **Video Demo** để chứng minh *Meaningful AI* chạy thật), tự động chuyển `fallback` nếu mất mạng hoặc hết quota lúc chấm trực tiếp.

### 3.3 Năm chốt chặn bắt buộc (§6.4) — Cài cứng trong `governance/`
1. **Chỉ đề xuất, không tự thực thi:** Không có API hay tool nào tự gọi hoàn tiền, trả lời chargeback, ghi sổ kế toán, xóa nợ hay gửi khiếu nại ra ngoài.
2. **Duyệt 2 cấp (L1 vs L2 Maker-Checker):** **L1** (`<= 1.000.000đ` và không sửa sổ) cần 1 người duyệt có tên; **L2** (`> 1.000.000đ` **HOẶC có sửa sổ kế toán/GL**) bắt buộc **2 người khác tên (`checker_name != maker_name`)**.
3. **Nhật ký kiểm toán bất biến (Audit Trail):** Gắn chặt từng kết luận với mã chứng từ gốc, lý giải AI, tên Maker/Checker và dấu thời gian UTC+7.
4. **Cổng đồng ý chia sẻ doanh thu (Consent Gate):** Khóa endpoint đánh giá tín dụng/vay vốn (`HTTP 403`) cho đến khi chủ quán bấm đồng ý rõ ràng (`consent_id`).
5. **Che PII theo Luật BVDLCN 91/2025/QH15 & Cô lập từng quán:** Che `customer_name`, `payer_name`, SĐT, địa chỉ trước khi đưa vào prompt, log, file khiếu nại và giao diện quay video; khóa chặt theo `merchant_id`.

---

## 4. Kết Quả Chuẩn Đã Kiểm Chứng Cho 4 Tình Huống Trình Diễn

| Tình huống | Đơn / Cửa hàng | Chứng từ & Phép tính đã kiểm chứng | Kết luận, Số tiền lệch & Quyền duyệt |
|---|---|---|---|
| **1. Tiền có nguy cơ mất (Money at Risk)** | `ORD-00047` · `MCH-018` (*Organic Góc Bếp*) | Web COD qua `JNT` (`SHP-000003`, `JNT00000002`). Đặt `02/09/2026` (ngày lễ → ngày gốc `03/09`) + 7 ngày làm việc → kỳ vọng `14/09`, hết ân hạn `15/09`. Đã giao `03/09`, `pending`, về `0đ`. Khách trả `436.000đ`, phí `CTR-0211` = `17.540đ` → net hợp đồng = `418.460đ`. | **`COD_NOT_REMITTED`** · `open_exposure = +418.460đ` (truy thu net sau phí hãng, không phải 436k). Đội xử lý: `carrier_ops`. **Duyệt L1 (1 người)** vì `<= 1M`, chỉ khiếu nại. Che PII khách hàng. |
| **2. Tiền của khách hàng (Ưu tiên số 1 - P0)** | `ORD-00373` · `MCH-011` (*Denim Dust Studio*) | Web `VNPAY` (`WEB00000297`). Khách bị trừ **2 lần** cách nhau 3 phút (`PAY-000368`/`TXN-000362` & `PAY-000369`/`TXN-000363`), cả 2 đều đã quyết toán trong `STL-00203` (`1.845.614đ = 2 × 922.807đ`), `0` hoàn tiền, sổ mới ghi 1 lần. Phí `CTR-0121` (88 bps) = `8.193đ` → net 1 đơn = `922.807đ`. | **`DUPLICATE_CAPTURE`** (**P0 Tiền khách lên đầu**). `open_exposure = -922.807đ` (đang giữ thừa). Đội: `payment_ops` + `merchant_finance`. **Bắt buộc Duyệt L2 (2 người Maker-Checker)** vì có sửa sổ/TK 3387 dù `< 1M`. |
| **3. Không mất, chưa đòi (No Loss, No Chase)** | `ORD-02186` · `MCH-018` (*Organic Góc Bếp*) | Web COD qua `GHTK` (`SHP-000136`). Đặt `21/11/2026 18:58` (Thứ 7 + sau cutoff 17h → ngày gốc Thứ 2 `23/11`) + 7 ngày làm việc → kỳ vọng `02/12/2026`, hết ân hạn `03/12/2026`. Tại mốc chốt `02/12`, vẫn trong hạn ân hạn. Phí `CTR-0210` = `13.010đ` → net = `120.990đ`. | **`IN_TRANSIT`** (`is_exception = False`, `open_exposure = 0đ`). **Không làm gì — Chờ** đến hết `03/12/2026`. Tuyệt đối không mở khiếu nại hay ghi lỗ. |
| **4. Ca tự chọn (Hộ kinh doanh)** | `ORD-00219` & `ORD-00220` · `MCH-015` (*Tạp Hóa Cây Xoài*, Hộ kinh doanh siêu nhỏ, VPBank) | `PAY-000216` (`VIETQR`, `178.000đ`, `TXN-000214`) bị OMS gắn vào `ORD-00219` (`POS00000173`), nhưng `provider_order_ref = POS00000174` và `STL-00133` / `BNK-000715` (`178.000đ`, `10/09`) thực chất trả cho `ORD-00220`. Sổ đóng nhầm `ORD-00219` và bỏ trống `ORD-00220`, kèm ticket mở `TKT-000150` (`amount_claimed = 0`). | **`ORDER_MAPPING_ERROR`** (sai phân bổ). Chuyển thanh toán sang `ORD-00220`, mở lại công nợ `ORD-00219`, đóng `TKT-000150` sau khi xác minh. **Duyệt L2 (Maker-Checker)** vì sửa sổ. Chứng minh giá trị của **VPBank Dynamic `MerchantQR`**. |

- **Các ca Hộ kinh doanh bổ sung để kiểm thử & quay video:** `ORD-00242` (`MCH-005` *Bánh Mì 1986*, VPBank, `TRANSFER_UNMATCHED` `320.000đ` → `BNK-000212`), `ORD-01805` (`MCH-010` *Tiệm Áo The Local*, `WITHHOLDING_NOT_ACCRUED` `28.110đ` + `TKT-000158`), `ORD-01801` (`MCH-034` *Tã Và Gấu*, `CANCEL_NOT_REFUNDED` `1.024.000đ` `> 1M` L2 Maker-Checker), `MCH-036` (*Đồ Chơi Gỗ Nhỏ*, `80.000.000đ` `BO SUNG VON LUU DONG`).
- **Góc nhìn cửa hàng & Giải pháp VPBank (§6.3):** Kiểm thử tự động trên **`MCH-018`, `MCH-011` và `MCH-015`**, đảm bảo không tái sử dụng phí hợp đồng sandbox cho VPBank và luôn gắn nhãn `[GIẢ ĐỊNH MINH HỌA — KHÔNG PHẢI BIỂU PHÍ VPBANK]`.

---

## 5. Phân Công Song Song 2 Dev (Lưu & Dương) — Không Đụng File Nhau

Cả hai thành viên đều **làm trực tiếp phần lõi** (core backend, TDD test, core frontend và bộ tài liệu nộp bài) song song với nhau, tách file 100%:

| Thành viên | Phần Core Backend & TDD Seam | Phần Core Frontend (`src/components/`) | Bộ Deliverables phụ trách (1–11) |
|---|---|---|---|
| **Lưu (Dev A) — Core Governance, Luồng duyệt & API** | • Bảo trì `engine/` Phase 1 (**ĐÃ XONG 15/15**)<br>• `governance/` (`pii_masker.py`, `tenant_guard.py`, `approval.py`, `consent.py`)<br>• `api/routes_core.py` + `main.py`<br>• **TDD Seam 1 (`test_api_governance.py`, Slices 1–5):** Tổng quan/Che PII & cô lập quán, chặn `409` đơn `IN_TRANSIT` (`ORD-02186`), duyệt L1 (`ORD-00047`), duyệt L2 Maker-Checker (`ORD-00373`/`01801`/`00219` + chặn tự duyệt `403`), Consent Gate (`403`→`200`). | • `OverviewDashboard.tsx`<br>• `TriageQueue.tsx` (ưu tiên P0 + 4 nút nhảy nhanh ca demo)<br>• `ForensicDrawer.tsx`<br>• `ApprovalModal.tsx` (duyệt L1/L2)<br>• `ConsentModal.tsx` | • **Deliverable 6:** Sequence Diagram<br>• **Deliverable 7:** API Specification (khớp 1:1 OpenAPI)<br>• **Deliverable 10:** `README.md` (Cài đặt, Giả định & mục Testing) |
| **Dương (Dev B) — Core AI Agent, Tư vấn kênh & VPBank** | • `engine/channel_advisor.py` (chỉ số kênh + Giữ/Đổi/Thêm/Bớt + §6.3 VPBank)<br>• `agent/prompts.py` (nguồn gốc xuất Deliverable 8)<br>• `agent/llm_service.py` (Gemini 2.5 Flash + inject `LLMClient` + kiểm tra trích dẫn + fallback offline)<br>• `api/routes_ai.py`<br>• **TDD Seam 2 (`test_api_agent_and_channels.py`, Slices 6–9):** Kiểm tra §6.3 VPBank cho `MCH-018`/`011`/`015` (cấm copy phí sandbox), kiểm tra che PII trước khi vào `LLMClient`, từ chối hỏi chéo quán/tự chuyển tiền trong Chat, Fallback offline. | • `ChannelAdvisorView.tsx`<br>• `VpbankComparisonCard.tsx`<br>• `AiExplainPanel.tsx` (giải thích bình dân + nháp khiếu nại che PII)<br>• `CopilotChat.tsx`<br>• `PrivacyToggleBanner.tsx` | • **Deliverable 8:** Prompt Engineering Document (khớp 1:1 `prompts.py`)<br>• **Deliverable 5:** Wireframe / UI Mockup<br>• **Deliverable 1:** Project Overview (`.pptx <= 10 slides` + ROI Phụ lục B)<br>• *(Cùng Lưu làm)* **Deliverable 11:** Video Demo (3–5 phút) |

### 5.1 Giao kèo dùng chung để tránh xung đột (Họp nhanh 15 phút đầu Phase)
1. **Chốt hàm Backend dùng chung (trước khi chạy Phase 2):**
   - `pii_masker.mask_order_payload(order_finding: dict) -> dict` (che `customer_name`, `payer_name`, SĐT, địa chỉ trước khi đưa vào LLM hoặc xuất file).
   - `tenant_guard.require_merchant_order(engine: ReconciliationEngine, merchant_id: str, order_id: str) -> dict` (trả `HTTPException(404)` nếu đơn không thuộc quán).
   - Tiền tố route chung: `/api/merchants/{merchant_id}` cho cả `routes_core.py` và `routes_ai.py`.
2. **Chốt hợp đồng dữ liệu Frontend (`mvp/frontend/src/lib/types.ts` & `api.ts`):** Chốt ngay giờ đầu Phase 3 trước khi Lưu và Dương tách ra dựng component song song.
3. **Quy tắc nhánh Git:** Mỗi người tạo nhánh `feat/luu-*` và `feat/duong-*`, gộp về `main` vào cuối ngày; chỉ được merge vào `main` khi `python -m pytest mvp/tests` xanh hết và `npm run build` không lỗi.

### 5.2 Hướng dẫn đầu việc bằng ngôn ngữ đời thường (Đọc là hiểu ngay mình đang làm gì)

> Mục này dịch lại toàn bộ đầu việc kỹ thuật ở trên sang **tiếng Việt bình dân** để cả **Lưu** và **Dương** nhìn vào là biết ngay mỗi ngày mình mở file nào, làm tính năng gì cho người dùng cuối, không bị rối thuật ngữ.

#### A. Phần việc của Lưu (Dev A) — *"Người giữ luật, bảo vệ tiền & luồng bấm duyệt"*
Nói ngắn gọn: **Lưu làm mọi thứ liên quan tới số liệu tiền nong của quán, khóa an toàn không cho AI tự ý chuyển tiền/sửa sổ, và màn hình bấm duyệt từng đơn.**
1. **Backend — Lớp khóa an toàn (`governance/` & `api/routes_core.py`):**
   - `pii_masker.py`: **Che tên, SĐT, địa chỉ của khách mua hàng** trước khi gửi cho AI hoặc in ra log/đơn khiếu nại (đúng Luật Bảo vệ Dữ liệu Cá nhân 91/2025/QH15).
   - `tenant_guard.py`: **Khóa cửa từng quán** — đang mở quán *Tạp Hóa Cây Xoài* (`MCH-015`) thì tuyệt đối không bao giờ xem nhầm hay lộ được đơn của quán khác (`MCH-018` hay `MCH-011`).
   - `approval.py`: **Luồng bấm duyệt 1 người hoặc 2 người** — AI chỉ được *đề xuất*, không bao giờ tự hoàn tiền hay sửa sổ. Nếu là đơn `IN_TRANSIT` đang chờ về đúng hạn (`ORD-02186`) thì khóa nút không cho bấm khiếu nại (`409`). Nếu khoản tiền `<= 1 triệu` và không sửa sổ (`ORD-00047`) thì cần **1 người duyệt (L1)**. Nếu khoản tiền `> 1 triệu` (`ORD-01801`) **HOẶC có đụng vào sổ sách kế toán** (`ORD-00373`, `ORD-00219`/`00220`) thì bắt buộc **2 người khác tên bấm duyệt (Maker tạo → Checker duyệt)**, cấm 1 người tự duyệt 2 lần (`403`).
   - `consent.py`: **Nút xin phép chủ quán** — chỉ khi chủ quán bấm *"Tôi đồng ý chia sẻ doanh thu đã kiểm chứng"* thì ngân hàng VPBank mới được xem chỉ số để xét vay vốn (`403` nếu chưa đồng ý).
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
Nói ngắn gọn: **Dương làm phần phân tích xem quán đang bị mất nhiều phí/chậm tiền ở kênh nào để gợi ý đổi kênh (có so sánh trung thực với VPBank), và làm con AI Gemini biết giải thích lỗi + soạn thư khiếu nại + trả lời chat cho chủ quán dễ hiểu.**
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

## 6. Lịch Trình Tăng Tốc 2 Dev Song Song (14/12 – 23/12/2026) & Quy Trình Chốt Bài

| Ngày | Mốc công việc song song | Tiêu chí qua cổng (Exit Gate) |
|---|---|---|
| **14/12 (ĐÃ XONG)** | **Phase 1 — Git & Bộ máy đối soát cốt lõi:** `db.py`, `calendar.py`, `contracts.py`, `non_sales.py`, `matcher.py`, `classifier.py`, `reconciler.py` + chuẩn hóa `/tdd` qua public seam & kiểm định 4/4 Mutation Red-Check. | `pytest` pass **15/15** (`50/50` tập luyện tập + `2.400` đơn chạy `0.36s` + đủ `22` mã nguyên nhân + 4 ca demo). |
| **15/12 – 16/12** | **Phase 2 (Backend TDD Song Song):** Họp 15 phút chốt giao kèo dùng chung. **Lưu (Dev A)** chạy Seam 1 Đỏ → Xanh (`Slices 1–5` trong `test_api_governance.py`); **Dương (Dev B)** chạy Seam 2 Đỏ → Xanh (`Slices 6–9` trong `test_api_agent_and_channels.py`). | Toàn bộ `pytest mvp/tests` xanh (Seam 1 + Seam 2 + Phase 1); không vi phạm §6.3/§6.4. |
| **17/12 – 19/12** | **Phase 3 (Frontend Next.js Song Song & Ghép Live):** Chốt `types.ts`/`api.ts` + khung App Router; **Lưu (Dev A)** làm Dashboard/Triage/Forensic/Duyệt/Đồng ý; **Dương (Dev B)** làm Tư vấn kênh/VPBank/AI Giải thích/Chat/Privacy Mode; nối live FastAPI + Gemini ngày 19/12. | `npm run build` không lỗi; bấm mượt từ đầu đến cuối đủ 4 ca demo & `MCH-018`/`MCH-011`/`MCH-015`. |
| **20/12 – 21/12** | **Phase 4 (Hoàn thiện bộ tài liệu khớp 100% với code):** **Lưu (Dev A)** chốt Deliverables 6, 7, 10; **Dương (Dev B)** chốt Deliverables 8, 5, 1 (`.pptx <= 10 slides` + ROI). Kiểm tra chéo tài liệu của nhau so với code chạy thật. | `prompts.py` == Deliverable 8; OpenAPI FastAPI == Deliverable 7; Deliverables 1–10 nhất quán. |
| **22/12** | **Đóng băng Code & Quay Video Demo chung:** Merge nhánh cuối lên `main`, push GitHub, ghi lại **đúng commit hash**, quay **Video Demo 3–5 phút (chạy Gemini thật + đủ 4 ca demo + `MCH-018`/`MCH-011`/`MCH-015` + chế độ che PII)** có đọc/hiện rõ commit hash. | Video đủ 3–5 phút, rõ nét, tuyệt đối không lộ PII khách hàng trong video/log. |
| **23/12 (trước 23:59)** | **Rà soát gói `.zip` & Nộp 1 lần duy nhất:** Xóa file `.env` và `mvp/backend/storage/`, kiểm tra đủ cả 11 deliverables trong file `.zip`, nộp **1 lần duy nhất** qua Google Form chính thức trước 23:59. | Có xác nhận đã nộp thành công. |
