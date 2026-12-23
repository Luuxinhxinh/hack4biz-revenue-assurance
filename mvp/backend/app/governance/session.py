"""Demo HMAC-signed session tokens bound to a single merchant_id and role (R11).

No password is required for the hackathon demo, but every protected API call must carry
``Authorization: Bearer <token>``. This enforces strict server-side tenant isolation:
- ``owner`` / ``approver``: strictly locked to ``session.merchant_id`` (403 CROSS_MERCHANT_DENIED).
- ``rm`` (the bank's relationship manager): read-only access ONLY to ``financing-readiness`` for
  merchants that have granted PDPL consent.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from dataclasses import dataclass
from typing import Any

from fastapi import Depends, Header, HTTPException

from ..engine.params import get_param
from .approval import write_audit_log

VALID_ROLES = {"owner", "approver", "rm"}
_EPHEMERAL_SECRET = secrets.token_hex(32)


def _get_secret() -> bytes:
    env_secret = os.getenv("SESSION_SECRET", "").strip()
    return (env_secret or _EPHEMERAL_SECRET).encode("utf-8")


@dataclass(frozen=True)
class SessionContext:
    merchant_id: str | None
    role: str
    display_name: str
    exp: int


def create_session_token(
    merchant_id: str | None,
    role: str,
    display_name: str,
) -> dict[str, Any]:
    norm_role = role.strip().lower()
    if norm_role not in VALID_ROLES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid role '{role}'. Allowed: {sorted(VALID_ROLES)}.",
        )
    clean_name = display_name.strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="display_name is required.")
    if norm_role in {"owner", "approver"} and not (merchant_id or "").strip():
        raise HTTPException(
            status_code=400,
            detail="merchant_id is required for owner and approver roles.",
        )

    ttl_hours = int(get_param("session_ttl_hours"))
    exp = int(time.time()) + ttl_hours * 3600
    payload = {
        "merchant_id": (merchant_id or "").strip() or None,
        "role": norm_role,
        "display_name": clean_name,
        "exp": exp,
    }
    raw = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(_get_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return {
        "token": f"{b64}.{sig}",
        "merchant_id": payload["merchant_id"],
        "role": norm_role,
        "display_name": clean_name,
        "expires_at": exp,
    }


def verify_session_token(token: str) -> SessionContext:
    parts = token.split(".")
    if len(parts) != 2:
        raise HTTPException(status_code=401, detail="UNAUTHORIZED: malformed session token.")
    b64, sig = parts
    expected_sig = hmac.new(_get_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig, expected_sig):
        raise HTTPException(status_code=401, detail="UNAUTHORIZED: invalid session signature.")

    padded = b64 + "=" * (-len(b64) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
    except Exception as exc:
        raise HTTPException(status_code=401, detail="UNAUTHORIZED: invalid session payload.") from exc

    exp = int(payload.get("exp") or 0)
    if exp <= int(time.time()):
        raise HTTPException(status_code=401, detail="UNAUTHORIZED: session token expired.")

    role = str(payload.get("role") or "")
    if role not in VALID_ROLES:
        raise HTTPException(status_code=401, detail="UNAUTHORIZED: invalid session role.")

    return SessionContext(
        merchant_id=payload.get("merchant_id"),
        role=role,
        display_name=str(payload.get("display_name") or ""),
        exp=exp,
    )


def current_session(
    authorization: str | None = Header(default=None),
) -> SessionContext:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=401,
            detail="UNAUTHORIZED: missing Authorization Bearer token.",
        )
    token = authorization[7:].strip()
    if not token:
        raise HTTPException(
            status_code=401,
            detail="UNAUTHORIZED: empty Bearer token.",
        )
    return verify_session_token(token)


def enforce_session_merchant(
    session: SessionContext,
    path_merchant_id: str,
    conn: sqlite3.Connection | None = None,
    allow_rm: bool = False,
) -> None:
    if session.role == "rm":
        if not allow_rm:
            if conn is not None:
                write_audit_log(
                    conn,
                    merchant_id=path_merchant_id,
                    order_id=None,
                    event_type="CROSS_MERCHANT_DENIED",
                    actor=session.display_name,
                    details={"reason": "RM_SCOPE_DENIED", "role": "rm"},
                )
            raise HTTPException(
                status_code=403,
                detail="CROSS_MERCHANT_DENIED: RM role can only access financing-readiness with merchant consent.",
            )
        return

    if session.merchant_id != path_merchant_id:
        if conn is not None and session.merchant_id:
            write_audit_log(
                conn,
                merchant_id=session.merchant_id,
                order_id=None,
                event_type="CROSS_MERCHANT_DENIED",
                actor=session.display_name,
                details={
                    "attempted_merchant_id": path_merchant_id,
                    "session_merchant_id": session.merchant_id,
                    "role": session.role,
                },
            )
        raise HTTPException(
            status_code=403,
            detail=(
                f"CROSS_MERCHANT_DENIED: session for '{session.merchant_id}' "
                f"cannot access merchant '{path_merchant_id}'."
            ),
        )
