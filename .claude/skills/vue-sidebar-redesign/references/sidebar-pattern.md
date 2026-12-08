# Sidebar app-shell pattern

## Contents
1. Layout structure
2. Components and composable
3. Nav item model and active state
4. Collapse (desktop) and drawer (mobile)
5. Icons
6. Header contents (and the duplicate-title default)
7. Global filter bars on mobile
8. Content that fits the narrower area
9. Accessibility checklist
10. Pitfalls

## 1. Layout structure

```
┌──────────────┬───────────────────────────────────────┐
│ Brand        │ Header: [☰ mobile] Page title   actions│  ← sticky, --header-height
│              ├───────────────────────────────────────┤
│ ▸ Nav group  │ (optional) global filter bar — sticky  │
│   Item       │                                       │
│   Item       │ Content (max-width ~1440px, padded)    │
│ ▸ Nav group  │                                       │
│   Item       │                                       │
│              │                                       │
│ ──────────── │                                       │
│ Theme · Lang │                                       │
│ User menu    │                                       │
│ [« collapse] │                                       │
└──────────────┴───────────────────────────────────────┘
```

Use a fixed sidebar and a main column with a margin-left that follows the sidebar width. That's simpler than grid when the sidebar becomes a drawer on mobile:

```css
.app-shell { min-height: 100vh; background: var(--color-bg); }
.app-sidebar {
  position: fixed; inset: 0 auto 0 0; width: var(--sidebar-width);
  background: var(--sidebar-bg); border-right: 1px solid var(--color-border);
  display: flex; flex-direction: column; z-index: var(--z-sidebar);
  transition: width var(--duration-base) var(--ease-standard),
              transform var(--duration-base) var(--ease-standard);
}
.app-shell.is-collapsed .app-sidebar { width: var(--sidebar-width-collapsed); }
.app-main {
  margin-left: var(--sidebar-width);
  transition: margin-left var(--duration-base) var(--ease-standard);
  min-width: 0; /* lets wide tables scroll instead of stretching the page */
}
.app-shell.is-collapsed .app-main { margin-left: var(--sidebar-width-collapsed); }
.app-header {
  position: sticky; top: 0; z-index: var(--z-header); height: var(--header-height);
  display: flex; align-items: center; gap: var(--space-4); padding: 0 var(--space-8);
  background: color-mix(in srgb, var(--color-surface) 85%, transparent);
  backdrop-filter: blur(8px); border-bottom: 1px solid var(--color-border);
}
.app-content { padding: var(--space-8); max-width: 1440px; margin: 0 auto; }

@media (max-width: 1023px) {
  .app-main, .app-shell.is-collapsed .app-main { margin-left: 0; }
  /* Closed drawer: off-screen AND hidden. visibility removes its links from the
     tab order and the accessibility tree; delaying it until the slide-out ends
     keeps the close animation. */
  .app-sidebar { width: var(--sidebar-width); transform: translateX(-100%); z-index: var(--z-drawer);
                 visibility: hidden;
                 transition: transform var(--duration-base) var(--ease-standard),
                             visibility 0s linear var(--duration-base); }
  .app-shell.is-drawer-open .app-sidebar { transform: none; visibility: visible; box-shadow: var(--shadow-lg);
                                           transition: transform var(--duration-base) var(--ease-standard); }
  .app-header, .app-content { padding-inline: var(--space-4); }
}
```

## 2. Components and composable

Split the shell into focused pieces so `App.vue` stays readable:

- `components/layout/AppSidebar.vue`: brand, nav groups, footer (theme, language, user menu, collapse button).
- `components/layout/AppHeader.vue`: hamburger (mobile only), page title from `route.meta.title`, and a slot for page or global actions.
- `components/layout/SidebarNavItem.vue`: one link with icon, label and tooltip when collapsed.
- `components/icons/` or a single `NavIcon.vue`: inline SVG icons, see §5.
- `composables/useSidebar.js`: shared state.

`App.vue` becomes:

