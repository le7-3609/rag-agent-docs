# GitHub Copilot Instructions — ShopEasy Platform

## Project Summary

ShopEasy is a multilingual (Hebrew, English, Arabic) e-commerce platform.
RTL support is a **first-class requirement** — Hebrew is the default locale.

---

## Coding Standards

### TypeScript
- Strict mode enabled (`"strict": true` in `tsconfig.json`).
- No `any` types — use `unknown` + type guards instead.
- Prefer `interface` for object shapes, `type` for unions / intersections.

### React
- Functional components only; no class components.
- Custom hooks prefix: `use` (e.g., `useCart`, `useLocale`).
- Co-locate a component's styles, types, and tests in the same folder.

### API
- All REST endpoints return `{ success: boolean, data?: T, error?: string }`.
- HTTP status codes: 200 OK, 201 Created, 400 Bad Request, 401, 403, 404, 500.
- Never return stack traces to clients in production.

---

## Testing

- Unit tests: Vitest (frontend) / Jest (backend)
- Component tests: React Testing Library
- E2E: Playwright — Hebrew and English locale smoke tests required for checkout
- Coverage threshold: 70 % lines minimum

---

## Security Guidelines

- **SQL injection:** always use Prisma parameterised queries — no raw string interpolation.
- **XSS:** React escapes JSX by default; use `DOMPurify` before rendering any HTML from `dangerouslySetInnerHTML`.
- **CSRF:** SameSite=Strict cookie + double-submit pattern for state-changing endpoints.
- **Secrets:** never commit API keys — use `.env` + Doppler for secret management.
- **Rate limiting:** `express-rate-limit` on all auth endpoints (10 req/min per IP).

---

## RTL Requirements

RTL is a recurring concern across the entire UI layer:
- Every layout component **must** be tested in Hebrew (RTL) before merge.
- Use the shared `<Container dir={dir}>` wrapper from `src/components/Layout`.
- Tailwind config already sets `rtl: true` — use `rtl:*` variants freely.
- Icon directions (arrows, chevrons) must flip in RTL — use the `useRtlIcon()` hook.

---

## Known Constraints Relevant to Copilot Suggestions

| Constraint | Detail |
|---|---|
| Cohere API rate limit | 40 requests/min on starter plan — avoid generating suggestions that call the embed API in tight loops |
| Pinecone free tier | Max 100 000 vectors — generated code that creates embeddings should batch and count |
| Hebrew text search | PostgreSQL full-text search doesn't handle Hebrew — use fuse.js or filter result sets client-side |
| PaymentProcessor | Do not suggest changes to `src/components/PaymentProcessor.tsx` without a security note |
| Mobile Safari RTL | Avoid `gap` in RTL flex layouts on iOS — use `space-x-*` + `rtl:space-x-reverse` |
