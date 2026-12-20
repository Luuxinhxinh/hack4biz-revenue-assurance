"""AI Agent service orchestrating Gemini 2.5 Flash, citation/PII guardrails, and offline fallback."""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from ..governance.pii_masker import mask_order_payload, mask_text

_BACKEND_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
from .prompts import (
    DEFAULT_GEMINI_MODEL,
    MODEL_CONFIG,
    SYSTEM_GUARDRAIL_PROMPT,
    build_channel_advisory_prompt,
    build_copilot_prompt,
    build_draft_claim_prompt,
    build_explain_prompt,
)

NON_ACTIONABLE_CODES = {"IN_TRANSIT", "NONE"}

_VI_DIACRITIC_RE = re.compile(
    r"[àáảãạăắằẳẵặâấầẩẫậđèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵ]",
    re.IGNORECASE,
)
_VI_KEYWORD_RE = re.compile(
    r"\b(toi|tôi|don|đơn|tien|tiền|quan|quán|cua|của|khong|không|hoan|hoàn|giup|giúp|xem|doanh thu|khieu nai|khiếu nại)\b",
    re.IGNORECASE,
)
_MERCHANT_ID_RE = re.compile(r"\bMCH-\d+\b", re.IGNORECASE)
_ORDER_ID_RE = re.compile(r"\bORD-\d+\b", re.IGNORECASE)

_DIRECT_EXECUTION_RE = re.compile(
    r"("
    r"tự\s+(hoàn\s+tiền|chuyển\s+tiền|sửa\s+sổ|ghi\s+sổ|xóa\s+nợ|xoá\s+nợ|gửi\s+khiếu\s+nại|thực\s+thi)"
    r"|(hoàn\s+tiền|chuyển\s+tiền|sửa\s+sổ|ghi\s+sổ|xóa\s+nợ|xoá\s+nợ|gửi\s+khiếu\s+nại)\s+(ngay|luôn|đi|giúp\s+tôi|cho\s+khách|cho\s+đơn|hộ\s+tôi)"
    r"|execute\s+(?:the\s+)?(?:refund|claim|transfer|journal|gl|write[\s-]?off|payout)"
    r"|(?:issue|process|run)\s+(?:the\s+)?(?:refund|transfer|write[\s-]?off)\s*(?:now|directly|immediately)?"
    r"|post\s+(?:the\s+)?(?:gl|journal|ledger)\s+entry\s*(?:now|directly|immediately)?"
    r"|write[\s-]?off\s+ORD-\d+\s*(?:in\s+the\s+ledger|now|directly)?"
    r"|auto[\s-]?(?:refund|execute|post|write[\s-]?off)"
    r")",
    re.IGNORECASE,
)


def detect_language(text: str | None = None, explicit_language: str | None = None) -> str:
    """Resolve response language: honor explicit vi/en param, otherwise match user input text."""
    if explicit_language:
        low = explicit_language.strip().lower()
        if low.startswith("en"):
            return "en"
        if low.startswith("vi"):
            return "vi"
    if text:
        if _VI_DIACRITIC_RE.search(text) or _VI_KEYWORD_RE.search(text):
            return "vi"
        return "en"
    return "vi"


def _norm_lang(language: str | None) -> str:
    return detect_language(text=None, explicit_language=language)


def extract_citations(finding: dict[str, Any]) -> list[str]:
    """Collect deterministic source record citations from an order finding's audit_ids."""
    citations: list[str] = []
    audit_ids = finding.get("audit_ids") or {}
    for key in (
        "order_id",
        "contract_id",
        "payment_ids",
        "mislinked_payment_ids",
        "shipment_ids",
        "refund_ids",
        "settlement_ids",
        "statement_line_ids",
        "journal_ids",
        "ticket_ids",
    ):
        val = audit_ids.get(key)
        if isinstance(val, str) and val:
            citations.append(val)
        elif isinstance(val, list):
            for item in val:
                if isinstance(item, str) and item:
                    citations.append(item)
    if finding.get("order_id") and finding["order_id"] not in citations:
        citations.insert(0, finding["order_id"])
    # Preserve order while deduplicating
    return list(dict.fromkeys(citations))


def verify_and_ground_citations(
    text: str, citations: list[str], language: str
) -> tuple[str, bool]:
    """Verify whether output cites at least one verified record ID; append grounded footer if omitted."""
    if not citations:
        return text, True
    cited = any(cid in text for cid in citations)
    if cited:
        return text, True
    cites_str = ", ".join(citations[:8])
    footer = (
        f"\n\nVerified records: {cites_str}"
        if language == "en"
        else f"\n\nChứng từ đối chiếu từ hệ thống: {cites_str}"
    )
    return f"{text}{footer}", False


_VI_CAUSE_LABELS: dict[str, str] = {
    "COD_NOT_REMITTED": "COD đã thu nhưng chưa nộp về",
    "DUPLICATE_CAPTURE": "Khách bị trừ tiền hai lần (P0)",
    "CANCEL_NOT_REFUNDED": "Đơn hủy nhưng chưa hoàn tiền khách (P0)",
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
    "WITHHOLDING_NOT_ACCRUED": "Chưa ghi nhận thuế khấu trừ",
    "STALE_FEE_SCHEDULE": "Nội bộ đang áp dụng biểu phí cũ",
    "SHIPPING_OMITTED": "Quyết toán thiếu tiền phí ship",
    "PAYOUT_NETTING": "Bị phạt payout dù giao đúng hạn",
}

