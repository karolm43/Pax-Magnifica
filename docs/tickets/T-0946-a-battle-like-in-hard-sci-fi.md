---
id: T-0946
title: A battle like in hard sci-fi - fighters in pairs with inertia, big ships that are big, a weapon for every class
status: open
owner: designer
scope: frontend
created: 2026-12-25
---

## Goal

A space battle looks like a real fight. Fighters fly in pairs and drift, they no longer swarm like bees; a dreadnought feels big beside a fighter; every class
has its own modern weapon, and a hit or a miss can be seen and understood. One finished version in the real battle window, no variants.

## Context

- Spec, binding: `docs/plans/battle-weapons-and-scale.md` (decisions 1-10 and what it replaces). The flight itself: `docs/plans/battle-flight.md`. Tone: `docs/ANIMATIONS.md`, "Tone rule".
- User, 2026-12-25: "the fighters fly like bees, the rest of the ships is cool"; on scale: "I do not want to overdo it"; on tone: "it is sci-fi, so we can have a bit of fantasy, lasers maybe".
- **The capital ships and escorts are liked: their flight stays as it is.** So do entrance (also of the war sun), retreat and wrecks.
- The war sun gets a new weapon (user, 2026-12-25: "can be new too, cooler"): spec, decision 10. Today: `.beam[data-kind="sun"]`, `BattleOverlay.module.css:2432-2486`.
- History of the fighters: rigid V ("one blob", T-0904 round 1), then a course for each ("bees", round 2). Pairs are the middle; do not go back to either.
- All in `frontend/src/domains/battle/`:
  - `patrols.ts` `looseWing` (quiet), `manoeuvres.ts` `aimOf`, `sortie`, `planVolley` (attack, order of fire), `fighterPath.ts` (courses);
  - `flightBody.ts` `Order.nose`: the bow may point elsewhere than the ship flies; hull `ff` turns at most 3.2 rad/s;
  - `formationLayout.ts:9` `SHIP_SIZE`, `:71` `MAX_FIT` (T-0031, stays 1);
  - `BattleVolley.tsx` `shotKind`, `travelOf`, `MISSILE_BASES`, `armsOf`; looks of the shots in `BattleOverlay.module.css:2201-2460`;
  - `BattleSmoke.tsx`: one canvas for all trails. Its puffs are drawn over the centre column today, which is a fault;
  - `useBattleFx.ts:34` `VOLLEY_MS` 5200, `manoeuvres.ts` `HOME_BY_MS` 3450.
- **Hits are assigned after the volley.** A shot that strikes a cruiser does not mean the cruiser is lost (spec, decision 8).
- Weapons of faction units, relics and signature units (`data-sdn`, `data-dd`, `data-ca`, `data-exo`, `data-proto`, `data-cv`, `data-hcf`, `tyrant`, `SignatureShot.tsx`) keep their looks here; the faction ships follow in T-0947. Build the new weapons so that
  T-0947 can vary them (length, colour, rhythm, muzzle, hit) instead of copying them.
- Test positions: `saves/t0867/` in the worktree `pax-game-screen-proto` (`fbig` 28 v 22, `fhits`, `floss`, `fsun`), started with
  `node scripts/ui_refactor_dev.mjs fhits --reset --port=5285` (see T-0904).

## Steps

1. Scale and edge light of the ships.
2. Fighters: pairs in the quiet and in the attack.
3. Weapons by class with the war sun as the last one, their order in the volley, hits, misses and light.
4. Watch it yourself at normal speed in `fhits` and `fbig`: a swarm, sharp stops, shots or trails over the interface, a volley that cannot be read.
5. **Stop: the user judges the running battle.** Address and command in `## Result`. Tests and reviews come after the yes.
6. After the yes: adapt the tests in `frontend/src/domains/battle/`, add the cases from "Done when", and update `docs/ANIMATIONS.md` (row "Space combat") and `docs/plans/battle-flight.md` (a note at decisions 2, 3
   and 5 that points to the new spec).

## Done when

- The user accepts the battle in the running game.
- Two fighters of a pair belong together at first sight; no fighter circles on its own. In an attack one can see burn, drift with the nose on the target, shot and braking.
- Without the unit table one can tell a fighter, a cruiser, a dreadnought and a flagship by size; the targets of the spec (decision 3) are met and 28 v 22 ships still fit at 1920x1080.
- A fighter can still be clicked easily: its clickable area is larger than its hull, at least 32 px where the neighbours leave room.
- The shot of the war sun is the strongest moment of the battle: light is drawn in, then one lance burns from target to target, without a flash over the whole screen.
- One can tell the class of the shooter by the shot alone, and its side by the colour of the edge.
- A torpedo that misses is shot down or flies past; no smoke clouds. No shot, trail or debris is drawn over the centre column, the dice, the HP bars or the unit tables.
- Lasting wounds only on ships with sustained damage, drifting debris only from destroyed ships, with an upper limit on the number of pieces.
- Every hit still lands at its planned time; the volley is at most 1.5 s longer; everybody is home before the viewer picks a ship.
- No React work per frame; `fbig` runs smoothly to the eye.
- Reduced motion and ground combat are unchanged.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle
```

## Out of scope

- Combat results, dice, backend, layout of the battle window, the map.
- New sound files: the sounds of today may be matched to the new weapons.
- Shaking the screen, flashes over the whole screen, fake 3D of the ships.