```vue
<div class="app-shell" :class="{ 'is-collapsed': collapsed && !isMobile, 'is-drawer-open': drawerOpen }">
  <AppSidebar />
  <div v-if="drawerOpen" class="sidebar-backdrop" @click="closeDrawer" />
  <div class="app-main">
    <AppHeader />
    <!-- existing global bars (filters etc.) go here, unchanged -->
    <main class="app-content"><router-view /></main>
  </div>
  <!-- existing global modals stay at the end, unchanged -->
</div>
```

`useSidebar.js` uses module-level refs so every component shares one state, the same singleton pattern many Vue apps use for filters:

```js
import { ref, watch } from 'vue'

const STORAGE_KEY = 'sidebar-collapsed'
const MOBILE_QUERY = '(max-width: 1023px)'

function readStored() {
  try { return localStorage.getItem(STORAGE_KEY) === '1' } catch { return false }
}

const collapsed = ref(readStored())
const drawerOpen = ref(false)
const mql = window.matchMedia(MOBILE_QUERY)
const isMobile = ref(mql.matches)

// Leaving mobile width must close the drawer, or the backdrop would linger on desktop.
mql.addEventListener('change', (e) => { isMobile.value = e.matches; if (!e.matches) drawerOpen.value = false })

watch(collapsed, (v) => { try { localStorage.setItem(STORAGE_KEY, v ? '1' : '0') } catch {} })

export function useSidebar() {
  return {
    collapsed, drawerOpen, isMobile,
    toggleCollapsed: () => { collapsed.value = !collapsed.value },
    openDrawer: () => { drawerOpen.value = true },
    closeDrawer: () => { drawerOpen.value = false },
  }
}
```

This touches `window` at import time, which is fine for a client-only SPA. For SSR or Nuxt, move the `matchMedia` setup into `onMounted` and guard localStorage access.

Close the drawer on navigation with `router.afterEach(() => closeDrawer())`, registered once in `App.vue` setup. Close it on Esc with a keydown listener while it's open.

## 3. Nav item model and active state

Drive the sidebar from data, not repeated markup:

```js
const navGroups = [
  { label: 'nav.groups.operations', items: [
    { to: '/', label: 'nav.overview', icon: 'home', exact: true },
    { to: '/inventory', label: 'nav.inventory', icon: 'box' },
  ]},
  // ...
]
```

- Use i18n keys if the app has i18n, and add new keys (such as group labels) to **every** locale file.
- Active state: `<router-link :to="item.to" custom v-slot="{ href, navigate, isActive, isExactActive }">`. Use `isExactActive` for `/`, or "Overview" will be active everywhere. Use `isActive` for the rest, so nested routes like `/orders/123` keep their parent highlighted. Set `aria-current="page"` on the active item.
- Active styling: `--sidebar-item-active` background, `--sidebar-text-active` color, `--weight-medium` font weight. An optional 3px accent bar on the left edge helps. Don't rely on color alone.
- Item metrics: 36–40px tall, `--radius-md`, `--space-3` horizontal padding, 20px icon, `--space-3` gap between icon and label, `--text-sm` text. Group labels use `--text-xs` uppercase `--color-text-subtle` with letter-spacing, and are hidden when collapsed (replace them with a divider).

## 4. Collapse (desktop) and drawer (mobile)

**Collapsed rail**
- Hide labels with a class such as `.is-collapsed .nav-label { opacity: 0; width: 0; overflow: hidden }` rather than `v-if`. The width animation stays smooth and screen readers still get the label.
- Show a tooltip on hover and focus. A CSS-only tooltip positioned to the right is enough. Give it `z-index: var(--z-dropdown)`, because it must escape the sidebar.
- Center icons: collapsed items are a square of `--sidebar-width-collapsed` minus the padding.
- The brand collapses to a logomark or initials.
- Footer controls collapse to icon buttons. The user menu becomes an avatar. Make sure its dropdown opens to the right or upwards, not off-screen.
- The collapse toggle sits at the bottom of the sidebar or on the sidebar edge. Label it "Collapse sidebar" / "Expand sidebar" and set `aria-expanded`.

