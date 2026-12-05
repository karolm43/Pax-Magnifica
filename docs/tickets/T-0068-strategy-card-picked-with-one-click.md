---
id: T-0068
title: A Strategy Card is picked with one click, also while its details are open
status: done
owner: builder
scope: frontend
created: 2026-12-05
---

## Goal

In the strategy phase the player clicks a Strategy Card once and it is picked. Today at 1366 x 768 the first click
only closes the card's hover details and a second click is needed; a new player thinks the click did nothing.

## Context

- Found by T-0047 (`docs/tickets/T-0047-training-game.md`, "Open questions"): in `frontend/e2e/training-game.e2e.ts`
  the first press closes the card's hover details, the second picks the card. User decision 2026-12-05: fix it.
- Picking: `frontend/src/shared/ui/StrategyCardPicker/` (`useStrategyPicker.ts:77,147` -> `pickStrategyCard`),
  the table `frontend/src/domains/game-shell/components/StrategyCardTable/`, the zone in
  `game-shell/components/TurnControls/TurnControls.tsx:476`. Find which element takes the first click (an open
  tooltip/popover layer over the card, an outside-click handler that swallows the event, or the details panel
  covering the card's button).
- The details (hover preview) stay; only the click must go through to the pick. Picking stays manual (AGENTS.md:
  no auto choice); a card that cannot be picked still cannot be picked.

## Steps

1. Reproduce at 1366 x 768 (unit test first; a browser check on own servers if the cause is a layer).
2. Fix the cause so that one click on a pickable card picks it, whether its details are open or not. Do not remove
   the details and do not add a confirmation.
3. Tests: in `StrategyCardPicker.test.tsx` and/or `StrategyCardTable.test.tsx`, by ARIA role: details open ->
   one click on the card -> `pickStrategyCard` called once. In `e2e/training-game.e2e.ts` remove the second press.

## Done when

- One click picks a card at 1366 x 768 and 1600 x 900, with or without the details open.
- The unit test above is green; the training-game E2E picks the card with one press.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui/StrategyCardPicker src/domains/game-shell/components/StrategyCardTable e2e/training-game.e2e.ts
npx vitest --run src/shared/ui/StrategyCardPicker src/domains/game-shell/components/StrategyCardTable src/domains/tutorial
npx playwright test e2e/training-game.e2e.ts --output <temp folder outside frontend/test-results>
```

## Out of scope

- The look of the card and its details, backend, `domains/presence`, `KeyMoments`, map layers, the hand dock and
  HUD measurement (T-0061). Never `--output` into `frontend/test-results`; never :8000 / :5173 / `saves/`.

## Result

### Cause

Not a layer over the card and not an outside-click handler: the card button itself was **replaced between
`mousedown` and `mouseup`**, so the browser emitted no `click` at all.

`SmoothPopover` (`frontend/src/shared/ui/SmoothPopover.tsx:42-44`) renders a bare context provider while it has
never been opened and swaps to `<Popover>` on the first open. That is a different element type at that position,
so React unmounted the whole subtree — including the `<button role="listitem">` that is the popover target and
the pick button (`frontend/src/shared/ui/StrategyCardPicker/StrategyCardPicker.tsx:473-543`).

Every press starts by entering the card (hover), so `setHovered` armed the popover *inside the same gesture*:
`pointerdown`/`mousedown` hit the old `<img>`, the button was removed, a fresh one was inserted, `pointerup`
landed on the new node — and no `click` followed. The details were now open, so the second press worked. That is
exactly the reported "the first click only closes the details".

Browser evidence at 1366 x 768 (temporary Playwright probe, deleted): pre-fix the event log was
`pointerdown -> IMG` / `mousedown -> IMG` / `mutation on DIV._cards -1 +0` (button removed) / `+1` / `pointerup`
/ `mouseup` — **no `click`**, and `data-picked` stayed `null`. `document.elementFromPoint` in the card centre was
the card image both before and after the fix, so no tooltip/popover ever covered the card.

### Fix

- `frontend/src/shared/ui/SmoothPopover.tsx` — new opt-in prop `armed`: mount the popover wrapper on the first
  render instead of on the first open, so the target DOM node never changes identity. Default unchanged, so the
  other ~20 call sites keep the lazy behaviour (and no portals mount while closed).
- `frontend/src/shared/ui/StrategyCardPicker/StrategyCardPicker.tsx` — the card's `SmoothPopover` is `armed`.
  The details still open on hover, the pick is still manual, a card that cannot be picked still cannot.

### Tests

- `StrategyCardPicker.test.tsx` — two new cases per layout (`panel`, `fan`), queried by ARIA role:
  - "picks with one click while the hover details open" — one `user.click` from rest, `pickStrategyCard`
    called exactly once; this case failed before the fix (`expected 1, got 0`) and passes now.
  - "picks with one click when the details are already open" — hover, details visible, one click, one call.
- `e2e/training-game.e2e.ts` — second press removed; one press picks the card at 1366 x 768.

### QA

| command | result |
| --- | --- |
| `npx tsc --noEmit -p tsconfig.app.json` | exit 0, no errors |
| `npx eslint src/shared/ui/StrategyCardPicker src/shared/ui/SmoothPopover.tsx src/domains/game-shell/components/StrategyCardTable e2e/training-game.e2e.ts` | exit 0, no issues |
| `npx vitest --run src/shared/ui/StrategyCardPicker src/domains/game-shell/components/StrategyCardTable src/domains/tutorial` | 17 files, 182 tests passed |
| `npx playwright test e2e/training-game.e2e.ts --output C:\Users\Karol\AppData\Local\Temp\opencode\pw-t0068-run` | 1 passed (single press, 1366 x 768) |

One click was also confirmed on a temporary browser probe at 1600 x 900 and 1366 x 768 for the first and a
middle card, with the details open; the card arc geometry was identical before/after arming (8 buttons in
`.cards`, same rects), and no portal is mounted while the popover is closed.

### Skipped

- Full vitest / backend QA — frontend-only change.
- Other `SmoothPopover` consumers were left on the lazy default; only `tsc`/`eslint` cover that (no behaviour
  change for them).

### Open questions

- The same remount can swallow the first press anywhere a `SmoothPopover` target opens on hover *and* is
  clickable. Only the strategy picker passes `armed` because that is this ticket's scope; the orchestrator may
  want a follow-up to audit `ComponentInfo`, `BoardEffectsZone`, `FactionVoice` and the others.
- `frontend/e2e/training-game.e2e.ts` and `docs/tickets/T-0047-training-game.md` are untracked files from
  T-0047; they were not added or committed here.

