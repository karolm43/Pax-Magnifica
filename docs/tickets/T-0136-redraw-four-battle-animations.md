---
id: T-0136
title: Redraw four battle animations - Hylarim, Munitions Reserves, Lyra Keen, Ipswitch
status: done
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

- **Facts 2026-12-07 (explore):** recipes `KeyMoments/signatureFx.ts:211` (`abilities:munitions`) and `:246`
  (`units:jolnar_flagship`), both tier B, 1200 ms, `battle: { anchor: "self" }`; glyphs
  `shared/ui/SignatureMarks/SignatureMarks.tsx:925-952` `Munitions()` and `:990-1003` `Hylarim()`, shared clock
  `SignatureMarks.module.css:15-16` (`--beat = --fx-ms / 12`); battle renderer `domains/battle/BattleSignatureFx.tsx`
  (side/mirror `:52-56`). The fact carries no dice faces, hull or trade-good count, so counts are fixed by the
  motif (Hylarim: one die, one three-pronged lance; Munitions: two trade goods, two shells). Shot origin on the hull:
  `onHull`/`HULL_REACH` in `domains/battle/BattleVolley.tsx:462-489`, pattern `tyrantBroadside` `:579-614`.
  Stills: `/dev/fx?fx=signature:units:jolnar_flagship` and `?fx=signature:abilities:munitions`, `&side=right`,
  `&at=<ms>` (fx:sheets does not cover signature marks).
- **Orchestrator design decisions 2026-12-07:** frontend only, no new engine facts. Hylarim: the die burns on the
  flagship's hull first, then the dish discharges one three-pronged lance toward the enemy side (lance starts on
  the own hull). Munitions: two trade-good coins on the Letnev side press into two shells that load and settle,
  no casings. Duration 1200 ms on the shared clock unless the drawing needs more (max 1600 ms); tone rule binding.

## Progress

- 2026-12-07 designer: status in progress. Plan: Hylarim = flagship sprite (`fs`, owner colour) on the left,
  die burns on its hull, a hot conduit runs to the bow dish, one shaft leaves the dish (on the hull) and splits
  into three prongs. Munitions = two trade-good coins press flat into two shells that slide into a breech block
  and settle (breech nudges, one ring). Both 1200 ms. Lore: `cardLore.ts:632` (Hylarim "route auxiliary reactor
  draw ... experimental arrays"), `cardLore.ts:492` (Munitions "double the plasma charge").
  Next: glyphs in `SignatureMarks.tsx`, test file `battleRedraw.test.tsx`, recipes comments/sounds, stills.
- 2026-12-07 designer: done - glyphs, recipes, tests, stills, QA green. See `## Result`.
- 2026-12-07 scribe: the R64 §64.5 rows and both `docs/ANIMATIONS_LORE.md` rows read the new drawings (both left the weak list), `docs/PROGRESS.md` section added, status done.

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

## Result

Scope as narrowed on 2026-12-07: J.N.S. Hylarim and Munitions Reserves only. Lyra Keen and Ipswitch were done in T-0162 and are untouched.

Files:
- `frontend/src/shared/ui/SignatureMarks/SignatureMarks.tsx`: `Hylarim()` and `Munitions()` redrawn. New exports `HYLARIM` and `MUNITIONS` hold the layout. `BATTLE_GLYPH_SCALE.munitions = 1.3`.
- `frontend/src/domains/game-shell/components/KeyMoments/signatureFx.ts`: the comments on both recipes now name their lore source, and the sound cues follow the new beats. Both stay tier B at 1200 ms with anchor `self`.
- `frontend/src/shared/ui/SignatureMarks/battleRedraw.test.tsx` (new): one behaviour test per glyph, each run with and without mirroring, plus one tone-rule test per glyph.

Drawings:
- **Hylarim** (source: `cardLore.ts:632`, "route auxiliary reactor draw straight into the experimental arrays"). The Jol-Nar flagship sprite (`fs`, owner colour, at the fleet angle) fades in. One die sits on its hull, and its edge burns hot. The charge runs along the hull into the bow dish. From the dish's focus, which lies on the hull ellipse (`HULL_REACH`, T-0169), one shaft leaves and splits into a three-tined trident: the hit plus the 2 extra hits. The tines run parallel and stop short of the enemy line. The first version, an arrowhead, read backwards when mirrored, so it was replaced.
- **Munitions Reserves** (source: `cardLore.ts:492`, "double the plasma charge"; card cost 2 TG). Two trade-good coins drop in and press flat. Each becomes a shell that slides heavily into a breech block (`e-io`, no overshoot). The block takes one 5 px recoil, a hot seal line draws along its face, and the charge glows at each shell's base. There are no casings and no dice, because the real dice re-roll on the stage.

Tone rule: no pop, stamp, flash or glitch (a test checks this). Big hardware moves with `e-io`. There is one tone per faction and no particle sprays, and the only bursts are drawn strokes that fade.

Stills: `frontend/test-results/T-0136/{hylarim,munitions}-{left,right}-<ms>.png`. Hylarim is at 200/450/650/850 ms and Munitions at 150/450/700/950 ms. They were taken on `/dev/fx` with Vite on :5391 against an isolated `scripts/e2e_server.py --port 8191`, which supplies the sprites. Both servers have been stopped, and :5173/:8000 were not touched.

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json`: no errors.
- `npx eslint src/shared/ui/SignatureMarks src/domains/game-shell/components/KeyMoments src/domains/battle`: no issues.
- `npx vitest --run src/shared/ui src/domains/game-shell src/domains/battle`: 130 files, 950 tests passed.
- Skipped: the wider QA block above (`src/domains/map`, `src/pages`, `src/styles`), because those folders are outside the narrowed scope and were not touched. Also skipped: `npm run build`, because no imports, assets or Vite config moved.

For the scribe:
- R64 64.5 row, Jol-Nar J.N.S. Hylarim (battle, tier B, 1.2 s, self): "The die burns on the flagship's hull, and the bow dish discharges one lance from the hull that splits into three tines (the hit and its two extra hits)."
- R64 64.5 row, Letnev Munitions Reserves (battle, tier B, 1.2 s, self): "Two trade goods press into two shells that load into the breech and settle; the dice re-roll on the stage."
- `docs/ANIMATIONS_LORE.md`, row `signature:units:jolnar_flagship`: redrawn (T-0136). Flagship sprite, the die burning on its hull, the charge routed to the bow dish, one three-tined lance from the hull. Source: `cardLore.ts` "jolnar_flagship". Verdict: strong.
- `docs/ANIMATIONS_LORE.md`, row `signature:abilities:munitions`: redrawn (T-0136). Two trade-good coins pressed into two shells loaded into a breech; no casings. Source: card cost (2 TG) and `cardLore.ts` "munitions". Verdict: strong.

For the orchestrator to decide:
- Hylarim draws its own flagship sprite over the owner's panel, where the real flagship also stands. The glyph has no layout coordinates for the real ship. Ambush and Raid do the same.
- The sound cues were retimed, and Munitions' `diceThrow` became `armorHit` for the breech clunk.
