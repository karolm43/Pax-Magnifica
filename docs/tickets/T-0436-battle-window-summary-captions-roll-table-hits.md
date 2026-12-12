---
id: T-0436
title: Battle window - summary not under Close battle, fleet captions do not overlap, roll table shows it scrolls, assign-hits box stays in view
status: done
owner: designer
scope: frontend
created: 2026-12-12
---

## Goal

In the combat window every piece is readable: the battle summary sits above the "Close battle" button, not
under it; the background fleet captions do not overlap each other; the combat-roll table either fits or clearly
shows there is more below; when Munitions Reserves and a reroll block are shown, the assign-hits box (text, Auto,
Clear, Confirm losses) is still fully visible.

## Context

- Findings (`docs/audit/2026-12-09/WINDOWS_REVIEW.md`): item 4 (summary under "Close battle"; shots 22.3, 22.1
  unit icon over the button, 07.3 text scrolls under a sticky see-through disabled button), item 5 (background
  captions overlap, 09.1, 07.3), item 6 (roll table cut, no scroll cue; 02.1, 02.2 AFB row, 06.1, 18.1, 19.1,
  10.3, 31.2), N1 (assign-hits box pushed below the fold, 18.3).
- Files: `frontend/src/domains/battle/BattleCenter.tsx:159-188` (roll table), `:550`, `:572` (Munitions / reroll
  blocks), `:617-653` (summary + Close battle); `BattleFleet.tsx:1007-1009` (captions);
  `BattleOverlay.module.css:1401-1412` (`.center`), `:4483-4489` (sticky button).
- Shot keys can be reproduced in the dev UI page (`frontend/src/pages/DevUiPage.tsx`) or via the window sweep
  `frontend/e2e/audit/windows.audit.ts`.

## Steps

1. Close battle: the sticky footer gets an opaque background and the summary is laid out before it with bottom
   padding equal to the footer height; unit icons never overlap the button.
2. Captions: `BattleFleet.tsx` - captions of neighbouring fleets do not overlap (truncate one line with full text
   in `title`, or stack them).
3. Roll table: `.center` - a visible scroll cue (fade + "more below" affordance) when content overflows; the AFB
   row included.
4. Assign hits: Munitions Reserves offer and the reroll block collapse to compact rows (or move above the roll
   table) so the assign-hits box with its buttons stays in view at 1280x800.
5. Tests: role-based vitest in `frontend/src/domains/battle` - Close battle button and Confirm losses are present
   and not `aria-hidden` when Munitions + reroll blocks are present.

## Done when

- The listed shot states look right at 1280x800 and 1920x1080 in the dev UI page.
- Vitest green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle
```

## Out of scope

- Names cut in battle header / roll boxes (T-0438). Combat rules, backend.

## Progress

- Plan: Close battle in an opaque sticky `.closeBar` footer (BattleCenter DONE block); `.wiped` caption
  (BattleFleet.tsx:1007) one line + ellipsis + `title`; `useMoreBelow` scroll cue on `.center`; the
  assign-hits card sticky at the bottom of `.center` (opaque) so Auto/Clear/Confirm stay in view while
  Munitions / reroll blocks (BattleRelicTools, decision slot) scroll above it.
- Done: code, `battleCenterLayout.test.tsx`, QA green. Next: none (visual sweep left to orchestrator).

## Result

Files:
- `frontend/src/domains/battle/BattleCenter.tsx` - `useMoreBelow` (scroll / resize / every render) +
  `ScrollCue` ("More below" button over a fade; click scrolls 70 % of the column); "Close battle" and its
  fallback waiting text moved into a `.closeBar` footer after the summary; the assign-hits card is
  `role="group" aria-label="Assign hits"` and carries the cue; without a sticky footer the cue docks in
  `.cueDock` at the column's end.
- `frontend/src/domains/battle/BattleOverlay.module.css` - `.center` exposes `--center-pad-x/-y` and an
  opaque `--center-floor`; `.closeBar` sticky, z-index 3, opaque, spans the side padding, box-shadow copy
  covers the bottom padding (item 4: no see-through button, no unit icon over it); `.actionCard[data-assign]`
  sticky at the bottom on the opaque floor (N1); `.cueDock` / `.scrollCue` / `.scrollCueBtn` (12 px, item 6,
  AFB row included since it is the same column); `.wiped` one line + ellipsis + `max-width: 100%` (item 5).
- `frontend/src/domains/battle/BattleFleet.tsx` - `WipedCaption` with the full text in `title`.
- `frontend/src/domains/battle/battleCenterLayout.test.tsx` (new, 8 tests) - with Munitions Reserves +
  Crown of Thalnos reroll present, Auto / Clear / Confirm losses are reachable by role and not
  `aria-hidden`; Close battle is in the last footer after the summary and not hidden; the cue appears /
  disappears with scroll geometry and hangs on the assign box when that is the footer; CSS contracts.

N1 deviation from step 4: instead of collapsing the Munitions offer / reroll block (they live in
`BattleRelicTools.tsx` and the decision slot, outside this ticket's files) the assign-hits box sticks to
the column's bottom, so it is always in view and the tools scroll above it. Same goal, no change to
those components.

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint src/domains/battle` - exit 0.
- `npx vitest --run src/domains/battle src/styles` - 46 files, 436 tests passed (incl. minFontSize guard).

