---
id: T-0159
title: Infantry II halo on the map, and own sounds for the Hybrid Crystal Fighter and Advanced Carrier II
status: done
owner: builder
scope: frontend
created: 2026-12-07
---

## Goal

On the map, a faction infantry II (Letani Warrior II, Crimson Legionnaire II, Spec Ops II) shows its faint static
halo at rest, as T-0141 intended. In battle, the Hybrid Crystal Fighter sounds like its own light, glassy weapon
instead of the shared heavy plasma, and the Advanced Carrier II drop-pod shot sounds like a drop pod through flak.

## Context

- User decisions 2026-12-07: "yes" to the halo fix; "a different sound, maybe" for the fighter.
- Halo: T-0146 `## Result` (pre-existing bug): the T-0141 infantry II halos are written as
  `.stackWrapper[data-faction-unit="*_infantry:2"]` rules, but infantry render as a BADGE (`isBadgeUnit`), and
  `.stackWrapper` is not used for badges. T-0146 added `data-faction-unit` on `.badgeContainer`; the naalu fighter
  II halo already uses `.badgeContainer[...]` - follow that pattern (in `frontend/src/domains/map/components/
  UnitStack.module.css`). Same colours and strength as the existing T-0141 halo rules; static (no animation).
- Sound (orchestrator's choice, existing samples only - `assets/extra/sfx/battle/`, `SoundName` in
  `frontend/src/domains/battle/battleSound.ts`, `SoundOpts` has `gain` and `rate`):
  - Hybrid Crystal Fighter shot (I and II): `laser`, `gain: 0.45`, `rate: 1.3` (lighter, higher, glassy) instead of
    `plasma`. Quieter than a capital ship on purpose (tone rule, `docs/ANIMATIONS.md`).
  - Advanced Carrier I shot (assault boat): keep the current sound.
  - Advanced Carrier II drop-pod shot: `dropPod` (`gain: 0.4`, as in `BattleFleet.tsx:836`) at launch, and a short
    `flak` at `gain: 0.25` timed to each of the two flak bursts drawn by T-0146.
  - Where the shot sound is chosen: `frontend/src/domains/battle/BattleVolley.tsx` (`shotKind`, ~line 527, and the
    sound mapping that follows); T-0146 added `data-*` hooks for these units - read its `## Result`.

## Steps

1. `UnitStack.module.css`: `.badgeContainer[data-faction-unit=...infantry:2]` halo rules for the three infantry
   (copy of the T-0141 halo values); remove or keep the dead `.stackWrapper` infantry rules - say which in Result.
2. `BattleVolley.tsx` (+ `battleSound.ts` only if a type needs it): the sound choices above. No new sample files.
3. Tests: vitest that a naalu_fighter bolt plays `laser` with gain 0.45 / rate 1.3 (mock `playBattleSound`),
   that the Advanced Carrier II drop-pod shot plays `dropPod` and two `flak`, that the plain fighter still plays
   its old sound; a CSS test that the badge halo selector exists for each of the three infantry II.

## Done when

- The infantry II halo is visible on the map at rest (badge), static.
- The crystal fighter and carrier II drop pod have their own sounds; every other unit's sound is unchanged.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle src/domains/map
npx vitest --run src/domains/battle src/domains/map src/shared/ui
```

## Out of scope

- New audio files, any visual change other than the infantry badge halo, `frontend/src/pages/**` (T-0158 is
  editing it), backend.

## Result

Built on the uncommitted T-0146 hunks in the same files (not reverted).

**Changed files** (all under `frontend/src/`):
- `domains/map/components/UnitStack.module.css`: the three T-0141 infantry II halo rules moved from
  `.stackWrapper[data-faction-unit=...]` to `.badgeContainer[data-faction-unit=...]` (same colours, same
  `drop-shadow` strength, still static). The dead `.stackWrapper` infantry rules were **removed** — `gf` is
  always `isBadgeUnit`, so no infantry stack ever gets `.stackWrapper`. Comment updated; the Naalu fighter II
  badge halo rule is untouched.
- `domains/battle/BattleVolley.tsx`: new exported pure helper `unitShotSound(s)` — `hcf` (I and II) →
  `laser`, `gain 0.45`, `rate 1.3`; `cv === "2" && relay` (the off-hull drop pod) → `dropPod`, `gain 0.4`;
  everything else `null` (generic kind → sound map unchanged). The shot-sound timer uses the override, and a
  pod additionally schedules two `flak` calls (`gain 0.25`) at `delayMs + 360` / `+ 560` — the same moments the
  T-0146 look blooms its two bursts. `shotKind` is unchanged, so no beam/muzzle/impact look changed. Both new
  sounds and the flak bursts sit under the existing 12-launch cap; the flak uses the shot's pan (shooter side).
- `domains/battle/infantryFx.test.tsx` (extended): the CSS test now requires a `.badgeContainer[...]` halo for
  each of `arborec_infantry:2`, `mahact_infantry:2`, `sol_infantry:2`, pins "filter, no animation", and rejects
  the old `.stackWrapper` selectors; a render test mounts `UnitStack` with each infantry II at rest (no
  transition) and asserts the `data-faction-unit` attribute sits on the badge container.
- `domains/battle/unitShotSounds.test.tsx` (new, 5 tests): the pure mapping; a Naalu crystal fighter volley
  plays 4 × `laser` at `gain 0.45` / `rate 1.3` and never `plasma`; an Advanced Carrier II volley plays 2 ×
  `dropPod` (`gain 0.4`) and 4 × `flak` (`gain 0.25`) at the two burst offsets; Advanced Carrier I keeps 4 ×
  `plasma` with no pod/flak; a plain fighter keeps the generic `laser/plasma` map at `gain 0.55` with no rate.
  `playBattleSound` is mocked; fake timers drive the volley's timers.

**QA** (frontend/, run in this session):
- `npx tsc --noEmit -p tsconfig.app.json`: no errors.
- `npx eslint src/domains/battle src/domains/map`: no issues.
- `npx vitest --run src/domains/battle src/domains/map src/shared/ui`: 77 files, 581 tests passed.
- Targeted first: `unitShotSounds.test.tsx` 5/5, `infantryFx.test.tsx` 17/17.

**Skipped**: backend QA (frontend-only change), `npm run build` (no imports/assets/Vite change; tsc+eslint
green), e2e and a live map/battle check — no stills or browser run, so the halo and the pod sound are verified
by the CSS/DOM and sound-call assertions only, not visually.

**Open questions**: none. `battleSound.ts` was not edited (only `type SoundName` imported into
`BattleVolley.tsx`).
