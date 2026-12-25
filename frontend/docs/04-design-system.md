# Design system and style conventions

This document, [`tailwind.config.ts`](../tailwind.config.ts), and [`src/app/globals.css`](../src/app/globals.css) are the **single source** for color and typography. Prefer **semantic tokens** in new pages and components; avoid scattering raw `gray-*` / `blue-*` unless status semantics require separate colors (e.g. evaluation badges).

## 1. Color tokens (Tailwind `theme.extend.colors`)

| Token | Meaning | Typical use |
|-------|---------|-------------|
| `ink` | Primary text | Headings, body, emphasis labels |
| `muted` | Secondary text | Hints, placeholders, meta |
| `canvas` | Canvas background (CSS variable) | With `--background` |
| `surface` | Card/panel background | Content areas, modals, sidebar |
| `surface-muted` | Light section background | List hover, secondary panels, upload zones |
| `border` | Borders and dividers | `border-*`, `divide-*` |
| `accent` | Brand primary (teal-green) | Primary buttons, links, selected, focus ring |
| `accent-hover` | Primary hover | `hover:bg-accent-hover` |
| `accent-muted` | Light primary background | Selected rows, hints, icon backgrounds |

On **`accent`** backgrounds use **`text-surface`** (`surface` is `#ffffff`) for contrast; prefer over `text-white` for token consistency.

## 2. Typography

| Token | Use |
|-------|-----|
| `font-display` (Fraunces) | Product name, some titles (e.g. “Dashboard”, RAG options header) |
| `font-sans` / default body (IBM Plex Sans) | Body, forms, lists |

Root layout: [`src/app/layout.tsx`](../src/app/layout.tsx).

## 3. Components and pages

- **Primary action**: `bg-accent text-surface hover:bg-accent-hover`; disabled: `disabled:bg-border` or `disabled:opacity-50`.
- **Secondary / ghost**: `border border-border bg-surface-muted text-ink hover:bg-surface-muted`.
- **Input focus**: `focus:border-accent focus:ring-2 focus:ring-accent/30` (or equivalent `focus:ring-accent`).
- **Destructive**: keep `red-*` (delete, error Toast), distinct from brand.
- **Evaluation / task status**: [`EvaluationStatusBadge`](../src/components/EvaluationStatusBadge.tsx) amber, sky, emerald, rose—do not remap to `accent`.
- **Chat**: user bubble `bg-accent text-surface`; assistant `bg-surface border-border`; citation links `text-accent`.

## 4. Background and motion (globals.css)

- `body` uses low-contrast layered radial gradients aligned with `accent`.
- List entrance: parent `stagger-reveal`, children staggered `fade-in`.
- Scrollbar: `.scrollbar-thin` thumb aligned with `border` (`#e4e2dd`).
- **Markdown** (`.md-content`): body `ink`; inline code bg `#f1f0ed` (`surface-muted`); links and blockquote accent hex (matches token).

## 5. Maintenance and batch replace

- Batch migrations: [`scripts/unify-design-tokens.mjs`](../scripts/unify-design-tokens.mjs) (`npm run unify-tokens`). **Diff before merge** to avoid overwriting status-specific classes.
- **frontend-design** skill: avoid Inter/Roboto + default blue/purple stacks; this project uses warm gray base + teal-green primary via tokens.

## 6. Related files

| File | Description |
|------|-------------|
| `tailwind.config.ts` | Color and `fontFamily` extensions |
| `src/app/globals.css` | CSS variables, `body` background, animation utilities |
| `src/app/dashboard/layout.tsx` | Dashboard shell sidebar/header (token examples) |