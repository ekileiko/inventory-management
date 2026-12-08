# Design tokens and theming

## Contents
1. Where tokens live
2. Default token set (light and dark)
3. Theme mechanism (no flash)
4. Mapping hardcoded values to tokens
5. Charts and SVG in dark mode
6. Other styling systems (Tailwind, component libraries)

## 1. Where tokens live

Put them in one global stylesheet, e.g. `src/styles/tokens.css`, imported once in `main.js` before any component CSS. Shared primitives such as cards, tables and badges can stay where the project already keeps global styles, often an unscoped `<style>` in `App.vue`. Rewrite those primitives to use tokens.

If the project already has a palette, for example "slate: #0f172a / #64748b / #e2e8f0", map it onto the semantic names below rather than inventing new colors.

## 2. Default token set

Use semantic names (`--color-text-muted`), not raw ones (`--slate-500`), so dark mode is just a second set of values. Adjust hues to the project. Keep the structure.

```css
:root {
  /* Surfaces */
  --color-bg: #f8fafc;            /* page background */
  --color-surface: #ffffff;       /* cards, header, sidebar */
  --color-surface-muted: #f1f5f9; /* table headers, hover rows, inputs */
  --color-border: #e2e8f0;
  --color-border-strong: #cbd5e1;

  /* Text: four levels cover most UIs */
  --color-text: #0f172a;           /* headings, values */
  --color-text-secondary: #334155; /* body copy, table cells */
  --color-text-muted: #64748b;     /* labels, captions */
  --color-text-subtle: #94a3b8;    /* placeholders, group labels; decorative only, fails AA for body text */
  --color-text-inverse: #ffffff;   /* text on dark fills that stay dark in both themes (tooltips) */

  /* Accent (one) */
  --color-accent: #2563eb;
  --color-accent-hover: #1d4ed8;
  --color-accent-soft: #eff6ff;     /* active nav item bg, selected rows */
  --color-accent-contrast: #ffffff; /* text/icons ON the accent fill (primary buttons, avatar) */
  --color-focus-ring: rgb(37 99 235 / 0.45);

  /* Status (text on soft background), plus a neutral for "draft", "n/a" badges */
  --color-success: #15803d;  --color-success-soft: #dcfce7;
  --color-info: #1d4ed8;     --color-info-soft: #dbeafe;
  --color-warning: #b45309;  --color-warning-soft: #fef3c7;
  --color-danger: #b91c1c;   --color-danger-soft: #fee2e2;
  --color-neutral: #475569;  --color-neutral-soft: #f1f5f9;

  /* Overlays: modal and drawer backdrops */
  --color-overlay: rgb(15 23 42 / 0.5);

  /* Charts */
  --chart-1: #2563eb; --chart-2: #10b981; --chart-3: #f59e0b;
  --chart-4: #ef4444; --chart-5: #8b5cf6; --chart-6: #64748b;
  --chart-grid: #e2e8f0;   /* axis and grid lines */
  --chart-track: #f1f5f9;  /* empty part of progress bars, bar backgrounds */

  /* Sidebar (can differ from surface, e.g. dark sidebar in light theme) */
  --sidebar-bg: var(--color-surface);
  --sidebar-text: var(--color-text-muted);
  --sidebar-text-active: var(--color-accent);
  --sidebar-item-hover: var(--color-surface-muted);
  --sidebar-item-active: var(--color-accent-soft);
  --sidebar-width: 248px;
  --sidebar-width-collapsed: 72px;
  --header-height: 60px;

  /* Spacing: 4px base */
  --space-0: 0;
  --space-1: 0.25rem;  /* 4  */
  --space-2: 0.5rem;   /* 8  */
  --space-3: 0.75rem;  /* 12 */
  --space-4: 1rem;     /* 16 */
  --space-5: 1.25rem;  /* 20 */
  --space-6: 1.5rem;   /* 24 */
  --space-8: 2rem;     /* 32 */
  --space-10: 2.5rem;  /* 40 */
  --space-12: 3rem;    /* 48 */

  /* Type */
  --font-sans: "Inter", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
  --font-mono: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  --text-xs: 0.75rem;    /* 12: labels, badges, table headers */
  --text-sm: 0.875rem;   /* 14: body, table cells, nav items */
  --text-base: 1rem;     /* 16 */
  --text-lg: 1.125rem;   /* 18: card titles */
  --text-xl: 1.25rem;    /* 20 */
  --text-2xl: 1.5rem;    /* 24: page titles */
  --text-3xl: 1.875rem;  /* 30: KPI values */
  --leading-tight: 1.25;
  --leading-normal: 1.5;
  --weight-regular: 400;
  --weight-medium: 500;
  --weight-semibold: 600;
  --weight-bold: 700;      /* KPI values only; prefer semibold elsewhere */

  /* Shape and depth */
  --radius-sm: 6px;
  --radius-md: 8px;
  --radius-lg: 12px;
  --radius-full: 999px;
  --shadow-sm: 0 1px 2px rgb(15 23 42 / 0.06);
  --shadow-md: 0 4px 12px rgb(15 23 42 / 0.08);
  --shadow-lg: 0 12px 32px rgb(15 23 42 / 0.12);

  /* Layering */
  --z-sticky: 10;
  --z-header: 20;
  --z-sidebar: 30;
  --z-backdrop: 40;
  --z-drawer: 50;
  --z-dropdown: 60;
  --z-modal: 70;
  --z-toast: 80;

  /* Motion */
  --duration-fast: 120ms;
  --duration-base: 200ms;
  --ease-standard: cubic-bezier(0.2, 0, 0, 1);

  color-scheme: light;
}

:root[data-theme="dark"] {
  --color-bg: #0b1120;
  --color-surface: #111827;
  --color-surface-muted: #1e293b;
  --color-border: #1f2937;
  --color-border-strong: #334155;
  --color-text: #e2e8f0;
  --color-text-secondary: #cbd5e1;
  --color-text-muted: #94a3b8;
  --color-text-subtle: #64748b;
  --color-accent: #60a5fa;
  --color-accent-hover: #93c5fd;
  --color-accent-soft: rgb(96 165 250 / 0.12);
  /* The dark-theme accent is light, so text on it must be dark. This is why
     accent-contrast exists separately from text-inverse. */
  --color-accent-contrast: #0b1120;
  --color-focus-ring: rgb(96 165 250 / 0.5);
  --color-success: #4ade80;  --color-success-soft: rgb(74 222 128 / 0.12);
  --color-info: #60a5fa;     --color-info-soft: rgb(96 165 250 / 0.12);
  --color-warning: #fbbf24;  --color-warning-soft: rgb(251 191 36 / 0.12);
  --color-danger: #f87171;   --color-danger-soft: rgb(248 113 113 / 0.12);
  --color-neutral: #cbd5e1;  --color-neutral-soft: rgb(148 163 184 / 0.14);
  --color-overlay: rgb(0 0 0 / 0.6);
  --chart-1: #60a5fa; --chart-2: #34d399; --chart-3: #fbbf24;
  --chart-4: #f87171; --chart-5: #a78bfa; --chart-6: #94a3b8;
  --chart-grid: #1f2937;
  --chart-track: #1e293b;
  --shadow-sm: 0 1px 2px rgb(0 0 0 / 0.4);
  --shadow-md: 0 4px 12px rgb(0 0 0 / 0.4);
  --shadow-lg: 0 12px 32px rgb(0 0 0 / 0.5);
  color-scheme: dark;
}

@media (prefers-reduced-motion: reduce) {
  :root { --duration-fast: 0ms; --duration-base: 0ms; }
}
```

