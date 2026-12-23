"""Sandbox business calendar, cutoff rollover, expected payout date, and grace-period rules (Appendix A)."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

CUTOFF_DATE = date(2026, 12, 2)
SANDBOX_HOLIDAYS = {date(2026, 9, 2)}


def is_business_day(d: date) -> bool:
    """Business days are Monday-Friday excluding sandbox holiday 2026-09-02."""
    return d.weekday() < 5 and d not in SANDBOX_HOLIDAYS


def next_business_day(d: date) -> date:
    """Return the first business day strictly after d."""
    cur = d + timedelta(days=1)
    while not is_business_day(cur):
        cur += timedelta(days=1)
    return cur


def roll_to_business_day(d: date) -> date:
    """Return d if it is a business day, otherwise the next business day."""
    return d if is_business_day(d) else next_business_day(d)


def add_business_days(d: date, n: int) -> date:
    """Add n business days to date d (n >= 0)."""
    cur = d
    remaining = n
    while remaining > 0:
        cur += timedelta(days=1)
        if is_business_day(cur):
            remaining -= 1
    return cur


def count_business_days_between(start_exclusive: date, end_inclusive: date) -> int:
    """Count business days strictly after start_exclusive up to end_inclusive."""
    if end_inclusive <= start_exclusive:
        return 0
    cnt = 0
    cur = start_exclusive + timedelta(days=1)
    while cur <= end_inclusive:
        if is_business_day(cur):
            cnt += 1
        cur += timedelta(days=1)
    return cnt


def explain_payout_date(timestamp_iso: str, cutoff_hour: int, sla_business_days: int) -> dict[str, Any]:
    """Appendix A payout date plus every step that led to it, so a person can check it."""
    dt = datetime.fromisoformat(timestamp_iso)
    d = dt.date()
    if d in SANDBOX_HOLIDAYS:
        shift_reason = "HOLIDAY"
    elif d.weekday() >= 5:
        shift_reason = "WEEKEND"
    elif dt.hour >= cutoff_hour:
        shift_reason = "AFTER_CUTOFF"
    else:
        shift_reason = None
    base = next_business_day(d) if shift_reason else d
    payout = add_business_days(base, sla_business_days)
    return {
        "start_at": timestamp_iso,
        "cutoff_hour": cutoff_hour,
        "shift_reason": shift_reason,
        "base_date": base.isoformat(),
        "sla_business_days": sla_business_days,
        "payout_date": payout.isoformat(),
        "grace_business_days": 1,
        "grace_deadline_date": grace_deadline(payout, 1).isoformat(),
    }


def compute_expected_payout_date(timestamp_iso: str, cutoff_hour: int, sla_business_days: int) -> date:
    """Compute Appendix A expected payout date from transaction/order timestamp."""
    return date.fromisoformat(explain_payout_date(timestamp_iso, cutoff_hour, sla_business_days)["payout_date"])


def grace_deadline(expected_date: date, grace_business_days: int = 1) -> date:
    """Expected payout date plus grace business days (default 1 BD)."""
    return add_business_days(expected_date, grace_business_days)


def is_overdue(
    expected_date: date,
    cutoff: date = CUTOFF_DATE,
    grace_business_days: int = 1,
) -> bool:
    """Order is overdue strictly when cut-off date > expected_payout_date + grace."""
    return cutoff > grace_deadline(expected_date, grace_business_days)


def business_days_overdue(
    expected_date: date,
    cutoff: date = CUTOFF_DATE,
    grace_business_days: int = 1,
) -> int:
    """Return number of business days elapsed past grace deadline (0 if not overdue)."""
    deadline = grace_deadline(expected_date, grace_business_days)
    return count_business_days_between(deadline, cutoff)
