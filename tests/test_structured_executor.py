"""Unit tests for structured query execution (no API keys)."""

from __future__ import annotations

from structured_data.executor import apply_structured_query


def _bundle() -> dict:
    return {
        "items": {
            "decisions": [
                {
                    "id": "d1",
                    "title": "Pick Postgres",
                    "summary": "Use Postgres",
                    "tags": ["db"],
                    "source": {"tool": "cursor", "file": "a.md"},
                    "observed_at": "2026-02-10T10:00:00+00:00",
                }
            ],
            "warnings": [
                {
                    "id": "w1",
                    "area": "auth",
                    "message": "Do not touch JWT hook",
                    "severity": "high",
                    "source": {"tool": "cursor", "file": "b.md"},
                    "observed_at": "2026-02-14T12:00:00+00:00",
                }
            ],
            "rules": [],
            "changes": [],
            "env_vars": [],
        }
    }


def test_filter_by_item_types() -> None:
    b = _bundle()
    rows = apply_structured_query(
        b,
        {"item_types": ["warnings"], "limit": 10},
    )
    assert len(rows) == 1
    assert rows[0]["_kind"] == "warnings"


def test_filter_tool_and_text() -> None:
    b = _bundle()
    rows = apply_structured_query(
        b,
        {"tool": "cursor", "text_contains": "Postgres", "limit": 10},
    )
    assert len(rows) == 1


def test_observed_range() -> None:
    b = _bundle()
    rows = apply_structured_query(
        b,
        {
            "observed_after": "2026-02-13T00:00:00+00:00",
            "sort": "observed_at_desc",
            "limit": 10,
        },
    )
    assert len(rows) == 1
    assert rows[0]["id"] == "w1"
