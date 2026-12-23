"""Per-channel performance analytics, actionable recommendations, and honest §6.3 VPBank alternatives."""

from __future__ import annotations

from datetime import date
from typing import Any

from .calendar import count_business_days_between
from .labels import causes_vi, num_vi, rail_vi, vnd_vi
from .params import get_param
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

# Faults the provider, carrier or marketplace has to answer for. Errors in the shop's own books, buyers who
# underpay and card disputes are left out: changing provider would not fix them.
PROVIDER_FAULT_CODES = {
    "COD_NOT_REMITTED",
    "DUPLICATE_CAPTURE",
    "FEE_OVERCHARGE",
    "PAYOUT_NETTING",
    "PROVIDER_HOLD",
    "SETTLEMENT_LATE",
    "SHIPPING_OMITTED",
}
# Faults of collecting without an order code: fixed by a better payment setup, not by a better provider.
SETUP_FAULT_CODES = {"ORDER_MAPPING_ERROR", "TRANSFER_UNMATCHED"}


def _rail_fault_codes(method: str) -> set[str]:
    """Which causes count against this way of collecting money."""
    if method == "CASH":
        return {"CASH_DRAWER_SHORT"}
    return PROVIDER_FAULT_CODES | (SETUP_FAULT_CODES if method in {"VIETQR", "TRANSFER"} else set())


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
                "provider_fault_orders": 0,
                "rail_fault_orders": 0,
                "rail_fault_exposure_vnd": 0,
            },
        )
        g["orders"] += 1
        if o["is_exception"]:
            g["exception_orders"] += 1
            rc = o["root_cause_code"]
            g["root_cause_counts"][rc] = g["root_cause_counts"].get(rc, 0) + 1
            g["provider_fault_orders"] += rc in PROVIDER_FAULT_CODES
            if rc in _rail_fault_codes(meth):
                g["rail_fault_orders"] += 1
                g["rail_fault_exposure_vnd"] += max(0, o["open_exposure_vnd"])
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
        # 0 sample orders means "no payout seen yet", not "paid out on the same day".
        g["speed_sample_orders"] = len(speeds)
        metrics.append(g)

    metrics.sort(key=lambda x: (-x["gmv_vnd"], x["channel_code"], x["provider_code"], x["method_code"]))
    return metrics


def _is_systemic_issue(m: dict[str, Any]) -> bool:
    """Repeated faults of the rail itself, on enough orders to tell them from a one-off."""
    if m["orders"] < int(get_param("channel_min_sample_orders")):
        return False
    min_err_orders = int(get_param("channel_min_error_orders"))
    if m["root_cause_counts"].get("COD_NOT_REMITTED", 0) >= min_err_orders:
        return True
    rate_pct = m["rail_fault_orders"] / m["orders"] * 100
    return m["rail_fault_orders"] >= min_err_orders and rate_pct >= float(get_param("channel_change_error_rate_pct"))


def _fault_text(m: dict[str, Any], language: str) -> str:
    """'2/8 đơn lỗi từ đối tác (…); 1 đơn sai phía shop hoặc khách (…), không tính cho đối tác'."""
    codes = set(m["root_cause_counts"])
    rail = codes & _rail_fault_codes(m["method_code"])
    other = codes - rail
    others = m["exception_orders"] - m["rail_fault_orders"]
    parts = []
    if language == "en":
        if rail:
            parts.append(f"{m['rail_fault_orders']}/{m['orders']} orders with faults on this rail ({', '.join(sorted(rail))})")
        if other:
            parts.append(f"{others} order(s) with shop- or buyer-side issues ({', '.join(sorted(other))}), not counted against the provider")
        return "; ".join(parts) or "no faults found"
    if rail:
        who = "từ kênh này" if m["method_code"] in {"VIETQR", "TRANSFER", "CASH"} else "từ đối tác"
        parts.append(f"{m['rail_fault_orders']}/{m['orders']} đơn lỗi {who} ({causes_vi(rail)})")
    if other:
        parts.append(f"{others} đơn sai phía shop hoặc khách ({causes_vi(other)}), không tính cho đối tác")
    return "; ".join(parts) or "chưa thấy lỗi"


