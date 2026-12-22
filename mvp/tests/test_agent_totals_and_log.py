"""Totals the agent may quote come from the tools, and a blocked answer says why in the log."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.agent.agent_loop import investigate_order  # noqa: E402
from app.agent.llm_service import AIService  # noqa: E402
from app.agent.tools import build_scoped_toolset  # noqa: E402
from app.db import init_state_db  # noqa: E402
from app.engine.reconciler import ReconciliationEngine  # noqa: E402
from app.governance.approval import list_audit_logs  # noqa: E402


@pytest.fixture(scope="module")
def engine() -> ReconciliationEngine:
    return ReconciliationEngine()


def _finding(engine, merchant_id, order_id):
    return engine.get_order_finding(merchant_id, order_id)


def test_payment_totals_are_given_so_the_agent_never_adds_them_up(engine):
    result = build_scoped_toolset(engine, None, "MCH-011")["find_payments"](order_id="ORD-00373")
    assert result["success_count"] == 2
    assert result["success_amount_total_vnd"] == 1862000
    assert result["success_net_total_vnd"] == 1845614


class _BadNumberAgent:
    def step(self, history, tool_names):
        return {"final": {
            "status": "concluded", "root_cause_code": "DUPLICATE_CAPTURE", "exposure_vnd": -922807,
            "hypotheses": [], "evidence": [], "proposed_actions": [], "explanation_vi": "Thừa 7.777.777đ.",
        }}


def test_audit_log_keeps_the_number_that_was_blocked(engine, tmp_path):
    conn = init_state_db(tmp_path / "s.sqlite")
    investigate_order(
        engine=engine, conn=conn, merchant_id="MCH-011", order_id="ORD-00373",
        engine_finding=_finding(engine, "MCH-011", "ORD-00373"), actor="Test", agent_client=_BadNumberAgent(),
    )
    logs = json.dumps(list_audit_logs(conn, "MCH-011"), ensure_ascii=False, default=str)
    assert "7777777" in logs


class _Recorder:
    def __init__(self):
        self.prompts = []

    def generate(self, system_prompt, user_prompt, **_kwargs):
        self.prompts.append(user_prompt)
        return "ORD-01801"


def test_the_model_reads_owner_names_not_internal_codes(engine):
    client = _Recorder()
    service = AIService(llm_client=client)
    finding = _finding(engine, "MCH-034", "ORD-01801")
    service.explain_order(finding, language="vi")
    service.draft_claim(finding, language="vi")
    assert len(client.prompts) == 2
    for prompt in client.prompts:
        assert "merchant_finance" not in prompt
        assert "Kế toán cửa hàng" in prompt


def _chat_client(tmp_path, engine, llm):
    from fastapi.testclient import TestClient

    from app.governance.session import create_session_token
    from app.main import create_app

    client = TestClient(create_app(state_db_path=tmp_path / "s.sqlite", llm_client=llm, engine=engine))
    client.headers["Authorization"] = "Bearer " + create_session_token("MCH-034", "owner", "Chủ shop")["token"]
    return client


class _Down:
    def generate(self, *_args, **_kwargs):
        raise RuntimeError("no model")


def test_assistant_sees_the_same_owed_amount_as_the_screen(engine, tmp_path):
    recorder = _Recorder()
    _chat_client(tmp_path, engine, recorder).post("/api/merchants/MCH-034/chat", json={"message": "Tôi đáng lẽ nhận bao nhiêu?"})
    assert '"entitled_vnd": 21957596' in recorder.prompts[0]
    # The contract net of all orders still counts the cancelled one, so the model must not see that total.
    assert "22855644" not in recorder.prompts[0]


def test_assistant_answers_totals_without_a_model_the_way_the_screen_shows_them(engine, tmp_path):
    client = _chat_client(tmp_path, engine, _Down())
    ask = lambda q: client.post("/api/merchants/MCH-034/chat", json={"message": q, "language": "vi"}).json()["answer"]  # noqa: E731
    received = ask("Tôi thực nhận bao nhiêu?")
    assert "19.351.816đ" in received and "21.957.596đ" in received and "22.855.644" not in received
    assert "gồm cả đơn hủy" in ask("Doanh thu của tôi bao nhiêu?")


def test_draft_for_a_cancelled_order_says_the_shop_is_owed_nothing(engine):
    text = AIService(llm_client=_Down()).draft_claim(_finding(engine, "MCH-034", "ORD-01801"), language="vi")["draft_text"]
    assert "đáng lẽ nhận 0đ" in text


def test_channel_summary_without_a_model_says_what_to_do_next(engine):
    from app.engine.channel_advisor import analyze_merchant_channels

    report = analyze_merchant_channels(engine, "MCH-018", language="vi")
    text = AIService(llm_client=_Down()).advise_channels(report, language="vi", use_llm=True)["summary"]
    assert "ONEPAY" in text and "Xin báo giá ít nhất 2 đối tác khác" in text


def test_what_should_i_do_today_is_never_answered_with_just_the_date(engine, tmp_path):
    client = _chat_client(tmp_path, engine, _Down())
    answer = client.post("/api/merchants/MCH-034/chat", json={"message": "Hôm nay tôi nên làm gì trước?", "language": "vi"}).json()["answer"]
    # Customers' money comes first.
    assert "ORD-01801" in answer and "hôm nay là ngày" not in answer


@pytest.mark.parametrize("claim", [
    "Hệ thống đã lên lịch kiểm tra tự động lại vào ngày hết hạn.",
    "Em đã đặt lịch kiểm tra lại ngày 03/12/2026.",
    "Hệ thống sẽ tự động kiểm tra lại sau ngày 03/12/2026.",
])
def test_nothing_may_claim_that_the_app_checks_again_by_itself(claim):
    from app.agent.verifier import _claims_execution

    assert _claims_execution(claim)
    assert not _claims_execution("Tiền vẫn trong hạn, nên xem lại sau ngày 03/12/2026.")


def test_the_recheck_tool_only_notes_a_date(engine):
    from app.agent.tools import build_scoped_toolset

    result = build_scoped_toolset(engine, None, "MCH-018")["schedule_recheck"](order_id="ORD-02186", recheck_date="2026-12-03")
    assert result["status"] == "DATE_NOTED" and result["runs_automatically"] is False
