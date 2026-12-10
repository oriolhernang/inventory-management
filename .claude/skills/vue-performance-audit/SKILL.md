---
name: vue-performance-audit
description: Audit Vue 3 components for rendering and reactivity performance problems and report prioritized, line-referenced fixes without editing code. Use when asked to analyze, audit or review Vue components or views for performance, slow rendering, unnecessary re-renders, reactivity cost or optimization opportunities. Defaults to every .vue file under client/src. Not for i18n, styling, code reuse or correctness bugs.
---

# Vue Performance Audit

Read-only analysis of Vue 3 (Composition API) components in this project. The output is a report; **never edit files** while running this skill. If the user wants fixes afterwards, that is a separate request (and `.vue` changes go to the `vue-expert` subagent, per CLAUDE.md).

## Scope

- **Default target:** every `.vue` file under `client/src/` (views and components).
- **Narrower target:** if the user names files, a folder or a view, audit only those.
- **Only performance.** Ignore i18n, styling, naming, duplication and functional bugs unless they directly cost rendering or network time. If you notice a serious non-performance bug, mention it in one line under "Out of scope" at the end, nothing more.

## How this app works (what "normal" looks like here)

- Raw API data lives in `ref`s (`allOrders`, `inventoryItems`, ...); everything derived is a `computed`. Deviations from this are the main source of waste.
- Global filters come from `useFilters()` (`client/src/composables/useFilters.js`); views refetch through `client/src/api.js` when filters change.
- Charts are hand-written SVG; tables are plain `v-for` rows. Datasets are small-to-medium (hundreds of orders, dozens of SKUs), so prefer findings that matter at that scale over theoretical micro-optimizations.

## Procedure

1. **Inventory the files.** List the target `.vue` files with their line counts, counting `<template>` + `<script>` separately from `<style>` (CSS often makes up half of a view and says nothing about render cost). Large template/script sections (over ~400 lines) deserve the closest read.
   - Check the router in `client/src/main.js` first: a view that is not routed or imported anywhere is dead code. Note it under "Out of scope" and do not audit it.
   - Some components use the Options API (`data()`, `methods`, `computed:` object) instead of `setup()`. The same patterns apply: `methods` called from the template are P1 candidates, and `data()` arrays derived from other data are P6 candidates.
2. **Find candidates fast with Grep**, then **confirm each one by reading the surrounding code**. A grep hit is not a finding until you have read it. Useful searches:
   - Method calls in templates: `\{\{[^}]*\w+\(` and `:\w+="[^"]*\w+\(`, then check whether the function is costly (loops, `filter`/`map`/`reduce`/`sort`, date parsing, `toLocaleString`, `Intl`).
   - `v-for` keys: `v-for=` lines with no `:key`, or `:key="index"` / `:key="i"`.
   - `v-if` together with `v-for` on the same element.
   - Deep or broad watchers: `deep: true`, `watch(() => props`, `watch(filters`, and watchers that fetch.
   - Sorting in place inside a computed: `.sort(` on a reactive array without copying first. Sorting a raw API response *before* assigning it to a ref is fine and is not a finding.
   - Formatter construction per call: `new Intl.` and `toLocale\w*String\(` (covers `toLocaleString`, `toLocaleDateString`, `toLocaleTimeString`) inside functions called per row.
   - Composables called outside `setup()`: `use[A-Z]\w*\(` inside a helper, formatter or computed body. Each call creates new computeds and closures; inside a per-row helper this is usually the most expensive finding in the file.
   - Loading flags that unmount content: `v-if="loading"` wrapping a whole table or view, combined with `loading.value = true` on every filter-driven refetch.
   - Effects that are never cleaned up: `addEventListener` and `setInterval` without the matching removal in `onUnmounted` / `onBeforeUnmount`. Short one-shot `setTimeout`s (for example a 200 ms delay on blur to let a click land) are not leaks; ignore them.
   - `console.log` inside functions called from templates (runs on every render).
   - Fetching: the same endpoint called from several places, or `await` calls in sequence that could run in `Promise.all`.
3. **Check each category below** for every target file.
4. **Write the report** in the format at the end.

## What to look for