def _closest_vpbank_product(channel: str, method: str, household: bool) -> str:
    if channel == "WEB" and method in {"CARD", "EWALLET", "QR_GATEWAY"}:
        return "EcomPay Gateway"
    if method == "CARD":
        return "SoftPOS" if household else "POS / SmartPOS"
    return "MerchantQR"


def _change_next_step(m: dict[str, Any], metrics: list[dict[str, Any]], household: bool, language: str) -> str:
    """What to change to, on which condition, and what to use meanwhile. Only this shop's own data is used."""
    ch, meth = m["channel_code"], m["method_code"]
    en = language == "en"
    clean = [
        x for x in metrics
        if x["channel_code"] == ch and x["provider_code"] != m["provider_code"]
        and x["rail_fault_orders"] == 0 and x["speed_sample_orders"] and x["method_code"] not in {"CASH", "TRANSFER"}
    ]
    if meth in {"VIETQR", "TRANSFER"}:
        return (
            "Move to a dynamic QR that carries the order code. Closest VPBank option: MerchantQR; "
            "confirm that the order code comes back with the bank credit."
            if en
            else "Chuyển sang QR động gắn mã đơn. Phương án gần nhất của VPBank là MerchantQR; "
            "cần hỏi rõ mã đơn có trả về kèm khoản tiền không."
        )
    if meth == "COD":
        carriers = sorted((x for x in clean if x["method_code"] == "COD"), key=lambda x: -x["orders"])
        if carriers:
            best = carriers[0]
            return (
                f"Move COD to carrier {best['provider_code']} ({best['orders']} orders, no late remittance) or to prepaid QR."
                if en
                else f"Chuyển COD sang hãng {best['provider_code']} ({best['orders']} đơn, chưa nộp trễ) hoặc cho khách trả trước bằng QR."
            )
        return (
            "Ask another carrier for its remittance terms, or move buyers to prepaid QR."
            if en
            else "Hỏi hãng vận chuyển khác về lịch nộp tiền, hoặc cho khách trả trước bằng QR."
        )
    product = _closest_vpbank_product(ch, meth, household)
    fee, speed = m["effective_fee_pct"], m["avg_settlement_speed_bd"]
    prepaid = sorted((x for x in clean if x["method_code"] != "COD"), key=lambda x: (-x["orders"], x["effective_fee_pct"]))
    if en:
        text = (
            f"Get quotes from at least 2 other providers, including VPBank {product}; "
            f"switch only if the fee is at most {fee}% and payout takes at most {speed} business days."
        )
        return text + (f" Meanwhile prefer {ch}/{prepaid[0]['provider_code']} ({prepaid[0]['orders']} orders, no provider fault)." if prepaid else "")
    text = (
        f"Xin báo giá ít nhất 2 đối tác khác, trong đó có VPBank {product}; "
        f"chỉ đổi khi phí không quá {num_vi(fee)}% và tiền về trong {num_vi(speed)} ngày làm việc."
    )
    if prepaid:
        best = prepaid[0]
        text += (
            f" Trong lúc chờ, ưu tiên {rail_vi(best['channel_code'], best['provider_code'], best['method_code'])}: "
            f"{best['orders']} đơn, chưa có lỗi từ đối tác."
        )
    return text


