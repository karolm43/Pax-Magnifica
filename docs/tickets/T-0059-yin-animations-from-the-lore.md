---
id: T-0059
title: The Yin animations tell the story of the Brotherhood
status: done
owner: designer
scope: frontend
created: 2026-12-04
---

## Goal

The Yin hero and Indoctrination look like the Yin Brotherhood of the lore: the egg, the spinners and rows of identical brothers. No yin-yang sign, no halo.

## Context

- The user, 2026-12-04: "it literally has a yin sign, which makes no sense, the faction has nothing to do with it. Take inspiration from the lore of the faction, the cards and the internet."
- Facts and sources: `docs/ANIMATIONS_LORE.md`, section "The Yin Brotherhood"; `factionLore.ts`, `cardLore.ts:27,34`; emblem `assets/factions/yin.png` (an egg in a two-armed vortex).
- Needs T-0058 (the units of the note) and the look of T-0055: large, dark edge, outline hex, real sprites.
- Hero: `Drop` in `map/components/layers/HeroFxMarks.tsx` (`.yinYang` in the CSS module), recipe `yinhero` in `KeyMoments/heroBoardFx.ts`. Signature: glyph `indoctrinate` in
  `shared/ui/SignatureMarks`, recipe in `signatureFx.ts`. Other Yin components already drawn elsewhere: check before you invent a second style.

## Steps

1. Hero (Dannel of the Tenth; up to 3 infantry on planets, then ground combat): amber gestation pods come down on each target planet, crack open, and a row of identical brothers in white steps
   out, while the light of the spinner burns out. On the planets of the run, real infantry sprites at the end.
2. Indoctrination (2 influence, a rival infantry becomes yours; with the mech variant a mech): the rival's piece is wound into the spinner thread and comes out as the Yin piece, the egg
   for a moment between the two. Rival colour before, Yin colour after.
3. Sounds only from the existing set, matched to the new beats.
4. Rows of `docs/rules/R64.md` 64.4-64.5 and of `docs/ANIMATIONS_LORE.md` (only these two) say what is drawn now. Tests for the markup; stills in `frontend/test-results/T-0059/`.

## Done when

- The stills at 40 % zoom are recognised as "pods, brothers" and "a soldier turned into a brother"; no taijitu and no halo is left in the code.

## QA

```bash
uv run pytest -q tests/test_signature_fx_guard.py tests/test_tickets.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/game-shell/components/KeyMoments src/domains/map/components/layers src/shared/ui/SignatureMarks
npx vitest --run src/pages src/domains/game-shell/components/KeyMoments src/domains/map src/shared/ui
```

## Progress

- Read: lore, emblem (yellow egg in a purple two-armed vortex), portrait (bald scarred brother, ochre mantle with a high collar).
- Findings: the hero's entry carries only `area` facts (systems), no `hero_planet` and no unit counts (`src/core/hooks/factions/yin.py:747`),
  so the planets must be read from the board. The Indoctrination note has no rival (`yin.py:231`); the rival must be read from the planet.
- Done: both drawings, recipes and sounds, `/dev/fx` systems of the hero (non-home), tests, docs rows; first stills looked at.
- Correction: the docs rows are NOT in. Edits of `docs/rules/R64.md` and `docs/ANIMATIONS_LORE.md` were denied for the designer; the text is in `## Result`.
- Done: final stills, QA block, servers stopped.

## Result

What plays now:

- **Hero** (`yinhero`, 5 s, was 4.4 s; amber tone, no mist): three amber pods with a sleeping brother land on each planet, crack, the
  light stutters and burns out, seven identical brothers (white mantle, ochre collar, bald) form a rank, then up to 3 real infantry in front.
- **Indoctrination** (2.8 s): the rival's infantry sprite in the rival's colour, the spinner thread winds round it, the egg closes, cracks,
  and the Yin infantry or mech stands in it in the Yin player's colour. No shared `Frame` here: its ring would read as a halo.

