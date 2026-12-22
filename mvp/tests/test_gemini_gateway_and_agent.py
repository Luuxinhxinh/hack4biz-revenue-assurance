"""Live-agent tests with a fake Gemini transport: tool choice, fallback by error type, one verifier retry."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx
import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND_DIR))

from google.genai import errors, types  # noqa: E402

from app.agent import agent_loop, gemini_gateway  # noqa: E402
from app.agent.gemini_gateway import GeminiGateway, GeminiUnavailable, load_gemini_keys, load_model_chain  # noqa: E402
from app.engine.params import get_param  # noqa: E402
from app.engine.reconciler import ReconciliationEngine  # noqa: E402


@pytest.fixture(scope="module")
def engine() -> ReconciliationEngine:
    return ReconciliationEngine()


@pytest.fixture(autouse=True)
def _clean_state(monkeypatch: pytest.MonkeyPatch):
    gemini_gateway.reset_gateway_state()
    monkeypatch.setattr(agent_loop, "load_backend_env", lambda: None)
    yield
    gemini_gateway.reset_gateway_state()


class FakeClock:
    def __init__(self) -> None:
        self.now = 1000.0
        self.slept: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, sec: float) -> None:
        self.slept.append(sec)
        self.now += sec


def _api_error(code: int, message: str = "x", retry: str | None = None, quota_id: str = "PerMinute") -> errors.APIError:
    body: dict[str, Any] = {"error": {"code": code, "message": message, "status": "ERR", "details": []}}
    if retry:
        body["error"]["details"] = [{"quotaId": quota_id}, {"@type": "RetryInfo", "retryDelay": retry}]
    return (errors.ServerError if code >= 500 else errors.ClientError)(code, body)


def _resp(*calls: tuple[str, dict[str, Any]], finish: str = "STOP") -> Any:
    parts = [types.Part(function_call=types.FunctionCall(id=f"c{i}", name=n, args=a)) for i, (n, a) in enumerate(calls)]
    return SimpleNamespace(
        candidates=[SimpleNamespace(finish_reason=types.FinishReason[finish], content=types.Content(role="model", parts=parts))]
    )


class Transport:
    """Plays back one scripted reply per request and records (key, model, contents, config)."""

    def __init__(self, replies: list[Any]):
        self.replies = list(replies)
        self.log: list[SimpleNamespace] = []

    def factory(self, key: str):
        def call(model: str, contents: Any, config: Any) -> Any:
            shown = list(contents) if isinstance(contents, list) else contents
            self.log.append(SimpleNamespace(key=key, model=model, contents=shown, config=config))
            reply = self.replies.pop(0)
            if isinstance(reply, Exception):
                raise reply
            return reply

        return call

    @property
    def route(self) -> list[tuple[str, str]]:
        return [(c.key, c.model) for c in self.log]


def _gateway(replies: list[Any], keys=("k1", "k2"), models=("m1", "m2"), budget: float = 45):
    clock, transport = FakeClock(), Transport(replies)
    gw = GeminiGateway(list(keys), list(models), budget, transport.factory, clock, clock.sleep)
    return gw, transport, clock


OK = _resp(("get_order", {}))


# --- configuration ---------------------------------------------------------


def test_keys_are_ordered_deduplicated_and_skip_placeholder(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "your_gemini_api_key_here")
    monkeypatch.setenv("GEMINI_API_KEYS", " a, b ,a,,")
    assert load_gemini_keys() == ["a", "b"]
    monkeypatch.setenv("GEMINI_API_KEY", "b")
    assert load_gemini_keys() == ["b", "a"]
    monkeypatch.setenv("GEMINI_MODEL", "m1")
    monkeypatch.setenv("GEMINI_FALLBACK_MODELS", "m2,m1")
    assert load_model_chain() == ["m1", "m2"]


# --- fallback table --------------------------------------------------------


def test_each_call_takes_the_next_key():
    gw, tr, _ = _gateway([OK] * 5, keys=("k1", "k2", "k3"))
    for _i in range(5):
        gw.generate("x")
    assert [k for k, _ in tr.route] == ["k1", "k2", "k3", "k1", "k2"]
    assert gw.usage()["key_order"] == [1, 2, 3, 1, 2]
    assert gw.events == []  # normal rotation is not an incident


def test_rotation_continues_across_requests():
    """Agent, chat and drafts each create their own gateway but share one turn order."""
    used = []
    for _i in range(4):
        gw, tr, _ = _gateway([OK], keys=("k1", "k2", "k3"))
        gw.generate("x")
        used += [k for k, _ in tr.route]
    assert used == ["k1", "k2", "k3", "k1"]


def test_parallel_requests_spread_evenly_over_the_keys():
    from collections import Counter
    from concurrent.futures import ThreadPoolExecutor

    keys = ("k1", "k2", "k3")

    def one(_i):
        gw, tr, _ = _gateway([OK], keys=keys)
        gw.generate("x")
        return tr.route[0][0]

    with ThreadPoolExecutor(8) as pool:
        assert Counter(pool.map(one, range(60))) == {k: 20 for k in keys}


def test_rotation_skips_a_cooling_key_and_takes_it_back_later():
    gw, tr, clock = _gateway([OK, _api_error(429, retry="20s"), OK, OK, OK, OK, OK], keys=("k1", "k2", "k3"), budget=999)
    for _i in range(4):
        gw.generate("x")
    assert [k for k, _ in tr.route] == ["k1", "k2", "k3", "k1", "k3"]
    clock.now += 22
    gw.generate("x")
    gw.generate("x")
    assert [k for k, _ in tr.route][-2:] == ["k1", "k2"]


def test_429_switches_key_and_next_gateway_skips_cooling_key_until_google_delay_passes():
    gw, tr, clock = _gateway([_api_error(429, retry="20s"), OK, OK])
    gw.generate("x")
    gw.generate("x")
    assert tr.route == [("k1", "m1"), ("k2", "m1"), ("k2", "m1")]

    tr2 = Transport([OK, OK])
    GeminiGateway(["k1", "k2"], ["m1"], 45, tr2.factory, clock, clock.sleep).generate("x")
    clock.now += 22
    GeminiGateway(["k1", "k2"], ["m1"], 45, tr2.factory, clock, clock.sleep).generate("x")
    assert tr2.route == [("k2", "m1"), ("k1", "m1")]


def test_429_daily_quota_cools_down_for_long():
    gw, _, clock = _gateway([_api_error(429, retry="5s", quota_id="GenerateRequestsPerDay"), OK])
    gw.generate("x")
    clock.now += 600
    assert not gw._usable("k1", "m1")


def test_429_on_every_key_tries_backup_model_then_gives_reason():
    limit = _api_error(429, retry="30s")
    gw, tr, _ = _gateway([limit, limit, OK])
    gw.generate("x")
    assert tr.route == [("k1", "m1"), ("k2", "m1"), ("k2", "m2")]

    gemini_gateway.reset_gateway_state()
    gw, tr, _ = _gateway([limit, limit], models=("m1",))
    with pytest.raises(GeminiUnavailable) as exc:
        gw.generate("x")
    assert exc.value.reason == "RATE_LIMITED"


@pytest.mark.parametrize("err", [_api_error(401), _api_error(403), _api_error(400, "API key not valid")])
def test_invalid_key_is_dropped_for_good_and_never_logged(err):
    gw, tr, clock = _gateway([err, OK], keys=("SECRET-1", "SECRET-2"))
    gw.generate("x")
    clock.now += 99999
    assert not gw._usable("SECRET-1", "m1")
    assert "SECRET" not in json.dumps(gw.usage())


@pytest.mark.parametrize("err", [_api_error(503), httpx.ReadTimeout("slow"), httpx.ConnectError("down")])
def test_server_trouble_waits_retries_once_then_changes_model(err):
    gw, tr, clock = _gateway([err, err, OK])
    gw.generate("x")
    assert tr.route == [("k1", "m1"), ("k1", "m1"), ("k1", "m2")]
    assert clock.slept == [1.5]


def test_truncated_answer_gets_more_tokens_on_same_key():
    gw, tr, _ = _gateway([_resp(finish="MAX_TOKENS"), OK])
    gw.generate("x")
    first, second = (c.config.max_output_tokens for c in tr.log)
    assert second == first * 2
    assert tr.route == [("k1", "m1")] * 2


def test_time_budget_stops_the_run_and_every_request_has_a_timeout():
    gw, tr, clock = _gateway([OK], budget=45)
    gw.generate("x")
    assert tr.log[0].config.http_options.timeout == get_param("agent_llm_timeout_sec") * 1000
    clock.now += 46
    with pytest.raises(GeminiUnavailable) as exc:
        gw.generate("x")
    assert exc.value.reason == "TIME_BUDGET"


# --- the agent itself ------------------------------------------------------


def _investigate(engine, monkeypatch, replies, merchant="MCH-034", order="ORD-01801", keys="k1,k2"):
    transport = Transport(replies)
    monkeypatch.setenv("LLM_MODE", "live")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GEMINI_API_KEYS", keys)
    monkeypatch.setenv("GEMINI_FALLBACK_MODELS", "")
    monkeypatch.setenv("GEMINI_MODEL", "m1")
    monkeypatch.setattr(
        agent_loop,
        "GeminiGateway",
        lambda k, m: GeminiGateway(k, m, 45, transport.factory, FakeClock(), lambda _s: None),
    )
    finding = engine.get_order_finding(merchant, order)
    return agent_loop.investigate_order(engine, None, merchant, order, finding), transport


def _conclusion(**over: Any) -> tuple[str, dict[str, Any]]:
    args = {
        "status": "concluded",
        "root_cause_code": "CANCEL_NOT_REFUNDED",
        "exposure_vnd": -898048,
        "hypotheses": [],
        "evidence": ["PAY-001799", "STL-01460"],
        "explanation_vi": "Đơn đã huỷ, shop còn giữ 898.048đ của khách.",
        "proposed_actions": [],
        "owner_role": "merchant_finance",
    }
    return "submit_conclusion", {**args, **over}


O = {"order_id": "ORD-01801"}
LOOKUPS = _resp(("find_payments", O), ("find_payout_lines", O))


def test_gemini_picks_its_own_tools_and_never_sees_the_engine_answer(engine, monkeypatch):
    res, tr = _investigate(engine, monkeypatch, [_resp(("get_order", O)), LOOKUPS, _resp(_conclusion())])
    assert res["mode"] == "live" and res["model"] == "m1" and res["fallback_reason"] is None
    assert [t["tool"] for t in res["trace"]] == ["get_order", "find_payments", "find_payout_lines"]
    assert res["verifier"]["passed"] and res["llm_usage"]["requests"] == 3

    first = str(tr.log[0].contents)
    assert "CANCEL_NOT_REFUNDED" not in first and "898" not in first
    everything = " ".join(str(c.contents) for c in tr.log)
    finding = engine.get_order_finding("MCH-034", "ORD-01801")
    assert finding["reason_detail"] not in everything and "root_cause_code" not in everything
    # Both parallel calls are answered in one turn.
    assert len(tr.log[2].contents[-1].parts) == 2


def test_verifier_rejection_retries_once_with_reason_but_without_the_answer(engine, monkeypatch):
    wrong = _conclusion(exposure_vnd=1024000, root_cause_code="REFUND_NOT_SYNCED")
    res, tr = _investigate(engine, monkeypatch, [LOOKUPS, _resp(wrong), _resp(("find_refunds", O)), _resp(_conclusion())])
    assert res["verifier"]["passed"] and res["verifier"]["retries"] == 1
    assert [t["tool"] for t in res["trace"]][-1] == "find_refunds"
    feedback = str(tr.log[2].contents[-1].parts[0].function_response.response)
    assert "root_cause_code" in feedback and "exposure_vnd" in feedback
    assert "CANCEL_NOT_REFUNDED" not in feedback and "898048" not in feedback
    assert tr.route == [("k1", "m1"), ("k2", "m1")] * 2


def test_second_rejection_goes_to_a_human(engine, monkeypatch):
    wrong = _resp(_conclusion(exposure_vnd=1024000))
    res, _ = _investigate(engine, monkeypatch, [LOOKUPS, wrong, wrong])
    assert res["status"] == "needs_human" and res["mode"] == "live"
    assert res["verifier"]["failed_rules"] == ["EXPOSURE_MISMATCH"]


def test_tool_limit_still_leaves_one_turn_to_conclude(engine, monkeypatch):
    twelve = _resp(*[("get_order", O)] * 8, *[("find_payout_lines", O)] * 4)
    res, tr = _investigate(engine, monkeypatch, [twelve, _resp(_conclusion(evidence=["STL-01460"]))])
    assert len(res["trace"]) == 10 and res["verifier"]["passed"]
    assert len(tr.log[1].contents[-1].parts) == 12
    allowed = tr.log[1].config.tool_config.function_calling_config.allowed_function_names
    assert allowed == ["submit_conclusion"]


def test_foreign_order_and_bad_arguments_are_refused_not_crashed(engine, monkeypatch):
    calls = _resp(("get_order", {"order_id": "ORD-00373"}), ("get_order", {"id": 1}), ("find_payout_lines", O))
    res, _ = _investigate(engine, monkeypatch, [calls, _resp(_conclusion(evidence=["STL-01460"]))])
    digests = [t["result_digest"] for t in res["trace"]]
    assert "NOT_FOUND" in digests[0] and "BAD_ARGUMENTS" in digests[1]


@pytest.mark.parametrize(("keys", "replies", "reason"), [
    ("", [], "NO_API_KEY"),
    ("k1", [_api_error(401)], "INVALID_KEY"),
    ("k1", [LOOKUPS, _api_error(429, retry="30s")], "RATE_LIMITED"),
])
def test_scripted_fallback_always_states_why(engine, monkeypatch, keys, replies, reason):
    res, _ = _investigate(engine, monkeypatch, replies, keys=keys)
    assert res["mode"] == "scripted" and res["fallback_reason"] == reason
    assert res["verifier"]["passed"]


def test_tools_expose_cancel_time_and_payout_bank_line_without_account_data(engine):
    tools = agent_loop.build_scoped_toolset(engine, None, "MCH-034")
    assert tools["get_order"]("ORD-01801")["cancelled_time"].startswith("2026-11-07")
    lines = tools["find_bank_lines"]("ORD-01801")["bank_lines"]
    assert [ln["statement_line_id"] for ln in lines] == ["BNK-001712"]
    assert not {"account_no", "counterparty", "balance_after_vnd"} & set(lines[0])


def test_default_limits_survive_a_slow_day_and_a_hanging_request():
    budget, one_call = float(get_param("agent_total_budget_sec")), float(get_param("agent_llm_timeout_sec"))
    # Measured on 22/12/2026: up to 5 calls per investigation, about 10 s each when Gemini is slow.
    assert budget > 5 * 10
    # Two hanging requests must still leave time for one call to the backup model.
    assert budget - 2 * one_call > 10
