---
name: html-editorial-design
description: Design rules for generating standalone, offline-ready HTML reading and review artifacts with editorial typography, low-glare dark/light themes, mobile-first UX, and vanilla JS/CSS interactivity.
---

# HTML Editorial Design Skill

Use this skill when generating standalone HTML reading, documentation, or review artifacts. Prioritize **technical-manual clarity and editorial typography** over generic SaaS/AI dashboards.

---

## 1. Eye-Fatigue-First Typography & Palette

- **Dual Theme with `localStorage` Persistence:**
  - **Warm Low-Glare Dark Mode (Default):** Background `#141619`, surface `#1c1f24`, border `#2d323b`, primary text `#e2e0d8`, muted text `#9aa0a6`, accent `#6cb6ff` (blue) and `#e59866` (warm amber for warnings).
  - **Warm Paper Light Mode (Toggle):** Background `#f6f3ec`, surface `#ede9df`, border `#d6d0c4`, primary text `#23211d`, muted text `#635e54`, accent `#1d5fa7`.
  - Persist selection in `localStorage.getItem('tmg-theme')` and apply `data-theme="light|dark"` on `<html>` before first paint to prevent flash.
- **Editorial Measure & Rhythm:**
  - Max reading width: `max-width: 65ch; margin: 0 auto;`
  - Body line-height: `1.65`; base font-size: `clamp(1rem, 0.95rem + 0.25vw, 1.125rem)`.
  - Heading scale: clean `1.25`–`1.333` ratio with generous top margins (`2.2em`).
- **System Font Stacks Only (Zero External CDNs):**
  - **Body (Sans/Serif):** `system-ui, -apple-system, "Segoe UI", Roboto, Georgia, serif` (or clean sans `-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif`).
  - **Code / Technical:** `ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace`.
- **Anti-Patterns (Strictly Prohibited):**
  - No purple/neon gradients, no glassmorphism, no heavy drop shadows (`box-shadow` > `2px`), no decorative SaaS cards.

---

## 2. Mobile-First Reading UX

- **Sticky Minimal Top Bar (`height: 48px`):**
  - Left: TOC drawer toggle button (`☰`) + concise lesson/document title (truncated with `text-overflow: ellipsis`).
  - Right: Prev (`←`) / Next (`→`) lesson links + Theme toggle (`◐`).
- **Slide-Over TOC Drawer:**
  - Collapsible `<nav>` drawer listing headings (`h2`, `h3`) and lesson index; closes automatically on link tap or `Escape`.
- **Touch-Friendly Spacing & Tables:**
  - Minimum tap target: `44px × 44px` for all buttons and nav links.
  - Wrap every `<table>` in `<div class="table-scroll">` (`overflow-x: auto; -webkit-overflow-scrolling: touch;`) so wide tables never break mobile viewport width.

---

## 3. Interactive Technical Elements (Vanilla JS/CSS Only)

Zero frameworks, zero build steps, zero external scripts.

- **Collapsible Callouts (`<details>/<summary>`):**
  - Convert Obsidian `[!FAQ]-` blocks into native `<details>` (closed by default) with a clear `<summary>` question header.
  - Style `[!NOTE]`, `[!TIP]`, `[!IMPORTANT]`, and `[!WARNING]` with a crisp `3px` left border and subtle surface tint—no heavy boxes.
- **Diagram Lightbox (SVG & Images):**
  - Every `<svg>` and `<img>` inside `<figure>` is tappable/clickable to open a fullscreen `<dialog>` or fixed overlay.
  - Include `+` / `−` / `Reset` zoom buttons, pinch-to-zoom / wheel-zoom support, and `Escape` / tap-backdrop to close.

---

## 4. Offline PWA Readiness

- **Relative Links Only:** All internal navigation, stylesheets, scripts, and media (`../images/*.svg`, `../photos/*`) must use relative paths.
- **Self-Contained Assets:** Bundle shared CSS (`styles.css`) and JS (`app.js`) locally alongside the HTML output.
- **Minimal PWA Shell:**
  - `manifest.json` with `name`, `short_name`, `start_url: "./index.html"`, `display: "standalone"`, `background_color: "#141619"`, `theme_color: "#141619"`.
  - `sw.js` Service Worker using a cache-first strategy (`caches.open('tmg-reader-v1')`) that pre-caches `index.html`, all lesson HTML files, `styles.css`, `app.js`, and referenced `.svg` / photo assets for 100% offline reading.
