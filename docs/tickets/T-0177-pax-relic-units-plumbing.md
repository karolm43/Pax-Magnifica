---
id: T-0177
title: PAX relic units - owner colour, slots and previews for Tyrant's Lament and Plenary Orbital
status: done
owner: builder
scope: frontend
created: 2026-12-07
---

## Goal

Tyrant's Lament and Plenary Orbital show whose they are on the map and in the battle window, and every place
where the following design tickets (T-0178 map look, T-0179 Tyrant entrance and shot, T-0180 Tyrant death)
plug in already exists with a plain, working fallback. Today both draw one neutral sprite and the owner is
not readable.

## Context

- User (2026-12-07): both relics must stand out on the map in a colour no player has; the Tyrant gets its own
  battle entrance, shot and death. Decisions: "obsidian hull + aura + small ring in the owner's colour" (black
  rejected: `blk` is a selectable player colour, `entities/data/colors.ts:105`); the Tyrant death is a fourth,
  separate heavy death.
- Rules: no rule change; UI only. Card text `entities/data/relics.ts:107-113,196-202` ("NOT a Flagship"; SPACE
  CANNON 5x3, ANTI-FIGHTER BARRAGE 5x3, SUSTAIN DAMAGE, Combat 5x3). The Plenary Orbital is a space dock on a
  planet; it never fights, so it has no battle animation.
- Facts (explore, 2026-12-07):
  - Map: one component, `shared/ui/Unit.tsx:61` (`getUnitSprite`) -> `SpriteUnitImage` `:95-101`; overlays
    `Unit.tsx:93-137`, `shared/ui/Unit/overlays/`. Stacks `domains/map/components/UnitStack.tsx:377-393`, colour
    `UnitImagesLayer.tsx:58` -> `useResolveColorAlias.ts:10-12`.
  - `shared/ui/Unit/unitSprites.ts:133,146-148`: `SHARED_SPRITE_UNITS` drops `colorAlias`. Shared sheet frames
    `entities/data/renderedSpriteDimensions.ts:270-277`.
  - Battle hull: same `Unit`, `domains/battle/BattleFleet.tsx:510-512`; attributes `data-base` `:395`,
    `data-ship-base` `:421`; owner tint `--side-rgb` (`BattleOverlay.module.css:613-625`).
  - Shot: `domains/battle/BattleVolley.tsx:594-620` `shotKind`, sound `:583-590`. Entrance: CSS by
    `data-base`, timing `fleetEntry.ts:16-27`; size/rank `formationLayout.ts:79,84,95`; engines
    `shared/ui/Unit/engines.ts:6`.
  - Death registry: `domains/battle/deaths/heavyDeath.ts:25-30` (`dn/ws/fs`), `deaths/index.ts:13-26`; contract
    in T-0173 `## Result`.
  - Previews: `pages/DevUnitHardwarePage.tsx` (`UNIT_VIEWS` `:1449`, `unitView` `:1440`, `HEAVY_SHIPS` `:903`,
    map slots `hardwareDocument` `:137-158`); `/dev/units/wall` expands `UNIT_VIEWS` by itself.
- **Parallel work:** T-0174/T-0175 designers edit `deaths/WarSunDeath.*`, `deaths/FlagshipDeath.*` and may extend
  `deaths/heavyDeath.test.tsx`; T-0172 edits `game-shell/components/KeyMoments` and `ActivityPanel`. Do not touch
  those files.

## Steps

1. `shared/ui/Unit/unitSprites.ts` + `shared/ui/Unit.tsx`: relic units keep the owner's `colorAlias`. Export one
   source of truth `RELIC_UNITS` (`tyrantslament`, `plenaryorbital`). `Unit` puts `data-relic="<asyncId>"` and
   `--owner-rgb` on its root and renders a plain owner ring overlay (new `overlays/RelicOwnerRing.tsx` + CSS
   module): a thin circle in the owner colour. T-0178 restyles it, so keep it minimal.
2. `domains/battle/BattleFleet.tsx`: the Tyrant's ship gets `data-relic="tyrantslament"` (no class names in
   logic beyond reading `RELIC_UNITS`). `formationLayout.ts`: the Tyrant uses the dreadnought's size, rank and
   hull ratio (T-0179 may tune). `engines.ts`: no entry yet.
3. `BattleVolley.tsx`: add a `tyrant` shot kind for every die the Tyrant rolls in the battle window (combat
   and anti-fighter barrage); for now it renders exactly like today's default shot, with the default sound.
4. `deaths/heavyDeath.ts` + `deaths/index.ts`: add class `tyrant` mapped from `tyrantslament`, slot file
   `deaths/TyrantDeath.tsx` + `TyrantDeath.module.css` exporting `null`, so the shared death stays until T-0180.
5. `pages/DevUnitHardwarePage.tsx`: a `relic` view, with the Tyrant's Lament in a battle row (both sides, entry and
   salvo) and a Plenary Orbital on a planet plus a Tyrant in space in the map slots. Plus one owner of colour `blk`
   to prove the relic does not read as the black player.
6. Tests (new files, do not extend `heavyDeath.test.tsx`): `shared/ui/Unit/relicUnits.test.tsx` (owner colour kept,
   `data-relic`, ring present for both, normal units unchanged); `domains/battle/deaths/tyrantDeath.test.ts`
   (class `tyrant` for `tyrantslament`, null slot falls back to the shared death); a `shotKind` case for the Tyrant.
   Extend `pages/DevUnitHardwarePage.test.tsx` for the new view.

