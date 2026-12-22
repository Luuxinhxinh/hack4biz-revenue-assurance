"""Proposal-only L1/L2 Maker-Checker approval workflow and append-only audit logging."""

from __future__ import annotations

import json
import sqlite3
import threading
import unicodedata
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from fastapi import HTTPException

from ..agent.verifier import extract_claimed_numbers
from ..engine.labels import proposal_note_vi
from .pii_masker import mask_order_payload

L1_THRESHOLD_VND = 1_000_000
MIN_REVIEW_REASON_CHARS = 10
NON_ACTIONABLE_CODES = {"IN_TRANSIT", "NONE"}

# Reading a proposal's state and changing it must be one step, or two quick clicks both pass.
_DECISION_LOCK = threading.RLock()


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


def latest_agent_review(
    conn: sqlite3.Connection, merchant_id: str, order_id: str, action_amount_vnd: int
) -> dict[str, Any] | None:
    """The newest AI investigation of this order, judged against the engine by the verifier.

    Scripted runs are ignored: they repeat the engine's answer, so they are no second opinion.
    """
    rows = conn.execute(
        """
        SELECT audit_id, details_json, created_at FROM audit_logs
        WHERE merchant_id = ? AND order_id = ? AND event_type = 'AGENT_INVESTIGATION'
        ORDER BY rowid DESC
        """,
        (merchant_id, order_id),
    )
    for row in rows:
        d = json.loads(row["details_json"])
        if d.get("mode") != "live":
            continue
        agreed = d.get("status") == "concluded" and bool(d.get("verifier_passed"))
        texts = [str(a.get("text") or "").strip() for a in d.get("proposed_actions") or []]
        action_text = " ".join(t for t in texts if t)
        amounts = extract_claimed_numbers(action_text)
        # "Refund 898.048" on a 1.024.000 proposal would mislead the approver, so drop such text.
        names_wrong_amount = bool(amounts) and abs(action_amount_vnd) not in amounts
        return {
            "investigation_id": row["audit_id"],
            "investigated_at": row["created_at"],
            "outcome": "AGREED" if agreed else "NEEDS_REVIEW",
            "model": d.get("model"),
            "root_cause_code": d.get("root_cause_code"),
            "exposure_vnd": d.get("exposure_vnd"),
            "failed_rules": d.get("failed_rules") or [],
            # Unverified text and record IDs must not look like evidence.
            "action_text": action_text if agreed and not names_wrong_amount else "",
            "evidence": (d.get("evidence") or []) if agreed else [],
        }
    return None


def _same_person(a: str, b: str) -> bool:
    """Compare names ignoring case, extra spaces and how Vietnamese accents are encoded."""

    def norm(name: str) -> str:
        return " ".join(unicodedata.normalize("NFC", name).casefold().split())

    return norm(a) == norm(b)


def source_record_ids(finding: dict[str, Any]) -> list[str]:
    """Every source record behind a finding, as one flat list for the audit log."""
    ids: list[str] = []
    for value in (finding.get("audit_ids") or {}).values():
        for record_id in value if isinstance(value, list) else [value]:
            if record_id and record_id not in ids:
                ids.append(record_id)
    return ids


def _decision_details(row: sqlite3.Row, review: dict[str, Any] | None, **extra: Any) -> dict[str, Any]:
    """What every proposal event records: the finding, the amount and the records it rests on."""
    return {
        "proposal_id": row["proposal_id"],
        "root_cause_code": row["root_cause_code"],
        "action_type": row["action_type"],
        "action_amount_vnd": int(row["action_amount_vnd"]),
        "modifies_books": bool(row["modifies_books"]),
        "requires_dual_approval": bool(row["requires_dual_approval"]),
        "source_records": source_record_ids(json.loads(row["evidence_pack_json"])),
        "investigation_id": review["investigation_id"] if review else None,
        "agent_review_outcome": review["outcome"] if review else None,
        "execution_mode": "PROPOSAL_ONLY",
        **extra,
    }


