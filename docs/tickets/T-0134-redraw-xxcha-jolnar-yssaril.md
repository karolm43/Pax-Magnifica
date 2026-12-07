---
id: T-0134
title: Redraw Peace Accords, Xxekir Grom, Rin and Mageon Implants
status: done
owner: designer
scope: frontend
created: 2026-12-06
---

## Goal

Four live animations get the drawings decided in T-0043: two Xxcha, one Jol-Nar, one Yssaril.

## Context

- **2026-12-07 (user: units and heroes only for now):** Xxekir Grom and Rin moved to T-0161. Peace Accords and
  Mageon Implants stay here, frozen until the user unfreezes non-unit animations.
- **2026-12-07, later (user): unfrozen.** Scope now = Peace Accords and Mageon Implants only (the two heroes are
  done in T-0161). Tone rule `docs/ANIMATIONS.md` is binding.

- Motifs (`docs/ANIMATIONS_PLAN.md`, `🔁 REDRAW (T-0043) — planned:`; `docs/ANIMATIONS_LORE.md`):
  - **Xxcha — Peace Accords**: garden fronds and a shell seal closing over the new planet (no olive branch).
  - **Xxcha — Xxekir Grom** (hero): the dome as a Xxcha shell with growth rings (no generic force dome).
  - **Jol-Nar — Rin, the Master's Legacy** (hero): a laboratory tank, technology cards swapping through the water.
  - **Yssaril — Mageon Implants**: cards sliding out of the rival's shadow, one peeling away (no shadow claw).
- Facts and `file:line`: `T-0132` `## Result`, table "Redraw". Drawing rules and recipe grammar as in T-0133 Context.

## Steps

1. Redraw the four recipes and glyphs; remove what only the old drawings used.
2. One test per animation for the new shape; card counts follow the fact (Rin: the real number of swapped techs).
3. Stills into `frontend/test-results/T-0134/`, large and at 40 % zoom.
4. `## Result`: the new R64 §64.4/64.5 row texts and `docs/ANIMATIONS_LORE.md` entries for the scribe.

## Done when

- The four play the planned motif at `/dev/fx`; stills saved; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/KeyMoments src/shared/ui/SignatureMarks src/domains/map/components/layers src/pages
npx vitest --run src/domains/game-shell src/shared/ui src/domains/map src/pages src/styles
```

## Out of scope

- `src/`, `docs/rules/`, `docs/ANIMATIONS_LORE.md`, other animations.

## Result

Opus designer, 2026-12-07. Scope: Peace Accords and Mageon Implants (the heroes are T-0161, untouched).

**What each draws now** (`/dev/fx?fx=signature:<id>`, map only):

- **Peace Accords** (`peace`, tier A, 2.8 s, centred on the annexed planet): two halves of a Xxcha carapace rim
  (12 marginal scutes, each with one growth ring, at 0.8 opacity) slide in slowly from the sides (ease in-out, no
  overshoot) and close round the planet at beat 5. The planet's middle and its unit count stay free (ring
  43-54 units, about 82-103 px on the map). A thin seam is drawn where the halves meet, and the shared impact ring
  plays. Then three unequal fern fronds unfurl from under the rim (left large, right medium, top small). Each has
  8 pairs of narrow leaflets opening base to tip and a still-curled fiddlehead at the end. No olive branch, no
  wreath, no pop or stamp. Sounds: low sustain, `armorHit` at 1170 ms when the halves meet, soft sustain.
- **Mageon Implants** (`mageon`, tier B, 1.2 s, over the victim's home): a pool of shadow gathers. A fan of
  three face-down action cards (dark back, thin inner border) rises out of a dark lip of shadow. The middle card
  peels away up and to the side and fades. The other two sink back into the shadow. Everything is gone before
  the end, and the unit count stays clear. No claw, no shared halo or ring, no hot light. Sounds: a low
  `diceClack` and `retreat` when the card peels (460 ms).

**Tone rule** (`docs/ANIMATIONS.md`): one tone per glyph (Xxcha `110 230 190`, Yssaril `120 235 150`). The slow
moves use ease in-out with no `pop`, `stamp`, `flash` or `glitch` (the tests assert it). The Peace shell is drawn
with the soft look at 0.8, dimmer than the planet and pieces under it. Mageon makes no light at all. Neither glyph
loops.

**Files** (`frontend/src/`):
- `shared/ui/SignatureMarks/SignatureMarks.tsx`: `PeaceSeal` redrawn (+ `polar`, `poly`, `shrink`, `peaceScute`,
  `peaceFrond`, `PEACE_FRONDS`, exports `PEACE_SHELL`, `PEACE_PINNAE`); `Mageon` redrawn (+ `CardBack`, export
  `MAGEON_HAND`). The old olive leaves and claw strokes are removed. `hex()` stays because other glyphs use it.
- `shared/ui/SignatureMarks/SignatureMarks.module.css`: new look `.shadeTight` (the same black as `.shade` with a
  4 px blur; a thin band disappears under the 12 px blur).
- `domains/game-shell/components/KeyMoments/signatureFx.ts`: comments and sounds of `abilities:peace_accords` and
  `technologies:mi` (tier, ms, mark and tone unchanged).
- `domains/game-shell/components/KeyMoments/heroBoardFx.ts`: the two `FxMark` comments only.
- New test `shared/ui/SignatureMarks/redrawnSignatures.test.tsx` (6 tests). Peace: 2 halves, 12 scutes split
  evenly, opposite sides, same start, ease in-out; 2 seams; 3 fronds and no stem the mirror of another (no
  wreath); 8 leaflet pairs per frond, starting after the shell closes, in order, ending by beat 12; no pop, stamp
  or flash. Mageon: pool plus near lip; exactly 1 card taken and `MAGEON_HAND - 1` kept; taken card drawn above
  the kept ones and the lip above all; no text, image or unit; the taken card rises and the kept cards sink,
  after it; everything fades by beat 12; no draw, bloom, ring or hot light; tier B ≤ 1200 ms.
- No change in KeyMoments `keyMoments.ts`, `heroBattleFx*`, `signatureMoments.test.ts`, ActivityPanel, battle,
  Unit, DevUnitHardwarePage or backend. The DevFx catalog already had both entries (`DevFxPage.catalog.ts:154`,
  `:170`).

**Stills**: `frontend/test-results/T-0134/{peace,mageon}-{large,small}-<ms>.png`, 22 files. Large = the stage at
2x; small = the whole board (`camera=board`) at 0.8x (about 40 %). Peace at 500/1000/1300/1800/2300/2700 ms (at
2700 the host has already faded the layer). Mageon at 200/400/600/800/1000 ms. There were 0 console or page
errors. Servers :5376/:8176 were stopped.

**QA** (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` reported no errors. `npx eslint
src/domains/game-shell/components/KeyMoments src/shared/ui/SignatureMarks src/domains/map/components/layers
src/pages` reported no issues. `npx vitest --run src/domains/game-shell src/shared/ui src/domains/map src/pages
src/styles` passed 125 of 125 files (this includes `styles/reducedMotion.test.ts`).
**Skipped**: `npm run build` (no new module or import, only edits inside existing files, which tsc checks); a
real replay in a game (/dev/fx plays the production layer); sounds by ear; backend QA (frontend only).