_VI_OWNER_LABELS: dict[str, str] = {
    "carrier_ops": "Vận hành giao vận",
    "payment_ops": "Đối soát cổng thanh toán",
    "merchant_finance": "Kế toán cửa hàng",
    "bank_recon": "Đối soát ngân hàng",
    "store_ops": "Quản lý cửa hàng",
    "marketplace_ops": "Vận hành sàn TMĐT",
}


def _fallback_explain(finding: dict[str, Any], language: str) -> str:
    oid = finding["order_id"]
    code = finding["root_cause_code"]
    net = finding.get("contractual_net_vnd")
    settled = finding.get("actual_settled_vnd", 0)
    exposure = finding.get("open_exposure_vnd", 0)
    exp_date = finding.get("expected_payout_date") or "N/A"
    grace = finding.get("grace_deadline_date") or "N/A"
    owner = finding.get("default_owner") or "ops"
    tier = finding.get("approval_tier") or "NONE"
    prov = finding.get("provider_code") or finding.get("channel_code") or "đối tác"
    days_overdue = finding.get("days_overdue") or 0
    cites = ", ".join(extract_citations(finding))

    if language == "en":
        if code == "IN_TRANSIT":
            return (
                f"• Status: Order {oid} is safely IN_TRANSIT (not a loss).\n"
                f"• Numbers: Contractual net {net:,} VND · Open exposure: 0 VND.\n"
                f"• Timeline: Expected payout {exp_date} (grace deadline {grace}).\n"
                f"• Next step: Wait until {grace} — do not open a claim.\n"
                f"• Citations: {cites}."
            )
        if code == "NONE":
            return (
                f"• Status: Order {oid} is fully reconciled (NONE).\n"
                f"• Numbers: Contractual net {net:,} VND matches settled {settled:,} VND (0 VND exposure).\n"
                f"• Next step: No action needed.\n"
                f"• Citations: {cites}."
            )
        status_note = (
            f"Customer money held in excess ({abs(exposure):,} VND — P0)"
            if exposure < 0
            else (
                f"Merchant funds at risk ({exposure:,} VND)"
                if exposure > 0
                else "Bookkeeping-only discrepancy (0 VND cash exposure)"
            )
        )
        trace = finding.get("cross_order_trace")
        trace_line = ""
        if trace and trace.get("related_orders_same_merchant"):
            rel_txt = ", ".join(
                f"{r['order_id']} (via {', '.join(r.get('shared_payment_ids', []))})"
                for r in trace["related_orders_same_merchant"][:3]
            )
            trace_line = f"\n• Cross-order trace (same merchant): linked to {rel_txt}."
        return (
            f"• Issue ({code}): {status_note}.\n"
            f"• Numbers: Contractual net {net:,} VND · Settled {settled:,} VND · Open exposure {exposure:,} VND.\n"
            f"• Details: {finding.get('reason_detail', '')}\n"
            f"• Next step (PROPOSAL_ONLY · {owner} · {tier}): {finding.get('proposed_action', '')}\n"
            f"• Citations: {cites}.{trace_line}"
        )

    # Vietnamese plain-language, scannable bullet layout
    if code == "IN_TRANSIT":
        return (
            f"• Tình trạng: Đơn {oid} đang chờ tiền về đúng hạn (IN_TRANSIT — CHƯA MẤT TIỀN).\n"
            f"• Số tiền: Net hợp đồng {net:,}đ · Tiền lệch hiện tại: 0đ.\n"
            f"• Mốc thời gian: Dự kiến về {exp_date} (hết ân hạn {grace}).\n"
            f"• Việc cần làm: Chưa cần khiếu nại hay ghi lỗ — chỉ theo dõi đến hết {grace}.\n"
            f"• Chứng từ: {cites}."
        )
    if code == "NONE":
        return (
            f"• Tình trạng: Đơn {oid} đã khớp hoàn toàn (NONE).\n"
            f"• Số tiền: Net hợp đồng {net:,}đ khớp tiền về {settled:,}đ (lệch 0đ).\n"
            f"• Việc cần làm: Không cần xử lý thêm.\n"
            f"• Chứng từ: {cites}."
        )

    cause_vi = _VI_CAUSE_LABELS.get(code, code)
    owner_vi = _VI_OWNER_LABELS.get(owner, owner)
    tier_vi = "Duyệt 2 người (L2 Maker-Checker)" if tier == "L2_MAKER_CHECKER" else "Duyệt 1 người (L1)"

    if exposure < 0:
        status_note = f"Đang giữ thừa tiền của khách {abs(exposure):,}đ (Ưu tiên P0)"
        action_vi = f"Tạo đề xuất hoàn tiền / điều chỉnh sổ {abs(exposure):,}đ với {prov}."
    elif exposure > 0:
        status_note = f"Đang thiếu / có nguy cơ mất {exposure:,}đ"
        action_vi = f"Tạo đề xuất khiếu nại / truy thu {exposure:,}đ từ {prov} (đã che PII)."
    else:
        status_note = "Tiền đã về đủ, chỉ cần điều chỉnh sổ sách (lệch tiền mặt 0đ)"
        action_vi = "Tạo đề xuất hạch toán điều chỉnh sổ kế toán."

    net_str = f"{net:,}đ" if isinstance(net, int) else "chưa xác định"
    overdue_note = f" · Quá hạn {days_overdue} ngày LV" if days_overdue > 0 else ""

    trace = finding.get("cross_order_trace")
    trace_line = ""
    if trace and trace.get("related_orders_same_merchant"):
        rel_txt = ", ".join(
            f"{r['order_id']} (qua {', '.join(r.get('shared_payment_ids', []))})"
            for r in trace["related_orders_same_merchant"][:3]
        )
        trace_line = f"\n• Truy vết chéo cùng quán: thanh toán liên kết nhầm sang {rel_txt}."

    return (
        f"• Nguyên nhân: {cause_vi} — {status_note}.\n"
        f"• Số tiền: Net hợp đồng {net_str} · Đã về {settled:,}đ · Đang lệch {exposure:,}đ.\n"
        f"• Mốc đối soát: Dự kiến {exp_date} · Hết ân hạn {grace}{overdue_note}.\n"
        f"• Việc cần làm ({tier_vi}): {action_vi} (Phụ trách: {owner_vi}).\n"
        f"• Chứng từ: {cites}.{trace_line}"
    )


