---
id: T-0785
title: Combat unit hover info stays in one fixed place
status: open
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

## Result