**For the orchestrator to decide**:
1. Mageon draws a fixed hand of 3 face-down cards (`MAGEON_HAND`). The note has no victim hand size
   (`yssaril.py:382`), and the hand size is shown nowhere else in the effect. Only the taken count (1) follows
   the fact. Making the fan follow the real hand size would need a backend note field.
2. Peace Accords: on the /dev/fx board the top frond reaches into the system above for about 1 s, and the ring
   passes over Arinam's resource/influence chips and the top of Meer's control badge. Unit counts stay clear.
3. `.shadeTight` is a new look in the shared grammar: no new colour, the same black as `.shade`.

**R64 §64.5 rows** (last cell, for the scribe):
- `abilities:peace_accords` (Xxcha, A): two halves of a Xxcha shell rim slide in slowly and close round the
  annexed planet, then three fern fronds unfurl from under it, their tips still curled (`peace`).
- `technologies:mi` (Yssaril, B): over the victim's home a face-down hand of cards rises out of a pool of shadow;
  one card peels away and the rest sink back into the dark (`mageon`).

**`docs/ANIMATIONS_LORE.md` entries** ("what the SVG draws" / "fits?" / "idea" cells):
- `signature:abilities:peace_accords`: A carapace rim of 12 marginal scutes with growth rings closes round the
  planet in two halves; three unequal fern fronds with fiddlehead tips unfurl from under it (T-0134). | yes |
  Done in T-0134. [Sources: `factions/base.json:938` shelled reptiles; `factionLore.ts:1391` "walk through the
  gardens"; `factionLore.ts:1423` the leafy forests and flower gardens of Archon Ren; `cardLore.ts:497` the
  charter.]
- `signature:technologies:mi`: A pool of shadow; a fan of three face-down cards rises out of its dark lip, one
  peels away, the rest sink back (T-0134). | yes | Done in T-0134. [Sources: `technologies/pok.json:720` card
  text; `cardLore.ts:367` the hidden wetware implant; `factions/base.json:1067` the Guild of Spies.]

## Progress

- Opus designer, 2026-12-07: in-progress. Plan: `PeaceSeal` (`SignatureMarks.tsx:464`) = two halves of a
  Xxcha marginal-scute shell ring slide in heavily and close round the planet (centre stays free), then two
  garden fern fronds unfurl from under the shell (sources `factionLore.ts:1391` gardens, `:1423` leafy
  forests/flower gardens, `factions/base.json:938` shelled). `Mageon` (`:576`) = a shadow pool, three face-down
  cards slide out of it as a fanned hand, the middle one peels away, the two others sink back (no claw; source
  `cardLore.ts:367`, `technologies/pok.json:720`). Recipes `signatureFx.ts:465-482`, `:564-579`. Tests in a new
  file `shared/ui/SignatureMarks/redrawnSignatures.test.tsx`. Next: code.
- Code + tests done: `PeaceSeal`, `Mageon`, `CardBack`, exports `PEACE_SHELL`, `PEACE_PINNAE`, `MAGEON_HAND` in
  `SignatureMarks.tsx`; recipe comments + sounds in `signatureFx.ts`; `FxMark` comments in `heroBoardFx.ts`;
  `redrawnSignatures.test.tsx` (6) green with the shared glyph tests. Next: stills on :5376/:8176, tune, full QA.
- Stills shot and tuned (22 files, 0 errors): the first fronds read as a laurel wreath -> three unequal drooping
  fern fronds with fiddlehead tips (`PEACE_FRONDS`); shell plates `fillSoft` at 0.8, ring 43-54; Mageon card back
  = inner border (the diamond read as a playing-card suit), near lip of the shadow = new look `.shadeTight` in
  `SignatureMarks.module.css` (the 12 px `shade` blur made a thin band invisible). Next: full QA, Result.
