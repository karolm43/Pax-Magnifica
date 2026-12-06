---
id: T-0154
title: Battle motion - fighters fly like fighters, ground combat slower
status: done
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

In the battle window fighters stop looking erratic: they fly slower, keep their momentum, circle and bank in
wide arcs, and never stop dead. In ground combat infantry and mechs move noticeably slower and calmer.

## Context

- User report 2026-12-06: "fighters are too erratic, fly too fast, stop too fast, they lack the feel of a real
  fighter; let them fly slower, circle, etc.; ground combat moves are too fast too."
- Fighter patrol `frontend/src/domains/battle/patrols.ts:68-188`: order changes every `ORDER_MS = 3400` (`:37`)
  through `screen|sweep|form|feint` (`:36`); `WING_SPEED = 0.62` px/ms (`:64`); leg `clamp(way/0.62, 300, 900)` ms
  (`:153`); `dash()` easing (`flightMath.ts:99-102`) and station holds 90-420 ms (`:101-126`) = the hard stops;
  jitter `2*sin(t/230)` / `3*sin(t/190)` (`:183-185`).
- WAAPI driver `flightDirector.ts:468-511` (`PIECE_MS 1500`, `SAMPLE_MS 50`, linear easing between samples).
- Combat dives `manoeuvres.ts`: `DIVE_MS [850,1100]`, `RUN_BACK_MS [950,1180]` (`:182-183`), break 190 ms (`:254`),
  waves `:185-187`; fighter victory track `:115-130`; miss sidestep 24 px / 520 ms, guard jink 520 ms (`:411-428`).
- Ground patrol `patrols.ts:243-266`: infantry dash 620 ms, mech 1100 ms (`:250`), pause 1700-3400 ms (`:249`),
  reach 48/20 px; volley advance `manoeuvres.ts:264-281`, fall-back 1150 ms (`:190`), hit recoil 900 ms (`:406-408`).