def _build_recommendations(
    merchant: dict[str, Any],
    metrics: list[dict[str, Any]],
    language: str,
) -> list[dict[str, Any]]:
    """One of the four choices of section 6.2 per rail: keep, change provider, add or drop."""
    recs: list[dict[str, Any]] = []
    en = language == "en"
    min_sample = int(get_param("channel_min_sample_orders"))
    household = merchant.get("business_type") == "household" or merchant.get("size_band") == "micro"

    for m in metrics:
        ch, prov, meth, n = m["channel_code"], m["provider_code"], m["method_code"], m["orders"]
        rail = f"{ch}/{prov} ({meth})" if en else rail_vi(ch, prov, meth)
        faults = _fault_text(m, language)
        fee = f"{m['effective_fee_pct']}%" if en else f"{num_vi(m['effective_fee_pct'])}%"
        stuck = m["rail_fault_exposure_vnd"]
        action, next_step, needs_more_data = "KEEP", None, False

        if ch in MARKETPLACE_CHANNELS:
            gmv = f"{m['gmv_vnd']:,} VND" if en else vnd_vi(m["gmv_vnd"])
            rationale = (
                f"Keep {ch} ({n} orders, {gmv} sales) for customer demand; effective deductions are {fee}. {faults[0].upper() + faults[1:]}."
                if en
                else f"Giữ kênh sàn {ch} ({n} đơn, doanh thu {gmv}) để không mất khách của sàn; "
                f"tổng khấu trừ thực tế {fee}. {faults[0].upper() + faults[1:]}."
            )
        elif n < min_sample:
            needs_more_data = True
            rationale = (
                f"Keep {rail} for now: only {n} order(s), at least {min_sample} are needed to judge it. {faults[0].upper() + faults[1:]}."
                if en
                else f"Giữ {rail}: mới có {n} đơn, cần ít nhất {min_sample} đơn mới đủ để đánh giá. {faults[0].upper() + faults[1:]}."
            )
        elif _is_systemic_issue(m):
            heavy = meth == "CASH" or (meth == "COD" and m["rail_fault_orders"] / n >= 0.4)
            action = "DROP" if heavy else "CHANGE_PROVIDER"
            if heavy:
                next_step = (
                    "Move these buyers to dynamic QR or other prepaid options."
                    if en
                    else "Chuyển nhóm khách này sang QR động hoặc hình thức trả trước khác."
                )
            else:
                next_step = _change_next_step(m, metrics, household, language)
            rationale = (
                f"Recurring faults on {rail}: {faults}. Money stuck {stuck:,} VND, effective fee {fee}."
                if en
                else f"Lỗi lặp lại trên {rail}: {faults}. Đang kẹt {vnd_vi(stuck)}, phí thực tế {fee}."
            )
        else:
            pace = (
                (f", paid out in {m['avg_settlement_speed_bd']} business days" if en else f", tiền về sau {num_vi(m['avg_settlement_speed_bd'])} ngày làm việc")
                if m["speed_sample_orders"] and meth != "CASH"
                else ""
            )
            rationale = (
                f"Keep {rail}: effective fee {fee}{pace}. {faults[0].upper() + faults[1:]}."
                if en
                else f"Giữ {rail}: phí thực tế {fee}{pace}. {faults[0].upper() + faults[1:]}."
            )

        recs.append(
            {
                "channel_code": ch,
                "provider_code": prov,
                "method_code": meth,
                "action": action,
                "needs_more_data": needs_more_data,
                "match_rate_pct": m["match_rate_pct"],
                "effective_fee_pct": m["effective_fee_pct"],
                "open_exposure_vnd": m["open_exposure_vnd"],
                "rail_fault_orders": m["rail_fault_orders"],
                "orders": n,
                "rationale": rationale,
                "next_step": next_step,
            }
        )

    if not any(m["method_code"] == "VIETQR" for m in metrics):
        recs.append(
            {
                "channel_code": "POS" if "POS" in (merchant.get("channels") or "") else "WEB",
                "provider_code": "VIETQR",
                "method_code": "VIETQR",
                "action": "ADD",
                "needs_more_data": False,
                "match_rate_pct": 0.0,
                "effective_fee_pct": 0.0,
                "open_exposure_vnd": 0,
                "rail_fault_orders": 0,
                "orders": 0,
                "rationale": (
                    "Add dynamic VietQR to lower payment cost and speed up settlement."
                    if en
                    else "Bổ sung kênh VietQR động theo từng đơn để dễ khớp tiền về với đơn."
                ),
                "next_step": None,
            }
        )

    return recs