## Done when

- On the map both relics show a ring in the owner's colour; the owner is readable for a `blk` player.
- The Tyrant in battle carries `data-relic`, a `tyrant` shot kind and the `tyrant` death class, all falling back
  to today's look; `/dev/units?view=relic` and `/dev/units/wall` show it.
- QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui src/domains/battle src/domains/map src/pages
npx vitest --run src/shared/ui src/domains/battle src/domains/map src/pages
```

## Out of scope

- Any visual design (obsidian, aura, motion): T-0178, T-0179, T-0180.
- `deaths/WarSunDeath.*`, `deaths/FlagshipDeath.*`, `deaths/heavyDeath.test.tsx`, KeyMoments, ActivityPanel,
  backend, sprite sheet art.

## Result

Status: `review`. All plumbing is in; no visual design added (the ring is a thin circle).

**Changed files**

- `frontend/src/shared/ui/Unit/unitSprites.ts` - `RELIC_UNITS` (the one list of `tyrantslament` /
  `plenaryorbital`) + `isRelicUnit`; the relic sprite keeps the shared sheet but returns the owner's
  `colorAlias` instead of `"shared"`.
- `frontend/src/shared/ui/Unit.tsx` - the root carries `data-relic="<asyncId>"` and `--owner-rgb`
  (from `resolvePrimaryRgb(colorAlias)`) and renders the ring; normal units unchanged.
- `frontend/src/shared/ui/Unit/overlays/RelicOwnerRing.tsx` + `.module.css` (new) - minimal thin circle in
  `--owner-rgb`, `data-relic-ring`, `aria-hidden`; restyled by T-0178.
- `frontend/src/domains/battle/BattleFleet.tsx` - `data-relic` on the ship (`isRelicUnit`); `data-death`
  now carries the heavy class from `heavyDeathClassOf` even while its slot is null.
- `frontend/src/domains/battle/formationLayout.ts` - `tyrantslament` = dreadnought size (108), hull ratio
  (0.62) and rank (4), each marked as T-0179-tunable.
- `frontend/src/domains/battle/BattleVolley.tsx` - `tyrant` shot kind + `relicOf(shooter)`; set on both the
  planned (flight) and DOM-measured shot paths; the sound stays the default `plasma` one.
- `frontend/src/domains/battle/BattleOverlay.module.css` - `[data-kind="tyrant"]` copies the plasma beam
  exactly (plain fallback, no new effect).
- `frontend/src/domains/battle/deaths/heavyDeath.ts` - class `tyrant`, `tyrantslament` maps to it.
- `frontend/src/domains/battle/deaths/index.ts` - registry entry `tyrant: tyrantDeath`.
- `frontend/src/domains/battle/deaths/TyrantDeath.tsx` + `.module.css` (new) - slot exporting `null`
  (shared death stays until T-0180); `.dying` edition point for the future recipe.
- `frontend/src/pages/DevUnitHardwarePage.tsx` - `?view=relic`: a battle with the Tyrant on both sides
  (owner black left, orange right; `entry=1` plays the arrival) and the map at rest with the Tyrant in the
  middle system's space and the Plenary Orbital on its first planet, both of the `blk` player. Info-list
  and doc comment updated (the wall expands `UNIT_VIEWS` by itself).
- Tests: `frontend/src/shared/ui/Unit/relicUnits.test.tsx` (new), `frontend/src/domains/battle/deaths/
  tyrantDeath.test.ts` (new), `frontend/src/domains/battle/tyrantRelic.test.tsx` (new: `shotKind` for the
  Tyrant, `data-relic`/`data-death` on the ship), `frontend/src/pages/DevUnitHardwarePage.test.tsx`
  (extended with the relic view).

**QA (run in this session, `frontend/`)**

- `npx tsc --noEmit -p tsconfig.app.json` - clean.
- `npx eslint src/shared/ui src/domains/battle src/domains/map src/pages` - clean.
- `npx vitest --run src/shared/ui src/domains/battle src/domains/map src/pages` - **784 passed, 1 failed**
  (94/95 files). The only failure is `src/domains/battle/deaths/heavyDeath.test.tsx:71`:
  `Object.keys(HEAVY_DEATHS)` now includes `"tyrant"`, while that assertion still expects
  `["dreadnought", "flagship", "warsun"]`. The file is explicitly out of scope for this ticket (parallel
  designers' file) and was not touched, as instructed. One-line fix for whoever owns it:
  `expect(Object.keys(HEAVY_DEATHS).sort()).toEqual(["dreadnought", "flagship", "tyrant", "warsun"])`.
  Every other test of that file passes (12/13).

**Skipped**

- Visual/frames check of `?view=relic` (no screenshot tooling in this session; no design in scope anyway).
- Backend QA: not applicable (frontend-only ticket).
- `docs/PROGRESS.md` note: left to the orchestrator (shared file, block notes are owned there).

**Open questions**

- The `heavyDeath.test.tsx` exact-key assertion above: it must change for the `tyrant` slot to exist. It is
  a direct consequence of Step 4, not a new test. Confirm that the owner of that file applies it (or allow
  this ticket to, since T-0174/T-0175 are `done` and the file is no longer being edited).