Base rules that go with the tokens:

```css
body { margin: 0; background: var(--color-bg); color: var(--color-text);
       font: var(--weight-regular) var(--text-sm)/var(--leading-normal) var(--font-sans); }
:focus-visible { outline: 2px solid var(--color-focus-ring); outline-offset: 2px; }
.num, td.numeric, .stat-value { font-variant-numeric: tabular-nums; }
```

Only add a webfont such as Inter if the project already loads fonts or the user agrees. The system stack is a fine default.

## 3. Theme mechanism (no flash)

The resolved theme is set as `data-theme` on `<html>`. The preference (`light` | `dark` | `system`) is stored in localStorage. To avoid a flash of the light theme before Vue mounts, resolve the theme in a tiny inline script in `index.html` `<head>`:

```html
<script>
  // Runs before first paint so the page never flashes the wrong theme.
  (function () {
    var pref = 'system';
    try { pref = localStorage.getItem('theme') || 'system'; } catch (e) {}
    var dark = pref === 'dark' ||
      (pref === 'system' && window.matchMedia('(prefers-color-scheme: dark)').matches);
    document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
  })();
</script>
```

A `useTheme()` composable keeps a module-level `ref` for the preference. It writes `data-theme`, persists to localStorage (wrapped in try/catch, because private mode can throw), and listens to `matchMedia('(prefers-color-scheme: dark)')` changes while the preference is `system`. Put the toggle in the sidebar footer, or the header on mobile. A three-state control works better than a two-state switch, because "system" is a real choice. Plan for the width:
- **Icon-only segments (recommended).** A full-width segmented control with three equal icon segments (sun, moon, monitor), each with `aria-label` and `title`. Three labeled segments ("Light / Dark / System") with icons don't fit a 248px sidebar at `--text-sm`, and translated labels make it worse ("システム", "Automatique").
- **Labels.** If you want text, use `--text-xs`, equal-width segments (`grid-template-columns: repeat(3, 1fr)`), and `min-width: 0` with an ellipsis. Test with the longest locale.
- **Collapsed rail.** Show a single icon button that cycles through the modes or opens a small menu.

