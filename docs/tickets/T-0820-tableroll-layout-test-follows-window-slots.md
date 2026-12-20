---
id: T-0820
title: TableRoll layout test reads the turn-controls slot from windowSlots.css
status: done
owner: builder
scope: frontend
created: 2026-12-20
---

## Goal

No visible change. The full frontend unit suite is green again: `TableRoll.layout.test.ts` checks the turn-controls
slot position where it now lives.

## Context

- Found by T-0817's full `npx vitest --run` (2026-12-20): 1 failure, pre-existing and unrelated to that ticket.
- `frontend/src/domains/dice/TableRoll.layout.test.ts:29-35` reads
  `game-shell/components/TurnControls/TurnControls.module.css` and expects
  `right: calc(var(--activity-w, 0px) + 16px);`, but the slot rule moved to `windowSlots.css` in an earlier window-slot
  ticket (T-0740 per the builder note; confirm with `git log -S`).
- Orchestrator wrote this ticket on the user's OK 2026-12-20.

## Steps

1. Find where the turn-controls `right:` rule lives now (`git log -S "--activity-w" -- frontend/src`).
2. If the rule only moved: point the test at the new file and selector, keeping the same intent (the slot stays
   left of the Activity feed). If the rule's value changed on purpose: assert the current value and quote the
   commit in a comment.
3. Do not change CSS or components.

## Done when

- `npx vitest --run` (full frontend) is green.
- The test still fails if the slot's `right` stops accounting for `--activity-w`.

### Anti-vacuity

Temporarily change the `right:` rule in its new file -> the test is red; revert.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/dice
npx vitest --run
```

## Out of scope

- Any CSS/TSX change, `frontend/e2e/**`, `frontend/package.json`.

## Result

- Changed `frontend/src/domains/dice/TableRoll.layout.test.ts` only: the slot `right:` checks now read `frontend/src/styles/windowSlots.css`. Asserts `[data-window-slot="turn-cards"]` and `[data-window-slot="turn-actions"]` use `right: var(--slot-right-inset);`, that `--slot-right-inset` is `calc(var(--activity-w, 0px) + var(--slot-edge))`, and `--slot-edge: 16px` (same value as before the T-0740 move; intent unchanged - slots stay left of the Activity feed). `.cardZone`/`.actionZone` min-width/width checks still read TurnControls.module.css.
- QA: `npx tsc --noEmit -p tsconfig.app.json` ok; `npx eslint src/domains/dice` clean; `npx vitest --run src/domains/dice` 3 files / 9 tests green.
- Full `npx vitest --run` (frontend): 497 passed, 1 failed - `src/domains/agenda/AgendaOverlaySpecial.test.tsx:248` (unrelated, T-0819 in progress on agenda). TableRoll.layout.test.ts green in the full run.
- Skipped: e2e, CSS/TSX checks (out of scope, no non-test changes).

### Anti-vacuity

- Temporarily changed `right: var(--slot-right-inset);` to `right: 16px;` in `[data-window-slot="turn-cards"]` (windowSlots.css) -> `TableRoll.layout.test.ts` failed 1/4 at line 39 `expect(slot).toMatch(/^\s*right:\s*var\(--slot-right-inset\);/m);` ("shifts left of the strategy-card slot...").
- Reverted the CSS line -> 4/4 green; `git diff -- src/styles/windowSlots.css` is empty.
