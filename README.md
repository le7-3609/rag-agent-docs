# 🤖 RAG Agent Docs Explorer

A RAG (Retrieval-Augmented Generation) application that scans the markdown
files of all your agentic coding tools, combines them into a single knowledge
layer, and lets you query and generate insights across them using natural
language.

**Supports:** Cursor · Claude Code · Kiro · GitHub Copilot · Aider · Windsurf · Cline · Roo Code · Continue · Devin

> 📚 See [`.github/`](.github/) for detailed step-by-step explanation docs, a canvas-convo case study, and a full code walkthrough.

---

## Architecture

There are **two complementary retrieval paths**. At query time, a `RouterQueryEngine` (backed by an `LLMSingleSelector`) automatically picks the right path for each question.

### Path 1 — Semantic Vector Search
*Best for:* conceptual / exploratory questions ("What is the rule for X?", "How does Y work?")

```
scan .md files
      │
      ▼
SentenceSplitter         ← LlamaIndex (512-token chunks, 64 overlap)
      │
      ▼
CohereEmbedding          ← embed-english-v3.0, input_type="search_document"
      │
      ▼
PineconeVectorStore      ← serverless index, cosine similarity
      │
      ▼
  [query time]
      │
CohereEmbedding          ← input_type="search_query"
      │
      ▼
Pinecone top-K + metadata filters (tool, date range)
      │
      ▼
CohereRerank             ← rerank-english-v3.0, keeps top-N
      │
      ▼
CohereLLM (command-r-plus)
```

### Path 2 — Structured Extraction
*Best for:* exhaustive lists, recency / changelog questions ("Give me all warnings", "What changed recently?")

```
scan .md files
      │
      ▼
CohereLLM                ← extracts decisions / rules / warnings / changes / env_vars
      │
      ▼
structured_extractions.json   ← local disk, schema-versioned bundle
      │
      ▼
  [query time]
      │
CohereLLM                ← generates a JSON filter spec from the question
      │
      ▼
executor.py              ← in-memory filtering (type, tool, date range, text, tags)
      │
      ▼
CohereLLM                ← synthesises a human-readable answer
```

### Router + Chat Workflow

```
User message
      │
   validate input
      │
   check index ready
      │
   build metadata filters
      │
      ▼
RouterQueryEngine        ← LLMSingleSelector picks Path 1 or Path 2
      │
   assess retrieval quality
      │
      ▼
Gradio UI (Chat + Index + About tabs)
```

---

## Quick Start

### Recommended: UV (fast, reproducible)

