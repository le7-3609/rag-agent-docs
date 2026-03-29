"""
LlamaIndex BaseQueryEngine: plan a JSON filter with the LLM, run it on structured JSON, synthesize answer.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from llama_index.core.base.base_query_engine import BaseQueryEngine
from llama_index.core.base.response.schema import Response
from llama_index.core.callbacks.base import CallbackManager
from llama_index.core.schema import QueryBundle, TextNode, NodeWithScore
from llama_index.core.settings import Settings

from structured_data.executor import apply_structured_query, parse_json_from_llm
from structured_data.store import load_bundle

import config

QUERY_SPEC_PROMPT = """You translate a user question into a JSON filter for structured documentation items.

The database has these categories (keys): decisions, rules, warnings, changes, env_vars.

Output a single JSON object with optional keys:
- "item_types": array of category keys to search (omit or null = all categories)
- "tool": string exact tool name (cursor, claude, kiro, …) or omit if not filtering by tool
- "text_contains": substring to match in titles/summaries/messages (optional)
- "tag_any": array of tag substrings for decisions or general text (optional)
- "severity_min": for warnings only — "low", "medium", or "high" (optional)
- "observed_after": ISO-8601 timestamp — include items at or after this time (optional)
- "observed_before": ISO-8601 timestamp — include items at or before this time (optional)
- "sort": "observed_at_desc" (newest first, default), "observed_at_asc", or "none"
- "limit": number (default 80, max 200)

Examples:
- "everything marked sensitive last week" → item_types ["warnings"], text_contains "sensitive", observed_after <start of last week>, sort observed_at_desc
- "latest RTL guidance" → item_types ["rules"], text_contains "RTL", sort observed_at_desc, limit 20
- "list all technical decisions" → item_types ["decisions"], sort observed_at_desc, limit 200

User question:
{query}

Reply with ONLY the JSON object, no markdown fences."""


ANSWER_SYNTH_PROMPT = """You are answering using ONLY the following structured records (JSON).
If the list is empty, say that nothing matched and suggest broadening the question or running semantic search.

Question:
{query}

Records:
{records}

Write a clear, concise answer. Cite item ids when listing multiple entries."""


class StructuredDataQueryEngine(BaseQueryEngine):
    """Retrieval over pre-extracted JSON (decisions, rules, warnings, …)."""

    def __init__(
        self,
        bundle_path: str | None = None,
        metadata_filters: dict[str, Any] | None = None,
        callback_manager: CallbackManager | None = None,
    ) -> None:
        super().__init__(callback_manager=callback_manager or CallbackManager([]))
        self._bundle_path = bundle_path or config.STRUCTURED_DATA_PATH
        self._metadata_filters = metadata_filters or {}

    def _query(self, query_bundle: QueryBundle) -> Response:
        path = Path(self._bundle_path)
        bundle = load_bundle(path)
        items = bundle.get("items") or {}
        total_n = sum(len(items.get(k, []) or []) for k in items)

        if total_n == 0:
            msg = (
                "No structured extractions are loaded yet. "
                "Run **Index files** (which also extracts structured data) after indexing, "
                "or check that `STRUCTURED_DATA_PATH` points to a valid JSON file."
            )
            return Response(response=msg, source_nodes=[], metadata={"route": "structured"})

        llm = Settings.llm
        spec_raw = llm.complete(
            QUERY_SPEC_PROMPT.format(query=query_bundle.query_str)
        ).text
        try:
            spec = parse_json_from_llm(spec_raw)
        except Exception:
            spec = {"text_contains": query_bundle.query_str[:200], "limit": 40}

        # Apply UI-level filters (tool / dates) as defaults if spec omits them
        mf = self._metadata_filters
        if mf.get("tool") and "tool" not in spec:
            spec["tool"] = mf["tool"]
        # Map date range from Pinecone filters to ISO strings for structured store
        if mf.get("date_from") and "observed_after" not in spec:
            spec["observed_after"] = mf["date_from"].strip() + "T00:00:00+00:00"
        if mf.get("date_to") and "observed_before" not in spec:
            spec["observed_before"] = mf["date_to"].strip() + "T23:59:59+00:00"

        matched = apply_structured_query(bundle, spec)
        records_json = json.dumps(matched, ensure_ascii=False, indent=2)
        if len(records_json) > 120_000:
            records_json = records_json[:120_000] + "\n… (truncated)"

        answer = llm.complete(
            ANSWER_SYNTH_PROMPT.format(
                query=query_bundle.query_str,
                records=records_json,
            )
        ).text.strip()

        src_text = f"[structured query] {len(matched)} items\n{records_json[:8000]}"
        node = TextNode(text=src_text, metadata={"source": "structured_extractions"})
        nodes = [NodeWithScore(node=node, score=1.0)]

        return Response(
            response=answer,
            source_nodes=nodes,
            metadata={
                "route": "structured",
                "matched_count": len(matched),
                "spec": spec,
            },
        )

    async def _aquery(self, query_bundle: QueryBundle) -> Response:
        return self._query(query_bundle)
