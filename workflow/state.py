"""
Workflow state and outcome types.

State holds data accumulated across steps and anything the UI needs to render.
Events carry *transitions*; state carries *facts* that persist until the run ends.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Literal


class RetrievalQuality(StrEnum):
    """Post-retrieval assessment used for flow hints and tests."""

    OK = "ok"
    NO_SOURCES = "no_sources"
    LOW_CONFIDENCE = "low_confidence"


class SuggestedFollowup(StrEnum):
    """
    Non-binding hint for what could improve the next turn.

    The MVP does not auto-loop on these; they document routing intent for
    tests and future automation.
    """

    NONE = "none"
    BROADEN_SEARCH = "broaden_search"
    RETRY_WITHOUT_RERANK = "retry_without_rerank"


@dataclass
class ChatWorkflowState:
    """Mutable state shared by steps in one chat turn."""

    message: str
    history: list
    tool_filter: str
    date_from: str
    date_to: str
    use_rerank: bool
    filters: dict[str, Any] | None = None
    answer: str | None = None
    source_nodes: list[Any] = field(default_factory=list)
    error_detail: str | None = None
    retrieval_quality: RetrievalQuality | None = None
    suggested_followup: SuggestedFollowup = SuggestedFollowup.NONE
    route_kind: str | None = None  # "semantic" | "structured" from RouterQueryEngine


OutcomeKind = Literal[
    "empty_input",
    "index_not_ready",
    "success",
    "rag_error",
]


@dataclass
class ChatWorkflowResult:
    """Final snapshot returned to the UI layer."""

    outcome: OutcomeKind
    history: list
    state: ChatWorkflowState
