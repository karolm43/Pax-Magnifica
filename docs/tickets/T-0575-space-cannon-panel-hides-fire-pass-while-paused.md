---
id: T-0575
title: Space Cannon step panel hides fire / pass while the assignment is paused at a destruction offer
status: open
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

While a Space Cannon hit assignment waits for a destruction offer (e.g. the Metali Void Shielding relic: "purge this card to cancel that ship's destruction"), the
shooter no longer sees "Your Space Cannon" fire / pass buttons that the server refuses (422). The panel shows a
waiting note until the offer is answered.

## Context

- Path note (director 2026-12-14): the panel lives at `frontend/src/domains/game-shell/components/SpaceCannonStepPanel.tsx`
  (+ `SpaceCannonStepPanel.test.tsx` beside it), not in `TacticalActionWindow/`; the line numbers below refer to that file.
- Leftover of T-0558 (user decision 2026-12-14: commit T-0558, panel fix as its own ticket). Reviewer finding:
  `SpaceCannonStepPanel.tsx:485-499` renders the
  banner on `isOpen && current && !pending`, and `:547-586` the fire / pass `TurnCard` on `current && mine` in the
  `!pending` branch; the component never reads `panel.paused`.
- T-0558 added `paused: boolean` to the Space Cannon panel payload (`src/api/schemas/combat.py`,
  `frontend/src/api/boardQueries.ts`) and `spaceCannonRole` returns `"wait"` when paused; the panel is hosted in
  `TacticalActionPanel.tsx:273` and `SpaceCannonResponseWindow.tsx:136`.
- Core refuses fire / pass during the pause (`src/core/space_cannon.py` `_require_turn`); the engine offers nothing.

## Steps

1. `SpaceCannonStepPanel.tsx`: when `panel.paused`, render neither the "Your Space Cannon" banner nor the fire / pass
   `TurnCard`; show a short waiting note instead (reuse an existing waiting line / component in the panel).
2. `SpaceCannonStepPanel.test.tsx`: with `paused: true`, `pending: null` and the viewer as the current shooter, no
   fire / pass buttons (`getByRole("button")` queries) and the waiting note is visible; with `paused: false` the
   buttons are back.

## Done when

- No fire / pass control renders while `paused`; new test red on HEAD, green after (Anti-vacuity).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/SpaceCannonStepPanel*
npx vitest --run SpaceCannonStepPanel
```

## Out of scope

- Backend, `spaceCannonRole.ts`, the destruction offer window itself.
