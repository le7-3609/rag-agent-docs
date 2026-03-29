"""
indexer.py ― Build / update the Pinecone vector index from markdown files.

Ingestion pipeline
------------------
1. Read file contents → LlamaIndex Document objects (with rich metadata)
2. Split into overlapping chunks with SentenceSplitter
3. Embed chunks with Cohere embed-english-v3.0  (input_type="search_document")
4. Upsert vectors + metadata into a Pinecone serverless index

Public API
----------
index_files(files)   ->  {"files": int, "chunks": int}
"""

import time
from pathlib import Path

from llama_index.core import Document, VectorStoreIndex, StorageContext, Settings
from llama_index.core.node_parser import SentenceSplitter
from llama_index.embeddings.cohere import CohereEmbedding
from llama_index.vector_stores.pinecone import PineconeVectorStore
from pinecone import Pinecone, ServerlessSpec

import config


# ── Internal helpers ──────────────────────────────────────────────────────

def _ensure_pinecone_index() -> object:
    """
    Return a Pinecone Index object.
    Creates the serverless index if it does not exist yet, then waits
    until it is ready.
    """
    pc = Pinecone(api_key=config.PINECONE_API_KEY)

    existing_names = {idx.name for idx in pc.list_indexes()}
    if config.PINECONE_INDEX_NAME not in existing_names:
        pc.create_index(
            name=config.PINECONE_INDEX_NAME,
            dimension=config.EMBED_DIMENSION,
            metric="cosine",
            spec=ServerlessSpec(
                cloud=config.PINECONE_CLOUD,
                region=config.PINECONE_REGION,
            ),
        )
        # Poll until the index is ready (usually < 30 s for serverless)
        for _ in range(60):
            desc = pc.describe_index(config.PINECONE_INDEX_NAME)
            # Pinecone SDK returns a Pydantic model; status may be dict or obj
            status = desc.status
            ready = status.get("ready") if isinstance(status, dict) else getattr(status, "ready", False)
            if ready:
                break
            time.sleep(2)

    return pc.Index(config.PINECONE_INDEX_NAME)


def _load_documents(files: list[dict]) -> list[Document]:
    """
    Read file contents and wrap each in a LlamaIndex Document with metadata.

    Fields excluded from LLM prompt / embeddings:
      - file_path, root, last_modified_ts   (internal / noisy)
    """
    docs: list[Document] = []
    for f in files:
        try:
            text = Path(f["file_path"]).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if not text.strip():
            continue

        docs.append(
            Document(
                text=text,
                metadata={
                    "tool":               f["tool"],
                    "file_name":          f["file_name"],
                    "file_path":          f["file_path"],
                    "relative_path":      f["relative_path"],
                    "last_modified":      f["last_modified"],
                    "last_modified_date": f["last_modified_date"],
                    "last_modified_ts":   f["last_modified_ts"],
                    "root":               f["root"],
                },
                excluded_llm_metadata_keys=[
                    "file_path", "root", "last_modified_ts",
                ],
                excluded_embed_metadata_keys=[
                    "file_path", "root", "last_modified_ts",
                ],
            )
        )
    return docs


# ── Public API ────────────────────────────────────────────────────────────

def index_files(files: list[dict]) -> dict:
    """
    Embed and upsert the given files into Pinecone.

    LlamaIndex emits tqdm progress bars during embedding and upsert.
    Re-indexing the same file is safe – Pinecone upserts overwrite existing
    vectors sharing the same node ID.

    Returns {"files": <files indexed>, "chunks": <chunks stored>}.
    """
    if not files:
        return {"files": 0, "chunks": 0}

    if not config.COHERE_API_KEY or not config.PINECONE_API_KEY:
        raise ValueError(
            "COHERE_API_KEY and PINECONE_API_KEY must be set in the .env file."
        )

    # Use document-type input for Cohere embed v3 (different embedding space
    # than search_query – important for retrieval quality)
    Settings.embed_model = CohereEmbedding(
        api_key=config.COHERE_API_KEY,
        model_name=config.COHERE_EMBED_MODEL,
        input_type="search_document",
    )

    # 1. Load documents
    docs = _load_documents(files)
    if not docs:
        return {"files": 0, "chunks": 0}

    # 2. Split into chunks
    splitter = SentenceSplitter(
        chunk_size=config.CHUNK_SIZE,
        chunk_overlap=config.CHUNK_OVERLAP,
    )
    nodes = splitter.get_nodes_from_documents(docs, show_progress=True)

    # 3. Embed + upsert into Pinecone
    pinecone_index = _ensure_pinecone_index()
    vector_store = PineconeVectorStore(pinecone_index=pinecone_index)
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    VectorStoreIndex(
        nodes,
        storage_context=storage_context,
        show_progress=True,
    )

    return {"files": len(docs), "chunks": len(nodes)}
