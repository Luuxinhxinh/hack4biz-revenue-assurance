"""Proposal-only L1/L2 Maker-Checker approval workflow and append-only audit logging."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from fastapi import HTTPException

from .pii_masker import mask_order_payload

L1_THRESHOLD_VND = 1_000_000
NON_ACTIONABLE_CODES = {"IN_TRANSIT", "NONE"}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def write_audit_log(
    conn: sqlite3.Connection,
    merchant_id: str,
    order_id: str | None,
    event_type: str,
    actor: str,
    details: dict[str, Any],
) -> dict[str, Any]:
    """Append an immutable audit log event to app_state.sqlite."""
    audit_id = f"AUD-{uuid4().hex[:12].upper()}"
    created_at = _utc_now_iso()
    details_json = json.dumps(details, ensure_ascii=False)
    conn.execute(
        """
        INSERT INTO audit_logs (audit_id, merchant_id, order_id, event_type, actor, details_json, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (audit_id, merchant_id, order_id, event_type, actor, details_json, created_at),
    )
    conn.commit()
    return {
        "audit_id": audit_id,
        "merchant_id": merchant_id,
        "order_id": order_id,
        "event_type": event_type,
        "actor": actor,
        "details": details,
        "created_at": created_at,
    }


def list_audit_logs(conn: sqlite3.Connection, merchant_id: str) -> list[dict[str, Any]]:
    """Return all append-only audit logs for merchant_id."""
    rows = conn.execute(
        """
        SELECT audit_id, merchant_id, order_id, event_type, actor, details_json, created_at
        FROM audit_logs
        WHERE merchant_id = ?
        ORDER BY rowid ASC
        """,
        (merchant_id,),
    ).fetchall()
    out: list[dict[str, Any]] = []
    for r in rows:
        out.append({
            "audit_id": r["audit_id"],
            "merchant_id": r["merchant_id"],
            "order_id": r["order_id"],
            "event_type": r["event_type"],
            "actor": r["actor"],
            "details": json.loads(r["details_json"]),
            "created_at": r["created_at"],
        })
    return out


def _row_to_proposal(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "proposal_id": row["proposal_id"],
        "merchant_id": row["merchant_id"],
        "order_id": row["order_id"],
        "root_cause_code": row["root_cause_code"],
        "action_type": row["action_type"],
        "action_amount_vnd": int(row["action_amount_vnd"]),
        "modifies_books": bool(row["modifies_books"]),
        "requires_dual_approval": bool(row["requires_dual_approval"]),
        "accountable_owner": row["accountable_owner"],
        "summary": row["summary"],
        "evidence_pack": json.loads(row["evidence_pack_json"]),
        "status": row["status"],
        "maker_name": row["maker_name"],
        "maker_note": row["maker_note"],
        "maker_at": row["maker_at"],
        "checker_name": row["checker_name"],
        "checker_note": row["checker_note"],
        "checker_at": row["checker_at"],
        "created_at": row["created_at"],
        "execution_mode": "PROPOSAL_ONLY",
    }


def _infer_action_type(finding: dict[str, Any]) -> str:
    code = finding["root_cause_code"]
    if finding.get("modifies_books"):
        if code in ("DUPLICATE_CAPTURE", "CANCEL_NOT_REFUNDED"):
            return "REFUND_AND_GL_REVERSAL_PROPOSAL"
        if code == "ORDER_MAPPING_ERROR":
            return "ORDER_MAPPING_CORRECTION_PROPOSAL"
        return "GL_ADJUSTMENT_PROPOSAL"
    return "PROVIDER_CLAIM_PROPOSAL"


