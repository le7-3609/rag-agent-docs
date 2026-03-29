"""
scanner.py ― Discovers markdown files created / managed by agentic coding tools.

For every .md file found the module records:
  - which agentic tool it likely belongs to   (detected from the path)
  - timestamps                                (for date-range filtering)
  - relative and absolute paths
  - file size

Public API
----------
scan_directories(roots)  ->  list[dict]
files_summary(files)     ->  dict[str, int]   (tool -> count)
"""

import os
from pathlib import Path
from datetime import datetime, timezone

import config

# Directories that are never descended into during scanning
_SKIP_DIRS: frozenset[str] = frozenset({
    ".git", "node_modules", "__pycache__", ".venv", "venv",
    ".env", "dist", "build", ".mypy_cache", ".pytest_cache",
    "site-packages", ".tox", ".eggs", "htmlcov",
})


def _detect_tool(file_path: Path, root: Path) -> str:
    """
    Return the agentic-tool name for a given file path, or 'other'.

    Detection is done by checking whether any of the tool's registered
    path-pattern strings appear in the file's path relative to the scan root.
    Matching is case-insensitive so CLAUDE.md and clause.md both match 'claude'.
    """
    try:
        rel_str = str(file_path.relative_to(root)).replace("\\", "/").lower()
    except ValueError:
        rel_str = str(file_path).replace("\\", "/").lower()

    for tool, patterns in config.AGENT_TOOL_PATTERNS.items():
        for pattern in patterns:
            if pattern.lower() in rel_str:
                return tool

    return "other"


def scan_directories(roots: list[str]) -> list[dict]:
    """
    Walk each root directory recursively and collect all .md files.

    Skips common noise directories (_SKIP_DIRS).
    Deduplicates files in case multiple roots overlap.

    Returns a list of metadata dicts, one per file:
        file_path           – absolute path (str)
        file_name           – basename
        tool                – detected agentic tool
        relative_path       – path relative to its scan root, with forward slashes
        root                – the scan root this file was found under
        last_modified       – ISO-8601 UTC timestamp string
        last_modified_date  – YYYY-MM-DD string (for display)
        last_modified_ts    – Unix timestamp float (for numeric range queries in Pinecone)
        size_bytes          – file size in bytes
    """
    found: list[dict] = []
    seen: set[str] = set()   # canonical paths – prevents duplicates

    for root_str in roots:
        root = Path(root_str).expanduser().resolve()
        if not root.exists():
            continue

        for dirpath, dirnames, filenames in os.walk(root):
            # Prune skip-dirs in-place so os.walk doesn't descend
            dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]

            for fname in filenames:
                if not fname.lower().endswith(".md"):
                    continue

                fp = Path(dirpath) / fname
                canonical = str(fp.resolve())
                if canonical in seen:
                    continue
                seen.add(canonical)

                try:
                    stat = fp.stat()
                except OSError:
                    continue

                mtime = stat.st_mtime
                found.append({
                    "file_path":          canonical,
                    "file_name":          fname,
                    "tool":               _detect_tool(fp, root),
                    "relative_path":      str(fp.relative_to(root)).replace("\\", "/"),
                    "root":               str(root),
                    "last_modified":      datetime.fromtimestamp(mtime, tz=timezone.utc).isoformat(),
                    "last_modified_date": datetime.fromtimestamp(mtime).strftime("%Y-%m-%d"),
                    "last_modified_ts":   mtime,
                    "size_bytes":         stat.st_size,
                })

    return found


def files_summary(files: list[dict]) -> dict[str, int]:
    """Return a {tool: count} breakdown of a file list."""
    summary: dict[str, int] = {}
    for f in files:
        summary[f["tool"]] = summary.get(f["tool"], 0) + 1
    return summary