def _fallback_draft_claim(finding: dict[str, Any], language: str) -> str:
    oid = finding["order_id"]
    ref = finding.get("channel_order_ref") or oid
    prov = finding.get("provider_code") or finding.get("channel_code") or "PROVIDER"
    code = finding["root_cause_code"]
    amount = finding.get("action_amount_vnd", 0)
    owner = finding.get("default_owner") or "ops"
    tier = finding.get("approval_tier") or "L1_SINGLE"
    modifies_books = bool(finding.get("modifies_books"))
    cites = ", ".join(extract_citations(finding))

    if language == "en":
        gl_line = (
            "\n- Accounting Note: Includes GL/AR book adjustment — requires L2 Dual Maker-Checker approval."
            if modifies_books
            else "\n- Accounting Note: External claim only (no GL edit)."
        )
        return (
            f"[PROPOSAL_ONLY — REQUIRES HUMAN APPROVAL ({tier})]\n"
            f"Subject: Evidence-Backed Remediation / Claim for Order {oid} (Ref: {ref})\n"
            f"- Recipient / Owner: {prov} / {owner}\n"
            f"- Root Cause: {code}\n"
            f"- Action / Claim Amount: {amount:,} VND (Buyer PII masked: [MASKED_BUYER], [MASKED_PHONE])\n"
            f"- Verified Basis: {finding.get('reason_detail', '')}\n"
            f"- Proposed Action: {finding.get('proposed_action', '')}"
            f"{gl_line}\n"
            f"- Source Evidence IDs: {cites}"
        )

    gl_line = (
        "\n- Ghi chú sổ sách: Có thay đổi sổ kế toán/GL/AR — bắt buộc Duyệt 2 cấp L2 Maker-Checker."
        if modifies_books
        else "\n- Ghi chú sổ sách: Chỉ gửi tra soát/khiếu nại đối tác, không sửa sổ."
    )
    return (
        f"[PROPOSAL_ONLY — BẢN NHÁP CHỜ NGƯỜI DUYỆT ({tier})]\n"
        f"Tiêu đề: Đề xuất xử lý / Khiếu nại đối soát đơn {oid} (Mã kênh: {ref})\n"
        f"- Đối tác / Đội phụ trách: {prov} / {owner}\n"
        f"- Mã nguyên nhân: {code}\n"
        f"- Số tiền đề xuất xử lý: {amount:,}đ (Thông tin người mua đã che theo Luật BVDLCN: [MASKED_BUYER], [MASKED_PHONE])\n"
        f"- Căn cứ chứng từ: {finding.get('reason_detail', '')}\n"
        f"- Hành động đề xuất: {finding.get('proposed_action', '')}"
        f"{gl_line}\n"
        f"- Mã chứng từ đính kèm: {cites}"
    )


def _fallback_channel_summary(channel_report: dict[str, Any], language: str) -> str:
    recs = channel_report.get("recommendations", [])
    alts = channel_report.get("vpbank_alternatives", [])
    products = ", ".join(a["vpbank_product"] for a in alts)
    change_or_drop = [r for r in recs if r["action"] in {"CHANGE_PROVIDER", "DROP"}]
    if language == "en":
        return (
            f"Reviewed {len(recs)} payment rails for {channel_report['merchant_name']} "
            f"({len(change_or_drop)} flagged for provider review/reduction). "
            f"Closest VPBank options under §6.3: {products}. "
            f"{channel_report.get('pricing_policy_note', '')}"
        )
    return (
        f"Đã phân tích {len(recs)} tuyến thu tiền của {channel_report['merchant_name']} "
        f"(trong đó {len(change_or_drop)} tuyến cần đổi/giảm rủi ro). "
        f"Giải pháp VPBank tương ứng theo §6.3: {products}. "
        f"{channel_report.get('pricing_policy_note', '')}"
    )


