"""
Events for the Gradio chat runner (validate → index → filters → RAG).

These are separate from :mod:`events` (retrieval / router types) so ``events.py``
stays a thin RAG architecture layer.
"""

from __future__ import annotations

from typing import Any

from llama_index.core.workflow import Event


class WorkflowEvent(Event):
    """Base type for chat-workflow signals."""

    pass


class EmptyInput(WorkflowEvent):
    """User message is missing or whitespace-only."""

    pass


class InputAccepted(WorkflowEvent):
    """Message is non-empty; continue to index check."""

    pass


class IndexNotReady(WorkflowEvent):
    """Vector index is not loaded."""

    pass


class IndexReady(WorkflowEvent):
    """Index is available; continue to filter build + RAG."""

    pass


class FiltersBuilt(WorkflowEvent):
    """Metadata filters were assembled from UI fields."""

    filters: dict[str, Any] | None = None


class RagSucceeded(WorkflowEvent):
    """LLM returned an answer (sources may still be empty)."""

    answer: str
    source_nodes: list[Any]


class RagFailed(WorkflowEvent):
    """Exception during chat / retrieval."""

    error_message: str
