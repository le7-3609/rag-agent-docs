"""
ui.py ― Assembles the Gradio Blocks UI from its three tabs.

Imports handlers for event wiring; exports `demo` and launch settings.
"""

import inspect

import gradio as gr

from handlers import (
    startup_status,
    handle_chat,
    handle_clear_chat,
    handle_scan,
    handle_index,
)

# ── Theme / style ─────────────────────────────────────────────────────────

THEME = gr.themes.Soft(primary_hue="indigo", secondary_hue="violet")

CSS = """
    .sources-panel { max-height:440px; overflow-y:auto; }
    footer { display:none !important; }
"""

# ── Constants ─────────────────────────────────────────────────────────────

TOOL_CHOICES = [
    "All", "cursor", "claude", "kiro", "copilot",
    "aider", "windsurf", "cline", "roo-code", "continue", "other",
]

EXAMPLE_QUESTIONS = [
    "What is the main color chosen for the design of the system?",
    "Into which languages was it decided to translate the interface captions?",
    "What DB fields have been added or removed recently?",
    "Is there a consistent RTL guideline across the documents?",
    "Which component has been flagged as sensitive or problematic?",
    "Is there a technical limitation repeated in multiple documents?",
]


# ── Tab builders ──────────────────────────────────────────────────────────

def build_chat_tab() -> None:
    """Construct the 💬 Chat tab and wire its events."""
    with gr.Tab("💬 Chat"):
        gr.Markdown(value=startup_status)

        with gr.Row():
            # Left: conversation + examples
            with gr.Column(scale=3):
                # Gradio 6 dropped Chatbot(type=...); older versions need
                # type="messages" for {"role","content"} history (see handlers).
                _cb_kw = dict(
                    label="Conversation",
                    height=460,
                    show_label=False,
                )
                if "type" in inspect.signature(gr.Chatbot.__init__).parameters:
                    _cb_kw["type"] = "messages"
                chatbot = gr.Chatbot(**_cb_kw)
                with gr.Row():
                    msg_box = gr.Textbox(
                        placeholder="Ask anything about your agentic coding docs…",
                        show_label=False,
                        scale=5,
                        lines=1,
                    )
                    send_btn = gr.Button("Send ▶", variant="primary", scale=1)
                clear_btn = gr.Button("🗑 Clear conversation", size="sm")

                gr.Markdown("#### 💡 Example questions")
                gr.Examples(examples=EXAMPLE_QUESTIONS, inputs=msg_box, label="")

            # Right: filters + sources
            with gr.Column(scale=2):
                gr.Markdown("### 🔍 Filters")
                tool_dd = gr.Dropdown(
                    choices=TOOL_CHOICES,
                    value="All",
                    label="Filter by tool",
                    info="Restrict retrieval to one agentic tool's docs",
                )
                date_from_box = gr.Textbox(label="Modified after",  placeholder="YYYY-MM-DD")
                date_to_box   = gr.Textbox(label="Modified before", placeholder="YYYY-MM-DD")
                rerank_cb = gr.Checkbox(
                    value=True,
                    label="Enable Cohere reranking",
                    info="Rerank top-K results for higher precision",
                )
                gr.Markdown(
                    "<small>⚠️ Changing filters creates a new retrieval "
                    "context and resets the conversation memory.</small>"
                )

                gr.Markdown("### 📚 Sources")
                sources_html = gr.HTML(elem_classes=["sources-panel"])

        # Wire events
        _inputs  = [msg_box, chatbot, tool_dd, date_from_box, date_to_box, rerank_cb]
        _outputs = [chatbot, sources_html]

        send_btn.click(handle_chat, inputs=_inputs, outputs=_outputs).then(
            lambda: gr.update(value=""), outputs=msg_box
        )
        msg_box.submit(handle_chat, inputs=_inputs, outputs=_outputs).then(
            lambda: gr.update(value=""), outputs=msg_box
        )
        clear_btn.click(handle_clear_chat, outputs=[chatbot, sources_html])


