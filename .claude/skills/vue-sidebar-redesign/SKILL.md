---
name: vue-sidebar-redesign
description: Redesign a Vue 3 app's UI into a modern SaaS-style layout — a vertical navigation sidebar on the left (collapsible to icons, off-canvas drawer on mobile) replacing a top nav bar, a design-token system for consistent spacing/typography/radii/shadows, dark mode, and an overall polished professional look. Use this skill whenever the user wants to modernize, restyle, reskin or "make professional" a Vue app, move navigation from the top to a side, add a sidebar/side nav/app shell, unify inconsistent spacing, introduce CSS variables/design tokens, or add a dark theme to a Vue 3 project — even if they don't say "SaaS" or "sidebar" explicitly.
---

# Vue 3 SaaS sidebar redesign

Turn a Vue 3 app with a top navigation bar into a SaaS-style app shell: a left sidebar for navigation, a slim top header for page context, and content laid out on a consistent token-based spacing and type scale, in light and dark themes.

The goal is a redesign the team would actually ship: every page still works, nothing about data or behaviour changes, and the result looks deliberate rather than generic. Most of the effort is in the consistency pass across views, not in the sidebar itself, so budget for it.

## Outcomes

1. **Sidebar navigation** on the left: brand at top, grouped nav items with icons, user and secondary controls at the bottom. Active route clearly marked.
2. **Collapsible**: the sidebar collapses to an icon rail (about 72px) with tooltips. The state persists across reloads.
3. **Mobile drawer**: below about 1024px the sidebar becomes an off-canvas drawer, opened from a hamburger in the header and closed with a backdrop click, Esc, or navigation.
4. **Design tokens**: CSS custom properties for color, spacing, type, radii, shadows, z-index and motion. Views use tokens instead of hardcoded values.
5. **Dark mode**: a theme toggle (light, dark, or system), persisted, with no flash of the wrong theme on load.
6. **Polish**: consistent page headers, card padding, table density, focus rings and hover states. Responsive at 1440, 1024 and 390px widths.

## Workflow

### 1. Recon (read before you touch anything)

Find out how this app is built. The skill is generic, so don't assume file names.

- **Project rules**: read every `CLAUDE.md` (root and nested), plus `.claude/agents/`. Many projects mandate things like "delegate .vue edits to agent X", "no emojis", or a fixed palette. These override the defaults in this skill. If the project names a design system or palette, build the tokens from it rather than replacing it.
- **App shell**: the root component (usually `App.vue`) and where the top nav lives. Check whether it is inline or a separate component.
- **Routes**: `router/index.*` or wherever `createRouter` is called. List every route, its label source (i18n key or literal), and any route that exists but isn't linked from the nav.
- **Styling approach**: global CSS in `App.vue` or `style.css`, scoped styles, CSS modules, Tailwind, or a component library (Vuetify, PrimeVue, Element Plus, Naive UI). With Tailwind or a component library, express tokens through that system's theming (Tailwind `theme.extend` or CSS vars, the library's theme config) instead of fighting it. See `references/design-tokens.md` › "Other styling systems".
- **Inventory hardcoded values**: count them per file to size the consistency pass and decide how to split it:
  ```bash
  grep -rEoc '#[0-9a-fA-F]{3,8}\b|rgba?\(' src --include='*.vue' --include='*.css' | grep -v ':0$' | sort -t: -k2 -nr
  ```
  Then skim the most frequent values to see which roles they play. That is the start of your token mapping.
- **Things that interact with layout**: sticky or fixed elements (filter bars, toolbars), modals and dropdowns (z-index, `position: fixed`), charts with hardcoded SVG colors, i18n (label length, RTL), and anything that reads `window.innerWidth`.

### 2. Propose the plan and get a quick OK

Before editing, show the user a short plan:

- Nav structure: groups, item order, and an icon for each item.
- What moves into the sidebar and what stays in the header. Typical split: brand, nav, user menu and theme toggle go in the sidebar. Page title, breadcrumbs, global filters and page actions go in the header.
- Token palette, derived from the project's existing colors where they exist.
- Any route you found that isn't linked, and whether to add it to the nav.
- Whether any new dependency is needed. Prefer none. Inline SVG icons are fine and keep the bundle unchanged.

Keep the plan to a screen. The point is to catch "no, Reports should be under Finance" before you've restyled twenty files.

### 3. Safety and baseline

- Work on a branch, or in a worktree if the user asked for isolation. Never on `main`. A fresh worktree has no `node_modules`, so run the install first. If the user's dev server is already running, start yours on another port (`npx vite --port 3100 --strictPort`) rather than stopping theirs.
- Capture "before" screenshots of every route at desktop width. Use Playwright MCP if it's available, otherwise any browser tool. They anchor the before/after review and help you catch regressions. Take **viewport** screenshots, not full-page ones, of anything showing the shell. A full-page capture renders a fixed sidebar only one viewport tall, so it looks broken when it isn't. Full-page is fine for long content pages, as long as you also keep a viewport shot.
- Make sure the dev server runs and the app builds before you change anything, so later failures are clearly yours.

### 4. Implement, in this order

The order matters because each step builds on the previous one, and it keeps the app working at every checkpoint.

