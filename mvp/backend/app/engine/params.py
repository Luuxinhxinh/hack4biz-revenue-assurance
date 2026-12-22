"""Single source of truth for all business parameters, thresholds, and rationales (R14)."""

from __future__ import annotations

from typing import Any

PARAMS: dict[str, dict[str, Any]] = {
    "cutoff_date": {
        "value": "2026-12-02",
        "unit": "date (ISO)",
        "reason": "Mốc chốt dữ liệu sandbox cuối ngày 02/12/2026 (23:59:59 UTC+7).",
        "source": "Phụ lục A",
    },
    "sandbox_holiday": {
        "value": "2026-09-02",
        "unit": "date (ISO)",
        "reason": "Ngày nghỉ lễ duy nhất trong lịch làm việc sandbox.",
        "source": "Phụ lục A",
    },
    "grace_business_days": {
        "value": 1,
        "unit": "ngày làm việc",
        "reason": "Thời gian ân hạn trước khi coi payout quá hạn; tiền trong hạn là IN_TRANSIT.",
        "source": "Phụ lục A",
    },
    "cod_sla_business_days": {
        "value": 7,
        "unit": "ngày làm việc",
        "reason": "SLA đối soát COD tính từ thời điểm đặt đơn.",
        "source": "Phụ lục A",
    },
    "l1_approval_threshold_vnd": {
        "value": 1_000_000,
        "unit": "VND",
        "reason": "Hành động > 1.000.000đ hoặc có sửa sổ kế toán bắt buộc duyệt kép L2 Maker-Checker.",
        "source": "Đề 6.4",
    },
    "transfer_match_window_bd": {
        "value": 3,
        "unit": "ngày làm việc",
        "reason": "Cửa sổ ghép chuyển khoản từ ngày đặt đơn tới +3 ngày làm việc khi có đúng 1 ứng viên.",
        "source": "Giả định của đội",
    },
    "ageing_bucket_short_days": {
        "value": 7,
        "unit": "ngày lịch",
        "reason": "Ngưỡng nhóm tuổi nợ ngắn hạn (0–7 ngày) tính từ ngày payout kỳ vọng.",
        "source": "Giả định của đội",
    },
    "ageing_bucket_medium_days": {
        "value": 30,
        "unit": "ngày lịch",
        "reason": "Ngưỡng nhóm tuổi nợ trung hạn (8–30 ngày); trên 30 ngày là quá hạn dài hạn.",
        "source": "Giả định của đội",
    },
    "channel_min_sample_orders": {
        "value": 5,
        "unit": "đơn",
        "reason": "Nhóm kênh dưới 5 đơn thì giữ và chờ thêm dữ liệu (chưa đủ cỡ mẫu để khuyên đổi hoặc bỏ đối tác).",
        "source": "Giả định của đội (R12)",
    },
    "channel_change_error_rate_pct": {
        "value": 20.0,
        "unit": "%",
        "reason": "Chỉ khuyến nghị đổi/bỏ kênh khi lỗi của chính đối tác hoặc cách thu >= 20% VÀ có ít nhất 2 đơn (hoặc COD quá hạn >= 2 đơn). Lỗi ghi sổ của shop không tính.",
        "source": "Giả định của đội (R12)",
    },
    "channel_min_error_orders": {
        "value": 2,
        "unit": "đơn",
        "reason": "Tách sự cố đơn lẻ (1 đơn lỗi → xử lý cấp đơn) khỏi vấn đề hệ thống của đối tác.",
        "source": "Giả định của đội (R12)",
    },
    "agent_max_tool_calls": {
        "value": 10,
        "unit": "lần gọi",
        "reason": "Giới hạn số bước điều tra của Agent; vượt quá sẽ trả trạng thái needs_human.",
        "source": "Giả định của đội (R2)",
    },
    "chat_max_tool_calls": {
        "value": 6,
        "unit": "lần gọi",
        "reason": "Giới hạn số bước công cụ khi chat hỏi đáp để đảm bảo độ trễ thấp.",
        "source": "Giả định của đội (R8)",
    },
    "agent_llm_timeout_sec": {
        "value": 20,
        "unit": "giây",
        "reason": "Timeout mỗi lần gọi LLM; quá hạn sẽ trả needs_human/fallback an toàn.",
        "source": "Giả định của đội (R5)",
    },
    "agent_total_budget_sec": {
        "value": 60,
        "unit": "giây",
        "reason": "Tổng thời gian cho một lượt điều tra, gồm mọi lần gọi lại (đo thực tế: 5 lượt gọi, lúc chậm khoảng 10 giây mỗi lượt); hết giờ thì chuyển sang chế độ dự phòng.",
        "source": "Giả định của đội (R5)",
    },
    "session_ttl_hours": {
        "value": 8,
        "unit": "giờ",
        "reason": "Thời hạn hiệu lực của HMAC session token demo gắn theo một merchant_id.",
        "source": "Giả định của đội (R11)",
    },
}


def get_param(name: str) -> Any:
    return PARAMS[name]["value"]


def list_rules_table() -> list[dict[str, Any]]:
    return [{"key": k, **v} for k, v in PARAMS.items()]
