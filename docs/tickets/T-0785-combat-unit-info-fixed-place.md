---
id: T-0785
title: Combat unit hover info stays in one fixed place
status: done
owner: designer
scope: frontend
created: 2026-12-19
---

## Goal

Hovering a unit in the battle window shows its info card in one fixed place, not centred under the dice where it
jumps around. User (2026-12-19, Polish): "jak najadę na jednostkę to jej info fajne że na środku się wyświetla, ale
niech będzie w jakimś stałym miejscu, bo jest nierówno" (in combat: "najazd info na środku pod kośćmi").

## Context

- Battle window `frontend/src/domains/combat/**`; find the hover unit info card and how it is positioned.
- Pick one fixed anchor inside the battle window (e.g. a reserved area under the dice) so the card never moves or
  shifts the layout; reuse the existing unit info component.
- **User decision 2026-12-20 (Polish): NO screenshots, no pixel hunting.** One pass; the user checks it in the game.

## Steps

1. Fixed anchor + reserved space so nothing jumps on hover.

## Done when

- The unit info appears at the same position for every unit, nothing shifts on hover, nothing covers the dice or
  buttons (by construction: fixed anchor, reserved space); QA below green.
- No screenshots, no e2e runs; the user reviews in the game.
- No behaviour, request or label change.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/combat
npx vitest --run src/domains/combat src/styles
```

## Out of scope

- Backend; game logic.
- `frontend/e2e/visual/**` (T-0748), `frontend/src/domains/exploration/**` (T-0775).
- Runs after T-0784 (same folder).

## Progress

- Done: fixed anchor under the centre column, fallback beside the panel top-aligned; tests; QA green.

## Result

The battle window lives in `frontend/src/domains/battle/` (the `combat/` path in Context is stale).
Before this change, the card was centred vertically on the hovered ship, so it moved from ship to ship.

- `hoverPlacement.ts`: the `anchor` (hovered ship) input is gone. The first choice is a new `slot`, the free
  space under the centre column (from the bottom of `.center`, which holds the dice and buttons, down to the
  bottom of `.field`). The card is centred in it and its top is fixed, and it shrinks to fit (down to
  `MIN_HOVER_SCALE`). The placement is the same for both fleets and every unit. If the slot is too small,
  the card falls back to the old beside-panel candidates, now top-aligned to the panel (or centred on it
  above/below) and no longer following the ship.
- `BattleFleet.tsx`: on hover, measures the slot from the sibling `.center` and the parent `.field` (layout px)
  and no longer stores the ship rect. `BattleUnitHover.tsx`: passes `slot` instead of `anchor`.
- `hoverPlacement.test.ts`: covers the same place for both fleets, staying inside the slot without covering
  the dice above it, shrinking into a short slot, and the top-aligned fallback. The existing fallback cases
  are kept.
- QA (frontend/): `tsc` clean; `eslint` on the 4 changed files clean; `vitest --run src/domains/battle src/styles`
  52 files / 498 tests passed.
- Skipped on purpose: screenshots and e2e (user decision). No change to behaviour, requests, labels or z-index.
- For review in the game: when the centre column fills the whole height, there is no room under it. The card
  then uses the fallback beside the fleet panel, which can sit over the centre column, as it did before.
  Reserving fixed space in the centre would mean taking height from the dice and buttons.

### Attempt 2

- MUST (stale measurement): `BattleFleet.tsx` now uses one `measure(panelEl)` for both the fleet panel and the
  slot under the centre column, with a single `getUiScale()` call. While a card is shown, an effect keyed on the
  hovered ship id re-measures into the existing hover state. It runs on a `ResizeObserver` on `.center`, on
  `resize` and on `UI_SCALE_EVENT`, and cleanup disconnects/removes all three (safe under StrictMode).
- 12 px floor (Code Review add-on): the slot path no longer shrinks the card. It is used only when the card
  fits at scale 1; otherwise the card goes beside the panel, as before. Text in the slot therefore stays at
  its real size. The old beside-panel shrink (down to `MIN_HOVER_SCALE`) is unchanged.
  Note: a centre column narrower than the card (the minimum is 378 px) also falls back beside the panel.
- `placeHoverCard`: removed the unused `margin`/`gap` params; both are now fixed at 12 inside the function.
- Tests: the fleets no longer overlap the slot (12 px gaps, like the real grid). The slot case asserts no
  overlap with either fleet, plus scale 1. A new test uses a different card size and checks that centre-x and
  top stay the same. The fallback test is now named and commented as a decision: a tall centre column means
  the card goes beside the fleet, unshrunk.
- QA (frontend/): `tsc` clean; `eslint` on the 4 changed files clean; `vitest --run src/domains/battle src/styles`
  52 files / 498 tests passed. No screenshots or e2e.
