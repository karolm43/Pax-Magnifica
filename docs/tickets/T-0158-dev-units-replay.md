---
id: T-0158
title: /dev/units - entrance plays every time, every showcased ship fires, a Replay button
status: done
owner: builder
scope: frontend
created: 2026-12-07
---

## Goal

On every `/dev/units` preview the user sees the whole animation every time: the entrance plays on each visit
(not only the first in the browser tab), every ship of the showcased side fires in the salvo, and a "Replay"
button restarts the view without reloading the page.

## Context

- User report 2026-12-07: "sometimes not all of them fire, and the entrance does not work at all any more".
- Cause of the entrance (orchestrator, read in code): `BattleFleet` remembers arrivals per `entryKey` in the
  module map `ENTRY_START` and in `sessionStorage["battle:arrived"]`
  (`frontend/src/domains/battle/BattleFleet.tsx:92-110`, `:751`, `:786-793`). That is right for a real game
  (an arrival plays once), but the dev page passes FIXED keys (`entryKey="dev-units-left"`, `` `dev-${look}-left` ``,
  `` `dev-heavy-${left}-${right}-left` ``, ... in `frontend/src/pages/DevUnitHardwarePage.tsx`), so after the first
  view of a preview its entrance is skipped for the rest of the tab session, also after a reload.
- Cause of "not all fire": the dev volleys are hand-built with a fixed bolt count that can be smaller than the
  ship count (e.g. `BattleView`, `DevUnitHardwarePage.tsx:251-258`: 4 bolts for 5 Super Dreadnoughts) and the
  salvo plays once on mount (`ready && !entry && <VolleyLayer ...>`).
- T-0157 made `/dev` the menu and `UNIT_VIEWS` the list of views; T-0146 (designer) may have added views to the
  same file - keep them.

## Steps

1. `DevUnitHardwarePage.tsx`: a per-mount nonce (e.g. `useState(() => crypto.randomUUID())` or a counter in the
   page) appended to every `entryKey` the page passes, so each mount is a fresh arrival. Do not change
   `BattleFleet` or anything under `frontend/src/domains/**`.
2. Every dev salvo gives each ship of the showcased side at least one bolt (derive the bolt list from the fleet's
   ship count instead of a literal), keeping the existing hit/miss mix and staggering.
3. A small fixed "Replay" button (next to the T-0157 back link) that remounts the preview (bump a `key`), so the
   entrance or salvo plays again; it also gets a new nonce.
4. `DevUnitHardwarePage` vitest: two mounts produce different entry keys; a salvo has >= one bolt per showcased
   ship for each battle view; Replay remounts.

## Done when

- Opening any entrance view twice in the same tab plays the entrance both times; Replay replays it.
- Every showcased ship fires in every salvo view.
- No change under `frontend/src/domains/**` or `frontend/src/shared/**`; the shipped build has no `/dev` routes.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages
npx vitest --run src/pages src/domains/battle
npm run build
```

## Out of scope

- `BattleFleet` arrival memory in a real game; any animation look; `DevFxPage` / `DevSceneFxPage` (unless the same
  fixed-key bug is found there: then note it in `## Result`, do not fix).

## Result

Status: done, ready for review. No commit.

### Changed files

- `frontend/src/pages/DevUnitHardwarePage.tsx`
  - Per-mount arrival nonce: a boot id (`Math.random`) + a module counter, provided through
    `EntryNonceContext`; every `entryKey` the page passes to `BattleFleet` is now
    `` `${nonce}-<view key>` `` (T-0146's `cvhcf` / `all146` / `cfflight` / `cfrest` views untouched and kept).
  - `salvoBolts(key, from, rows, offsetMs)`: one bolt per ship of each row (`shot` running `0..count-1`),
    still 160 ms apart with one miss in four. Replaces the hand-built 4-bolt arrays and the old `devBolts`;
    `fleet` / `infantryFleet` / `devSide` now return their `rows`, and the T-0145/T-0146 firing sides pass
    their rows instead of a base-type literal. Every battle view: `battle`, `ground`, `destroyer` (incl. AFB),
    `cruiser`, `titan`, `heavy`, `all145`, `cvhcf`, `all146` (both rows).
  - "⟲ Replay" chip beside the back link: bumps the nonce and re-keys a `<Fragment key={nonce}>` around the
    preview, so the whole preview remounts (arrival effect + salvo run again). The animation-freeze effect
    also re-runs on `nonce`, so `?at=` still freezes a replayed frame.
- `frontend/src/pages/DevBackLink.tsx`, `DevBackLink.module.css`
  - The chip row is now one fixed flex bar with an optional `action` slot; new `DevBarButton` renders the
    same chip as a `<button>`. Other dev pages (`DevFxPage`, `DevSceneFxPage`) use it without `action` and look
    unchanged.
- `frontend/src/pages/DevUnitHardwarePage.test.tsx` (new)
  - `BattleFleet`/`VolleyLayer` replaced by probes rendering inside the battle field: two mounts of the page
    give disjoint arrival keys; Replay produces fresh keys and a new volley node (a real remount, not a
    re-render); for every battle view each firing side has a distinct `shot` per ship of every base type
    (the plain-vs-plain row of `all146` included), and every salvo has a firing side.

### QA (frontend/)

| Command | Outcome |
| --- | --- |
| `npx tsc --noEmit -p tsconfig.app.json` | green - "TypeScript: No errors found" |
| `npx eslint src/pages` | green - "ESLint: No issues found" |
| `npx vitest --run src/pages src/domains/battle` | green - PASS (303) FAIL (0) |
| `npm run build` | green - 7953 modules, built in 2m 13s (chunk-size warnings only) |

Extra check: `dist` has no `dev/units` string, so the shipped bundle still has no `/dev` routes.

### Skipped

- Nothing from the ticket's QA list. No backend QA (frontend-only change); no Playwright/e2e (no browser run
  requested and the dev routes are Vite-only).

### Notes / open questions

- `frontend/src/pages/DevSceneFxPage.tsx` has the same fixed arrival key (`entryKey={`dev-${align}`}`) but also
  hardcodes `skipEntry`, so its fleet entrance never plays at all. Out of scope here (noted, not fixed).
- Each dev visit adds new keys to `sessionStorage["battle:arrived"]` (that is `BattleFleet`'s per-tab memory).
  Harmless for a dev preview, but the list grows while the tab lives; `resetFleetEntries()` still clears it.
- The salvo now has exactly one bolt per ship (as the ticket asks), so a one-ship side (Prototype War Sun) fires
  one bolt instead of the old four.

