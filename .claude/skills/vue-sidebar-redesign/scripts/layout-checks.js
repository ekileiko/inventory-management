// Layout and theme checks for every route, run in the browser in one call.
//
// Usage: pass this whole file as the `function` argument of the Playwright MCP
// tool `browser_evaluate` (or paste it into DevTools and call the result).
// Run it once per viewport width and theme you care about. Resize the viewport
// and set the theme (localStorage + reload, or the toggle) before each call.
//
// It walks the Vue router (dev builds expose the app on #app.__vue_app__), so a
// single call covers every page. That is much cheaper than navigating and
// snapshotting each route by hand.
//
// Reports per route:
//   overflowPx      document wider than the viewport (should be 0)
//   overflowing     the widest elements sticking out past the right edge
//   lowContrast     text below WCAG AA (4.5:1 normal, 3:1 large/bold-large)
//   lightSurfaces   (dark theme only) large light backgrounds left over
async () => {
  const ROUTES = null;        // e.g. ['/', '/orders']; null = all static routes
  const SETTLE_MS = 700;      // wait for data fetches and transitions
  const MAX_ITEMS = 6;        // cap each list so the result stays small

  const app = document.querySelector('#app')?.__vue_app__;
  const router = app?.config?.globalProperties?.$router;
  if (!router) {
    return { error: 'Vue router not found on #app.__vue_app__ (production build or different mount id). Navigate manually and set ROUTES to [location.pathname].' };
  }
  const routes = ROUTES || router.getRoutes()
    .map(r => r.path)
    .filter(p => !p.includes(':') && !p.includes('*'));
  const startPath = router.currentRoute.value.fullPath;
  const sleep = ms => new Promise(r => setTimeout(r, ms));

  // Parse rgb()/rgba() and color(srgb ...); return null for formats we can't read.
  const parse = (c) => {
    let m = c.match(/rgba?\(([\d.]+)[, ]+([\d.]+)[, ]+([\d.]+)(?:[,/ ]+([\d.]+%?))?\)/);
    if (m) return [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : parseFloat(m[4]) / (m[4].endsWith('%') ? 100 : 1)];
    m = c.match(/color\(srgb ([\d.]+) ([\d.]+) ([\d.]+)(?: \/ ([\d.]+))?\)/);
    if (m) return [m[1] * 255, m[2] * 255, m[3] * 255, m[4] === undefined ? 1 : +m[4]];
    return null;
  };
  const lum = ([r, g, b]) => {
    const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  };
  const ratio = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  // Effective background: first ancestor with a mostly opaque background color.
  // Returns null when a gradient or image sits on top first: its color can't be
  // read, so skipping is better than a false "1.00:1" alarm.
  const bgOf = (el) => {
    for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
      const s = getComputedStyle(n);
      const c = parse(s.backgroundColor);
      if (c && c[3] > 0.5) return c;
      if (s.backgroundImage && s.backgroundImage !== 'none') return null;
    }
    return parse(getComputedStyle(document.body).backgroundColor) || [255, 255, 255, 1];
  };
  const name = (el) => {
    const cls = typeof el.className === 'string' ? el.className.trim().split(/\s+/).slice(0, 2).join('.') : '';
    return el.tagName.toLowerCase() + (el.id ? '#' + el.id : '') + (cls ? '.' + cls : '');
  };
  const visible = (el) => {
    const s = getComputedStyle(el);
    if (s.visibility === 'hidden' || s.display === 'none' || +s.opacity === 0) return false;
    if (el.closest('[inert],[aria-hidden="true"]')) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  // Elements inside a horizontal scroller are allowed to extend past the edge.
  const insideScroller = (el) => {
    for (let n = el.parentElement; n && n !== document.body; n = n.parentElement) {
      const ox = getComputedStyle(n).overflowX;
      if (ox === 'auto' || ox === 'scroll' || ox === 'hidden' || ox === 'clip') return true;
    }
    return false;
  };

  const theme = document.documentElement.getAttribute('data-theme') || 'light';
  const results = [];

  for (const path of routes) {
    try { await router.push(path); } catch (e) { results.push({ path, error: String(e) }); continue; }
    await sleep(SETTLE_MS);

    const vw = document.documentElement.clientWidth;
    const all = [...document.body.querySelectorAll('*')].filter(visible);

    const sticking = all
      .map(el => ({ el, r: el.getBoundingClientRect() }))
      .filter(({ el, r }) => r.right > vw + 1 && !insideScroller(el));
    // Report only the outermost offenders. Their children overflow with them
    // and would just repeat the same problem.
    const stickingSet = new Set(sticking.map(s => s.el));
    const overflowing = sticking
      .filter(({ el }) => { for (let p = el.parentElement; p; p = p.parentElement) if (stickingSet.has(p)) return false; return true; })
      .sort((a, b) => b.r.right - a.r.right)
      .slice(0, MAX_ITEMS)
      .map(({ el, r }) => `${name(el)} (+${Math.round(r.right - vw)}px)`);

    const lowContrast = [];
    const lightSurfaces = [];
    for (const el of all) {
      const s = getComputedStyle(el);
      const hasText = [...el.childNodes].some(n => n.nodeType === 3 && n.textContent.trim());
      if (hasText && lowContrast.length < MAX_ITEMS) {
        const fg = parse(s.color);
        if (fg && fg[3] > 0.5) {
          const size = parseFloat(s.fontSize);
          const large = size >= 24 || (size >= 18.66 && +s.fontWeight >= 700);
          const bg = bgOf(el);
          const cr = bg ? ratio(fg, bg) : Infinity;
          if (cr < (large ? 3 : 4.5)) {
            lowContrast.push(`${name(el)} "${el.textContent.trim().slice(0, 24)}" ${cr.toFixed(2)}:1`);
          }
        }
      }
      if (theme === 'dark' && lightSurfaces.length < MAX_ITEMS) {
        const bg = parse(s.backgroundColor);
        const r = el.getBoundingClientRect();
        if (bg && bg[3] > 0.5 && lum(bg) > 0.6 && r.width * r.height > 4000) {
          lightSurfaces.push(`${name(el)} ${Math.round(r.width)}x${Math.round(r.height)}`);
        }
      }
    }

    results.push({
      path,
      overflowPx: Math.max(0, document.documentElement.scrollWidth - vw),
      overflowing,
      lowContrast,
      ...(theme === 'dark' ? { lightSurfaces } : {}),
    });
  }

  try { await router.push(startPath); } catch (e) { /* best effort */ }
  const failing = results.filter(r => r.error || r.overflowPx > 0 || r.lowContrast?.length || r.lightSurfaces?.length);
  return { viewport: `${window.innerWidth}x${window.innerHeight}`, theme, routes: results.length, failing: failing.length, results: failing.length ? failing : 'all routes pass' };
}
