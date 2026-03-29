"""
config.py ― Central configuration and constants.

All tuneable values live here so other modules stay clean.
Values are read from environment variables (loaded via python-dotenv in app.py).
"""

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Default path for structured extraction JSON (Step 3 data layer)
_PROJECT_ROOT = Path(__file__).resolve().parent
STRUCTURED_DATA_PATH: str = os.getenv(
    "STRUCTURED_DATA_PATH",
    str(_PROJECT_ROOT / "structured_extractions.json"),
)
ENABLE_STRUCT_EXTRACTION: bool = os.getenv(
    "ENABLE_STRUCT_EXTRACTION", "true"
).lower() in ("1", "true", "yes")

# ── API keys ──────────────────────────────────────────────────────────────
COHERE_API_KEY: str  = os.getenv("COHERE_API_KEY", "")
PINECONE_API_KEY: str = os.getenv("PINECONE_API_KEY", "")

# ── Pinecone ──────────────────────────────────────────────────────────────
PINECONE_INDEX_NAME: str = os.getenv("PINECONE_INDEX_NAME", "rag-agent-docs")
PINECONE_CLOUD: str      = os.getenv("PINECONE_CLOUD", "aws")
PINECONE_REGION: str     = os.getenv("PINECONE_REGION", "us-east-1")

# ── Cohere models ─────────────────────────────────────────────────────────
COHERE_EMBED_MODEL: str  = "embed-english-v3.0"   # 1 024-dim embeddings
# command-r-plus was removed 2025-09-15; use dated Command R+ (override via env)
COHERE_LLM_MODEL: str = os.getenv(
    "COHERE_LLM_MODEL", "command-r-plus-08-2024"
)
COHERE_RERANK_MODEL: str = "rerank-english-v3.0"  # reranker
EMBED_DIMENSION: int     = 1024

# ── Chunking ──────────────────────────────────────────────────────────────
CHUNK_SIZE: int    = 512   # tokens per chunk
CHUNK_OVERLAP: int = 64    # overlap between consecutive chunks

# ── Retrieval ─────────────────────────────────────────────────────────────
TOP_K: int        = 8   # candidates fetched from Pinecone
RERANK_TOP_N: int = 4   # chunks kept after Cohere reranking
# Workflow / validation: below this max node score, retrieval is treated as low-confidence
MIN_RETRIEVAL_SCORE: float = float(os.getenv("MIN_RETRIEVAL_SCORE", "0.15"))

# ── Agentic-tool folder / file patterns ───────────────────────────────────
# Each entry maps a tool name to path strings that identify its files.
# A file is attributed to a tool when any pattern appears in its relative path.
AGENT_TOOL_PATTERNS: dict[str, list[str]] = {
    "cursor":    [".cursor", ".cursorrules"],
    "claude":    [".claude", "claude.md"],          # CLAUDE.md is lowercase-matched
    "kiro":      [".kiro"],
    "copilot":   ["copilot-instructions"],           # .github/copilot-instructions.md
    "aider":     [".aider", "aiderignore"],
    "windsurf":  [".windsurf", "windsurf.md"],
    "cline":     [".cline", ".clinerules"],
    "roo-code":  [".roo", ".roorules"],
    "continue":  [".continue"],
    "devin":     [".devin"],
}
