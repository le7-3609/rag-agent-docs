# 00 — Project Overview

## What This Project Is

Agentic coding tools — Cursor, Claude Code, Kiro, GitHub Copilot, Windsurf, Aider, Cline, and others — all manage their own private documentation while they work. They write notes, plans, action logs, schema changes, and design decisions into Markdown files and stash them in their own hidden folders (`.cursor/`, `.claude/`, `.kiro/`, `.github/`, `.windsurf/`, etc.).

**The problem:** developers rarely read these files deeply. The AI writes them; the AI reads them. The human is often out of the loop.

**This project is a bridge.** It:
1. Scans all `.md` files created by every tool across your project.
2. Embeds them into a unified vector knowledge base (Pinecone).
3. Lets you query that knowledge base in plain English using a chat interface (Gradio).

You get answers like:
- *"What DB fields were added this month?"*
- *"Which component was flagged as sensitive?"*
- *"Is there a consistent RTL guideline across the project?"*
- *"What technical limitations keep coming up in multiple documents?"*

## Why This Matters

| Audience | Benefit |
|---|---|
| You (the developer) | Understand what the AI tools *actually decided* and *why* |
| New teammates | Get up to speed on project conventions and history in minutes |
| Tech leads | Audit AI-generated decisions without reading every file manually |
| Everyone | Stop being surprised by what the AI changed or assumed |

## Documents in `.github/` (this folder)

| File | What it explains |
|---|---|
| `00_PROJECT_OVERVIEW.md` | ← you are here |
| `01_HOW_AGENTIC_TOOLS_DOCUMENT.md` | What files each tool creates and why |
| `02_RAG_PIPELINE.md` | Step-by-step walkthrough of the full RAG architecture |
| `03_CODE_WALKTHROUGH.md` | Which Python file does what, and how they connect |
| `04_CANVAS_CONVO_CASE_STUDY.md` | Real example: what Cursor and Claude wrote in a real project |
