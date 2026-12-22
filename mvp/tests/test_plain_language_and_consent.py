"""What the shop reads when the AI is off, and what one consent really unlocks."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.agent import llm_service, prompts  # noqa: E402
from app.engine.reconciler import ReconciliationEngine  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture(scope="module")
def engine() -> ReconciliationEngine:
    return ReconciliationEngine()


@pytest.fixture()
def client(tmp_path: Path, engine: ReconciliationEngine) -> TestClient:
    return TestClient(create_app(state_db_path=tmp_path / "s.sqlite", engine=engine))


def _auth(client: TestClient, merchant_id: str) -> dict[str, str]:
    body = {"merchant_id": merchant_id, "role": "owner", "display_name": "Chị Lan"}
    return {"Authorization": f"Bearer {client.post('/api/session', json=body).json()['token']}"}


def test_consent_for_another_purpose_does_not_open_financing_data(client: TestClient):
    headers = _auth(client, "MCH-034")
    url = "/api/merchants/MCH-034"
    client.post(f"{url}/consent", json={"scope": "marketing", "purpose": "newsletter"}, headers=headers)
    assert client.get(f"{url}/financing-readiness", headers=headers).status_code == 403

    client.post(f"{url}/consent", json={"scope": "financing_readiness", "purpose": "loan"}, headers=headers)
    assert client.get(f"{url}/financing-readiness", headers=headers).status_code == 200


def test_financing_data_keeps_shop_money_and_customer_money_apart(client: TestClient):
    headers = _auth(client, "MCH-034")
    client.post("/api/merchants/MCH-034/consent", json={}, headers=headers)
    metrics = client.get("/api/merchants/MCH-034/financing-readiness", headers=headers).json()["verified_revenue_metrics"]
    assert metrics["at_risk_vnd"] == 922791
    assert metrics["customer_money_held_vnd"] == 898048


def _finding(engine: ReconciliationEngine, merchant_id: str, order_id: str) -> dict:
    return next(o for o in engine.list_merchant_orders(merchant_id, only_exceptions=False) if o["order_id"] == order_id)


ENGLISH = re.compile(r"\b(the|and|for|claim|refund|overdue|customer|captured|settled|with)\b", re.IGNORECASE)


@pytest.mark.parametrize(
    ("merchant_id", "order_id"),
    [("MCH-018", "ORD-00047"), ("MCH-011", "ORD-00373"), ("MCH-034", "ORD-01801")],
)
def test_offline_vietnamese_text_has_no_english_or_internal_codes(engine, merchant_id, order_id):
    finding = _finding(engine, merchant_id, order_id)
    for text in (llm_service._fallback_explain(finding, "vi"), llm_service._fallback_draft_claim(finding, "vi")):
        assert not ENGLISH.search(text), text
        assert not re.search(r"L2_MAKER|L1_SINGLE|Maker|PII|\d{4}-\d{2}-\d{2}|\d,\d{3}|" + finding["root_cause_code"], text), text


def test_cancelled_order_draft_refunds_what_the_customer_paid(engine):
    draft = llm_service._fallback_draft_claim(_finding(engine, "MCH-034", "ORD-01801"), "vi")
    assert "hoàn khách 1.024.000đ" in draft
    assert "898.048đ" in draft


def test_assistant_has_one_neutral_name(client: TestClient):
    texts = [v for v in vars(prompts).values() if isinstance(v, str)]
    source = Path(llm_service.__file__).read_text(encoding="utf-8")
    assert not any("Ngọc" in t for t in [*texts, source])
    assert "VPBank's merchant ecosystem" not in prompts.SYSTEM_GUARDRAIL_PROMPT
    assert "Trợ lý đối soát" in prompts.SYSTEM_GUARDRAIL_PROMPT

    answer = client.post(
        "/api/merchants/MCH-034/chat", json={"message": "xin chào"}, headers=_auth(client, "MCH-034")
    ).json()["answer"]
    assert "Trợ lý đối soát" in answer