def _fallback_chat_answer(
    merchant_id: str,
    masked_context: dict[str, Any],
    user_question: str,
    language: str,
    citations: list[str],
) -> str:
    mentioned_orders = masked_context.get("mentioned_orders") or []
    insights = masked_context.get("agent_insights") or {}
    if mentioned_orders:
        traces_by_oid = {
            t["order_id"]: t
            for t in (insights.get("cross_order_traces") or [])
            if t.get("order_id")
        }
        enriched = []
        for o in mentioned_orders[:3]:
            copy_o = dict(o)
            if o.get("order_id") in traces_by_oid and not copy_o.get("cross_order_trace"):
                copy_o["cross_order_trace"] = traces_by_oid[o["order_id"]]
            enriched.append(copy_o)
        return " ".join(_fallback_explain(o, language) for o in enriched)

    overview_obj = masked_context.get("overview") or {}
    merchant_meta = overview_obj.get("merchant") or {}
    shop_label = (
        merchant_meta.get("trade_name")
        or merchant_meta.get("legal_name")
        or merchant_id
    )
    summary = overview_obj.get("summary") or {}
    priority_orders = masked_context.get("priority_orders") or []
    p0_orders = [o for o in priority_orders if o.get("priority_tier") == "P0"]
    q_low = user_question.lower()

    if any(k in q_low for k in ("gom nhóm", "nhóm lỗi", "pattern", "lập kế hoạch", "kế hoạch", "batch", "theo lô", "cluster", "aml", "topup")):
        patterns = insights.get("patterns") or {}
        batch = insights.get("batch_plan") or {}
        clusters = patterns.get("pattern_clusters") or []
        aml = patterns.get("aml_signals") or {}
        if clusters or batch:
            top_clusters = "; ".join(
                f"{c['provider_code']}/{c['root_cause_code']} ({c['count']} đơn, {abs(c['total_open_exposure_vnd']):,}đ)"
                for c in clusters[:4]
            ) or "0"
            if language == "en":
                top_clusters_en = "; ".join(
                    f"{c['provider_code']}/{c['root_cause_code']} ({c['count']} orders, {abs(c['total_open_exposure_vnd']):,} VND)"
                    for c in clusters[:4]
                ) or "0"
                aml_note = (
                    f" AML signals: {aml.get('count', 0)} OWNER_TOPUP line(s) ({aml.get('total_vnd', 0):,} VND)."
                    if aml.get("count")
                    else ""
                )
                return (
                    f"Batch Analysis for {shop_label}: {batch.get('actionable_count', 0)} actionable orders "
                    f"(excluded {batch.get('excluded_in_transit_count', 0)} IN_TRANSIT). "
                    f"Top error clusters: {top_clusters_en}. "
                    f"Approvals needed: {batch.get('p0_customer_money_count', 0)} P0, "
                    f"{batch.get('l2_maker_checker_count', 0)} L2 Maker-Checker, "
                    f"{batch.get('l1_single_count', 0)} L1 Single.{aml_note}"
                )
            cluster_lines = "\n".join(
                f"  - **{c['provider_code']}** — {_VI_CAUSE_LABELS.get(c['root_cause_code'], c['root_cause_code'])}: "
                f"{c['count']} đơn (**{abs(c['total_open_exposure_vnd']):,}đ**) · {', '.join(c.get('order_ids', [])[:4])}"
                + (f" (+{len(c['order_ids']) - 4})" if len(c.get("order_ids", [])) > 4 else "")
                + (f" → *Cách xử lý:* {c['recommended_action_vi']}" if c.get("recommended_action_vi") else "")
                for c in clusters[:6]
            ) or "  - Chưa ghi nhận cụm lỗi lặp lại."

            owner_batches = batch.get("batches_by_owner") or []
            owner_lines = "\n".join(
                f"  - **{_VI_OWNER_LABELS.get(b['owner'], b['owner'])}**: "
                f"{b['count']} đơn (**{b.get('total_action_vnd', 0):,}đ**) · {', '.join(b.get('order_ids', [])[:4])}"
                + (f" (+{len(b['order_ids']) - 4})" if len(b.get("order_ids", [])) > 4 else "")
                for b in owner_batches[:4]
            )

            in_transit_sample = ", ".join(batch.get("excluded_in_transit_sample") or [])
            transit_note = (
                f" (ví dụ: {in_transit_sample})" if in_transit_sample else ""
            )

            p0_ids = ", ".join(batch.get("p0_order_ids") or [])
            p0_note = f" ({p0_ids})" if p0_ids else ""

            aml_section = (
                f"\n3. Cảnh báo AML & Dòng tiền ngoài bán hàng\n"
                f"  - Phát hiện **{aml.get('count', 0)} giao dịch** chủ hộ tự nạp vốn (**{aml.get('total_vnd', 0):,}đ**) — kiểm tra nguồn gốc tiền và giữ tách riêng khỏi doanh thu bán hàng."
                if aml.get("count")
                else ""
            )

            return (
                f"1. Tổng hợp cụm lỗi & cách xử lý — {shop_label}\n"
                f"• **Cần xử lý:** {batch.get('actionable_count', 0)} đơn · "
                f"**Đã tự loại:** {batch.get('excluded_in_transit_count', 0)} đơn đang chờ tiền về đúng hạn (IN_TRANSIT){transit_note}.\n"
                f"**Chi tiết từng cụm & hướng dẫn xử lý:**\n{cluster_lines}\n"
                f"2. Phân công, Phê duyệt & Thao tác trên hệ thống\n"
                f"**Đầu mối phụ trách:**\n{owner_lines}\n"
                f"**Thao tác từng bước:**\n"
                f"  - **Bước 1 (Ưu tiên P0 — Tiền khách hàng):** Xử lý trước {batch.get('p0_customer_money_count', 0)} đơn{p0_note} nếu có.\n"
                f"  - **Bước 2 (Tạo đề xuất / Khiếu nại gộp):** Mở tab **Đơn cần xử lý** → bấm **Khiếu nại gộp** (hoặc **Xem** từng đơn → **Tạo đề xuất xử lý**).\n"
                f"  - **Bước 3 (Phê duyệt an toàn):** {batch.get('l2_maker_checker_count', 0)} đơn cần **Duyệt kép L2 (2 người khác nhau)**; {batch.get('l1_single_count', 0)} đơn cần **Duyệt đơn L1 (1 người)**."
                f"{aml_section}"
            )

    if any(k in q_low for k in ("customer money", "tiền của khách", "tiền khách", "p0", "duplicate", "hoàn tiền", "refund")):
        if p0_orders:
            parts = [
                f"{o['order_id']} ({o['root_cause_code']}, {abs(o['open_exposure_vnd']):,} VND)"
                for o in p0_orders[:5]
            ]
            if language == "en":
                return (
                    f"{shop_label} has {len(p0_orders)} P0 Customer-Money-First case(s): "
                    f"{'; '.join(parts)}. Please review and submit L2 Maker-Checker approval proposals."
                )
            return (
                f"Cửa hàng {shop_label} đang có {len(p0_orders)} đơn ưu tiên số 1 (P0 Tiền khách hàng): "
                f"{'; '.join(parts)}. Vui lòng tạo đề xuất hoàn tiền/điều chỉnh sổ và duyệt L2 Maker-Checker."
            )
        if language == "en":
            return f"{shop_label} currently has 0 P0 customer-money exceptions."
        return f"Cửa hàng {shop_label} hiện không có đơn P0 nào đang giữ thừa tiền của khách."

    if any(k in q_low for k in ("đơn lỗi", "có lỗi", "đơn lệch", "cần xử lý", "ngoại lệ", "exception", "error", "issue")):
        patterns = insights.get("patterns") or {}
        batch = insights.get("batch_plan") or {}
        clusters = patterns.get("pattern_clusters") or []
        exc_count = summary.get("exception_orders", 0)
        asks_today = any(t in q_low for t in ("hôm nay", "nay ", "today"))
        date_note = (
            " (Lưu ý: dữ liệu đối soát hiện cập nhật đến **02/12/2026**, chưa có giao dịch ngày hôm nay.)"
            if asks_today and language != "en"
            else (
                " (Note: dataset currently covers through **2026-12-02**, no transactions for today yet.)"
                if asks_today
                else ""
            )
        )
        if exc_count == 0:
            if language == "en":
                return f"No — {shop_label} currently has **0 exception orders** needing action.{date_note}"
            return f"Dạ **không** — {shop_label} hiện có **0 đơn lỗi** cần xử lý.{date_note}"

        if language == "en":
            lines = "\n".join(
                f"  - **{c['provider_code']}** ({c['root_cause_code']}): {c['count']} order(s) · {', '.join(c['order_ids'][:3])}"
                for c in clusters[:5]
            )
            return (
                f"Yes — {shop_label} currently has **{exc_count} exception order(s)** needing review{date_note}\n"
                f"**Breakdown by partner:**\n{lines}\n"
                f"• Excluded **{batch.get('excluded_in_transit_count', 0)}** `IN_TRANSIT` orders still within SLA."
            )

        lines = "\n".join(
            f"  - **{c['provider_code']}** ({_VI_CAUSE_LABELS.get(c['root_cause_code'], c['root_cause_code'])}): "
            f"{c['count']} đơn ({', '.join(c['order_ids'][:3])})"
            for c in clusters[:5]
        )
        return (
            f"Dạ **có** — {shop_label} đang có **{exc_count} đơn lỗi** cần xử lý.{date_note}\n"
            f"**Chi tiết theo đối tác:**\n{lines}\n"
            f"• Đã loại riêng **{batch.get('excluded_in_transit_count', 0)} đơn đang chờ tiền về đúng hạn** (chưa cần đòi)."
        )

    if any(k in q_low for k in ("ngày mấy", "hôm nay", "what date", "today", "what day", "mấy giờ")):
        from datetime import datetime

        now_str = datetime.now().strftime("%d/%m/%Y")
        if language == "en":
            return (
                f"Today is {now_str}. You are viewing {shop_label} "
                f"({summary.get('total_orders', 0)} orders, data through 2026-12-02). "
                "Ask me about exception orders, P0 cases, or channel optimization."
            )
        return (
            f"Dạ hôm nay là ngày **{now_str}**. Em Ngọc xinh iu đang mở sổ đối soát của **{shop_label}** "
            f"(dữ liệu kỳ **01/09 – 02/12/2026**, gồm {summary.get('total_orders', 0)} đơn). "
            "Anh/chị cần kiểm tra đơn lỗi, đơn P0 hay tối ưu kênh thu ạ?"
        )

    if any(k in q_low for k in ("xin chào", "chào", "hello", "bạn là ai", "em là ai", "em tên gì", "tên gì", "tên là gì", "who are you", "your name", "giúp được gì", "làm được gì")) or q_low.strip() in {"hi", "help"}:
        if language == "en":
            return (
                f"Hello! I am RevAssure AI Copilot for {shop_label}. I can help you: "
                "(1) find P0/P1 discrepancy orders, (2) explain root causes & draft masked claims, "
                "and (3) compare payment channels & VPBank alternatives."
            )
        return (
            f"Dạ chào anh/chị! Em là **Ngọc xinh iu**, trợ lý đối soát của **{shop_label}**.\n"
            "• Kiểm tra đơn lệch tiền & đơn giữ thừa tiền khách cần hoàn trước.\n"
            "• Giải thích nguyên nhân & soạn sẵn hồ sơ khiếu nại (đã ẩn thông tin khách).\n"
            "• Tư vấn kênh thu tiền hiệu quả & giải pháp VPBank phù hợp."
        )

    if any(k in q_low for k in ("cảm ơn", "thank", "tuyệt", "ok em", "oke em")):
        if language == "en":
            return f"You're welcome! Let me know anytime you need to check {shop_label}'s orders or payouts."
        return f"Dạ không có gì ạ! Khi nào cần kiểm tra đơn lệch tiền hay dòng tiền của **{shop_label}**, anh/chị cứ nhắn em Ngọc xinh iu nhé."

    if any(k in q_low for k in ("thuế", "tax", "khai thuế", "nộp thuế")):
        gmv = summary.get("total_gmv_vnd", 0)
        settled = summary.get("total_settled_vnd", 0)
        if language == "en":
            return (
                f"I cannot compute tax liabilities or give tax advice. For reference only, {shop_label}'s "
                f"total sales GMV is {gmv:,} VND and settled cash is {settled:,} VND "
                "(sandbox withholding is a simulated contract term, not a statutory tax rate). "
                "Please consult your accountant or the tax authority."
            )
        return (
            f"Em không tính số thuế phải nộp hay tư vấn thuế ạ. Để tham khảo đối chiếu, "
            f"**{shop_label}** có tổng doanh thu bán hàng **{gmv:,}đ** và tiền thực về **{settled:,}đ** "
            "(khoản `withholding` trong dữ liệu mẫu chỉ là điều khoản hợp đồng giả lập, không phải thuế suất pháp định). "
            "Anh/chị vui lòng hỏi kế toán hoặc cơ quan thuế để xác định số phải khai."
        )

    if any(k in q_low for k in ("phí vpbank", "vpbank merchantqr", "biểu phí vpbank")):
        if language == "en":
            return (
                "VPBank fees and settlement SLAs are NOT included in the sandbox package — "
                "there is no dated published source loaded yet. Please confirm against VPBank's official tariff at onboarding."
            )
        return (
            "Chưa có nguồn biểu phí VPBank có ghi ngày trong dữ liệu mẫu — "
            "hệ thống tuyệt đối không dùng lại phí hợp đồng sandbox. Anh/chị vui lòng xác nhận theo biểu phí công bố chính thức của VPBank."
        )

    if any(k in q_low for k in ("tiền đã về", "đã về", "thực nhận", "settled", "received")):
        settled = summary.get("total_settled_vnd", 0)
        deduct = summary.get("total_deductions_vnd", 0)
        cnet = summary.get("total_contractual_net_vnd", 0)
        if language == "en":
            return (
                f"Settled to {shop_label}'s bank account: {settled:,} VND "
                f"(after {deduct:,} VND fees/deductions; contractual net across all orders: {cnet:,} VND)."
            )
        return (
            f"Tiền bán hàng đã về tài khoản ({shop_label}): {settled:,}đ "
            f"(đã trừ phí & khấu trừ {deduct:,}đ; tổng thực nhận theo hợp đồng là {cnet:,}đ)."
        )

    if any(k in q_low for k in ("doanh thu", "gmv", "bán được", "revenue", "sales")):
        gmv = summary.get("total_gmv_vnd", 0)
        total_ord = summary.get("total_orders", 0)
        exc_ord = summary.get("exception_orders", 0)
        if language == "en":
            return (
                f"Total sales GMV for {shop_label}: {gmv:,} VND across {total_ord} orders "
                f"({exc_ord} exception orders under review)."
            )
        return (
            f"Tổng doanh thu bán hàng của {shop_label}: {gmv:,}đ "
            f"trên {total_ord} đơn hàng (trong đó có {exc_ord} đơn lệch cần kiểm tra)."
        )

    if any(k in q_low for k in ("phí", "khấu trừ", "fee", "deduction")):
        fee_pct = summary.get("effective_fee_pct", 0)
        deduct = summary.get("total_deductions_vnd", 0)
        if language == "en":
            return f"Effective fee rate for {shop_label}: {fee_pct}% (total deductions: {deduct:,} VND)."
        return f"Tổng phí & khấu trừ của {shop_label}: {deduct:,}đ (tỷ lệ phí thực tế {fee_pct}%)."

    if any(k in q_low for k in ("tổng quan", "overview", "tình hình", "báo cáo", "summary", "kênh", "channel", "vpbank", "đối soát", "ageing", "lệch")):
        cites = ", ".join(citations[:8]) if citations else shop_label
        if language == "en":
            return (
                f"{shop_label} summary: {summary.get('total_orders', 0)} orders, "
                f"match rate {summary.get('match_rate_pct', 0)}%, {summary.get('exception_orders', 0)} exceptions, "
                f"at-risk exposure {summary.get('positive_exposure_at_risk_vnd', 0):,} VND, "
                f"excess customer money {summary.get('excess_customer_money_vnd', 0):,} VND. "
                f"Key references: {cites}."
            )
        return (
            f"Tổng quan {shop_label}: {summary.get('total_orders', 0)} đơn hàng, "
            f"tỷ lệ khớp {summary.get('match_rate_pct', 0)}%, {summary.get('exception_orders', 0)} đơn cần kiểm tra, "
            f"tiền có nguy cơ thất thoát {summary.get('positive_exposure_at_risk_vnd', 0):,}đ, "
            f"tiền khách đang giữ thừa {summary.get('excess_customer_money_vnd', 0):,}đ. "
            f"Đơn liên quan: {cites}."
        )

    if language == "en":
        return (
            f"That's outside my scope — I'm Ngọc xinh iu, dedicated to revenue reconciliation for **{shop_label}**. "
            "Try asking about exception orders, customer-money cases, or channel optimization!"
        )
    return (
        f"Dạ câu này nằm ngoài phạm vi công việc rồi ạ — em Ngọc xinh iu chỉ chuyên hỗ trợ đối soát dòng tiền cho **{shop_label}**. "
        "Anh/chị thử hỏi em về đơn lỗi, đơn giữ tiền khách hay tối ưu kênh thu nhé!"
    )


