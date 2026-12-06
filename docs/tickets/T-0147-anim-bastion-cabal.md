---
id: T-0147
title: Animations - Galvanize, Proxima Targeting VI, Vortex, Al'raith Ix Ianovar
status: done
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

These faction components get an animation that plays where and when the effect happens: Galvanize (Bastion ability: galvanized units look different in battle, own effect from the lore), Proxima Targeting VI (`proxima`: Harrow-style bombardment shots at your own ground forces; galvanized units cancel hits), Vortex (`vtx`, P1: start from the `Now` idea in the plan), Al'raith Ix Ianovar (`cabalbt`: its own Fracture entry, not the generic one).

## Context

- The user's "how" per item: `docs/ANIMATIONS_PLAN.md` "Next block - `new`" table and each item's line in the
  faction sections. P1 = the designer proposes the look under the drawing rules at the top of the plan.
- Engine facts: `docs/tickets/T-0132-engine-facts-for-the-next-animations.md` "New" table. Depends on T-0139 (Galvanize, Proxima notes), T-0140 (Al'raith check):
  start only when that ticket is `review` or `done`; use the note fields it added.
- Where signature animations live: `frontend/src/domains/game-shell/components/KeyMoments/signatureFx.ts`
  (`SIGNATURE_FX`) + `SignatureMarks.tsx`, battle variants through `BattleSignatureFx.tsx`; every new entry needs a
  row in `docs/rules/R64.md` 64.5 (guard `tests/test_signature_fx_guard.py`) - put the row text in `## Result`,
  the scribe pastes it. Watch everything at `/dev/fx`.
- Card texts from `assets/`, colours from `assets/factions/<faction>.png`, real unit sprites in the player colour;
  strength follows the card's effect. Dice are physical d10s (`useDiceStage`); never invent dice animations.

## Steps

1. One recipe per item in the existing fx grammar; reuse `PromissoryNote`, unit sprites and map layers.
2. Tests (vitest): each recipe fires on its note/fact and not otherwise; reduced motion handled.
3. Stills into `frontend/test-results/T-0147/`, one or two per item.

## Done when

- Each item plays on the right place on the stills; QA green; `## Result` holds the R64 64.5 /
  `ANIMATIONS_LORE.md` row text per item.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui src/domains/battle src/domains/map src/domains/game-shell
npx vitest --run src/shared/ui src/domains/battle src/domains/map src/domains/game-shell src/styles
npm run build
```

## Out of scope

- `src/` (backend: missing facts go back to the builder ticket named above), sprite sheets, other items.

## Progress

- Findings:
  - Proxima rolls are logged as two BOMBARDMENT entries (`src/core/combat_bombardment.py:186-228`), labels
    "Proxima Targeting VI" / "Proxima Targeting VI (own forces)"; `target` and `cancelled` are in the core log
    but NOT in `BattleLogView` (`src/api/routers/battle.py:197-216`) -> builder follow-up. Frontend derives
    own/foe from the label, cancelled = natural hits (dice >= hitsOn) - logged hits.
  - The battle window aims every BOMBARDMENT lance at the enemy (`BattleVolley.tsx:548-584`), so the own-forces
    roll would hit the wrong side. Plan: BattleOverlay renders a new `ProximaVolley` instead of `VolleyLayer`
    for Proxima volleys -> no edit in `BattleVolley.tsx`.
  - Map signature glyphs need their name in `FxMark` (`heroBoardFx.ts:30-90`, locked by T-0133). Vortex uses a
    typed helper in `signatureFx.ts` instead; fold into `FxMark` after T-0133.
  - Al'raith: same activity entry holds `breakthrough_unlocked` (cabalbt) + `fracture_entered`
    (`src/core/expeditions.py:158-169`) -> `fracture` moment gets `via: "cabalbt"`.
- Plan: Galvanize = white iron standard behind galvanized units + rally flare when their side fires
  (BattleFleet: `data-galvanized` + one span, minimal); Proxima = ProximaVolley (targeting lines from orbit,
  lances, galvanized wards catch cancelled hits); Vortex = SIGNATURE_FX tier A map glyph `vortex`;
  Al'raith = FractureScene variant (transponder static, violet tear, no die).
- Done: Vortex (glyph `Vortex` in `SignatureMarks.tsx`, `technologies:vtx` in `signatureFx.ts`,
  `signatureMapUnits` in `keyMoments.ts` passes `lost` to the map mark); Al'raith (`fracture.via`,
  `AlraithFractureScene` in `KeyMomentStage.tsx`, CSS block `data-via="cabalbt"`). Galvanize
  (`galvanizeFx.ts/.module.css`, `GalvanizeRally.tsx`, BattleFleet: `data-galvanized` + standard span).
  Proxima (`proximaOf`/`PROXIMA_LABEL` in `useBattleFx.ts`, `ProximaVolley.tsx/.module.css`, BattleOverlay
  switch). Dev catalog row for vtx. Tests `galvanizeProxima.test.tsx` (10) + `cabalFx.test.tsx` (9) green;
  tsc clean.
- Done too: dev harness `/dev/scene-fx`, stills, full QA, Result. Nothing left for this ticket.

## Result

All paths are under `frontend/src/` unless noted. Stills are in `frontend/test-results/T-0147/` (dev pages on
:8147/:5347, servers stopped afterwards, no console errors).

### Galvanize (Bastion ability), battle window
- Look: a galvanized unit carries the **white iron standard**: an iron pole at its rear with a gold finial and a
  swallowtail pennant (iron white with a gold edge) that sways slowly (5.6 s). Its size follows the ship slot.
  Battle effect: when the unit's side fires and its type is among the shooters, the standard **flares**
  (brightness + scale, 0.7 s) on that side's first shot, standing for the extra die. The GalvanizedIcon token
  stays. Sources: `cardLore.ts` "galvanize" ("the Bastion commander raised the white iron standard"), emblem
  colours `assets/factions/bastion.png`. No electricity motif.
- Trigger: `ship.galvanized` from the battle view (no note needed); the flare runs on every new volley (`rallyOf`).
  A Proxima roll does not flare it, because it is the tech's roll and not the unit's.
- Files: new `domains/battle/galvanizeFx.ts`, `galvanizeFx.module.css`, `GalvanizeRally.tsx`;
  `BattleOverlay.tsx` mounts `<GalvanizeRally>`. **Minimal hook in `BattleFleet.tsx` (U1 file):** one
  attribute `data-galvanized` and one `<span data-galv-standard>` beside the existing GalvanizedIcon, plus a CSS
  module import. U1 blocks are untouched.
- Stills: `galvanize-1-standard.png`, `galvanize-2-flare.png`.

### Proxima Targeting VI (`proxima`), battle window
- Look: Harrow family in Bastion gold. Each die gets a dashed **targeting line from orbit**, locking 650 ms
  before its lance while the dice land, and two **crossed crescents** from the emblem close round the target
  ground force. Then a white-gold lance falls (460 ms). A hit gives a flash and a jolt of the unit, a miss gives
  dust beside it. On the **roll against the Bastion's own ground forces** the lines land on the Bastion's side,
  and each cancelled hit ends on a galvanized unit's **gold-rimmed iron ward** (a dome with splinters). The
  unit's standard flares at the same moment. The own-forces roll is queued after the first one.
- Trigger: the two combat-log BOMBARDMENT entries the engine writes in `combat_bombardment.fixed_roll`
  (`proximaOf` in `useBattleFx.ts`, read by label). `cancelled` = dice that hit − hits kept. Wards are drawn
  only where a galvanized unit is present.
- Why its own layer: `VolleyLayer` aims every BOMBARDMENT lance at the enemy (`BattleVolley.tsx:548-584`), so
  the own-forces roll would land on the wrong side. `BattleOverlay` draws `ProximaVolley` **instead of**
  `VolleyLayer` for these volleys, so `BattleVolley.tsx` is not edited.
- Files: new `domains/battle/ProximaVolley.tsx`, `ProximaVolley.module.css`; `useBattleFx.ts` (`ProximaRoll`,
  `PROXIMA_LABEL`, `proximaOf`, `Volley.proxima`, own-roll queue key); `BattleOverlay.tsx` (switch).
- Stills: `proxima-1-lock-foe.png` (lock on the opponent), `proxima-2-own-ward.png` (own forces, ward over the
  galvanized infantry).

### Vortex (`vtx`), map, tier A, 2.8 s
- Look: this develops the `Now` idea. A red maw with the emblem's white eye ring opens beside the chosen unit,
  with swirl arms turning. Three jagged gravity-shear lines snap out to the unit, and a **ghost** of the unit, in
  the victim's colour, is reeled into the maw, which then implodes. It is a ghost because the card captures a
  unit of that type from the victim's reinforcements, so the piece on the board stays. Source: `cardLore.ts`
  "vtx". Colour 200 30 70, the same as Devour.
- Trigger: note `technologies:vtx` (`capture.note_capture`: position = the chosen unit's system, `victim`,
  `lost`). The map mark has no field for `lost`, so `signatureMapUnits` (`keyMoments.ts`, used by
  `KeyMomentStage`) passes the taken type as `units` when a note places nothing. The glyph draws it in the
  rival's colour, and an old entry gets a ship silhouette.
- Files: `shared/ui/SignatureMarks/SignatureMarks.tsx` (`Vortex`, `VORTEX_*`, GLYPHS);
  `KeyMoments/signatureFx.ts` (entry + `glyphMark` helper); `keyMoments.ts` (`signatureMapUnits`);
  `KeyMomentStage.tsx` (uses it); `pages/DevFxPage.catalog.ts` (placement for `/dev/fx`).
- Stills: `vortex-1-shear.png`, `vortex-2-reeled.png`.

### Al'raith Ix Ianovar (`cabalbt`), its own Fracture scene
- Look: no die and no dice wait. For about 1.5 s, **transponder static** bands roll over the screen around the
  Cabal's white eye ring on red (`assets/factions/cabal.png`). Then a **violet tear splits the sky top to
  bottom through the eye**, where the generic scene cracks across the screen. Shake at 1.5 s, then the title
  "The Fracture", eyebrow "Al'raith Ix Ianovar" and "enters play without a roll". Source: `cardLore.ts`
  "cabalbt" ("Long before the violet tear split the sky above Acheron ... a low, grinding static ... Al'Raith
  Ix Ianovar").
- Trigger: `breakthrough_unlocked` = `cabalbt` and `fracture_entered` in one entry
  (`src/core/expeditions.py:158-169`) set `fracture.via`. The breakthrough scene still plays first.
- Files: `keyMoments.ts` (`ALRAITH`, `via`); `KeyMomentStage.tsx` (`AlraithFractureScene`, exported
  `FractureScene`, `data-via`, no dice grace); `KeyMomentStage.module.css` (block `data-via="cabalbt"`).
- Stills: `alraith-1-static.png`, `alraith-2-tear.png`.

### Dev harness
- New `pages/DevSceneFxPage.tsx` + route `/dev/scene-fx` in `main.tsx` (dev only), with
  `?show=galvanize|proxima|alraith`, `&roll=own` and `&at=<ms>`. `/dev/fx` cannot show battle rolls or scenes.

### Tests and QA (frontend/)
- New `domains/battle/galvanizeProxima.test.tsx` (10) and `KeyMoments/cabalFx.test.tsx` (9). They cover:
  each item fires on its fact/note and not otherwise; the own roll lands on own forces; wards appear only with
  galvanized units present; the queue order; reduced motion in CSS (the Proxima layer is hidden, the pennant
  stops swaying, the stage rule in KeyMomentStage applies).
- `npx tsc --noEmit -p tsconfig.app.json`: clean.
- `npx eslint src/shared/ui src/domains/battle src/domains/map src/domains/game-shell` + the changed pages and
  `main.tsx`: clean.
- `npx vitest --run src/shared/ui src/domains/battle src/domains/map src/domains/game-shell src/styles src/pages`:
  **943 passed, 1 failed**. The failure is `domains/battle/cruiserTitanFx.test.tsx`, "Saturn Engine II and the
  Corsair fire every second shot off the hull" (expected 2 relay shots, got 4). That file is T-0144's
  (untracked) and the test drives `VolleyLayer` on plain divs, which I did not change. Reported, not fixed.
- `npm run build`: green.
- Backend guard `uv run pytest -q tests/test_signature_fx_guard.py`: **fails as expected** on
  `technologies:vtx` until the scribe pastes the 64.5 row below.

### R64 drafts (scribe pastes)
- 64.5 row:
  `| \`technologies:vtx\` | The Vuil'raith Cabal | A | a red maw with the eye ring opens beside the chosen unit, three gravity-shear lines snap out and a ghost of that unit (victim's colour, the captured type from \`lost\`) is reeled in - the board piece stays (\`vortex\`) |`
- 64.2, add a bullet: "The Fracture brought in by Al'raith Ix Ianovar (`breakthrough_unlocked` `cabalbt` in the
  same entry) has its own scene: no die, transponder static, a violet tear through the Cabal eye."
