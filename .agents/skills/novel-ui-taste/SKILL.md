---
name: novel-ui-taste
description: >-
  Anti-slop UI design and visual polish skill tailored for Novel Studio
  (editorial dashboard, glossary tables, side-by-side chapter editor) and the
  Light Novel Web Reader. Use whenever designing, restyling, polishing, or
  reviewing HTML/CSS/JS interfaces in web/ or when the user asks to improve
  layout, readability, spacing, or visual quality. Do NOT use for backend
  Python pipeline logic, prompt engineering, or glossary data cleanup.
---

# Novel UI Taste (Anti-Slop Frontend Standard)

Apply disciplined editorial UI craft to `web/studio.html` (high-signal workspace) and the Web Reader (calm long-form reading), avoiding generic "AI template" bloat.

## 1. Functional Preservation Gate (Hard Guardrail)
- **Never break existing hooks:** Preserve all existing DOM `id` attributes, `data-*` hooks, form field names, JS event bindings, SSE handlers, and request locks (e.g., busy/disabled states during async API calls).
- **Separate style from logic:** If a redesign requires restructuring markup, verify every JS selector (`getElementById`, `querySelector`) still resolves before finishing.

## 2. Dual-Surface Design System (Studio vs. Reader)
Define CSS custom properties (`:root`) for surfaces, borders, text hierarchy, and semantic accents before styling components:
- **Studio Dashboard (`web/studio.html`):** Crisp neutral canvas (`#F8FAFC` / `#FFFFFF` or balanced dark mode), subtle `1px` borders, high information density without crowding. Use a single primary accent color; reserve semantic colors strictly for state:
  - **Sandbox / Dry-run mode:** Clear amber indicator so users never confuse sandbox output with production writes.
  - **Destructive / Mutating actions:** Muted red only on hover/confirm (never screaming neon buttons).
  - **Live SSE / Running jobs:** Quiet inline progress/spinner + locked trigger button to prevent double-submit.
- **Web Reader (`web/`):** Distraction-free chrome (collapsible top/bottom bar), constrained reading measure (`65–75ch`), optional surface themes (Light, Warm Paper/Sepia, Dark) with comfortable contrast (`#1E293B` on `#FFFFFF` or `#FAF7F0` — never pure `#000` on harsh `#FFF`).

## 3. Clarity, Hierarchy & Anti-Slop Rules
- **One primary action per zone:** Every toolbar, card, and modal has at most one filled primary button; secondary controls stay quiet (subtle border/ghost surface, zero competing gradients).
- **Replace noisy emojis with crisp SVG icons:** Use uniform `16px` monochrome inline SVG icons in buttons, tabs, and headers instead of mixed emojis.
- **Earn every pixel in tables:** Sticky table headers for long lists (1,000+ glossary entries), no duplicated data across adjacent columns, clean text truncation with full detail on row expand/drawer.
- **Compact grouped toolbars:** Group related parameters (e.g., batch size, window selector + run trigger) cleanly using `gap-2`, aligned baselines, and zero vertical collisions on wrap.

## 4. Mixed-Script Typography (Vietnamese ↔ Japanese)
- **Vietnamese UI & Prose:** Clean sans-serif with full diacritic support (`Be Vietnam Pro` / `Inter` / system UI) for dashboard; optional serif (`Lora` / `Newsreader`) for Reader mode. Line height `1.65–1.8` for long-form prose.
- **Japanese Raw Panes:** Use readable Japanese sans-serif (`Noto Sans JP` / `Hiragino Sans` / `Yu Gothic`) for multi-line raw chapters — **never monospace for long JP prose**.
- **Monospace (`JetBrains Mono` / `ui-monospace`):** Strictly reserved for entity IDs (`[CHAR-001]`), short JP canonical terms in glossary cells, prompt tags, and technical logs.

## 5. Equal Margins, Spacing & Quiet Motion
- Consistent container padding (`12px–20px`) and aligned outer edges across desktop (`1280px–1440px`) and mobile (`390px`).
- Micro-interactions stay subtle (`150ms` border/background transitions, visible keyboard focus rings). No decorative carousels, glassmorphism abuse, or heavy animations.

## 6. Real Browser Verification Gate
Before marking any UI task complete, inspect the live rendered page in a real browser at both desktop (`1440px`) and narrow (`390px`) viewports:
1. Zero horizontal overflow, clipped buttons, or colliding wrapped controls.
2. All tabs, filters, modals, split panes, snapshot/undo controls, and async states function cleanly.
3. Zero console errors, uncaught JS exceptions, or broken static asset paths.
