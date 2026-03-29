# 03 — Code Walkthrough

A file-by-file explanation of the project's Python modules and how they connect.

---

## Project Layout

```
rag-agent-docs/
├── config.py       ← constants & env vars
├── scanner.py      ← step 1: discover .md files
├── indexer.py      ← steps 2-5: load, chunk, embed, upsert
├── engine.py       ← steps 6-9: embed query, retrieve, rerank, generate
├── app.py          ← Gradio UI + event wiring
├── pyproject.toml  ← UV / pip dependencies (single source of truth)
├── requirements.txt← generated from pyproject.toml for pip users
├── .env            ← API keys (never commit with real values)
└── sample_docs/    ← demo .md files from 5 agentic tools
```

---

## `config.py` — Central Configuration

**Role:** All tuneable constants and env-var loading live here. Nothing is hard-coded in other modules.

Key sections:
```python
COHERE_API_KEY   / PINECONE_API_KEY     ← from .env via python-dotenv
COHERE_EMBED_MODEL = "embed-english-v3.0"
COHERE_LLM_MODEL   = "command-r-plus"
COHERE_RERANK_MODEL= "rerank-english-v3.0"
EMBED_DIMENSION    = 1024               ← must match the model's output size

CHUNK_SIZE    = 512                     ← tokens per chunk
CHUNK_OVERLAP = 64

TOP_K        = 8                        ← Pinecone candidates fetched
RERANK_TOP_N = 4                        ← chunks kept after reranking

AGENT_TOOL_PATTERNS = {                 ← path patterns → tool name
    "cursor":  [".cursor", ".cursorrules"],
    "claude":  [".claude", "claude.md"],
    ...
}
```

To tune retrieval quality: adjust `TOP_K` (more candidates = slower but higher recall) and `RERANK_TOP_N` (fewer = more precise but may miss valid answers).

---

## `scanner.py` — File Discovery

**Role:** Walk directories, find `.md` files, detect which tool owns each one.

**Public API:**
```python
scan_directories(roots: list[str]) -> list[dict]
files_summary(files: list[dict])   -> dict[str, int]  # {tool: count}
```

**How tool detection works:**
```python
# Each file's relative path (lowercased) is checked against AGENT_TOOL_PATTERNS
str(file.relative_to(root)).lower()  # e.g. ".cursor/instructions.md"
# → matches pattern ".cursor" → tool = "cursor"
```

**Design notes:**
- Deduplication via a `seen: set[str]` of canonical paths — safe to pass overlapping roots.
- `_SKIP_DIRS` prunes `.git`, `node_modules`, etc. so os.walk doesn't descend into them.
- Every file gets a Unix timestamp (`last_modified_ts`) for Pinecone numeric range filters.

---

## `indexer.py` — Ingestion Pipeline

**Role:** Load documents → chunk → embed → upsert into Pinecone.

**Public API:**
```python
index_files(files: list[dict]) -> {"files": int, "chunks": int}
```

**Key decisions:**
- Uses `input_type="search_document"` for Cohere (matches the correct embedding space).
- Rich metadata is attached to every node:
  - `tool`, `file_name`, `relative_path`, `last_modified_date`, `last_modified_ts`
- `excluded_llm_metadata_keys` / `excluded_embed_metadata_keys`: raw paths and timestamps
  are stored in Pinecone for filtering but not injected into the LLM context (reduces noise).
- `VectorStoreIndex(nodes, ...)` handles batching and upsert automatically.
- Re-indexing is idempotent — same node IDs overwrite existing vectors.

---

## `engine.py` — RAG Engine

**Role:** Wrap the LlamaIndex `VectorStoreIndex` and expose a clean query/chat API.

**Public API:**
```python
engine = RAGEngine()
engine.load()             # connect to Pinecone; call once at startup
engine.is_ready()         # True after load()
engine.query(question, filters, use_rerank)  # single-turn
engine.chat(message, filters, use_rerank)    # multi-turn (stateful)
engine.reset_chat()       # wipe conversation memory
```

**`query()` vs `chat()`:**

| | `query()` | `chat()` |
|---|---|---|
| Memory | None — each call is independent | LlamaIndex remembers conversation |
| Mode | `as_query_engine()` | `as_chat_engine(condense_plus_context)` |
| Use case | One-off lookup | Conversational exploration |

**Filter building** (`_build_metadata_filters`):
```python
# Plain dict → LlamaIndex MetadataFilters (AND condition)
{"tool": "cursor", "date_from": "2026-01-01"}
     ↓
MetadataFilter(key="tool", value="cursor", operator=EQ)
MetadataFilter(key="last_modified_ts", value=1735689600.0, operator=GTE)
```

**Chat engine caching:**
The chat engine is recreated only when filters change (detected via a hash of the filter dict). This means: changing filters resets LlamaIndex's conversation memory, while leaving the Gradio visual history intact.

---

## `app.py` — Gradio UI

**Role:** Build the web UI and wire user interactions to `scanner`, `indexer`, and `engine`.

**Three tabs:**

### 💬 Chat tab
- `chatbot` (Gradio `Chatbot`) — visual message history
- `tool_dd` dropdown, `date_from/date_to` textboxes, `rerank_cb` checkbox → passed to `engine.chat()`
- `sources_html` — raw HTML rendered by `_render_sources()` (collapsible `<details>` per chunk)
- `clear_btn` → calls `engine.reset_chat()` + clears Gradio history

### 📂 Index Files tab
- `paths_box` — user enters one directory per line
- `scan_btn` → `handle_scan()` → calls `scanner.scan_directories()`, returns a `gr.Dataframe` preview
- `index_btn` → `handle_index()` → scan + index + reload engine

### ℹ️ About tab
- Static Markdown: architecture table, env-var reference, stack.

**State model (two independent stores):**

```
LlamaIndex chat engine     ← semantic conversation memory (condensed history)
Gradio gr.Chatbot          ← visual message list (what the user sees)
```

These are deliberately separate. If filters change and the LlamaIndex engine is recreated (resetting its memory), the Gradio chatbot still shows the previous messages. A note in the UI explains this.

---

## How the Modules Connect

```
app.py
  │ calls
  ├── scanner.scan_directories()     ← pure function, no state
  │
  ├── indexer.index_files()          ← writes to Pinecone, reads config.*
  │       └── uses Settings.embed_model = CohereEmbedding(...)
  │
  └── engine.RAGEngine               ← singleton, holds Pinecone connection
          ├── .load()                ← reads config.*, connects Pinecone
          ├── .query()               ← reads config.TOP_K, RERANK_TOP_N
          └── .chat()                ← stateful; reads same config.*
```

`config.py` is imported by all modules — it is the single source of truth for every constant.
