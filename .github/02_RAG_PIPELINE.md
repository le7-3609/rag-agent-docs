# 02 — RAG Pipeline: Step-by-Step

This document walks through the entire data flow — from raw `.md` files on disk to a natural-language answer in the chat UI.

---

## The Two Phases

RAG has two completely separate phases:

```
INDEXING PHASE (done once, or when files change)
          ↓
QUERYING PHASE (done on every user question)
```

---

## Phase 1: Indexing

### Step 1 — Scan (`scanner.py`)

`scan_directories(roots)` walks the directories you specify and finds every `.md` file.

For each file it records:
- `file_path`, `file_name`, `relative_path`
- `tool` — which agentic tool owns it (detected from the path)
- `last_modified_date`, `last_modified_ts` — for date-range filtering later
- `size_bytes`

**Tool detection** is pattern-based:
```
.cursor/      → "cursor"
CLAUDE.md     → "claude"
.kiro/        → "kiro"
copilot-instructions → "copilot"
.windsurf/    → "windsurf"
... etc.
```

Noise directories (`.git`, `node_modules`, `__pycache__`…) are skipped.

---

### Step 2 — Load documents (`indexer.py → _load_documents`)

Each file is read and wrapped in a LlamaIndex `Document` object.

Metadata that goes *with* every chunk:
```python
{
  "tool":               "cursor",
  "file_name":          "instructions.md",
  "relative_path":      ".cursor/instructions.md",
  "last_modified_date": "2025-12-18",
  "last_modified_ts":   1734480000.0,   # Unix timestamp (for numeric range filters)
}
```

Some metadata fields (raw path, root) are excluded from the LLM prompt so the model doesn't get confused by noise.

---

### Step 3 — Chunk (`indexer.py`, LlamaIndex `SentenceSplitter`)

Long documents are split into overlapping chunks:
- **chunk size:** 512 tokens
- **overlap:** 64 tokens

Why overlap? So that a sentence at the boundary of one chunk also appears at the start of the next — important context doesn't get lost at cut points.

```
Document: "...sentence A. sentence B. sentence C. sentence D..."
                         ↓ split
Chunk 1: "sentence A. sentence B."
Chunk 2: "sentence B. sentence C."   ← overlap: "sentence B" repeated
Chunk 3: "sentence C. sentence D."
```

---

### Step 4 — Embed (`indexer.py`, Cohere `embed-english-v3.0`)

Each chunk is converted into a 1 024-dimensional vector using Cohere's embedding model.

Critical detail — Cohere embed-v3 has **two separate embedding spaces**:
- `input_type="search_document"` → used here for indexing
- `input_type="search_query"` → used at query time

You *must* use the matching type for documents and queries, otherwise retrieval quality degrades significantly.

---

### Step 5 — Upsert into Pinecone (`indexer.py`)

The vectors + metadata are stored in a Pinecone **serverless index** (cosine similarity).

Upsert is idempotent — re-indexing the same file overwrites existing vectors, so you can safely re-run indexing when files change.

---

## Phase 2: Querying

### Step 6 — Embed the question (`engine.py`)

The user's question is embedded with `input_type="search_query"`.

---

### Step 7 — Retrieve from Pinecone (`engine.py`)

Pinecone returns the top-K most similar chunks (default K=8).

**Metadata filters** can be applied server-side before similarity matching:
- `tool = "cursor"` → only search Cursor's files
- `last_modified_ts >= 1735689600` → only files modified after 2026-01-01

This makes the search both semantically accurate (vector similarity) and structurally precise (structured filters).

---

### Step 8 — Rerank (`engine.py`, Cohere `rerank-english-v3.0`)

The top-K results are re-scored by Cohere's cross-encoder reranker.

The reranker reads the *full question + full chunk text* together (not just vectors) — it's much more accurate than vector similarity alone at judging relevance.

Only the top-N results (default N=4) are kept for the LLM.

---

### Step 9 — Generate (`engine.py`, Cohere `command-r-plus`)

The LLM receives:
- The user's question
- The N retrieved chunks as context
- (In chat mode) A condensed summary of the conversation so far

It generates a grounded, cited answer.

**Chat mode (`condense_plus_context`):**
```
conversation history
        ↓ condense step (LLM)
standalone question
        ↓ retrieval (Steps 6-8)
relevant chunks
        ↓ generation (LLM)
grounded answer
```

The "condense" step rewrites the user's follow-up question ("Can you say more about that?") into a self-contained question ("What are the details of the RTL convention described in the project docs?") before retrieval. This is what makes multi-turn conversation work correctly.

---

## Data Flow Diagram

```
[.md files on disk]
       │ scanner.py
       ▼
[Document objects + metadata]
       │ indexer.py SentenceSplitter
       ▼
[Chunks (512 tok, 64 overlap)]
       │ CohereEmbedding search_document
       ▼
[1024-dim vectors]
       │
       ▼
[Pinecone serverless index]  ←────────────────────────────────────────┐
                                                                       │
[User question]                                                        │
       │ CohereEmbedding search_query                                  │
       ▼                                                               │
[Question vector + metadata filters]  ──── cosine search ────────────→┘
                                                          │
                                                    top-K chunks
                                                          │ CohereRerank
                                                    top-N chunks
                                                          │ CohereLLM
                                                    [Answer + sources]
                                                          │
                                                    [Gradio UI]
```
