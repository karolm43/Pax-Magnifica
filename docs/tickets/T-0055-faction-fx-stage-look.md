---
id: T-0055
title: Faction signatures on the map are large, clear and made of real units
status: done
owner: designer
scope: frontend
created: 2026-12-04
---

## Goal

A player who looks at the map sees within a second what the faction did and where: the drawing is the loudest thing on screen, not the coloured hex, and
units that appear, land or leave look like the game's own units in the player's colour.

## Context

- Needs T-0054 (marks already stand on the planet, the flash is already centred).
- Judgement of all sheets: `docs/tickets/T-0043-faction-animation-review.md`, "Faults shared by many animations". Pictures: `frontend/test-results/fx/overview/`.
- `shared/ui/SignatureMarks` (glyphs), `map/components/layers/HeroFxMarks.tsx` (`Mark`, `.hex`), real sprites: `shared/ui/Unit`.
- Contract and tiers: `docs/rules/R64.md` 64.4-64.5 (tier B at most about 1 s, never blocks the queue). Watch the result at `/dev/fx`, still mode `?fx=<id>&at=<ms>`.

## Steps

1. Hex wash: a thin outline with a soft inner edge instead of a filled hex; units, planet values and counters stay readable under it.
2. Glyphs about twice as large, strokes heavy enough for the 40 % zoom of the map, with a dark edge so that they read on bright planets.
3. Real sprites in the player's colour instead of triangles where a unit is meant: `star_forge`, `orbital_drop`, `mitosis`, `liberate`, `reclamation`, `awaken`, `foresight`.
4. Tests for what changed in the markup; new stills of every changed animation in `frontend/test-results/T-0055/`.

## Done when

- Each changed animation is recognisable in a still at 40 % zoom, and no unit count is hidden for longer than the animation.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/map/components/layers src/shared/ui/SignatureMarks
npx vitest --run src/pages src/domains/game-shell/components/KeyMoments src/domains/map src/shared/ui
npm run build
```

## Progress

- Done (first version, tsc clean): `SignatureGlyph` has a `surface="map"` variant (scale 1.9, heavier strokes, dark edge) and
  `Piece` = the real `Unit` sprite in a `foreignObject`; the seven glyphs of step 3 use it. `HeroFxMarks.tsx` passes the owner, one
  outline per system (`.hexRim` + `fxHexRim`), smaller glyphs when several marks share a system. Heroes keep `.hex`.
- Done: stills of all 18 map signatures, tuning, tests, QA (see Result).
- Finding: which unit was placed is only in the English `detail` of the note (`muaat.py:194`, `bastion.py:221`, `arborec.py:176`)
  and `keyMoments.ts:447` drops it, so the map cannot know 2 fighters / 1 destroyer, ready / infantry, infantry / mech for sure.
- Own servers (backend 8171, vite 5371) are stopped.

## Result

Files:

- `frontend/src/shared/ui/SignatureMarks/SignatureMarks.tsx`, `.module.css`, `.test.tsx`: `surface="map"` (scale 1.9, heavier strokes,
  dark edge under the glow, weaker halo), `Piece` (real `Unit` sprite), seven glyphs redrawn around it. The default surface is the
  battle window, which keeps its look.
- `frontend/src/domains/map/components/layers/HeroFxMarks.tsx`, `HeroBoardFxLayer.tsx`, `HeroBoardFxLayer.module.css`: owner of the run,
  outline with a soft rim once per system, smaller glyphs for 2 (x0.72) and 3-4 (x0.55) marks in one system.
- `heroFxStage.test.tsx`, `signatureMarks.test.tsx` (same folder); `KeyMoments/signatureFx.ts`: comments only, no timing changed.

Stills: `frontend/test-results/T-0055/` - one sheet per map signature (six moments, below them the same at 40 % zoom),
`overview-1..3.jpg`, `battle-unchanged.jpg` (four battle signatures after the change).

QA: tsc exit 0; eslint exit 0 (the ticket's folders and `signatureFx.ts`); vitest 54 files, 427 tests passed; build exit 0
(`--outDir test-results/T-0055/dist`). Mitosis also played live at `/dev/fx`: the mark appears and is gone at the end.

Skipped: a real game with a backend state, frame rate on a weak computer, backend tests (nothing changed there), `npm run e2e`.

For the orchestrator:

1. The map does not know which option was used (see the finding in Progress). Star Forge shows the destroyer only when the system holds
   a destroyer and no fighter, else 2 fighters: wrong when both are there and the destroyer was forged. Liberate always drops an
   infantry (also when it only readied the planet) and Mitosis always bears an infantry (also for the mech); both did so before.
   Proposal: a small ticket that carries a unit id from the note to `HeroFxRun`.
2. Heroes keep the filled `.hex`, because heroes are out of scope here. One class name in `Mark` gives them the outline too.
3. `docs/rules/R64.md` 64.5 still says "chevrons" / "armoured tower" for `orbital_drop` and `awaken`; not edited (out of scope).
4. Larger size makes the glyphs waiting for a redraw more visible: `peace`, `toll`, `plot`, `deorbit` stand on the unit count
   until the animation ends.

## Out of scope

- Battle window signatures and the four small hero fixes (T-0057), `domains/battle`.
- The 24 redraws and the 6 new animations (own tickets, a few each), sounds, engine code.
