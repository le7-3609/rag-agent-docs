# Claude Code — ShopEasy Project Context

This file tells Claude Code everything it needs to know before modifying this codebase.

---

## Project Overview

ShopEasy is a multilingual, RTL-capable e-commerce platform.
**Tech stack:** React · Node.js · PostgreSQL · Prisma · Tailwind CSS · AWS S3

---

## RTL Policy (Critical — Read Before Touching UI)

All interface components MUST support bidirectional text. This is a hard requirement
because the **default language is Hebrew** (RTL).

Rules:
- Use `dir="auto"` on elements that render user-generated content.
- Use Tailwind's `rtl:` / `ltr:` variants — **never** plain `left-*` / `right-*` classes.
- Test every new component in both Hebrew and English before marking a task done.
- The `useLocale()` hook returns `{ locale, dir }` — use `dir` for conditional logic.

---

## Sensitive / High-Risk Components

The following components require extra care. Any modification must be reviewed by
a senior developer and include a full regression test run:

### `PaymentProcessor` (`src/components/PaymentProcessor.tsx`)
- Handles credit-card tokenisation via the Stripe SDK.
- **Never log payment data** — no `console.log`, no Sentry breadcrumbs with card details.
- The component intentionally does not use React state for card numbers to avoid
  rendering sensitive values in dev tools.
- Changes require PCI DSS review before deployment.

### `AuthMiddleware` (`server/middleware/auth.ts`)
- Manages JWT access-token validation and silent refresh via the refresh-token cookie.
- The refresh logic is timing-sensitive: do not add `await` calls inside the
  `refreshIfNeeded()` function without understanding the race-condition guard.
- Any change to token expiry constants must be coordinated with the mobile team.

---

## Database Changes Log

### December 2025 (current sprint)

**Added columns:**
- `users.last_login_at` — `TIMESTAMP WITH TIME ZONE`, nullable, default `NULL`
- `products.discount_price` — `DECIMAL(10,2)`, nullable (NULL = no discount)

**Removed columns:**
- `products.old_category` — deprecated string column (migrated to FK)

**New indexes:**
- `idx_products_seller_id` on `products(seller_id)` — fixes slow seller dashboard queries
- `idx_orders_user_id_status` on `orders(user_id, status)` — composite for order history page

**Schema as of December 2025:**

```sql
-- users
CREATE TABLE users (
  id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email           VARCHAR(255) UNIQUE NOT NULL,
  hashed_password VARCHAR(255) NOT NULL,
  role            user_role NOT NULL DEFAULT 'customer',  -- ENUM: admin, customer, seller
  created_at      TIMESTAMP WITH TIME ZONE DEFAULT now(),
  last_login_at   TIMESTAMP WITH TIME ZONE  -- ADDED Dec 2025
);

-- products
CREATE TABLE products (
  id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  title          VARCHAR(500) NOT NULL,
  description    TEXT,
  price          DECIMAL(10,2) NOT NULL,
  discount_price DECIMAL(10,2),              -- ADDED Dec 2025 (nullable)
  stock_quantity INTEGER NOT NULL DEFAULT 0,
  seller_id      UUID REFERENCES users(id),
  category_id    UUID REFERENCES categories(id),
  created_at     TIMESTAMP WITH TIME ZONE DEFAULT now(),
  updated_at     TIMESTAMP WITH TIME ZONE DEFAULT now()
  -- old_category VARCHAR(100) REMOVED Dec 2025
);
```

---

## Known Technical Limitations

1. **Hebrew full-text search:** PostgreSQL's built-in `tsvector` does not support
   Hebrew stemming. Current workaround: client-side `fuse.js` fuzzy search on
   pre-fetched results. A proper solution using Elasticsearch is on the 2026 roadmap.

2. **Pinecone free-tier vector limit:** The Pinecone starter plan caps at 100 000
   vectors. With the current embedding strategy (~4 chunks per product description)
   we approach the limit at ~25 000 products. If the catalogue grows beyond that,
   the team must migrate to a paid plan or implement namespace sharding.

3. **Cohere API rate limits:** The trial/starter Cohere plan allows 40 embed requests
   per minute. Bulk re-indexing must use batching with a 1.5 s delay between batches.
   See `scripts/reindex.ts` for the reference implementation.

4. **Mobile Safari RTL bug:** Flexbox `gap` does not mirror correctly in RTL mode on
   iOS 16 and earlier. Use `space-x-*` with the `rtl:space-x-reverse` utility instead.

5. **Image CDN cold start:** The first request to a new CloudFront distribution takes
   up to 8 seconds. Do not set image loading timeouts below 10 s.
