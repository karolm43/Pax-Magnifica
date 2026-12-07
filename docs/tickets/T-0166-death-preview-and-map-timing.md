---
id: T-0166
title: /dev/units death preview, and the map removal wait shortened to the new flash
status: done
owner: builder
scope: frontend
created: 2026-12-07
---

## Goal

The user can watch unit deaths at `/dev` (a preview where a fighter, a cruiser, a dreadnought, an infantry and a
mech are destroyed), and the board no longer waits after a unit's map flash has ended.

## Context

- T-0165 (unit death as a flash, `## Result`) shipped without frames because no `/dev/units` preview shows a dying
  unit. Death lifecycle: `useDyingShips` in `frontend/src/domains/battle/useBattleFx.ts` (`DYING_MS` 2450,
  stagger `DIE_STAGGER_MS`), `ShipView.dying` / `dieDelay`, CSS keyed on `.ship[data-dying]` starting at
  `calc(1.1s + var(--die-delay))`.
- Map: T-0165 made the board removal a 360 ms flare (`UnitStack.module.css`, `UnitStack/transition.ts`), but
  `frontend/src/entities/replay/historicalMapTransitions.ts:88` still waits 780 ms for a removal. User decision
  2026-12-07 (orchestrator on the user's behalf, T-0165 question 2): shorten it to the new duration - derive it from
  one constant shared with the CSS duration rather than a second literal.
- `/dev` menu: every new view goes into `UNIT_VIEWS` in `frontend/src/pages/DevUnitHardwarePage.tsx` (guard test
  `DevIndexPage.test.tsx`; `fx:sheets` reads the same list, `frontend/scripts/fx-sheets.mjs`).

## Steps

1. `DevUnitHardwarePage.tsx`: new view `death` ("Unit death: flash and gone"): a space row (plain fighter,
   cruiser, dreadnought on one side, a war sun optional) and a ground row (infantry, mech). The page mounts the
   units alive, then marks them dying (`dying: true`, staggered `dieDelay` like `useDyingShips`) after ~1 s, so
   the whole sequence plays; Replay replays it. Add it to `UNIT_VIEWS` (no version/entry chips needed).
2. `historicalMapTransitions.ts`: the removal wait equals the T-0165 map flash duration from one shared constant.
3. Tests: the death view renders dying units in both rows; the map removal wait equals the CSS duration (parse the
   CSS or share the constant).
4. Run `npm run fx:sheets -- --only death` (own servers, port 8166 / 5366, stop afterwards) and put the sheet(s) in
   `frontend/test-results/T-0165/`.

## Done when

- `/dev` lists the death preview; the sheet shows each unit flash and vanish; the map wait matches; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/entities/replay src/domains/map
npx vitest --run src/pages src/entities src/domains/map
```

## Out of scope

- Any look change (the death look is T-0165's); backend.

## Result

`status: review`. No look was touched: the preview runs T-0165's own death layers.

### Changed files

- `frontend/src/pages/DevUnitHardwarePage.tsx` — `?view=death` (`UNIT_VIEWS` entry "Unit death: flash and
  gone"): `DeathView` = a space row (fighter, cruiser, dreadnought) and a ground row (infantry, mech), each a
  real `BattleFleet` inside the battle window (`data-kind` space / ground). `useDeathPreview` mounts them alive
  and, after `DEATH_ALIVE_MS` (1000 ms, exported), marks every one `dying` with `dieDelay = index *
  DIE_STAGGER_MS` (the `useDyingShips` stagger, imported, not re-declared). The wrecks stay in the DOM (the
  CSS ends at `opacity: 0`), so Replay (the page's remount nonce) plays the whole sequence again. Page
  doc-block line added.
- `frontend/src/pages/DevUnitHardwarePage.test.tsx` — `BattleFleet` probe now also exposes `data-dying` /
  `data-delays`; two tests: both rows stand alive and then die with the stagger (0 / 280 / 560 ms space,
  0 / 280 ms ground), and Replay re-arms the sequence.
- `frontend/src/entities/replay/historicalMapTransitions.ts` — new exported `MAP_UNIT_REMOVED_MS = 360`;
  `mapUnitTransitionDuration` returns it for a `removed` transition (was the literal 780). No second literal.
- `frontend/src/entities/replay/mapRemovalTiming.test.ts` — new: parses `mapUnitRemoved ... 360ms` out of
  `UnitStack.module.css` (same reading as T-0165's `unitDeath.test.ts`) and asserts `MAP_UNIT_REMOVED_MS`
  equals it, plus a plan over a destroyed stack whose `durationMs` is exactly `delayMs + MAP_UNIT_REMOVED_MS`.

### QA (frontend/)

- `npx tsc --noEmit -p tsconfig.app.json` — **PASS for this ticket, but the project now fails on a file added
  by a parallel session at 10:39**: `src/pages/fxGeometryViews.test.ts` (T-0167 work, not in this diff) has 3
  `TS2345` errors on `attrs`/`Record<string, string>`. Re-ran the same config with only that file excluded
  (temporary `tsconfig`, deleted): `tsc` exit 0. Before that file appeared the plain command was exit 0.
- `npx eslint src/pages src/entities/replay src/domains/map` — exit 0.
- `npx vitest --run src/pages src/entities src/domains/map` — 55 files / 380 tests passed.
- `npm run fx:sheets -- --base http://127.0.0.1:5366 --only death` (own servers: `e2e_server.py --port 8166`,
  `vite --port 5366`; both stopped afterwards) — 1 preview, 2 sheets. Copied to
  `frontend/test-results/T-0165/death-both-salvo-r1.png` (space row) and
  `frontend/test-results/T-0165/death-both-salvo-r2.png` (ground row); raw output in
  `frontend/test-results/fx-sheets/` (git-ignored). The sheets show the units alive, then each one flaring and
  gone, then the smoke.
- Verified live in the browser (Playwright probe, temporary file removed): `[data-dying]` arrives ~1 s after
  mount, delays are `0 / 280 / 560` (space) and `0 / 280` (ground), the hull reaches `opacity: 0` at
  1.1 s + delay. No `time.time`-style injection needed.

### Notes / open questions

- The contact sheet's t = 0 is the page's `data-frozen`, which on this image-heavy page appears ~0.8 s after
  mount, so the sheet catches only the last ~150 ms of the alive beat; the death (and the stagger) is fully
  filmed. That is `fx-sheets`' own convention, not changed here (`frontend/scripts/**` is another builder's).
- `MAP_UNIT_REMOVED_MS` lives in `entities/replay` (not `UnitStack/transition.ts`): `entities` must not import
  `domains`, and `transition.ts` is already modified by T-0165. The CSS keeps its `360ms`; the new test binds
  the two.
- The T-0166 flash itself (T-0165's `.explosion` / `unitFlashOut` layers) was not touched, per the ticket.
- Skipped: `npm run build` (no import/asset/Vite change), backend QA (frontend-only).

