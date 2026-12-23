"""Shared test setup: results must not depend on the machine's environment."""

from __future__ import annotations

import os

# The app loads backend/.env without overriding variables that already exist, so an
# empty value set before any app import hides the machine's mode: no live AI calls,
# and tests that need a mode or a fake client choose it themselves.
os.environ["LLM_MODE"] = ""
