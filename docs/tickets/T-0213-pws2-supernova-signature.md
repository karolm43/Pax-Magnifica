---
id: T-0213
title: Prototype War Sun II supernova - map signature and the temporary supernova look
status: done
owner: designer
scope: frontend
created: 2026-12-08
---

## Goal

When a PAX Prototype War Sun II takes a hit and its owner turns a flagship system into a supernova, every player
sees it happen on the map: a short, heavy signature on that system (the war sun's core vents and the system
ignites), and for as long as the effect lasts the system reads as a supernova, not as a generic anomaly. It must be
clearly different from the Muaat hero Nova Seed, which destroys the system for good.

## Context

- Unit animation (user decision: animations for units and heroes only - the war sun is a unit). Tone rule:
  `docs/ANIMATIONS.md:22-35` (weight over speed, restraint, one idea, single faction tone, quiet loops).
  Recipe: `docs/ANIMATIONS.md` "## 3. Adding a signature" (`:115-147`).
- Engine (T-0205, committed): `src/core/hooks/factions/muaat.py:448-472` adds `map_anomalies.SUPERNOVA_EFFECT`
  (`units:muaat_warsun2:supernova`) with `data.position`; the note has no `position=` argument, but the Activity
  feed already has a dedicated public fact `type="supernova"`, `player_id`, `position` (`src/core/activity.py:1018-1029`,
  `:605`; rendered at `ActivityPanel/describeActivity.tsx:1465-1475`). Use that fact as the trigger - no backend
  change.
- Map today: the system only gets `hasAnomaly` (`src/api/web_tiles.py:326` -> `buildGameContext.ts:256` ->
  `MapTile.tsx:338-342` `AnomalyOverlay`, a generic static image). The active effect is also listed in
  `activeEffects` (`src/api/web_game.py:547`, `component_text.py:154-193`, text "system <position>").
- Existing machinery: KeyMoments `signatureMoments` (`KeyMoments/keyMoments.ts:534-587`) ->
  `KeyMomentStage.tsx:850-881` -> `useHeroFx` (`heroBoardFx.ts:1308`) -> `HeroBoardFxLayer.tsx:257-530`
  (`NovaMark` at `:105`, `TileMarks`), glyph table `layers/HeroFxMarks.tsx`; Muaat Star Forge signature
  `signatureFx.ts:73-88`; hero Nova Seed `heroBoardFx.ts:866-883` (do not reuse its look as-is).
  Tests to model on: `layers/heroFxStage.test.tsx`, `layers/signatureMarks.test.tsx`,
  `KeyMoments/heroBoardFx.test.ts`.

## Steps

1. Trigger: a `supernova` fact starts a signature on its `position` (map recipe in the signature table, faction tone
   of the owner).
2. Glyph: one new map glyph for the war-sun supernova (core vent + slow ignition, heat and smoke, no particle spray),
   in the `DRAW` table of `layers/HeroFxMarks.tsx`.
3. Lasting look: while the system is a temporary supernova (derive it from `activeEffects` - the effect key and its
   system), the tile shows a quiet supernova treatment instead of the generic anomaly image; it disappears when the
   effect ends. No blinking or pulsing.
4. Tests: `+frontend/src/domains/map/components/layers/pws2Supernova.test.tsx` - the fact starts the run on the
   right system; the lasting look appears only while the effect is active; official and hero Nova Seed untouched.
5. `docs/ANIMATIONS_LORE.md` Muaat section: one row for the PWS II supernova signature.
6. Stills to `frontend/test-results/T-0213/` (servers on free ports only, never :5173/:8000).

## Done when

- A PWS II supernova plays its signature on the right system and the system reads as a supernova until the action
  ends.
