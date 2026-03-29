"""
engine.py ― RAG query / chat engine backed by Pinecone + Cohere.

The RAGEngine class wraps a LlamaIndex VectorStoreIndex and exposes:

  load()         – connect to Pinecone and initialise the index
  is_ready()     – True once the index has been loaded
  query()        – single-turn retrieval-augmented answer
  chat()         – multi-turn conversation (stateful per engine instance)
  reset_chat()   – wipe the in-memory chat history

Architecture notes
------------------
* Cohere embed-v3 uses DIFFERENT embedding spaces for documents vs. queries.
  During querying we always set input_type="search_query"; the indexer uses
  "search_document".  This is crucial for retrieval quality.

* The chat engine is reconstructed whenever the active metadata filters change
  (detected via a filter key string).  This resets LlamaIndex's internal
  conversation memory, which is acceptable UX – the Gradio chatbot preserves
  the *visual* history even after a context reset.

* Cohere reranking is applied as a node post-processor.  It re-scores the
  top-K Pinecone results and keeps only RERANK_TOP_N for the LLM, improving
  answer quality without a full exhaustive search.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from llama_index.core import VectorStoreIndex, Settings
from llama_index.core.base.llms.types import (
    ChatMessage,
    CompletionResponse,
    MessageRole,
)
from llama_index.core.vector_stores import (
    MetadataFilters,
    MetadataFilter,
    FilterOperator,
    FilterCondition,
)
from llama_index.embeddings.cohere import CohereEmbedding
from llama_index.llms.cohere import Cohere as CohereLLM
from llama_index.vector_stores.pinecone import PineconeVectorStore
from pinecone import Pinecone

import config


class CohereChatCompatLLM(CohereLLM):
    """
    Cohere removed the Generate API (Sept 2025). LlamaIndex's Cohere.complete()
    still calls it; several flows (notably condense_plus_context after the first
    user turn) rely on complete() for question condensing. Route completion text
    through the Chat API instead.
    """

    def complete(
        self, prompt: str, formatted: bool = False, **kwargs: Any
    ) -> CompletionResponse:
        messages = [ChatMessage(role=MessageRole.USER, content=prompt)]
        cr = self.chat(messages, **kwargs)
        return CompletionResponse(
            text=cr.message.content or "",
            raw=cr.raw,
        )

    async def acomplete(
        self, prompt: str, formatted: bool = False, **kwargs: Any
    ) -> CompletionResponse:
        messages = [ChatMessage(role=MessageRole.USER, content=prompt)]
        cr = await self.achat(messages, **kwargs)
        return CompletionResponse(
            text=cr.message.content or "",
            raw=cr.raw,
        )


class RAGEngine:
    """Manages a stateless query engine and a stateful multi-turn chat engine."""

    def __init__(self) -> None:
        self._index: Any | None = None
        self._chat_engine: Any | None = None
        self._active_filter_key: str = ""
        self._configure_llm_and_embeddings()

    # ── Initialisation ────────────────────────────────────────────────────

    def _configure_llm_and_embeddings(self) -> None:
        """Point LlamaIndex Settings at Cohere models (query-oriented embedding)."""
        Settings.embed_model = CohereEmbedding(
            api_key=config.COHERE_API_KEY,
            model_name=config.COHERE_EMBED_MODEL,
            input_type="search_query",   # queries use different space than docs
        )
        Settings.llm = CohereChatCompatLLM(
            api_key=config.COHERE_API_KEY,
            model=config.COHERE_LLM_MODEL,
            temperature=0.1,             # lower temperature → more factual answers
        )

    def load(self) -> None:
        """
        Connect to Pinecone and build the in-memory VectorStoreIndex wrapper.

        Raises ValueError if the Pinecone index does not exist yet
        (the user must run indexing first).
        """
        self._configure_llm_and_embeddings()

        pc = Pinecone(api_key=config.PINECONE_API_KEY)
        existing_names = {idx.name for idx in pc.list_indexes()}
        if config.PINECONE_INDEX_NAME not in existing_names:
            raise ValueError(
                f"Pinecone index '{config.PINECONE_INDEX_NAME}' not found. "
                "Please go to the 'Index Files' tab and index your documents first."
            )

        pi = pc.Index(config.PINECONE_INDEX_NAME)
        vector_store = PineconeVectorStore(pinecone_index=pi)
        self._index = VectorStoreIndex.from_vector_store(vector_store)
        # Invalidate cached chat engine so next chat call gets a fresh one
        self._chat_engine = None
        self._active_filter_key = ""

    def is_ready(self) -> bool:
        return self._index is not None

    # ── Single-turn query ─────────────────────────────────────────────────

    def query(
        self,
        question: str,
        filters: dict | None = None,
        use_rerank: bool = True,
    ) -> tuple[str, list]:
        """
        Answer a single question using RAG.

        Returns (answer_text, source_nodes).
        """
        if not self.is_ready():
            return "⚠️ Index not loaded.", []

        qe = self._index.as_query_engine(
            similarity_top_k=config.TOP_K,
            filters=self._build_metadata_filters(filters),
            node_postprocessors=self._build_postprocessors(use_rerank),
        )
        response = qe.query(question)
        return str(response), list(response.source_nodes)

    # ── Multi-turn chat ───────────────────────────────────────────────────

    def chat(
        self,
        message: str,
        filters: dict | None = None,
        use_rerank: bool = True,
    ) -> tuple[str, list]:
        """
        Send a message to the stateful chat engine.

        LlamaIndex mode "condense_plus_context":
          1. Condenses the running conversation into a standalone question.
          2. Retrieves relevant chunks from Pinecone.
          3. Generates a grounded answer using the configured Cohere Command model.

        Returns (answer_text, source_nodes).
        """
        if not self.is_ready():
            return "⚠️ Index not loaded.", []

        ce = self._get_or_create_chat_engine(filters, use_rerank)
        response = ce.chat(message)
        nodes = getattr(response, "source_nodes", [])
        return str(response), list(nodes)

    def _condense_standalone(self, message: str, history: list) -> str:
        """Turn the latest user message into a standalone question using chat history."""
        if not history:
            return message.strip()
        hist_lines: list[str] = []
        for h in history[-10:]:
            role = h.get("role", "user")
            content = h.get("content", "")
            hist_lines.append(f"{role}: {content}")
        hist_text = "\n".join(hist_lines)
        prompt = (
            "Given the conversation below, rewrite the user's latest message into a single "
            "standalone question that can be understood without prior context. "
            "Output only that question, no preamble or quotes.\n\n"
            f"{hist_text}\n\nLatest message: {message}"
        )
        return Settings.llm.complete(prompt).text.strip()

    def routed_chat(
        self,
        message: str,
        filters: dict | None = None,
        use_rerank: bool = True,
        history: list | None = None,
    ) -> tuple[str, list, str | None]:
        """
        Answer using LlamaIndex RouterQueryEngine: semantic vector search vs structured JSON.

        Returns (answer_text, source_nodes, route_kind) where route_kind is
        ``semantic``, ``structured``, or None if unknown.
        """
        if not self.is_ready():
            return "⚠️ Index not loaded.", [], None

        history = history or []
        from router_engine import build_router_query_engine

        condensed = self._condense_standalone(message, history)
        router = build_router_query_engine(self, filters, use_rerank)
        response = router.query(condensed)
        answer = str(response)
        nodes = list(getattr(response, "source_nodes", []) or [])
        route_kind: str | None = None
        meta = getattr(response, "metadata", None) or {}
        sel = meta.get("selector_result")
        if sel is not None:
            try:
                route_kind = "semantic" if sel.ind == 0 else "structured"
            except (AttributeError, ValueError):
                route_kind = None
        return answer, nodes, route_kind

    def reset_chat(self) -> None:
        """Wipe the LlamaIndex chat engine's in-memory conversation history."""
        if self._chat_engine is not None:
            self._chat_engine.reset()

    # ── Internal helpers ───────────────────────────────────────────────────

    def _get_or_create_chat_engine(
        self, filters: dict | None, use_rerank: bool
    ) -> Any:
        """
        Return the cached chat engine, recreating it when filters change.

        Recreating the engine resets LlamaIndex's conversation memory.
        The Gradio chatbot keeps its own visual history independently.
        """
        filter_key = f"{filters}|{use_rerank}"
        if self._chat_engine is None or self._active_filter_key != filter_key:
            self._active_filter_key = filter_key
            self._chat_engine = self._index.as_chat_engine(
                chat_mode="condense_plus_context",
                similarity_top_k=config.TOP_K,
                filters=self._build_metadata_filters(filters),
                node_postprocessors=self._build_postprocessors(use_rerank),
                verbose=False,
            )
        return self._chat_engine

    @staticmethod
    def _build_metadata_filters(filters: dict | None) -> MetadataFilters | None:
        """Convert a plain-dict filter spec into LlamaIndex MetadataFilters."""
        if not filters:
            return None

        items: list[MetadataFilter] = []

        if tool := filters.get("tool"):
            items.append(
                MetadataFilter(key="tool", value=tool, operator=FilterOperator.EQ)
            )

        if date_from := filters.get("date_from"):
            items.append(
                MetadataFilter(
                    key="last_modified_ts",
                    value=_date_str_to_ts(date_from),
                    operator=FilterOperator.GTE,
                )
            )

        if date_to := filters.get("date_to"):
            items.append(
                MetadataFilter(
                    key="last_modified_ts",
                    value=_date_str_to_ts(date_to, end_of_day=True),
                    operator=FilterOperator.LTE,
                )
            )

        if not items:
            return None

        return MetadataFilters(filters=items, condition=FilterCondition.AND)

    @staticmethod
    def _build_postprocessors(use_rerank: bool) -> list:
        if not use_rerank:
            return []
        try:
            from llama_index.postprocessor.cohere_rerank import CohereRerank
            return [
                CohereRerank(
                    api_key=config.COHERE_API_KEY,
                    model=config.COHERE_RERANK_MODEL,
                    top_n=config.RERANK_TOP_N,
                )
            ]
        except ImportError:
            return []


# ── Utility ───────────────────────────────────────────────────────────────

def _date_str_to_ts(date_str: str, end_of_day: bool = False) -> float:
    """Convert a 'YYYY-MM-DD' string to a UTC Unix timestamp (float)."""
    dt = datetime.strptime(date_str.strip(), "%Y-%m-%d")
    if end_of_day:
        dt = dt.replace(hour=23, minute=59, second=59)
    return dt.replace(tzinfo=timezone.utc).timestamp()
