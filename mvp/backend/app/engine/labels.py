"""Vietnamese wording shared by the channel advisor and the AI fallback text."""

from __future__ import annotations

from typing import Any

CAUSE_LABELS_VI: dict[str, str] = {
    "COD_NOT_REMITTED": "COD đã thu nhưng chưa nộp về",
    "DUPLICATE_CAPTURE": "Khách bị trừ tiền hai lần",
    "CANCEL_NOT_REFUNDED": "Đơn hủy nhưng chưa hoàn tiền khách",
    "ORDER_MAPPING_ERROR": "Gắn nhầm mã đơn hàng",
    "TRANSFER_UNMATCHED": "Chuyển khoản chưa khớp mã đơn",
    "FEE_OVERCHARGE": "Phí thu cao hơn hợp đồng",
    "SETTLEMENT_LATE": "Tiền về chậm quá hạn cam kết",
    "PROVIDER_HOLD": "Nhà cung cấp đang tạm giữ tiền",
    "CHARGEBACK": "Bị ghi nợ tranh chấp thẻ",
    "REFUND_NOT_SYNCED": "Đã hoàn tiền nhưng sổ chưa đảo",
    "FALSE_PAYMENT_SUCCESS": "Báo đã thu nhưng chưa có tiền về",
    "PARTIAL_PAYMENT": "Khách thanh toán thiếu",
    "CASH_DRAWER_SHORT": "Tiền mặt cuối ca bị thiếu",
    "PLATFORM_SUBSIDY_MISSING": "Chưa ghi nhận trợ giá sàn",
    "FEE_NOT_ACCRUED": "Chưa hạch toán phí cổng",
    "COMMISSION_NOT_ACCRUED": "Chưa hạch toán hoa hồng sàn",
    "WITHHOLDING_NOT_ACCRUED": "Chưa ghi khoản khấu trừ theo hợp đồng",
    "STALE_FEE_SCHEDULE": "Nội bộ đang áp dụng biểu phí cũ",
    "SHIPPING_OMITTED": "Quyết toán thiếu tiền phí ship",
    "PAYOUT_NETTING": "Bị phạt payout dù giao đúng hạn",
}

METHOD_LABELS_VI: dict[str, str] = {
    "CARD": "thẻ",
    "EWALLET": "ví điện tử",
    "QR_GATEWAY": "QR qua cổng",
    "VIETQR": "VietQR",
    "TRANSFER": "chuyển khoản",
    "COD": "COD",
    "CASH": "tiền mặt",
    "ESCROW": "sàn giữ hộ",
}

CHANNEL_LABELS_VI: dict[str, str] = {"POS": "tại quầy", "WEB": "web", "SOCIAL": "mạng xã hội"}

_PROVIDER_LABELS_VI: dict[str, str] = {
    "BANK_TRANSFER": "Chuyển khoản",
    "UNASSIGNED": "Chưa xác định",
    "CASH": "Tiền mặt",
    "VIETQR": "VietQR",
}


def vnd_vi(amount: int) -> str:
    return f"{amount:,}".replace(",", ".") + "đ"


def num_vi(value: float) -> str:
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return text.replace(".", ",")


def causes_vi(codes: set[str]) -> str:
    return "; ".join(CAUSE_LABELS_VI.get(c, "lỗi khác").lower().replace("cod", "COD") for c in sorted(codes))


def rail_vi(channel: str, provider: str, method: str) -> str:
    """'ONEPAY (thẻ, web)' — a readable name for one payment channel."""
    name = _PROVIDER_LABELS_VI.get(provider, provider)
    where = CHANNEL_LABELS_VI.get(channel, channel)
    kind = METHOD_LABELS_VI.get(method, "")
    parts = [p for p in (kind, where) if p and p.lower() != name.lower()]
    return f"{name} ({', '.join(parts)})" if parts else name


def date_vi(iso: str | None) -> str:
    """'2026-09-14' -> '14/09/2026'."""
    if not iso:
        return "chưa có"
    year, month, day = iso[:10].split("-")
    return f"{day}/{month}/{year}"


_SHIFT_VI = {
    "HOLIDAY": "là ngày nghỉ lễ nên tính từ {base}",
    "WEEKEND": "là cuối tuần nên tính từ {base}",
    "AFTER_CUTOFF": "sau giờ chốt {hour}h nên tính từ {base}",
}

_NO_DATE_VI = {
    "PROVIDER_HOLD": "Đối tác đang giữ tiền nên hợp đồng không có ngày tiền về.",
    "TRANSFER_UNMATCHED": "Tiền đã vào ngân hàng nhưng chưa gắn được vào đơn, nên không còn ngày chờ.",
    "PARTIAL_PAYMENT": "Khách chưa trả đủ nên hợp đồng không có ngày tiền về cho phần còn thiếu.",
    "FALSE_PAYMENT_SUCCESS": "Không có giao dịch thu tiền thành công nên không có ngày tiền về.",
    "ORDER_MAPPING_ERROR": "Đơn này chưa có giao dịch của chính nó nên không có ngày tiền về.",
}


