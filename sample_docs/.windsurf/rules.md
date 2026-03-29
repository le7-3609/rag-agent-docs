# Windsurf Rules — ShopEasy

## Workflow Rules

1. **Always read `CLAUDE.md` in the project root before modifying any existing file.**
2. After any database schema change, regenerate the Prisma client: `npx prisma generate`.
3. After adding translation keys, run `npm run i18n:extract` to verify all locales are complete.
4. Before pushing: `npm run lint && npm run test && npm run build` must all pass.

---

## Architecture Decisions (ADRs)

### ADR-001: Color Scheme
- **Date:** 2025-11-03
- **Decision:** Use Indigo-600 (`#4F46E5`) as the primary brand color across all touchpoints.
- **Rationale:** High contrast ratio (WCAG AA), neutral enough for both RTL and LTR layouts,
  widely supported in Tailwind presets.

### ADR-002: State Management
- **Date:** 2025-11-15
- **Decision:** Zustand for global client state (cart, auth, locale). No Redux.
- **Rationale:** Lighter bundle size, simpler API, easier SSR hydration.

### ADR-003: RTL Strategy
- **Date:** 2025-11-03
- **Decision:** Tailwind `rtl:` variant + dynamic `dir` attribute on `<html>`.
- **Context:** Hebrew is the default locale. Arabic is also RTL. All new components
  must pass RTL visual regression tests in CI.
- **This is a consistent, non-negotiable guideline across the entire project.**

### ADR-004: Image CDN
- **Date:** 2025-11-20
- **Decision:** AWS CloudFront in front of S3. Signed URLs for private seller assets.
- **Note:** CloudFront cold-start latency can be up to 8 s — do not set short timeouts.

---

## Frequently Made Mistakes to Avoid

- Adding `text-left` / `text-right` in shared components (breaks RTL).
- Calling `console.log` inside PaymentProcessor (PCI violation risk).
- Using raw PostgreSQL queries instead of Prisma (SQL injection risk).
- Forgetting to add translation keys in all three locale files (he, en, ar).
- Setting Cohere embed calls in a non-batched loop (hits rate limit instantly).
