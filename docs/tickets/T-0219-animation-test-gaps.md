---
id: T-0219
title: Close the unit and hero animation test gaps and refresh the animation register
status: done
owner: builder
scope: frontend
created: 2026-12-08
---

## Goal

Every unit and hero animation the player can see is pinned by a behavioural test, so a later change cannot silently
break how it looks or when it plays, and the animation register tells the truth about what is done.

## Context

- Gap list (explore, 2026-12-08): every `HERO_BOARD_FX` key is in the registry-completeness test
  (`frontend/src/domains/game-shell/components/KeyMoments/heroBoardFx.test.ts:172`), but two hero recipes have no
  behavioural test: `naazhero` (`heroBoardFx.ts:641`) and `naaluhero` (`heroBoardFx.ts:656`). One unit motion key has
  no test: `crimson_destroyer` (`frontend/src/shared/ui/Unit/engines.ts:43`; used in `factionUnit.ts:95`).
- Patterns to copy: hero tests such as `crimsonFx.test.ts:66`, `ralnelFx.test.ts:57`, `firmamentFx.test.ts:140-155`
  (target, mark, timing such as `revealAt < ms`); unit motion tests such as `destroyerFx.test.tsx:53` (argent) and
  `:224` (ralnel).
- `docs/ANIMATIONS_UNITS_HEROES.md` §2 (`:86-110`) still lists T-0134, T-0135, T-0136 and T-0160 work as open, but
  those tickets are `done`; the totals at `:154-162` follow from that.
- Signatures and other non-unit animations stay frozen (`docs/ANIMATIONS_UNITS_HEROES.md:164`); do not touch them.

## Steps

1. `+frontend/src/domains/game-shell/components/KeyMoments/naazNaaluHeroFx.test.ts` - behavioural cases for
   `naazhero` and `naaluhero`: what they target, which mark they draw, their timing relations (as the other hero tests).
2. `frontend/src/domains/battle/destroyerFx.test.tsx` - a `crimson_destroyer` case like the argent / ral nel ones.
3. `docs/ANIMATIONS_UNITS_HEROES.md` - §2 and the totals: mark the redraws and the fleet entrance done with their
   tickets (read each ticket's `## Result` to confirm what was accepted); keep the frozen list unchanged.

## Done when

- The three animations have behavioural tests that fail if their recipe/motion is removed (anti-vacuity).
- The register's §2 and totals match the tickets.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/KeyMoments src/domains/battle
npx vitest --run src/domains/game-shell/components/KeyMoments src/domains/battle
```

## Out of scope

- Changing any animation; signatures (frozen); any `src/**` backend file.

## Result

status: done. Builder, 2026-12-08. Tests and the register only; no animation changed.

### Changed files

- `frontend/src/domains/game-shell/components/KeyMoments/naazNaaluHeroFx.test.ts` (new) - four behavioural
  cases: Perfect Synthesis targets every Naaz-Rokha system (space and ground) with `forge` / `scan`, sounds
  climb and end before `ms`, no flash/quake/reveal, mark unique; C-Radium Geometry targets every Naalu system
  with `psi` / `mist`, first sound at 0, mark unique; a cross case proves each recipe keys off its own faction
  (swapped factions give the other faction's systems); God-Mode purges open no moment.
- `frontend/src/domains/battle/destroyerFx.test.tsx` - one new case: the flight-engine nozzle for
  `crimson_destroyer` is 0.6 of a plain destroyer's flame, `crimson_destroyer2` is 0.45, so II is shorter
  than I (`engines.ts:43` "baffled exhaust ports"). The LOOKS loop already covered the Exile look.
- `docs/ANIMATIONS_UNITS_HEROES.md` - §1.2 now lists all 33 heroes (the five redraws added with their
  tickets), §2 says 0 remain in scope and marks the five heroes done in T-0161 / T-0162 (frozen and excluded
  rows unchanged), T-0160 marked `done`, totals updated (heroes 33 / to redraw 0), date 2026-12-08.

### QA (frontend/)

- `npx tsc --noEmit -p tsconfig.app.json` - no errors.
- `npx eslint src/domains/game-shell/components/KeyMoments src/domains/battle` - no issues.
- `npx vitest --run src/domains/game-shell/components/KeyMoments src/domains/battle` - 653 passed, 0 failed.

Skipped: `npm run build` - no imports, assets or Vite config moved. No backend QA - frontend/docs only.

### Anti-vacuity

1. Removed `HERO_BOARD_FX.naazhero` (`heroBoardFx.ts:641-653`) temporarily; file restored byte-identical
   (SHA-256 match).
   - `Perfect Synthesis scans every Naaz-Rokha system, on the forge mark` FAILED:
     `TypeError: Cannot read properties of undefined (reading 'area')` at `heroBoardFx.ts:1151`, called from
     `naazNaaluHeroFx.test.ts:71` (line 85).
   - `the two heroes target their own pieces only, never each other's` FAILED: same TypeError at
     `naazNaaluHeroFx.test.ts:127`.
   - Green after restore: 4/4 in the file.
2. Removed `HERO_BOARD_FX.naaluhero` (`heroBoardFx.ts:656-667`) temporarily; restored byte-identical.
   - `C-Radium Geometry spreads the mist over every Naalu system, on the psi mark` FAILED:
     `TypeError: Cannot read properties of undefined (reading 'area')` at `heroBoardFx.ts:1152`, from
     `naazNaaluHeroFx.test.ts:71` (line 107).
   - `the two heroes target their own pieces only...` FAILED: same at `naazNaaluHeroFx.test.ts:128`.
   - Green after restore.
3. Removed the `crimson_destroyer` row from `FACTION_MOTION` (`engines.ts:43`) temporarily; restored
   byte-identical.
   - `the Exile's baffled drive is the shortest destroyer flame, shorter still on II` FAILED:
     `AssertionError: expected 1 to be close to 0.6, received difference is 0.4, but expected 0.005`
     at `destroyerFx.test.tsx:251` (line 252 would fail next).
   - Green after restore (the file's 17 tests pass; `git status` shows `engines.ts` clean).

`git status` confirms no production file is modified: only the two test files and the register.

### Open questions

- The five new §1.2 rows use the current `heroBoardFx.ts` line numbers; older rows in the table already point
  at pre-T-0162 lines (e.g. `mahacthero` and `empyreanhero` both say `:740`). Left as-is because the ticket
  scopes the register change to §2 and the totals; worth a separate pass if the line column should be exact
  throughout.