**Mobile drawer**
- Ignore the `collapsed` state on mobile: the drawer is always full width.
- **When closed, the drawer must be unreachable, not just off-screen.** A `translateX(-100%)` sidebar still has focusable links, so keyboard users Tab through a dozen invisible items before reaching the page. The CSS above handles this with `visibility: hidden`. Also bind `:inert="isMobile && !drawerOpen"` on the `<aside>` as a second guard, since `inert` blocks focus and clicks even if a later style change breaks the visibility rule. Verify it: on a 390px viewport with the drawer closed, the first Tab from the top of the page should land on the hamburger.
- The hamburger button lives in `AppHeader`, is visible only on mobile, and has `aria-controls` pointing at the sidebar id and `aria-expanded`.
- Backdrop: `position: fixed; inset: 0; background: var(--color-overlay); z-index: var(--z-backdrop)`.
- While open, lock body scroll (`document.body.style.overflow = 'hidden'`) and restore it on close.
- Move focus into the drawer when it opens, and back to the hamburger when it closes.

## 5. Icons

Prefer inline SVG with no new dependency: one `NavIcon.vue` with a `name` prop and a map of `<path>` data, 24×24 viewBox, `stroke="currentColor"`, `fill="none"`, `stroke-width="1.75"`. A line-icon style such as Lucide or Heroicons-outline looks clean, and copying a handful of path strings is fine for their licenses (ISC / MIT). Mention it in the report. If the project already uses an icon package, use that instead.

Never use emojis as icons. Many projects forbid them outright, and they render inconsistently.

## 6. Header contents

- **Left:** hamburger (mobile), then a breadcrumb. See the default below.
- **Right:** page-level actions, or global controls that don't fit the sidebar, such as search.
- **Global bars**, like a filter bar, render directly under the header inside `.app-main`. If they were `position: sticky; top: 0`, change them to `top: var(--header-height)`. On phones, see §7.

**Default for the duplicate title.** Most existing views already open with their own page header (`<h2>Orders</h2>` plus a description). Putting the same word in the app header shows "Orders" twice, one above the other, which looks unfinished. Default to this:

- **App header:** a breadcrumb of the nav group and page, e.g. `Operations / Orders`. Render the group in `--color-text-muted` and the current page in `--color-text` at `--text-sm` medium weight. Derive both from the nav model (§3), so there's a single source of truth. Add `meta: { title, group }` to routes if lookups get awkward.
- **Page header:** keep it unchanged as the real `<h1>`/`<h2>` with its description. Leave views alone, because removing it changes every page and its i18n.
- **Pages with no group,** like a root dashboard: show just the page name in the header, or the product name.
- **Mobile:** below 640px show only the current page name, since the breadcrumb won't fit next to the hamburger.

Only drop the in-page headers, and show a full title in the app header instead, if the user asks for that. It's a bigger change.

## 7. Global filter bars on mobile

Apps with global filters (period, location, category…) usually render them as one row of labeled selects. Under the sidebar shell, that row wraps into three or four rows on a phone. Left sticky, it then eats half the screen. Default to this:

- **≥ 1024px:** a single row, sticky below the header (`top: var(--header-height)`), with `flex-wrap: wrap` and `gap: var(--space-3)` so it degrades gracefully at in-between widths.
- **640–1023px:** still sticky. Labels shrink to `--text-xs`, or move into the select as placeholder-style first options.
- **< 640px:** not sticky. Collapse the controls behind a single **Filters** button in the bar, or in the header next to the hamburger. Show a count badge for active filters (e.g. "Filters · 2"). Tapping it expands the controls inline in a single column, full width, with a "Reset" link. Keep the expanded state in the bar component, not global state.

Don't change how filters are stored or applied, only their presentation. If the bar is a shared component, this is one edit that fixes every page.

## 8. Content that fits the narrower area

