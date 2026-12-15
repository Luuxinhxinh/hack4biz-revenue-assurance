"""Per-channel performance analytics, actionable recommendations, and honest §6.3 VPBank alternatives."""

from __future__ import annotations

from datetime import date
from typing import Any

from .calendar import count_business_days_between
from .reconciler import ReconciliationEngine

SNAPSHOT_SOURCE = "dataset/docs/vpbank-merchant-services-snapshot.md (read 2026-12-07)"

DISCLOSURE_VI = (
    "[GIẢ ĐỊNH MINH HỌA — KHÔNG PHẢI BIỂU PHÍ VPBANK] Biểu phí và thời gian quyết toán (SLA) "
    "của VPBank không có trong gói dữ liệu sandbox và tuyệt đối không sao chép từ hợp đồng giả lập; "
    "cần xác nhận theo biểu phí công bố chính thức của VPBank tại thời điểm đăng ký."
)
DISCLOSURE_EN = (
    "[ILLUSTRATIVE ASSUMPTION — NOT VPBANK PUBLISHED TARIFF] VPBank fees and settlement SLAs "
    "are not included in the sandbox package and never reuse sandbox contract rates; confirm "
    "against VPBank's official published tariff at onboarding."
)

MARKETPLACE_CHANNELS = {"SHOPEE", "TIKTOK", "LAZADA", "GRAB", "SFOOD"}


def normalize_language(lang: str | None) -> str:
    if not lang:
        return "vi"
    low = lang.strip().lower()
    if low.startswith("en"):
        return "en"
    return "vi"


def _compute_channel_metrics(orders: list[dict[str, Any]]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, str, str], dict[str, Any]] = {}
    speeds_by_key: dict[tuple[str, str, str], list[int]] = {}

    for o in orders:
        ch = o.get("channel_code") or "UNKNOWN"
        prov = o.get("provider_code") or "UNASSIGNED"
        meth = o.get("method_code") or "UNASSIGNED"
        key = (ch, prov, meth)

        g = groups.setdefault(
            key,
            {
                "channel_code": ch,
                "provider_code": prov,
                "method_code": meth,
                "orders": 0,
                "clean_orders": 0,
                "exception_orders": 0,
                "gmv_vnd": 0,
                "customer_payable_vnd": 0,
                "contractual_net_vnd": 0,
                "deductions_vnd": 0,
                "open_exposure_vnd": 0,
                "positive_exposure_vnd": 0,
                "excess_customer_money_vnd": 0,
                "root_cause_counts": {},
            },
        )
        g["orders"] += 1
        if o["is_exception"]:
            g["exception_orders"] += 1
            rc = o["root_cause_code"]
            g["root_cause_counts"][rc] = g["root_cause_counts"].get(rc, 0) + 1
        else:
            g["clean_orders"] += 1

        g["gmv_vnd"] += o["gmv_vnd"]
        g["customer_payable_vnd"] += o["customer_payable_vnd"]
        g["contractual_net_vnd"] += o["contractual_net_vnd"] or 0
        bd = o.get("breakdown")
        if bd:
            g["deductions_vnd"] += (
                bd["processing_fee_vnd"]
                + bd["commission_vnd"]
                + bd["withholding_vnd"]
                + bd["shipping_merchant_vnd"]
            )
        exp = o["open_exposure_vnd"]
        g["open_exposure_vnd"] += exp
        if exp > 0:
            g["positive_exposure_vnd"] += exp
        elif exp < 0:
            g["excess_customer_money_vnd"] += abs(exp)

        s_date = (o.get("settlement_summary") or {}).get("first_settlement_date")
        if meth == "CASH":
            speeds_by_key.setdefault(key, []).append(0)
        elif s_date:
            o_d = date.fromisoformat(o["order_time"][:10])
            s_d = date.fromisoformat(s_date)
            speeds_by_key.setdefault(key, []).append(count_business_days_between(o_d, s_d))

    metrics: list[dict[str, Any]] = []
    for key, g in groups.items():
        orders_cnt = g["orders"]
        payable = g["customer_payable_vnd"]
        speeds = speeds_by_key.get(key, [])
        g["match_rate_pct"] = round((g["clean_orders"] / orders_cnt * 100) if orders_cnt else 0.0, 1)
        g["effective_fee_pct"] = round((g["deductions_vnd"] / payable * 100) if payable else 0.0, 2)
        g["avg_settlement_speed_bd"] = round(sum(speeds) / len(speeds), 2) if speeds else 0.0
        metrics.append(g)

    metrics.sort(key=lambda x: (-x["gmv_vnd"], x["channel_code"], x["provider_code"], x["method_code"]))
    return metrics


