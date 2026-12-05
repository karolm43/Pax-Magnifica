---
id: T-0041
title: Battle flight without spinning, fighters that fight like fighters
status: done
owner: designer
scope: frontend
created: 2026-12-04
---

## Goal

In the battle window every ship keeps the same orientation from its arrival to its end: nose to the
enemy. Fighters look like fighters: they group into wings, dash out, attack, break off and cover
their own big ships, and they do it fast. No unit turns, rolls or tumbles around its own axis.

## Context

- User, 2026-12-04, after T-0031: "the fighter animations have too much rotation; these are 2D
  sprites, so it looks strange and a bit comical, and it is too slow. Do not rotate them, keep the
  same orientation, let them look like fighters that group, attack and cover. Other ships too: avoid
  rotation around their own axis."
- `domains/battle/manoeuvres.ts` plans (pure), `flightDirector.ts` flies. Where the spinning comes from:
  `h: Math.atan2(...)` in `fighterPatrol`, `shipPatrol`, `sampleTrack` (`nose: "path" / "front"`), the V that turns with
  its course, `Pulse.roll` (barrel rolls, drawn as a vertical squeeze), the bank squeeze in `fly()`, the broadside
  turn of capital ships in `planVolley`, `driftOf` (`spin`), `list` of damaged ships.
- `BattleOverlay.module.css`: `hullTurn` (retreat turns the hull by 180 degrees), `shipDie` (28 degrees), `shipIdle`.
- Lap of a squadron today 8-11 s, dive 1900 ms, way back 1950 ms: that is the "too slow".
- Performance contract of T-0032 stays: paths are sampled into keyframes for the compositor, one slow
  timer, no work per frame. Large battles (50+ ships) must stay as smooth as now.
- The engine decides every result; a plan only dresses it up. Ship scale stays (user rejected larger ships).

### State on 2026-12-04, 14:00 (the designer was cut off by the usage limit)

- The code of steps 1-8 is written: `flightMath.ts`, `patrols.ts`, `manoeuvres.ts`, `flightDirector.ts`, CSS; `tsc`, `eslint` and all battle tests are green.
- Seen by the orchestrator in `frontend/test-results/T-0041/` (patrol, volley): no turning, wings in orders, waves that go in and come back.
- Open, for a builder: filmstrips of a retreat, a victory and losses, frame times of a battle with 50 ships.
- **Not met yet: frame times.** 28 v 22 ships, mean ms per frame before -> after: idle 17 -> 17.5, dice roll 18-19 -> 27-53, shots 17 -> 23-30. Suspects: the plume
  animation of every ship, the depth scale in every sample. A builder proves the cause by variants and fixes it; the ticket stays open until every phase is within 10 % of the old code.
- Wings: one order per 3.4 s (form, screen, sweep, feint), dive 850-1100 ms, return 950-1180 ms, waves up to 260 ms apart, dodge 520 ms; retreat 2.8 s.
- Accepted by the orchestrator: infantry and mechs die without tilting; the winners advance to the centre column and hold; a screening wing may brush a carrier's name plate;
  fighters on their way over the centre column may cross the inner ends of the hit point bars.

## Steps

1. Orientation: the hull has no heading any more. Remove heading, roll and bank from the model instead
   of multiplying them by zero. Life comes from translation, engine glow, scale (a few percent of depth)
   and light. Infantry and mechs keep their small steps, without tilting.
2. Because a sprite may now move backwards, make that believable: forward = fast dash with a long
   bright wake; back = a shorter, curved fall-back with the wake dimmed; never a long slow reverse.
   Fighters slide up and down like strafing craft, with quick accelerations and short holds, not on
   constant-speed ellipses.
3. Fighter behaviour between volleys, chosen per wing from the seed and changed every few seconds:
   - **form up**: scattered fighters snap into a V or a line and hold it a moment;
   - **screen**: the wing takes station in front of one of its own capital ships and weaves there; when
     shots come at that ship, the screen jinks;
   - **sweep**: a fast pass along the front line, up or down, in close formation;
   - **feint**: a short dash at the enemy and back.
   Two wings of one side never do the same thing at the same time; the fleet as a whole never freezes.
4. Attack in a volley: wings go in as waves (leader first, wingmen a beat later), spread on the way in,
   fire, break up or down and return. Aim for a dive of 800-1100 ms and a return of 900-1200 ms; hits and misses
   still land exactly where and when the plan says. Dodging = a quick sidestep, no roll.
5. Other ships: escorts push out and fall back, capital ships hold the line with a slow drift, recoil on
   firing. No broadside turn. Wrecks drift out of the line and break up without tumbling (at most a list of a few
   degrees that does not grow). Damaged ships show damage by sparks, smoke and dimmed engines, not by tilting.
6. Retreat without the 180-degree turn: engines flare, the ships pull back and jump out as a streak
   towards their own edge (reuse `warpStreak`). Victory: an advance and a formation, no laps that need turning.
7. War sun: unchanged (gate, no rotation), only check that nothing above rotates it.
8. Tests: `manoeuvres.test.ts`, `flightDirector.test.tsx` - no plan and no keyframe contains a rotation or a squeeze;
   timing windows of dive and return; two wings differ; everyone is home when the viewer assigns hits;
   shots still meet their targets.

## Done when

- In a fleet battle (10+ fighters a side), a mixed battle, a retreat and a victory no sprite turns.
- A filmstrip of a volley (frames every ~150 ms) shows waves that go in, fire and come back.
- Frame times of a 50-ship battle are not worse than before; the result names the numbers.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle src/styles
```

## Out of scope

- Ship sizes, dice, sounds, rules of combat, the map (T-0042), `docs/`.

## Result

- Changed, `frontend/src/domains/battle/`: new `flightMath.ts`, `patrols.ts`; `manoeuvres.ts`, `flightDirector.ts`, `useBattleFx.ts`, `BattleVolley.tsx`, `BattleOverlay.module.css`, tests.
- Frame times, 25 v 25 ships, three interleaved runs on servers of their own, mean ms old -> new: idle 16.8 -> 16.8, dice roll 25.7 -> 26.3, shots 17.1 -> 17.2. Within the 10 % target, no code change.
  The higher numbers of the designer (27-53 ms) came back only on a server shared with other running work. Variants without the plume or the depth scale were not faster than the noise.
- Rotation sampled every 100 ms in patrol, dice, volley, losses, retreat and victory: no ship and no hull turns.
- QA, run again by the orchestrator: vitest battle + styles 140 passed, `tsc` and eslint clean. Filmstrips `check-*-strip.jpg` in `frontend/test-results/T-0041/`; the retreat was looked at.
- Skipped: war sun and ground combat in the browser, 1366 px, listening to the sound.
- Seen, older than this ticket: a roll with 50 ships blocks the page once for about 0.5-0.8 s (`dicePainter.finish`), in the old code as well. Not fixed here.
