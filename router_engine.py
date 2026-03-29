"""
LlamaIndex RouterQueryEngine: semantic vector search vs structured JSON retrieval.
"""

from __future__ import annotations

from typing import Any

from llama_index.core.query_engine import RouterQueryEngine
from llama_index.core.selectors.llm_selectors import LLMSingleSelector
from llama_index.core.tools.query_engine import QueryEngineTool
from llama_index.core.tools.types import ToolMetadata
from llama_index.core.settings import Settings

from engine import RAGEngine
from structured_query_engine import StructuredDataQueryEngine

import config

SEMANTIC_DESCRIPTION = """
Use for conceptual questions, explanations, how-to steps, paraphrasing documentation,
and when the user wants a general understanding. Also use when the question is vague
or exploratory. Good for single-topic retrieval where full coverage of every mention
across the corpus is NOT required.
""".strip()

STRUCTURED_DESCRIPTION = """
Use when the user needs an exhaustive list of items of a type — warnings, decisions, rules,
changes, or env_vars — including phrases like "list all warnings", "give me all the rules",
"what are all the decisions", "show me warnings", or "list every …".
Also use when they ask for the latest or most recent guidance on a topic,
when they filter by time (last week, since date, between dates), or when they need
recency ordering. Use for "do not touch", sensitivity flags, environment variable
inventories, and changelog-style "what changed" queries where structured fields matter.
If the user asks to "list" or "give me all" anything, always prefer this tool over semantic search.
""".strip()


def build_router_query_engine(
    engine: RAGEngine,
    filters: dict[str, Any] | None,
    use_rerank: bool,
) -> RouterQueryEngine:
    """Return a RouterQueryEngine with vector RAG + structured data tools."""
    if not engine.is_ready():
        raise RuntimeError("Index not loaded")

    vector_qe = engine._index.as_query_engine(
        similarity_top_k=config.TOP_K,
        filters=RAGEngine._build_metadata_filters(filters),
        node_postprocessors=RAGEngine._build_postprocessors(use_rerank),
    )

    mf: dict[str, Any] = {}
    if filters:
        if filters.get("tool"):
            mf["tool"] = filters["tool"]
        if filters.get("date_from"):
            mf["date_from"] = filters["date_from"]
        if filters.get("date_to"):
            mf["date_to"] = filters["date_to"]

    structured_qe = StructuredDataQueryEngine(metadata_filters=mf or None)

    tools = [
        QueryEngineTool(
            query_engine=vector_qe,
            metadata=ToolMetadata(
                name="semantic_vector_search",
                description=SEMANTIC_DESCRIPTION,
            ),
        ),
        QueryEngineTool(
            query_engine=structured_qe,
            metadata=ToolMetadata(
                name="structured_item_query",
                description=STRUCTURED_DESCRIPTION,
            ),
        ),
    ]

    return RouterQueryEngine.from_defaults(
        query_engine_tools=tools,
        llm=Settings.llm,
        selector=LLMSingleSelector.from_defaults(llm=Settings.llm),
    )
