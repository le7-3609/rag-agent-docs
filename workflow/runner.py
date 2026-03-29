"""
Event-driven runner: executes chat workflow steps in order, branching on events.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .events import (
    EmptyInput,
    FiltersBuilt,
    IndexNotReady,
    RagFailed,
    RagSucceeded,
)
from .state import ChatWorkflowResult, ChatWorkflowState
from .steps import (
    step_assess_retrieval,
    step_build_filters,
    step_check_index,
    step_run_rag,
    step_validate_input,
)

if TYPE_CHECKING:
    from engine import RAGEngine


def run_chat_workflow(
    engine: RAGEngine,
    message: str,
    history: list,
    tool_filter: str,
    date_from: str,
    date_to: str,
    use_rerank: bool,
) -> ChatWorkflowResult:
    """
    Run the full chat turn: validate → index → filters → RAG → quality assessment.

    Behaviour matches the pre-workflow handler: same user-visible strings and
    no automatic retry loops (follow-up hints live on state for tests / future use).
    """
    state = ChatWorkflowState(
        message=message,
        history=history,
        tool_filter=tool_filter,
        date_from=date_from,
        date_to=date_to,
        use_rerank=use_rerank,
    )

    ev = step_validate_input(state)
    if isinstance(ev, EmptyInput):
        return ChatWorkflowResult(
            outcome="empty_input",
            history=history,
            state=state,
        )

    ev = step_check_index(engine, state)
    if isinstance(ev, IndexNotReady):
        new_hist = history + [
            {"role": "user", "content": message},
            {
                "role": "assistant",
                "content": (
                    "⚠️ Index not ready. Please go to **📂 Index Files** "
                    "and run indexing first."
                ),
            },
        ]
        return ChatWorkflowResult(
            outcome="index_not_ready",
            history=new_hist,
            state=state,
        )

    ev = step_build_filters(state)
    assert isinstance(ev, FiltersBuilt)

    ev = step_run_rag(engine, state)
    if isinstance(ev, RagFailed):
        new_hist = history + [
            {"role": "user", "content": message},
            {
                "role": "assistant",
                "content": (
                    "❌ **Something went wrong while generating an answer.**\n\n"
                    f"```\n{ev.error_message}\n```"
                ),
            },
        ]
        return ChatWorkflowResult(
            outcome="rag_error",
            history=new_hist,
            state=state,
        )

    assert isinstance(ev, RagSucceeded)
    step_assess_retrieval(state)

    new_hist = history + [
        {"role": "user", "content": message},
        {"role": "assistant", "content": ev.answer},
    ]
    return ChatWorkflowResult(
        outcome="success",
        history=new_hist,
        state=state,
    )
