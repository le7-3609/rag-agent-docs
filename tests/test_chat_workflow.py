"""
Soundness and routing tests for the event-driven chat workflow.

These tests use mocks only — no API keys or network.
"""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from workflow import RetrievalQuality, SuggestedFollowup, run_chat_workflow
from workflow.state import ChatWorkflowState
from workflow.steps import step_build_filters, step_validate_input
from workflow.validation import (
    assess_retrieval_quality,
    max_node_score,
    validate_engine_ready,
    validate_non_empty_message,
    validate_retrieval_has_nodes,
)
from workflow.events import EmptyInput, InputAccepted


class _Node:
    def __init__(self, score: float | None) -> None:
        self.score = score


class _EngineOk:
    def is_ready(self) -> bool:
        return True

    def routed_chat(self, message: str, filters, use_rerank: bool, history: list):
        return "answer text", [_Node(0.42)], "semantic"

    def chat(self, message: str, filters, use_rerank: bool):
        return "answer text", [_Node(0.42)]


class _EngineNotReady:
    def is_ready(self) -> bool:
        return False


class _EngineChatError:
    def is_ready(self) -> bool:
        return True

    def routed_chat(self, message: str, filters, use_rerank: bool, history: list):
        raise RuntimeError("boom")

    def chat(self, message: str, filters, use_rerank: bool):
        raise RuntimeError("boom")


def test_validate_non_empty_message_rejects_blank() -> None:
    assert validate_non_empty_message("") is False
    assert validate_non_empty_message("   \t\n") is False


def test_validate_non_empty_message_accepts_text() -> None:
    assert validate_non_empty_message("hello") is True


def test_validate_engine_ready() -> None:
    ok = _EngineOk()
    bad = _EngineNotReady()
    assert validate_engine_ready(ok) is True
    assert validate_engine_ready(bad) is False


def test_validate_retrieval_has_nodes() -> None:
    assert validate_retrieval_has_nodes([]) is False
    assert validate_retrieval_has_nodes([object()]) is True


def test_max_node_score() -> None:
    assert max_node_score([]) is None
    assert max_node_score([_Node(None)]) is None
    m = max_node_score([_Node(0.1), _Node(0.5)])
    assert m is not None and m == pytest.approx(0.5)


def test_assess_retrieval_quality_no_sources() -> None:
    q, sug = assess_retrieval_quality([], use_rerank=True)
    assert q is RetrievalQuality.NO_SOURCES
    assert sug is SuggestedFollowup.BROADEN_SEARCH


def test_assess_retrieval_quality_ok() -> None:
    nodes = [_Node(0.9), _Node(0.8)]
    q, sug = assess_retrieval_quality(nodes, use_rerank=True, min_score=0.15)
    assert q is RetrievalQuality.OK
    assert sug is SuggestedFollowup.NONE


def test_assess_retrieval_quality_low_with_rerank_suggests_retry() -> None:
    nodes = [_Node(0.05)]
    q, sug = assess_retrieval_quality(nodes, use_rerank=True, min_score=0.15)
    assert q is RetrievalQuality.LOW_CONFIDENCE
    assert sug is SuggestedFollowup.RETRY_WITHOUT_RERANK


def test_assess_retrieval_quality_low_without_rerank_suggests_broaden() -> None:
    nodes = [_Node(0.05)]
    q, sug = assess_retrieval_quality(nodes, use_rerank=False, min_score=0.15)
    assert q is RetrievalQuality.LOW_CONFIDENCE
    assert sug is SuggestedFollowup.BROADEN_SEARCH


def test_run_workflow_empty_input() -> None:
    r = run_chat_workflow(
        _EngineOk(),
        "  \n",
        [],
        "All",
        "",
        "",
        True,
    )
    assert r.outcome == "empty_input"
    assert r.history == []


def test_run_workflow_index_not_ready() -> None:
    r = run_chat_workflow(
        _EngineNotReady(),
        "hi",
        [],
        "All",
        "",
        "",
        True,
    )
    assert r.outcome == "index_not_ready"
    assert len(r.history) == 2
    assert "Index not ready" in r.history[1]["content"]


def test_run_workflow_success_sets_retrieval_quality() -> None:
    r = run_chat_workflow(
        _EngineOk(),
        "question",
        [],
        "All",
        "",
        "",
        True,
    )
    assert r.outcome == "success"
    assert r.state.answer == "answer text"
    assert r.state.retrieval_quality is RetrievalQuality.OK


def test_run_workflow_rag_error() -> None:
    r = run_chat_workflow(
        _EngineChatError(),
        "q",
        [],
        "All",
        "",
        "",
        True,
    )
    assert r.outcome == "rag_error"
    assert "Something went wrong" in r.history[1]["content"]


def test_step_validate_input_emits_events() -> None:
    st = ChatWorkflowState(
        message="",
        history=[],
        tool_filter="All",
        date_from="",
        date_to="",
        use_rerank=True,
    )
    assert isinstance(step_validate_input(st), EmptyInput)
    st.message = "x"
    assert isinstance(step_validate_input(st), InputAccepted)


def test_step_build_filters_tool_and_dates() -> None:
    st = ChatWorkflowState(
        message="m",
        history=[],
        tool_filter="cursor",
        date_from=" 2024-01-01 ",
        date_to="",
        use_rerank=True,
    )
    ev = step_build_filters(st)
    assert ev.filters == {"tool": "cursor", "date_from": "2024-01-01"}


def test_mock_engine_chat_called_with_filters() -> None:
    mock = MagicMock()
    mock.is_ready.return_value = True
    mock.routed_chat.return_value = ("ok", [], "semantic")

    run_chat_workflow(
        mock,
        "hello",
        [],
        "claude",
        "",
        "",
        False,
    )
    mock.routed_chat.assert_called_once()
    args, kwargs = mock.routed_chat.call_args
    assert args[0] == "hello"
    assert args[1] == {"tool": "claude"}
    assert args[2] is False
