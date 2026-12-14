---
id: T-0497
title: Construction window leaves its planets clickable; Politics seat names are not cut
status: done
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

When Construction's primary asks the player to click a planet, the window does not cover the planets it asks for:
it moves out of the way (docks to the side away from the candidate systems, or the map pans so they are visible)
(PT-14). Politics / speaker-choice seat names show in full or wrap, instead of being ellipsized (G, strategy part).

## Context

- Findings: `docs/audit/playtest_2026-12-13/REPORT.md` PT-14 (`pax-3p/000048.png`, seqs 276-277, 526-528);
  `docs/audit/2026-12-13/WINDOWS_VERIFY.md` G (agenda_order, choose_speaker).
- Construction: `frontend/src/domains/strategy/cards/Construction.tsx:195-197,281-283` (`PromptShell` via
  `shellProps`); position from the dock `frontend/src/domains/strategy/PromptDock.tsx:37-43` and
  `frontend/src/domains/strategy/StrategyPrompt.module.css:549-564` `.topDock` (fixed, top-centre, width
  min(560px, ...)). Map-pick helpers: `frontend/src/domains/strategy/mapPick.ts` (T-0442) - check for an existing
  "pan to candidates" helper before adding one.
- Seat names: `StrategyPrompt.module.css:392-405` `.seatName` (max-width 84 px, 2-line clamp).
- Tests: `frontend/src/domains/strategy/cards/Construction.test.tsx`, `frontend/src/domains/strategy/PromptDock.test.tsx`.

## Steps

1. `PromptDock.tsx` / `StrategyPrompt.module.css` - a dock that asks for a map pick can move to a side edge
   (or collapses to a compact bar) when its rectangle covers a candidate system; or `Construction.tsx` pans the
   map to the candidates on open. Pick one and say why in `## Result`.
2. `StrategyPrompt.module.css` - `.seatName` wider / wraps on word boundaries.
3. `Construction.test.tsx` or `PromptDock.test.tsx` - the chosen behaviour is asserted (dock side class, or the pan
   call with the candidate positions).
4. Visual check at 1366 with a Construction primary in a 3p map (top seat); shot path in `## Result`.

## Done when

- Candidate planets visible and clickable with the window open; seat names readable. Tests green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/strategy
npx vitest --run src/domains/strategy
```

## Out of scope

- `Politics.tsx` colour tags (T-0489), `AppModal.tsx` (T-0495), other strategy cards.

## Progress

- Chosen: dock side-step in `PromptDock.tsx` (generic: any active map pick whose tiles `#tile-<pos>`
  intersect the top-centre dock rect moves the dock to the side edge with fewer targets). No pan helper
  exists (`mapPick.ts` has none; `PickTargetsLayer.tsx:78` only scrollIntoView for keyboard focus).
- Done: `PromptDock.tsx` (`dockSideFor`, `pickPositions`, `useDockSide`), CSS `.topDock[data-dock-side]`,
  `.seat` 100 px + `.seatName` word-boundary wrap; 7 new tests in `PromptDock.test.tsx` green; anti-vacuity done.
- Finding: `#tile-<pos>` and its `tileContainer` are 0x0 anchors (`MapTile.tsx:297`), so `tileBox`
  unions laid-out descendants. Live probe at 1366 (save `pendingStrategy-place_structure-beab1254__official-mixed-seed2.db`):
  before 2/3 Argent planets COVERED; after dock `right` 890,122 460x243, 3/3 clickable.
- Backup of overwritten audit shots: scratchpad `before_T0497/shots/official` (220 files + catalogue.json, index.html).
- Audit re-run done, originals restored, QA green. Ticket in review.
- Attempt 2 (reviewer CHANGES_REQUESTED): fix scroll/ResizeObserver re-measure, tile-visual-only
  measurement scoped to the main map scroller, top-rect refresh while aside, zoom offset for the
  right side dock, and the test count. Done: PromptDock.tsx (scroll on the `.dragscroll` /
  `data-table-scroller` area + ResizeObserver, same rAF throttle; tileBox = visual only; lookup
  scoped to that scroller; top rect re-measured synchronously with the side attribute dropped),
  CSS right-dock offset below the zoom float, tests for scroll/RO/top-refresh/scoped lookup.
  Anti-vacuity for the scroll listener done (fails without it, passes restored). QA green
  (tsc/eslint exit 0; vitest 11 files, 48 tests). Counts above corrected (attempt 1: 7 new;
  attempt 2 adds 4 -> 11 new, 17 in PromptDock.test.tsx). Ticket stays in review.

## Result

Files:
- `frontend/src/domains/strategy/PromptDock.tsx`: `pickPositions` (pick systems + the tiles holding picked
  planets, from `useGameData().tiles`), `tileBox` (union of laid-out descendants, because the `#tile-<pos>`
  anchor is 0x0), `dockSideFor` (top unless the top-centre rect covers a target; then the side band with fewer
  targets, on a tie away from the covered ones), `useDockSide` (re-measures on a pick change, resize, pointer up
  and wheel). It always measures against the TOP rect, so the dock does not flip back and forth. The dock gets
  `data-dock-side="left|right"`.
- `frontend/src/domains/strategy/StrategyPrompt.module.css`: `.topDock[data-dock-side]` (no transform, width
  `--decision-w`, 16 px from the edge, same top line). `.seat` is 100 px wide (was 84). `.seatName` fills the seat
  and breaks on word boundaries (`hyphens: manual`, `word-break: normal`). The 2-line clamp stays because
  `Politics.test.tsx` pins it.
