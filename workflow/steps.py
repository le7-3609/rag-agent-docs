"""
Workflow steps: each has a clear input (state + engine) and output (event).

Steps do not perform routing; they only validate, transform, or execute and emit
an event. The runner decides what happens next based on the event type.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from .events import (
    EmptyInput,
    FiltersBuilt,
    IndexNotReady,
    IndexReady,
    InputAccepted,
    RagFailed,
    RagSucceeded,
    WorkflowEvent,
)
from .state import ChatWorkflowState
from .validation import assess_retrieval_quality, validate_non_empty_message

if TYPE_CHECKING:
    from engine import RAGEngine


def step_validate_input(state: ChatWorkflowState) -> WorkflowEvent:
    if not validate_non_empty_message(state.message):
        return EmptyInput()
    return InputAccepted()


def step_check_index(engine: RAGEngine, _state: ChatWorkflowState) -> WorkflowEvent:
    if not engine.is_ready():
        return IndexNotReady()
    return IndexReady()


def step_build_filters(state: ChatWorkflowState) -> FiltersBuilt:
    filters: dict[str, Any] = {}
    if state.tool_filter and state.tool_filter != "All":
        filters["tool"] = state.tool_filter
    df = state.date_from.strip()
    dt = state.date_to.strip()
    if df:
        filters["date_from"] = df
    if dt:
        filters["date_to"] = dt
    state.filters = filters or None
    return FiltersBuilt(filters=state.filters)


def step_run_rag(engine: RAGEngine, state: ChatWorkflowState) -> WorkflowEvent:
    try:
        answer, source_nodes, route_kind = engine.routed_chat(
            state.message,
            state.filters,
            state.use_rerank,
            state.history,
        )
        state.answer = answer
        state.source_nodes = list(source_nodes)
        state.route_kind = route_kind
        return RagSucceeded(answer=answer, source_nodes=list(source_nodes))
    except Exception as exc:
        err = str(exc)
        if len(err) > 1200:
            err = err[:1200] + "…"
        state.error_detail = err
        return RagFailed(error_message=err)


def step_assess_retrieval(state: ChatWorkflowState) -> None:
    """Update state with quality + follow-up hint; emits no event (terminal prep)."""
    rq, sug = assess_retrieval_quality(state.source_nodes, state.use_rerank)
    state.retrieval_quality = rq
    state.suggested_followup = sug
