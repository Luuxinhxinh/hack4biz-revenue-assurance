"""FastAPI application factory mounting Core Governance and optional AI Advisor routes."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import routes_core
from .db import init_state_db
from .engine.reconciler import ReconciliationEngine


def create_app(
    state_db_path: Path | None = None,
    llm_client: Any | None = None,
    engine: ReconciliationEngine | None = None,
) -> FastAPI:
    """Create configured FastAPI app with isolated state DB and optional injected LLM client."""
    app = FastAPI(title="Revenue Assurance & Governance API", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.state.engine = engine or ReconciliationEngine()
    app.state.state_conn = init_state_db(state_db_path)

    app.include_router(routes_core.router)

    try:
        from .agent.llm_service import AIService
        from .api import routes_ai

        app.state.ai_service = AIService(llm_client=llm_client)
        app.include_router(routes_ai.router)
    except ImportError:
        pass

    return app


app = create_app()
