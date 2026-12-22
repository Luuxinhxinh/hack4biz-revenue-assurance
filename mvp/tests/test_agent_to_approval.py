"""The agent's finding travels with the proposal, and a disagreement needs a human reason."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.agent.verifier import verify_agent_result  # noqa: E402
from app.engine.reconciler import ReconciliationEngine  # noqa: E402
from app.main import create_app  # noqa: E402

URL = "/api/merchants/MCH-034"
ORDER = "ORD-01801"
ACTION = "Hoàn khách 1.024.000đ theo giao dịch PAY-001799 rồi đảo doanh thu."


class FakeAgent:
    """Reads the payments, then concludes with whatever the test wants."""

    def __init__(self, **over: Any):
        self.final = {
            "status": "concluded", "root_cause_code": "CANCEL_NOT_REFUNDED", "exposure_vnd": -898048,
            "hypotheses": [], "evidence": ["PAY-001799", "STL-01460"],
            "explanation_vi": "Đơn đã hủy nhưng PAY-001799 chưa hoàn cho khách.",
            "proposed_actions": [{"type": "refund", "target": "merchant_finance", "text": ACTION}],
            "owner_role": "merchant_finance", **over,
        }

    def step(self, history: list[dict[str, Any]], _tools: list[str]) -> dict[str, Any]:
        done = sum(1 for h in history if h["role"] == "tool")
        for i, name in enumerate(("get_order", "find_payments", "compute_expected", "find_payout_lines")):
            if done == i:
                return {"tool_call": {"name": name, "args": {"order_id": ORDER}}}
        return {"final": dict(self.final)}


@pytest.fixture(scope="module")
def engine() -> ReconciliationEngine:
    return ReconciliationEngine()


@pytest.fixture()
def client(tmp_path: Path, engine: ReconciliationEngine) -> TestClient:
    return TestClient(create_app(state_db_path=tmp_path / "s.sqlite", engine=engine))


def _as(client: TestClient, name: str, role: str = "approver") -> dict[str, str]:
    body = {"merchant_id": "MCH-034", "role": role, "display_name": name}
    return {"Authorization": f"Bearer {client.post('/api/session', json=body).json()['token']}"}


def _investigate(client: TestClient, agent: FakeAgent | None) -> dict[str, Any]:
    client.app.state.agent_client = agent
    client.app.state.agent_force_mode = None if agent else "fallback"
    return client.post(f"{URL}/orders/{ORDER}/investigate", json={}, headers=_as(client, "Lan", "owner")).json()


def _create(client: TestClient) -> dict[str, Any]:
    return client.post(f"{URL}/approvals", json={"order_id": ORDER}, headers=_as(client, "Lan", "owner")).json()


def _approve(client: TestClient, pid: str, name: str, note: str = ""):
    return client.post(f"{URL}/approvals/{pid}/approve", json={"note": note}, headers=_as(client, name))


def test_agreeing_agent_attaches_its_action_and_evidence_to_the_proposal(client):
    run = _investigate(client, FakeAgent())
    review = _create(client)["agent_review"]
    assert review["outcome"] == "AGREED"
    assert review["investigation_id"] == run["investigation_id"]
    assert review["action_text"] == ACTION
    assert review["evidence"] == ["PAY-001799", "STL-01460"]


def test_action_text_with_another_amount_is_not_put_in_the_proposal(client):
    """898.048 is what the shop holds after fees; the customer must get 1.024.000 back."""
    text = "Hoàn tiền 898048 VND cho khách vì đơn ORD-01801 đã hủy (PAY-001799)."
    _investigate(client, FakeAgent(proposed_actions=[{"type": "refund", "target": "merchant_finance", "text": text}]))
    url = f"{URL}/orders/{ORDER}/investigations"
    before = client.get(url, headers=_as(client, "Lan", "owner")).json()["agent_review"]
    after = _create(client)["agent_review"]
    for review in (before, after):
        assert review["outcome"] == "AGREED"  # cause and exposure are still right
        assert review["action_text"] == ""


def test_action_text_may_mention_other_amounts_next_to_the_right_one(client):
    text = "Hoàn khách 1.024.000đ (shop đang giữ 898.048đ sau phí) theo PAY-001799."
    _investigate(client, FakeAgent(proposed_actions=[{"type": "refund", "target": "merchant_finance", "text": text}]))
    assert _create(client)["agent_review"]["action_text"] == text


def test_agent_is_told_to_refund_what_the_customer_paid():
    from app.agent.prompts import AGENT_INVESTIGATION_PROMPT

    assert "hoàn khách đúng số khách đã trả" in AGENT_INVESTIGATION_PROMPT


def test_engine_still_decides_amount_and_number_of_approvers(client):
    _investigate(client, FakeAgent())
    proposal = _create(client)
    assert proposal["action_amount_vnd"] == 1024000  # what the customer paid, not the 898.048 kept after fees
    assert proposal["requires_dual_approval"] is True


def test_no_investigation_means_no_agent_claim_and_normal_approval(client):
    proposal = _create(client)
    assert proposal["agent_review"] is None
    assert _approve(client, proposal["proposal_id"], "Lan Kế toán").status_code == 200


def test_scripted_fallback_is_never_presented_as_an_independent_agreement(client):
    assert _investigate(client, None)["mode"] == "scripted"
    assert _create(client)["agent_review"] is None


def test_disagreement_needs_a_written_reason_from_every_approver(client):
    _investigate(client, FakeAgent(root_cause_code="REFUND_NOT_SYNCED", exposure_vnd=0))
    proposal = _create(client)
    assert proposal["agent_review"]["outcome"] == "NEEDS_REVIEW"
    assert proposal["agent_review"]["root_cause_code"] == "REFUND_NOT_SYNCED"
    pid = proposal["proposal_id"]

    for empty in ("", "   ", "ok"):
        blocked = _approve(client, pid, "Lan Kế toán", empty)
        assert blocked.status_code == 409
        assert "AGENT_REVIEW_REASON_REQUIRED" in blocked.json()["detail"]

    reason = "Đã xem sao kê, đơn hủy và chưa có giao dịch hoàn."
    assert _approve(client, pid, "Lan Kế toán", reason).json()["status"] == "PENDING_L2_CHECKER"
    assert _approve(client, pid, "Minh Quản lý").status_code == 409
    assert _approve(client, pid, "Minh Quản lý", reason).json()["status"] == "APPROVED"

    logs = client.get(f"{URL}/audit", headers=_as(client, "Lan", "owner")).json()["audit_logs"]
    approvals = [x["details"] for x in logs if x["event_type"].startswith("PROPOSAL_L2")]
    assert [a["note"] for a in approvals] == [reason, reason]
    assert all(a["agent_review_outcome"] == "NEEDS_REVIEW" and a["investigation_id"] for a in approvals)


def test_disagreement_found_after_the_proposal_was_created_also_blocks(client):
    pid = _create(client)["proposal_id"]
    _investigate(client, FakeAgent(root_cause_code="REFUND_NOT_SYNCED"))
    assert _approve(client, pid, "Lan Kế toán").status_code == 409


def test_a_scripted_run_does_not_erase_an_earlier_disagreement(client):
    _investigate(client, FakeAgent(root_cause_code="REFUND_NOT_SYNCED"))
    _investigate(client, None)
    assert _create(client)["agent_review"]["outcome"] == "NEEDS_REVIEW"


def test_screen_can_read_the_review_before_creating_a_proposal(client):
    headers = _as(client, "Lan", "owner")
    url = f"{URL}/orders/{ORDER}/investigations"
    assert client.get(url, headers=headers).json()["agent_review"] is None
    _investigate(client, FakeAgent())
    assert client.get(url, headers=headers).json()["agent_review"]["outcome"] == "AGREED"


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("Hoàn khách 5.555.000đ.", "UNSUPPORTED_NUMBER"),
        ("Hoàn theo PAY-999999.", "UNKNOWN_EVIDENCE"),
        ("Shop đã hoàn tiền cho khách.", "EXECUTION_CLAIM"),
        ("Gọi [MASKED_BUYER] để hoàn.", "PII_LEAK"),
    ],
)
def test_action_text_is_verified_like_the_explanation(engine, text, code):
    finding = engine.get_order_finding("MCH-034", ORDER)
    result = {**FakeAgent().final, "proposed_actions": [{"type": "x", "target": "y", "text": text}]}
    outputs = [{"payment_id": "PAY-001799", "line": "STL-01460", "net": 898048, "paid": 1024000}]
    assert code in verify_agent_result(result, outputs, finding, {"CANCEL_NOT_REFUNDED"})["failed_rules"]


@pytest.mark.parametrize(
    ("merchant", "order"), [("MCH-011", "ORD-00373"), ("MCH-034", "ORD-01801"), ("MCH-018", "ORD-00047"), ("MCH-018", "ORD-02186")]
)
def test_scripted_run_speaks_plain_vietnamese(client, merchant, order):
    client.app.state.agent_force_mode = "fallback"
    body = {"merchant_id": merchant, "role": "owner", "display_name": "Lan"}
    headers = {"Authorization": f"Bearer {client.post('/api/session', json=body).json()['token']}"}
    run = client.post(f"/api/merchants/{merchant}/orders/{order}/investigate", json={}, headers=headers).json()
    text = " ".join([run["explanation_vi"], *(a["text"] for a in run["proposed_actions"])])
    assert run["verifier"]["passed"] is True
    for jargon in ("VND", "GL ", "Refund", "Initiate", "claim", " cod ", "2026-"):
        assert jargon not in text
