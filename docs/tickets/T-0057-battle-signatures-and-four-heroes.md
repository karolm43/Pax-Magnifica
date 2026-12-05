---
id: T-0057
title: Battle window signatures with real units, and four heroes that can be read
status: done
owner: designer
scope: frontend
created: 2026-12-04
---

## Goal

The faction signatures inside the battle window are as large and clear as those on the map after T-0055, and four hero animations are understood at a glance.

## Context

- Needs T-0055 (the look of the stage) and T-0052 (layout of the battle window) to be finished.
- Verdicts: `docs/tickets/T-0043-faction-animation-review.md`; motifs: `docs/ANIMATIONS_LORE.md`. Pictures: `frontend/test-results/fx/overview/`.
- Decision of the user: ships in the battle window never rotate.

## Steps

1. Real sprites in the player's colour instead of triangles, larger: `raid_formation`, `ambush`, `naaz_mech`; check that the other battle signatures that stay are readable.
2. Heroes L1Z1X, Obsidian and Firmament: larger and clearer, the same motif. Keleres Harka: the Council star (`assets/factions/keleres.png`) instead of the eye.
3. Heroes get the outline hex of T-0055 too, instead of the filled one (decision of the orchestrator); look at every hero once, because some may have relied on the fill.
4. `toll`, `plot` and `deorbit` cover the unit count until the animation ends: beside the count, or gone after a moment.
5. Tests for changed markup, stills in `frontend/test-results/T-0057/`.

## Done when

