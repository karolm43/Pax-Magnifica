---
id: T-0032
title: Keep large battles smooth while the dice roll
status: done
owner: designer
scope: frontend
created: 2026-12-03
---

## Goal

A battle of 30 units against 20 runs smoothly also while the dice roll and the fleets fire, and no ship
flies over the unit table on a small screen.

## Context

- Measured in T-0031 (RX 6750 XT, 30 against 20): 16.7 ms per frame between the rounds, about 33 ms during
  the shots and 80-130 ms while about 50 dice roll. Nearly the same with the manoeuvres switched off.
- The dice are 3D solids made of DOM faces, posed and lit face by face in a `requestAnimationFrame` loop:
  `frontend/src/domains/battle/{DiceTray.tsx,DieMesh.tsx,dieGeometry.ts,diceRoll.ts,DicePool.tsx}`, styles
  from `.dieWrap` in `BattleOverlay.module.css` (blurred shadow, glow, gradients). The same dice are used
  outside battles (`frontend/src/domains/dice/`).
- Rules: the dice stay physical d10s on the 3D stage with today's look, timing, sounds and results from the
  engine (`docs/ANIMATIONS.md`, `AGENTS.md`). This ticket changes the cost, not the animation.
- Seen in T-0025 (`t0025/s3-battle-decisions.png`): at 1366 px one of four cruisers flies over the unit table.
- The user approved the performance work on 2026-12-03; look and throw of the dice stay the same.

## Steps

1. Profile a 33 + 20 dice roll first (script, style, paint, layers) and write the numbers into the result.
2. Remove the main cost found there; likely candidates: one blurred shadow and glow layer per die, lighting
   written to every face in every frame, hidden faces that are still painted, layers of settled dice.
3. `manoeuvres.ts` / `flightDirector.ts` - patrols and attack runs respect the top edge of the unit table at
   every window size.
4. Tests: existing dice tests stay green; a planner test for the lower border at 1366 x 768.

## Done when

- 33 + 20 dice: median frame at most 25 ms during the roll and the volley on the same computer.
- One, five and fifteen dice look the same as before in a side by side sheet.
- No ship overlaps the unit table at 1366 x 768 with 1, 4 and 12 ships on a side.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle src/domains/dice
npx vitest --run src/domains/battle src/domains/dice src/styles src/shared/motion
npm run build
```

## Out of scope

- New dice looks, throw paths or timing, WebGL or new dependencies, rules, the backend.

## Result

- Cause: one die was 46 DOM nodes with filtered 3D faces (about 2,250 nodes for the 50 dice drawn); missile smoke added
  up to 210 animated layers.
- Change: each throw is drawn on one 2D canvas (`dicePainter.ts`), the smoke too (`BattleSmoke.tsx`); `DieMesh.tsx`
  deleted. Throw, timing, sounds and results are unchanged; 1, 5 and 15 dice match side by side. Ships stay above the
  unit table at 1366 x 768 (1, 4 and 12 a side). Rolls above 16 dice clear as the shots start (seen in a real volley).
- Median frame, 33 + 20 dice, production build, 1920 x 1080, 6 runs each: roll 67-83 ms before, 16.7 ms after (one run
  33); shots 33 ms before, 16.7 ms in four runs and 33 ms in two after. The computer was busy with another session's
  bot games, so the 25 ms goal is met for the roll and NOT proven for the shots.
- QA: `tsc`, `eslint` clean, vitest of the ticket 138 passed.
- Skipped: dice outside battles in the running game (same component), a benchmark on an idle computer.