---
id: T-0042
title: War suns travel through a gate on the map, calmer flights for the rest
status: done
owner: designer
scope: frontend
created: 2026-12-04
---

## Goal

On the board a war sun never turns and never flies like a ship. It opens a gate at its place, sinks into it
and comes out of a second gate at its destination, always upright, with the same look as its arrival in
the battle window. Fighters that board or leave a carrier do not spin either.

## Context

- User, 2026-12-04: "the war sun on the board turns when it moves and it should not; let it open a wormhole like in
  the battle, go in and come out without rotation" and "the fighters rotate too much, keep the orientation".
- `entities/replay/flightPath.ts` (pure: path, keyframes, effects, durations), `liveMovement.ts`, `movementPlanning.ts`
  (who flies which path, cargo timing), `domains/map/components/UnitStack/{useMapFlightAnimation,transition,FlightEngines}`,
  the layer that draws `FlightEffectKind` (`wormholeIn`, `portalIn`, `blackHole`, ...).
- The gate of the battle: `.portal`, `portalOpen`, `emergeLeft` / `emergeRight` in `battle/BattleOverlay.module.css`; sound
  `warSunEnter` (`battleSound`). Prototype War Sun (Muaat) has its own ember look there (`protoWarSun.ts`).
- Earlier user decisions, still valid for the other ships: weight and about 1.7 s per system, no weaving, a ship turns
  once onto its course while it launches and once to its parked heading while it brakes.
- History replays without a route use `buildFlightKeyframes` in `useMapFlightAnimation`; both paths need the rule.
- Presentation only: the move itself (distance, gravity rift, nebula, wormholes) is decided by the engine.

### State on 2026-12-04, 14:00 (the designer was cut off by the usage limit)

- The code of steps 1-8 is written: gate legs in `flightPath.ts`, `WarSunGates`, planners, cargo; `tsc`, `eslint` and all tests of the folders are green.
- Seen by the orchestrator in `frontend/test-results/T-0042/`: war sun alone, two war suns of which one is lost in a rift. Good.
- Open, for a builder: pictures of a rotated board (the old file is broken), a war sun that is not Muaat's, fighters on a carrier, a dreadnought over several systems.

## Steps

1. `flightPath.ts`: a travel mode `gate` for war suns: entry gate opens at the start, the war sun sinks in (scale and
   light, no rotation), a beat of nothing, the exit gate opens, it emerges and settles. The length is fixed and
   independent of the number of systems (about 3 s in total), no flames, no wake. All timing stays in this file, so
   that the effects and the keyframes use the same clock.
2. Edge cases: lost in a gravity rift (it comes out at the rift and is swallowed, not spinning), several war suns
   in one move, a move that uses a wormhole or the Fracture (still one gate), Gravity Drive, retreat, undo, a move shown to
   the other players, a fleet in which the other ships fly normally: they leave together and everyone has arrived
   before combat starts.
3. Cargo of a war sun: boards before the gate closes and unloads after it has emerged, with the existing
   pack / ride / unpack timing.
4. The gate on the board: same colours and shape language as the battle gate, sized to the sprite, upright on a
   rotated board, above planets and below the unit counters. Ember tone for the Prototype War Sun. Sound once
   per move, through the existing sound helper and its volume setting.
5. Fighters as cargo (`buildCargoKeyframes` with `rotate`): remove the turning; they slide into the carrier and out of it.
6. Other ships: keep the one turn onto the course and the one turn to park, always the shorter way round and never
   more than 180 degrees in total per manoeuvre; check multi-hop routes and the swallow spiral for extra spins and remove them.
7. Reduced motion as before: the unit is simply at its destination.
8. Tests: `flightPath.test.ts`, `liveMovement.test.ts` - no war sun keyframe has a rotation, for every case in step 2;
   duration of replay = end of the last keyframe; cargo hidden while the gate is closed.

## Done when

- Filmstrips (frames every ~200 ms) of: a war sun alone, with cargo, with escorts, lost in a rift, on a rotated board.
- A dreadnought over three systems still flies with weight, as before.
- Fighters board and leave a carrier without turning.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/replay src/domains/map src/domains/movement
npx vitest --run src/entities/replay src/domains/map src/domains/movement src/styles
```

## Out of scope

- The battle window (T-0041), movement rules, new sound or image files, `docs/`.

## Result

- Changed: `entities/replay/` (`flightPath`, `liveMovement`, `movementPlanning`, `transitionPlanning`, `historicalMapTransitions`, `types`), `domains/map/components/UnitStack*`,
  `layers/MapUnitTransitionLayer.tsx`; new `layers/WarSunGates.{tsx,module.css,test.tsx}`, `UnitStack/useMapFlightAnimation.test.ts`.
- Gate: 3000 ms whatever the distance (opens 0-450, sinks 450-1200, exit opens at 1350, emerges 1750-2600, settled 3000). Ember gate for the Prototype War Sun.
- Lost in a rift: comes out at the rift and sinks upright into the black hole. Several war suns share a gate. Wormhole, Fracture, breach and Gravity Drive: one gate in, one out.
  Cargo boards before the gate opens and unloads after the war sun has settled. Undo removes the gate at once.
- Other ships: every turn at most 180 degrees, the shorter way round; the rift spiral went from 1.6 turns to half a turn. Fighters board and leave without turning.
- QA: `tsc`, `eslint`, vitest of the four folders 237 passed (run again by the orchestrator). Filmstrips in `frontend/test-results/T-0042/`.
- Skipped: listening to the sound, two clients at once, `npm run build`; retreat, wormhole and Fracture moves are covered by unit tests only.
- Decided: ships removed from the board in a history replay keep their tumble (the user allows turning on the board); on long moves the war sun may arrive before its escorts.
