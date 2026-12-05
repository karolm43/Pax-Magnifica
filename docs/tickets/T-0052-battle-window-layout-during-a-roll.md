---
id: T-0052
title: The battle window does not stop the dice of a very large battle
status: done
owner: builder
scope: frontend
created: 2026-12-04
---

## Goal

In a battle of about 50 ships the dice fly and settle without the stop that is still seen after T-0051. The window looks and moves
exactly as it does now.

## Context

- T-0051 took the dice painter out of the dice phase (`finish` 102-179 -> 7-10 ms), but the longest task of the phase in a real 25 v 25
  battle is still 326-533 ms. All numbers come from the **development** build; nobody has measured the production build,
  and that is the one players use.
- The profile of the development build names: native raster and compositing, `jsxDEV`, `querySelectorAll` 103 ms,
  `getBoundingClientRect` 91 ms, `formationLayout.ts:125,138`, `groundLayoutScoring.ts:12`, `clientWidth` 51 ms.
- Ready tools in `frontend/test-results/T-0051/` (git-ignored): `battle.mjs` (builds the 25 v 25 battle), `battle-numbers.mjs`, `profile.mjs`.
  Real GPU flags: `--enable-gpu --use-angle=d3d11`.
- Why a canvas for the dice: `docs/tickets/T-0032-smooth-large-battles.md`. The flight of the ships: T-0041.

## Steps

1. Measure the production build first (`npm run build`, then a preview server on a port of your own with the proxy to your own backend): 25 v 25, at least
   5 fresh pages, first and second roll: longest task, worst and mean frame of the dice phase. Give the spread, not only the mean.
   Use a profile with readable names (source maps or an unminified build outside `frontend/dist`).
2. If the longest task of the production build is at most 100 ms in every run: change no code, write the numbers, set `review`.
3. Otherwise remove the cause, the smallest change that works. First the repeated reading of the DOM (one read of all sizes per layout,
   no read after a write, no new layout when neither the units nor the size of the window changed), then renders of units that did not change during the roll.
4. Measure again in the same way, old and new interleaved.
5. Tests for the changed logic, for example: a roll without losses does not plan the formation again.

## Done when

- Production build, 25 v 25: the numbers of steps 1 and 4 are in the `## Result`, and the longest task of the dice phase is at most 100 ms, or what is left is named
  from a production profile.
