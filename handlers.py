"""
handlers.py ― Engine singleton + Gradio event handler functions.

Keeps all application logic out of the UI layer.
Imported by ui.py.
"""

import pandas as pd
import gradio as gr

from pathlib import Path

from scanner import scan_directories, files_summary
from indexer import index_files
from engine import RAGEngine
from workflow import run_chat_workflow
from structured_data.extract import extract_files_to_bundle
import config

# ── Engine singleton ──────────────────────────────────────────────────────

engine = RAGEngine()

startup_status = (
    "⚠️  No index found yet. "
    "Go to the **📂 Index Files** tab to scan and index your documents."
)
try:
    if config.COHERE_API_KEY and config.PINECONE_API_KEY:
        engine.load()
        startup_status = "✅ Index loaded and ready — start asking questions!"
except Exception:
    pass


# ── Source renderer ───────────────────────────────────────────────────────

def render_sources(nodes: list, route_kind: str | None = None) -> str:
    """Format retrieved source nodes as a collapsible HTML block.

    Sources are only shown for semantic (Path 1) queries.  Structured (Path 2)
    queries synthesise their answer from the local JSON bundle rather than raw
    document chunks, so there are no meaningful chunk-level sources to display.
    """
    if route_kind == "structured":
        return (
            "<div style='max-height:420px;overflow-y:auto'>"
            "<p style='margin:0 0 8px 0;font-size:0.9em;color:#4a5568'>"
            "📊 <strong>Path 2 – Structured extraction</strong>: answer built "
            "from the structured items bundle (decisions / rules / warnings / …). "
            "No raw document chunks to display.</p>"
            "</div>"
        )

    route_html = (
        "<p style='margin:0 0 8px 0;font-size:0.9em;color:#4a5568'>"
        "🔎 <strong>Path 1 – Semantic vector search</strong></p>"
    ) if route_kind == "semantic" else ""

    if not nodes:
        return (
            "<div style='max-height:420px;overflow-y:auto'>"
            + route_html
            + "<p style='color:#888'>No sources retrieved.</p>"
            + "</div>"
        )

    rows = []
    for i, node in enumerate(nodes, 1):
        meta  = node.metadata
        score = f"{node.score:.3f}" if node.score is not None else "–"
        tool  = meta.get("tool", "?")
        fname = meta.get("file_name", "?")
        rel   = meta.get("relative_path", "")
        date  = meta.get("last_modified_date", "")

        content = node.get_content()
        snippet = (content[:300] + " …") if len(content) > 300 else content
        snippet = (
            snippet.replace("&", "&amp;")
                   .replace("<", "&lt;")
                   .replace(">", "&gt;")
        )

        rows.append(
            f"<details style='margin:6px 0;border:1px solid #ddd;"
            f"border-radius:6px;padding:4px 8px'>"
            f"<summary style='cursor:pointer;font-weight:600'>"
            f"[{i}] {fname}"
            f"&nbsp;·&nbsp;🛠 {tool}"
            f"&nbsp;·&nbsp;📅 {date}"
            f"&nbsp;·&nbsp;score&nbsp;{score}"
            f"</summary>"
            f"<pre style='white-space:pre-wrap;font-size:0.78em;"
            f"background:#f8f8f8;padding:6px;border-radius:4px;margin:4px 0'>"
            f"{snippet}</pre>"
            f"<small style='color:#777'>{rel}</small>"
            f"</details>"
        )

    return (
        "<div style='max-height:420px;overflow-y:auto'>"
        + route_html
        + "<strong>📚 Retrieved sources</strong><hr style='margin:4px 0'/>"
        + "".join(rows)
        + "</div>"
    )


# ── Event handlers ────────────────────────────────────────────────────────

def handle_chat(
    message: str,
    history: list,
    tool_filter: str,
    date_from: str,
    date_to: str,
    use_rerank: bool,
) -> tuple[list, str]:
    result = run_chat_workflow(
        engine,
        message,
        history,
        tool_filter,
        date_from,
        date_to,
        use_rerank,
    )

    if result.outcome == "empty_input":
        return history, ""

    if result.outcome == "index_not_ready":
        return result.history, render_sources([], None)

    if result.outcome == "rag_error":
        return result.history, render_sources([], None)

    return result.history, render_sources(
        result.state.source_nodes,
        result.state.route_kind,
    )


def handle_clear_chat() -> tuple[list, str]:
    engine.reset_chat()
    return [], render_sources([], None)


def handle_scan(
    scan_paths_str: str,
    progress: gr.Progress = gr.Progress(),
) -> tuple[pd.DataFrame, str]:
    empty_df = pd.DataFrame(columns=["File", "Tool", "Modified", "Size (KB)", "Path"])

    paths = [p.strip() for p in scan_paths_str.splitlines() if p.strip()]
    if not paths:
        return empty_df, "⚠️ No paths entered."

    progress(0.5, desc="Scanning directories…")
    files = scan_directories(paths)

    if not files:
        progress(1.0)
        return empty_df, "⚠️ No `.md` files found in the specified paths."

    df = pd.DataFrame([
        {
            "File":      f["file_name"],
            "Tool":      f["tool"],
            "Modified":  f["last_modified_date"],
            "Size (KB)": round(f["size_bytes"] / 1024, 2),
            "Path":      f["relative_path"],
        }
        for f in files
    ])

    summary = files_summary(files)
    summary_str = "  |  ".join(f"{t}: **{c}**" for t, c in sorted(summary.items()))
    progress(1.0)
    return df, f"✅ Found **{len(files)}** files —  {summary_str}"


def handle_index(
    scan_paths_str: str,
    progress: gr.Progress = gr.Progress(),
) -> str:
    paths = [p.strip() for p in scan_paths_str.splitlines() if p.strip()]
    if not paths:
        return "⚠️ No paths entered."

    if not config.COHERE_API_KEY or not config.PINECONE_API_KEY:
        return (
            "❌ **Missing API keys.**\n\n"
            "Set `COHERE_API_KEY` and `PINECONE_API_KEY` in your `.env` file "
            "and restart the app."
        )

    progress(0.05, desc="Scanning files…")
    files = scan_directories(paths)
    if not files:
        return "⚠️ No `.md` files found in the specified paths."

    progress(0.15, desc=f"Found {len(files)} files — generating embeddings…")
    try:
        stats = index_files(files)
    except Exception as exc:
        return f"❌ Indexing failed:\n```\n{exc}\n```"

    progress(0.95, desc="Reloading engine…")
    try:
        engine.load()
    except Exception as exc:
        return (
            f"⚠️ Files indexed ({stats['files']} files / {stats['chunks']} chunks) "
            f"but engine reload failed:\n```\n{exc}\n```"
        )

    extract_note = ""
    if config.ENABLE_STRUCT_EXTRACTION:
        progress(0.97, desc="Extracting structured items (decisions, rules, …)…")
        try:
            ex = extract_files_to_bundle(files, Path(config.STRUCTURED_DATA_PATH))
            extract_note = (
                f"\n- Structured items extracted: **{ex['items']}** rows "
                f"from **{ex['files']}** files → `{config.STRUCTURED_DATA_PATH}`\n"
            )
        except Exception as exc:
            extract_note = (
                f"\n- ⚠️ Structured extraction failed (vector index still OK): "
                f"`{exc}`\n"
            )

    progress(1.0)
    return (
        f"✅ **Indexing complete!**\n\n"
        f"- Files indexed: **{stats['files']}**\n"
        f"- Chunks stored: **{stats['chunks']}**"
        f"{extract_note}\n"
        f"Switch to the **💬 Chat** tab to start asking questions."
    )
