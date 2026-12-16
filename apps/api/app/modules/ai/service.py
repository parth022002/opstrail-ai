"""Gated P1 Evidence-Grounded AI Analyst powered by controlled LangGraph and local-only Ollama."""

from __future__ import annotations

from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from app.modules.ai.graph import execute_analyst_graph


def ask_ai_analyst(
    *,
    question: str,
    run_id: str,
    run_result: dict,
    events: pd.DataFrame,
    filters: dict | None = None,
    workspace_id: str = "",
    actor_id: str = "",
    dq_report: dict | None = None,
    thread_id: str | None = None,
    preferred_provider: str | None = None,
    db: Session | None = None,
) -> dict[str, Any]:
    """Run controlled LangGraph AI Analyst workflow returning strictly verified outputs."""
    return execute_analyst_graph(
        question=question,
        run_id=run_id,
        run_result=run_result,
        events=events,
        filters=filters,
        workspace_id=workspace_id,
        actor_id=actor_id,
        dq_report=dq_report,
        thread_id=thread_id,
        preferred_provider=preferred_provider,
        db=db,
    )
