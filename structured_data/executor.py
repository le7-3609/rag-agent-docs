"""
Execute LLM-authored filter specs against the in-memory structured bundle.

Specs are plain JSON dicts so the model can target list/recency/time queries safely.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

ITEM_KEYS = ("decisions", "rules", "warnings", "changes", "env_vars")


def _parse_iso_ts(s: str | None) -> float | None:
    if not s or not isinstance(s, str):
        return None
    s = s.strip()
    if not s:
        return None
    try:
        if s.endswith("Z"):
            s = s[:-1] + "+00:00"
        dt = datetime.fromisoformat(s)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.timestamp()
    except ValueError:
        return None


def _item_observed_at(item: dict[str, Any]) -> float | None:
    return _parse_iso_ts(item.get("observed_at"))


def _match_text(hay: str, needle: str | None) -> bool:
    if not needle:
        return True
    return needle.lower() in hay.lower()


def _collect_all_flat(bundle: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    out: list[tuple[str, dict[str, Any]]] = []
    items = bundle.get("items") or {}
    for key in ITEM_KEYS:
        for row in items.get(key, []) or []:
            out.append((key, row))
    return out


def apply_structured_query(
    bundle: dict[str, Any],
    spec: dict[str, Any],
) -> list[dict[str, Any]]:
    """
    Filter structured items according to spec.

    Supported keys:
      item_types: list of keys e.g. ["warnings","decisions"] — default all
      tool: exact tool name or null for any
      text_contains: substring match across common text fields
      tag_any: list of tags — match if any tag appears in item tags (decisions)
      severity_min: for warnings: "low"|"medium"|"high" — keep >= this level
      observed_after / observed_before: ISO timestamps (inclusive)
      sort: "observed_at_desc" | "observed_at_asc" | "none"
      limit: max rows (default 80)
    """
    types = spec.get("item_types")
    if not types:
        types = list(ITEM_KEYS)
    tool_filter = spec.get("tool")
    text_contains = spec.get("text_contains")
    tag_any = spec.get("tag_any") or []
    severity_min = spec.get("severity_min")
    after = _parse_iso_ts(spec.get("observed_after"))
    before = _parse_iso_ts(spec.get("observed_before"))
    sort_mode = spec.get("sort") or "observed_at_desc"
    limit = int(spec.get("limit") or 80)
    limit = max(1, min(limit, 500))

    severity_rank = {"low": 1, "medium": 2, "high": 3}
    min_rank = severity_rank.get(str(severity_min), 0) if severity_min else 0

    rows: list[dict[str, Any]] = []
    for kind, item in _collect_all_flat(bundle):
        if kind not in types:
            continue
        src = item.get("source") or {}
        if tool_filter and src.get("tool") != tool_filter:
            continue
        ts = _item_observed_at(item)
        if after is not None and (ts is None or ts < after):
            continue
        if before is not None and (ts is None or ts > before):
            continue
        if kind == "warnings" and min_rank:
            sr = severity_rank.get(str(item.get("severity", "low")), 1)
            if sr < min_rank:
                continue
        blob = " ".join(
            str(x)
            for x in (
                item.get("title"),
                item.get("summary"),
                item.get("rule"),
                item.get("message"),
                item.get("area"),
                item.get("name"),
                item.get("purpose"),
            )
            if x
        )
        if text_contains and not _match_text(blob, text_contains):
            if not _match_text(str(src.get("file", "")), text_contains):
                continue
        if tag_any and kind == "decisions":
            tags = [t.lower() for t in (item.get("tags") or [])]
            if not any(t in " ".join(tags) for t in tag_any):
                if not any(t in blob.lower() for t in tag_any):
                    continue
        elif tag_any:
            if not any(t.lower() in blob.lower() for t in tag_any):
                continue

        rows.append({"_kind": kind, **item})

    def sort_key(r: dict[str, Any]) -> tuple[float, str]:
        ts = _item_observed_at(r) or 0.0
        if sort_mode == "observed_at_desc":
            return (-ts, r.get("id", ""))
        if sort_mode == "observed_at_asc":
            return (ts, r.get("id", ""))
        return (0.0, r.get("id", ""))

    if sort_mode in ("observed_at_desc", "observed_at_asc"):
        rows.sort(key=sort_key)

    return rows[:limit]


def parse_json_from_llm(text: str) -> dict[str, Any]:
    """Strip markdown fences and parse JSON object."""
    t = text.strip()
    m = re.search(r"\{[\s\S]*\}\s*$", t)
    if m:
        t = m.group(0)
    return __import__("json").loads(t)