def create_proposal(
    conn: sqlite3.Connection,
    finding: dict[str, Any],
    requested_by: str = "system",
    note: str = "",
) -> dict[str, Any]:
    """Create a proposal-only approval record enforcing No Action/Wait and L1/L2 routing."""
    code = finding.get("root_cause_code", "")
    if code in NON_ACTIONABLE_CODES or not finding.get("is_exception", False):
        raise HTTPException(
            status_code=409,
            detail=(
                f"No Action, Wait rule: order '{finding.get('order_id')}' has root_cause_code "
                f"'{code}' and cannot enter approval workflow."
            ),
        )

    action_amount_vnd = int(finding.get("action_amount_vnd", 0))
    modifies_books = bool(finding.get("modifies_books", False))
    requires_dual = abs(action_amount_vnd) > L1_THRESHOLD_VND or modifies_books
    initial_status = "PENDING_L2_MAKER" if requires_dual else "PENDING_L1"

    masked_evidence = mask_order_payload(finding)
    proposal_id = f"PRP-{uuid4().hex[:12].upper()}"
    created_at = _utc_now_iso()
    action_type = _infer_action_type(finding)
    owner = finding.get("default_owner") or "ops"
    summary = note.strip() or finding.get("proposed_action") or finding.get("reason_detail") or code
    actor = requested_by.strip() or "system"

    conn.execute(
        """
        INSERT INTO approval_proposals (
            proposal_id, merchant_id, order_id, root_cause_code, action_type,
            action_amount_vnd, modifies_books, requires_dual_approval,
            accountable_owner, summary, evidence_pack_json, status, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            proposal_id,
            finding["merchant_id"],
            finding["order_id"],
            code,
            action_type,
            action_amount_vnd,
            1 if modifies_books else 0,
            1 if requires_dual else 0,
            owner,
            summary,
            json.dumps(masked_evidence, ensure_ascii=False),
            initial_status,
            created_at,
        ),
    )
    conn.commit()

    write_audit_log(
        conn,
        merchant_id=finding["merchant_id"],
        order_id=finding["order_id"],
        event_type="PROPOSAL_CREATED",
        actor=actor,
        details={
            "proposal_id": proposal_id,
            "root_cause_code": code,
            "action_type": action_type,
            "action_amount_vnd": action_amount_vnd,
            "modifies_books": modifies_books,
            "requires_dual_approval": requires_dual,
            "status": initial_status,
            "execution_mode": "PROPOSAL_ONLY",
        },
    )

    row = conn.execute(
        "SELECT * FROM approval_proposals WHERE proposal_id = ?",
        (proposal_id,),
    ).fetchone()
    return _row_to_proposal(row)


def list_proposals(conn: sqlite3.Connection, merchant_id: str) -> list[dict[str, Any]]:
    """List approval proposals for merchant_id."""
    rows = conn.execute(
        """
        SELECT * FROM approval_proposals
        WHERE merchant_id = ?
        ORDER BY created_at DESC, rowid DESC
        """,
        (merchant_id,),
    ).fetchall()
    return [_row_to_proposal(r) for r in rows]


def approve_proposal(
    conn: sqlite3.Connection,
    merchant_id: str,
    proposal_id: str,
    approver_name: str,
    note: str = "",
) -> dict[str, Any]:
    """Advance L1 or L2 Maker-Checker approval state without executing external side effects."""
    approver = approver_name.strip()
    if not approver:
        raise HTTPException(status_code=400, detail="approver_name is required")

    row = conn.execute(
        "SELECT * FROM approval_proposals WHERE proposal_id = ? AND merchant_id = ?",
        (proposal_id, merchant_id),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=404,
            detail=f"Approval proposal '{proposal_id}' not found for merchant '{merchant_id}'",
        )

    status = row["status"]
    now = _utc_now_iso()

    if status == "APPROVED":
        raise HTTPException(status_code=409, detail=f"Proposal '{proposal_id}' is already APPROVED")

    if status == "PENDING_L1":
        new_status = "APPROVED"
        conn.execute(
            """
            UPDATE approval_proposals
            SET status = ?, maker_name = ?, maker_note = ?, maker_at = ?
            WHERE proposal_id = ? AND merchant_id = ?
            """,
            (new_status, approver, note.strip(), now, proposal_id, merchant_id),
        )
        conn.commit()
        event_type = "PROPOSAL_APPROVED_L1"

    elif status == "PENDING_L2_MAKER":
        new_status = "PENDING_L2_CHECKER"
        conn.execute(
            """
            UPDATE approval_proposals
            SET status = ?, maker_name = ?, maker_note = ?, maker_at = ?
            WHERE proposal_id = ? AND merchant_id = ?
            """,
            (new_status, approver, note.strip(), now, proposal_id, merchant_id),
        )
        conn.commit()
        event_type = "PROPOSAL_L2_MAKER_APPROVED"

    elif status == "PENDING_L2_CHECKER":
        maker = (row["maker_name"] or "").strip()
        if approver.lower() == maker.lower():
            raise HTTPException(
                status_code=403,
                detail="Segregation of duties violation: Checker must be a distinct user from Maker.",
            )
        new_status = "APPROVED"
        conn.execute(
            """
            UPDATE approval_proposals
            SET status = ?, checker_name = ?, checker_note = ?, checker_at = ?
            WHERE proposal_id = ? AND merchant_id = ?
            """,
            (new_status, approver, note.strip(), now, proposal_id, merchant_id),
        )
        conn.commit()
        event_type = "PROPOSAL_L2_CHECKER_APPROVED"

    else:
        raise HTTPException(status_code=409, detail=f"Unsupported proposal status '{status}'")

    write_audit_log(
        conn,
        merchant_id=merchant_id,
        order_id=row["order_id"],
        event_type=event_type,
        actor=approver,
        details={
            "proposal_id": proposal_id,
            "previous_status": status,
            "new_status": new_status,
            "note": note.strip(),
            "maker_name": row["maker_name"] if status == "PENDING_L2_CHECKER" else approver,
            "checker_name": approver if status == "PENDING_L2_CHECKER" else None,
            "execution_mode": "PROPOSAL_ONLY",
        },
    )

    updated = conn.execute(
        "SELECT * FROM approval_proposals WHERE proposal_id = ? AND merchant_id = ?",
        (proposal_id, merchant_id),
    ).fetchone()
    return _row_to_proposal(updated)