- Galvanize and Proxima are battle-window looks driven by the battle view and its log, not `SIGNATURE_FX`
  entries, so they need no 64.5 row. If a list is wanted, a 64.4-style note could read: "Galvanized units carry
  the white iron standard; Proxima Targeting VI draws its two BOMBARDMENT rolls with gold targeting lines,
  wards on galvanized units for cancelled hits."

### ANIMATIONS_LORE row drafts
- Last Bastion:
  - `| \`battle:galvanize\` | Galvanize - galvanized units roll 1 additional die (\`abilities/te_abilities.json:11\`). | A white iron pole with a gold finial and a swallowtail pennant behind the unit, swaying slowly; it flares as the unit's side opens fire. | yes | "the Bastion commander raised the white iron standard" (\`cardLore.ts\` galvanize); emblem iron and gold (\`assets/factions/bastion.png\`). | Done in T-0147. |`
  - `| \`battle:proxima\` | Proxima Targeting VI - BOMBARDMENT 8 (x3) at the opponent, an identical roll at your own forces; galvanized units cancel hits (\`technologies/te_techs.json:3\`). | Dashed gold targeting lines from orbit, two crossed crescents closing on each ground force, white-gold lances; on the own roll, gold-rimmed iron wards over galvanized units take the cancelled hits. | yes | Harrow family (user), crescents of the emblem (\`assets/factions/bastion.png\`), the card text. | Done in T-0147. |`