Files (`frontend/src/`):

- `domains/map/components/layers/HeroFxMarks.tsx`, `.module.css` (`Drop`, rival of the planet, planets of the hero), `HeroBoardFxLayer.tsx`
  (passes the players), `HeroBoardFxLayer.module.css` (a comment), `heroFxStage.test.tsx`
- `shared/ui/SignatureMarks/SignatureMarks.tsx`, `.module.css`, `.test.tsx`, new `yinEgg.ts` (one egg for both drawings)
- `domains/game-shell/components/KeyMoments/heroBoardFx.ts`, `signatureFx.ts` (recipes, sounds from the existing set)
- `pages/DevFxPage.catalog.ts` (the hero plays on non-home systems, as the card says)

QA: tsc exit 0; eslint exit 0; vitest 54 files, 434 tests passed; pytest (signature guard, tickets) 6 passed. Stills without console or
page errors; the hero also played live and its marks were gone at the end.

Stills in `frontend/test-results/T-0059/`: `hero.jpg` first, then `indoctrination.jpg`, `indoctrination-mech.jpg` (large, below the same small).

Skipped: a real game with a backend state, sounds by ear, `npm run build` (no asset or Vite change), `npm run e2e` (forbidden).

### Step 4, the docs rows (put in by the orchestrator, 2026-12-04)

`docs/rules/R64.md` 64.5, last cell of `abilities:indoctrination`:

> the spinner thread winds round the rival's infantry sprite until the Yin egg closes over it; the egg cracks and the unit the note names — an infantry or a mech sprite — stands in it in the Yin player's colour (`indoctrinate`)

`docs/rules/R64.md` 64.4, the hero table has no Yin row; new row:

> | `yinhero` | Quantum Dissemination — commit up to 3 infantry to non-home planets | amber gestation pods land on the planets with Yin infantry, crack open while the spinner light burns out, a rank of identical brothers in white steps out, the infantry sprites stand in front (`drop`) |

`docs/ANIMATIONS_LORE.md`, "The Yin Brotherhood", from the third cell on (also drop both from "The `no` entries" and the counts: 62 yes, 4 no):

> `hero:yinhero`: | Three amber gestation pods with a sleeping brother land on each planet, crack open while the spinner light burns out; seven identical brothers in white mantles form a rank, the real infantry stands in front (T-0059). | yes | `cardLore.ts:34` (spinners burned out, new brothers), `:414` (amber pods), `:449` (white mantle), the portraits (bald, high collar). | Done in T-0059. |

> `signature:abilities:indoctrination`: | The spinner thread winds round the rival's infantry sprite, closes into the egg, the egg cracks and the Yin infantry or mech stands in it (T-0059). | yes | `cardLore.ts:27` (genetic spinner loom), `:1240` (the holy egg), the emblem `assets/factions/yin.png`. | Done in T-0059. |

### For the orchestrator

1. **Hero planets.** The entry names systems only, so the pods land on every planet of these systems where Yin infantry stands, and the
   sprites show what stands there (at most 3). Wrong only when Yin already had infantry there. `hero_planet` facts from the engine would be
   used at once (`run.planets` wins); the count would need a new field.
2. **Rival of Indoctrination.** The note has no victim: the mark takes the controller of the planet, else another player with ground forces
   there, else a plain silhouette. With three players on one planet (coexistence) it can pick the wrong one; a victim in the note would fix it.
3. **Is Indoctrination visible in a real game?** It resolves at the start of a ground combat, its recipe draws on the map, and R64 64.5 says
   the battle window covers the map. Not checked in a game; if it is hidden, it needs a `battle` recipe (own ticket, `domains/battle`).
4. The web gave nothing usable on the look (the fandom wiki answered 403); the sources are the repo's lore, portraits and the emblem.

## Out of scope

- Devotion and Van Hauge (new animations, own ticket), other factions, engine code.