| # | Pattern | Why it costs | Typical fix |
|---|---------|--------------|-------------|
| P1 | Function call in template doing real work (loops, sorting, formatting a list) | Runs again on every render of the component, not cached | Move to a `computed`, or precompute a per-row display field in a computed |
| P2 | `v-for` without `:key`, or keyed by index | Vue cannot reuse DOM nodes; reorders and filters rebuild rows and lose state | `:key` on a stable id (`sku`, `id`, `month`) |
| P3 | `v-if` on the same element as `v-for` | Condition evaluated per item on every render; precedence surprises in Vue 3 | Filter in a computed, iterate the computed |
| P4 | Computed that mutates a reactive source (`array.sort()` in place on a ref or prop, `push` into a ref). Not raw data before assignment | Triggers itself or other effects again; can loop or re-render repeatedly | Copy first: `[...arr].sort(...)` |
| P5 | `watch` with `deep: true` on large objects or arrays | Traverses the whole structure on every change | Watch the specific getter(s) that matter |
| P6 | Watcher plus a ref doing what a computed would | Extra render pass and state that can go stale | Replace with a `computed` |
| P7 | Several `await api.x()` in sequence that are independent | Total load time is the sum, not the max | `Promise.all([...])` |
| P8 | Same data fetched by several components or on every filter change when the filter does not apply (CLAUDE.md: inventory has no month filter) | Redundant network round-trips and re-renders | Fetch once and share it, or only refetch on the relevant filter keys |
| P9 | `new Intl.NumberFormat` / `toLocaleString` / `new Date()` parsing per row or per render | Formatter construction is relatively expensive when repeated across rows | Create the formatter once at module level and reuse it |
| P10 | Listeners or intervals not removed on unmount (short one-shot timeouts excluded) | Leaks and work continuing after navigation | Clean up in `onUnmounted` |
| P11 | `console.log` in render paths (formatters, computed, template helpers) | Runs per row per render; slows DevTools and the page | Remove |
| P12 | Very large single component (template + script, not CSS) mixing several independent sections | Any reactive change re-renders the whole template | Split into child components so updates stay local |
| P13 | Big static data or constant arrays declared inside `setup()` reactive state | Made reactive (proxied) for no reason | Declare as a plain module-level constant, or `markRaw` / `shallowRef` |
| P14 | Heavy modal or rarely used component always mounted | Mount cost and memory on every page load | `v-if` (not `v-show`) or `defineAsyncComponent` |
| P15 | Composable (`useI18n()`, `useFilters()`, ...) called inside a helper, formatter or computed instead of once in `setup()` | Creates new computeds and closures on every call; per row this multiplies fast | Destructure once at the top of `setup()` and close over the result |
| P16 | `v-if="loading"` around content that is refetched on every filter change | Unmounts and remounts whole tables and charts on each change instead of patching them | Keep the old data rendered and show a small "refreshing" indicator; use the blocking loader only for the first load |

## Severity

- **High:** noticeable on this app's real data, or grows with rows: per-row expensive work, render loops, leaks, sequential fetches on page load.
- **Medium:** wasted work on every render or filter change that is not yet visible but will be as data grows.
- **Low:** hygiene with small measurable effect.

Do not report something as High without being able to say what triggers it and roughly how often (for example "per order row, 250 rows, on every filter change").

## Report format

Reply in the user's language. Use this structure:

```
## Vue performance audit: <target>

Files analyzed: N (<largest file> is the largest at X lines)
Findings: H high, M medium, L low

### High
1. **[P1] Per-row revenue formatting in template**: `client/src/views/Orders.vue:142`
   What happens: `formatRevenue(order)` builds a new Intl formatter for each of ~250 rows on every render.
   Fix: hoist the formatter to module scope and compute `displayRevenue` in the `filteredOrders` computed.

### Medium
...

### Low
...

### Out of scope (noted, not analyzed)
- <one line per item, only if serious>
```

Rules for the report:
- Every finding has a clickable `path:line` reference and names the pattern id.
- Group repeats: one finding for "same issue in 4 files", listing the locations, rather than four findings.
- If a category has nothing, omit it. If the whole audit finds nothing worth fixing, say so plainly.
- End with the top 3 fixes you would do first and why, in at most three lines.