- Tests that pin the current numbers and must move with the new feel: `manoeuvres.test.ts:175` ("never jump:
  fighters dash..." asserts fighters >25 px per 50 ms), `:193`, `:270`, `:297`, `:353`; `flightDirector.test.tsx`.
- Leave alone: entry/death keyframes and the U1 faction effects (`BattleOverlay.module.css` infFx/ddFx blocks,
  `factionUnit.ts`, `engines.ts`); capital ship motion unless it shares the fighter code path.

## Steps

1. Fighters: continuous motion along curved paths (orbit / racetrack loops, banking turns) at a clearly lower
   speed; no station holds that stop a fighter dead; easing that keeps momentum (no `dash` snap). Orders change
   less often. Dives and run-backs keep their meaning (fighters still attack in waves) but slower and on arcs.
2. Ground: slower dashes and advances, longer smooth easing, smaller jitter; mechs stay heavier than infantry.
3. Tests: rewrite the speed assertions to the new feel (e.g. fighters never exceed a max speed, never drop to
   zero speed while patrolling, path curvature present); keep "never jump" and reduced-motion tests.
4. Stills or a short frame sequence into `frontend/test-results/T-0154/` (fighter path over ~6 s, ground patrol).

## Done when

- Fighters circle smoothly and slower, with no dead stops; ground combat visibly calmer; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle src/styles
npm run build
```

## Progress

- Read patrols.ts, manoeuvres.ts, flightMath.ts, flightDirector.ts and both tests. Plan: fighter patrol =
  wing orbit (loop / figure-eight) on one shared phase per wing, orbit centre and radii blend between
  orders over BLEND_MS (no stations, no `dash`); ORDER_MS 3400 -> ~6600; dives/run-backs slower;
  ground dash/push/recoil slower. Next: implement, then rewrite speed tests.
- Done: a pure blend of orbits gave near-stops at order changes (centre glide cancels the orbit
  speed), so fighters now fly a pilot model (`patrols.ts` `steer`: min/top speed, accel limit,
  bank-rate limit, soft walls + braking near edges), integrated per order and cached. Dives/run-backs
  paced 2 ms/px (`manoeuvres.ts` RUN_PACE). Ground slower. Tests rewritten; vitest battle+styles green.
  Next: tsc, eslint, build, stills.
- Done: QA green, stills written. Ticket in review.

## Result

What the motion looks like now:
- **Fighters on patrol** fly round orbits (the wing's point goes round an ellipse; one phase per wing
  for the whole battle). A fighter does not sit on that point: it chases it like a pilot. Speed stays
  between 0.06 and 0.23 px/ms and changes slowly (momentum); the course turns at most 0.0025 rad/ms, so
  the arcs are 24 px wide at the lowest speed and ~90 px at the top one. Near an edge of its half it
  slows down and banks away before it gets there, so it no longer gets stuck on the column edge. It
  never stops dead and never snaps round. Wingmen follow 120 ms apart on the same curve. Orders:
  form = a calm small circle, screen = a tall narrow loop in front of the covered ship,
  sweep = a long flat loop along the front, feint = a long loop out towards the enemy and back.
  The sprites still never rotate (user decision 2026-12-04); a "bank" is only the curve of the path.
- **Fighter attack runs**: same meaning (waves, around the column, fire, break, home), slower and
  with a wider break arc.
- **Ground**: infantry moves less often, more slowly and over a shorter way, with a smaller step bob;
  mechs take two slow heavy steps; volley advance, fall-back and hit recoil are calmer.

Old -> new numbers:
| what | old | new |
|---|---|---|
| fighter patrol | stations + `dash` easing, holds 90-420 ms, `WING_SPEED` 0.62 px/ms, peak 25-70 px/50 ms | pilot model `steer` (patrols.ts), speed 0.06-0.23 px/ms (3-11.5 px/50 ms), bank 0.0025 rad/ms |
| order length `ORDER_MS` | 3400 ms | 6600 ms (+ `BLEND_MS` 3000 to bank over into the next orbit) |
| wingman lag | 65 ms | 120 ms |
| fighter jitter | 2·sin(t/230), 3·sin(t/190) | none (the chase gives the life) |
| take-off ramp | 800 ms | 1600 ms |
| `DIVE_MS` | 850-1100, ~1 ms/px | 1500-1900, 2 ms/px (`RUN_PACE`) |
| `RUN_BACK_MS` | 950-1180, 1.1 ms/px | 1450-1700, 2 ms/px |
| break after the shot | 190 ms, f+24 / l±90 | 320 ms, f+30 / l±120 |
| peak speed of the runs (test fleet) | 87 max / 69 mean px/50 ms | 64.5 max / 44.6 mean |
| fighter victory advance / back | 620 / 900 ms | 1150 / 1500 ms |
| fighter miss sidestep, screen jink | 520 ms, 520 ms | 720 ms, 720 ms (busy window 600 -> 760) |
| infantry patrol move | 620 ms, reach 48/16 px, bob 4 px ×4 | 1150 ms, reach 40/12 px, bob 2.5 px ×3 |
| mech patrol move | 1100 ms, reach 20/6 px, bob 2 px | 1900 ms, reach 18/5 px, bob 1.5 px |
| ground wait between moves | 1700-3400 ms | 2600-4600 ms |
| ground peak speed (test army) | ~6-8 px/50 ms (inf) | 3.5 inf / 0.76 mech |
| ground volley push / lead / fall-back | 750 / 200 / 1150 ms, reach 46-84 (mech 16) | 1250 / 250 / 1800 ms, reach 40-70 (mech 14) |
| ground hit recoil | 14 px / 900 ms | 10 px / 1200 ms; miss step 5 -> 4 px over 1100 ms |

Not changed: capital ships, escorts (dd/ca patrol), entrance/death keyframes, U1 faction effects,
flightDirector.ts (`PIECE_MS`, `SAMPLE_MS` were fine for the new motion).

Files:
- `frontend/src/domains/battle/patrols.ts` (fighter orbits + pilot model, ground patrol)
- `frontend/src/domains/battle/manoeuvres.ts` (dive/run-back pacing, break arc, ground push/recoil, pulses)
- `frontend/src/domains/battle/manoeuvres.test.ts` (rewritten speed tests, new tests below)

Tests: "never jump" now caps fighters at `FIGHTER_TOP` (was: >25 px/50 ms required); new "fighters
never stop dead and bank in wide arcs" (min step, max course change per 50 ms <0.35 rad, at least one
full circle per order); new "fighter runs are long sweeps" (peak and mean below the old values); new
"ground troops move slowly and calmly; mechs heavier". Screen test samples at `BLEND_MS + 1000` into
the order. DIVE/RUN_BACK window test, the 3.6 s "everyone home" test and reduced-motion tests are unchanged and green.

Stills (SVG traces from the pure planners, a dot every 100 ms, so wide spacing = fast; white square =
place in the formation): `frontend/test-results/T-0154/fighters-before-6s.svg`,
`fighters-after-6s.svg`, `fighters-after-20s.svg`, `ground-before-20s.svg`, `ground-after-20s.svg`.
No live browser frames: no backend/vite was started.

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json`: no output (clean)
- `npx eslint src/domains/battle`: no output (clean)
- `npx vitest --run src/domains/battle src/styles`: 30 files, 209 tests passed
- `npm run build`: built in 2m 34s (only the usual >500 kB chunk warning)

For the orchestrator to decide:
- The run-back is capped by `HOLD_TAIL_MS` = 3600 (`BattleOverlay.tsx:94`, losses appear then): with
  the defender reply (1150 ms) and three waves, the run-back cannot be longer than ~1750 ms. So the
  runs are only ~1/3 slower than before, where the patrol is ~4× slower. Calmer runs need a longer
  `HOLD_TAIL_MS` (outside this ticket's scope) or shorter runs (not so far past the column).
- Worth a look in a real battle: the patrol often cruises at the minimum speed (a slow circle). If it
  feels too lazy, raise `FIGHTER_MIN` / `FIGHTER_TOP` in `patrols.ts`.

## Out of scope

- Backend, dice, entrance/death animations, U1 faction unit effects, the map.