- Vuil'raith Cabal:
  - `| \`signature:technologies:vtx\` | Vortex - capture 1 unit of a rival's unit type from their reinforcements, choosing a unit next to your space dock (\`technologies\`, pok). | A red maw with the white eye ring, swirl arms, three jagged shear lines, a ghost of the chosen unit reeled in, the maw implodes. | yes | "a localized gravity shear snapped outward from Acheron's rift ... reeling the helpless vessel straight into the Cabal's maw" (\`cardLore.ts\` vtx); eye ring from \`assets/factions/cabal.png\`. | Done in T-0147. |`
  - `| \`moment:fracture:cabalbt\` | Al'raith Ix Ianovar - The Fracture enters play without a roll (\`breakthroughs/te_breakthroughs.json:70\`). | Transponder static bands round the Cabal eye ring, then a violet tear splitting the screen top to bottom through the eye; title "The Fracture", "enters play without a roll". | yes | "Long before the violet tear split the sky above Acheron ... a low, grinding static ... call it Al'Raith Ix Ianovar" (\`cardLore.ts\` cabalbt). | Done in T-0147. |`

### Builder follow-up (backend, out of scope here)
- `BattleLogView` (`src/api/routers/battle.py:197-216`) should pass the log's `target` (as a player key) and
  `cancelled`, which `combat_bombardment.fixed_roll` already writes. The frontend would then stop reading the
  label, and `cancelled` would stay correct under hit multipliers (X-89): today
  `cancelled = dice that hit − kept`, which reads 0 when a multiplier doubles the hits.

### For the orchestrator
1. After T-0133 lands, add `"vortex"` to the `FxMark` union in `heroBoardFx.ts` and drop `glyphMark` from
   `signatureFx.ts`. Optionally thread `lost` into the map `Mark` (as `rival.units`) and drop
   `signatureMapUnits`.
2. `cruiserTitanFx.test.tsx` failure belongs to T-0144.
3. Possible design calls: the galvanized standard also shows on ships in space combat, since the card applies to
   all units. Say if it should be limited to ground forces.