[UV](https://docs.astral.sh/uv/) is a modern Python package manager (replaces pip + venv).

```bash
# Install UV once (if you haven't already)
# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh
```

> ⚠️ **Windows + Hebrew / non-ASCII path warning**
>
> If your project lives inside a folder with Hebrew (or any non-ASCII) characters,
> Python's Windows site-module will crash with a `UnicodeDecodeError` when it reads
> the venv's `.pth` files using the system code page (`cp1255`).
> Fix: tell UV to create the venv in a clean ASCII path:
>
> ```powershell
> # Run once to create the venv and install everything
> $env:UV_PROJECT_ENVIRONMENT = "C:\venvs\rag-agent-docs"
> uv sync
>
> # Use the same env var every time you run the app
> $env:UV_PROJECT_ENVIRONMENT = "C:\venvs\rag-agent-docs"
> uv run python app.py
> ```
>
> Or add this to your PowerShell profile (`$PROFILE`) so it's always set:
> ```powershell
> $env:UV_PROJECT_ENVIRONMENT = "C:\venvs\rag-agent-docs"
> ```

For a project in a plain ASCII path (no special characters):

```bash
cd rag-agent-docs

# Create venv + install all dependencies in one command
uv sync

# Run the app
uv run python app.py
```

### Alternative: pip

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure API keys

`.env` is already present in the project with placeholders. Fill in your keys:

```env
COHERE_API_KEY=your_key_here
PINECONE_API_KEY=your_key_here
```

Get your keys:
- Cohere: <https://dashboard.cohere.com/api-keys>
- Pinecone: <https://app.pinecone.io/>

### 3. Run the app

```bash
# With UV (recommended)
uv run python app.py

# Or with activated venv
python app.py
```
Open the local URL printed in the terminal (default: `http://127.0.0.1:7860` or `http://localhost:7860`).


### 4. Index your files

1. Go to the **📂 Index Files** tab.
2. Enter the directories to scan (one per line).  
   Try `sample_docs` first for a quick demo.
3. Click **⚡ Index files** and wait for the progress to complete.

### 5. Start asking questions

Switch to the **💬 Chat** tab and ask things like:

- *"What is the main color chosen for the design?"*
- *"Into which languages was it decided to translate the interface?"*
- *"Have there been any DB schema changes recently?"*
- *"Which component has been flagged as sensitive or problematic?"*
- *"Is there a technical limitation that appears in multiple documents?"*
- *"Is there a consistent RTL guideline across the project?"*

---

## Project Structure

```
rag-agent-docs/
├── app.py                        ← Entry point: launches Gradio on 0.0.0.0:7860
├── ui.py                         ← Assembles the Gradio Blocks UI (3 tabs)
├── handlers.py                   ← Gradio event handlers (scan, index, chat, clear)
├── engine.py                     ← RAGEngine: query, multi-turn chat, routed_chat()
├── router_engine.py              ← RouterQueryEngine: picks semantic vs structured path
├── structured_query_engine.py    ← LlamaIndex query engine over structured_extractions.json
├── indexer.py                    ← LlamaIndex → Cohere → Pinecone ingestion pipeline
├── scanner.py                    ← Discover .md files + detect agentic tool
├── config.py                     ← All constants and env-var loading
├── events.py                     ← Typed LlamaIndex event definitions (for workflow graph)
├── requirements.txt
├── .env.example
├── workflow/                     ← Event-driven chat-turn pipeline
│   ├── runner.py                 ← Orchestrates steps, returns ChatWorkflowResult
│   ├── steps.py                  ← 5 pure step functions (validate → RAG → assess)
│   ├── state.py                  ← ChatWorkflowState, ChatWorkflowResult, enums
│   ├── validation.py             ← Pure validation helpers + retrieval quality assessment
│   └── chat_events.py            ← Typed events: InputAccepted, RagSucceeded, etc.
├── structured_data/              ← Structured extraction layer
│   ├── extract.py                ← LLM-based extraction from .md files into bundle
│   ├── executor.py               ← In-memory filtering engine for structured queries
│   ├── store.py                  ← Load/save structured_extractions.json
│   └── schema.py                 ← Extraction schema + LLM prompt instructions
└── sample_docs/                  ← Demo markdown files for quick testing
    ├── .cursor/
    ├── .github/
    ├── .kiro/
    ├── .windsurf/
    └── CLAUDE.md
```

---

## Key Design Choices

### Why `input_type="search_document"` vs `"search_query"`?
Cohere embed-v3 uses *separate embedding spaces* for documents and queries.
Indexing with `search_document` and querying with `search_query` is the
recommended setup and meaningfully improves retrieval precision.

### `condense_plus_context` chat mode
LlamaIndex's `condense_plus_context` engine first *condenses the conversation
history* into a standalone question, then retrieves relevant chunks, then
generates a grounded answer. This lets the model answer follow-up questions
like *"Can you elaborate on the second point?"* correctly.

### Metadata filters
Every indexed chunk carries metadata: `tool`, `last_modified_date`,
`last_modified_ts` (Unix timestamp). The Gradio UI exposes tool and date-range
filters that translate into Pinecone server-side metadata filters — so
retrieval is both semantically accurate and structurally precise.

### Cohere Reranking
After Pinecone returns the top-K results, they are re-scored by Cohere's
cross-encoder reranker and trimmed to the top-N. This improves answer quality
significantly without requiring a larger top-K.

### RouterQueryEngine — two retrieval strategies, one interface
A LlamaIndex `RouterQueryEngine` with an `LLMSingleSelector` sits in front of
both retrieval paths. For each query it reads both tool descriptions and picks:
- **semantic_vector_search** — for conceptual, exploratory, or similarity-based questions
- **structured_item_query** — for exhaustive lists, changelog queries, or questions
  that require precise filtering by type, severity, or date

The same metadata filters (tool, date range) and reranker are applied to the
semantic path automatically.

### Structured Extraction layer
Beyond raw chunk retrieval, the app runs a one-time LLM pass over every indexed
file to extract typed items: `decisions`, `rules`, `warnings`, `changes`, and
`env_vars`. These are stored in `structured_extractions.json` with source
traceability (`anchor`, `line_range`). At query time the LLM generates a JSON
filter spec, which `executor.py` applies in memory before synthesising an answer.
This makes exhaustive list queries reliable in a way that pure vector search
cannot guarantee.

### `CohereChatCompatLLM` — API compatibility shim
Cohere removed its legacy Generate API in September 2025. The `CohereChatCompatLLM`
subclass in `engine.py` routes all `complete()` calls through the Chat API
instead, keeping full compatibility with LlamaIndex's `complete()` interface
without requiring any changes elsewhere.

---

## Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `COHERE_API_KEY` | ✅ | — | Cohere API key |
| `PINECONE_API_KEY` | ✅ | — | Pinecone API key |
| `PINECONE_INDEX_NAME` | | `rag-agent-docs` | Pinecone index name |
| `PINECONE_CLOUD` | | `aws` | Cloud provider for serverless index |
| `PINECONE_REGION` | | `us-east-1` | Region for serverless index |

---

## Tech Stack

| Component | Library |
|---|---|
| RAG framework | [LlamaIndex](https://docs.llamaindex.ai/) |
| Embeddings | [Cohere](https://docs.cohere.com/) `embed-english-v3.0` |
| LLM | Cohere `command-r-plus` |
| Reranker | Cohere `rerank-english-v3.0` |
| Vector DB | [Pinecone](https://docs.pinecone.io/) serverless |
| UI | [Gradio](https://www.gradio.app/) |
