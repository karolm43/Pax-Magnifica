---
id: T-0136
title: Redraw four battle animations - Hylarim, Munitions Reserves, Lyra Keen, Ipswitch
status: open
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

Four animations that fire during combat get the drawings decided in T-0043, and the two heroes that today
play only on the map (hidden by the battle window) get a battle-window version.

## Context

- **2026-12-07 (user: units and heroes only for now; flagships and mechs excluded):** Lyra Keen and Ipswitch moved
  to T-0162. J.N.S. Hylarim (flagship) is excluded; Munitions Reserves stays here, frozen.
- **2026-12-07, later (user): unfrozen.** Scope now = J.N.S. Hylarim and Munitions Reserves (Lyra Keen and Ipswitch
  are done in T-0162). Hylarim is an explicit exception to the mech/flagship scope rule (`docs/ANIMATIONS.md`).
  Tone rule binding. Shots start on their own hull (T-0169).

- Motifs (`docs/ANIMATIONS_PLAN.md`, `🔁 REDRAW (T-0043) — planned:`; `docs/ANIMATIONS_LORE.md`):
  - **Jol-Nar — J.N.S. Hylarim** (flagship, battle): the dish firing a three-pronged lance, the die burning on the hull.
  - **Letnev — Munitions Reserves** (battle): two spent trade goods turning into two shells (no generic casings).
  - **Bastion — Lyra Keen** (hero): the two Seraph silhouettes or the Bastion crest instead of the bird; needs a
    battle version (it fires when a galvanized unit dies in combat).
  - **Mentak — Ipswitch, Loose Cannon** (hero): a wreck's plates pulled across on chains, re-welded in Mentak
    orange (no hooks); needs a battle version (it fires at combat start).
- "Every effect must be visible — a battle window hides the map" (`docs/archive/handoff/ANIMATIONS_PAUSED.md` § Decyzje).
- Facts and `file:line`: `T-0132` `## Result`, table "Redraw". Battle surface: `BattleFxRecipe`,
  `BATTLE_MARKS`, `domains/battle/BattleSignatureFx.tsx`; ships keep the fleet angle (T-0057/T-0063 step 6).

## Steps

1. Redraw the four; add the battle recipe for Lyra Keen and Ipswitch (one glyph, two surfaces).
2. Tests per animation and per surface; counts follow the fact (Ipswitch: one plate set per ship really taken).
3. Stills into `frontend/test-results/T-0136/` in the battle window, both sides.
4. `## Result`: R64 row texts and `docs/ANIMATIONS_LORE.md` entries for the scribe.

## Done when

- The four play in the battle window at `/dev/fx`; stills saved; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/KeyMoments src/shared/ui/SignatureMarks src/domains/map/components/layers src/domains/battle src/pages
npx vitest --run src/domains/game-shell src/shared/ui src/domains/map src/domains/battle src/pages src/styles
```

## Out of scope

- `src/`, `docs/rules/`, `docs/ANIMATIONS_LORE.md`, other animations.
