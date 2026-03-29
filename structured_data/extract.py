"""
LLM-based extraction from markdown files into the shared structured JSON bundle.
"""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from llama_index.core import Settings

from .executor import ITEM_KEYS
from .schema import EXTRACTION_JSON_INSTRUCTION, SCHEMA_VERSION
from .store import load_bundle, merge_items, replace_tool_sources, save_bundle

import config


def _drop_items_for_file(bundle: dict[str, Any], tool: str, root: str, rel_path: str) -> None:
    """Remove prior rows for the same scanned file so re-indexing does not duplicate."""
    items = bundle.get("items") or {}
    for key in ITEM_KEYS:
        rows = items.get(key) or []
        items[key] = [
            r
            for r in rows
            if not (
                (r.get("source") or {}).get("tool") == tool
                and (r.get("source") or {}).get("root") == root
                and (r.get("source") or {}).get("file") == rel_path
            )
        ]


def _file_hash(path: Path) -> str:
    h = hashlib.sha256()
    try:
        h.update(path.read_bytes())
    except OSError:
        return "sha256:unreadable"
    return "sha256:" + h.hexdigest()


def _numbered_source(text: str) -> str:
    lines = text.splitlines()
    return "\n".join(f"{i + 1:4d} | {line}" for i, line in enumerate(lines))


def _strip_json_fence(raw: str) -> str:
    t = raw.strip()
    if t.startswith("```"):
        t = re.sub(r"^```[a-zA-Z0-9]*\s*", "", t)
        t = re.sub(r"\s*```\s*$", "", t)
    return t.strip()


def _extract_from_text(
    file_label: str,
    numbered: str,
    tool: str,
    rel_path: str,
    observed_at: str,
) -> dict[str, list[dict[str, Any]]]:
    llm = Settings.llm
    prompt = (
        "You extract structured records from agent documentation markdown.\n"
        f"{EXTRACTION_JSON_INSTRUCTION}\n\n"
        f"File: {file_label}\n"
        f"Tool: {tool}\n"
        f"Relative path: {rel_path}\n\n"
        f"--- SOURCE BEGIN ---\n{numbered}\n--- SOURCE END ---\n"
    )
    raw = llm.complete(prompt).text
    data = json.loads(_strip_json_fence(raw))
    out: dict[str, list[dict[str, Any]]] = {
        "decisions": [],
        "rules": [],
        "warnings": [],
        "changes": [],
        "env_vars": [],
    }
    for key in out:
        rows = data.get(key)
        if isinstance(rows, list):
            for row in rows:
                if isinstance(row, dict):
                    out[key].append(row)
    return out


def _attach_source(
    rows_by_cat: dict[str, list[dict[str, Any]]],
    tool: str,
    root: str,
    rel_path: str,
    observed_at: str,
) -> dict[str, list[dict[str, Any]]]:
    fixed: dict[str, list[dict[str, Any]]] = {}
    for cat, rows in rows_by_cat.items():
        fixed[cat] = []
        for row in rows:
            lr = row.get("line_range")
            line_range: list[int] | None = None
            if isinstance(lr, list) and len(lr) == 2:
                try:
                    line_range = [int(lr[0]), int(lr[1])]
                except (TypeError, ValueError):
                    line_range = None
            anchor = row.get("anchor")
            if anchor is not None and not isinstance(anchor, str):
                anchor = str(anchor)
            src = {
                "tool": tool,
                "root": root,
                "file": rel_path,
                "anchor": anchor,
                "line_range": line_range,
            }
            item = {k: v for k, v in row.items() if k not in ("anchor", "line_range")}
            item["source"] = src
            item["observed_at"] = observed_at
            fixed[cat].append(item)
    return fixed


def extract_files_to_bundle(
    files: list[dict[str, Any]],
    bundle_path: Path,
) -> dict[str, int]:
    """
    Extract structured items from markdown files and merge into bundle_path.

    Returns counts: {"files": n, "items": total rows added}.
    """
    if not files or not config.COHERE_API_KEY:
        return {"files": 0, "items": 0}

    bundle = load_bundle(bundle_path)
    bundle["schema_version"] = SCHEMA_VERSION
    bundle["generated_at"] = datetime.now(timezone.utc).isoformat()

    total_items = 0
    files_processed = 0

    by_root_tool: dict[tuple[str, str], list[dict[str, str]]] = {}

    for f in files:
        fp = Path(f["file_path"])
        try:
            text = fp.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if not text.strip():
            continue

        tool = f["tool"]
        rel = f["relative_path"]
        root = f["root"]
        observed = f["last_modified"]
        numbered = _numbered_source(text)
        label = f"{rel}"

        try:
            raw_items = _extract_from_text(
                label, numbered, tool, rel, observed
            )
        except (json.JSONDecodeError, Exception):
            continue

        _drop_items_for_file(bundle, tool, root, rel)
        tagged = _attach_source(raw_items, tool, root, rel, observed)
        uid = uuid.uuid4().hex[:8]
        merge_items(bundle, tagged, id_prefix=f"{tool[:3]}-{uid}")
        n = sum(len(v) for v in tagged.values())
        total_items += n
        files_processed += 1

        key = (tool, root)
        by_root_tool.setdefault(key, []).append({
            "path": rel,
            "last_modified": observed,
            "hash": _file_hash(fp),
        })

    for (tool, root), meta in by_root_tool.items():
        replace_tool_sources(bundle, tool, root, meta)

    save_bundle(bundle_path, bundle)
    return {"files": files_processed, "items": total_items}
