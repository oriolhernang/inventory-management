---
name: frontend-design
description: Redesign a Vue 3 application's UI into a modern SaaS-style interface - dark vertical sidebar navigation on the left, slim top bar, design tokens as CSS variables, and polished cards, tables, badges and buttons. Use when asked to redesign, modernize or restyle the app shell or overall look, or to move navigation into a sidebar. Not for building new features or changing data logic.
---

# SaaS-Style Frontend Redesign (Vue 3)

Turns a top-nav Vue 3 app into a polished SaaS layout (think Linear, Vercel, Stripe dashboard) without touching business logic. The redesign is mostly CSS and the app shell; views keep their data loading, filters and i18n exactly as they are.

## Target layout

```
+------------+-------------------------------------------+
| Logo       |  Page title            [Filters ...] [R]  |  <- top bar (sticky)
| Subtitle   +-------------------------------------------+
|            |                                           |
| > Overview |   page content (router-view)              |
|   Inventory|   max-width ~1400px, generous padding     |
|   Orders   |                                           |
|   ...      |                                           |
|            |                                           |
| [Lang]     |                                           |
| [Profile]  |                                           |
+------------+-------------------------------------------+
```

- **Sidebar** (left, fixed, full height, ~248px wide): dark `--sidebar-bg` (slate-900). Logo + subtitle at the top, nav links in the middle, language switcher and profile menu pinned at the bottom.
- **Top bar** (right of the sidebar, sticky): current page title on the left, the global FilterBar on the right or wrapped below on narrow screens. White, 1px bottom border.
- **Content**: light background `--bg`, padding `2rem`, `max-width: 1400px`.
- **Narrow screens (< 1024px)**: sidebar collapses to icons only (~72px). Below 768px it becomes an off-canvas drawer opened by a menu button in the top bar. Implement at least the icons-only state.

## Design tokens

Define once in the global `<style>` of `App.vue` under `:root` and use them everywhere instead of hard-coded hex values:

```css
:root {
  /* Surfaces */
  --bg: #f8fafc;            --surface: #ffffff;       --surface-muted: #f1f5f9;
  --border: #e2e8f0;        --border-strong: #cbd5e1;
  /* Text */
  --text: #0f172a;          --text-secondary: #475569; --text-muted: #64748b;
  /* Sidebar */
  --sidebar-bg: #0f172a;    --sidebar-hover: #1e293b;  --sidebar-active: #1e293b;
  --sidebar-text: #94a3b8;  --sidebar-text-active: #f8fafc; --sidebar-accent: #3b82f6;
  --sidebar-width: 248px;   --sidebar-width-collapsed: 72px;
  /* Brand + status */
  --primary: #2563eb;       --primary-hover: #1d4ed8;  --primary-soft: #eff6ff;
  --success: #059669;       --warning: #ea580c;        --danger: #dc2626;   --info: #2563eb;
  /* Shape */
  --radius-sm: 6px;         --radius: 10px;            --radius-lg: 14px;
  --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.04);
  --shadow: 0 1px 3px rgba(15, 23, 42, 0.06), 0 4px 12px rgba(15, 23, 42, 0.04);
  --topbar-height: 64px;
}
```

Keep the project's existing status colours (green/blue/yellow/red) and slate palette; the tokens just name them.

## Component rules

| Element | Rule |
|---|---|
| Nav link | 40px tall, icon (20px) + label, `--radius-sm`, `--sidebar-text`. Hover: `--sidebar-hover`. Active: `--sidebar-active` background, `--sidebar-text-active` text, 3px `--sidebar-accent` bar on the left edge. |
| Section labels | Optional small uppercase labels in the sidebar (e.g. "Operations", "Analytics") at 11px, `letter-spacing: .08em`. |
| Cards | `--surface`, 1px `--border`, `--radius-lg`, `--shadow-sm`, padding `1.5rem`. Hover lifts only on clickable cards. |
| Stat cards | Label 12px uppercase muted; value 28-32px bold; same card shell. |
| Tables | Header 12px uppercase `--text-muted` on `--surface-muted`; rows 1px `--border` separators; row hover `--surface-muted`; numbers right-aligned with `font-variant-numeric: tabular-nums`. |
| Badges | Pill shape (`border-radius: 999px`), 12px, soft background + darker text of the same hue. |
| Buttons | Primary: `--primary` fill, white text, `--radius-sm`, 36-40px tall. Secondary: white with `--border`. Visible `:focus-visible` ring (2px `--primary` offset 2px). |
| Inputs/selects | 36px tall, `--border`, `--radius-sm`, focus ring as buttons. |
| Typography | System/Inter stack already in place. Page title 24px/700; card title 16px/600; body 14px. |

## Icons

- Use small inline SVG line icons (24x24 viewBox, `stroke="currentColor"`, `stroke-width="1.75"`, `fill="none"`). No new npm dependencies and no emojis.
- Put them in one component, e.g. `client/src/components/NavIcon.vue` taking a `name` prop, so nav items stay declarative.
- Every icon-only control needs an `aria-label`, and collapsed nav links need a `title` tooltip.

## How to apply

1. **Read first**: `App.vue` (shell + global styles), `FilterBar.vue`, `LanguageSwitcher.vue`, `ProfileMenu.vue`, and one or two views to see which global classes they rely on (`.card`, `.stats-grid`, `.stat-card`, `.badge`, `.table-container`, `.page-header`).
2. **Tokens**: add the `:root` variables and migrate the global classes in `App.vue` to use them.
3. **Shell**: replace the top header with `<aside class="sidebar">` + `<div class="main-area">` (top bar + `<main>`). Drive the nav from an array (`{ to, labelKey, icon }`) instead of repeated `router-link`s. Keep using `t()` for every label - add missing keys to both `locales/en.js` and `locales/ja.js` (e.g. a hard-coded "Reports" label).
4. **Top bar title**: derive it from the current route via the same nav array, translated with `t()`.
5. **Sticky offsets**: anything that was sticky under the old header (FilterBar uses `top: 70px`) must be updated to the new layout.
6. **Popovers at the bottom of the sidebar**: LanguageSwitcher and ProfileMenu dropdowns open downward by default; in the sidebar they must open upward and to the right so they are not clipped. Prefer a prop or modifier class over duplicating the components.
7. **Collapsible**: a toggle button collapses the sidebar to icons only; persist the choice in `localStorage`; auto-collapse under 1024px.
8. **Leave logic alone**: do not change data fetching, filters, API calls, or component props/events beyond what the layout needs.

## Constraints from this project

- Vue 3 Composition API with `setup()`; no Options API in new code.
- No emojis in the UI. Unique keys in every `v-for`.
- All new user-facing strings go through `t()` with English and Japanese entries.
- Per `CLAUDE.md`, significant `.vue` edits are delegated to the `vue-expert` subagent when it is available.

## Verification checklist

- [ ] Every route renders inside the new shell; active nav item matches the route.
- [ ] Global filters still change data on Dashboard, Inventory and Orders.
- [ ] Language switch (en/ja) translates sidebar, top bar title and all new strings; dropdowns open fully visible.
- [ ] Profile menu, tasks modal and profile details modal still open.
- [ ] Collapsed state: icons only, tooltips present, state survives reload.
- [ ] No horizontal page scroll at 1280px and 1024px; no new console errors.
- [ ] Take screenshots before and after (Playwright MCP or the browser) to compare.
