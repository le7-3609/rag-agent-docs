# Cursor Agent Instructions — ShopEasy Platform

## Project Context

**ShopEasy** is a full-stack e-commerce platform built with:
- **Frontend:** React 18 + TypeScript + Tailwind CSS + Vite
- **Backend:** Node.js 20 + Express + Prisma ORM
- **Database:** PostgreSQL 15
- **Auth:** JWT (access + refresh tokens)
- **Storage:** AWS S3 (product images)

---

## Design System

### Color Palette
- **Primary:** `#4F46E5` — Indigo-600 (buttons, links, highlights)
- **Primary dark:** `#3730A3` — Indigo-800 (hover states)
- **Secondary:** `#7C3AED` — Violet-600 (badges, tags)
- **Background:** `#F9FAFB` — Gray-50 (page background)
- **Surface:** `#FFFFFF` — White (card backgrounds)
- **Text primary:** `#111827` — Gray-900
- **Text secondary:** `#6B7280` — Gray-500
- **Error:** `#DC2626` — Red-600
- **Success:** `#16A34A` — Green-600

All color decisions were approved in the design review on 2025-11-03.

### Typography
- Body: `Inter`, 14 px / 16 px
- Headings: `Inter`, 700 weight
- Code snippets: `JetBrains Mono`

---

## Interface Languages

The UI must support **three languages**:
1. **Hebrew** (`he`) — default locale; RTL layout required
2. **English** (`en`) — LTR layout
3. **Arabic** (`ar`) — RTL layout required

Translation keys are managed with `i18next`. All new UI strings MUST be added to
`public/locales/{he,en,ar}/translation.json` before committing.

---

## RTL / LTR Policy

- Use `dir="auto"` on all dynamic-content containers (product titles, descriptions).
- Use Tailwind's `rtl:` variant for mirrored positioning (e.g., `rtl:pl-4 ltr:pr-4`).
- The `<html>` `dir` attribute is set dynamically by the i18n provider.
- **Never hard-code `text-left` or `margin-left`** in shared components.

---

## File & Folder Conventions

```
src/
  components/      shared UI components
  pages/           route-level page components
  hooks/           custom React hooks
  api/             Axios client + endpoint definitions
  store/           Zustand global state
  utils/           pure helpers
  locales/         i18n translation files
server/
  routes/          Express routers
  middleware/      auth, validation, error handling
  services/        business logic
  prisma/          schema + migrations
```

---

## Code Style

- ESLint + Prettier enforced via pre-commit hooks.
- React components: functional + hooks only — no class components.
- Async patterns: `async/await`; avoid raw `.then()` chains.
- Error boundaries wrapping all major page sections.
- All API responses typed with Zod schemas.
