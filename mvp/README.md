# RevAssure AI — MVP Technical & Testing README

**Hack4Biz 2026 Season 1 — Round 2, Topic 2 (VPBank Merchant Revenue Assurance Agent)**  
**Primary Persona:** Hộ kinh doanh (HKD) bán đa kênh — mặc định đăng nhập demo **`MCH-034` (*Tã Và Gấu*)**  
**Model chuẩn hóa:** `gemini-3.5-flash-lite` (`temperature=0.0`, `max_output_tokens=8192`, `timeout_sec=30`; dự phòng `gemini-3.1-flash-lite`)  
**Freeze Commit Hash:** `<pending final freeze commit before 22/12/2026 12:00>`

---

## 1. Hướng dẫn cài đặt & chạy (Windows & macOS/Linux)

### Yêu cầu phiên bản (đã pin)
- **Python:** `3.13` (đã test trên `3.13.13`)
- **Node.js:** `>= 24` (xem [`frontend/.nvmrc`](./frontend/.nvmrc), đã test trên `v24.16.0`)

### Cách nhanh (1 lệnh)
- **Windows (PowerShell):**
  ```powershell
  .\scripts\run_demo.ps1
  ```
- **macOS / Linux:**
  ```bash
  chmod +x scripts/run_demo.sh
  ./scripts/run_demo.sh
  ```

### Cách thủ công
1. **Backend (FastAPI `:8000`):**
   ```bash
   cd mvp/backend
   python -m venv ../.venv
   # Windows: ..\.venv\Scripts\activate | macOS/Linux: source ../.venv/bin/activate
   pip install -r requirements.txt
   cp .env.example .env   # điền GEMINI_API_KEY (tùy chọn; thiếu key tự chuyển fallback)
   uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
2. **Frontend (Next.js `:3000`):**
   ```bash
   cd mvp/frontend
   npm install
   npm run dev -- -p 3000
   ```
3. Mở `http://127.0.0.1:3000`. Khi khởi động, giao diện tự gọi `POST /api/session` tạo phiên demo cho **`MCH-034` (*Tã Và Gấu*)**. Dùng nút **"Đăng nhập shop khác (demo)"** ở góc dưới bên trái để chuyển phiên giữa các cửa hàng hoặc nhảy nhanh 4 ca chấm thi.

> **Lưu ý bảo mật:** Không commit file `.env` hay thư mục `mvp/backend/storage/`. File `.env.example` đã ghi sẵn `GEMINI_MODEL=gemini-3.5-flash-lite`.

---

## 2. Kiến trúc tổng quan

Hệ thống tách 3 tầng theo hướng **Neuro-Symbolic + Human-in-the-Loop**:

1. **Deterministic Engine (`mvp/backend/app/engine/`):**
   - `params.py`: Nguồn tham số tập trung duy nhất (ngưỡng, lý do, nguồn tham chiếu), xuất qua `GET /api/rules`.
   - `calendar.py`: Lịch ngày làm việc T2–T6, trừ lễ `02/09/2026`, cutoff, SLA + 1 ngày ân hạn.
   - `contracts.py`: Biểu phí hợp đồng theo ngày hiệu lực (`MOMO` 110 → 150 bps từ `15/10/2026`), làm tròn nguyên VND.
   - `matcher.py`: Nối khóa 5 bước (Step 5a chỉ ghép chuyển khoản khi đúng 1 ứng viên duy nhất trong cửa sổ ngày làm việc; Step 5b chỉ gán thiếu quỹ cho đơn tiền mặt khi đúng 1 đơn trong ngày, nhiều đơn giữ ở cấp merchant-day `unassigned_cash_shortages`).
   - `classifier.py`: Phân loại đơn trị 16 bậc cho toàn bộ 22 mã `root_cause_code`.
   - `channel_advisor.py`: Chỉ số kênh, `MONITOR` cho kênh `< 5` đơn, ngưỡng lỗi hệ thống (`>= 20%` và `>= 2` đơn lỗi), đề xuất VPBank §6.3 trung thực (kèm `breakeven_text`, không copy phí sandbox).
   - `reconciler.py`: Bổ sung `in_transit_*`, `avg_settlement_speed_bd`, `ageing_vnd`, và `get_revenue_summary()` cho câu hỏi tổng hợp doanh thu cuối tháng.
