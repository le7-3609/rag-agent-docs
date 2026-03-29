# 04 — Case Study: canvas-convo

This document analyses the actual Markdown files created by **Cursor** and used by **GitHub Copilot** in the `canvas-convo` project — a real Python desktop drawing board app. It shows exactly what each tool writes, how their documentation styles differ, and what questions our RAG system can answer from them.

---

## Project Summary

**canvas-convo** is a desktop drawing board written in Python (PySide6).
It lets users draw shapes manually or generate scenes using a Gemini AI prompt.

```
Tech stack:
  Frontend: PySide6 (QGraphicsScene / QGraphicsView)
  AI:       Google GenAI SDK → Gemini generateContent
  Config:   python-dotenv + .env
  Export:   PNG / JPG (raster) + SVG (vector)
```

---

## Files Created by Each Tool

```
canvas-convo/
├── .cursor/
│   ├── FINAL_STAGE_GUIDELINES.md        ← Cursor's project vision + quality gates
│   └── notes/
│       ├── WORKLOG.md                   ← Running session log
│       ├── ACTION_PLAN_2026-03-16.md    ← Pre-implementation plan (a "task spec")
│       └── IMPROVEMENT_SUMMARY_2026-03-16.md ← Post-implementation notes
│
└── .github/
    ├── WORKLOG.md                       ← Mirrored / continued worklog
    ├── ACTION_PLAN_2026-03-16.md        ← Same action plan, stored in .github/
    ├── IMPROVEMENT_SUMMARY_2026-03-16.md← Improvement summary
    └── FINAL_STAGE_GUIDELINES.md        ← Final stage guide (also mirrored here)
```

Cursor in this project effectively wrote **two mirrored sets** of notes — in `.cursor/notes/` and `.github/`. This is unusual but shows that the same session can populate multiple tool folders.

---

## What Cursor Actually Wrote

### The Worklog Pattern

Cursor followed a consistent entry structure:

```
### DATE — session title

#### What exists
[factual summary of current state]

#### Errors observed
[startup errors, mismatches]

#### Changes made
[concrete list of what was done]

#### Current gaps to address next
[explicit backlog for next session]
```

This structure is very useful for RAG: every session is timestamped, the "current gaps" section is a mini roadmap, and the "errors observed" section is a diagnostic log.

**Sample entry (real, from WORKLOG.md, 2026-03-16):**
> - **404 NOT_FOUND (model unsupported / wrong API version)**:
>   - Example: `gemini-1.5-flash` reported as "not found for API version v1beta".
>   - Cause: hardcoded/hand-entered model names can be invalid for the current endpoint/version.
>   - Fix: call **ListModels** and only present models that support **generateContent**.

### The Action Plan Pattern

Before implementing anything, Cursor wrote a formal action plan:

```markdown
## Goal
[one paragraph]

## Planned Actions (pre-implementation)
1. Baseline diagnostics
2. Manual editing panel redesign
   - sub-bullet details
3. Shape rendering/data extensions
...

## Success Criteria
- App remains runnable with no new IDE errors.
- ...

## Execution Log
- [START] Action 2: ...
- [DONE] Action 2: ...
```

This is a self-documenting execution model: the plan is written first, then annotated with `[START]` / `[DONE]` as implementation proceeds. The file becomes a permanent record of what was planned vs. what actually happened.

### The Final Stage Guidelines Pattern

A higher-level document that captures **project-level standards** (not session-specific):

```markdown
## Product Vision
## UX and Visual Standards
## Functional Standards    ← shape model spec, export requirements
## Error Monitoring and Reliability
## Code Quality Standards
## Testing and Validation Gate
## Release Readiness Checklist
```

---

## What Questions Our RAG System Can Answer About canvas-convo

Index `sample_docs/` (or the actual canvas-convo project folder at `C:\Users\e0527\Downloads\git downloads\canvas-convo`) and try these:

| Question | Where the answer lives |
|---|---|
| *"What framework is used for the UI?"* | WORKLOG.md: "Python + PySide6; canvas is QGraphicsScene/QGraphicsView" |
| *"What was the Gemini 404 error about?"* | WORKLOG.md: model names invalid for API version v1beta |
| *"What are the export formats?"* | README.md + FINAL_STAGE_GUIDELINES.md: PNG, JPG (raster) + SVG |
| *"What UX improvements are still pending?"* | IMPROVEMENT_SUMMARY: chat bubbles, undo/redo, grid/snap |
| *"What does the shape model support?"* | FINAL_STAGE_GUIDELINES.md: `type, x, y, width, height, fill, stroke, stroke_width, rotation, opacity, stroke_style` |
| *"Were there any IDE errors after the last session?"* | IMPROVEMENT_SUMMARY: "IDE error scan: **no errors found**" |
| *"What is the release checklist?"* | FINAL_STAGE_GUIDELINES.md: 4-point checklist |

---

## Cursor vs. Copilot — Documentation Style Comparison

| Aspect | Cursor | Copilot (copilot-instructions.md) |
|---|---|---|
| **Written by** | The AI itself (auto-generated during session) | Typically written/maintained by the developer |
| **Format** | Session logs, action plans, improvement summaries | Standing rules + constraints |
| **Time dimension** | Timestamped entries — evolves over time | Usually static / versioned by commit |
| **Content** | What I did, what I found, what's next | What you should always do / never do |
| **Length** | Long (running log growing each session) | Short (dense, prioritised rules) |
| **Useful for RAG when asking…** | "What changed on date X?" / "What errors were seen?" | "What are the coding conventions?" / "What must I never do?" |

---

## Key Insight for This Project

When you run our RAG system against canvas-convo, it can answer questions like:

> *"What technical issues has Cursor encountered and what were the fixes?"*

Because the answer is spread across `WORKLOG.md` (the 404 model error, the quota error), `ACTION_PLAN` (the planned diagnostic pass), and `IMPROVEMENT_SUMMARY` (what was actually fixed), the RAG system synthesises a complete answer that no single file contains alone.

This is the core value proposition: **the whole is more than the sum of its parts**.
