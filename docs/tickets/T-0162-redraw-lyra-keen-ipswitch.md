---
id: T-0162
title: Redraw Lyra Keen and Ipswitch, with a battle-window version for each
status: done
owner: designer
scope: frontend
created: 2026-12-07
---

## Goal

Two heroes that fire during combat - Lyra Keen (Last Bastion) and Ipswitch, Loose Cannon (Mentak) - get the
drawings decided in T-0043, and a battle-window version, because today they play only on the map, hidden behind
the battle window.

## Context

- User decision 2026-12-07: this session works only on units and heroes; these two hero items move here from
  T-0136. Its other items (J.N.S. Hylarim flagship, Munitions Reserves) stay frozen.
- **Tone rule (binding):** `docs/ANIMATIONS.md` "Tone rule". `## Result` says how it is kept.
- Motifs (`docs/ANIMATIONS_PLAN.md` "REDRAW (T-0043) - planned", `docs/ANIMATIONS_LORE.md`):
  - **Bastion - Lyra Keen**: the two Seraph silhouettes or the Bastion crest instead of the bird; it fires when a
    galvanized unit dies in combat.
  - **Mentak - Ipswitch, Loose Cannon**: a wreck's plates pulled across on chains, re-welded in Mentak orange (no
    hooks); it fires at combat start; one plate set per ship really taken.
- "Every effect must be visible - a battle window hides the map" (`docs/handoff/ANIMATIONS_PAUSED.md`, Decyzje).
- Facts and `file:line`: T-0132 `## Result`, table "Redraw". Battle surface: `BattleFxRecipe`, `BATTLE_MARKS`,
  `frontend/src/domains/battle/BattleSignatureFx.tsx`; ships keep the fleet angle (T-0057/T-0063 step 6). Map
  recipes in `HERO_BOARD_FX` (`heroBoardFx.ts`).
- T-0160 (fleet entrance) is in the same battle files; start after it is committed.

## Steps

1. Redraw both; add the battle recipe for each (one glyph, two surfaces).
2. Tests per hero and per surface; Ipswitch plate sets follow the fact.
3. Stills into `frontend/test-results/T-0162/` in the battle window (both sides) and on the map.
4. `## Result`: R64 row texts and `docs/ANIMATIONS_LORE.md` entries for the scribe.

## Done when

- Both play in the battle window and on the map at `/dev/fx`; stills saved; QA green; tone rule followed.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/KeyMoments src/shared/ui/SignatureMarks src/domains/map/components/layers src/domains/battle src/pages
npx vitest --run src/domains/game-shell src/shared/ui src/domains/map src/domains/battle src/pages src/styles
```

## Out of scope

- `src/`, `docs/rules/`, `docs/ANIMATIONS_LORE.md`, every non-hero animation, flagships and mechs.

## Progress

- Plan: two shared glyphs `seraphs` (Lyra) and `salvage` (Ipswitch) in `SignatureMarks.tsx`, both in
  `BATTLE_MARKS`; map recipes in `HERO_BOARD_FX` switch mark; new `KeyMoments/heroBattleFx.ts`
  (`HERO_BATTLE_FX`); `KeyMomentStage` picks it while the battle window is open; hero moment carries
  `victim`/`lost` from its own `ability_used` note (`keyMoments.ts` playerMoments); /dev/fx gets
  `hero:<id>:battle` entries.
- Finding: Ipswitch's note (`src/core/hooks/factions/mentak.py:750`) is written at combat START with
  only `position` + `victim`; no ship is taken yet, and the later placements (`_place_sleepers`,
  `mentak.py:830`) write no note with types. So the real moment draws 0 plate sets (the claim);
  plate sets come from `lost` when a note carries it (dev preview). Open question for the orchestrator.
- Done (code): glyphs `Seraphs`/`Salvage` (`SignatureMarks.tsx`, + `surface` prop to glyphs), `BATTLE_MARKS`,
  `heroBattleFx.ts`, recipes in `heroBoardFx.ts` (mentakhero, bastionhero), `KeyMomentStage` routing,
  `keyMoments.ts` hero victim/lost, /dev/fx `hero:<id>:battle`, removed Grapple (`HeroFxMarks.tsx/.css`)
  and `BastionFxMarks.tsx/.test.tsx/BastionFx.module.css` (Apollo-only). Tests: `heroBattleFx.test.ts`,
  `SignatureMarks.test.tsx`, `DevFxPage.test.tsx`, `bastionFx.test.ts`.
- Done: QA, stills and frame sequences, `## Result`. Battle chain reach and Seraph silhouette were
  corrected after the first stills (see Result).

