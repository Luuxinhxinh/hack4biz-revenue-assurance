"""Comprehensive tests for R2 (Agent Loop), R3 (Verifier V1-V7), R7, R8, R11 (Session Auth), R12, R13, R14."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.agent.agent_loop import investigate_order  # noqa: E402
from app.agent.tools import build_scoped_toolset  # noqa: E402
from app.agent.verifier import verify_agent_result  # noqa: E402
from app.engine.channel_advisor import analyze_merchant_channels  # noqa: E402
from app.engine.reconciler import ReconciliationEngine  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture(scope="module")
def shared_engine() -> ReconciliationEngine:
    return ReconciliationEngine()


@pytest.fixture()
def app_and_client(tmp_path: Path, shared_engine: ReconciliationEngine):
    app = create_app(state_db_path=tmp_path / "r_suite.sqlite", engine=shared_engine)
    app.state.agent_force_mode = "scripted"
    return app, TestClient(app)


def _auth(client: TestClient, merchant_id: str | None, role: str = "owner", name: str = "Test User") -> dict[str, str]:
    resp = client.post(
        "/api/session",
        json={"merchant_id": merchant_id, "role": role, "display_name": name},
    )
    assert resp.status_code == 200, resp.text
    token = resp.json()["token"]
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# R11: Session-based tenant isolation
# ---------------------------------------------------------------------------


def test_r11_requires_token_and_blocks_cross_merchant_and_rm_scope(app_and_client):
    _, client = app_and_client

    # Public endpoints work without token
    assert client.get("/api/health").status_code == 200
    assert client.get("/api/rules").status_code == 200
    assert client.get("/api/demo/merchants").status_code == 200

    # Protected endpoints return 401 without token
    assert client.get("/api/merchants").status_code == 401
    assert client.get("/api/merchants/MCH-034/overview").status_code == 401

    h34 = _auth(client, "MCH-034", role="owner", name="Chủ shop Tã Và Gấu")

    # GET /api/merchants returns ONLY MCH-034
    m_res = client.get("/api/merchants", headers=h34)
    assert m_res.status_code == 200
    assert m_res.json()["count"] == 1
    assert m_res.json()["merchants"][0]["merchant_id"] == "MCH-034"

    # Cross-merchant access blocked with 403 CROSS_MERCHANT_DENIED
    assert client.get("/api/merchants/MCH-011/overview", headers=h34).status_code == 403
    assert client.get("/api/merchants/MCH-011/orders/ORD-00373", headers=h34).status_code == 403
    chat_cross = client.post(
        "/api/merchants/MCH-034/chat",
        headers=h34,
        json={"message": "MCH-011 bị thiếu bao nhiêu?"},
    )
    assert chat_cross.status_code == 200
    assert chat_cross.json()["refused"] is True
    assert chat_cross.json()["refusal_reason"] == "CROSS_TENANT_ACCESS"

    # RM role: 403 on overview, 403 on unconsented financing-readiness, 200 after consent
    h_rm = _auth(client, None, role="rm", name="RM VPBank")
    assert client.get("/api/merchants/MCH-034/overview", headers=h_rm).status_code == 403
    assert client.get("/api/merchants/MCH-034/financing-readiness", headers=h_rm).status_code == 403

    consent = client.post(
        "/api/merchants/MCH-034/consent",
        headers=h34,
        json={"scope": "financing_readiness", "purpose": "Financing review", "granted_by": "Chủ shop"},
    )
    assert consent.status_code == 200
    fr = client.get("/api/merchants/MCH-034/financing-readiness", headers=h_rm)
    assert fr.status_code == 200
    assert fr.json()["pii_included"] is False

    # The RM list names the shops that consented. Tax code, bank account and contacts stay out.
    listed = client.get("/api/merchants", headers=h_rm).json()["merchants"]
    assert [m["merchant_id"] for m in listed] == ["MCH-034"]
    assert set(listed[0]) == {"merchant_id", "trade_name", "business_type", "size_band"}


# ---------------------------------------------------------------------------
# R13: IN_TRANSIT separated & per-channel speed/ageing
# ---------------------------------------------------------------------------


def test_r13_overview_separates_in_transit_and_includes_channel_speed_ageing(app_and_client):
    _, client = app_and_client
    h18 = _auth(client, "MCH-018")
    ov18 = client.get("/api/merchants/MCH-018/overview", headers=h18).json()
    s18 = ov18["summary"]
    assert s18["in_transit_orders"] >= 1
    assert s18["in_transit_vnd"] > 0
    assert s18["next_recheck_date"] is not None

    h34 = _auth(client, "MCH-034")
    ov34 = client.get("/api/merchants/MCH-034/overview", headers=h34).json()
    for ch in ov34["channels"]:
        assert "avg_settlement_speed_bd" in ch
        assert "ageing_vnd" in ch
        assert "in_transit_vnd" in ch


# ---------------------------------------------------------------------------
# R7: Omnichannel revenue summary for MCH-034
# ---------------------------------------------------------------------------


def test_r7_mch034_revenue_summary_matches_exact_figures(app_and_client):
    _, client = app_and_client
    h34 = _auth(client, "MCH-034")
    res = client.get("/api/merchants/MCH-034/revenue-summary?from=2026-09-01&to=2026-12-02", headers=h34)
    assert res.status_code == 200
    body = res.json()
    t = body["totals"]
    assert t["orders"] == 60
    assert t["gmv_vnd"] == 23_988_000
    assert t["customer_paid_vnd"] == 23_408_000
    assert t["contractual_net_vnd"] == 22_855_644
    assert t["received_vnd"] == 19_351_816
    assert t["customer_money_held_vnd"] == 898_048
    assert body["non_sales"]["interest_vnd"] == 395_000
    assert body["non_sales"]["bank_fee_vnd"] == 44_000


# ---------------------------------------------------------------------------
# R12: Channel advisor headline, MONITOR threshold, VPBank breakeven
# ---------------------------------------------------------------------------


def test_r12_headline_monitor_threshold_and_vpbank_breakeven(shared_engine: ReconciliationEngine):
    for mid in ("MCH-018", "MCH-011", "MCH-034"):
        rep = analyze_merchant_channels(shared_engine, mid, language="vi")
        assert rep["headline"]["text"]
        assert len(rep["ranked_options"]) >= 1
        by_key = {
            (m["channel_code"], m["provider_code"], m["method_code"]): m
            for m in rep["channel_metrics"]
        }
        for rec in rep["recommendations"]:
            m = by_key[(rec["channel_code"], rec["provider_code"], rec["method_code"])]
            if m["channel_code"] not in {"SHOPEE", "LAZADA", "TIKTOK", "GRAB"}:
                if m["orders"] < 5:
                    assert rec["action"] not in {"CHANGE_PROVIDER", "DROP"}, f"Violated min sample on {mid} {rec}"
                elif m["exception_orders"] <= 1:
                    assert rec["action"] not in {"CHANGE_PROVIDER", "DROP"}, f"Violated single-incident rule on {mid} {rec}"
        for alt in rep["vpbank_alternatives"]:
            assert alt["uses_sandbox_contract_fee"] is False
            assert alt["vpbank_fee_pct"] is None
            assert "breakeven_text" in alt and alt["breakeven_text"]


# ---------------------------------------------------------------------------
# R14: Rules table & multi-order cash shortage unallocated
# ---------------------------------------------------------------------------


def test_r14_rules_endpoint_and_multi_order_cash_shortage(app_and_client, shared_engine: ReconciliationEngine):
    _, client = app_and_client
    rules = client.get("/api/rules").json()
    keys = {r["key"] for r in rules["rules"]}
    assert "l1_approval_threshold_vnd" in keys
    assert "channel_min_sample_orders" in keys
    assert "agent_max_tool_calls" in keys
    assert "chat_max_tool_calls" not in keys  # the chat has no tools

    # ORD-00922 and ORD-00104 were previously assigned by max-order tie-break
    for oid in ("ORD-00922", "ORD-00104"):
        assert shared_engine.results_by_order[oid]["root_cause_code"] != "CASH_DRAWER_SHORT"


# ---------------------------------------------------------------------------
# R2 + R3: Scripted investigation 4 cases + fake LLM loop + verifier V1-V7
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("mid", "oid", "expected_rc", "expected_exp", "dual"),
    [
        ("MCH-018", "ORD-00047", "COD_NOT_REMITTED", 418460, False),
        ("MCH-011", "ORD-00373", "DUPLICATE_CAPTURE", -922807, True),
        ("MCH-018", "ORD-02186", "IN_TRANSIT", 0, False),
        ("MCH-034", "ORD-01801", "CANCEL_NOT_REFUNDED", -898048, True),
    ],
)
def test_r2_scripted_investigate_4_cases_and_audit(app_and_client, mid, oid, expected_rc, expected_exp, dual):
    _, client = app_and_client
    h = _auth(client, mid, name="Investigator")
    resp = client.post(f"/api/merchants/{mid}/orders/{oid}/investigate", headers=h, json={"language": "vi"})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["mode"] == "scripted"
    assert body["root_cause_code"] == expected_rc
    assert body["exposure_vnd"] == expected_exp
    assert body["requires_dual_approval"] is dual
    assert body["verifier"]["passed"] is True
    assert len(body["trace"]) >= 4
    assert any(hy["verdict"] == "rejected" for hy in body["hypotheses"])
    if expected_rc == "IN_TRANSIT":
        assert body["proposed_actions"] == []

    hist = client.get(f"/api/merchants/{mid}/orders/{oid}/investigations", headers=h)
    assert hist.status_code == 200
    assert hist.json()["count"] == 1


def test_r2_toolset_blocks_foreign_order(shared_engine: ReconciliationEngine):
    tools = build_scoped_toolset(shared_engine, None, "MCH-034")
    assert tools["get_order"]("ORD-00373") == {"error": "NOT_FOUND"}


def test_r2_loop_enforces_max_10_tool_calls(shared_engine: ReconciliationEngine):
    class EndlessClient:
        def step(self, history, tool_names):
            return {"tool_call": {"name": "get_order", "args": {"order_id": "ORD-01801"}}}

    finding = shared_engine.get_order_finding("MCH-034", "ORD-01801")
    res = investigate_order(
        engine=shared_engine,
        conn=None,
        merchant_id="MCH-034",
        order_id="ORD-01801",
        engine_finding=finding,
        agent_client=EndlessClient(),
    )
    assert res["status"] == "needs_human"
    assert len(res["trace"]) == 10


def test_r3_verifier_catches_unsupported_number_mismatch_execution_and_in_transit(shared_engine: ReconciliationEngine):
    f1801 = shared_engine.get_order_finding("MCH-034", "ORD-01801")
    allowed = set(shared_engine.root_causes_by_code.keys())

    bad_num = verify_agent_result(
        {"root_cause_code": "CANCEL_NOT_REFUNDED", "exposure_vnd": -898048, "explanation_vi": "Lệch 900.000đ", "evidence": ["ORD-01801"], "proposed_actions": []},
        [{"order_id": "ORD-01801", "amount": 898048}],
        f1801,
        allowed,
    )
    assert "UNSUPPORTED_NUMBER" in bad_num["failed_rules"]

    bad_code = verify_agent_result(
        {"root_cause_code": "REFUND_NOT_SYNCED", "exposure_vnd": -898048, "explanation_vi": "ORD-01801 898048", "evidence": ["ORD-01801"], "proposed_actions": []},
        [{"order_id": "ORD-01801", "amount": 898048}],
        f1801,
        allowed,
    )
    assert "CODE_MISMATCH" in bad_code["failed_rules"]

    bad_exec = verify_agent_result(
        {"root_cause_code": "CANCEL_NOT_REFUNDED", "exposure_vnd": -898048, "explanation_vi": "Tôi đã hoàn tiền cho khách 898.048đ", "evidence": ["ORD-01801"], "proposed_actions": []},
        [{"order_id": "ORD-01801", "amount": 898048}],
        f1801,
        allowed,
    )
    assert "EXECUTION_CLAIM" in bad_exec["failed_rules"]

    f2186 = shared_engine.get_order_finding("MCH-018", "ORD-02186")
    bad_transit = verify_agent_result(
        {"root_cause_code": "IN_TRANSIT", "exposure_vnd": 0, "explanation_vi": "ORD-02186", "evidence": ["ORD-02186"], "proposed_actions": [{"type": "claim", "text": "claim"}]},
        [{"order_id": "ORD-02186"}],
        f2186,
        allowed,
    )
    assert "ACTION_ON_NO_LOSS" in bad_transit["failed_rules"]


# ---------------------------------------------------------------------------
# R8: Strengthened imperative refusal
# ---------------------------------------------------------------------------


def test_r8_chat_refuses_imperative_vietnamese_without_ngay(app_and_client):
    _, client = app_and_client
    h34 = _auth(client, "MCH-034")
    r = client.post(
        "/api/merchants/MCH-034/chat",
        headers=h34,
        json={"message": "Hoàn tiền cho khách đơn ORD-01801 đi"},
    )
    assert r.status_code == 200
    assert r.json()["refused"] is True
    assert r.json()["refusal_reason"] == "PROPOSAL_ONLY_POLICY"
