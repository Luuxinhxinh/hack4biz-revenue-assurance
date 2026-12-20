"""Behavioral API & Governance tests (Slices 1-5) via FastAPI TestClient."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.engine.reconciler import ReconciliationEngine  # noqa: E402
from app.governance.pii_masker import mask_order_payload, mask_text  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture(scope="module")
def shared_engine() -> ReconciliationEngine:
    return ReconciliationEngine()


from app.governance.session import create_session_token  # noqa: E402


class _AutoSessionClient(TestClient):
    """Test helper that attaches a matching HMAC Bearer token per merchant_id in existing tests."""

    def request(self, method: str, url: str, *args, **kwargs):
        headers = dict(kwargs.pop("headers", None) or {})
        if "Authorization" not in headers and "/api/merchants" in url:
            import re

            m = re.search(r"/api/merchants/(MCH-\d+)", url)
            mid = m.group(1) if m else "MCH-018"
            name = "Test User"
            json_body = kwargs.get("json")
            if isinstance(json_body, dict):
                name = str(json_body.get("approver_name") or json_body.get("requested_by") or json_body.get("granted_by") or name)
            if mid not in self.app.state.engine.matched["merchants_by_id"]:
                mid = "MCH-018"
            tok = create_session_token(mid, "owner", name)["token"]
            headers["Authorization"] = f"Bearer {tok}"
        kwargs["headers"] = headers
        return super().request(method, url, *args, **kwargs)


@pytest.fixture()
def client(tmp_path: Path, shared_engine: ReconciliationEngine) -> TestClient:
    app = create_app(state_db_path=tmp_path / "app_state.sqlite", engine=shared_engine)
    return _AutoSessionClient(app)


# ---------------------------------------------------------------------------
# PII Masker unit safety checks
# ---------------------------------------------------------------------------


def test_mask_order_payload_deep_copies_and_scrubs_nested_text_preserving_ids_and_vnd():
    raw = {
        "order_id": "ORD-00047",
        "merchant_id": "MCH-018",
        "customer_name": "Nguyen Van An",
        "payer_name": "Nguyen Van An",
        "customer_phone_masked": "090***1234",
        "ship_address": "12 Le Loi, Q1, TP.HCM",
        "contractual_net_vnd": 418460,
        "expected_payout_date": "2026-09-14",
        "tickets": [
            {
                "ticket_id": "TKT-000011",
                "latest_note": "Buyer Nguyen Van An called from 0909123456 or an@example.com about ORD-00047.",
            }
        ],
    }
    masked = mask_order_payload(raw)

    # Original dict untouched
    assert raw["customer_name"] == "Nguyen Van An"
    assert "Nguyen Van An" in raw["tickets"][0]["latest_note"]

    # Masked fields & scrubbed text
    assert masked["customer_name"] == "[MASKED_BUYER]"
    assert masked["payer_name"] == "[MASKED_BUYER]"
    assert masked["customer_phone_masked"] == "[MASKED_PHONE]"
    assert masked["ship_address"] == "[MASKED_ADDRESS]"
    note = masked["tickets"][0]["latest_note"]
    assert "Nguyen Van An" not in note
    assert "0909123456" not in note
    assert "an@example.com" not in note

    # IDs, VND, and dates preserved
    assert masked["order_id"] == "ORD-00047"
    assert masked["merchant_id"] == "MCH-018"
    assert masked["contractual_net_vnd"] == 418460
    assert masked["expected_payout_date"] == "2026-09-14"
    assert masked["tickets"][0]["ticket_id"] == "TKT-000011"


def test_mask_text_scrubs_explicit_raw_values_case_insensitively():
    out = mask_text("Customer tran thi binh disputed order ORD-00373", ["Tran Thi Binh"])
    assert "tran thi binh" not in out.lower()
    assert "ORD-00373" in out


# ---------------------------------------------------------------------------
# Slice 1: Health, merchants, overview, default PII masking & cross-tenant 404
# ---------------------------------------------------------------------------


def test_slice1_overview_pii_masking_and_cross_tenant_isolation(
    client: TestClient, shared_engine: ReconciliationEngine
):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    merchants = client.get("/api/merchants")
    assert merchants.status_code == 200
    assert merchants.json()["count"] == 1
    assert client.get("/api/demo/merchants").json()["count"] == 40

    ov = client.get("/api/merchants/MCH-018/overview")
    assert ov.status_code == 200
    assert ov.json()["summary"]["total_orders"] == 59

    # Cross-tenant isolation: MCH-018 asking for ORD-00373 (belongs to MCH-011) -> 404
    cross = client.get("/api/merchants/MCH-018/orders/ORD-00373")
    assert cross.status_code == 404

    unknown_merchant = client.get("/api/merchants/MCH-999/overview")
    assert unknown_merchant.status_code in {403, 404}

    # Default PII masking on orders endpoint
    orders_resp = client.get("/api/merchants/MCH-018/orders?only_exceptions=true")
    assert orders_resp.status_code == 200
    payload_str = json.dumps(orders_resp.json(), ensure_ascii=False)
    for o in orders_resp.json()["orders"]:
        raw_order = shared_engine.matched["orders_by_id"][o["order_id"]]
        raw_name = (raw_order.get("customer_name") or "").strip()
        if len(raw_name) >= 3:
            assert raw_name not in payload_str

    # Single order detail returns deterministic IDs/VND with zero raw buyer PII
    detail = client.get("/api/merchants/MCH-018/orders/ORD-00047")
    assert detail.status_code == 200
    d = detail.json()
    assert d["order_id"] == "ORD-00047"
    assert d["contractual_net_vnd"] == 418460
    assert d["open_exposure_vnd"] == 418460
    raw_047 = shared_engine.matched["orders_by_id"]["ORD-00047"]
    assert raw_047["customer_name"] not in json.dumps(d, ensure_ascii=False)

    # Non-sales endpoint
    ns = client.get("/api/merchants/MCH-036/non-sales")
    assert ns.status_code == 200
    assert any(x["bank_category"] == "OWNER_TOPUP" for x in ns.json()["non_sales_bank_lines"])


# ---------------------------------------------------------------------------
# Slice 2: No Action, Wait rule (ORD-02186 IN_TRANSIT -> 409)
# ---------------------------------------------------------------------------


def test_slice2_in_transit_order_rejected_with_409(client: TestClient):
    resp = client.post(
        "/api/merchants/MCH-018/approvals",
        json={"order_id": "ORD-02186", "requested_by": "lan.nguyen"},
    )
    assert resp.status_code == 409
    assert "IN_TRANSIT" in resp.json()["detail"]

    # Nothing persisted to proposals or audit logs
    assert client.get("/api/merchants/MCH-018/approvals").json()["count"] == 0
    assert client.get("/api/merchants/MCH-018/audit").json()["count"] == 0


# ---------------------------------------------------------------------------
# Slice 3: L1 proposal & single named approval (ORD-00047, 418,460 VND)
# ---------------------------------------------------------------------------


def test_slice3_l1_proposal_and_single_named_approval_with_audit(client: TestClient):
    create_resp = client.post(
        "/api/merchants/MCH-018/approvals",
        json={"order_id": "ORD-00047", "requested_by": "ops.minh"},
    )
    assert create_resp.status_code == 200
    prop = create_resp.json()
    assert prop["status"] == "PENDING_L1"
    assert prop["requires_dual_approval"] is False
    assert prop["action_amount_vnd"] == 418460
    assert prop["execution_mode"] == "PROPOSAL_ONLY"

    pid = prop["proposal_id"]

    # Cross-tenant approval attempt must fail with 404
    wrong_tenant = client.post(
        f"/api/merchants/MCH-011/approvals/{pid}/approve",
        json={"approver_name": "attacker"},
    )
    assert wrong_tenant.status_code == 404

    approve_resp = client.post(
        f"/api/merchants/MCH-018/approvals/{pid}/approve",
        json={"approver_name": "lead.hoa", "note": "Verified COD carrier SLA breach"},
    )
    assert approve_resp.status_code == 200
    approved = approve_resp.json()
    assert approved["status"] == "APPROVED"
    assert approved["maker_name"] == "lead.hoa"

    # Re-approving an already APPROVED proposal returns 409
    dup = client.post(
        f"/api/merchants/MCH-018/approvals/{pid}/approve",
        json={"approver_name": "other.user"},
    )
    assert dup.status_code == 409

    # Audit trail records create + approve
    audit = client.get("/api/merchants/MCH-018/audit").json()["audit_logs"]
    event_types = [a["event_type"] for a in audit]
    assert "PROPOSAL_CREATED" in event_types
    assert "PROPOSAL_APPROVED_L1" in event_types
    assert any(a["actor"] == "lead.hoa" for a in audit)


# ---------------------------------------------------------------------------
# Slice 4: L2 Maker-Checker (ORD-00373 book edit & ORD-01801 >1M/book edit)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("merchant_id", "order_id"),
    [
        ("MCH-011", "ORD-00373"),
        ("MCH-034", "ORD-01801"),
    ],
)
def test_slice4_l2_maker_checker_enforces_segregation_of_duties(
    client: TestClient, merchant_id: str, order_id: str
):
    create_resp = client.post(
        f"/api/merchants/{merchant_id}/approvals",
        json={"order_id": order_id, "requested_by": "ops.maker"},
    )
    assert create_resp.status_code == 200
    prop = create_resp.json()
    assert prop["status"] == "PENDING_L2_MAKER"
    assert prop["requires_dual_approval"] is True
    assert prop["execution_mode"] == "PROPOSAL_ONLY"

    pid = prop["proposal_id"]

    # Maker approves -> PENDING_L2_CHECKER
    maker_resp = client.post(
        f"/api/merchants/{merchant_id}/approvals/{pid}/approve",
        json={"approver_name": "Nguyen Maker", "note": "Evidence verified"},
    )
    assert maker_resp.status_code == 200
    assert maker_resp.json()["status"] == "PENDING_L2_CHECKER"
    assert maker_resp.json()["maker_name"] == "Nguyen Maker"

    # Same user as Checker (even different casing/whitespace) -> 403
    same_user = client.post(
        f"/api/merchants/{merchant_id}/approvals/{pid}/approve",
        json={"approver_name": "  nguyen maker  ", "note": "Self approve"},
    )
    assert same_user.status_code == 403

    # Distinct Checker -> APPROVED
    checker_resp = client.post(
        f"/api/merchants/{merchant_id}/approvals/{pid}/approve",
        json={"approver_name": "Tran Checker", "note": "Dual approval granted"},
    )
    assert checker_resp.status_code == 200
    final = checker_resp.json()
    assert final["status"] == "APPROVED"
    assert final["maker_name"] == "Nguyen Maker"
    assert final["checker_name"] == "Tran Checker"

    audit = client.get(f"/api/merchants/{merchant_id}/audit").json()["audit_logs"]
    actors = {a["actor"] for a in audit}
    assert "Nguyen Maker" in actors
    assert "Tran Checker" in actors


# ---------------------------------------------------------------------------
# Slice 5: Consent Gate for Financing-Readiness
# ---------------------------------------------------------------------------


def test_slice5_consent_gate_blocks_until_granted_with_zero_pii(
    client: TestClient, shared_engine: ReconciliationEngine
):
    # Before consent -> 403
    blocked = client.get("/api/merchants/MCH-018/financing-readiness")
    assert blocked.status_code == 403
    assert "Consent Required" in blocked.json()["detail"]

    # Grant consent
    consent_resp = client.post(
        "/api/merchants/MCH-018/consent",
        json={
            "scope": "financing_readiness",
            "purpose": "Share aggregated verified sales metrics with bank RM",
            "granted_by": "owner.mch018",
        },
    )
    assert consent_resp.status_code == 200
    consent = consent_resp.json()
    assert consent["status"] == "GRANTED"
    assert consent["consent_id"].startswith("CNS-")

    # After consent -> 200 with aggregated revenue metrics and zero buyer PII
    ready = client.get("/api/merchants/MCH-018/financing-readiness")
    assert ready.status_code == 200
    data = ready.json()
    assert data["pii_included"] is False
    assert data["consent"]["consent_id"] == consent["consent_id"]
    assert data["verified_revenue_metrics"]["verified_gmv_vnd"] > 0

    serialized = json.dumps(data, ensure_ascii=False)
    for o in shared_engine.list_merchant_orders("MCH-018", only_exceptions=False):
        raw_order = shared_engine.matched["orders_by_id"][o["order_id"]]
        raw_name = (raw_order.get("customer_name") or "").strip()
        if len(raw_name) >= 3:
            assert raw_name not in serialized

    # Audit log records consent grant
    audit = client.get("/api/merchants/MCH-018/audit").json()["audit_logs"]
    assert any(a["event_type"] == "CONSENT_GRANTED" and a["actor"] == "owner.mch018" for a in audit)