def _build_recommendations(
    merchant: dict[str, Any],
    metrics: list[dict[str, Any]],
    language: str,
) -> list[dict[str, Any]]:
    recs: list[dict[str, Any]] = []
    has_vietqr = any(m["method_code"] == "VIETQR" for m in metrics)

    for m in metrics:
        ch = m["channel_code"]
        prov = m["provider_code"]
        meth = m["method_code"]
        rcs = set(m["root_cause_counts"].keys())
        exc_rate = (m["exception_orders"] / m["orders"]) if m["orders"] else 0.0
        pos_exp = m["positive_exposure_vnd"]
        excess_exp = m["excess_customer_money_vnd"]

        if ch in MARKETPLACE_CHANNELS:
            action = "KEEP"
            if language == "en":
                rationale = (
                    f"Keep {ch} ({m['orders']} orders, {m['gmv_vnd']:,} VND GMV) for customer demand; "
                    f"effective deductions are {m['effective_fee_pct']}%. "
                    f"Focus on automated reconciliation for {', '.join(sorted(rcs)) or 'clean payouts'} "
                    f"rather than dropping marketplace reach."
                )
            else:
                rationale = (
                    f"Giữ kênh sàn {ch} ({m['orders']} đơn, GMV {m['gmv_vnd']:,}đ) vì là nguồn kéo khách chính; "
                    f"tổng khấu trừ hiệu dụng {m['effective_fee_pct']}%. "
                    f"Ưu tiên đối soát tự động cho {', '.join(sorted(rcs)) or 'các đợt quyết toán'} "
                    f"thay vì cắt kênh."
                )

        elif meth == "COD":
            if pos_exp > 0 or "COD_NOT_REMITTED" in rcs:
                action = "DROP" if exc_rate >= 0.4 else "CHANGE_PROVIDER"
                if language == "en":
                    rationale = (
                        f"High counterparty risk on {prov} COD: {m['exception_orders']}/{m['orders']} exceptions "
                        f"with {pos_exp:,} VND overdue exposure and {m['effective_fee_pct']}% effective fee "
                        f"(7 BD SLA, unlicensed carrier). Shift eligible buyers to prepaid QR/online rails or switch carrier."
                    )
                else:
                    rationale = (
                        f"Rủi ro đối tác cao trên COD {prov}: {m['exception_orders']}/{m['orders']} đơn lỗi, "
                        f"đang kẹt {pos_exp:,}đ quá hạn với phí hiệu dụng {m['effective_fee_pct']}% "
                        f"(SLA 7 ngày làm việc, hãng vận chuyển không phải trung gian thanh toán có giấy phép). "
                        f"Nên chuyển khách sang trả trước QR/cổng online hoặc đổi hãng vận chuyển."
                    )
            else:
                action = "KEEP"
                if language == "en":
                    rationale = (
                        f"Keep {prov} COD cautiously ({m['orders']} orders, 0 overdue exceptions), "
                        f"but monitor its 7 BD settlement cycle and incentivize prepaid VietQR."
                    )
                else:
                    rationale = (
                        f"Tạm giữ COD {prov} ({m['orders']} đơn, chưa phát sinh quá hạn), "
                        f"nhưng cần theo dõi chu kỳ 7 ngày làm việc và khuyến khích khách thanh toán trả trước VietQR."
                    )

        elif meth in {"VIETQR", "TRANSFER"}:
            if rcs & {"ORDER_MAPPING_ERROR", "TRANSFER_UNMATCHED"}:
                action = "CHANGE_PROVIDER"
                if language == "en":
                    rationale = (
                        f"{ch}/{prov} has 0% sandbox fee but suffered {', '.join(sorted(rcs))}. "
                        f"Upgrade from static QR/manual transfer to per-order dynamic QR / Virtual Account for automatic matching."
                    )
                else:
                    rationale = (
                        f"Kênh {ch}/{prov} có phí 0% trong sandbox nhưng phát sinh {', '.join(sorted(rcs))}. "
                        f"Nên nâng cấp từ QR tĩnh/chuyển khoản thủ công sang QR động theo từng đơn hoặc tài khoản định danh để tự khớp khi tiền về."
                    )
            else:
                action = "KEEP"
                if language == "en":
                    rationale = (
                        f"Keep {ch}/{prov}: {m['match_rate_pct']}% match rate, {m['effective_fee_pct']}% effective fee, "
                        f"and fast settlement ({m['avg_settlement_speed_bd']} BD)."
                    )
                else:
                    rationale = (
                        f"Giữ kênh {ch}/{prov}: tỷ lệ khớp {m['match_rate_pct']}%, phí hiệu dụng {m['effective_fee_pct']}%, "
                        f"tiền về nhanh ({m['avg_settlement_speed_bd']} ngày làm việc)."
                    )

        elif meth == "CASH":
            if "CASH_DRAWER_SHORT" in rcs:
                action = "DROP"
                if language == "en":
                    rationale = (
                        f"Cash drawer shortage detected ({pos_exp:,} VND across {m['orders']} cash orders). "
                        f"Reduce cash handling by steering walk-in customers to dynamic QR to eliminate till variance."
                    )
                else:
                    rationale = (
                        f"Phát hiện thiếu quỹ tiền mặt ({pos_exp:,}đ trên {m['orders']} đơn tiền mặt). "
                        f"Nên giảm tỷ trọng tiền mặt, hướng khách tại quầy sang QR động để triệt tiêu lệch két."
                    )
            else:
                action = "KEEP"
                if language == "en":
                    rationale = f"Keep walk-in CASH ({m['orders']} orders, 0 till variance) while encouraging digital QR."
                else:
                    rationale = f"Giữ tiền mặt tại quầy ({m['orders']} đơn, không lệch quỹ) song song khuyến khích QR."

        elif meth in {"CARD", "EWALLET", "QR_GATEWAY"}:
            severe_codes = {
                "DUPLICATE_CAPTURE",
                "CHARGEBACK",
                "FEE_OVERCHARGE",
                "SETTLEMENT_LATE",
                "FALSE_PAYMENT_SUCCESS",
                "SHIPPING_OMITTED",
                "PROVIDER_HOLD",
            }
            if rcs & severe_codes:
                action = "CHANGE_PROVIDER"
                if language == "en":
                    rationale = (
                        f"Review/switch {ch}/{prov} ({meth}): {m['exception_orders']}/{m['orders']} exceptions "
                        f"({', '.join(sorted(rcs))}), effective fee {m['effective_fee_pct']}%, "
                        f"at-risk exposure {pos_exp:,} VND, excess customer money {excess_exp:,} VND."
                    )
                else:
                    rationale = (
                        f"Cần rà soát/đổi nhà cung cấp {ch}/{prov} ({meth}): {m['exception_orders']}/{m['orders']} đơn lỗi "
                        f"({', '.join(sorted(rcs))}), phí hiệu dụng {m['effective_fee_pct']}%, "
                        f"tiền rủi ro {pos_exp:,}đ, tiền khách giữ thừa {excess_exp:,}đ."
                    )
            else:
                action = "KEEP"
                if language == "en":
                    rationale = (
                        f"Keep {ch}/{prov} ({m['match_rate_pct']}% match rate, {m['effective_fee_pct']}% effective fee); "
                        f"resolve any bookkeeping-only accrual items ({', '.join(sorted(rcs)) or 'none'})."
                    )
                else:
                    rationale = (
                        f"Giữ {ch}/{prov} (tỷ lệ khớp {m['match_rate_pct']}%, phí hiệu dụng {m['effective_fee_pct']}%); "
                        f"chỉ cần cập nhật hạch toán sổ sách nếu có ({', '.join(sorted(rcs)) or 'không có lỗi'})."
                    )

        else:
            action = "CHANGE_PROVIDER"
            if language == "en":
                rationale = (
                    f"Unassigned payment reference on {ch} ({', '.join(sorted(rcs)) or 'mapping gap'}); "
                    f"enforce dynamic order-linked payment capture."
                )
            else:
                rationale = (
                    f"Phát sinh đơn chưa gắn được giao dịch trên {ch} ({', '.join(sorted(rcs)) or 'lệch mã đơn'}); "
                    f"cần chuẩn hóa thanh toán gắn mã đơn động."
                )

        recs.append(
            {
                "channel_code": ch,
                "provider_code": prov,
                "method_code": meth,
                "action": action,
                "match_rate_pct": m["match_rate_pct"],
                "effective_fee_pct": m["effective_fee_pct"],
                "open_exposure_vnd": m["open_exposure_vnd"],
                "rationale": rationale,
            }
        )

    if not has_vietqr:
        recs.append(
            {
                "channel_code": "POS" if "POS" in (merchant.get("channels") or "") else "WEB",
                "provider_code": "VIETQR",
                "method_code": "VIETQR",
                "action": "ADD",
                "match_rate_pct": 0.0,
                "effective_fee_pct": 0.0,
                "open_exposure_vnd": 0,
                "rationale": (
                    "Add dynamic VietQR to lower payment cost and speed up settlement."
                    if language == "en"
                    else "Bổ sung kênh VietQR động theo từng đơn để giảm chi phí thu hộ và nhận tiền nhanh."
                ),
            }
        )

    return recs