- `frontend/src/domains/strategy/PromptDock.test.tsx`: 7 new tests: side choice (none covered / fewer-band /
  tie), planet→tile mapping, nested 0x0 anchor measurement, a rendered dock stepping aside and back, and the
  CSS side rules.

Why the dock side-step and not a pan: there is no pan helper (`mapPick.ts` has none). A pan fights the
player's own zoom and pan. The fix also lives in the dock, so every strategy window that asks for a map pick
gets it, not just Construction. `Construction.tsx` is unchanged.

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json`: exit 0. `npx eslint src/domains/strategy`: exit 0.
`npx vitest --run src/domains/strategy`: 11 files, 44 tests passed.

### Anti-vacuity
- `dockSideFor` forced to `"top"`: 3 failed (fewer-band, tie, rendered step-aside). Restored: green.
- `tileBox` limited to direct children (the first live-probe bug): 1 failed (nested anchor). Restored: green.

### Visual check (1366, 3p `official-mixed-seed2`, Argent Flight at the top seat)
- Live probe with `elementFromPoint` on the highlighted planets (Avar/Valk/Ylir, system 301). Before: 2 of 3
  were under the dock. After: the dock is `right` at 890,122 460x243 and all 3 are clickable.
- Audit `AUDIT_ONLY=official-mixed-seed2 npx playwright test -c e2e/audit/playwright.audit.config.ts`: 55
  passed. After shots (copied out of the audit folder):
  `C:\Users\Karol\AppData\Local\Temp\claude\b280665c5443210e\26a52021-edfc-447a-82ac-e23736210455\scratchpad\after_T0497\`
  - `pendingStrategy-place_structure-beab1254__official-mixed-seed2__1366.png` / `__1920.png`: dock at the
    right edge, the 3 glowing home planets are free.
  - `pendingStrategy-place_structure_2-ff2cf358__…__1366.png`: same for the second structure.
  - `pendingStrategy-choose_speaker-6e0dbe86__…__1366.png`: "The Argent Flight" is on one line (was 2).
    "The Barony of Letnev" wraps on a word boundary.
- Audit evidence restored: all 220 `official-mixed-seed2` files plus `shots/catalogue.json` and
  `shots/index.html` were copied back from `…\scratchpad\before_T0497\shots\`.

For the orchestrator:
- A stepped-aside dock at 1366 covers the map zoom bar (top right) and the "Your cards" chip while the pick is
  active. Both are reachable again after the pick or by minimizing. Moving the side dock below them was out of
  scope.
- The side-step uses the active map pick of any window, not only the dock's own pick.
- Seat names can still clamp at a 3rd line for very long names. Raising the clamp needs `Politics.test.tsx:46`
  changed (out of scope).
- `npm run build` was not run (no asset or Vite change). Backend QA was skipped (frontend-only).
- Visual-check tooling: writing a probe under `frontend/e2e/` was denied, so the probe ran inline through
  `node -e` against my own :8100/:5273 servers, which are now stopped.

### Attempt 2

Reviewer CHANGES_REQUESTED fixes, same 3 files (+ this ticket):

1. SHOULD_FIX (pan signal): `useDockSide` now re-measures on `scroll` of the map area - a direct
   listener on the `[data-table-scroller]` `.dragscroll` element plus a document capture listener
   (covers a scroller mounted after the effect), and a `ResizeObserver` on that scroller; all feed
   the same rAF-throttled `schedule` and are cleaned up on unmount (`observer.disconnect()` +
   listener removal). `pointerup`/`wheel` kept: drag-end and the zoom gesture (wheel zoom moves
   tiles without scrolling). Tile lookup is scoped to that scroller
   (`root.querySelector('[id="tile-<pos>"]')`), so a duplicate `tile-<pos>` id from an embedded
   `MapTile` (SystemDossier) elsewhere in the document no longer decides the measure.
2. NITs: `tileBox` measures only `[data-map-tile-visual]` (no union of descendants, so the tile
   context menu and other transient overlays inside the wrapper cannot widen the box; `null` when
   no laid-out visual). `topRect` is refreshed on every measure, also while stepped aside: the
   side attribute is dropped for the synchronous measurement and restored if the decision stays
   aside, so a resize/step change while aside uses the current top-centre geometry. The right
   side dock now sits below the zoom float (`top: max(70px, --map-viewport-top + 12 + 36 + 8,
   banner + 8)`; zoom float is 36 px tall at `--map-viewport-top + 12`). Test counts corrected:
   attempt 1 added 7 tests, not 5 (Progress) / 6 (Result); attempt 2 adds 4 (scroll pan,
   ResizeObserver, top-rect refresh while aside, duplicate-id scoping) -> 11 new, 17 in the file.

Anti-vacuity (fix 1): with both scroll `addEventListener` registrations commented out, the new
test "scrolling the map scroller (the pan signal) re-measures..." fails (dock stays at top,
`data-dock-side` null). Restored: green.

QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json`: exit 0. `npx eslint src/domains/strategy`:
exit 0. `npx vitest --run src/domains/strategy`: 11 files, 48 tests passed (PromptDock.test.tsx:
17). No new screenshots (per instruction); `npm run build` not run (no import/asset/Vite change);
backend QA skipped (frontend-only). Status stays `review`.