def build_index_tab() -> None:
    """Construct the 📂 Index Files tab and wire its events."""
    with gr.Tab("📂 Index Files"):
        gr.Markdown(
            """
            Enter the directories to scan (one path per line).
            The scanner recursively finds all `.md` files and detects
            which agentic tool each file belongs to.

            **Tip:** use the **sample_docs** folder bundled with this project
            to test without a real codebase.
            """
        )
        with gr.Row():
            with gr.Column():
                paths_box = gr.Textbox(
                    label="Directories to scan",
                    placeholder="C:\\Users\\you\\my-project\nsample_docs",
                    lines=5,
                    info="One absolute (or relative) path per line",
                )
                with gr.Row():
                    scan_btn  = gr.Button("🔍 Preview files", variant="secondary")
                    index_btn = gr.Button("⚡ Index files",   variant="primary")

                scan_status  = gr.Markdown()
                index_status = gr.Markdown()
                files_df = gr.Dataframe(
                    headers=["File", "Tool", "Modified", "Size (KB)", "Path"],
                    label="Discovered files",
                    interactive=False,
                    wrap=True,
                )

        scan_btn.click(handle_scan,  inputs=paths_box, outputs=[files_df, scan_status])
        index_btn.click(handle_index, inputs=paths_box, outputs=index_status)


def build_about_tab() -> None:
    """Construct the ℹ️ About tab (static content)."""
    with gr.Tab("ℹ️ About"):
        gr.Markdown(
            """
            ## How it works

            | Step | What happens |
            |------|-------------|
            | **1 Scan** | The app walks the directories you specify and finds `.md` files. Each file is tagged with the agentic tool it belongs to (Cursor, Claude Code, Kiro, Copilot, Aider, Windsurf, Cline …) based on its path. |
            | **2 Chunk** | Files are split into overlapping chunks (`SentenceSplitter`, 512 tokens, 64-token overlap) so long documents don't exceed the embedding model's window. |
            | **3 Embed** | Each chunk is embedded with **Cohere `embed-english-v3.0`** (`input_type="search_document"`, 1 024 dims). |
            | **4 Store** | Vectors + rich metadata (tool, file name, modification date) are upserted into a **Pinecone serverless index** via cosine similarity. |
            | **5 Retrieve** | At query time the question is embedded (`input_type="search_query"`) and top-K nearest neighbours are fetched from Pinecone. Metadata filters (tool, date range) are applied server-side. |
            | **6 Rerank** | Results are optionally reranked with **Cohere `rerank-english-v3.0`**, keeping the best RERANK_TOP_N chunks. |
            | **7 Generate** | **Cohere Command** (default `command-r-plus-08-2024`, overridable via `COHERE_LLM_MODEL`) synthesises a grounded answer from the retrieved context. For multi-turn conversations the chat engine (LlamaIndex `condense_plus_context` mode) first condenses the running dialogue into a standalone query before retrieval. |

            ## Environment variables

            | Variable | Required | Default | Description |
            |---|---|---|---|
            | `COHERE_API_KEY` | ✅ | — | Cohere API key |
            | `PINECONE_API_KEY` | ✅ | — | Pinecone API key |
            | `PINECONE_INDEX_NAME` | | `rag-agent-docs` | Pinecone index name |
            | `PINECONE_CLOUD` | | `aws` | Cloud provider |
            | `PINECONE_REGION` | | `us-east-1` | Pinecone region |

            ## Stack

            `LlamaIndex` · `Cohere` · `Pinecone` · `Gradio`
            """
        )


# ── Assemble the full app ─────────────────────────────────────────────────

with gr.Blocks(title="RAG Agent Docs Explorer") as demo:
    gr.Markdown(
        """
        # 🤖 RAG Agent Docs Explorer
        **Unified knowledge layer over your agentic coding tool documentation**
        *(Cursor · Claude Code · Kiro · GitHub Copilot · Aider · Windsurf · Cline …)*
        """
    )
    with gr.Tabs():
        build_chat_tab()
        build_index_tab()
        build_about_tab()
