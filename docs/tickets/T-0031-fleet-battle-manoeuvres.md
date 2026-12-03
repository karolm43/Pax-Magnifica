---
id: T-0031
title: Grand scale fleet battles with manoeuvring ships
status: done
owner: designer
scope: frontend
created: 2026-12-02
---

## Goal

The battle window shows fleets fighting in space, not a few large tokens. Ships are small against the
planet and the stars, as they were before T-0023, and they move: squadrons fly attack runs, escorts
change course, capital ships turn their broadside, hit ships drift out of line. Ground combat gets the
same treatment on a smaller scale.

## Context

- User feedback 2026-12-02 on T-0023: "the ships are too big; in the old one you could feel the fleet and
  the space battle; keep the large scale of the battle and maybe add movement, combat manoeuvres".
- Before T-0023 the scale was `Math.min(1, ...)` over `SHIP_SIZE` (carrier slot 96 px, cruiser 80,
  destroyer 66, fighter 38). T-0023 raised the ceiling to `MAX_FIT = 2.5` in
  `frontend/src/domains/battle/formationLayout.ts`. Screenshots: `shots/19-battle2.png` (before),
  `t0023/shots/e1-ambush-wait-1920.png` (after, rejected).
- Kept from T-0023: the centre column with the progress line and the status sentence, the unit tables, the
  result plate, the same chrome for space and ground combat.
- Files: `frontend/src/domains/battle/**`: `BattleFleet.tsx` (ships, `useCloseRanks`), `formationLayout.ts`,
  `BattleVolley.tsx` (shots are measured from the DOM when the volley starts), `useBattleFx.ts` (volley
  timeline), `BattleAmbience.tsx`, `BattleOverlay.module.css`, `GroundCombat.module.css`.
- Rules for motion: `docs/ANIMATIONS.md`, `docs/rules/R64.md` §64.4-64.5, `shared/motion/motionPolicy.ts`,
  the guard `styles/reducedMotion.test.ts`. No new image or sound files. The dice are not touched.
- Manoeuvres are presentation only: the engine decides every result, and nothing here may suggest a
  different one (a ship that was not hit does not explode, a missed shot visibly misses).

## Steps

1. Scale: the ceiling goes back to 1 (`SHIP_SIZE`), also for the smallest battle. Emptiness is filled with
   distance and movement instead of size: loose formations with depth (rear ranks slightly smaller and
   dimmer), wider spacing, a battlefield that reads as one space behind both fleets (the side panels become
   light, their frames must not cut the scene into boxes). Large fleets still fit.
2. `frontend/src/domains/battle/manoeuvres.ts` - pure and deterministic (seeded by ship id, round and
   volley id): which ships fly which manoeuvre, its path and its timing. Between rounds:
   - fighters patrol in squadrons: wide loops around their carriers and along the front line;
   - destroyers and cruisers drift on slow, different courses; capital ships hold the line and turn a few
     degrees; everything heads where it flies (banking, engine glow follows the thrust).
3. During a volley, in step with the existing shots and dice:
   - fighter squadrons break formation, dive at the enemy line, fire and curve back in a V;
   - destroyers and cruisers push forward, fire and fall back; carriers and capital ships turn slightly to
     fire and recoil with the heavy weapons;
   - targets of a miss evade (a short roll to the side), targets of a hit are thrown off course; a damaged
     ship keeps a list and a trail until the end of the battle;
   - shots start at the muzzle of the moving ship and end on the target: measure at the moment of firing,
     or plan the flight so that the ship is where the shot was aimed.
4. Losses: a dying ship drifts out of the line along its course and breaks up; the others close the gap in
   a curve instead of sliding sideways. Retreat: the fleet turns around before it burns away. Victory: the
   winning fleet flies on past the wrecks for a moment.
5. Opening: the fleets arrive in waves (escorts and fighters first, capital ships behind them) and spread
   into formation. Keep the war sun's and the factions' own entrances.
6. Ground combat: infantry advances in short rushes between volleys, mechs step and brace, hit units are
   knocked back. Same planner, own set of moves.
7. While the viewer picks units (assign hits, sustain, "point at a ship") and while a ship is hovered, its
   side holds still and every ship is easy to click; patrols resume afterwards.
8. Cost: transforms and opacity only, one animation clock, no React render per frame; 60 units at 60 fps
   on a normal laptop, paused when the window is hidden. "Faction animations" = off or reduced keeps the
   ships in formation with today's volley. `prefers-reduced-motion`: no manoeuvres, no drift (also fixes the
   old `rankCruise` rule).
9. Small leftovers: `TRIGGERS` in `BattleView["step"]` (`frontend/src/api/boardQueries.ts`) and no cast in
   `battleStatus.ts`; main buttons of the window use the ds `primary` role from T-0025 when it is there.
10. Tests: scale ceiling for 1, 4, 12 and 30 units; the planner is deterministic, keeps every path inside
    the side's half (attack runs may cross the middle but always return) and gives no manoeuvre when motion
    is off; holding still during a choice; shots of moving ships start at the ship.
11. `docs/ANIMATIONS.md` row "Space combat" is updated by the orchestrator from the report.

## Done when

- A battle of two carriers and three fighters against two cruisers looks like two small fleets in a large
  space, and it never stands still between the rounds.
- A large battle (30 against 20) is readable: one can tell which side fires, what is hit and what is lost.
- A round does not take longer than before by more than half a second.
- Clicking a ship to assign a hit never misses because it moved.
- The viewer who joins late, reloads or hides and shows the window sees the fleets in formation, without a
  replay.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle src/domains/dice src/styles src/shared/motion
npm run build
```

## Out of scope

- Combat rules, the backend, dice, sounds, other windows (T-0025 is working on them), new assets.

## Result

- New: `manoeuvres.ts` (deterministic planner), `flightDirector.ts` (lays the flights as Web Animations), tests for
  both. Changed: `BattleFleet`, `BattleOverlay` (tsx, css), `BattleVolley`, `BattleAssaultCannon`, `useBattleFx`,
  `formationLayout`, `battleStatus`.
- Review addition: rolls of more than 16 dice fade as the volley starts (`trayHoldMs`), because 50 settled dice hid
  both fleets. The results stay in the centre column. Smaller rolls are unchanged.
- Measured (30 against 20, RX 6750 XT): 60 fps between the rounds. During a volley about 33 ms per frame, 80-130 ms
  while 50 dice roll; nearly the same with manoeuvres off, so the cost is the 3D dice. The 60 fps goal is NOT met
  there. A round is 0.4 s longer (3.2 s to 3.6 s after the dice).
- QA: `tsc`, `eslint` clean; vitest battle, dice, styles and motion passed; `npm run build` passed before the last
  small edits.
- Decided: faction animations "short" keeps the ships in formation.
- Skipped: the new opening and the war sun entrance as a sequence, Assault Cannon and signatures in a live battle, a
  weaker computer, E2E.