Skipped: the 1280x800 / 1920x1080 visual check. `DevUiPage.tsx` has no battle overlay, so the shot
states (22.1, 22.3, 07.3, 09.1, 18.3, 02.2) need the window sweep (`frontend/e2e/audit/windows.audit.ts`),
which needs a backend run - left to the orchestrator. One thing to eyeball there: whether Chrome sticks
`bottom: 0` at the scrollport edge or inside `.center`'s bottom padding; the `.closeBar` shadow covers
both cases, the sticky assign box may show a <=16 px band of scrolled text under it.

### Attempt 2

Review CHANGES_REQUESTED (no blockers, N1 deviation accepted). Changes, all in `frontend/src/domains/battle/`:
- NIT 2: `.actionCard[data-assign]` gets the same bottom-padding cover as `.closeBar`
  (`box-shadow: 0 var(--center-pad-y, 16px) 0 var(--center-floor), …`), so the <=16 px band noted above is
  gone. In flow the copy only covers the 12 px gap and the hairline top of the last-volley block, no text.
- NIT 3: the "More below" button uses `buttonClass("default", "sm", styles.scrollCueBtn)` (same look as the
  dice-tool buttons); `.scrollCueBtn` keeps only `gap` and `pointer-events: auto`.
- NIT 4: comment over `.closeBar` says the `z-index: 3` of `.closeBar`, `.actionCard[data-assign]`,
  `.cueDock` is local to `.center`'s own stacking context.
- Tests (`battleCenterLayout.test.tsx`, still 8): the 12 px font-size check is replaced by "the cue carries
  the same ds classes as Select misses and `.scrollCueBtn` sets no font/background/border"; the assign-box
  CSS test also checks the padding-cover shadow.

### Anti-vacuity

Real run (PowerShell, file bytes backed up, one mutation at a time, `npx vitest --run
src/domains/battle/battleCenterLayout.test.tsx`, then `WriteAllBytes` restore; hashes compared):

| mutation (temporary revert) | result |
|---|---|
| `.wiped` without `white-space: nowrap` | 1 failed: "cuts the caption to one line and keeps the full text on hover" |
| `{cue}` never rendered (`moreBelow && false`) | 3 failed: "shows 'More below' …", "hangs the cue on the assign-hits box …", "draws the cue with the ds button …" |
| `.closeBar` `position: relative` | 1 failed: "gives the footer an opaque floor …" |
| `.actionCard[data-assign]` `position: relative` | 1 failed: "keeps the assign-hits box on an opaque plate stuck to the column's bottom" |
| Close battle back directly in `.result` (footer div removed, as before T-0436) | 1 failed: "renders Close battle after the summary, in its own footer" (`expected 'VictoryThe Federation of Sol…' not to contain 'Victory'`) |

A first attempt at the last row swapped the class for `display: contents` and stayed green: that kept a
wrapper div, so it was not a real revert. The row above is the real pre-change shape. After every row the
files were byte-identical to the backup (`restored byte-identical: True`).

QA after restore (frontend/): `npx tsc --noEmit -p tsconfig.app.json` exit 0; `npx eslint src/domains/battle`
exit 0; `npx vitest --run src/domains/battle src/styles` 46 files, 436 tests passed.

Still skipped: the visual check at 1280x800 / 1920x1080 (window sweep needs a backend; see above).