- Tests: `pws2Supernova.test.tsx` passes; the existing hero FX tests stay green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/map src/domains/game-shell/components/KeyMoments
npx vitest --run src/domains/map src/domains/game-shell/components/KeyMoments
```

## Progress

- Plan: `supernova` fact -> `signature` moment (ability `units:muaat_warsun2:supernova`), recipe in a separate
  `FACT_SIGNATURE_FX` (signatureFx.ts, NOT `SIGNATURE_FX`: the R64 guard would need a docs row); `afterBattle`
  flag parks the moment until the battle window closes (the BattleOverlay covers the map). Glyph `warsunnova`
  in its own `Pws2SupernovaMarks.tsx` + DRAW entry; lasting look `Pws2SupernovaOverlay` in `MapTile.tsx`
  replacing `AnomalyOverlay` while `activeEffects` has the key; hidden while the moment waits (`heldNovas`).
- Done (code): signatureFx.ts (PWS2_SUPERNOVA, FACT_SIGNATURE_FX, afterBattle), keyMoments.ts supernovaMoments,
  heroBoardFx.ts (FxMark warsunnova, heldSupernovas store, heldSupernovasFor), KeyMomentStage.tsx (parked queue),
  layers/Pws2SupernovaMarks.tsx + Pws2Supernova.module.css, HeroFxMarks.tsx DRAW, map/useTemporarySupernovas.ts,
  MapTile.tsx overlay switch, layers/pws2Supernova.test.tsx. Next: QA run, stills, ANIMATIONS_LORE row.
- Done: QA green, stills taken. Visual fixes found on stills: CSS `filter: blur()` on the smoke ellipses did not
  paint in Chromium -> SVG `feGaussianBlur`; overlay collapsed to 0x0 with `width:100%` -> sized by attributes.
  ANIMATIONS_LORE edit was denied by permissions (row text is in ## Result).

## Result

Revised after the user's stills review (round 2). Status: review.

**What it looks like** (tone rule `docs/ANIMATIONS.md:22-35`): Tier A, 2.8 s, board dim 0.12 (lighter than the usual
0.22; see below), one Muaat ember tone `255 150 60`, a 2 px quake at the ignition, no flash, no `revealAt`,
ease-in-out curves only. The whole drawing lives IN THE TILE at the anomaly-overlay level, under the planet circles
and unit stacks, so units are never tinted. On the 2.8 s clock:
- 0-30 %: a small white-hot core (r 17 = ~10 % of the hex width, radial falloff white -> ember -> dark) flares
  inside the war sun's tilted containment ring.
- 30-85 %: the ring is four separate arcs. They hold, then drift apart along their own directions and fade.
  Two opposite tapered plumes (length 66 px, at most 40 % of the hex radius) vent from the core. They are dense at
  the core and fade toward the tip, with soft edges from a static `feTurbulence`/`feDisplacementMap` filter
  (computed once, not animated). Ash banks roll out along the plumes and are gone by the end.
- 40-78 %: the glow rises into the lasting look; the core banks down to it.

**Lasting look** (static, no pulse), the same drawing the signature ends on:
- A dim radial ember glow from the centre. It is screen-blended, so it only adds light and planets keep their hues.
- The small banked core.
- A faint blurred warm glow along the INNER hex edge (no frame line).
- The tile art darkened toward the edges.
- The orange frame is gone. The game marks anomalies with red corner brackets (`assets/emojis/tiles/Anomaly.png`),
  not an orange frame. Those brackets now stay on the tile, since the system is an anomaly for the action (this is
  a change from round 1, which replaced them).
- Light sources (core, arcs, plumes) use normal blend: screened onto the blue art, orange turned pink.

**Different from Nova Seed** (`compare-novaseed-3400ms.png`): no star swelling or implosion, no white flash or
diffraction spikes, no gas shell, ejecta or nebula, no tile swap. 2.8 s against 9 s. Motif: card
`assets/data/units/black_spectrum.json:193` + `cardLore.ts` pws2 "containment core burning brighter and faster".

**How it is wired**
- Trigger: `keyMoments.ts` `supernovaMoments`: `supernova` fact -> `signature` moment (ability
  `units:muaat_warsun2:supernova`, positions = the fact's system). No backend change.
- Recipe: `signatureFx.ts` `FACT_SIGNATURE_FX[PWS2_SUPERNOVA]` (outside `SIGNATURE_FX`, which mirrors R64 64.5).
  `afterBattle`: `KeyMomentStage` parks the moment until the battle window closes. It never blocks the queue.
- Drawing: `MapTile.tsx` mounts `Pws2SupernovaOverlay`.
  - Igniting: while the FX run for its position plays (`useSupernovaIgnition`, keyed by run id, clock = `recipe.ms`).
  - Lasting: while `activeEffects` has the key for its system (`useTemporarySupernova`), unless its signature is
    still waiting (`heldSupernovas`).
  - The `warsunnova` mark in the FX layer above the map is empty and has no hex outline. That layer only carries
    the clock, the sounds, the quake and the light dim.
- The board dim is still a uniform darkening over everything (units included, no hue change). It is now 0.12 so it
  does not damp the tile's own light. Set it to 0 if units must not darken at all.

**Files**: `frontend/src/domains/game-shell/components/KeyMoments/{signatureFx.ts,keyMoments.ts,heroBoardFx.ts,
KeyMomentStage.tsx}`; `frontend/src/domains/map/components/{MapTile.tsx,layers/HeroFxMarks.tsx}`; new:
`frontend/src/domains/map/useTemporarySupernovas.ts`, `frontend/src/domains/map/components/layers/
{Pws2SupernovaMarks.tsx,Pws2Supernova.module.css,pws2Supernova.test.tsx}`.

**QA** (in `frontend/`):
- `npx eslint src/domains/map src/domains/game-shell/components/KeyMoments` -> No issues found.
- `npx vitest --run src/domains/map src/domains/game-shell/components/KeyMoments src/styles` -> 55 files, 455 tests
  passed. `pws2Supernova.test.tsx` has 14 tests, covering:
  - the fact starts a moment on the right system, and the recipe targets that system;
  - the moment is parked during a battle, then played;
  - the FX layer draws nothing over the units;
  - the ignition parts: falloff core about 10 % of the hex, 4 ring arcs drifting apart, 2 plumes at most 40 % of the
    hex radius, a static turbulence filter;
  - the static lasting parts, and no frame;
  - the tile picks up only its own run;
  - the lasting look shows only while the effect is active and not held;
  - Nova Seed and `SIGNATURE_FX` are untouched.
- `npx tsc --noEmit -p tsconfig.app.json` -> 0 errors in the T-0213 files. Exit 2 overall, from 5 TS6133 "declared
  but never read" errors in `src/domains/production/ProductionOverlay.tsx`. A parallel session (untracked
  `IntegratedEconomy*`, `TradeConvoys*`) is editing that file and the error list changed between runs.
  The first round's tsc was clean.

**Stills** (`frontend/test-results/T-0213/`, vite :5331 + `scripts/e2e_server.py` :8131, both stopped): the
production `MapTile` + `HeroBoardFxLayer` on `/dev/fx` (Star Forge board, system 000), driven with this recipe
and frozen at each time:
- `pws2-signature-{500,1000,1500,2000,2350}ms.png`
- `pws2-signature-1700ms-board.png`
- `pws2-signature-short-900ms.png`
- before/after of the lasting look: `pws2-lasting-before.png`, `pws2-lasting-after.png`, plus
  `pws2-lasting-look-board.png`
- `compare-novaseed-3400ms.png`

The lasting-look stills mount the production overlay where `MapTile` puts it, because the dev page's document
carries no active effect.

**Skipped / for the orchestrator**
- `docs/ANIMATIONS_LORE.md` row: added by the orchestrator. Anomaly corner brackets stay (orchestrator decision: the system counts as an anomaly for the action).
- R64 64.5 / `/dev/fx` listing: open (see round 1).
- Not checked: a rotated board, a live game, the sounds.
- Decision: keep the red anomaly corner brackets on the temporary supernova (current), or hide them as round 1 did.

## Out of scope

- Any `src/**` backend file; `MapRenderLayer.tsx` mount list and the placed-relic map layer (T-0212 runs in
  parallel); the player panel; frozen tickets T-0148..T-0152.
