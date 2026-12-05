---
id: T-0061
title: The shell around the battle does not measure the page in the middle of a roll
status: done
owner: builder
scope: frontend
created: 2026-12-04
---

## Goal

The last short stop of the first roll in a very large battle (production build: about 130 ms, 25 v 25) gets smaller, and the map does not pay for measurements nobody needs.

## Context

- Found by T-0052 in a production profile: 3 to 5 forced layouts per roll of 50-110 ms each. The battle window's own share is down to one read.
- Who still measures: `domains/tutorial/domSignals.ts` (a `MutationObserver` on `document.body` that calls `querySelectorAll` and `getBoundingClientRect` at once for every batch of
  changes), the HUD of the game shell (`fitStrip`, `useHudMetric`, `hudRoom`), and `DicePainter.on` (`getBoundingClientRect`, `getComputedStyle`, window size).
- Not urgent: after T-0046 and T-0047 (same files).

## Steps

1. `domSignals`: at most one reading per frame, after the layout of that frame; none while the tutorial has nothing to show or to wait for (tips off, all guides seen, no tour).
   No guide may react later than one frame after today.
2. HUD: read once per real change of size (`ResizeObserver`), not per render; no write between two reads.
3. `DicePainter.on`: the values it needs come from one read, before the canvas is written.
4. **First of all** (found in T-0046, point 17): the hand dock has a feedback loop. Its own `ResizeObserver` flips `--hand-dock-clear` between 49 and 101 px about every 200 ms at 1366 x 768 while the status
   panel is open, so the panel jumps and the page lays out again all the time. Find the loop, end it, with a test; the dock and the panel stand still.
5. Measure as in T-0052 (production, 25 v 25, old and new interleaved, at least 6 runs each, quiet machine).

## Done when

- The median of the longest task in the first roll is clearly lower than before (numbers with their spread), the rest is named; nothing looks different.
- Tests: number of readings per frame, no reading with the tutorial off.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/tutorial src/domains/game-shell src/domains/battle
npx vitest --run src/domains/tutorial src/domains/game-shell src/domains/battle
npm run build
```

## Out of scope

- The look and timing of anything, the flight of the ships, backend code, `npm run e2e`.

## Result

### Step 4 - the hand dock's loop (first)

**Cause.** `BottomHandDock.tsx:316-325` (before) wrote `--hand-dock-clear` only from a
`ResizeObserver` callback. Resize observer callbacks run **after** the frame's `requestAnimationFrame`
callbacks, and `useDockCovered.ts:34-42` decides coverage in a rAF (scheduled from a body
`MutationObserver`). The status panel is anchored to the same variable
(`StatusPhasePanel.module.css:12`: `bottom: calc(var(--hand-dock-clear) + 14px)`), so on the frame the
dock folded the check still saw the panel at the **open** offset (bottom 705 px against the remembered
open top 667 px) -> overlap -> folded; on the next frame the variable had caught up, the panel stood at
653 px, no overlap -> unfolded. The two states fed each other forever.

Measured at 1366 x 768, status panel open, dev build, 4 s sample (`test-results/T-0061/probe-dock-before.log`):

| | `--hand-dock-clear` in 4 s | dock | status panel top..bottom |
|---|---|---|---|
| before | 49 <-> 101 px, 34 changes (a four-state cycle every ~239 ms) | height alternates 101/49, `data-open` flips | 140.5..653 <-> 192.5..705 (52 px jump each time) |
| after | one value, 101 px, 0 changes in 4.06 s (234 frames) | 667.4/100.6, open | 140.5..653, still |

**Fix.** New `useHandDockClear.ts`: the variable is published from a `useLayoutEffect` keyed on `open`
- the same commit/layout that changes the dock's size, before any rAF of that frame. The
`ResizeObserver` stays for size changes with no commit of this hook (a longer name, another tab, a font)
and writes nothing when the value did not change. `BottomHandDock.tsx` only calls it.
`useDockCovered` is untouched (its own logic was right; it was reading a stale picture).

### Steps 1-3 - fewer measurements per roll

1. `domSignals.ts`: mutations only *ask* for a read; one `requestAnimationFrame` per burst performs the
   single `readDomSignals` (`schedule`, line 214). While nothing of the tutorial is on screen or may
   come - tips off, every guide seen, no tour / offer / parked chapter / asked guide, coach and How to
   play closed (`wantsScreen`, line 183) - there is **no observer and no initial read**; the store
   subscription attaches it the moment a guide is asked for. A guide reacts at most one frame later.
2. HUD: `useHudMetric.ts` registers its slot and the module measures **all slots first, then writes all
   variables** in one microtask (`flush`, line 43); no read happens on a render. `fitStrip.ts` fits on
   mount and then only when a real size changes - the room's `ResizeObserver` or the strip's own (its
   content width changes with the numbers). The loop inside `fitStrip` only writes when `data-hide`
   differs.
3. `dicePainter.ts`, `DicePainter.on` (line 260): table rect, window size, colours and font are read
   first, the canvas is resized and restyled after (`getComputedStyle` moved before the writes; the
   custom properties live on the overlay and inherit, so the table is the right element to ask).

### Step 5 - production, 25 v 25, old vs new interleaved

Builds of the same tree (`test-results/T-0061/dist-old`, `dist-new`); only the six files above differ
between them (old = restored pre-ticket versions). Production preview on own ports (5371/5372), own
backend on :8161 with temp saves. 1600 x 900, dpr 1, real GPU, tutorial off (the T-0052 set-up), 6 runs
each, ABBA (old, new, new, old...), fresh page per run, one real hold-Roll + release. Rolls 1 only
(roll 2 is clean: T-0052). Dice phase = [release, release + 3.2 s].
`test-results/T-0061/battle-abba.json`, `numbers-abba.json`, `abba.log`.

| roll 1, per run | longest task (ms) | median | range | long tasks per run | total long-task ms/run |
|---|---|---|---|---|---|
| before | 186 / 183 / 180 / 181 / 174 / 178 | **180.5** | 174-186 | 3, 3, 3, 3, 3, 3 | 380/370/368/377/376/374 (median 375) |
| after | 180 / 175 / 175 / 178 / 178 / 181 | **178** | 175-181 | 2, 2, 2, 2, 3, 2 | 359/315/330/313/398/327 (median 328.5) |

Worst frame: 200 / 183 / 183 / 200 / 217 / 200 before, 200 / 183 / 183 / 167 / 183 / 200 after. Mean
frame 18.6-18.9 ms both.

**The first clause of `## Done when` is not met as written:** the median of the longest task is 178 vs
180.5 ms (spread overlaps). What did change is the amount of long work: one 125-131 ms task per roll is
gone (3 -> 2, total 375 -> 328.5 ms median, -12 %), and the early block of the dice phase went 193 ->
140 ms.

