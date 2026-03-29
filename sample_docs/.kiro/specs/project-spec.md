# Kiro Specification — ShopEasy Platform

**Version:** 1.4  
**Last updated:** 2025-12-18  
**Status:** In progress

---

## 1. Product Vision

ShopEasy is a multilingual marketplace that allows sellers to list products and
buyers to browse, filter, and purchase them. The platform must work seamlessly
in Hebrew, English, and Arabic — including full RTL layout support.

---

## 2. Functional Requirements

### 2.1 Authentication
- [ ] Email + password sign-up / sign-in
- [ ] OAuth via Google and Apple
- [ ] Role-based access: `admin`, `seller`, `customer`
- [ ] JWT access tokens (15 min) + HttpOnly refresh-token cookie (7 days)

### 2.2 Product Catalogue
- [ ] Sellers can create, edit, delete products
- [ ] Products have: title, description, price, discount_price, images (up to 10), category, stock
- [ ] Category tree with up to 3 levels of nesting
- [ ] Search with filters: price range, category, in-stock only, rating ≥ N

### 2.3 Cart & Checkout
- [ ] Persistent cart (stored in DB, synced on login)
- [ ] Guest checkout (cart stored in `localStorage`)
- [ ] Payment via Stripe (cards) — **PaymentProcessor component is PCI-sensitive**
- [ ] Order confirmation email via SendGrid

### 2.4 Internationalisation
- [ ] UI language toggle: Hebrew (default), English, Arabic
- [ ] Currency display adapts to locale
- [ ] All string literals managed via i18next translation keys

---

## 3. Non-Functional Requirements

### Performance
- Home page LCP < 2.5 s (desktop), < 4 s (mobile)
- Product search results < 500 ms p95

### Accessibility
- WCAG 2.1 AA compliance
- All interactive elements keyboard-navigable and screen-reader labelled

### Security
- OWASP Top-10 mitigations required
- Stripe PCI DSS SAQ A compliance for card data
- All inputs validated with Zod schemas server-side

---

## 4. Technical Architecture

```
┌─────────────────────────────────────┐
│          Vite + React 18            │  (frontend)
│  Tailwind CSS · i18next · Zustand   │
└────────────────┬────────────────────┘
                 │ HTTPS / REST
┌────────────────▼────────────────────┐
│       Express (Node.js 20)          │  (backend)
│  Prisma ORM · Zod · JWT · S3 SDK   │
└────────────────┬────────────────────┘
                 │
        ┌────────▼────────┐
        │  PostgreSQL 15  │
        └─────────────────┘
```

---

## 5. Open Decisions

| # | Question | Decision | Date |
|---|----------|----------|------|
| 1 | Search engine for Hebrew text? | Defer to 2026 — use client-side fuse.js for now | 2025-11-10 |
| 2 | RTL CSS strategy? | Tailwind `rtl:` variant + `dir="auto"` | 2025-11-03 |
| 3 | Primary UI color? | Indigo-600 (`#4F46E5`) | 2025-11-03 |
| 4 | Notification system? | In-app + email; push notifications deferred | 2025-12-01 |

---

## 6. Risks & Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Pinecone vector limit on free plan | Medium | High | Monitor vector count; plan shard strategy before 80k vectors |
| Hebrew search quality | High | Medium | Use fuse.js short-term; Elasticsearch long-term |
| PaymentProcessor security regression | Low | Critical | Mandatory security review for any change to that component |
| Cohere rate-limiting during bulk operations | Medium | Medium | Batch requests + exponential backoff |
