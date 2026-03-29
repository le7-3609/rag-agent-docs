"""
app.py - Entry point. Imports the assembled Gradio app and launches it.

Structure
---------
  config.py    <- constants & env vars
  scanner.py   <- discover .md files
  indexer.py   <- chunk + embed + upsert into Pinecone
  engine.py    <- RAG query / chat engine
  handlers.py  <- engine singleton + Gradio event handlers
  ui.py        <- Gradio Blocks layout (tabs, wiring)
  app.py       <- launch (you are here)
"""

from ui import demo, THEME, CSS

if __name__ == "__main__":
    demo.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        theme=THEME,
        css=CSS,
    )