Forced layouts per roll (`slow-reads.mjs`, reads > 4 ms after release, one run each):

| | reads > 4 ms after release | total | callers |
|---|---|---|---|
| before | 4 | 202 ms | `domSignals` MutationObserver rect 57.7 @+142 ms, `HeroBoardFxLayer` rect 45.6 @+192, `DicePainter.on` rect 44.2 @+257, a `clientWidth` 54.7 @+434 |
| after | 2 | 106 ms | `HeroBoardFxLayer` rect 61.1 @+144, `DicePainter.on` rect 44.5 @+209 |

`trace-cost.mjs` (dice phase): `Layout` events inside JS 9/9 before vs 5/4 after; the third JS block of
the phase 63.4/78.2 ms before, 10.9/10.2 ms after.

### What is left, named

The remaining longest task is **not a measurement** (CPU profile of the unminified new build,
`test-results/T-0061/profile-pnew.cpuprofile`): `getBoundingClientRect` 125.8 ms, `checkForOverflow`
71.8 ms (`domains/tabs/components/HeaderMenu.tsx:34` - the tab strip reads `scrollWidth`/`clientWidth`
when the tabs change), GC 37 ms, dice drawing ~50 ms (`body` 23.2, `projectDie` 9.8, `drawImage` 9.1),
and the browser's own `UpdateLayoutTree` (457-528 ms over the phase) and `Layerize` (~436 ms) for the
battle window. The two forced layouts left are `HeroBoardFxLayer` (KeyMoments) and the one read
`DicePainter.on` is allowed by step 3 - both outside this ticket's files. A follow-up ticket on
`HeroBoardFxLayer` (`checkForOverflow` + one rect) and on the tab overflow check is what would move the
last stop.

### Tests

- `domSignals.test.ts` +3: reads once per frame for a burst of five windows; no read and no observer
  while tips are off, every guide seen, nothing open; the watch starts the moment a guide is asked for
  with tips off. The "shares one observer" test now waits for the frame.
- `useHandDockClear.test.tsx` (new, 2): the height is published in the commit that lays the dock out (no
  observer needed - red on the old code, which kept the folded value until its observer reported); an
  observer report of a size change is kept and an unchanged value is not written again.
- `useHudMetric.test.tsx` (new, 3): both panels are read before either variable is written; a render
  with the same size does not measure; an observer report does; a negative size is published as 0.
- `useFitStrip.test.tsx` (new, 1): fits on mount, not on a render with the same numbers, re-fits when
  the room grows; `fitStrip.test.ts` unchanged.
- `dicePainter.test.ts` +1: `DicePainter.on` takes every value from one read before it writes the canvas
  (no rect/style read after the first write).
- `TutorialTour.test.tsx`: one test now waits a frame after mounting a decision window before it moves
  the mocked gate (the screen is read in the frame's animation callback now).

### QA (inside `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint src/domains/tutorial src/domains/game-shell src/domains/battle` - exit 0.
- `npx vitest --run src/domains/tutorial src/domains/game-shell src/domains/battle` - exit 0, 96 files,
  **668 tests**.
- `npm run build -- --outDir test-results/T-0061/dist-qa` - exit 0 ("built in 1m 57s"), `frontend/dist`
  untouched.

### Skipped

- `npm run e2e` (out of scope).
- dpr 2, other viewports, the tutorial on (the roll numbers use tips off, as T-0052 did; with tips on the
  observer reads once per frame and its cost is bounded by that, but it was not measured on production).
- A second roll of the same combat round (unchanged by T-0052's finding).

### Open for the orchestrator

- `## Done when` asks for a clearly lower median of the longest task. It is 178 vs 180.5 ms: the long
  work per roll fell by a quarter of a task, but the longest one is `HeroBoardFxLayer` + the tab overflow
  check + the browser's restyle of the battle window, all outside this ticket's files. Decide whether
  a follow-up ticket takes those, or whether the lower total is enough for this one.
- Evidence and harnesses are in `frontend/test-results/T-0061/` (git-ignored): `setup.mjs`,
  `probe-dock.mjs` + logs, `battle.mjs`, `numbers.mjs`, `slow-reads.mjs`, `trace-cost.mjs`,
  `profile.mjs`, both dists.
