"""
JSON schema version and LLM instructions for extracted documentation items.

Stored shape (see `structured_extractions.json` after indexing):
  items.decisions, items.rules, items.warnings, items.changes, items.env_vars
Each row: id, type-specific fields, source { tool, file, anchor?, line_range? }, observed_at.
"""

from __future__ import annotations

SCHEMA_VERSION = "1.0"

EXTRACTION_JSON_INSTRUCTION = """
Return a single JSON object with exactly these top-level keys (arrays may be empty):
- "decisions": [{ "title", "summary", "tags" (string array), "anchor", "line_range": [start, end] or null }]
- "rules": [{ "rule", "scope", "notes", "anchor", "line_range": [start, end] or null }]
- "warnings": [{ "area", "message", "severity": "low"|"medium"|"high", "anchor", "line_range": [start, end] or null }]
- "changes": [{ "summary", "area", "anchor", "line_range": [start, end] or null }]
- "env_vars": [{ "name", "purpose", "anchor", "line_range": [start, end] or null }]

Rules:
- Only include facts explicitly stated or clearly implied in the text.
- "observed_at" will be filled by the pipeline from file mtime; do not include it.
- line_range must refer to line numbers in the provided numbered source (1-based).
- Use [] for categories with nothing to extract.
"""
