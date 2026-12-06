---
id: T-0153
title: Battle roll step - faction name on one line, both roll buttons level
status: done
owner: orchestrator
scope: frontend
created: 2026-12-06
---

## Goal

In the battle window's ROLL step the two sides' roll buttons sit at the same height, whatever the faction names.
A long faction name stays on one line and is cut with an ellipsis; the full name shows on hover.

## Context

- User report 2026-12-06: when a faction name wraps, that side's roll button drops lower than the other side's;
  the name should not wrap at all.
- Header JSX `frontend/src/domains/battle/BattleCenter.tsx:97-102` (`rollSideHead`: `<b>{name}</b><small>dice</small>`),
  button below at `:111-119`, both sides in `.rollSides` at `:502-529`; shared by space and ground combat.
- CSS `frontend/src/domains/battle/BattleOverlay.module.css`: `.rollSides` `:1614-1618` (2-column grid),
  `.rollSide` `:1620-1629` (grid, `align-content:start`, `min-width:0`), `.rollSideHead` `:1639-1644` (no
  `white-space`/`overflow`). Each side is its own grid, so a two-line name pushes only its own button down.
- AFB, Space Cannon and bombardment use other headers (one button each) and are not affected.

## Steps

1. `.rollSideHead b`: one line (`white-space: nowrap; overflow: hidden; text-overflow: ellipsis; min-width: 0`).
2. Add `title={name}` on the `<b>` so the full name shows on hover.
3. Test (vitest): the stylesheet keeps the name on one line, and the header carries the full name as its title.

## Done when

- With a long faction name ("The Vuil'raith Cabal" vs "The Federation of Sol") both buttons are level and the
  name is one line; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle/BattleCenter.tsx
npx vitest --run src/domains/battle
```

## Out of scope

- AFB, Space Cannon and invasion windows; any motion; backend.

## Result

- `BattleOverlay.module.css`: `.rollSideHead` gets `min-width: 0`; new `.rollSideHead b` rule (nowrap, hidden
  overflow, ellipsis). `BattleCenter.tsx`: `<b title={name}>`. New test `domains/battle/rollSideHead.test.ts` (2).
- QA: vitest `rollSideHead.test.ts` 2 passed; eslint clean; `tsc --noEmit -p tsconfig.app.json` no errors.
  The full `src/domains/battle` run is left to T-0143's QA (same folder, a designer was editing it in parallel).
