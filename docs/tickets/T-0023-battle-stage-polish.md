---
id: T-0023
title: Fill the battle stage and always say what the battle waits for
status: done
owner: designer
scope: frontend
created: 2026-12-02
---

## Goal

A battle looks like the high point of the game. A small battle (two carriers against two cruisers)
fills the stage with large ships instead of tiny ones in a dark void. The centre column always shows
what happens now or who everyone is waiting for, and it never stands there empty.

## Context

- Today (screenshot `19-battle2.png`): 85 px ships on panels of 750 x 920 px, a full-height empty
  centre column with only "Round 1" and three step labels while a bot decides on a start-of-combat
  ability, and unit tables in small grey type.
- Files: `frontend/src/domains/battle/**` (`BattleOverlay`, `BattleCenter`, `BattleFleet`,
  `BattleSummary`, `DiceTray`, `BattleAmbience`, `GroundCombat.module.css`),
  `frontend/src/domains/network/waitReasons.ts` (the existing wording for "who are we waiting for").
- Animation rules: `docs/ANIMATIONS.md`, `docs/rules/R64.md` §64.4-64.5. Dice are physical d10s on
  the 3D stage. Do not invent dice animations and do not change the engine-driven sequence.
- Ground combat and the volley use the same stage; test fixtures exist next to the files.

## Steps

1. `BattleFleet.tsx` + css - ship size depends on the number of groups and the free space: 1-4 ships
   fill the stage, 20+ units still fit. Keep the relative size of ship types, names and HP marks
   readable, formations of fighters close to their carriers.
2. `BattleCenter.tsx` + css - the centre is as tall as its content, vertically centred, with the
   current step, the dice and the buttons. With no decision for the viewer it names the player and
   the reason ("Waiting for The Mentak Coalition: start-of-combat abilities").
3. Step labels (Retreat? / Roll / Assign hits) become a real progress line: done, now, next.
4. Unit tables: larger type, unit silhouettes, the same row style on both sides.
5. `BattleSummary.tsx` - the same plate and type as the rest of the window; winner, losses on both
   sides as silhouettes, one main button.
6. Space and ground combat use the same header, plates and type.
7. Tests: sizing function (1, 4, 12, 30 units), the waiting line for bot, opponent and viewer.

## Done when

- 1920 x 1080 and 1366 x 768: 1 vs 1, 4 vs 2 and a large battle look filled, nothing overlaps and
  nothing is cut.
- In every step of space and ground combat the centre column has text or controls.
- Volley, hits, sustain, retreat, AFB, signature effects and the dice run as before.
- `prefers-reduced-motion` behaves as before.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle src/domains/dice
```

## Out of scope

- Combat rules and the backend, `frontend/src/domains/dice/**` internals, the invasion overlay,
  shared button styles (T-0025), sounds.

## Result

- New in `domains/battle/`: `formationLayout.ts` (largest scale that fits, 1 to 30+ units), `battleStatus.ts` and
  `BattleStatusLine.tsx` (what happens now or who the battle waits for, progress line), two test files.
- Changed: `BattleCenter`, `BattleFleet`, `BattleOverlay` (tsx and css), `BattleSummary`, `battleFormation.test.ts`.
- The empty column was the engine step `TRIGGERS`, which the window did not know.
- QA: `tsc`, `eslint src/domains/battle` clean; vitest battle, dice and styles 21 files / 107 tests passed. Space and
  ground combat played through on an isolated server at 1366 and 1920 px: barrage, dice, sustain, losses, retreat,
  result.
- Moved to T-0025: the Decisions panel over the right fleet, the `TRIGGERS` type, drift under reduced motion.
- Skipped: signature effects in a live battle (unit tests only); `npm run build` and E2E (run with T-0025 / T-0030).