1. **Tokens and theme.** Add the token file and the theme mechanism (`data-theme` on `<html>`, plus a no-flash script in `index.html`). Follow `references/design-tokens.md`.
2. **Layout shell.** Replace the top nav with the shell: sidebar, header, content area. Follow `references/sidebar-pattern.md`. Move existing controls, such as the user menu or language switcher, rather than rewriting them.
3. **Collapse and mobile drawer.** Add a `useSidebar` composable (shared state, persistence, breakpoint handling).
4. **Shared primitives.** Restyle the global classes most views share (page header, card, stat card, table, badge, button, form controls) on tokens. This one step fixes most of the app at once.
5. **Per-view consistency pass.** Go view by view and replace hardcoded colors, spacing and font sizes with tokens. Fix anything that breaks in dark mode, such as SVG chart fills and strokes, inline styles, and white backgrounds. Keep layout changes minimal. Consistency is the goal, not a new information architecture.
   - **Make every view fit the narrower content area.** This is the most common real failure. A 248px sidebar leaves only about 760px of content at a 1024px viewport, so layouts that fit under a top nav suddenly overflow sideways. Apply the rules in `references/sidebar-pattern.md` › "Content that fits": `minmax(0, 1fr)` grid tracks, wrapping flex rows, no fixed widths, and scroll containers for wide tables.
6. **Polish.** Add focus-visible rings, hover and active states, transitions (respecting `prefers-reduced-motion`), and empty/loading/error states on tokens.

**Delegating.** If the project requires delegating component edits to a specific agent, delegate. Hand that agent the token reference, the agreed plan and the "Content that fits" rules, so its edits stay consistent with yours. Batching by area (shell, shared primitives, then groups of views) works better than one giant hand-off, and independent view batches can run in parallel. Two things to know:
- **Only you use the browser.** Playwright MCP is one shared browser. Parallel subagents navigating it will fight over it and read each other's pages. Tell subagents not to use it. They verify with `build` only, and you do all runtime checks.
- **A subagent's "build passes" says nothing about layout.** Treat its layout claims as untested until you've run step 5 yourself. Overflow bugs in particular survive a clean build.

### 5. Verify

Run all of these. A redesign that only looks right on the home page is not done.

- `build` succeeds and the dev server shows no new console errors or warnings.
- **Automated sweep.** Run `scripts/layout-checks.js` by passing the file's contents as the `function` of Playwright's `browser_evaluate`. It visits every route through the Vue router in one call and reports sideways overflow (with the offending elements), WCAG AA contrast failures, and leftover light surfaces in dark mode. Run it in each of these states and fix everything it reports:
  - 1440 light
  - 1440 dark
  - 1024 light, sidebar expanded
  - 390 light
  
  Set the width with `browser_resize` and the theme through the toggle or localStorage plus a reload before each run. This is far cheaper than screenshotting every route in every state, and it catches problems screenshots hide.
  
  Playwright MCP returns a full accessibility snapshot after every navigate or evaluate, often 15–25k tokens on a data-heavy page. Before running the sweep, navigate to a URL no route matches (e.g. `/__blank`) so the snapshots it returns stay small. The script restores that path at the end.
- Screenshots, viewport rather than full-page, for the visual review: 1440 expanded, 1440 collapsed, 1440 dark, 1024, and 390 with the drawer closed and open. Compare them against the "before" set. One route is enough for the shell states. Add more routes only where the sweep flagged something.
- Keyboard: Tab reaches the sidebar items in order, focus is visible, Esc closes the drawer, and focus returns to the hamburger afterwards. On mobile with the drawer **closed**, Tab must not walk through the hidden nav links.
- Collapsed rail: no clipped or overflowing labels, and tooltips or `aria-label`s are present.
- Modals and dropdowns render above the sidebar and header. Sticky elements stick below the header, not under it.
- Theme and collapse state survive a reload, and there's no flash of the wrong theme.
- Existing tests still pass.

### 6. Report

Tell the user what changed, then show the screenshot pairs. Flag anything you left alone and why, such as a third-party widget that ignores tokens or a chart library with its own theming. List new files and the token names they will reuse.

## Principles

- **Preserve behaviour.** No changes to data fetching, routing semantics, state logic or i18n keys, beyond adding labels the new UI needs. If you notice a bug, mention it instead of fixing it as part of the redesign.
- **Tokens are the API.** Once tokens exist, new CSS should only reference tokens. A raw hex value or a one-off `13px` in a view is a smell. The exception is truly one-off geometry inside SVG charts.
- **Respect the existing design language.** Modernize it, don't replace it. If the project has a palette, rules like "no emojis", or a chart style, keep them. The redesign should feel like the same product, grown up.
- **Restraint reads as professional.** Limit yourself to one accent color, neutral surfaces, subtle borders over heavy shadows, and generous but consistent whitespace. Use two or three font weights, with numbers in tabular figures.
- **Accessible by default.** Meet WCAG AA contrast in both themes, label every icon-only control, keep focus visible, and respect reduced-motion preferences.

## Reference files

- `references/design-tokens.md`: the token set (light and dark), the theme mechanism with the no-flash script, how to map hardcoded values to tokens, and Tailwind or component-library variants. Read it in step 4.1 and while doing the view pass.
- `references/sidebar-pattern.md`: shell layout, the `AppSidebar` / `AppHeader` / `useSidebar` structure, collapse and drawer behaviour, active-route matching, icons, header defaults, global filter bars on mobile, content that fits, and common pitfalls. Read it in steps 4.2 and 4.3, and its "Content that fits" section again before the view pass.
- `scripts/layout-checks.js`: a browser-side sweep of every route for overflow, contrast and dark-mode leftovers. Run it in step 5. You don't need to read it first.