## Result

**Files** (all `frontend/src/`):
- `shared/ui/SignatureMarks/SignatureMarks.tsx` - new glyphs `Seraphs` and `Salvage` (+ `GLYPHS`,
  `BATTLE_GLYPH_SCALE` 1.4); glyphs get a `surface` prop (ships turn to the fleet angle only in the
  battle window); `SALVAGE_REACH` exported. Test: `SignatureMarks.test.tsx` (5 new cases).
- `domains/battle/battleSignatureStore.ts` - `seraphs`, `salvage` in `BATTLE_MARKS` (rendered by the
  existing `BattleSignatureFx`, covered by its `it.each`).
- `domains/game-shell/components/KeyMoments/heroBattleFx.ts` (new) - `HERO_BATTLE_FX`
  (bastionhero: anchor `foe`, 4.8 s, dim 0.4; mentakhero: anchor `self`, 4.8 s, dim 0.3),
  `heroBattleRecipe`, `heroMapUnits`. Test: `heroBattleFx.test.ts` (new).
- `KeyMoments/heroBoardFx.ts` - only my entries: `FxMark` `grapple`->`salvage`, `apollo`->`seraphs`;
  recipes `mentakhero` (4.8 s, dim 0.35) and `bastionhero` (5.2 s, dim 0.45, no sweep, no flash,
  quake 3 px) rewritten.
- `KeyMoments/keyMoments.ts` - a hero moment carries `victim`/`lost` from its own
  `ability_used` `leaders:<hero>` note in the same entry.
- `KeyMoments/KeyMomentStage.tsx` - a hero with a battle recipe plays it while
  `activeCombat`/`activeInvasion` is set (component `leaders:<id>`, victim, lost); on the map the
  hero run gets `victim`, `lost` and `units` (= taken pieces, as Vortex does).
- `KeyMoments/bastionFx.test.ts` - mark `seraphs`, no flash.
- Removed (dead): `Grapple` + its CSS in `map/components/layers/HeroFxMarks.tsx/.module.css`;
  `layers/BastionFxMarks.tsx`, `BastionFxMarks.test.tsx`, `BastionFx.module.css` (Apollo/phoenix only)
  and their three references in `layers/HeroBoardFxLayer.tsx`.
- `pages/DevFxPage.catalog.ts` - `hero:bastionhero:battle`, `hero:mentakhero:battle` entries; map hero
  entries get `units` from `lost`. `pages/DevFxPage.test.tsx` - two new cases; the `*_BOARD_FX` filter
  now skips non-object exports (T-0164's new `ORCHESTRA_SCENE_MS = 6000` broke its type-check).

**What it looks like** (stills + 400 ms frozen sequences + real-time sheets, both sides, map:
`frontend/test-results/T-0162/`, 36 PNGs; console errors: none):
- *Lyra Keen*: on the opponent's panel (battle) / over the system (map) the two Seraphs, tall armoured
  guardians with a ragged plate mantle and pointed hovering foot, rise slowly (beats 0.3-3.5), the
  eye in each helm lights, then one lance from the nearer Seraph to each rival piece the dice
  destroyed (the note's `lost`, victim's colour, fleet angle in battle); each piece withers into three
  burning shards. All dice missed (`lost: {}`) = two lances fall short. Old entry = two silhouettes.
- *Ipswitch*: chains pay out link by link from the Mentak fleet; in the battle window they cross the
  gap to the enemy front rank, on the map they stay inside the hex; flat clamps bite (beat 3). Per
  ship taken: three wreck plates hauled back along a chain (3 beats), welded at the seams, and the
  ship of that type stands in the Mentak player's colour. None taken = an empty dashed berth (it fades
  off the unit count on the map).