def _get_row(conn: sqlite3.Connection, merchant_id: str, proposal_id: str) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM approval_proposals WHERE proposal_id = ? AND merchant_id = ?",
        (proposal_id, merchant_id),
    ).fetchone()
    if row is None:
        raise HTTPException(
            status_code=404,
            detail=f"Approval proposal '{proposal_id}' not found for merchant '{merchant_id}'",
        )
    return row


def _row_to_proposal(row: sqlite3.Row) -> dict[str, Any]:
    evidence_pack = json.loads(row["evidence_pack_json"])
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
        "evidence_pack": evidence_pack,
        "agent_review": evidence_pack.get("agent_review"),
        "status": row["status"],
        "maker_name": row["maker_name"],
        "maker_note": row["maker_note"],
        "maker_at": row["maker_at"],
        "checker_name": row["checker_name"],
        "checker_note": row["checker_note"],
        "checker_at": row["checker_at"],
        "requested_by": row["requested_by"],
        "rejected_by": row["rejected_by"],
        "reject_reason": row["reject_reason"],
        "rejected_at": row["rejected_at"],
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

    merchant_id, order_id = finding["merchant_id"], finding["order_id"]
    action_amount_vnd = int(finding.get("action_amount_vnd", 0))
    modifies_books = bool(finding.get("modifies_books", False))
    requires_dual = abs(action_amount_vnd) > L1_THRESHOLD_VND or modifies_books
    initial_status = "PENDING_L2_MAKER" if requires_dual else "PENDING_L1"
    summary = note.strip() or proposal_note_vi(finding)
    actor = requested_by.strip() or "system"
    proposal_id = f"PRP-{uuid4().hex[:12].upper()}"

    with _DECISION_LOCK:
        live = conn.execute(
            """
            SELECT proposal_id, status FROM approval_proposals
            WHERE merchant_id = ? AND order_id = ? AND status != 'REJECTED'
            """,
            (merchant_id, order_id),
        ).fetchone()
        if live is not None:
            raise HTTPException(
                status_code=409,
                detail=(
                    f"PROPOSAL_EXISTS: order '{order_id}' already has proposal "
                    f"'{live['proposal_id']}' ({live['status']})."
                ),
            )
        review = latest_agent_review(conn, merchant_id, order_id, action_amount_vnd)
        masked_evidence = {**mask_order_payload(finding), "agent_review": review}
        conn.execute(
            """
            INSERT INTO approval_proposals (
                proposal_id, merchant_id, order_id, root_cause_code, action_type,
                action_amount_vnd, modifies_books, requires_dual_approval,
                accountable_owner, summary, evidence_pack_json, status, created_at, requested_by
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                proposal_id,
                merchant_id,
                order_id,
                code,
                _infer_action_type(finding),
                action_amount_vnd,
                1 if modifies_books else 0,
                1 if requires_dual else 0,
                finding.get("default_owner") or "ops",
                summary,
                json.dumps(masked_evidence, ensure_ascii=False),
                initial_status,
                _utc_now_iso(),
                actor,
            ),
        )
        conn.commit()
        row = _get_row(conn, merchant_id, proposal_id)
        write_audit_log(
            conn,
            merchant_id=merchant_id,
            order_id=order_id,
            event_type="PROPOSAL_CREATED",
            actor=actor,
            details=_decision_details(row, review, status=initial_status, note=summary),
        )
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

    with _DECISION_LOCK:
        return _approve_locked(conn, merchant_id, proposal_id, approver, note.strip())


def _approve_locked(
    conn: sqlite3.Connection, merchant_id: str, proposal_id: str, approver: str, note: str
) -> dict[str, Any]:
    row = _get_row(conn, merchant_id, proposal_id)
    status = row["status"]
    now = _utc_now_iso()

    if status in ("APPROVED", "REJECTED"):
        raise HTTPException(status_code=409, detail=f"Proposal '{proposal_id}' is already {status}")

    # Checked again at approval time: the agent may have run after the proposal was created.
    review = latest_agent_review(conn, merchant_id, row["order_id"], row["action_amount_vnd"])
    if review and review["outcome"] == "NEEDS_REVIEW" and len(note) < MIN_REVIEW_REASON_CHARS:
        raise HTTPException(
            status_code=409,
            detail=(
                "AGENT_REVIEW_REASON_REQUIRED: the agent did not confirm the engine's finding. "
                "Check the records and write the reason for approving."
            ),
        )

    if status in ("PENDING_L1", "PENDING_L2_MAKER"):
        new_status = "APPROVED" if status == "PENDING_L1" else "PENDING_L2_CHECKER"
        event_type = "PROPOSAL_APPROVED_L1" if status == "PENDING_L1" else "PROPOSAL_L2_MAKER_APPROVED"
        conn.execute(
            """
            UPDATE approval_proposals SET status = ?, maker_name = ?, maker_note = ?, maker_at = ?
            WHERE proposal_id = ? AND merchant_id = ?
            """,
            (new_status, approver, note, now, proposal_id, merchant_id),
        )
    elif status == "PENDING_L2_CHECKER":
        if _same_person(approver, row["maker_name"] or ""):
            raise HTTPException(
                status_code=403,
                detail="Segregation of duties violation: Checker must be a distinct user from Maker.",
            )
        new_status, event_type = "APPROVED", "PROPOSAL_L2_CHECKER_APPROVED"
        conn.execute(
            """
            UPDATE approval_proposals SET status = ?, checker_name = ?, checker_note = ?, checker_at = ?
            WHERE proposal_id = ? AND merchant_id = ?
            """,
            (new_status, approver, note, now, proposal_id, merchant_id),
        )
    else:
        raise HTTPException(status_code=409, detail=f"Unsupported proposal status '{status}'")
    conn.commit()

    second = status == "PENDING_L2_CHECKER"
    write_audit_log(
        conn,
        merchant_id=merchant_id,
        order_id=row["order_id"],
        event_type=event_type,
        actor=approver,
        details=_decision_details(
            row,
            review,
            previous_status=status,
            new_status=new_status,
            note=note,
            maker_name=row["maker_name"] if second else approver,
            checker_name=approver if second else None,
        ),
    )
    return _row_to_proposal(_get_row(conn, merchant_id, proposal_id))


def reject_proposal(
    conn: sqlite3.Connection,
    merchant_id: str,
    proposal_id: str,
    approver_name: str,
    note: str = "",
) -> dict[str, Any]:
    """Close a pending proposal without approving it. The order can then be proposed again."""
    approver, reason = approver_name.strip(), note.strip()
    if not approver:
        raise HTTPException(status_code=400, detail="approver_name is required")

    with _DECISION_LOCK:
        row = _get_row(conn, merchant_id, proposal_id)
        status = row["status"]
        if status in ("APPROVED", "REJECTED"):
            raise HTTPException(status_code=409, detail=f"Proposal '{proposal_id}' is already {status}")
        if len(reason) < MIN_REVIEW_REASON_CHARS:
            raise HTTPException(
                status_code=400,
                detail="REJECT_REASON_REQUIRED: write why this proposal is rejected (at least 10 characters).",
            )
        conn.execute(
            """
            UPDATE approval_proposals SET status = 'REJECTED', rejected_by = ?, reject_reason = ?, rejected_at = ?
            WHERE proposal_id = ? AND merchant_id = ?
            """,
            (approver, reason, _utc_now_iso(), proposal_id, merchant_id),
        )
        conn.commit()
        write_audit_log(
            conn,
            merchant_id=merchant_id,
            order_id=row["order_id"],
            event_type="PROPOSAL_REJECTED",
            actor=approver,
            details=_decision_details(
                row,
                latest_agent_review(conn, merchant_id, row["order_id"], row["action_amount_vnd"]),
                previous_status=status,
                new_status="REJECTED",
                note=reason,
                maker_name=row["maker_name"],
            ),
        )
        return _row_to_proposal(_get_row(conn, merchant_id, proposal_id))