- Each of the seven is recognisable in one still; no hero lost its readability with the outline; no count stays covered.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/map/components/layers src/shared/ui/SignatureMarks src/domains/battle
npx vitest --run src/pages src/domains/game-shell/components/KeyMoments src/domains/map src/shared/ui src/domains/battle
```

## Progress

- Read: ticket, T-0055/T-0058/T-0059/T-0060 results, lore, recipes, glyphs. Nothing changed in the code yet.
- Order: (1) battle glyphs `raid`, `ambush`, `eidolon`, (2) outline hex for heroes and `toll`/`plot`/`deorbit` beside the count, (3) heroes one by one.
- Findings: the battle window turns a ship by a fixed angle so it faces the enemy (`BattleOverlay.module.css:494-525`: ships 135deg left, fighter 90deg, mech upright); the glyph sprites must use the same fixed angle, no animated rotation. The notes of Ambush, Raid Formation and Eidolon carry no `units` (`mentak.py:202`, `argent.py:221`, `naaz.py:433`), so the glyph shows the unit types of the card.
- Done (1): `raid`, `ambush`, `eidolon` with real sprites; `exotrireme`, `singularity`, `devourmaw`, `rewind`, `splicer`, `edict` 1.3-1.6x larger, dark edge on the battle surface too (`SignatureMarks.tsx`, `.module.css`, tests).
- Done (2): heroes use `.hexRim`, `.hex` is deleted; `toll` and `deorbit` leave the count, `plot` lies beside it. Vitest `src/domains/map src/shared/ui BattleSignatureFx` green (245).
- Looked at all 16 heroes that had the fill (`heroes-outline.jpg`): none needs it; the hero line is 5 px instead of 3, Cabal's neighbour hexes (`.victimHex`) use the rim too.
- Done (3): `Warp`, `EternityMark`, `CoilMark`, `CovenantMark`, with tests and stills. Full QA green, servers stopped.
- Own servers: backend :8190, vite :5390 (stop at the end).

## Result

What plays now (no length, sound or beat of a recipe changed):

- **Ambush**: a cruiser and a destroyer (real sprites) slip out from behind asteroids and fire two double volleys.
- **Raid Formation**: five destroyers in a V with feather after-images; the armour plate in front of the target breaks in two.
- **Eidolon**: the mech sprite flips like its card and takes off on thrusters, gravity rings below.
- Ships stand at a fixed angle like the fleet (135 degrees, mirrored for the defender); no ship turns, the mech stands upright.
- **Other battle marks that stay** (`exotrireme`, `singularity`, `devourmaw`, `rewind`, `splicer`, `edict`): 1.3-1.6x larger; heavier strokes and the dark edge for the whole battle surface; the Singularity chip stays visible.
- **L1Z1X**: honeycomb, a large red eye opens, the flagship and dreadnoughts tear into place in front of it.
- **Obsidian**: a cut shell of black glass over the whole hex, its edges heat up, it bursts, violet fire round each planet the owner controls.
- **Firmament**: a serpent with a head winds twice round the home, the sword Obsidian pins a plot card with a token beside the planet.
- **Keleres Harka**: the Council emblem (`assets/factions/keleres.png`) on two quills, the three kept cards in a fan; a drawn star stays if the picture is missing.
- **Outline**: all heroes use `.hexRim` (5 px), `.hex` is deleted, Cabal's neighbour hexes use the rim too. All 16 heroes of the generic `Mark` looked at: none needs the fill.
- **Counts**: `toll` is gone after half of its time, the `deorbit` rocks break up on impact (a burning ring stays round the planet), `plot` lies beside the planet.

Files (`frontend/src/`): `shared/ui/SignatureMarks/SignatureMarks.tsx`, `.module.css`, `.test.tsx`; in `domains/map/components/layers/`:
`HeroFxMarks.tsx`, `.module.css`, `HeroBoardFxLayer.tsx`, `.module.css`, `FirmamentFxMarks.tsx`, `FirmamentFx.module.css`, `FirmamentFxMarks.test.tsx`,
`KeleresFxMarks.tsx`, `KeleresFx.module.css`, `KeleresFxMarks.test.tsx`, `heroFxStage.test.tsx`, `signatureMarks.test.tsx`;
`domains/game-shell/components/KeyMoments/heroBoardFx.ts` (comments only). `domains/battle` and `pages` needed no change.

Stills, `frontend/test-results/T-0057/`: `battle.jpg` and `heroes.jpg` first, then `counts.jpg` (also Saar and Cabal), `battle-others.jpg`,
`heroes-outline.jpg` (taken with the 3 px line, before it became 5 px), `before-battle.jpg`.

QA: tsc exit 0; eslint exit 0 (the ticket's folders and `KeyMoments`); vitest 78 files, 602 tests passed. No console or page errors in the stills.
Played live at `/dev/fx`: the four heroes and Eidolon appear and are gone at the end.

Skipped: a real game with a backend state and the real battle window (only the `/dev/fx` mock), sounds by ear, frame rate, `npm run build`
(no asset, import of an asset or Vite change), backend tests, `npm run e2e` (forbidden).

### Docs rows (put in by scribe, 2026-12-04)

`docs/rules/R64.md` 64.5, last cell:

> `abilities:ambush`: a cruiser and a destroyer (real sprites) slip out from behind asteroids at the edge of the battle field and fire first (`ambush`, battle window)

> `abilities:raid_formation`: destroyer sprites strafe in a V with after-images and the spill-over hits break the armour plate of the target (`raid`, battle window)

> `units:naaz_mech`: the mech sprite flips like its card and takes off as Z-Grav Eidolon on thrusters (`eidolon`, battle window)

> `breakthroughs:saarbt`: asteroid chunks break off the field, rain onto the planet and break up, a burning ring stays round it (`deorbit`)

> `units:keleres_flagship`: the Tribunii seal flashes on the activated system and is gone, two influence chips fly away (`toll`)

> `abilities:plotsplots`: a face-down plot card slides in beside the planet of the pinned rival's home and their control token is pinned on it (`plot`)

`docs/rules/R64.md` 64.4, the hero table has no row for these four; new rows:

> | `l1z1xhero` | Dark Space Navigation - move the flagship and any dreadnoughts into a system | a honeycomb and a large red eye open over the system, the flagship and dreadnoughts standing there (at most 3 sprites) tear into place (`warp`) |

> | `firmamenthero` | Knife in the Back - a plot card with another player's control token | a serpent winds twice round the home of each token's owner, the sword Obsidian pins a plot card beside the planet (`coil`) |

> | `obsidianhero` | Eternity's End - ready all of your planets | a cut shell of black glass closes over each system and bursts, violet fire burns round every planet the owner controls (`eternity`) |

> | `keleresheroharka` | Erwan's Covenant - draw 3 action cards with component actions | a ring of cards flips, three blaze gold and lie in a fan, the Council emblem on two quills closes over them (`covenant`) |

and one sentence under the table: "Every marked system gets an outline with a soft rim, never a filled hex."

`docs/ANIMATIONS_LORE.md`, third cell ("what the SVG draws"); last cell of each: "Done in T-0057."

> `hero:l1z1xhero`: Honeycomb cells, a large red eye with a turning iris, the real flagship and dreadnoughts tearing into place, glitch bars.

> `hero:firmamenthero`: A serpent with a head, yellow eyes and a tongue winding twice round the planet, the black sword pinning a plot card with a control token.

> `hero:obsidianhero`: An 18-facet shell of black glass over the hex, edges heating up, the facets flying off, violet fire round the owner's planets.

> `hero:keleresheroharka`: Twelve cards in a ring, three turning gold and lying in a fan, the Council emblem on two crossed quills.

> `signature:abilities:raid_formation`: Five destroyer sprites in a V with after-images, the armour plate of the target breaking in two.

> `signature:abilities:ambush`: Three asteroids, a cruiser and a destroyer sprite slipping out from behind them, two double volleys.

> `signature:units:naaz_mech`: The mech sprite flipping like a card and rising on two thrusters, gravity rings below.

### For the orchestrator

1. **Ambush units.** The note has no `units` (`mentak.py:202`), so the mark always shows one cruiser and one destroyer, also when two cruisers
   fired. The glyph already draws `units` when the note carries them; that is a small engine ticket.
2. **L1Z1X ships.** The entry names only the system, so the mark shows the flagship and dreadnoughts standing there; a dreadnought that was
   already there can be among them. Exact ships would need a count in the entry, like Yin's `hero_planet`.
3. **Enemy ships** in `exotrireme`, `singularity` and `devourmaw` stay plain silhouettes: their notes do not say which ship was destroyed.
4. The vite server on :5390 crashed once because a file `frontend/fix.py` of another session was locked (EBUSY); not caused by this ticket.

## Out of scope

- The redraws (`munitions`, `jolnar_flagship` and others), new animations, timings of the battle, engine code.
