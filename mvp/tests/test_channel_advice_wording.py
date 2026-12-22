"""Channel advice: fair comparisons, conditional claims, one consistent headline."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.engine.channel_advisor import analyze_merchant_channels  # noqa: E402
from app.engine.reconciler import ReconciliationEngine  # noqa: E402


@pytest.fixture(scope="module")
def engine() -> ReconciliationEngine:
    return ReconciliationEngine()


@pytest.fixture(scope="module")
def all_reports(engine):
    return {
        m["merchant_id"]: analyze_merchant_channels(engine, m["merchant_id"])
        for m in engine.list_merchants()
    }


LIKE_FOR_LIKE = {
    "MerchantQR": lambda ch, me: me in {"VIETQR", "TRANSFER"},
    "SoftPOS": lambda ch, me: ch == "POS" and me == "CARD",
    "POS / SmartPOS": lambda ch, me: ch == "POS" and me == "CARD",
    "EcomPay Gateway": lambda ch, me: ch == "WEB" and me in {"CARD", "EWALLET", "QR_GATEWAY"},
}


def test_each_vpbank_product_is_compared_with_the_same_kind_of_channel(all_reports):
    compared = 0
    for mid, rep in all_reports.items():
        for alt in rep["vpbank_alternatives"]:
            label = alt["top_non_vpbank_choice"]
            if label is None:
                assert alt["top_choice_fee_pct"] is None
                assert "chưa có kênh cùng loại" in alt["breakeven_text"]
                continue
            compared += 1
            channel, _, method = re.match(r"(\w+)/(\w+) \((\w+)\)", label).groups()
            assert LIKE_FOR_LIKE[alt["vpbank_product"]](channel, method), f"{mid}: {alt['vpbank_product']} vs {label}"
    assert compared > 0


@pytest.mark.parametrize(
    ("merchant_id", "product", "expected"),
    [
        ("MCH-018", "MerchantQR", "POS/VIETQR (VIETQR)"),
        ("MCH-018", "POS / SmartPOS", "POS/ONEPAY (CARD)"),
        ("MCH-018", "EcomPay Gateway", "WEB/ONEPAY (CARD)"),
        ("MCH-011", "MerchantQR", "WEB/VIETQR (VIETQR)"),
        ("MCH-011", "EcomPay Gateway", "WEB/MOMO (EWALLET)"),
    ],
)
def test_comparison_target_for_demo_shops(all_reports, merchant_id, product, expected):
    alt = next(a for a in all_reports[merchant_id]["vpbank_alternatives"] if a["vpbank_product"] == product)
    assert alt["top_non_vpbank_choice"] == expected


def test_small_samples_are_disclosed_in_the_comparison(all_reports):
    alt = next(a for a in all_reports["MCH-018"]["vpbank_alternatives"] if a["vpbank_product"] == "POS / SmartPOS")
    assert "mới có 2 đơn" in alt["breakeven_text"]


def test_vpbank_text_only_makes_conditional_claims(all_reports):
    banned = ("cạnh tranh", "về tiền nhanh", "triệt tiêu", "minh bạch", "trực tiếp hỗ trợ", "ngăn DUPLICATE")
    for rep in all_reports.values():
        for alt in rep["vpbank_alternatives"]:
            benefit = alt["what_makes_vpbank_better"]
            assert benefit.startswith("Nếu "), benefit
            assert " thì " in benefit
            text = " ".join(str(alt[k]) for k in ("comparison_with_top_choice", "what_makes_vpbank_better", "breakeven_text", "illustrative_fee_note", "illustrative_sla_note"))
            for phrase in banned:
                assert phrase not in text, phrase


def test_vietnamese_advice_has_no_internal_codes_and_uses_vietnamese_numbers(all_reports):
    for rep in all_reports.values():
        texts = [rep["headline"]["text"], *(r["rationale"] for r in rep["recommendations"])]
        for alt in rep["vpbank_alternatives"]:
            texts += [alt["comparison_with_top_choice"], alt["what_makes_vpbank_better"], alt["breakeven_text"]]
        for t in texts:
            assert not re.search(r"\b[A-Z]+_[A-Z_]+\b", t.replace("BANK_TRANSFER", "").replace("QR_GATEWAY", "")), t
            assert not re.search(r"\d,\d{3}", t), t
            assert not re.search(r"\d\.\d{1,2}(%| ngày)", t), t


def test_headline_is_a_sentence_and_does_not_contradict_the_table(all_reports):
    for mid, rep in all_reports.items():
        text = rep["headline"]["text"]
        assert text[0].isupper(), f"{mid}: {text}"
        cod_kept = any(r["method_code"] == "COD" and r["action"] == "KEEP" for r in rep["recommendations"])
        if rep["headline"]["primary_action"] == "SHIFT_TO_PREPAID" and cod_kept:
            assert "vẫn giữ cod" in text.lower(), f"{mid}: {text}"


def test_payout_speed_ignores_channels_that_have_no_payout_yet(all_reports):
    metrics = all_reports["MCH-018"]["channel_metrics"]
    ghtk = next(m for m in metrics if m["provider_code"] == "GHTK" and m["method_code"] == "COD")
    assert ghtk["avg_settlement_speed_bd"] == 0.0
    assert ghtk["speed_sample_orders"] == 0
    cod = [m for m in metrics if m["method_code"] == "COD" and m["speed_sample_orders"]]
    expected = sum(m["avg_settlement_speed_bd"] * m["speed_sample_orders"] for m in cod) / sum(m["speed_sample_orders"] for m in cod)
    shown = f"{expected:.1f}".replace(".", ",")
    assert f"{shown} ngày làm việc" in all_reports["MCH-018"]["headline"]["text"]


def test_marketplace_advice_does_not_claim_large_volume(engine: ReconciliationEngine):
    for merchant_id in ("MCH-034", "MCH-018", "MCH-011"):
        for rec in analyze_merchant_channels(engine, merchant_id, language="vi")["recommendations"]:
            assert "đơn lớn" not in rec["rationale"]
            assert "GMV" not in rec["rationale"]