# Product facts come from the organiser's VPBank snapshot. It has no fee, payout time or
# reconciliation-data information, so every benefit below is written as a condition.
_VPBANK_COPY: dict[str, dict[str, Any]] = {
    "MerchantQR": {
        "rails": ["VIETQR", "TRANSFER"],
        "compare_vi": "Nhận chuyển khoản VietQR và thanh toán gắn thẻ (Visa, Mastercard, UnionPay) trên một mã QR tĩnh hoặc động.",
        "compare_en": "Accepts VietQR transfers and card-linked payments (Visa, Mastercard, UnionPay) on one static or dynamic QR.",
        "benefit_vi": "Nếu dùng QR động gắn mã đơn và dữ liệu nhận về có mã tham chiếu thì giảm được lỗi gắn nhầm đơn và chuyển khoản thiếu mã.",
        "benefit_en": "If a dynamic QR carries the order code and the bank data returns that reference, mis-linked and unmatched transfers can be reduced.",
    },
    "SoftPOS": {
        "rails": ["POS:CARD"],
        "compare_vi": "Dùng điện thoại có NFC để nhận thẻ không tiếp xúc, không cần thêm thiết bị.",
        "compare_en": "Uses an NFC phone to accept contactless cards without extra hardware.",
        "benefit_vi": "Nếu shop cần nhận thẻ mà không muốn thuê máy POS và mức phí thẻ chấp nhận được thì đáng cân nhắc.",
        "benefit_en": "If the shop needs card payments without renting a terminal and the card fee is acceptable, it is worth considering.",
    },
    "POS / SmartPOS": {
        "rails": ["POS:CARD"],
        "compare_vi": "Một máy nhận thẻ chip, thẻ từ, thẻ không tiếp xúc và QR động theo từng đơn.",
        "compare_en": "One terminal for chip, magstripe and contactless cards plus per-order dynamic QR.",
        "benefit_vi": "Nếu shop muốn gộp thẻ và QR tại quầy về một máy và có báo cáo theo mã đơn thì việc đối soát sẽ gọn hơn.",
        "benefit_en": "If the shop wants cards and QR on one counter device with order-level reports, reconciliation gets simpler.",
    },
    "EcomPay Gateway": {
        "rails": ["WEB:CARD", "WEB:EWALLET", "WEB:QR_GATEWAY"],
        "compare_vi": "Cổng nhận thẻ và ví điện tử cho website. Không thay được lượng khách từ các sàn.",
        "compare_en": "Card and e-wallet gateway for websites. It does not replace marketplace traffic.",
        "benefit_vi": "Nếu cổng chặn được thu trùng và trả file quyết toán chi tiết từng đơn thì giảm được lỗi trừ tiền hai lần và thiếu tiền ship.",
        "benefit_en": "If the gateway blocks duplicate captures and returns order-level settlement files, double charges and missing shipping fees can be reduced.",
    },
}

_COMPARABLE_RAILS: dict[str, Any] = {
    "MerchantQR": lambda ch, me: me in {"VIETQR", "TRANSFER"} and ch not in MARKETPLACE_CHANNELS,
    "SoftPOS": lambda ch, me: ch == "POS" and me == "CARD",
    "POS / SmartPOS": lambda ch, me: ch == "POS" and me == "CARD",
    "EcomPay Gateway": lambda ch, me: ch == "WEB" and me in {"CARD", "EWALLET", "QR_GATEWAY"},
}


def _attach_comparison(alt: dict[str, Any], ranked_options: list[dict[str, Any]], language: str) -> None:
    """Compare a product only with the shop's best channel of the same kind (never cash vs a gateway)."""
    product = alt["vpbank_product"]
    same_kind = _COMPARABLE_RAILS[product]
    best = max(
        (r for r in ranked_options if same_kind(r["channel_code"], r["method_code"])),
        key=lambda r: (r["eligible"], r["total_score"], r["orders"]),
        default=None,
    )
    alt["vpbank_fee_pct"] = None
    alt["vpbank_sla_bd"] = None
    if best is None:
        alt.update(top_non_vpbank_choice=None, top_choice_fee_pct=None, top_choice_sla_bd=None)
        alt["breakeven_text"] = (
            "The shop has no channel of the same kind yet, so there are no figures to compare."
            if language == "en"
            else "Shop chưa có kênh cùng loại nên chưa có số liệu để so sánh."
        )
        return

    fee, speed = best["effective_fee_pct"], best["avg_settlement_speed_bd"]
    orders = best["orders"]
    alt["top_non_vpbank_choice"] = f"{best['channel_code']}/{best['provider_code']} ({best['method_code']})"
    alt["top_choice_fee_pct"] = fee
    alt["top_choice_sla_bd"] = speed
    if language == "en":
        sample = "" if best["eligible"] else f" Only {orders} order(s) so far, for reference only."
        alt["breakeven_text"] = (
            f"Compared with {alt['top_non_vpbank_choice']}: VPBank {product} is as good or better if its fee is at most "
            f"{fee}% and payout takes at most {speed} business days.{sample} [Assumption: no VPBank tariff available.]"
        )
        return
    rail = rail_vi(best["channel_code"], best["provider_code"], best["method_code"])
    fee_text = "không thu phí" if fee == 0 else f"phí không quá {num_vi(fee)}%"
    sample = "" if best["eligible"] else f" Kênh này mới có {orders} đơn, chỉ để tham khảo."
    alt["breakeven_text"] = (
        f"So với {rail}: VPBank {product} ngang hoặc tốt hơn nếu {fee_text} và tiền về trong "
        f"{num_vi(speed)} ngày làm việc.{sample} [Giả định: chưa có biểu phí VPBank]"
    )