A top nav costs height. A sidebar costs width: at a 1024px viewport, a 248px sidebar plus page padding leaves only about 700–760px of content. Layouts that were fine under a top nav start overflowing sideways. This was the most common real bug in testing, and it survives a clean build. Apply these rules in the view pass, and give them to any subagent doing view edits:

- **Grid tracks: `minmax(0, 1fr)`, never bare `1fr`.** `1fr` has an automatic minimum equal to its content's min-content width. So `repeat(2, 1fr)` holding a wide table or long number overflows instead of shrinking. Write `grid-template-columns: repeat(2, minmax(0, 1fr))`.
- **Responsive card grids:** use `repeat(auto-fit, minmax(min(100%, 240px), 1fr))`. The `min(100%, …)` stops a single card overflowing on a phone. To avoid an orphan card alone on the last row, prefer a min width that divides your card count evenly, or switch to a fixed column count per breakpoint.
- **Flex rows wrap:** use `flex-wrap: wrap` on toolbars, legends, filter rows, and stat or label rows. Flex children that hold text or tables need `min-width: 0`, or they refuse to shrink.
- **No fixed widths on content:** replace `width: 400px` on search boxes, panels or legends with `width: 100%; max-width: 400px` or `flex: 1 1 240px`.
- **Wide tables scroll inside their card:** wrap them in `.table-container { overflow-x: auto; }`, and keep `min-width: 0` on `.app-main` (§1) so the scroll happens there, not on the page. Columns that must not wrap, such as IDs, SKUs and dates, get `white-space: nowrap`. Free text may wrap.
- **Charts scale:** SVG uses a `viewBox` with `width: 100%; height: auto`. Bar charts compute bar width from the available width, or use percentages, instead of a fixed `40px * n`.
- **Long words:** use `overflow-wrap: anywhere` on cells and cards that can hold unbroken strings like emails, URLs or long product codes.

Then prove it with `scripts/layout-checks.js` at 1024 and 390. It names the elements that stick out.

## 9. Accessibility checklist

- `<nav aria-label="Main">` wrapping the item list. The sidebar element is an `<aside>`.
- The closed mobile drawer is `visibility: hidden` and `inert`, so Tab skips it (§4).
- `aria-current="page"` on the active link.
- Every icon-only control has an `aria-label`, including collapsed items whose visible label is hidden.
- Focus-visible ring on items, the toggle, the hamburger and theme controls.
- Contrast: muted sidebar text against the sidebar background must reach at least 4.5:1 in both themes.
- Esc closes the drawer. Tab order follows: sidebar, header, content.

## 10. Pitfalls

- **Modals under the sidebar.** Existing modals often use `z-index: 1000` or lower than a new fixed sidebar. Normalize them to `--z-modal`, and dropdowns to `--z-dropdown`.
- **`position: fixed` children of a transformed parent.** The mobile sidebar uses `transform`. Anything `position: fixed` inside it, such as a user-menu dropdown, becomes relative to the sidebar. Render such popovers with `<Teleport to="body">` or position them absolutely.
- **Content overflows sideways at 1024 or 390.** See §8. The usual culprits are bare `1fr` tracks, fixed widths and legends that don't wrap.
- **Tooltips on the collapsed rail get clipped.** If the nav list scrolls (`overflow-y: auto`), CSS-only tooltips positioned outside it are cut off, because an overflow container clips in both axes. Use a single tooltip element that is `position: fixed` (or teleported to `body`) and positioned from the hovered item's `getBoundingClientRect()`.
- **Charts sized on mount.** SVG charts that measure their container once will be the wrong width after the sidebar collapses. Use `viewBox` with `width: 100%`, or a ResizeObserver.
- **Hardcoded nav offsets.** Search for `top: 64px`, `calc(100vh - 64px)` and similar that assumed the old top-nav height. Switch them to `var(--header-height)`.
- **Leftover top-nav CSS.** Delete the old `.top-nav` / `.nav-tabs` rules once nothing uses them. Dead CSS confuses the next person.
- **Unlinked routes.** Routes registered in the router but missing from the old nav, or links to unregistered views, are easy to carry over by accident. Surface them in the plan.
