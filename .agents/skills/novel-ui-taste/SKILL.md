---
name: novel-ui-taste
description: >-
  Anti-slop UI design and visual polish skill tailored for Novel Studio (editorial dashboard, glossary tables, side-by-side chapter editor) and the Light Novel Web Reader. Use whenever designing, restyling, polishing, or reviewing HTML/CSS/JS interfaces in web/ or when the user asks to improve layout, readability, spacing, or visual quality.
---

# Novel UI Taste (Anti-Slop Frontend Standard)

Apply Taste Skill discipline tailored specifically to editorial tools (`web/studio.html`) and long-form reading interfaces (`web/`), avoiding generic "AI-made" template clutter.

## Core Principles

1. **Clarity & Hierarchy First:**
   - Every toolbar, card, and table must have one clear primary action; secondary actions stay visually quiet (subtle border/surface, never competing bright gradients).
   - Never repeat the same data across adjacent columns or labels (every column must earn its horizontal width).

2. **Equal Margins & Breathing Room:**
   - Maintain consistent padding inside cards, modals, and toolbars (`12px–20px`), with even left/right content edges across desktop (`1280px–1440px`) and mobile (`390px`).
   - Prevent wrapped button groups from colliding vertically (`gap-2`, aligned baselines, no cramped multi-line pill labels unless intentional).

3. **Typography & Reading Ergonomics:**
   - Long-form reading & side-by-side editing panes require comfortable line height (`1.6–1.75`), clear contrast (`slate-800` on `white` or soft warm paper, never harsh pure black on blinding white or unreadable faint grey), and monospace strictly reserved for IDs, Japanese raw strings, and logs.
   - Keep prose line length constrained in reader mode (`65–75ch`) while letting split-pane editors expand cleanly.

4. **Quiet Micro-Interactions (No Flashy Bloat):**
   - Subtle hover states (`border`, `bg` shift, crisp `150ms` transition) and clear active/focus rings on inputs, dropdowns, and buttons.
   - Avoid decorative carousels, heavy animations, or scroll-jacking shaders that slow down or distract from reading and editing.

5. **Real Browser Verification Gate:**
   - Before claiming any UI change is complete, inspect the rendered page in a real browser (using the `browser` subagent at desktop and narrow viewports) and verify:
     - Zero horizontal overflow, clipped buttons, or overlapping labels.
     - All interactive controls (filters, modals, tabs, split panes) open, close, and update cleanly.
     - Zero console errors or broken static asset paths.
