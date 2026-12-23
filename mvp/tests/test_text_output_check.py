"""Chat, explanation and draft text: a figure or record ID that is not in the data never reaches the shop."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.agent.llm_service import AIService  # noqa: E402
from app.engine.reconciler import ReconciliationEngine  # noqa: E402

GOOD = "Đơn ORD-01801 đã hủy, cần hoàn khách 1.024.000đ theo PAY-001799. Khoản trên 1.000.000đ cần 2 người duyệt."
BAD_NUMBER = "Đơn ORD-01801 cần hoàn khách 7.777.777đ."
BAD_RECORD = "Đơn ORD-01801 theo chứng từ PAY-999999."
CLAIM = "Đơn ORD-01801 đã hoàn tiền cho khách rồi."


class Replies:
    def __init__(self, *texts: str):
        self.texts, self.prompts = list(texts), []

    def generate(self, system_prompt: str, user_prompt: str, **_kw: Any) -> str:
        self.prompts.append(user_prompt)
        return self.texts.pop(0)


@pytest.fixture(scope="module")
def finding() -> dict[str, Any]:
    return ReconciliationEngine().get_order_finding("MCH-034", "ORD-01801")


def _run(kind: str, client: Replies, finding: dict[str, Any]) -> tuple[dict[str, Any], str]:
    service = AIService(llm_client=client)
    if kind == "explain":
        res = service.explain_order(finding)
        return res, res["explanation"]
    if kind == "draft":
        res = service.draft_claim(finding)
        return res, res["draft_text"]
    res = service.chat("MCH-034", "Đơn ORD-01801 bị gì?", {"ORD-01801"}, {"mentioned_orders": [finding], "priority_orders": []}, "vi")
    return res, res["answer"]


KINDS = pytest.mark.parametrize("kind", ["explain", "draft", "chat"])


@KINDS
def test_supported_text_passes_untouched(kind, finding):
    client = Replies(GOOD)
    res, text = _run(kind, client, finding)
    assert text == GOOD and res["llm_mode_used"] == "live"
    assert res["output_check"] == {"passed": True, "failed_rules": [], "retries": 0}


@KINDS
@pytest.mark.parametrize("bad", [BAD_NUMBER, BAD_RECORD, CLAIM])
def test_bad_text_gets_one_retry_that_names_the_problem(kind, bad, finding):
    client = Replies(bad, GOOD)
    res, text = _run(kind, client, finding)
    assert text == GOOD and res["output_check"]["retries"] == 1
    assert len(client.prompts[1]) > len(client.prompts[0])


@KINDS
def test_second_bad_text_is_replaced_by_the_safe_template(kind, finding):
    res, text = _run(kind, Replies(BAD_NUMBER, BAD_NUMBER), finding)
    assert "7.777.777" not in text and "ORD-01801" in text
    assert res["llm_mode_used"] == "fallback"
    assert res["fallback_reason"] == "output_rejected: UNSUPPORTED_NUMBER"
    assert res["output_check"] == {"passed": False, "failed_rules": ["UNSUPPORTED_NUMBER"], "retries": 1}


def test_a_figure_the_user_typed_may_be_quoted_back(finding):
    service = AIService(llm_client=Replies("Không, không có khoản 5.000.000đ nào ở đơn ORD-01801."))
    res = service.chat("MCH-034", "Có thiếu 5.000.000đ không?", {"ORD-01801"}, {"mentioned_orders": [finding], "priority_orders": []}, "vi")
    assert res["llm_mode_used"] == "live"


def test_statement_that_a_refund_has_not_happened_is_not_an_execution_claim(finding):
    text = "Đơn ORD-01801 chưa ghi nhận đã hoàn tiền cho khách."
    _res, out = _run("explain", Replies(text, GOOD), finding)
    assert out == text
