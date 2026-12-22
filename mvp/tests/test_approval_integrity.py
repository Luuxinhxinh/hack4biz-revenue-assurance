"""One live proposal per order, a way to reject, and an audit trail that names records and people."""

from __future__ import annotations

import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.db import init_state_db  # noqa: E402
from app.engine.reconciler import ReconciliationEngine  # noqa: E402
from app.main import create_app  # noqa: E402

URL = "/api/merchants/MCH-034"
REASON = "Khách báo đã nhận hoàn qua sàn, cần kiểm tra lại."


@pytest.fixture(scope="module")
def engine() -> ReconciliationEngine:
    return ReconciliationEngine()


@pytest.fixture()
def client(tmp_path: Path, engine: ReconciliationEngine) -> TestClient:
    return TestClient(create_app(state_db_path=tmp_path / "s.sqlite", engine=engine))


def _as(client: TestClient, name: str, role: str = "approver", merchant: str = "MCH-034") -> dict[str, str]:
    body = {"merchant_id": merchant, "role": role, "display_name": name}
    return {"Authorization": f"Bearer {client.post('/api/session', json=body).json()['token']}"}


def _create(client: TestClient, order: str = "ORD-01801", **body: Any):
    return client.post(f"{URL}/approvals", json={"order_id": order, **body}, headers=_as(client, "Lan", "owner"))


def _approve(client: TestClient, pid: str, name: str):
    return client.post(f"{URL}/approvals/{pid}/approve", json={}, headers=_as(client, name))


def _reject(client: TestClient, pid: str, name: str = "Minh Quản lý", note: str = REASON):
    return client.post(f"{URL}/approvals/{pid}/reject", json={"note": note}, headers=_as(client, name))


def _logs(client: TestClient) -> list[dict[str, Any]]:
    return client.get(f"{URL}/audit", headers=_as(client, "Lan", "owner")).json()["audit_logs"]


def test_an_order_cannot_have_two_live_proposals(client):
    first = _create(client).json()
    again = _create(client)
    assert again.status_code == 409
    assert "PROPOSAL_EXISTS" in again.json()["detail"]
    assert first["proposal_id"] in again.json()["detail"]


def test_an_approved_refund_cannot_be_proposed_and_approved_again(client):
    pid = _create(client).json()["proposal_id"]
    _approve(client, pid, "Lan Kế toán")
    assert _approve(client, pid, "Minh Quản lý").json()["status"] == "APPROVED"
    assert _create(client).status_code == 409


def test_two_clicks_at_the_same_time_create_one_proposal(client):
    headers = _as(client, "Lan", "owner")
    post = lambda _: client.post(f"{URL}/approvals", json={"order_id": "ORD-01801"}, headers=headers).status_code  # noqa: E731
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(post, range(8)))
    assert sorted(codes) == [200] + [409] * 7


def test_reject_needs_a_reason_and_records_who_and_why(client):
    pid = _create(client).json()["proposal_id"]
    for empty in ("", "   ", "không"):
        blocked = _reject(client, pid, note=empty)
        assert blocked.status_code == 400
        assert "REJECT_REASON_REQUIRED" in blocked.json()["detail"]

    rejected = _reject(client, pid).json()
    assert (rejected["status"], rejected["rejected_by"], rejected["reject_reason"]) == ("REJECTED", "Minh Quản lý", REASON)
    entry = _logs(client)[-1]
    assert entry["event_type"] == "PROPOSAL_REJECTED"
    assert entry["actor"] == "Minh Quản lý"
    assert entry["details"]["note"] == REASON


def test_the_second_approver_can_reject_after_the_first_agreed(client):
    pid = _create(client).json()["proposal_id"]
    _approve(client, pid, "Lan Kế toán")
    assert _reject(client, pid).json()["status"] == "REJECTED"
    assert _approve(client, pid, "Hoa Giám đốc").status_code == 409


def test_a_rejected_order_can_be_proposed_again_but_a_closed_proposal_cannot_change(client):
    pid = _create(client).json()["proposal_id"]
    _reject(client, pid)
    assert _reject(client, pid).status_code == 409
    second = _create(client)
    assert second.status_code == 200
    _approve(client, second.json()["proposal_id"], "Lan Kế toán")
    _approve(client, second.json()["proposal_id"], "Minh Quản lý")
    assert _reject(client, second.json()["proposal_id"]).status_code == 409


def test_another_shop_cannot_reject(client):
    pid = _create(client).json()["proposal_id"]
    headers = _as(client, "Kẻ lạ", merchant="MCH-018")
    assert client.post(f"/api/merchants/MCH-018/approvals/{pid}/reject", json={"note": REASON}, headers=headers).status_code == 404
    assert client.post(f"{URL}/approvals/{pid}/reject", json={"note": REASON}, headers=headers).status_code == 403


def test_names_come_from_the_session_and_not_from_the_request(client):
    proposal = _create(client, requested_by="Người khác").json()
    assert proposal["requested_by"] == "Lan"
    assert _logs(client)[-1]["actor"] == "Lan"
    body = {"granted_by": "Người khác"}
    assert client.post(f"{URL}/consent", json=body, headers=_as(client, "Lan", "owner")).json()["granted_by"] == "Lan"


def test_the_same_person_cannot_approve_twice_by_changing_spaces_or_accents_encoding(client):
    pid = _create(client).json()["proposal_id"]
    _approve(client, pid, "Lan Kế toán")
    for alias in ("lan  kế   toán", "Lan Kê\u0301 toa\u0301n"):
        assert _approve(client, pid, alias).status_code == 403, alias


def test_every_decision_in_the_log_names_its_finding_amount_and_source_records(client):
    pid = _create(client).json()["proposal_id"]
    _approve(client, pid, "Lan Kế toán")
    _reject(client, pid)
    decisions = [x["details"] for x in _logs(client) if x["event_type"].startswith("PROPOSAL_")]
    assert len(decisions) == 3
    for d in decisions:
        assert d["proposal_id"] == pid
        assert d["root_cause_code"] == "CANCEL_NOT_REFUNDED"
        assert d["action_amount_vnd"] > 0
        assert d["requires_dual_approval"] is True
        assert {"ORD-01801", "PAY-001799"} <= set(d["source_records"])


def test_an_older_saved_database_still_opens(tmp_path: Path):
    path = tmp_path / "old.sqlite"
    con = init_state_db(path)
    for column in ("requested_by", "rejected_by", "reject_reason", "rejected_at"):
        con.execute(f"ALTER TABLE approval_proposals DROP COLUMN {column}")
    con.commit()
    con.close()
    reopened: sqlite3.Connection = init_state_db(path)
    columns = {r["name"] for r in reopened.execute("PRAGMA table_info(approval_proposals)")}
    assert {"requested_by", "rejected_by", "reject_reason", "rejected_at"} <= columns


def test_a_proposal_without_a_note_is_described_in_vietnamese(client):
    summary = _create(client).json()["summary"]
    assert summary.startswith("Đề xuất hoàn khách 1.024.000") and "refund" not in summary