2. **Governance & Session Auth (`mvp/backend/app/governance/`):**
   - `session.py`: HMAC-SHA256 bearer token (TTL 8 giờ), khóa chặt `merchant_id` trên mọi endpoint `/api/merchants/...`, vai trò RM chỉ xem `financing-readiness` khi đã có consent.
   - `pii_masker.py`: Che dữ liệu cá nhân người mua theo Luật BVDLCN `91/2025/QH15` (cố định bật, không cho tắt nhãn trên UI).
   - `approval.py`: L1 (`<= 1.000.000đ` và không sửa sổ) vs L2 Maker-Checker (`> 1.000.000đ` **hoặc** có sửa sổ kế toán/GL); cấm Checker trùng Maker (`403`); chặn đề xuất trên `IN_TRANSIT` (`409`).
   - `consent.py`: Cổng đồng ý của chủ quán trước khi mở `financing-readiness` (`403` nếu chưa đồng ý).
3. **Agent Loop & Verifier (`mvp/backend/app/agent/`):**
   - `tools.py`: 12 công cụ closure-locked read-only / draft-only (0 write tool, 0 SQL tự do, ép cứng `merchant_id`).
   - `agent_loop.py` + `scripted_agent.py`: Điều tra đa bước (tối đa 10 tool call), tạo giả thuyết bị bác bỏ & được xác nhận, khi live thì Gemini tự chọn công cụ và không nhìn thấy kết luận của engine; `gemini_gateway.py` lo đổi key, đổi model, timeout và trả `fallback_reason`.
   - `verifier.py`: Kiểm tra tự động 7 chốt `V1–V7` (`UNSUPPORTED_NUMBER`, `UNKNOWN_EVIDENCE`, `CODE_MISMATCH`, `EXPOSURE_MISMATCH`, `EXECUTION_CLAIM`, `PII_LEAK`, `ACTION_ON_NO_LOSS`).
   - `llm_service.py`: Guardrail chặn yêu cầu thực thi trực tiếp (kể cả câu tiếng Việt mệnh lệnh ngắn như `"Hoàn tiền cho khách đơn ORD-01801 đi"`).

---

## 3. Giả định chính (Assumptions)

- Mốc chốt số liệu sandbox cố định: `2026-12-02 23:59:59 +07:00`.
- Biểu phí và SLA của **VPBank không có trong bộ dữ liệu sandbox**. Hệ thống tuyệt đối giữ `uses_sandbox_contract_fee: false`, `vpbank_fee_pct: null` và luôn hiển thị nhãn `[GIẢ ĐỊNH MINH HỌA — KHÔNG PHẢI BIỂU PHÍ VPBANK]`.
- Dữ liệu gốc `dataset/data/revenue_assurance.sqlite` được mở **chỉ đọc**; mọi thao tác duyệt, đồng ý, bản nháp agent, và audit log lưu riêng ở `mvp/backend/storage/app_state.sqlite`.
- Với 4 giao dịch thẻ mập mờ tuyến nội địa/quốc tế, chế độ MVP áp dụng mặc định `CARD_DOM` theo `reconciliation-rules.md` và gắn cờ `rail_assumed = True`.

---

## 4. Hạn chế đã biết (Limitations)

- Phiên đăng nhập demo (`POST /api/session`) dùng khóa ký nội bộ phát triển, chưa tích hợp OAuth/SSO thật của VPBank NEOBiz.
- Khi không có `GEMINI_API_KEY` hoặc hết quota, endpoint AI tự chuyển về chế độ `fallback` (scripted agent / template đã verify) và ghi rõ nhãn chế độ trên giao diện.
- Dữ liệu là sandbox 40 cửa hàng / 2.400 đơn (`09–12/2026`); chưa có luồng webhook realtime từ sàn TMĐT hoặc Core Banking.
- Video demo và tài liệu cuối cùng chỉ chốt sau khi đóng băng code ngày `22/12/2026`.

---

## 5. Testing (Kết quả kiểm thử)

Chạy kiểm thử:
```bash
# Backend (từ thư mục mvp/)
python -m pytest -q

# Frontend (từ thư mục mvp/frontend/)
npm test
npm run build
```

- **Backend pytest:** `62 passed, 1 warning` (gồm `test_practice_set.py`, `test_reconciliation_engine.py`, `test_api_governance.py`, `test_api_agent_and_channels.py`, `test_r2_r3_r11_r12_r14.py`).
- **Tập luyện tập (`practice_set/`):** Khớp **50/50** đơn `practice_t2_payouts.csv`.
- **Frontend Vitest:** `2 test files, 11 tests` (`luu_core.test.tsx`, `duong_ai.test.tsx`).

