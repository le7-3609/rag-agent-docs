# 01 — How Agentic Tools Document Their Work

## The Big Idea

Every agentic coding tool has its own "memory system" — a set of Markdown files it reads before starting work and updates as it goes. These files are the AI's working memory: its context, its plans, and its self-generated notes.

The tools keep these files in well-known paths so they don't interfere with each other. You can literally run Cursor and Claude Code on the same codebase simultaneously, and each reads only its own files.

---

## Tool-by-Tool File Map

### Cursor
```
.cursor/
├── rules           ← global coding rules (replaces old .cursorrules)
└── notes/          ← session-specific notes, worklogs, action plans
```
Cursor writes `WORKLOG.md`, `ACTION_PLAN_*.md`, `IMPROVEMENT_SUMMARY_*.md` and similar. These follow the session lifecycle: *what exists → what I plan to do → what I did → what's left*.

### Claude Code (Anthropic)
```
CLAUDE.md           ← project root (highest priority, always read first)
.claude/
└── commands/       ← custom slash commands  
```
`CLAUDE.md` is the single most important file. Claude reads it before *every task*. Developers are expected to keep it accurate. It typically contains: tech stack, naming conventions, special components that must not be touched, DB schema history.

### Kiro (Amazon)
```
.kiro/
├── specs/          ← feature specifications written as structured Markdown
├── steering/       ← standing instructions (like CLAUDE.md but multi-file)
└── hooks/          ← lifecycle hooks (pre/post task actions)
```
Kiro's `specs/` folder is distinctive: Kiro writes a complete feature spec *before* it writes code, including requirements, success criteria, and implementation tasks. These specs become a permanent record of design decisions.

### GitHub Copilot (VS Code extension)
```
.github/
└── copilot-instructions.md    ← single file, read by Copilot in every chat
```
Copilot's memory is intentionally minimal — one flat file. It's meant to be written and maintained by humans. Contents typically: stack summary, code style rules, security guidelines, known constraints the AI should respect.

### Windsurf (Codeium)
```
.windsurf/
└── rules.md        ← project-level rules (similar to .cursorrules)
```
Windsurf rules are workflow-oriented: "always run tests before commit", "after schema change regenerate the Prisma client", etc. They also record ADRs (Architecture Decision Records) inline.

### Aider
```
.aider.conf.yml     ← configuration
CONVENTIONS.md      ← human-written conventions the model should follow
```
Aider is convention-file-driven rather than session-note-driven. It doesn't usually write its own notes; the developer writes the convention file.

### Cline / Roo Code
```
.clinerules         ← project rules (plain text or Markdown)
.roorules           ← same for Roo Code
```
Similar to Copilot instructions — brief, human-maintained files that constrain AI behaviour.

---

## What These Files Typically Contain

Most files across all tools contain some mix of:

| Category | Examples |
|---|---|
| **Architecture decisions** | "We use Tailwind `rtl:` variant — never hard-code `text-left`" |
| **DB schema history** | "Added `discount_price` column Dec 2025; removed `old_category`" |
| **Risk flags** | "`PaymentProcessor.tsx` is PCI-sensitive — mandatory security review for any change" |
| **Technical limitations** | "PostgreSQL full-text search doesn't stem Hebrew — use fuse.js" |
| **Design standards** | "Primary colour: Indigo-600 `#4F46E5`" |
| **Worklogs** | "2026-03-16: fixed SVG export; zoom controls not yet implemented" |
| **Action plans** | Numbered pre-implementation plans with done/not-done checkboxes |
| **Improvement notes** | What worked, what still needs work |

---

## Why RAG Is the Right Tool for This

These files are:
- **Scattered** — across many folders and tools
- **Overlapping** — multiple tools write about the same topic (e.g., all mention the RTL requirement)
- **Evolving** — the worklog from March and the spec from November may say different things
- **Too long** to read manually when you just want a quick answer

RAG (Retrieval-Augmented Generation) lets you treat all of them as a single searchable knowledge base and ask cross-cutting questions that span multiple files and multiple tools.
