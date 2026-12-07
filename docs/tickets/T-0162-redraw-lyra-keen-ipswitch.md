---
id: T-0162
title: Redraw Lyra Keen and Ipswitch, with a battle-window version for each
status: open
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