### Bảng 4 tình huống trình diễn đã kiểm chứng
| Ca | Đơn / Cửa hàng | Phân loại | Số tiền lệch (`open_exposure_vnd`) | Cấp duyệt |
|---|---|---|---|---|
| 1. Tiền có nguy cơ mất | `ORD-00047` · `MCH-018` (*Organic Góc Bếp*) | `COD_NOT_REMITTED` | `+418.460 ₫` | L1 (1 người) |
| 2. Tiền của khách (P0) | `ORD-00373` · `MCH-011` (*Denim Dust Studio*) | `DUPLICATE_CAPTURE` | `-922.807 ₫` | L2 Maker-Checker (sửa sổ) |
| 3. Không mất, chưa đòi | `ORD-02186` · `MCH-018` (*Organic Góc Bếp*) | `IN_TRANSIT` | `0 ₫` | Khóa nút (`409` — Chờ đến `03/12/2026`) |
| 4. Ca tự chọn (HKD) | `ORD-01801` · `MCH-034` (*Tã Và Gấu*) | `CANCEL_NOT_REFUNDED` | `-898.048 ₫` | L2 Maker-Checker (sửa sổ dù `< 1M`) |

### Kiểm thử theo cửa hàng & edge cases
- **3 góc nhìn cửa hàng §6.3:** `MCH-034` (*Tã Và Gấu* — 60 đơn, doanh thu hợp đồng `22.855.644 ₫`, đã nhận `19.351.816 ₫`, giữ tiền khách `898.048 ₫`), `MCH-018` (*Organic Góc Bếp*), `MCH-011` (*Denim Dust Studio*).
- **Edge cases R14 (`matcher.py`):** 2 ngày có nhiều đơn tiền mặt cùng thiếu quỹ (`ORD-00922`, `ORD-00104`) được giữ ở cấp merchant-day (`unassigned_cash_shortages`) thay vì gán bừa cho 1 đơn.
- **Edge cases R2/R3/R11/R12:** Token sai shop trả `403`, RM chưa có consent không đọc được dữ liệu đơn hàng, `find_payout_lines` cộng `net_settled_total_vnd` giúp `V1` chấp nhận `1.845.614 ₫` trên `ORD-00373`, kênh `< 5` đơn gắn nhãn `MONITOR`.

---

## 6. Bảng truy vết Yêu cầu nghiệp vụ (BR-xx Traceability)

| Nhóm BR / Mục | Triển khai chính trong `mvp/` | Kiểm thử xác minh |
|---|---|---|
| **BR-01..03** (Dự báo net & lịch SLA) | `engine/calendar.py`, `engine/contracts.py`, `engine/classifier.py` | `test_practice_set.py` (50/50), `test_reconciliation_engine.py` |
| **BR-04..06** (Nối khóa & tách tiền ngoài bán hàng) | `engine/matcher.py`, `engine/non_sales.py`, `engine/params.py` | `test_reconciliation_engine.py`, `test_r2_r3_r11_r12_r14.py` |
| **BR-07** (Tư vấn kênh & VPBank §6.3) | `engine/channel_advisor.py`, `ChannelAdvisorView.tsx`, `VpbankComparisonCard.tsx` | `test_api_agent_and_channels.py`, `duong_ai.test.tsx` |
| **BR-08** (Human-in-the-loop L1/L2) | `governance/approval.py`, `ApprovalModal.tsx`, `api/routes_core.py` | `test_api_governance.py`, `luu_core.test.tsx` |
| **BR-09** (Consent Gate vay vốn) | `governance/consent.py`, `ConsentModal.tsx` | `test_api_governance.py` |
| **BR-10** (PDPL Masking & Tenant Isolation) | `governance/pii_masker.py`, `governance/session.py`, `app/page.tsx` | `test_r2_r3_r11_r12_r14.py`, `test_api_governance.py` |
| **BR-11** (AI Agent có kiểm chứng V1–V7) | `agent/agent_loop.py`, `agent/verifier.py`, `agent/tools.py`, `AgentTracePanel.tsx` | `test_r2_r3_r11_r12_r14.py`, `duong_ai.test.tsx` |