def _build_vpbank_alternatives(
    merchant: dict[str, Any],
    metrics: list[dict[str, Any]],
    language: str,
) -> list[dict[str, Any]]:
    """Map non-VPBank setup to closest VPBank services per §6.3 without reusing sandbox fees."""
    disclosure = DISCLOSURE_EN if language == "en" else DISCLOSURE_VI
    is_household = merchant.get("business_type") == "household" or merchant.get("size_band") == "micro"

    methods = {m["method_code"] for m in metrics}
    channels = {m["channel_code"] for m in metrics}
    all_rcs = {rc for m in metrics for rc in m["root_cause_counts"].keys()}
    alternatives: list[dict[str, Any]] = []

    # 1. MerchantQR for VIETQR / TRANSFER / CASH / mapping errors
    if methods & {"VIETQR", "TRANSFER", "CASH"} or (all_rcs & {"ORDER_MAPPING_ERROR", "TRANSFER_UNMATCHED"}):
        alternatives.append(
            {
                "vpbank_product": "MerchantQR",
                "snapshot_source": SNAPSHOT_SOURCE,
                "mapped_sandbox_rails": ["VIETQR", "TRANSFER"],
                "uses_sandbox_contract_fee": False,
                "pricing_disclosure": disclosure,
                "illustrative_fee_note": (
                    "Fee tariff not published in sandbox snapshot; verify VPBank MerchantQR fee schedule at onboarding."
                    if language == "en"
                    else "Biểu phí không có trong snapshot sandbox; kiểm tra biểu phí công bố của VPBank MerchantQR khi đăng ký."
                ),
                "illustrative_sla_note": (
                    "Settlement timing not published in sandbox snapshot; dynamic per-order QR supports automated bank reconciliation."
                    if language == "en"
                    else "SLA quyết toán không có trong snapshot sandbox; QR động theo đơn hỗ trợ tự động đối soát khi tiền vào tài khoản."
                ),
                "comparison_with_top_choice": (
                    "Compares directly against static VietQR and manual bank transfers; adds unified QR acceptance across VietQR, Visa/Mastercard/UnionPay, and cross-border QR networks."
                    if language == "en"
                    else "So sánh trực tiếp với VietQR tĩnh và chuyển khoản thủ công; gom thanh toán VietQR, thẻ gắn QR (Visa/Mastercard/UnionPay) và QR xuyên biên giới trên một điểm nhận tiền VND."
                ),
                "what_makes_vpbank_better": (
                    "Per-order dynamic QR with bank-provided order reference APIs eliminates ORDER_MAPPING_ERROR and TRANSFER_UNMATCHED without manual Excel matching."
                    if language == "en"
                    else "Khi đi kèm QR động gắn mã đơn tự động và API/file đối soát rõ mã tham chiếu, MerchantQR sẽ triệt tiêu lỗi ORDER_MAPPING_ERROR và TRANSFER_UNMATCHED."
                ),
            }
        )

    # 2. SoftPOS vs POS / SmartPOS for POS card acceptance
    has_pos_card = any(m["channel_code"] == "POS" and m["method_code"] == "CARD" for m in metrics)
    if has_pos_card or (is_household and "POS" in channels):
        if is_household:
            alternatives.append(
                {
                    "vpbank_product": "SoftPOS",
                    "snapshot_source": SNAPSHOT_SOURCE,
                    "mapped_sandbox_rails": ["POS:CARD"],
                    "uses_sandbox_contract_fee": False,
                    "pricing_disclosure": disclosure,
                    "illustrative_fee_note": (
                        "MDR not published in sandbox snapshot; zero dedicated POS terminal hardware CapEx via NFC smartphone."
                        if language == "en"
                        else "Biểu phí thẻ không có trong snapshot sandbox; ưu thế 0 chi phí đầu tư máy POS cứng nhờ nhận thẻ NFC ngay trên điện thoại (VPBank NEO / NEOBiz)."
                    ),
                    "illustrative_sla_note": (
                        "Card settlement SLA and dispute portal workflow to be confirmed under VPBank merchant acquiring terms."
                        if language == "en"
                        else "Chu kỳ quyết toán thẻ và quy trình hỗ trợ tranh chấp xác nhận theo hợp đồng chấp nhận thẻ của VPBank."
                    ),
                    "comparison_with_top_choice": (
                        "Replaces third-party POS card gateway (e.g., ONEPAY) for micro household businesses without buying a physical terminal."
                        if language == "en"
                        else "Thay thế cổng thẻ POS bên thứ ba (như ONEPAY) cho hộ kinh doanh siêu nhỏ mà không cần mua hay bảo trì máy POS riêng."
                    ),
                    "what_makes_vpbank_better": (
                        "Competitive transparent MDR, consolidated NEOBiz statement lineage, and direct bank-acquirer support on chargebacks/refunds."
                        if language == "en"
                        else "Mức phí MDR cạnh tranh, minh bạch, đối soát thẳng về tài khoản VPBank và được ngân hàng (vai trò acquirer) trực tiếp hỗ trợ xử lý tranh chấp thẻ."
                    ),
                }
            )
        else:
            alternatives.append(
                {
                    "vpbank_product": "POS / SmartPOS",
                    "snapshot_source": SNAPSHOT_SOURCE,
                    "mapped_sandbox_rails": ["POS:CARD"],
                    "uses_sandbox_contract_fee": False,
                    "pricing_disclosure": disclosure,
                    "illustrative_fee_note": (
                        "Terminal rental and MDR are not published in the sandbox snapshot; confirm official VPBank SmartPOS package."
                        if language == "en"
                        else "Phí thuê thiết bị và MDR không có trong snapshot sandbox; cần đối chiếu gói VPBank POS / SmartPOS chính thức."
                    ),
                    "illustrative_sla_note": (
                        "Card acquiring settlement schedule to be confirmed under VPBank merchant agreement."
                        if language == "en"
                        else "Lịch quyết toán chấp nhận thẻ xác nhận theo hợp đồng merchant với VPBank."
                    ),
                    "comparison_with_top_choice": (
                        "Supports chip, magstripe, contactless cards, and dynamic per-order QR on one store terminal versus fragmented POS gateways."
                        if language == "en"
                        else "Tích hợp thẻ chip, thẻ từ, không tiếp xúc và QR động theo từng đơn trên cùng máy SmartPOS thay vì tách nhiều thiết bị/cổng."
                    ),
                    "what_makes_vpbank_better": (
                        "Bundled POS + dynamic QR reconciliation report and competitive domestic/international card MDR with faster settlement."
                        if language == "en"
                        else "Cung cấp báo cáo đối soát gộp thẻ + QR động theo mã đơn cùng biểu phí thẻ nội địa/quốc tế cạnh tranh và lịch về tiền nhanh."
                    ),
                }
            )

    # 3. EcomPay Gateway for WEB channels (CARD, EWALLET, QR_GATEWAY, COD conversion)
    if "WEB" in channels:
        alternatives.append(
            {
                "vpbank_product": "EcomPay Gateway",
                "snapshot_source": SNAPSHOT_SOURCE,
                "mapped_sandbox_rails": ["WEB:CARD", "WEB:EWALLET", "WEB:QR_GATEWAY"],
                "uses_sandbox_contract_fee": False,
                "pricing_disclosure": disclosure,
                "illustrative_fee_note": (
                    "Online gateway MDR/fee schedule is not in the sandbox snapshot; verify VPBank EcomPay published pricing."
                    if language == "en"
                    else "Biểu phí cổng trực tuyến không có trong snapshot sandbox; xác nhận biểu phí VPBank EcomPay chính thức."
                ),
                "illustrative_sla_note": (
                    "Online payout cycle and reconciliation API specification to be confirmed with VPBank EcomPay."
                    if language == "en"
                    else "Thời gian quyết toán và đặc tả API/file đối soát cần xác nhận với VPBank EcomPay."
                ),
                "comparison_with_top_choice": (
                    "Consolidates fragmented WEB card/e-wallet/QR gateways (and converts risky COD orders to prepaid) under a single bank gateway; does not replace Shopee/TikTok marketplace discovery."
                    if language == "en"
                    else "Gom các cổng thanh toán WEB rời rạc (thẻ, ví, QR) về một cổng ngân hàng duy nhất và hỗ trợ chuyển đơn COD rủi ro sang trả trước; giữ đánh giá trung thực là không thay thế lưu lượng bán hàng từ sàn Shopee/TikTok."
                ),
                "what_makes_vpbank_better": (
                    "Idempotent capture webhooks (preventing DUPLICATE_CAPTURE), itemized order-level settlement files (shipping & fee breakdown), and competitive online MDR."
                    if language == "en"
                    else "Cơ chế chống trừ trùng (idempotent webhook ngăn DUPLICATE_CAPTURE), file quyết toán chi tiết từng đơn (tách rõ phí & tiền ship) và phí cạnh tranh."
                ),
            }
        )

    # Fallback guarantee: if a marketplace-only merchant somehow had no direct rail above, still attach MerchantQR as §6.3 add-on
    if not alternatives:
        alternatives.append(
            {
                "vpbank_product": "MerchantQR",
                "snapshot_source": SNAPSHOT_SOURCE,
                "mapped_sandbox_rails": ["VIETQR", "TRANSFER"],
                "uses_sandbox_contract_fee": False,
                "pricing_disclosure": disclosure,
                "illustrative_fee_note": (
                    "Pricing not in sandbox snapshot; verify official VPBank MerchantQR tariff."
                    if language == "en"
                    else "Biểu phí không có trong snapshot sandbox; kiểm tra biểu phí công bố VPBank MerchantQR."
                ),
                "illustrative_sla_note": (
                    "Settlement SLA not in sandbox snapshot; confirm with VPBank."
                    if language == "en"
                    else "SLA quyết toán không có trong snapshot sandbox; xác nhận với VPBank."
                ),
                "comparison_with_top_choice": (
                    "Complements marketplace channels for direct off-platform repeat orders rather than replacing marketplace traffic."
                    if language == "en"
                    else "Bổ trợ cho kênh sàn để thu tiền đơn khách quay lại trực tiếp chứ không thay thế lưu lượng từ sàn."
                ),
                "what_makes_vpbank_better": (
                    "Lower direct collection cost than marketplace commissions and instant order-linked bank reconciliation."
                    if language == "en"
                    else "Giảm chi phí thu hộ cho đơn bán trực tiếp so với hoa hồng sàn và tự động đối soát theo mã đơn."
                ),
            }
        )

    return alternatives


def analyze_merchant_channels(
    engine: ReconciliationEngine,
    merchant_id: str,
    language: str = "vi",
) -> dict[str, Any]:
    """Build deterministic channel performance report, recommendations, and §6.3 VPBank alternatives."""
    lang = normalize_language(language)
    merchant = engine.matched["merchants_by_id"][merchant_id]
    orders = engine.list_merchant_orders(merchant_id, only_exceptions=False)
    metrics = _compute_channel_metrics(orders)
    recommendations = _build_recommendations(merchant, metrics, lang)
    vpbank_alternatives = _build_vpbank_alternatives(merchant, metrics, lang)

    return {
        "merchant_id": merchant_id,
        "merchant_name": merchant.get("trade_name") or merchant.get("legal_name") or merchant_id,
        "business_type": merchant.get("business_type"),
        "size_band": merchant.get("size_band"),
        "current_bank": merchant.get("bank_name"),
        "language": lang,
        "channel_metrics": metrics,
        "recommendations": recommendations,
        "vpbank_alternatives": vpbank_alternatives,
        "pricing_policy_note": DISCLOSURE_EN if lang == "en" else DISCLOSURE_VI,
    }
