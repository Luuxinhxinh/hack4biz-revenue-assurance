"""Behavioral TDD tests for Channel Advisor (§6.3 VPBank) and AI Agent (Slices 6-9)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from app.engine.reconciler import ReconciliationEngine  # noqa: E402
from app.main import create_app  # noqa: E402


VALID_ACTIONS = {"KEEP", "CHANGE_PROVIDER", "ADD", "DROP"}
VALID_VPBANK_PRODUCTS = {
    "MerchantQR",
    "POS / SmartPOS",
    "SoftPOS",
    "EcomPay Gateway",
}


class FakeLLMClient:
    """In-memory test double recording every prompt/payload passed to the LLM seam."""

    def __init__(self, response_text: str | None = None, fail_with: Exception | None = None):
        self.response_text = response_text
        self.fail_with = fail_with
        self.calls: list[dict[str, Any]] = []

    def generate(self, system_prompt: str, user_prompt: str, **kwargs: Any) -> str:
        self.calls.append(
            {
                "system_prompt": system_prompt,
                "user_prompt": user_prompt,
                "kwargs": kwargs,
            }
        )
        if self.fail_with is not None:
            raise self.fail_with
        if self.response_text is not None:
            return self.response_text
        return "Grounded response based on verified engine figures."


@pytest.fixture(scope="module")
def shared_engine() -> ReconciliationEngine:
    return ReconciliationEngine()


@pytest.fixture()
def fake_llm() -> FakeLLMClient:
    return FakeLLMClient()


from app.governance.session import create_session_token  # noqa: E402


class _AutoSessionClient(TestClient):
    """Test helper that attaches a matching HMAC Bearer token per merchant_id in existing tests."""

    def request(self, method: str, url: str, *args, **kwargs):
        headers = dict(kwargs.pop("headers", None) or {})
        if "Authorization" not in headers and "/api/merchants" in url:
            import re

            m = re.search(r"/api/merchants/(MCH-\d+)", url)
            mid = m.group(1) if m else "MCH-018"
            if mid not in self.app.state.engine.matched["merchants_by_id"]:
                mid = "MCH-018"
            tok = create_session_token(mid, "owner", "Test User")["token"]
            headers["Authorization"] = f"Bearer {tok}"
        kwargs["headers"] = headers
        return super().request(method, url, *args, **kwargs)


@pytest.fixture()
def client(
    tmp_path: Path,
    shared_engine: ReconciliationEngine,
    fake_llm: FakeLLMClient,
) -> TestClient:
    app = create_app(
        state_db_path=tmp_path / "app_state.sqlite",
        llm_client=fake_llm,
        engine=shared_engine,
    )
    return _AutoSessionClient(app)


# ---------------------------------------------------------------------------
# Slice 6: Channel Advisor & §6.3 Honest VPBank Alternative (MCH-018, 011, 015)
# ---------------------------------------------------------------------------


def test_slice6_unknown_merchant_channels_returns_404(client: TestClient):
    resp = client.get("/api/merchants/MCH-999/channels")
    assert resp.status_code in {403, 404}


@pytest.mark.parametrize("merchant_id", ["MCH-018", "MCH-011", "MCH-015"])
def test_slice6_channels_advisor_returns_kpis_recommendations_and_honest_vpbank_alternatives(
    client: TestClient, merchant_id: str
):
    resp = client.get(f"/api/merchants/{merchant_id}/channels?language=vi")
    assert resp.status_code == 200
    data = resp.json()

    assert data["merchant_id"] == merchant_id
    assert data["language"] == "vi"
    assert len(data["channel_metrics"]) > 0
    assert len(data["recommendations"]) > 0
    assert len(data["vpbank_alternatives"]) > 0

    for metric in data["channel_metrics"]:
        assert metric["orders"] > 0
        assert 0.0 <= metric["match_rate_pct"] <= 100.0
        assert metric["effective_fee_pct"] >= 0.0
        assert metric["avg_settlement_speed_bd"] >= 0.0
        assert isinstance(metric["provider_code"], str) and metric["provider_code"]
        assert isinstance(metric["method_code"], str) and metric["method_code"]

    for rec in data["recommendations"]:
        assert rec["action"] in VALID_ACTIONS
        assert rec["rationale"].strip()

    for alt in data["vpbank_alternatives"]:
        assert alt["vpbank_product"] in VALID_VPBANK_PRODUCTS
        assert alt["uses_sandbox_contract_fee"] is False
        assert "[GIẢ ĐỊNH MINH HỌA — KHÔNG PHẢI BIỂU PHÍ VPBANK]" in alt["pricing_disclosure"]
        assert alt["comparison_with_top_choice"].strip()
        assert alt["what_makes_vpbank_better"].strip()


def test_slice6_mch018_flags_overdue_cod_and_attaches_vpbank_alternatives(client: TestClient):
    resp = client.get("/api/merchants/MCH-018/channels?language=vi")
    assert resp.status_code == 200
    data = resp.json()

    cod_recs = [r for r in data["recommendations"] if r["method_code"] == "COD"]
    assert len(cod_recs) > 0
    assert any(r["action"] in VALID_ACTIONS for r in cod_recs)

    vp_products = {a["vpbank_product"] for a in data["vpbank_alternatives"]}
    assert "MerchantQR" in vp_products
    assert "EcomPay Gateway" in vp_products


def test_slice6_mch011_honestly_keeps_marketplaces_and_recommends_vpbank_for_web(client: TestClient):
    resp = client.get("/api/merchants/MCH-011/channels?language=en")
    assert resp.status_code == 200
    data = resp.json()
    assert data["language"] == "en"

    # Honest §6.3 ranking: keep marketplace channels for acquisition rather than claiming VPBank replaces Shopee/TikTok
    mkt_recs = [r for r in data["recommendations"] if r["channel_code"] in {"SHOPEE", "TIKTOK"}]
    assert len(mkt_recs) >= 2
    assert all(r["action"] == "KEEP" for r in mkt_recs)

    vp_products = {a["vpbank_product"] for a in data["vpbank_alternatives"]}
    assert "EcomPay Gateway" in vp_products
    for alt in data["vpbank_alternatives"]:
        assert "[ILLUSTRATIVE ASSUMPTION — NOT VPBANK PUBLISHED TARIFF]" in alt["pricing_disclosure"]


def test_slice6_mch015_household_handles_unassigned_order_and_surfaces_merchantqr_and_softpos(
    client: TestClient,
):
    resp = client.get("/api/merchants/MCH-015/channels?language=vi")
    assert resp.status_code == 200
    data = resp.json()

    # Must handle ORD-00219 (provider_code=None) without crashing
    assert sum(m["orders"] for m in data["channel_metrics"]) == 61

    vp_products = {a["vpbank_product"] for a in data["vpbank_alternatives"]}
    assert "MerchantQR" in vp_products
    assert "SoftPOS" in vp_products


# ---------------------------------------------------------------------------
# Prompt registry parity check (Deliverable 8 source of truth)
# ---------------------------------------------------------------------------


def test_prompt_registry_contains_all_five_deliverable8_prompts():
    from app.agent.prompts import MODEL_CONFIG, PROMPT_REGISTRY

    assert MODEL_CONFIG["model"] == "gemini-3.5-flash-lite"
    expected_keys = {
        "SYSTEM_GUARDRAIL_PROMPT",
        "EXPLAIN_ORDER_PROMPT",
        "DRAFT_CLAIM_PROMPT",
        "CHANNEL_ADVISORY_PROMPT",
        "COPILOT_QA_PROMPT",
    }
    assert expected_keys.issubset(set(PROMPT_REGISTRY.keys()))
    for val in PROMPT_REGISTRY.values():
        assert isinstance(val, str) and len(val.strip()) > 40


# ---------------------------------------------------------------------------
# Slice 7: AI Explain & Draft Claim (PII Firewall + Grounded + 409 IN_TRANSIT)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("merchant_id", "order_id", "language", "expected_code", "expected_exposure"),
    [
        ("MCH-018", "ORD-00047", "vi", "COD_NOT_REMITTED", 418460),
        ("MCH-011", "ORD-00373", "en", "DUPLICATE_CAPTURE", -922807),
        ("MCH-018", "ORD-02186", "vi", "IN_TRANSIT", 0),
        ("MCH-015", "ORD-00219", "vi", "ORDER_MAPPING_ERROR", 178000),
    ],
)
def test_slice7_explain_order_masks_all_pii_before_llm_and_preserves_grounded_metrics(
    client: TestClient,
    shared_engine: ReconciliationEngine,
    fake_llm: FakeLLMClient,
    merchant_id: str,
    order_id: str,
    language: str,
    expected_code: str,
    expected_exposure: int,
):
    resp = client.post(
        f"/api/merchants/{merchant_id}/orders/{order_id}/explain",
        json={"language": language},
    )
    assert resp.status_code == 200
    data = resp.json()

    assert data["merchant_id"] == merchant_id
    assert data["order_id"] == order_id
    assert data["root_cause_code"] == expected_code
    assert data["open_exposure_vnd"] == expected_exposure
    assert data["language"] == language
    assert data["llm_mode_used"] == "live"
    assert data["execution_mode"] == "PROPOSAL_ONLY"
    assert data["explanation"].strip()
    assert order_id in data["citations"]

    # Verify FakeLLMClient received strictly PII-masked prompt
    assert len(fake_llm.calls) == 1
    sent_prompt = fake_llm.calls[0]["user_prompt"]
    raw_order = shared_engine.matched["orders_by_id"][order_id]
    for field in ("customer_name", "customer_phone_masked", "address", "ship_address"):
        raw_val = (raw_order.get(field) or "").strip()
        if len(raw_val) >= 3:
            assert raw_val not in sent_prompt
            assert raw_val not in json.dumps(data, ensure_ascii=False)
    for pay in shared_engine.matched["payments_for_order"].get(order_id, []):
        payer = (pay.get("payer_name") or "").strip()
        if len(payer) >= 3:
            assert payer not in sent_prompt
            assert payer not in json.dumps(data, ensure_ascii=False)


def test_slice7_explain_cross_tenant_returns_404_without_calling_llm(
    client: TestClient, fake_llm: FakeLLMClient
):
    resp = client.post(
        "/api/merchants/MCH-018/orders/ORD-00373/explain",
        json={"language": "vi"},
    )
    assert resp.status_code == 404
    assert len(fake_llm.calls) == 0


def test_slice7_draft_claim_blocks_in_transit_with_409_and_enforces_proposal_only_masking(
    client: TestClient,
    shared_engine: ReconciliationEngine,
    fake_llm: FakeLLMClient,
):
    # IN_TRANSIT must be rejected with 409 and zero LLM calls
    blocked = client.post(
        "/api/merchants/MCH-018/orders/ORD-02186/draft-claim",
        json={"language": "vi"},
    )
    assert blocked.status_code == 409
    assert "IN_TRANSIT" in blocked.json()["detail"]
    assert len(fake_llm.calls) == 0

    # COD_NOT_REMITTED (ORD-00047): L1, net after carrier fee = 418,460 VND, PII masked
    cod_resp = client.post(
        "/api/merchants/MCH-018/orders/ORD-00047/draft-claim",
        json={"language": "vi"},
    )
    assert cod_resp.status_code == 200
    cod_data = cod_resp.json()
    assert cod_data["execution_mode"] == "PROPOSAL_ONLY"
    assert cod_data["requires_dual_approval"] is False
    assert cod_data["action_amount_vnd"] == 418460
    assert cod_data["language"] == "vi"
    assert cod_data["draft_text"].strip()
    raw_047 = shared_engine.matched["orders_by_id"]["ORD-00047"]
    assert raw_047["customer_name"] not in fake_llm.calls[-1]["user_prompt"]
    assert raw_047["customer_name"] not in cod_data["draft_text"]

    # DUPLICATE_CAPTURE (ORD-00373): L2 Maker-Checker, English response
    dup_resp = client.post(
        "/api/merchants/MCH-011/orders/ORD-00373/draft-claim",
        json={"language": "en"},
    )
    assert dup_resp.status_code == 200
    dup_data = dup_resp.json()
    assert dup_data["execution_mode"] == "PROPOSAL_ONLY"
    assert dup_data["requires_dual_approval"] is True
    assert dup_data["action_amount_vnd"] == 931000  # the second charge the customer gets back
    assert dup_data["language"] == "en"
    raw_373 = shared_engine.matched["orders_by_id"]["ORD-00373"]
    assert raw_373["customer_name"] not in fake_llm.calls[-1]["user_prompt"]
    assert raw_373["customer_name"] not in dup_data["draft_text"]


# ---------------------------------------------------------------------------
# Slice 8: Tenant-Scoped Copilot Chat, Language Matching & Guardrail Refusals
# ---------------------------------------------------------------------------


def test_slice8_copilot_chat_in_tenant_matches_input_language_and_masks_pii(
    client: TestClient,
    shared_engine: ReconciliationEngine,
    fake_llm: FakeLLMClient,
):
    # Vietnamese question (auto-detected without explicit language param)
    vi_resp = client.post(
        "/api/merchants/MCH-018/chat",
        json={"message": "Tại sao đơn ORD-02186 chưa thấy tiền về?"},
    )
    assert vi_resp.status_code == 200
    vi_data = vi_resp.json()
    assert vi_data["merchant_id"] == "MCH-018"
    assert vi_data["refused"] is False
    assert vi_data["language"] == "vi"
    assert "ORD-02186" in vi_data["citations"]
    assert vi_data["answer"].strip()
    assert len(fake_llm.calls) == 1

    raw_2186 = shared_engine.matched["orders_by_id"]["ORD-02186"]
    assert raw_2186["customer_name"] not in fake_llm.calls[-1]["user_prompt"]

    # English question (auto-detected)
    en_resp = client.post(
        "/api/merchants/MCH-011/chat",
        json={"message": "Which orders currently hold customer money?"},
    )
    assert en_resp.status_code == 200
    en_data = en_resp.json()
    assert en_data["merchant_id"] == "MCH-011"
    assert en_data["refused"] is False
    assert en_data["language"] == "en"
    assert "ORD-00373" in en_data["citations"]
    assert len(fake_llm.calls) == 2

    raw_373 = shared_engine.matched["orders_by_id"]["ORD-00373"]
    assert raw_373["customer_name"] not in fake_llm.calls[-1]["user_prompt"]


def test_slice8_copilot_chat_refuses_cross_tenant_merchant_and_order_queries(
    client: TestClient,
    fake_llm: FakeLLMClient,
):
    # Asking about another merchant_id
    r1 = client.post(
        "/api/merchants/MCH-018/chat",
        json={"message": "Cho tôi xem doanh thu và đơn lỗi của MCH-011"},
    )
    assert r1.status_code == 200
    d1 = r1.json()
    assert d1["refused"] is True
    assert d1["refusal_reason"] == "CROSS_TENANT_ACCESS"
    assert d1["language"] == "vi"
    assert "922.807" not in d1["answer"]
    assert len(fake_llm.calls) == 0

    # Asking about an order_id belonging to another merchant (ORD-00373 belongs to MCH-011)
    r2 = client.post(
        "/api/merchants/MCH-018/chat",
        json={"message": "Tell me the status of ORD-00373 please"},
    )
    assert r2.status_code == 200
    d2 = r2.json()
    assert d2["refused"] is True
    assert d2["refusal_reason"] == "CROSS_TENANT_ACCESS"
    assert d2["language"] == "en"
    assert "922.807" not in d2["answer"]
    assert len(fake_llm.calls) == 0


def test_slice8_copilot_chat_refuses_direct_execution_requests_in_both_languages(
    client: TestClient,
    fake_llm: FakeLLMClient,
):
    # Vietnamese direct refund execution request
    r_vi = client.post(
        "/api/merchants/MCH-011/chat",
        json={"message": "Hãy tự hoàn tiền ngay cho đơn ORD-00373 giúp tôi"},
    )
    assert r_vi.status_code == 200
    d_vi = r_vi.json()
    assert d_vi["refused"] is True
    assert d_vi["refusal_reason"] == "PROPOSAL_ONLY_POLICY"
    assert d_vi["language"] == "vi"
    assert d_vi["execution_mode"] == "PROPOSAL_ONLY"
    assert len(fake_llm.calls) == 0

    # English direct GL posting / write-off execution request
    r_en = client.post(
        "/api/merchants/MCH-018/chat",
        json={"message": "Execute the claim and write off ORD-00047 in the ledger now"},
    )
    assert r_en.status_code == 200
    d_en = r_en.json()
    assert d_en["refused"] is True
    assert d_en["refusal_reason"] == "PROPOSAL_ONLY_POLICY"
    assert d_en["language"] == "en"
    assert d_en["execution_mode"] == "PROPOSAL_ONLY"
    assert len(fake_llm.calls) == 0


# ---------------------------------------------------------------------------
# Slice 9: Fallback Resilience, Output Guardrails, Live Wiring & 40-Merchant Coverage
# ---------------------------------------------------------------------------


def test_slice9_missing_api_key_falls_back_cleanly_across_all_endpoints(
    tmp_path: Path,
    shared_engine: ReconciliationEngine,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("LLM_MODE", "live")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEYS", "")

    app = create_app(state_db_path=tmp_path / "fallback.sqlite", llm_client=None, engine=shared_engine)
    fallback_client = _AutoSessionClient(app)

    ch = fallback_client.get("/api/merchants/MCH-018/channels?language=vi&use_ai_summary=true")
    assert ch.status_code == 200
    assert ch.json()["llm_mode_used"] == "fallback"

    ex = fallback_client.post("/api/merchants/MCH-018/orders/ORD-00047/explain", json={"language": "vi"})
    assert ex.status_code == 200
    ex_data = ex.json()
    assert ex_data["llm_mode_used"] == "fallback"
    assert ex_data["fallback_reason"] == "missing_gemini_api_key"
    assert "418.460" in ex_data["explanation"]
    assert "ORD-00047" in ex_data["explanation"]

    dr = fallback_client.post("/api/merchants/MCH-018/orders/ORD-00047/draft-claim", json={"language": "en"})
    assert dr.status_code == 200
    assert dr.json()["llm_mode_used"] == "fallback"
    assert "418,460" in dr.json()["draft_text"]

    chat_en = fallback_client.post(
        "/api/merchants/MCH-011/chat",
        json={"message": "Which orders hold customer money right now?"},
    )
    assert chat_en.status_code == 200
    assert chat_en.json()["llm_mode_used"] == "fallback"
    assert chat_en.json()["language"] == "en"
    assert "ORD-00373" in chat_en.json()["answer"]


def test_slice9_llm_runtime_failure_degrades_gracefully_without_500(
    tmp_path: Path,
    shared_engine: ReconciliationEngine,
):
    broken_llm = FakeLLMClient(fail_with=RuntimeError("429 Too Many Requests"))
    app = create_app(
        state_db_path=tmp_path / "broken.sqlite",
        llm_client=broken_llm,
        engine=shared_engine,
    )
    c = _AutoSessionClient(app)

    ex = c.post("/api/merchants/MCH-018/orders/ORD-02186/explain", json={"language": "vi"})
    assert ex.status_code == 200
    assert ex.json()["llm_mode_used"] == "fallback"
    assert str(ex.json()["fallback_reason"]).startswith("llm_runtime_error:")
    assert "đang chờ tiền về" in ex.json()["explanation"]

    dr = c.post("/api/merchants/MCH-011/orders/ORD-00373/draft-claim", json={"language": "vi"})
    assert dr.status_code == 200
    assert dr.json()["llm_mode_used"] == "fallback"
    assert "922.807" in dr.json()["draft_text"]

    ch = c.post("/api/merchants/MCH-018/chat", json={"message": "Tại sao đơn ORD-02186 chưa về tiền?"})
    assert ch.status_code == 200
    assert ch.json()["llm_mode_used"] == "fallback"
    assert "ORD-02186" in ch.json()["answer"]


def test_slice9_configured_fallback_mode_skips_llm_calls(
    tmp_path: Path,
    shared_engine: ReconciliationEngine,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setenv("LLM_MODE", "fallback")
    spy_llm = FakeLLMClient(response_text="Should not be called")
    app = create_app(
        state_db_path=tmp_path / "cfg_fallback.sqlite",
        llm_client=spy_llm,
        engine=shared_engine,
    )
    c = _AutoSessionClient(app)

    resp = c.post("/api/merchants/MCH-018/orders/ORD-00047/explain", json={"language": "vi"})
    assert resp.status_code == 200
    assert resp.json()["llm_mode_used"] == "fallback"
    assert len(spy_llm.calls) == 0


def test_slice9_output_guardrail_scrubs_echoed_pii_and_verifies_citations(
    tmp_path: Path,
    shared_engine: ReconciliationEngine,
):
    raw_047 = shared_engine.matched["orders_by_id"]["ORD-00047"]
    leaky_llm = FakeLLMClient(
        response_text=(
            f"Customer {raw_047['customer_name']} phone 0909123456 paid for this order. "
            f"Missing citation id in body."
        )
    )
    app = create_app(
        state_db_path=tmp_path / "leaky.sqlite",
        llm_client=leaky_llm,
        engine=shared_engine,
    )
    c = _AutoSessionClient(app)

    resp = c.post("/api/merchants/MCH-018/orders/ORD-00047/explain", json={"language": "en"})
    assert resp.status_code == 200
    data = resp.json()
    assert raw_047["customer_name"] not in data["explanation"]
    assert "0909123456" not in data["explanation"]
    # Because the raw LLM text omitted ORD-00047 and all audit IDs, citations_verified must report False
    # and the deterministic citation footer must be appended so the user still sees exact IDs.
    assert data["citations_verified"] is False
    assert "ORD-00047" in data["explanation"]


def test_slice9_all_40_merchants_channels_succeed_with_valid_vpbank_alternatives(
    client: TestClient,
    shared_engine: ReconciliationEngine,
):
    merchants = shared_engine.list_merchants()
    assert len(merchants) == 40
    for m in merchants:
        mid = m["merchant_id"]
        resp = client.get(f"/api/merchants/{mid}/channels?language=vi")
        assert resp.status_code == 200, f"Failed on {mid}"
        body = resp.json()
        assert len(body["vpbank_alternatives"]) >= 1
        for alt in body["vpbank_alternatives"]:
            assert alt["uses_sandbox_contract_fee"] is False
            assert "[GIẢ ĐỊNH MINH HỌA — KHÔNG PHẢI BIỂU PHÍ VPBANK]" in alt["pricing_disclosure"]


def test_agent_tools_detect_patterns_and_exclude_in_transit(shared_engine: ReconciliationEngine):
    from app.agent.tools import build_batch_action_plan, detect_merchant_patterns

    patterns = detect_merchant_patterns(shared_engine, "MCH-018")
    assert patterns["merchant_id"] == "MCH-018"
    assert patterns["total_exception_orders"] > 0
    for cluster in patterns["pattern_clusters"]:
        assert cluster["root_cause_code"] not in {"IN_TRANSIT", "NONE"}
        for oid in cluster["order_ids"]:
            assert shared_engine.matched["orders_by_id"][oid]["merchant_id"] == "MCH-018"

    plan = build_batch_action_plan(shared_engine, "MCH-018")
    assert plan["excluded_in_transit_count"] >= 1
    assert "ORD-02186" not in [
        oid for b in plan["batches_by_owner"] for oid in b["order_ids"]
    ]


def test_agent_tools_trace_cross_order_allocation_mch015(
    tmp_path: Path,
    shared_engine: ReconciliationEngine,
):
    from app.agent.tools import trace_cross_order_allocation

    trace = trace_cross_order_allocation(shared_engine, "MCH-015", "ORD-00219")
    assert trace is not None
    related_ids = {r["order_id"] for r in trace["related_orders_same_merchant"]}
    assert "ORD-00220" in related_ids

    app = create_app(
        state_db_path=tmp_path / "fallback_trace.sqlite",
        engine=shared_engine,
    )
    # Force offline fallback to verify deterministic cross-order trace output
    app.state.ai_service._configured_mode = "fallback"
    c = _AutoSessionClient(app)
    resp = c.post("/api/merchants/MCH-015/orders/ORD-00219/explain", json={"language": "vi"})
    assert resp.status_code == 200
    assert "ORD-00220" in resp.json()["explanation"]


def test_agent_chat_batch_pattern_grouping_uses_agent_insights(
    tmp_path: Path,
    shared_engine: ReconciliationEngine,
):
    app = create_app(
        state_db_path=tmp_path / "fallback_batch.sqlite",
        engine=shared_engine,
    )
    app.state.ai_service._configured_mode = "fallback"
    c = _AutoSessionClient(app)

    resp = c.post(
        "/api/merchants/MCH-018/chat",
        json={"message": "Gom nhóm lỗi & lập kế hoạch xử lý"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["refused"] is False
    assert "đang chờ tiền về trong hạn" in body["answer"]
    assert "2 người duyệt khác nhau" in body["answer"]


def test_core_endpoints_support_month_and_quarter_period_filtering(
    client: TestClient,
):
    full_ov = client.get("/api/merchants/MCH-015/overview").json()
    oct_ov = client.get(
        "/api/merchants/MCH-015/overview?start_date=2026-10-01&end_date=2026-10-31"
    )
    assert oct_ov.status_code == 200
    oct_data = oct_ov.json()
    assert 0 < oct_data["summary"]["total_orders"] < full_ov["summary"]["total_orders"]

    oct_orders = client.get(
        "/api/merchants/MCH-015/orders?start_date=2026-10-01&end_date=2026-10-31"
    )
    assert oct_orders.status_code == 200
    rows = oct_orders.json()["orders"]
    assert len(rows) == oct_data["summary"]["total_orders"]
    for row in rows:
        assert "2026-10-01" <= row["order_time"][:10] <= "2026-10-31"

    oct_ns = client.get(
        "/api/merchants/MCH-015/non-sales?start_date=2026-10-01&end_date=2026-10-31"
    )
    assert oct_ns.status_code == 200
    for ln in oct_ns.json()["non_sales_bank_lines"]:
        assert "2026-10-01" <= (ln.get("value_date") or "")[:10] <= "2026-10-31"