def _build_vpbank_alternatives(
    merchant: dict[str, Any],
    metrics: list[dict[str, Any]],
    ranked_options: list[dict[str, Any]],
    language: str,
) -> list[dict[str, Any]]:
    """Map the shop's setup to the closest VPBank services per §6.3 without reusing sandbox fees."""
    is_household = merchant.get("business_type") == "household" or merchant.get("size_band") == "micro"
    methods = {m["method_code"] for m in metrics}
    channels = {m["channel_code"] for m in metrics}
    all_rcs = {rc for m in metrics for rc in m["root_cause_counts"]}
    has_pos_card = any(m["channel_code"] == "POS" and m["method_code"] == "CARD" for m in metrics)

    products: list[str] = []
    if methods & {"VIETQR", "TRANSFER", "CASH"} or all_rcs & {"ORDER_MAPPING_ERROR", "TRANSFER_UNMATCHED"}:
        products.append("MerchantQR")
    if is_household and (has_pos_card or "POS" in channels):
        products.append("SoftPOS")
    elif has_pos_card:
        products.append("POS / SmartPOS")
    if "WEB" in channels:
        products.append("EcomPay Gateway")
    if not products:
        products.append("MerchantQR")  # §6.3 always needs one option, even for marketplace-only shops

    lang = "en" if language == "en" else "vi"
    alternatives: list[dict[str, Any]] = []
    for product in products:
        copy = _VPBANK_COPY[product]
        alt: dict[str, Any] = {
            "vpbank_product": product,
            "snapshot_source": SNAPSHOT_SOURCE,
            "mapped_sandbox_rails": copy["rails"],
            "uses_sandbox_contract_fee": False,
            "pricing_disclosure": DISCLOSURE_EN if lang == "en" else DISCLOSURE_VI,
            "illustrative_fee_note": (
                "No VPBank fee in the data; confirm the official tariff at onboarding."
                if lang == "en"
                else "Chưa có biểu phí VPBank trong dữ liệu; cần xác nhận khi đăng ký."
            ),
            "illustrative_sla_note": (
                "No VPBank payout time in the data; confirm at onboarding."
                if lang == "en"
                else "Chưa có thời gian tiền về của VPBank; cần xác nhận khi đăng ký."
            ),
            "comparison_with_top_choice": copy[f"compare_{lang}"],
            "what_makes_vpbank_better": copy[f"benefit_{lang}"],
        }
        _attach_comparison(alt, ranked_options, language)
        alternatives.append(alt)
    return alternatives


_GROUP_ORDER = {"COUNTER": 0, "ONLINE": 1, "MARKETPLACE": 2}


def _option_group(channel: str) -> str:
    """Only options a shop could swap for each other are ranked together."""
    if channel in MARKETPLACE_CHANNELS:
        return "MARKETPLACE"
    return "COUNTER" if channel == "POS" else "ONLINE"


