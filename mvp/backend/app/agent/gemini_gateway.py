"""Single door to the Gemini API: round-robin keys, backup model, timeout, time budget, error-type fallback.

Every call takes the next key in turn, and the turn order is shared by all requests in this process.
Keys that are cooling down (429) or invalid are skipped. A call that fails moves on as before.
Gemini limits apply per project, so spare keys only add quota when they belong to other projects.
Key values are never logged or returned; events refer to keys by position (``key#1``).
"""

from __future__ import annotations

import os
import re
import threading
import time
from pathlib import Path
from typing import Any, Callable

import httpx
from dotenv import load_dotenv

from ..engine.params import get_param
from .prompts import DEFAULT_FALLBACK_MODELS, DEFAULT_GEMINI_MODEL, MODEL_CONFIG

BACKEND_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
_PLACEHOLDER_KEYS = {"", "your_gemini_api_key_here"}

# The API rejects deadlines under 10 s, so a request is never given less than this.
_MIN_REQUEST_TIMEOUT_SEC = 10.0
_DEFAULT_COOLDOWN_SEC = 60.0
_DAILY_COOLDOWN_SEC = 3600.0
_SERVER_RETRY_DELAY_SEC = 1.5
_MAX_OUTPUT_TOKENS_CEILING = 16384


class GeminiUnavailable(RuntimeError):
    """Every key/model/time option is used up. ``reason`` is a stable code shown in the UI."""

    def __init__(self, reason: str, detail: str = ""):
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason


def load_backend_env() -> None:
    if BACKEND_ENV_PATH.exists():
        load_dotenv(dotenv_path=BACKEND_ENV_PATH, override=False)


def _split(raw: str) -> list[str]:
    out: list[str] = []
    for part in raw.split(","):
        clean = part.strip().strip("\"'")
        if clean not in _PLACEHOLDER_KEYS and clean not in out:
            out.append(clean)
    return out


def load_gemini_keys() -> list[str]:
    """Primary key (GEMINI_API_KEY) first, then backups (GEMINI_API_KEYS), de-duplicated."""
    return _split(",".join([os.getenv("GEMINI_API_KEY", ""), os.getenv("GEMINI_API_KEYS", "")]))


def load_model_chain(primary: str | None = None) -> list[str]:
    first = primary or os.getenv("GEMINI_MODEL", "").strip() or DEFAULT_GEMINI_MODEL
    backups = _split(os.getenv("GEMINI_FALLBACK_MODELS", ",".join(DEFAULT_FALLBACK_MODELS)))
    return [first] + [m for m in backups if m != first]


# Cooldowns outlive one request: the next investigation must not hit a key known to be exhausted.
_lock = threading.RLock()
_cooldown_until: dict[tuple[str, str], float] = {}
_dead_keys: set[str] = set()
_next_key_idx = 0  # whose turn it is


def reset_gateway_state() -> None:
    global _next_key_idx
    with _lock:
        _next_key_idx = 0
        _cooldown_until.clear()
        _dead_keys.clear()


def _retry_delay_sec(exc: Any) -> float:
    text = str(getattr(exc, "details", "") or exc)
    if "PerDay" in text:
        return _DAILY_COOLDOWN_SEC
    m = re.search(r"retryDelay['\"]?\s*:\s*['\"]?(\d+(?:\.\d+)?)s", text)
    return float(m.group(1)) + 1.0 if m else _DEFAULT_COOLDOWN_SEC


def classify_error(exc: Exception) -> str:
    code = getattr(exc, "code", None)
    text = str(exc)
    if code == 429:
        return "RATE_LIMITED"
    if code in (401, 403) or (code == 400 and "API key" in text):
        return "INVALID_KEY"
    if code == 504 or "timeout" in type(exc).__name__.lower() or "timed out" in text.lower():
        return "TIMEOUT"
    if isinstance(code, int) and code >= 500:
        return "SERVER_ERROR"
    if isinstance(exc, httpx.TransportError):
        return "NETWORK_ERROR"
    return "REQUEST_REJECTED"


def _finish_reason(resp: Any) -> str:
    cands = getattr(resp, "candidates", None) or []
    if not cands:
        return "NO_CANDIDATE"
    fr = getattr(cands[0], "finish_reason", None)
    return str(getattr(fr, "name", None) or fr or "STOP")


def _default_transport(api_key: str) -> Callable[..., Any]:
    from google import genai

    client = genai.Client(api_key=api_key)

    def call(**kwargs: Any) -> Any:
        # The closure keeps ``client`` alive; the SDK closes its connection once it is collected.
        return client.models.generate_content(**kwargs)

    return call