- Pictures of the formation before and after (space 25 v 25, space 3 v 3, ground) are the same.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle
npx vitest --run src/domains/battle src/styles
npm run build
```

## Out of scope

- The look, paths and timings of dice and ships, `dicePainter.ts`, sounds, backend code, the servers on :8000 and :5173, `saves/`.
- `npm run e2e` (it wipes `frontend/test-results`).

## Result

### Set-up

Production builds only (`npx vite build`, `vite preview` with the proxy to my own backend on
:8153, `scripts/e2e_server.py`, temp saves), real GPU (`--enable-gpu --use-angle=d3d11`,
ANGLE/D3D11), 1600 x 900, dpr 1, tutorial coach off. A solo table through the UI, 25 + 25 cruisers
in one system with `PUT /state` + `tactical/battle/start`, step ROLL, fresh page per run, one real
hold-Roll + release; the dice phase is `[release, release + 3.2 s]` (as T-0051). Roll 2 = the same
page with the battle re-armed (same formation, warm page) - the real second roll of the combat is
unreachable: the defending bot never rolls ("deciding whether to use an ability" forever), the
human's own side has already rolled. Harness: `frontend/test-results/T-0052/` (`battle-prod.mjs`,
`numbers.mjs`, `profile-prod.mjs`, `analyze-cpu.mjs`, `trace-cost.mjs`, `dom-count.mjs`,
`slow-reads.mjs`, `dom-size.mjs`, `formation.mjs`, `battle-*.json`, pictures).

The machine is shared with another builder's Playwright runs and a game: the CPU sat at 15-55 % and
**the same build gave 87 ms in one batch and 300 ms in another**. The paired runs first looked
biased, so I checked the method: the same build on both ports, old/new alternating, showed the
second run of a pair consistently slower - the slot, not the build. Every comparison below is
therefore ABBA (old, new, new, old) and the control was repeated (same code on both ports: 234 vs
243 ms median - the method is sound).

### Step 1 - production, 25 v 25, 5 fresh pages

Build of the tree at 19:13 (`frontend/test-results/T-0052/dist`), `battle-base.json`:

| | run 1 / 2 / 3 / 4 / 5 |
|---|---|
| roll 1: longest task | **95 / 140 / 152 / 131 / 118 ms** (median 131) |
| roll 1: worst frame | 116.7 / 166.6 / 166.6 / 166.7 / 149.9 ms |
| roll 1: mean frame | 17.7 / 22.3 / 21.9 / 21.3 / 20.6 ms |
| roll 2: longest task | 0 / 0 / 0 / 0 / 0 ms |
| roll 2: worst frame | 33.4 / 33.3 / 33.4 / 16.8 / 33.3 ms |

Step 2 is not met (4 of 5 runs over 100 ms), so step 3 followed.

### Cause, and what was changed (all in `frontend/src/domains/battle/`)

`VolleyLayer` measured the DOM **per bolt**: 3 `field.querySelectorAll` scans for each of the 50
bolts (~150 scans) and a rect read for the shooter, the victim and the shooter's size, with the
recoil/flinch animations of the previous bolt already started in between - a read after a write lays
the whole page out again. `BattleSmoke` read `clientWidth`, then wrote `width`, then read
`clientHeight`: a second forced layout in the commit that inserts every beam. `planFormation` ran
again on every state read with a new `views` array (10-15 ms a time), although a roll without losses
changes neither the units nor the box.

- `volleyField.ts` (new): `measureField(field)` - the field box, both formation zones and every
  ship, **one rect per element, once, before anything is written** - and `measureShips(field, m)` for
  the case where the flight planner cannot place the shots. `BattleVolley.tsx` measures first, then
  asks the planner, then starts animations; the per-bolt scans are map lookups now.
- `BattleSmoke.tsx` takes the field size the volley already measured (`size` prop) instead of reading
  `clientWidth/clientHeight`, and writes both canvas dimensions from it.
- `formationLayout.ts`: the plan is kept by everything its geometry depends on (unit types in rank
  order, box, name plates), 8 entries, LRU. Both fleets of a 25 v 25 round now share one plan.

### Step 4 - ctrl vs new, production, same tree, 6 + 6 runs ABBA

The first build was made before the other builder's latest `domains/tutorial` changes, so a
build-against-build comparison mixed two changes. The control here is the same tree with only the
battle files at HEAD (`frontend/test-results/T-0052/dist-ctrl`, my files kept in `mine/` and put
back after the build). `battle-ctrlnew.json`:

| 25 v 25 | roll 1 longest task | roll 1 worst frame | roll 2 longest task |
|---|---|---|---|
| ctrl (HEAD battle code) | 332 / 216 / 226 / 283 / 204 / 326 ms (median 254) | 350 / 217 / 200 / 250 / 200 / 350 | 178 / 175 / 195 / 182 / 175 / 349 (median 178) |
| this ticket | **193 / 208 / 211 / 226 / 194 / 238 ms (median 210)** | 233 / 234 / 250 / 250 / 233 / 300 | 177 / 196 / 238 / 174 / 181 / 286 (median 181) |

Roll 1 (the cold one, the ticket's case) is 44 ms faster in the median and every run is below the
ctrl's worst; roll 2 is unchanged (it was already clean). Absolute numbers are ~2x the first batch
because the machine was loaded - the same code measured 95-152 ms earlier that evening.

### What is left, named from a production profile

CPU profile of the dice phase (`profile-prod.mjs`, unminified production build, 2 runs) and the
in-page timing of every slow DOM read (`slow-reads.mjs`): **3-5 forced layouts of the whole page per
roll, 50-110 ms each** on this loaded machine (the minified production build shows the same count:
4-7 reads over 4 ms, 230-310 ms after release). The callers, from the unminified build:

| caller | file | share of the dice phase |
|---|---|---|
| `readDomSignals` <- `drawn` | `frontend/src/domains/tutorial/domSignals.ts` | ~87-145 ms per roll |
| `DicePainter.on` (its own `getBoundingClientRect`) | `dicePainter.ts` (excluded by this ticket) | ~96-150 ms |
| `fitStrip`, `useHudMetric`, `hudRoom`, `useDockCovered` | `game-shell/`, `navigation/`, `hooks/` | ~50-65 ms each, some per frame |
| `measureField` (one rect) + `FlightDirector.sync` offsets | this ticket / `flightDirector.ts` | 6-70 ms, one read |

So the dice phase is now a sequence of one-off forced layouts paid by *other* components that
measure the same page in the same commit - none of them in this ticket's files
(`domains/tutorial` is another builder's current work; `dicePainter.ts` is out of scope; the HUD is
`game-shell`). The battle's own work is: one field measurement per volley, no per-bolt reads, no
smoke-canvas layout, no re-planning per state read.

### Look

`formation.mjs` (ctrl vs new, same tree; animations off by the screenshot, the drifting scene hidden
so only the ships can differ), three pictures each side: space 25 v 25, space 3 v 3, ground.
**Pixel diff 0 everywhere** except 5 pixels of `ground/left` that differ by 1/255 (GPU dithering of
the planet). `*-geometry.json`: identical for all three variants - the same `--fit`, rank
gaps/columns/cells, and the same box of all 50 / 6 / 4 ships.

### Tests

- `volleyField.test.ts` (new, 2): one rect per element, no ship read when the planner places the
  shots, centres relative to the field, and no DOM read after the snapshot.
- `battleSmoke.test.tsx` (new, 2): the canvas takes the given size and reads **no** layout
  (`clientWidth`/`clientHeight` counted); nothing measured when there is nothing to smoke.
- `formationLayout.test.ts` +1: "a roll without losses does not plan the formation again" - same
  plan object for a new array of the same ships and box; a loss, another box or another name plate
  plans again.
- Red proofs: with `canvas.clientWidth` put back, `battleSmoke.test.tsx` fails
  (`expected 10 to be 800`); with the cache removed, `formationLayout.test.ts` fails
  (`expected { fit: 1, ... } to be { fit: 1, ... }`). Both restored, green.

### QA (inside `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0, no errors.
- `npx eslint src/domains/battle` - exit 0, no issues.
- `npx vitest --run src/domains/battle src/styles` - exit 0, 25 files, **153 tests** (148 before; +5).
- `npm run build -- --outDir test-results/T-0052/dist-qa` - exit 0 ("built in 2m 18s"); the
  build goes to my own folder, `frontend/dist` untouched.

