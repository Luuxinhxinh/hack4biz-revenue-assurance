"""Dual SQLite data access layer (read-only sandbox DB + read-write app state DB)."""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_DATASET_DB = REPO_ROOT / "dataset" / "data" / "revenue_assurance.sqlite"
DEFAULT_STATE_DB = REPO_ROOT / "mvp" / "backend" / "storage" / "app_state.sqlite"

INT_COLUMNS: dict[str, set[str]] = {
    "merchants": {"vat_registered"},
    "sales_orders": {
        "oms_paid_amount_vnd", "gmv_vnd", "discount_merchant_vnd",
        "discount_platform_vnd", "shipping_customer_vnd", "shipping_merchant_vnd",
        "seller_basis_vnd", "customer_payable_vnd", "vat_rate_bps",
        "vat_base_vnd", "vat_amount_vnd",
    },
    "order_lines": {"qty", "unit_price_vnd", "line_amount_vnd"},
    "payments": {"amount_vnd", "fee_vnd", "net_vnd"},
    "refunds": {"amount_vnd"},
    "cod_shipments": {"cod_amount_vnd", "carrier_fee_vnd"},
    "settlements": {"gross_credit_vnd", "gross_debit_vnd", "net_vnd"},
    "settlement_lines": {"amount_vnd"},
    "bank_statement": {"amount_vnd", "balance_after_vnd"},
    "bank_accounts": {"opening_balance_vnd"},
    "gl_journal": {"line_no", "debit_vnd", "credit_vnd"},
    "ar_subledger": {
        "invoice_ar_vnd", "vat_amount_vnd", "revenue_511_vnd", "fee_booked_vnd",
        "commission_booked_vnd", "withholding_booked_vnd", "shipping_expense_booked_vnd",
        "bank_booked_vnd", "cash_booked_vnd", "open_ar_vnd", "liability_3387_vnd",
    },
    "cash_drawer_daily": {"expected_cash_vnd", "counted_cash_vnd", "variance_vnd"},
    "ops_tickets": {"amount_claimed_vnd"},
    "merchant_provider_contracts": {
        "percent_bps", "fixed_fee_vnd", "commission_bps", "payment_fee_bps",
        "withholding_bps", "sla_business_days", "cutoff_hour",
    },
    "sla_policies": {"sla_business_days", "cutoff_hour_local", "grace_business_days"},
    "root_causes": {"is_exception"},
}

ALL_TABLES = [
    "merchants", "sales_orders", "order_lines", "payments", "refunds",
    "cod_shipments", "settlements", "settlement_lines", "bank_statement",
    "bank_accounts", "gl_journal", "ar_subledger", "cash_drawer_daily",
    "ops_tickets", "merchant_provider_contracts", "sla_policies",
    "chart_of_accounts", "root_causes",
]


def to_int(val: Any, default: int = 0) -> int:
    if val is None or val == "":
        return default
    return int(val)


def get_dataset_db_path() -> Path:
    env_p = os.getenv("DATASET_DB_PATH")
    if env_p:
        p = Path(env_p)
        return p if p.is_absolute() else (REPO_ROOT / "mvp" / "backend" / p).resolve()
    return DEFAULT_DATASET_DB


def get_state_db_path() -> Path:
    env_p = os.getenv("APP_STATE_DB_PATH")
    if env_p:
        p = Path(env_p)
        return p if p.is_absolute() else (REPO_ROOT / "mvp" / "backend" / p).resolve()
    return DEFAULT_STATE_DB


def open_dataset_ro(db_path: Path | None = None) -> sqlite3.Connection:
    path = (db_path or get_dataset_db_path()).resolve()
    uri = f"file:{path.as_posix()}?mode=ro"
    con = sqlite3.connect(uri, uri=True, check_same_thread=False)
    con.row_factory = sqlite3.Row
    return con


def init_state_db(db_path: Path | None = None) -> sqlite3.Connection:
    path = (db_path or get_state_db_path()).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path), check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.executescript("""
        CREATE TABLE IF NOT EXISTS approval_proposals (
            proposal_id TEXT PRIMARY KEY,
            merchant_id TEXT NOT NULL,
            order_id TEXT NOT NULL,
            root_cause_code TEXT NOT NULL,
            action_type TEXT NOT NULL,
            action_amount_vnd INTEGER NOT NULL,
            modifies_books INTEGER NOT NULL DEFAULT 0,
            requires_dual_approval INTEGER NOT NULL DEFAULT 0,
            accountable_owner TEXT NOT NULL,
            summary TEXT NOT NULL,
            evidence_pack_json TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'PENDING_L1',
            maker_name TEXT,
            maker_note TEXT,
            maker_at TEXT,
            checker_name TEXT,
            checker_note TEXT,
            checker_at TEXT,
            created_at TEXT NOT NULL,
            requested_by TEXT,
            rejected_by TEXT,
            reject_reason TEXT,
            rejected_at TEXT
        );

        CREATE TABLE IF NOT EXISTS merchant_consents (
            consent_id TEXT PRIMARY KEY,
            merchant_id TEXT NOT NULL,
            scope TEXT NOT NULL,
            purpose TEXT NOT NULL,
            granted_by TEXT NOT NULL,
            granted_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'GRANTED'
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            audit_id TEXT PRIMARY KEY,
            merchant_id TEXT NOT NULL,
            order_id TEXT,
            event_type TEXT NOT NULL,
            actor TEXT NOT NULL,
            details_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS agent_drafts (
            draft_id TEXT PRIMARY KEY,
            merchant_id TEXT NOT NULL,
            order_id TEXT NOT NULL,
            items_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS recheck_schedules (
            schedule_id TEXT PRIMARY KEY,
            merchant_id TEXT NOT NULL,
            order_id TEXT NOT NULL,
            recheck_date TEXT NOT NULL,
            note TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL
        );
    """)
    # Databases saved before these columns existed keep working.
    existing = {r["name"] for r in con.execute("PRAGMA table_info(approval_proposals)")}
    for column in ("requested_by", "rejected_by", "reject_reason", "rejected_at"):
        if column not in existing:
            con.execute(f"ALTER TABLE approval_proposals ADD COLUMN {column} TEXT")
    con.commit()
    return con


def load_dataset_tables(db_path: Path | None = None) -> dict[str, list[dict[str, Any]]]:
    """Load all 18 sandbox tables read-only with deterministic type normalization."""
    con = open_dataset_ro(db_path)
    try:
        tables: dict[str, list[dict[str, Any]]] = {}
        for tbl in ALL_TABLES:
            int_cols = INT_COLUMNS.get(tbl, set())
            rows = con.execute(f"SELECT * FROM {tbl}").fetchall()
            parsed: list[dict[str, Any]] = []
            for r in rows:
                d = dict(r)
                for col in int_cols:
                    d[col] = to_int(d.get(col), 0)
                if "channel_order_ref" in d and isinstance(d["channel_order_ref"], str):
                    d["channel_order_ref_raw"] = d["channel_order_ref"]
                    d["channel_order_ref"] = d["channel_order_ref"].strip()
                if "provider_order_ref" in d and isinstance(d["provider_order_ref"], str):
                    d["provider_order_ref_raw"] = d["provider_order_ref"]
                    d["provider_order_ref"] = d["provider_order_ref"].strip()
                parsed.append(d)
            tables[tbl] = parsed
        return tables
    finally:
        con.close()