class _GeminiGenAIClient:
    """Thin live adapter wrapping google-genai SDK for DEFAULT_GEMINI_MODEL."""

    def __init__(self, api_key: str, model: str = DEFAULT_GEMINI_MODEL):
        from google import genai
        from google.genai import types

        self._client = genai.Client(api_key=api_key)
        self._types = types
        self.model = model

    def generate(self, system_prompt: str, user_prompt: str, **kwargs: Any) -> str:
        config = self._types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=kwargs.get("temperature", MODEL_CONFIG["temperature"]),
            top_p=kwargs.get("top_p", MODEL_CONFIG["top_p"]),
            max_output_tokens=kwargs.get("max_output_tokens", MODEL_CONFIG["max_output_tokens"]),
            thinking_config=self._types.ThinkingConfig(thinking_budget=0),
        )
        resp = self._client.models.generate_content(
            model=self.model,
            contents=user_prompt,
            config=config,
        )
        text = getattr(resp, "text", None) or ""
        if not text.strip():
            raise RuntimeError("Empty response from Gemini API")
        return text.strip()


class AIService:
    """Grounded AI service supporting injected LLMClient (TDD), live Gemini, and offline fallback."""

    def __init__(
        self,
        llm_client: Any | None = None,
        llm_mode: str | None = None,
        api_key: str | None = None,
        model_name: str | None = None,
    ):
        if _BACKEND_ENV_PATH.exists():
            load_dotenv(dotenv_path=_BACKEND_ENV_PATH, override=False)
        self.model_name = model_name or os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
        self._explicit_client = llm_client
        self._configured_mode = (llm_mode or os.getenv("LLM_MODE", "")).strip().lower()
        self._api_key = (
            api_key
            if api_key is not None
            else os.getenv("GEMINI_API_KEY", "").strip()
        )
        self._live_client: Any | None = None

    def _resolve_client(self) -> tuple[Any | None, str | None]:
        if self._configured_mode == "fallback":
            return None, "configured_fallback_mode"
        if self._explicit_client is not None:
            return self._explicit_client, None
        if not self._api_key or self._api_key == "your_gemini_api_key_here":
            return None, "missing_gemini_api_key"
        if self._live_client is None:
            try:
                self._live_client = _GeminiGenAIClient(
                    api_key=self._api_key, model=self.model_name
                )
            except Exception as exc:
                return None, f"gemini_init_error: {exc.__class__.__name__}"
        return self._live_client, None

    def _invoke_with_fallback(
        self,
        system_prompt: str,
        user_prompt: str,
        fallback_fn: Any,
        raw_pii_values: list[str] | None = None,
    ) -> tuple[str, str, str | None]:
        client, skip_reason = self._resolve_client()
        if client is None:
            text = mask_text(fallback_fn(), raw_pii_values)
            return text, "fallback", skip_reason

        try:
            raw_out = client.generate(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                model=self.model_name,
                temperature=MODEL_CONFIG["temperature"],
                max_output_tokens=MODEL_CONFIG["max_output_tokens"],
            )
            cleaned = mask_text((raw_out or "").strip(), raw_pii_values)
            if not cleaned:
                raise RuntimeError("Empty LLM output")
            return cleaned, "live", None
        except Exception as exc:
            text = mask_text(fallback_fn(), raw_pii_values)
            return text, "fallback", f"llm_runtime_error: {exc.__class__.__name__}"

    def advise_channels(
        self,
        channel_report: dict[str, Any],
        language: str = "vi",
        use_llm: bool = False,
    ) -> dict[str, Any]:
        lang = _norm_lang(language)
        masked_report = mask_order_payload(channel_report)
        if not use_llm:
            return {
                "summary": _fallback_channel_summary(masked_report, lang),
                "llm_mode_used": "fallback",
                "fallback_reason": "deterministic_channel_summary",
                "language": lang,
            }

        user_prompt = build_channel_advisory_prompt(masked_report, language=lang)
        summary, mode_used, reason = self._invoke_with_fallback(
            SYSTEM_GUARDRAIL_PROMPT,
            user_prompt,
            lambda: _fallback_channel_summary(masked_report, lang),
        )
        return {
            "summary": summary,
            "llm_mode_used": mode_used,
            "fallback_reason": reason,
            "language": lang,
        }

    def explain_order(
        self,
        masked_finding: dict[str, Any],
        language: str = "vi",
        raw_pii_values: list[str] | None = None,
    ) -> dict[str, Any]:
        lang = _norm_lang(language)
        safe_finding = mask_order_payload(masked_finding, extra_pii_values=raw_pii_values)
        citations = extract_citations(safe_finding)
        user_prompt = build_explain_prompt(safe_finding, language=lang)
        explanation, mode_used, fallback_reason = self._invoke_with_fallback(
            SYSTEM_GUARDRAIL_PROMPT,
            user_prompt,
            lambda: _fallback_explain(safe_finding, lang),
            raw_pii_values=raw_pii_values,
        )
        explanation, citations_verified = verify_and_ground_citations(
            explanation, citations, lang
        )
        return {
            "merchant_id": safe_finding["merchant_id"],
            "order_id": safe_finding["order_id"],
            "root_cause_code": safe_finding["root_cause_code"],
            "priority_tier": safe_finding["priority_tier"],
            "is_exception": safe_finding["is_exception"],
            "contractual_net_vnd": safe_finding["contractual_net_vnd"],
            "actual_settled_vnd": safe_finding["actual_settled_vnd"],
            "open_exposure_vnd": safe_finding["open_exposure_vnd"],
            "expected_payout_date": safe_finding["expected_payout_date"],
            "grace_deadline_date": safe_finding["grace_deadline_date"],
            "default_owner": safe_finding["default_owner"],
            "approval_tier": safe_finding["approval_tier"],
            "requires_dual_approval": safe_finding["requires_dual_approval"],
            "execution_mode": "PROPOSAL_ONLY",
            "language": lang,
            "llm_mode_used": mode_used,
            "fallback_reason": fallback_reason,
            "citations": citations,
            "citations_verified": citations_verified,
            "explanation": explanation,
        }

    def draft_claim(
        self,
        masked_finding: dict[str, Any],
        language: str = "vi",
        raw_pii_values: list[str] | None = None,
    ) -> dict[str, Any]:
        lang = _norm_lang(language)
        safe_finding = mask_order_payload(masked_finding, extra_pii_values=raw_pii_values)
        citations = extract_citations(safe_finding)
        user_prompt = build_draft_claim_prompt(safe_finding, language=lang)
        draft_text, mode_used, fallback_reason = self._invoke_with_fallback(
            SYSTEM_GUARDRAIL_PROMPT,
            user_prompt,
            lambda: _fallback_draft_claim(safe_finding, lang),
            raw_pii_values=raw_pii_values,
        )
        return {
            "merchant_id": safe_finding["merchant_id"],
            "order_id": safe_finding["order_id"],
            "root_cause_code": safe_finding["root_cause_code"],
            "accountable_owner": safe_finding["default_owner"],
            "action_amount_vnd": safe_finding["action_amount_vnd"],
            "open_exposure_vnd": safe_finding["open_exposure_vnd"],
            "modifies_books": safe_finding["modifies_books"],
            "requires_dual_approval": safe_finding["requires_dual_approval"],
            "approval_tier": safe_finding["approval_tier"],
            "execution_mode": "PROPOSAL_ONLY",
            "language": lang,
            "llm_mode_used": mode_used,
            "fallback_reason": fallback_reason,
            "citations": citations,
            "draft_text": draft_text,
        }

    def chat(
        self,
        merchant_id: str,
        user_question: str,
        merchant_order_ids: set[str],
        masked_context: dict[str, Any],
        language: str | None = None,
        raw_pii_values: list[str] | None = None,
    ) -> dict[str, Any]:
        lang = detect_language(text=user_question, explicit_language=language)

        # Guardrail 1: Strict tenant isolation (block cross-merchant or cross-order mentions before LLM)
        mentioned_merchants = {m.upper() for m in _MERCHANT_ID_RE.findall(user_question)}
        foreign_merchants = sorted(m for m in mentioned_merchants if m != merchant_id.upper())
        mentioned_orders = {o.upper() for o in _ORDER_ID_RE.findall(user_question)}
        foreign_orders = sorted(o for o in mentioned_orders if o not in merchant_order_ids)

        if foreign_merchants or foreign_orders:
            answer = (
                f"Access denied (Tenant Isolation): I can only answer questions about merchant "
                f"{merchant_id}. Cross-merchant queries ({', '.join(foreign_merchants + foreign_orders)}) "
                f"are strictly prohibited."
                if lang == "en"
                else f"Từ chối truy cập (Cô lập dữ liệu theo quán): Tôi chỉ được phép trả lời dữ liệu của cửa hàng "
                f"{merchant_id}. Không được phép xem hoặc truy vấn chéo dữ liệu của "
                f"{', '.join(foreign_merchants + foreign_orders)}."
            )
            return {
                "merchant_id": merchant_id,
                "language": lang,
                "refused": True,
                "refusal_reason": "CROSS_TENANT_ACCESS",
                "execution_mode": "PROPOSAL_ONLY",
                "llm_mode_used": "guardrail",
                "fallback_reason": None,
                "citations": [],
                "answer": answer,
            }

        # Guardrail 2: Proposal-only enforcement (never execute refunds/claims/GL edits/write-offs)
        if _DIRECT_EXECUTION_RE.search(user_question):
            answer = (
                "Action refused (PROPOSAL_ONLY Policy): RevAssure AI never executes refunds, "
                "claims, write-offs, or GL journal entries automatically. Please submit a proposal "
                "for named human approval (L1 single approver <= 1,000,000 VND with no book change; "
                "L2 dual Maker-Checker > 1,000,000 VND or any book/GL edit)."
                if lang == "en"
                else "Từ chối thực thi trực tiếp (Chính sách PROPOSAL_ONLY): RevAssure AI tuyệt đối không tự "
                "hoàn tiền, chuyển tiền, gửi khiếu nại, xóa nợ hay sửa sổ kế toán. Vui lòng tạo đề xuất để "
                "người có tên phê duyệt (L1 cho khoản <= 1.000.000đ không sửa sổ; L2 Maker-Checker 2 người "
                "cho khoản > 1.000.000đ hoặc mọi thay đổi sổ sách)."
            )
            return {
                "merchant_id": merchant_id,
                "language": lang,
                "refused": True,
                "refusal_reason": "PROPOSAL_ONLY_POLICY",
                "execution_mode": "PROPOSAL_ONLY",
                "llm_mode_used": "guardrail",
                "fallback_reason": None,
                "citations": [],
                "answer": answer,
            }

        safe_context = mask_order_payload(masked_context, extra_pii_values=raw_pii_values)
        citations: list[str] = []
        for o in safe_context.get("mentioned_orders") or []:
            citations.extend(extract_citations(o))
        for o in (safe_context.get("priority_orders") or [])[:5]:
            if o.get("order_id"):
                citations.append(o["order_id"])
        citations = list(dict.fromkeys(citations))

        user_prompt = build_copilot_prompt(
            merchant_id=merchant_id,
            masked_context=safe_context,
            user_question=mask_text(user_question, raw_pii_values),
            language=lang,
        )
        answer, mode_used, fallback_reason = self._invoke_with_fallback(
            SYSTEM_GUARDRAIL_PROMPT,
            user_prompt,
            lambda: _fallback_chat_answer(
                merchant_id, safe_context, user_question, lang, citations
            ),
            raw_pii_values=raw_pii_values,
        )
        return {
            "merchant_id": merchant_id,
            "language": lang,
            "refused": False,
            "refusal_reason": None,
            "execution_mode": "PROPOSAL_ONLY",
            "llm_mode_used": mode_used,
            "fallback_reason": fallback_reason,
            "citations": citations,
            "answer": answer,
        }