def _not_ranked_reason(m: dict[str, Any], language: str) -> str | None:
    min_sample = int(get_param("channel_min_sample_orders"))
    en = language == "en"
    if m["method_code"] == "CASH":
        return (
            "Cash has no fee or payout time in the data, so a score would be misleading."
            if en
            else "Tiền mặt không có phí và thời gian tiền về trong dữ liệu nên không chấm điểm."
        )
    if m["orders"] < min_sample:
        return f"Only {m['orders']} orders, {min_sample} needed." if en else f"Mới có {m['orders']} đơn, cần ít nhất {min_sample}."
    if not m["speed_sample_orders"]:
        return "No payout seen yet." if en else "Chưa có khoản tiền nào về để đo."
    return None


def _rank_collection_options(metrics: list[dict[str, Any]], language: str = "vi") -> list[dict[str, Any]]:
    """Transparent scoring within each group, from this shop's own measurements only (R12).

    Points: fee 35, speed 25, few faults of the rail itself 30, no money stuck because of it 10.
    """
    ranked: list[dict[str, Any]] = []
    for m in metrics:
        fee = float(m["effective_fee_pct"])
        speed = float(m["avg_settlement_speed_bd"])
        err_rate = ((m["rail_fault_orders"] / m["orders"]) * 100) if m["orders"] else 0.0
        risk = int(m["rail_fault_exposure_vnd"])
        fee_score = max(0.0, 35.0 - fee * 1.4)
        speed_score = max(0.0, 25.0 - speed * 2.5)
        match_score = max(0.0, 30.0 - err_rate * 0.6)
        risk_score = 10.0 if risk == 0 else max(0.0, 10.0 - risk / 200_000.0)
        reason = _not_ranked_reason(m, language)
        ranked.append({
            "group": _option_group(m["channel_code"]),
            "channel_code": m["channel_code"],
            "provider_code": m["provider_code"],
            "method_code": m["method_code"],
            "orders": m["orders"],
            "speed_sample_orders": m["speed_sample_orders"],
            "eligible": reason is None,
            "not_ranked_reason": reason,
            "effective_fee_pct": fee,
            "avg_settlement_speed_bd": speed,
            "error_rate_pct": round(err_rate, 1),
            "at_risk_vnd": risk,
            "score_breakdown": {
                "fee": round(fee_score, 1),
                "speed": round(speed_score, 1),
                "reliability": round(match_score, 1),
                "exposure": round(risk_score, 1),
            },
            "total_score": round(fee_score + speed_score + match_score + risk_score, 1),
            "rank": None,
        })
    ranked.sort(key=lambda x: (_GROUP_ORDER[x["group"]], -int(x["eligible"]), -x["total_score"], -x["orders"]))
    # Equal scores share a rank (1, 1, 3): their order says nothing about which is better.
    for item in ranked:
        if item["eligible"]:
            item["rank"] = 1 + sum(
                1 for o in ranked
                if o["eligible"] and o["group"] == item["group"] and o["total_score"] > item["total_score"]
            )
    return ranked


