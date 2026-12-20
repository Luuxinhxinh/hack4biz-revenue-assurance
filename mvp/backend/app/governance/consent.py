"""Merchant PDPL consent management and financing-readiness gate."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from fastapi import HTTPException

from .approval import write_audit_log


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def grant_consent(
    conn: sqlite3.Connection,
    merchant_id: str,
    scope: str,
    purpose: str,
    granted_by: str,
) -> dict[str, Any]:
    """Record a timestamped GRANTED merchant consent and append an audit log entry."""
    actor = granted_by.strip()
    if not actor:
        raise HTTPException(status_code=400, detail="granted_by is required")

    consent_id = f"CNS-{uuid4().hex[:12].upper()}"
    granted_at = _utc_now_iso()
    clean_scope = scope.strip() or "financing_readiness"
    clean_purpose = purpose.strip() or "Share aggregated verified revenue metrics for financing review"

    conn.execute(
        """
        INSERT INTO merchant_consents (consent_id, merchant_id, scope, purpose, granted_by, granted_at, status)
        VALUES (?, ?, ?, ?, ?, ?, 'GRANTED')
        """,
        (consent_id, merchant_id, clean_scope, clean_purpose, actor, granted_at),
    )
    conn.commit()

    write_audit_log(
        conn,
        merchant_id=merchant_id,
        order_id=None,
        event_type="CONSENT_GRANTED",
        actor=actor,
        details={
            "consent_id": consent_id,
            "scope": clean_scope,
            "purpose": clean_purpose,
            "status": "GRANTED",
        },
    )

    return {
        "consent_id": consent_id,
        "merchant_id": merchant_id,
        "scope": clean_scope,
        "purpose": clean_purpose,
        "granted_by": actor,
        "granted_at": granted_at,
        "status": "GRANTED",
    }


def get_latest_consent(
    conn: sqlite3.Connection,
    merchant_id: str,
    scope: str = "financing_readiness",
) -> dict[str, Any] | None:
    """Return the latest GRANTED consent record for merchant_id and scope, or None."""
    row = conn.execute(
        """
        SELECT consent_id, merchant_id, scope, purpose, granted_by, granted_at, status
        FROM merchant_consents
        WHERE merchant_id = ? AND scope = ? AND status = 'GRANTED'
        ORDER BY granted_at DESC, rowid DESC
        LIMIT 1
        """,
        (merchant_id, scope),
    ).fetchone()
    return dict(row) if row is not None else None


def require_financing_consent(conn: sqlite3.Connection, merchant_id: str) -> dict[str, Any]:
    """Raise HTTP 403 if the merchant has not granted active financing consent."""
    row = conn.execute(
        """
        SELECT consent_id, merchant_id, scope, purpose, granted_by, granted_at, status
        FROM merchant_consents
        WHERE merchant_id = ? AND status = 'GRANTED'
        ORDER BY granted_at DESC, rowid DESC
        LIMIT 1
        """,
        (merchant_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=403,
            detail="Consent Required: merchant must grant explicit PDPL consent before accessing financing-readiness data.",
        )
    return dict(row)
