"""
Pure validation helpers for the RAG chat workflow.

Used by workflow steps and by unit tests to enforce soundness and to decide
routing hints (e.g. broaden search vs retry without rerank).
"""

from __future__ import annotations

from typing import Any

import config

from .state import RetrievalQuality, SuggestedFollowup


def validate_non_empty_message(message: str) -> bool:
    return bool(message and str(message).strip())


def validate_engine_ready(engine: Any) -> bool:
    return bool(getattr(engine, "is_ready", lambda: False)())


def validate_retrieval_has_nodes(nodes: list[Any]) -> bool:
    return bool(nodes)


def max_node_score(nodes: list[Any]) -> float | None:
    scores: list[float] = []
    for n in nodes:
        s = getattr(n, "score", None)
        if s is not None:
            scores.append(float(s))
    if not scores:
        return None
    return max(scores)


def assess_retrieval_quality(
    nodes: list[Any],
    use_rerank: bool,
    min_score: float | None = None,
) -> tuple[RetrievalQuality, SuggestedFollowup]:
    """
    Classify retrieval quality and suggest a follow-up strategy.

    - No nodes → NO_SOURCES + BROADEN_SEARCH (widen filters / query)
    - Scores missing or below threshold → LOW_CONFIDENCE; if rerank was used,
      suggest RETRY_WITHOUT_RERANK, else BROADEN_SEARCH
    """
    threshold = config.MIN_RETRIEVAL_SCORE if min_score is None else min_score

    if not nodes:
        return RetrievalQuality.NO_SOURCES, SuggestedFollowup.BROADEN_SEARCH

    mx = max_node_score(nodes)
    if mx is None:
        return RetrievalQuality.LOW_CONFIDENCE, SuggestedFollowup.BROADEN_SEARCH

    if mx < threshold:
        if use_rerank:
            return RetrievalQuality.LOW_CONFIDENCE, SuggestedFollowup.RETRY_WITHOUT_RERANK
        return RetrievalQuality.LOW_CONFIDENCE, SuggestedFollowup.BROADEN_SEARCH

    return RetrievalQuality.OK, SuggestedFollowup.NONE