### Skipped

- `npm run e2e` (out of scope, wipes `frontend/test-results`).
- dpr 2, other viewports, sound; the ground formation is compared in the start-of-combat step (the
  only one it shows without dice).
- A second roll of the *same* combat round: the bot defender never rolls, so roll 2 is a re-armed
  battle on the same warm page (see Set-up).

### Open for the orchestrator

- The target (longest task <= 100 ms in every run) is not reachable from this ticket's files: the
  three biggest forced layouts belong to `dicePainter.ts` (out of scope), `domains/tutorial` (another
  builder's file, currently changing) and the `game-shell` HUD. A follow-up could make *one*
  component measure the page per commit and hand the numbers down (HUD + tutorial + battle), or drop
  the tutorial's DOM polling from the battle window.
- `frontend/src/domains/battle/BattleVolley.tsx` also carries a pre-existing uncommitted change
  (removal of `rotate(...)` from the ground `recoil`), not mine, left untouched.

## Review fixes (2026-12-04)

Two points from the review, no new measurements; the numbers in `## Result` stand.

1. **A plan shorter than the salvo no longer swallows bolts.** `volleyField.ts` measures the
   ships again in the same single pass as the field and the zones (the split into `measureShips`
   was a leftover of the ordering experiment and is gone), so every bolt the director did not place
   is drawn from the DOM like before - shot, impact and sound. Ships are read once each, before the
   planner or the recoil write any style, so the one layout of the roll is unchanged.
   `battleVolley.test.tsx` (new, 2): a two-bolt salvo where the director placed only the first is
   drawn in full (2 beams), and AFB without enemy fighters still draws none (0).
   **Red without the fix:** with the ships dropped from the snapshot whenever a plan exists, the
   first test fails - `expected …(1) to have a length of 2 but got 1`; the AFB case stays green.
   The intended "AFB, no fighters, no shots" branch (`pool`/`targets` empty -> `return []`) is
   untouched.
2. **The plan cache no longer leaks between tests.** `formationLayout.ts` exports
   `forgetFormationPlans()` (tests only), `formationLayout.test.ts` calls it in `beforeEach`, and a
   new test pins the limit: nine fleets on one box keep eight - the oldest is planned again, a plan
   that was used stays, the next insertion pushes out the one used longest ago.

### QA (this round, in `frontend/`)

- `npx eslint src/domains/battle` - exit 0.
- `npx vitest --run src/domains/battle src/styles` - exit 0, 26 files, **159 tests** (153 when the
  first round closed; +3 here - 2 volley, 1 plan limit - and the rest is other work in this domain
  that landed in the tree meanwhile).
- `npx tsc --noEmit -p tsconfig.app.json` - exit 2 with **6 errors, all in `src/domains/tutorial/`**
  (`coachHint.test.ts`, `coachContext.fixture.ts`, `guides/examples.ts`, `useGuideWorld.test.tsx`,
  `MilestoneTips.test.tsx`) - the other builder's current work; filtering the output for
  `src/domains/battle` gives no lines. The tree was green for tsc before those files changed.