def payout_text_vi(finding: dict[str, Any]) -> str:
    """How the payout date was worked out, step by step, or why no date applies."""
    basis = finding.get("payout_date_basis")
    follow_up = finding.get("indicative_payout_date")
    if not finding.get("expected_payout_date"):
        text = _NO_DATE_VI.get(
            finding.get("root_cause_code", ""), "Chưa xác nhận thu được tiền nên hợp đồng chưa có ngày tiền về."
        )
        if follow_up and finding.get("root_cause_code") in {"PROVIDER_HOLD", "IN_TRANSIT"}:
            text += (
                f" Mốc theo dõi nội bộ là {date_vi(follow_up)}, "
                f"chờ thêm đến hết {date_vi(finding.get('grace_deadline_date'))}."
            )
        return text
    start = "Đặt đơn" if basis["start_event"] == "ORDER_PLACED" else "Thanh toán xong"
    text = f"{start} lúc {basis['start_at'][11:16]} ngày {date_vi(basis['start_at'])}"
    if basis["shift_reason"]:
        text += ", " + _SHIFT_VI[basis["shift_reason"]].format(base=date_vi(basis["base_date"]), hour=basis["cutoff_hour"])
    days = basis["sla_business_days"]
    text += f", cộng {days} ngày làm việc." if days else ", nhận tiền ngay trong ngày."
    return (
        f"{text} Ngày tiền về theo hợp đồng: {date_vi(finding['expected_payout_date'])}, "
        f"chờ thêm 1 ngày làm việc đến hết {date_vi(finding['grace_deadline_date'])}."
    )


def proposal_note_vi(finding: dict[str, Any]) -> str:
    """What the shop is asked to approve. Same wording as proposalNoteVi in the frontend."""
    amt = vnd_vi(abs(finding.get("action_amount_vnd") or finding.get("open_exposure_vnd") or 0))
    held = vnd_vi(abs(finding.get("open_exposure_vnd") or 0))
    partner = finding.get("provider_code") or finding.get("channel_code") or "đối tác"
    oid = finding["order_id"]
    notes = {
        "CANCEL_NOT_REFUNDED": f"Đề xuất hoàn khách {amt} của đơn đã hủy {oid} (shop đang giữ {held} sau phí) và ghi đảo doanh thu.",
        "DUPLICATE_CAPTURE": f"Đề xuất hoàn khách một lần thu trùng {amt} của đơn {oid} (shop đang giữ thừa {held} sau phí) và ghi nhận khoản phải trả khách.",
        "COD_NOT_REMITTED": f"Đề nghị {partner} chuyển {amt} tiền COD còn thiếu của đơn {oid}.",
        "SETTLEMENT_LATE": f"Đề nghị {partner} tra soát khoản {amt} về trễ hạn của đơn {oid}.",
        "PROVIDER_HOLD": f"Gửi chứng từ để {partner} chuyển lại {amt} đang tạm giữ của đơn {oid}.",
        "FEE_OVERCHARGE": f"Đề nghị {partner} trả lại {amt} phí thu cao hơn hợp đồng ở đơn {oid}.",
        "SHIPPING_OMITTED": f"Đề nghị {partner} trả bù {amt} tiền ship còn thiếu của đơn {oid}.",
        "PAYOUT_NETTING": f"Khiếu nại {partner} khoản phạt {amt} dù đơn {oid} giao đúng hạn.",
        "CHARGEBACK": f"Chuẩn bị chứng từ giao hàng, hóa đơn để phản hồi tranh chấp thẻ {amt} của đơn {oid}.",
        "PARTIAL_PAYMENT": f"Thu nốt {amt} khách còn thiếu ở đơn {oid}, hoặc duyệt giảm giá.",
        "TRANSFER_UNMATCHED": f"Gắn khoản chuyển khoản {amt} đã nhận vào đơn {oid}, không thu lại của khách.",
        "ORDER_MAPPING_ERROR": f"Gắn lại giao dịch {amt} về đúng đơn và cập nhật công nợ đơn {oid}.",
        "FALSE_PAYMENT_SUCCESS": f"Kiểm tra lại biên lai: đơn {oid} báo đã thu {amt} nhưng chưa có tiền về.",
        "CASH_DRAWER_SHORT": f"Kiểm tra lại ca thu ngân: thiếu {amt} tiền mặt ở đơn {oid}.",
    }
    return notes.get(
        finding.get("root_cause_code", ""),
        f"Điều chỉnh sổ {amt} cho đơn {oid}. Tiền thực tế đã về đủ.",
    )
