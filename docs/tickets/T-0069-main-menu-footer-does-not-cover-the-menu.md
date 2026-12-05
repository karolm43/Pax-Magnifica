---
id: T-0069
title: The server status in the main menu footer no longer covers the last menu entry
status: done
owner: builder
scope: frontend
created: 2026-12-05
---

## Goal

At 1366 x 768 the line "Network lobby open" (or "Local server" / "Connected to host") in the main menu footer is
drawn over the caption of "Settings". Every menu entry and the status are readable at every common size.

## Context

- Seen in `frontend/test-results/T-0047/menu-1366.png` (bottom left). User decision 2026-12-05: fix it.
- `frontend/src/pages/MainMenu.tsx:273-296` (nav ends with Settings; `footer` with `styles.status` and
  `styles.footerNote`), styles in `MainMenu.module.css`. The menu got one entry more in T-0047 ("Training game"),
  which probably pushed Settings into the footer.
- Plain layout fix: the nav and the footer must not overlap (the footer sits below the nav, or the nav gets room /
  scrolls), no new look, fonts or colours.

## Steps

1. Find why the footer overlaps (absolute footer over a nav taller than the space left).
2. Fix it in CSS so that nothing overlaps at 1366 x 768, 1600 x 900, 1920 x 1080 and 1280 x 720, host and guest menus.
3. Pictures before/after at 1366 x 768 and 1280 x 720 in `frontend/test-results/T-0069/` (own servers, not :8000/:5173).
4. A test guard where possible (e.g. `MainMenu.test.tsx` that the footer is outside the nav landmark); the visual
   proof is the pictures.

## Done when

- The pictures show every menu caption and the status line readable, none over another.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages/MainMenu.tsx
npx vitest --run src/pages
```

## Out of scope

- Other pages, the menu entries themselves, `DevFx*` pages (another builder works there), backend.

## Result

Cause: `.left` (logo + nav) lives in the `1fr` grid row above the footer but is not clipped, so a
host menu with a loaded save (nine entries: Continue ... Settings) grew taller than its row and
painted over the footer row. Reproduced at 1280x720 (caption 38.6 px into the footer) and 1366x768
(26.5 px) - the same defect as `T-0047/menu-1366.png`.

Changed files:
- `frontend/src/pages/MainMenu.module.css` - `.left` is clipped to its row (`overflow-y: auto`,
  `justify-content: safe center`), so the nav can never be drawn over the footer; it scrolls instead
  as a last resort. New `@media (max-height: 940px)` tightens the left gap / padding-top, the nav gap
  and the nav-item block padding, so the tall host menu fits above the footer without scrolling.
  1920x1080 is untouched (its after picture is byte-identical to the before one).
- `frontend/src/pages/MainMenu.test.tsx` - two guards: the footer is outside the `Main menu` landmark
  and follows it in the DOM, the status text lives in the footer (`Local server` / `Connected to host`)
  and not in the nav, and `Settings` is the last nav button. (The uncommitted T-0047 Training-game
  edits already in this file were kept.)
- `frontend/test-results/T-0069/` - `before-*.png`, `after-*.png`, `after-guest-*.png` and the
  `measure.mjs` capture script (own servers only).

Geometry, host menu with a real loaded save so "Continue" is present (own servers: backend :8197 on a
temp copy of a save, Vite :5397, both stopped afterwards; `saves/` untouched):

| size | before | after |
| --- | --- | --- |
| 1280x720 | caption 38.6 px under the footer | 14.6 px clear |
| 1366x768 | caption 26.5 px under the footer | 27.6 px clear |
| 1600x900 | 7.1 px clear (nav box overflowed 2 px) | 64.4 px clear |
| 1920x1080 | clear | clear, picture unchanged |

Guest menu (fewer entries, "Connected to host"): clear at all four sizes. Extra spot checks:
1920x900 52.8 px, 1366x940 107.1 px, 1920x941 14.7 px - all clear, no scrolling in the left column.

QA (run in this session):
- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint src/pages/MainMenu.tsx` - "No issues found", exit 0 (`MainMenu.test.tsx` also clean).
- `npx vitest --run src/pages` - 2 files, 16 tests passed (8 in `MainMenu.test.tsx`).

Skipped: `npm run build` (no imports, assets or Vite config changed); backend/ruff/mypy (frontend-only).

Notes: 1600x900 and other heights up to 940 now use the compact spacing, so the menu is a little
denser there - the only way to keep all nine entries readable without scrolling. Below 1100 px width
the menu keeps its single-column page scroll; in a short narrow window the left column may still
scroll internally (pre-existing, outside this ticket's sizes).
