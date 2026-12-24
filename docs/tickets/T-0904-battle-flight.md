---
id: T-0904
title: Battle flight - ships with mass, thrusters, formations and a war sun that comes through a real wormhole
status: open
owner: designer
scope: frontend
created: 2026-12-24
---

## Goal

In the space battle the ships have mass. They speed up, coast and brake with their thrusters; the fleet arrives and holds together in
formation; in a volley the fighters fly real attack runs. A capital ship is felt when it arrives, and the war sun comes out of a wormhole
that looks good. One finished version in the real battle window, no variants.

## Context

- Spec, binding: `docs/plans/battle-flight.md` (decisions 1-10, "Flight and interface", testing decisions).
- User, 2026-12-24: "I want to feel the mass and the realism of the ships, Newton's first law, inertia, but also a sci-fi mood"; "they make
  quick moves that end sharply"; "the engines are very static"; "the fighters fly at random, there is no formation when they enter"; "when bigger
  ships enter I want to feel it"; "ships can turn in 2D, they probably should, for variety, fighters above all"; on three variants:
  "let them make one proper version, Newton, drill and fight, all of it is cool".
- Three rounds failed on taste: T-0031 (too much rotation, comical, slow), T-0041 (fast dashes), T-0154 (erratic, then orbits). Read their
  goals first. Tone: `docs/ANIMATIONS.md`, "Tone rule".
- **Starts on a state that contains T-0877.** It changes `flightDirector.ts`, `flightMath.ts`, `patrols.ts`, `formationLayout.ts` and `BattleFleet.tsx`
  (unit tables in the corners, field behind the hand). The line numbers below are from `main` at `b341c8e0`.
- In `frontend/src/domains/battle/`:
  - `patrols.ts` between volleys; `manoeuvres.ts` volley, victory, wrecks; `flightMath.ts` frame, limits, seeds;
  - `flightDirector.ts` keyframes, plume (`burnOf` `:106`, follows speed today), `setHold` / `setHover`, `emerging`;
  - `fleetEntry.ts` with `fleetFly`, `emerge*`, `portalOpen` in `BattleOverlay.module.css` (`:416-482`, `:3231-3338`): entrance;
  - `shipRetreat`, `warpStreak` (`BattleOverlay.module.css:2942-3095`): retreat;
  - `BattleFleet.tsx`: `.hull` (`:449`) carries sprite, nozzles and plume; hit points and name plate are outside it, so the hull can turn alone.
    Entrance sounds `:905-920`. Nozzles stand still while the director flies (`BattleOverlay.module.css:772`).
  - `BattleVolley.tsx`: shots; `onHull` pulls the muzzle to the shooter's centre, which now also has an angle.
- Faction entrances are timed from `--arrive-at`, war sun parts from `--emerge-clear`; they must still meet their ship when the entrance changes.
- The entrance and the retreat are CSS on `transform`, the flight is `translate` / `scale` of the director. The hand-over between them must not jump in
  place, speed or angle.
- Sound: `battleSound.ts`. The user delivers `assets/extra/sfx/battle/warSunArrive-1.<ext>`; the backend lists the folder by itself.
  Until the file is there the battle plays `warSunEnter`. The map (`WarSunGates.tsx`) keeps `warSunEnter`.

## Steps

1. Baseline: record entrance, 20 s of quiet, a volley, a loss and a retreat; frame times of 28 v 22 ships (quiet, volley).
2. Motion model, in the pure files: thrust, coast and counter-thrust with limits per hull class, and an angle. Plume and thrusters are
   driven by the thrust.
3. Quiet and entrance: the fleet as a formation (spec, decisions 2, 6 and 10).
4. War sun and wormhole (decision 7), with its sound and the braking rumble of the other capital ships (decision 8).
5. Volley: attack runs behind the centre column, recoil, hits (decisions 5 and 10, "Flight and interface").
6. Wrecks and retreat (decision 9); picking ships (decision 4).
7. Watch everything yourself at normal speed and fix it before you hand over: sharp stops, ships that fly backwards without a reason, a plume
   against the physics, ships over the interface, tilted hit points, a jump between entrance and flight.
8. **Stop: the user judges the running battle.** Give the command and the saves in `## Result`. Tests and reviews come after the yes.
9. After the yes: tests of the spec ("Testing decisions"); update the outdated comments ("NO heading" and "never behind it" in `flightMath.ts`, "No ship
   turns" in `BattleOverlay.module.css`), the row "Space combat" in `docs/ANIMATIONS.md`, and the source of the new sound in `assets/extra/sfx/battle/SOURCES.md`.

## Done when

- The user accepts the battle in the running game.
- The plume is dark while a ship coasts, braking shows on the bow, turning on the sides; no ship stops dead.
- Fighters arrive, wait, attack and return as a formation, nose along their flight path.
- Fighters and escorts arrive first, then every capital ship on its own; the controls of the battle work from the first moment.
- No ship is drawn over the centre column, dice, HP bars or unit tables, and none fires, stops, turns or dies behind the column, at 2560x1440,
  1920x1080 and 1366x768, with a short and a tall column.
- While the viewer picks ships, all are in place, nose to the enemy, and can be clicked.
- A hit is felt: a fighter, a cruiser and a dreadnought hit by the same shot react plainly differently, along the line of the shot, and
  recover on their thrusters.
- A volley takes as long as before; hits land on their targets at the planned time.
- 28 v 22 ships: frame times within 10 % of the baseline in every phase; the numbers are in `## Result`.
- Ground combat and reduced motion are unchanged.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle src/pages
```

Playwright only if the ticket changes what a spec clicks in the battle.

## Out of scope

- Combat results, dice, backend, layout of the battle window (T-0877), ship sprites and ship sizes, ground combat, flights on the map.
- Screen shake at an arrival (the user is not convinced), new sounds other than the one the user delivers.