def _build_headline(
    metrics: list[dict[str, Any]],
    recommendations: list[dict[str, Any]],
    language: str,
) -> dict[str, Any]:
    """Produce exactly ONE decisive headline recommendation per merchant with numbers (R12)."""
    marketplaces = [m for m in metrics if m["channel_code"] in MARKETPLACE_CHANNELS]
    cod_rails = [m for m in metrics if m["method_code"] == "COD"]
    cod_overdue = sum(m["positive_exposure_vnd"] for m in cod_rails)
    actionable_changes = [
        r for r in recommendations if r["action"] in {"CHANGE_PROVIDER", "DROP"}
    ]
    by_rail = {(m["channel_code"], m["provider_code"], m["method_code"]): m for m in metrics}

    def change_text(r: dict[str, Any]) -> str:
        m = by_rail[(r["channel_code"], r["provider_code"], r["method_code"])]
        codes = set(m["root_cause_counts"]) & _rail_fault_codes(m["method_code"])
        count = f"{m['rail_fault_orders']}/{m['orders']}"
        if language == "en":
            verb = "Drop" if r["action"] == "DROP" else "Change provider for"
            return f"{verb} {r['channel_code']}/{r['provider_code']} ({r['method_code']}): {count} orders affected ({', '.join(sorted(codes))})."
        rail = rail_vi(r["channel_code"], r["provider_code"], r["method_code"])
        verb = "Ngừng" if r["action"] == "DROP" else "Đổi cách thu qua" if m["method_code"] in {"VIETQR", "TRANSFER"} else "Đổi đối tác"
        return f"{verb} {rail}: {count} đơn lỗi ({causes_vi(codes)})."

    if cod_rails and cod_overdue > 0:
        samples = sum(m["speed_sample_orders"] for m in cod_rails)
        speed = (
            sum(m["avg_settlement_speed_bd"] * m["speed_sample_orders"] for m in cod_rails) / samples
            if samples
            else None
        )
        cod_kept = any(r["method_code"] == "COD" and r["action"] == "KEEP" for r in recommendations)
        if language == "en":
            keep = f"Keep {len(marketplaces)} marketplace channel(s). " if marketplaces else ""
            cod = "Keep COD but encourage" if cod_kept else "Encourage"
            pace = f"COD takes {speed:.1f} business days to arrive and " if speed is not None else "COD "
            text = f"{keep}{cod} web buyers to prepay by VietQR: {pace}has {cod_overdue:,} VND overdue."
        else:
            keep = f"Giữ {len(marketplaces)} kênh sàn. " if marketplaces else ""
            cod = "Vẫn giữ COD nhưng khuyến khích" if cod_kept else "Khuyến khích"
            pace = f"COD mất {num_vi(round(speed, 1))} ngày làm việc mới về và " if speed is not None else "COD "
            text = (
                f"{keep}{cod} khách trả trước bằng VietQR: {pace}đang có {vnd_vi(cod_overdue)} quá hạn."
            )
        others = [r for r in actionable_changes if r["method_code"] != "COD"]
        text = " ".join([text, *(change_text(r) for r in others[:2])])
        return {"primary_action": "SHIFT_TO_PREPAID", "text": text}

    if actionable_changes:
        return {
            "primary_action": actionable_changes[0]["action"],
            "text": " ".join(change_text(r) for r in actionable_changes[:2]),
        }

    has_qr = any(m["method_code"] == "VIETQR" for m in metrics)
    if not has_qr:
        text = (
            "Keep active channels (no systemic provider issue) and add dynamic VietQR for faster auto-reconciliation."
            if language == "en"
            else "Giữ nguyên các kênh hiện tại (chưa có lỗi hệ thống) và bổ sung VietQR động để dễ khớp tiền về với đơn."
        )
        return {"primary_action": "ADD", "text": text}

    text = (
        "Keep the current channel mix (no systemic provider error above threshold); handle isolated cases at order level."
        if language == "en"
        else "Giữ nguyên cấu hình kênh hiện tại (không có kênh nào vượt ngưỡng lỗi); xử lý các đơn lẻ trực tiếp tại từng đơn."
    )
    return {"primary_action": "KEEP", "text": text}


def analyze_merchant_channels(
    engine: ReconciliationEngine,
    merchant_id: str,
    language: str = "vi",
) -> dict[str, Any]:
    """Build deterministic channel performance report, ranked options, single headline, and §6.3 VPBank breakeven."""
    lang = normalize_language(language)
    merchant = engine.matched["merchants_by_id"][merchant_id]
    orders = engine.list_merchant_orders(merchant_id, only_exceptions=False)
    metrics = _compute_channel_metrics(orders)
    recommendations = _build_recommendations(merchant, metrics, lang)
    ranked_options = _rank_collection_options(metrics, lang)
    headline = _build_headline(metrics, recommendations, lang)
    vpbank_alternatives = _build_vpbank_alternatives(merchant, metrics, ranked_options, lang)

    return {
        "merchant_id": merchant_id,
        "merchant_name": merchant.get("trade_name") or merchant.get("legal_name") or merchant_id,
        "business_type": merchant.get("business_type"),
        "size_band": merchant.get("size_band"),
        "current_bank": merchant.get("bank_name"),
        "language": lang,
        "headline": headline,
        "ranked_options": ranked_options,
        "channel_metrics": metrics,
        "recommendations": recommendations,
        "vpbank_alternatives": vpbank_alternatives,
        "pricing_policy_note": DISCLOSURE_EN if lang == "en" else DISCLOSURE_VI,
    }