class GeminiGateway:
    """Create one per user request. Keys rotate on every call; a backup model, once needed, is kept."""

    def __init__(
        self,
        keys: list[str],
        models: list[str],
        budget_sec: float | None = None,
        transport_factory: Callable[[str], Callable[..., Any]] = _default_transport,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self._keys = keys
        self._models = models
        self._factory = transport_factory
        self._transports: dict[str, Callable[..., Any]] = {}
        self._clock = clock
        self._sleep = sleep
        self._deadline = clock() + float(budget_sec or get_param("agent_total_budget_sec"))
        self._request_timeout = float(get_param("agent_llm_timeout_sec"))
        self._key_idx = 0
        self._model_idx = 0
        self._max_tokens = int(MODEL_CONFIG["max_output_tokens"])
        self.requests = 0
        self.events: list[str] = []
        self._key_order: list[int] = []

    @property
    def model(self) -> str:
        return self._models[self._model_idx]

    def usage(self) -> dict[str, Any]:
        return {"requests": self.requests, "model": self.model, "events": list(self.events), "key_order": list(self._key_order)}

    def _remaining(self) -> float:
        return self._deadline - self._clock()

    def _usable(self, key: str, model: str) -> bool:
        with _lock:
            return key not in _dead_keys and _cooldown_until.get((key, model), 0.0) <= self._clock()

    def _select(self, new_call: bool) -> bool:
        """Next key in turn for a new call. Within a call stay on the current key while it is usable.

        If no key is usable for the current model, take the first usable key of a backup model.
        """
        global _next_key_idx
        with _lock:  # choosing a key and passing the turn on must be one step
            n = len(self._keys)
            start = _next_key_idx % n if new_call else self._key_idx
            for m_idx in range(self._model_idx, len(self._models)):
                for k_idx in ((start + i) % n for i in range(n)):
                    if not self._usable(self._keys[k_idx], self._models[m_idx]):
                        continue
                    if m_idx != self._model_idx:
                        self.events.append(f"switch model -> {self._models[m_idx]}")
                    if not new_call and k_idx != self._key_idx:
                        self.events.append(f"switch key#{self._key_idx + 1} -> key#{k_idx + 1}")
                    if new_call or k_idx != self._key_idx:
                        _next_key_idx = (k_idx + 1) % n
                    self._model_idx, self._key_idx = m_idx, k_idx
                    return True
        return False

    def generate(self, contents: Any, **config: Any) -> Any:
        """Call Gemini and return the raw response, or raise ``GeminiUnavailable``."""
        from google.genai import types

        if not self._keys:
            raise GeminiUnavailable("NO_API_KEY")
        last_reason = "RATE_LIMITED"
        server_failures = 0
        bad_answers = 0
        new_call = True
        while True:
            if self._remaining() <= 1.0:
                raise GeminiUnavailable("TIME_BUDGET", last_reason)
            if not self._select(new_call):
                raise GeminiUnavailable(last_reason)
            new_call = False
            key, model = self._keys[self._key_idx], self.model
            if key not in self._transports:
                self._transports[key] = self._factory(key)
            timeout = max(_MIN_REQUEST_TIMEOUT_SEC, min(self._request_timeout, self._remaining()))
            cfg = types.GenerateContentConfig(
                temperature=float(MODEL_CONFIG["temperature"]),
                top_p=float(MODEL_CONFIG["top_p"]),
                max_output_tokens=self._max_tokens,
                http_options=types.HttpOptions(
                    timeout=int(timeout * 1000),
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
                **config,
            )
            self.requests += 1
            self._key_order.append(self._key_idx + 1)
            try:
                resp = self._transports[key](model=model, contents=contents, config=cfg)
            except Exception as exc:  # noqa: BLE001 - every SDK/network error is classified below
                last_reason = classify_error(exc)
                self.events.append(f"{last_reason} ({type(exc).__name__}) key#{self._key_idx + 1} {model}")
                if last_reason == "RATE_LIMITED":
                    with _lock:
                        _cooldown_until[(key, model)] = self._clock() + _retry_delay_sec(exc)
                elif last_reason == "INVALID_KEY":
                    with _lock:
                        _dead_keys.add(key)
                elif last_reason in ("SERVER_ERROR", "TIMEOUT", "NETWORK_ERROR"):
                    server_failures += 1
                    if server_failures == 1:
                        self._sleep(_SERVER_RETRY_DELAY_SEC)
                    elif self._model_idx + 1 < len(self._models):
                        self._model_idx += 1
                        server_failures = 0
                        self.events.append(f"switch model -> {self.model}")
                    else:
                        raise GeminiUnavailable(last_reason) from exc
                else:
                    raise GeminiUnavailable(last_reason, type(exc).__name__) from exc
                continue

            finish = _finish_reason(resp)
            if finish == "STOP":
                return resp
            # Truncated or malformed answers are not a quota problem: same key, more room, one retry.
            last_reason = "TRUNCATED" if finish == "MAX_TOKENS" else "BAD_ANSWER"
            self.events.append(f"{finish} key#{self._key_idx + 1} {model}")
            bad_answers += 1
            if bad_answers > 1:
                raise GeminiUnavailable(last_reason, finish)
            if finish == "MAX_TOKENS":
                self._max_tokens = min(self._max_tokens * 2, _MAX_OUTPUT_TOKENS_CEILING)