**Tone rule:** one tone each (Bastion gold `255 196 84`, Mentak orange `255 140 60`); no board-wide
flash (the old Apollo had `flashAt` + 6 px quake + dawn sweep; now no flash, no sweep, 3 px quake);
no `pop`/`stamp`/`glitch` (tested); slow `--e-io` rises and hauls, 4.8-5.2 s; the only bright spots are
small weld/impact cores; the shards are three per piece, not a spray.

**R64 row texts (for the scribe, 64.4 hero board effects):**
- `bastionhero` - Lyra Keen: the two Seraphs rise over the system where the galvanized unit fell and
  lance every rival piece the dice destroyed (`lost`, victim's colour); battle window: on the
  opponent's panel (`HERO_BATTLE_FX`), map otherwise. Glyph `seraphs`.
- `mentakhero` - Ipswitch: chains clamp onto the far side of the combat; one plate set hauled back and
  welded into a Mentak ship per ship taken (`lost`); none at combat start = empty berth. Battle
  window: over the Mentak panel, chains reach the enemy line. Glyph `salvage`.

**ANIMATIONS_LORE entries (for the scribe, replace the two rows):**
- `hero:bastionhero` | ... | Two Seraph guardians of ragged metal rise, their helm eyes light, one lance
  per destroyed rival piece, each piece breaks into burning shards; map and battle window. | yes |
  "a pair of massive, hovering guardians of ragged metal" (`factionLore.ts` The Seraphs); "hulls whose
  atoms were undergoing a rapid and violent disintegration" (`cardLore.ts` crisis). | Done in T-0162. |
- `hero:mentakhero` | ... | Chains with flat clamps across the combat; a wreck's plates hauled back and
  welded in Mentak orange into a ship of the taken type, or an empty berth when none is taken yet;
  map and battle window. | yes | the card text (place a ship of that type), `cardLore.ts` mentakhero
  ("The ship is ours!"); no hooks (T-0043). | Done in T-0162. |
- `docs/ANIMATIONS_PLAN.md` lines 371 and 1322 can move to done (not edited here).

**QA (real output):**
- `npx tsc --noEmit -p tsconfig.app.json` - clean (exit 0). An earlier run showed an error in
  `src/domains/battle/shotOrigin.test.tsx` (parallel battle-geometry work); gone on the final run.
- `npx eslint <ticket folders>` - 1 error, not mine: `src/pages/DevUnitHardwarePage.tsx:700`
  `'side' is assigned a value but never used` (uncommitted earlier-ticket / parallel work, left alone).
  My files: clean.
- `npx vitest --run src/domains/game-shell src/shared/ui src/domains/map src/domains/battle src/pages
  src/styles` - 157 files, 1107 tests passed. (A mid-session run had 4 T-0164 Orchestra failures,
  `KeyMomentStage.obsidian.test.tsx` / `DevFxPage` Orchestra; they pass now.)
- Skipped: `npm run build` (no asset/Vite change), backend QA (no backend change), e2e, sound by ear.

**For the orchestrator to decide:**
1. Ipswitch's real fact: the hero note (`src/core/hooks/factions/mentak.py:750`) is written at combat
   START with `position` + `victim` only; the later placements (`_place_sleepers`, `mentak.py:830`)
   write no note with the types. So in a real game the hero always shows the claim (chains + empty
   berth); plate sets appear only when a note carries `lost` (now: `/dev/fx ... &units=destroyer,cruiser`).
   For "one plate set per ship really taken" in play, a builder would add a note in `_place_sleepers`
   (`units` = placed types, `victim`) and the frontend would replay `salvage` as a tier-B battle mark
   per placement - a new ticket (backend + a small `keyMoments` hook-note route).
2. The hero portrait scene still plays before the battle mark (unchanged `KeyMomentStage` order).

### Orchestrator decision (user, 2026-12-07)

- Accepted; committed together with T-0164. The Ipswitch plate sets in a real game need the engine to report
  the ships taken: T-0172.
