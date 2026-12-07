---
id: T-0135
title: Redraw Watcher, Conservator Procyon and Sever
status: done
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

Two Empyrean animations and the Crimson Sever note get the drawings decided in T-0043. The Watcher plays
both on the map and in the battle window.

## Context

- **2026-12-07 (user: units and heroes only for now; flagships and mechs excluded):** Conservator Procyon moved to
  T-0161. The Watcher (mech) is excluded; Sever stays here, frozen.
- **2026-12-07, later (user): unfrozen.** Scope now = Watcher (map + battle) and Sever (Procyon is done in T-0161).
  The Watcher is an explicit exception to the mech/flagship scope rule (`docs/ANIMATIONS.md`). Tone rule binding.

- Motifs (`docs/ANIMATIONS_PLAN.md`, `🔁 REDRAW (T-0043) — planned:`; `docs/ANIMATIONS_LORE.md`):
  - **Empyrean — Watcher** (mech, map + battle): the black wing closing over the played card until it turns to
    dust (no eye — the eye is the Obsidian's emblem, the Empyrean are faceless).
  - **Empyrean — Conservator Procyon** (hero): a leathery wing folding over the frontier token, no eye (the mist
    and the frontier token stay).
  - **Crimson — Sever** (promissory note): a crimson shear line cutting the wormhole mouth (no straight blade — that
    belongs to the Obsidian).
- Facts and `file:line`: `T-0132` `## Result`, table "Redraw". Battle surface: `domains/battle/BattleSignatureFx.tsx`,
  `BattleFxRecipe` (`docs/ANIMATIONS.md` §3 step 3). Drawing rules as in T-0133 Context.

## Steps

1. Redraw the three recipes and glyphs (Watcher: map and battle recipe from one glyph); remove what only the old ones used.
2. One test per animation; Watcher one for each surface.
3. Stills into `frontend/test-results/T-0135/` (Watcher on the map and in the battle window).
4. `## Result`: R64 row texts and `docs/ANIMATIONS_LORE.md` entries for the scribe.

## Done when

- The three play the planned motif at `/dev/fx`; stills saved; QA green.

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

Opus designer, 2026-12-07. Scope: Watcher (map + battle, one glyph) and Sever. Procyon (T-0161) untouched.

**What each draws now**:

- **Watcher** (`watcher`, tier B, 1.2 s; map over the mech's planet, battle over the Empyrean's own panel; `/dev/fx?fx=signature:units:empyrean_mech` and `...:battle`):
  a face-up action card (art window and two text lines) stands above the middle of the planet. The Watcher (the
  real `mf` sprite in the owner's colour) stands left of the middle. Its black leathery wing rises up-left from
  the mech's shoulder, with the same anatomy as Procyon's wing: arm, wrist, four finger bones and a scalloped
  membrane. From beat 1 to 5.2 the wing turns slowly clockwise about the shoulder (48°, ease in-out) and closes
  over the card. Under it the card crumbles into 12 flakes (3x4) that drift away from the wing and fade. Then the
  wing and the spent mech dissolve (beats 7.5-11). The unit count in the middle stays free. There is no eye,
  halo, ring, pop or hot light. In the battle window it is drawn at 1.5x and mirrored on the right, so the wing
  always closes towards the middle of the field. Sounds: `retreat` low (wing), a muffled `armorHit` 0.6 (close),
  `mechPowerDown` (mech spent).
- **Sever** (`sever`, tier A, 2.8 s, unchanged dim/ms): the wormhole mouth fades in at the middle of the system:
  a dark throat with two inner rings that turn slowly, in the wormhole's own blue. From 32 % to 54 % a crimson
  shear arc is drawn across it. The arc is part of a wide circle through the mouth. It is a thin core with a
  soft glow in the faction tone and no white. The mouth comes apart along the cut. Its two lips are clipped to
  each side of the arc, drift apart along the normal (26 px) and lose their light into dark crimson. At 57 % the
  sever token settles (scale 1.12 to 1, no overshoot). There is no blade and no flash. Sounds: a lower hum, a long
  low `laser` 0.45 for the shear, and `mechPowerDown` as the wormhole dies (the `impact` hit was dropped).

**Tone rule**: one idea per effect, slow ease in-out, no pop, stamp, flash or overshoot (tests assert it for
Watcher). The Watcher makes no light: the membrane is `.shadeTight` black with the tone edge and bones at
0.55. The Sever light is the faction tone only, dimmer than the token, and the mouth's blue is the wormhole's own
colour, as before. Neither loops.

**Files** (`frontend/src/`):
- `shared/ui/SignatureMarks/SignatureMarks.tsx`: `Watcher` redrawn (+ exports `WATCHER_WING`, `WATCHER_FLAKES`;
  `watcherMembrane`, `watcherBones`), `BATTLE_GLYPH_SCALE.watcher = 1.5`. The old eye and shards are removed.
- `domains/game-shell/components/KeyMoments/signatureFx.ts`: `WATCHER_SOUNDS`, comment of `units:empyrean_mech`
  (tier, ms, mark and tone are unchanged on both surfaces).
- `domains/game-shell/components/KeyMoments/heroBoardFx.ts`: `FxMark` comments `sever`/`watcher`, the
  `CRIMSON_BOARD_FX` doc comment and the `sever` sounds.
- `domains/map/components/layers/CrimsonFxMarks.tsx`: `SeverMark` redrawn (+ exports `SEVER_SHEAR`,
  `SEVER_MOUTH`). `CrimsonFx.module.css`: `.half/.swirl/.blade` removed; `.lip/.mouth/.mouthRing/.mouthRim/
  .mouthTurn/.shear/.shearGlow/.severToken` added. `.tokenDrop` stays because the breaches use it.
- `pages/DevFxPage.catalog.ts`: `signatureBattleEntries()`, which adds the battle version of a map signature that
  has a `battle` recipe (today only `signature:units:empyrean_mech:battle`). `DevFxPage.test.tsx` counts it.
- Tests: new `shared/ui/SignatureMarks/watcher.test.tsx` (5: map and battle shape, shoulder pivot, dust after the
  close, all gone by beat 12, no eye or light, same glyph on both surfaces). `BattleSignatureFx.test.tsx` gets a
  Watcher test on both sides: own panel, mirrored on the right, wing + mech. `CrimsonFxMarks.test.tsx` gets a
  Sever test: an arc and no `<line>`, the circle through the mouth, the ends outside it, two lips with their own
  clip paths drifting in opposite directions, and no hot gradient.

**Stills**: `frontend/test-results/T-0135/`. The files are `watcher-map-{100..1100}`, `watcher-map-board-500`,
`watcher-battle-left-{100..900}`, `watcher-battle-right-{100..900}` and `sever-{400..2400}` (.png, 1000x620
crop of the stage). There were 0 console or page errors. Servers :5379/:8179 were stopped.

**QA** (in `frontend/`): `npx vitest --run src/domains/game-shell src/shared/ui/SignatureMarks src/domains/map
src/domains/battle src/pages src/styles` passed 155 of 155 files and 1124 of 1124 tests. `npx tsc --noEmit -p
tsconfig.app.json` and `npx eslint <ticket folders>` each report 1 error, both in **another worker's file**:
`domains/battle/BattleVolley.tsx:15`, `'tyrantFx' is declared but never used`. That file was being edited
during this run and is not mine; I did not fix it. My files have no errors.
**Skipped**: `npm run build` (no new module or asset; tsc covers the imports); a real replay in a game; sounds by
ear; backend QA (frontend only).

**For the orchestrator to decide**:
1. "A crimson shear line **from a ship**": the arc comes in from the system rim, and no ship is drawn. The real
   Crimson ships already stand in the system, and the layer has no position for them. Drawing a duplicate sprite
   would misplace it.
2. The Sever mouth is drawn at the system centre, where the token goes, the same as the old version. It is not
   drawn over the printed wormhole art, because the frontend has no position for that.
3. At its open pose (about 0-300 ms) the Watcher wing reaches into the neighbouring system up-left of the planet.
4. The Watcher always draws the `mf` sprite: the ability's cost is that mech. The note has no unit field.

**R64 §64.5 row** (last cell, for the scribe):
- `units:empyrean_mech` (Empyrean, B; map and battle): the Watcher's black leathery wing closes slowly over the
  played card and the card crumbles to dust; the wing and the spent mech dissolve (`watcher`).

**R64 §64.4 / Crimson moments row** (`moment:sever`): a crimson shear arc cuts the wormhole mouth of the system,
its two lips drift apart and go dark, and the sever token settles (`sever`).

**`docs/ANIMATIONS_LORE.md` entries** ("what the SVG draws" / "fits?" / "idea" cells):
- `signature:units:empyrean_mech`: The real Watcher sprite with a black leathery wing (arm, four finger bones,
  scalloped membrane) that closes slowly over a face-up action card; the card crumbles into 12 flakes; wing and
  mech dissolve. On the map and in the battle window (T-0135). | yes | Done in T-0135. [Sources:
  `units/pok.json:232` card text; `cardLore.ts:676` "dismantle rival contingencies"; `factionLore.ts:695` the
  great leathery wings, no sensory organs; `factionLore.ts:715` black-winged ships.]
- `moment:sever`: A wormhole mouth (dark throat, two slow rings) cut by a crimson shear arc; the two lips drift
  apart and go dark; the sever token settles (T-0135). | yes | Done in T-0135. [Sources:
  `promissory_notes/thunders_edge.json:41` card text; `cardLore.ts:213` "A crimson arc sheared the jump-lane";
  `cardLore.ts:578` severed token "cuts straight across the hyperlane".]

## Progress

- Opus designer, 2026-12-07: in-progress. Plan: `Watcher` glyph (`shared/ui/SignatureMarks/SignatureMarks.tsx:657`,
  one glyph for map + battle, recipe `signatureFx.ts:519-546`) = the played card; the mech's black leathery wing
  (Procyon anatomy, `layers/EmpyreanFxMarks.tsx:101`) closes over it around its shoulder (`breakOff` + a
  symmetric invisible box so the pivot is the shoulder), the card crumbles into flakes of dust, the wing dissolves;
  no eye, no halo/ring. Sever (`layers/CrimsonFxMarks.tsx:211` + `CrimsonFx.module.css:241`, recipe
  `heroBoardFx.ts:230`) = a crimson shear arc (cardLore `sever`: "A crimson arc sheared the jump-lane") cuts the
  wormhole mouth; its two lips drift apart and go dark; the token settles. Tests: new
  `SignatureMarks/watcherSever.test.tsx`-style files. Next: code.
- Code + tests done, tsc clean, targeted vitest 93/93: `Watcher` + `WATCHER_WING`/`WATCHER_FLAKES`
  (`SignatureMarks.tsx`), `WATCHER_SOUNDS` (`signatureFx.ts`), `SeverMark` + `SEVER_SHEAR`/`SEVER_MOUTH`
  (`CrimsonFxMarks.tsx`), Sever CSS (`CrimsonFx.module.css`, old `.half/.swirl/.blade` removed), sever sounds and
  `FxMark` comments (`heroBoardFx.ts`). Tests: new `SignatureMarks/watcher.test.tsx`, extended
  `CrimsonFxMarks.test.tsx`, `BattleSignatureFx.test.tsx`. Next: stills on :5379 (/dev/fx + battle), tune, full QA.
- Stills shot and tuned (0 console errors): wing first too big and over the card from the start -> shoulder at the
  mech left of the middle, card above, sweep 48, membrane `.shadeTight` black + dim edge; battle scale 1.5
  (`BATTLE_GLYPH_SCALE.watcher`); new /dev/fx entry `signature:units:empyrean_mech:battle`
  (`DevFxPage.catalog.ts` `signatureBattleEntries`). Sever lips drift 26. Next: full QA, Result.