## 4. Mapping hardcoded values to tokens

Grep views for raw values and replace them by role, not by nearest number:

| Found | Role | Token |
|---|---|---|
| `#fff`, `white` background on cards | surface | `--color-surface` |
| `#f8fafc`, `#f9fafb` page or row bg | page bg / muted surface | `--color-bg` / `--color-surface-muted` |
| `#0f172a`, `#111827`, `#1e293b` text | primary text | `--color-text` |
| `#64748b`, `#6b7280` text | secondary text | `--color-text-muted` |
| `#e2e8f0`, `#e5e7eb` borders | border | `--color-border` |
| `#334155`, `#374151` body text in tables or paragraphs | secondary text | `--color-text-secondary` |
| `color: white` on a blue button or avatar | text on accent | `--color-accent-contrast` (not `--color-text-inverse`) |
| `rgba(0,0,0,0.5)` behind modals and drawers | overlay | `--color-overlay` |
| gray "draft" / "n/a" badge | neutral status | `--color-neutral` + `-soft` |
| SVG grid lines, empty progress-bar track | chart chrome | `--chart-grid` / `--chart-track` |
| green / blue / yellow / red badge or KPI colors | status | `--color-{success,info,warning,danger}` + `-soft` |
| `padding: 1.5rem` on cards | card padding | `--space-6` |
| `gap: 1rem` in grids | grid gap | `--space-4` (or `--space-6` for page-level grids) |
| odd values: `0.625rem`, `13px`, `1.1rem` | snap to scale | nearest token *that fits the role* |
| `font-size: 2rem` KPI number | display | `--text-3xl` |
| `box-shadow: 0 1px 3px ...` | elevation | `--shadow-sm` |

Pick one value for each role and use it everywhere:
- Page padding: `--space-8` on desktop, `--space-4` on mobile.
- Card padding: `--space-6`.
- Gap between cards: `--space-6`.
- Gap inside a card: `--space-4`.
- Table cell padding: `--space-3` by `--space-4`.

Inconsistency between views mostly comes from each view choosing its own.

## 5. Charts and SVG in dark mode

Custom SVG charts usually hardcode `fill="#e2e8f0"` and similar. Replace grid lines with `stroke="var(--chart-grid)"` and empty tracks with `fill="var(--chart-track)"`. CSS variables work in SVG presentation attributes when the SVG is inline. They do not work when the SVG is loaded as an `<img>`. For series colors, define `--chart-1` … `--chart-6` tokens in both themes. Text inside SVG uses `fill: var(--color-text-muted)`.

Chart libraries (Chart.js, ECharts, ApexCharts) don't read CSS vars by themselves. Read them with `getComputedStyle(document.documentElement).getPropertyValue('--color-text-muted')`, and re-render when the theme changes. Watch the theme ref from `useTheme`.

## 6. Other styling systems

- **Tailwind**: keep the CSS variables above as the source of truth. Map them in `tailwind.config` (`colors: { surface: 'var(--color-surface)', ... }`, `spacing` is already a 4px scale). Make `dark:` variants follow the same attribute. On Tailwind 3.4.1+, use `darkMode: ['selector', '[data-theme="dark"]']`. On Tailwind 4 (CSS-first config), use `@custom-variant dark (&:where([data-theme=dark], [data-theme=dark] *));` and map tokens in `@theme`.
- **Vuetify / PrimeVue / Element Plus / Naive UI**: use the library's theme API for its components (Vuetify `createVuetify({ theme })`, PrimeVue presets, Element Plus CSS vars `--el-color-primary`, Naive `NConfigProvider` theme overrides). Feed it the same token values, so library components and custom CSS match. Use the library's own layout components (`v-navigation-drawer`, `n-layout-sider`) for the sidebar if the app already uses that library for layout.
- **Scoped styles everywhere**: tokens still work, because CSS variables pierce scoping. Don't convert scoped styles to global ones. Just swap the values.
