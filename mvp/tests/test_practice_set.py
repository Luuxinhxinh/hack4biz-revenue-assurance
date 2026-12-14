"""Verify 50/50 exact Appendix A accuracy against dataset/practice_set/practice_t2_payouts.csv."""

from __future__ import annotations

import csv
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND_DIR))

from app.engine.reconciler import ReconciliationEngine  # noqa: E402


def test_practice_set_50_of_50():
    practice_csv = REPO_ROOT / "dataset" / "practice_set" / "practice_t2_payouts.csv"
    with open(practice_csv, encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    assert len(rows) == 50
    engine = ReconciliationEngine()
    evaluated = engine.evaluate_practice_set(rows)

    mismatches = []
    for r in evaluated:
        if r["actual_net"] != r["expected_net"] or r["actual_date"] != r["expected_date"]:
            mismatches.append(r)

    if mismatches:
        for m in mismatches:
            print("MISMATCH:", m)
    assert len(mismatches) == 0, f"{len(mismatches)} practice_set mismatches: {mismatches[:5]}"
