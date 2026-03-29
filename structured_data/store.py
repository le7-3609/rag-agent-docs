"""Load / save structured extraction JSON next to the project."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .schema import SCHEMA_VERSION

EMPTY_ITEMS: dict[str, list] = {
    "decisions": [],
    "rules": [],
    "warnings": [],
    "changes": [],
    "env_vars": [],
}


def default_bundle(path: Path | None = None) -> dict[str, Any]:
    p = path or Path("structured_extractions.json")
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sources": [],
        "items": {k: list(v) for k, v in EMPTY_ITEMS.items()},
        "_storage_path": str(p.resolve()),
    }


def load_bundle(path: Path) -> dict[str, Any]:
    if not path.exists():
        return default_bundle(path)
    raw = path.read_text(encoding="utf-8", errors="replace")
    data = json.loads(raw)
    if "items" not in data:
        data["items"] = {k: [] for k in EMPTY_ITEMS}
    for key in EMPTY_ITEMS:
        data["items"].setdefault(key, [])
    data.setdefault("schema_version", SCHEMA_VERSION)
    data.setdefault("sources", [])
    data["_storage_path"] = str(path.resolve())
    return data


def save_bundle(path: Path, bundle: dict[str, Any]) -> None:
    out = {k: v for k, v in bundle.items() if not k.startswith("_")}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")


def merge_items(
    existing: dict[str, Any],
    new_items: dict[str, list[dict[str, Any]]],
    id_prefix: str,
) -> None:
    """Merge new_items into existing['items'] with stable unique ids."""
    counters: dict[str, int] = {}
    for cat, rows in new_items.items():
        if cat not in existing["items"]:
            existing["items"][cat] = []
        for row in rows:
            counters[cat] = counters.get(cat, 0) + 1
            cid = f"{id_prefix}-{cat[:3]}-{counters[cat]:04d}"
            row2 = dict(row)
            row2["id"] = cid
            existing["items"][cat].append(row2)


def replace_tool_sources(
    bundle: dict[str, Any],
    tool: str,
    root_path: str,
    files_meta: list[dict[str, str]],
) -> None:
    """Keep other tools' sources; replace entries for this tool + root."""
    sources: list[dict[str, Any]] = bundle.get("sources", [])
    filtered = [
        s for s in sources
        if not (s.get("tool") == tool and s.get("root_path") == root_path)
    ]
    filtered.append({
        "tool": tool,
        "root_path": root_path,
        "files": files_meta,
    })
    bundle["sources"] = filtered
