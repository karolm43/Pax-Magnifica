---
id: T-0063
title: The Yin hero is small and violet, one pod for each infantry
status: done
owner: designer
scope: frontend
created: 2026-12-04
---

## Goal

The Yin hero looks like what the card does: at most three infantry quietly arrive on planets. One small violet pod comes down for each infantry that was really placed, opens, and the soldier stands there.
Indoctrination gets the same colours and the same calm.

## Context

- The user, 2026-12-04, about T-0059: "I do not like Yin, it is too strong, this card only gives 3 infantry; redo it, all the more because Yin is violet."
- Card: "Commit up to 3 infantry from your reinforcements to any non-home planets and resolve ground combats on those planets" (`assets/data/leaders/pok.json:1346`).
- Colours: `assets/factions/yin.png`, dark violet (about `#3a1a55`), a magenta-pink glow (about `#d35fc0`), a thin light edge, and one **small** golden egg as the only warm spot.
- Today: `yinhero` in `KeyMoments/heroBoardFx.ts:645` (tone `255 190 80`, dim 0.45, 5000 ms), `Drop` in `map/components/layers/HeroFxMarks.tsx`: three large pods and seven brothers on every planet.
  `abilities:indoctrination` in `signatureFx.ts:102` (the same amber tone, 2800 ms, battle window), glyph `indoctrinate` and `yinEgg.ts` in `shared/ui/SignatureMarks`.
- Real numbers are there: `hero_units` per planet (T-0060), `units` and `victim` for Indoctrination.

## Steps

1. Hero: as many pods as infantry on that planet (1, 2 or 3, never more than 3 in the whole animation), each about as large as an infantry sprite (at most 1.3 times). Violet shell, pink rim light,
   the small golden egg light inside goes out when it opens; the real infantry sprite stays. No rank of brothers, no figures besides the sprites, no large light beam, no flash.
2. Calm: about 2.6 to 3 s, dim at most 0.25, thin violet outline of the hex, planet names, values and counts stay readable all the time. Fewer and quieter sounds: one landing per pod, one soft opening.
3. Indoctrination: the same story (thread, egg, Yin unit), violet thread and shell, a small golden core, about a quarter smaller, no white flash.
4. Remove what is not used any more (brothers, their CSS and tests). Tests: 1, 2 and 3 infantry, two planets, an old entry without `hero_units`.
5. Text for the rows of `docs/rules/R64.md` (64.4 `yinhero`, 64.5 `abilities:indoctrination`) and `docs/ANIMATIONS_LORE.md` in the Result.
6. (Added by the orchestrator, 2026-12-04.) The destroyed enemy ships in `exotrireme`, `singularity` and `devourmaw` (`SignatureMarks.tsx`) stand at the fixed angle of the ships of their side in the
   battle window, like Ambush and Raid Formation (T-0057: 135 degrees, mirrored for the other side); ground units stay upright. No other change to these three. One test for the angle on both sides, one still of each.

## Done when

- Stills in `frontend/test-results/T-0063/`: hero with 1 + 2 infantry on two planets, hero with 3 on one planet, Indoctrination in the battle window; large and at 40 % zoom. First impression: violet.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/game-shell/components/KeyMoments src/domains/map/components/layers src/shared/ui/SignatureMarks
npx vitest --run src/pages src/domains/game-shell/components/KeyMoments src/domains/map src/shared/ui src/domains/battle
```

## Progress

- Plan: pods numbered 0-2 over the whole run (`heroPods`), so landing sounds match the real number; an old entry without `hero_units` = one pod for each planet with Yin infantry, at most 3.
- Code of steps 1-4 and 6 is written (`Drop`, `heroPods`, `runSounds`, `Indoctrinate`, `enemyHeading`, `/dev/fx?...&units=mr:3`). First stills looked at: violet, small; pods moved to a free place (`layers/yinPodSpot.ts`). Tests are written. Next: final stills, QA, Result.
- Done: final stills, QA, own servers (:8195, :5395) stopped.
- Scribe, 2026-12-04: step 5 put in - the rows of `docs/rules/R64.md` (64.4 `yinhero`, 64.5 `abilities:indoctrination`, the destroyed-ship sentence) and of `docs/ANIMATIONS_LORE.md` (`hero:yinhero`, `signature:abilities:indoctrination`, "Done in T-0063.").

## Result

What plays now:

- **Hero** (2.8 s, was 5 s; dim 0.2, was 0.45): one violet pod for each infantry really placed, at most 3 over the whole board, about 1.3 times the infantry sprite. It comes down, the golden light goes out,
  the shell opens, the soldier stands there. No brothers, no beam, no flash, thin outline of the hex. Sounds: one quiet landing for each pod that really lands and one soft opening (was 9 sounds).
- The pods stand in a free place on the planet: names, values and unit counts are never covered (`podSpots`, with the boxes the board itself uses to place units). On a crowded small planet each pod takes its own gap.
- An old entry without `hero_units`: one pod for each planet it names, or each planet of its systems with Yin infantry (before: a guess from the board count, up to 3 on every planet).
- **Indoctrination**: same story and length, violet thread and shell, a small golden core, 25 % smaller, no white flash, no white thread or crack, 3 quieter sounds (was 4).
- **Step 6**: the enemy ships of `exotrireme`, `singularity`, `devourmaw` have the bow towards the owner on both sides (-45 degrees, mirrored with the glyph); a fighter -90; ground units, structures and the war sun upright, as in `BattleOverlay.module.css`.

Files (`frontend/src/`):

- `domains/map/components/layers/HeroFxMarks.tsx`, `.module.css` (`Drop`, `heroPods`; brothers, trail, rank and burn-out removed), new `yinPodSpot.ts`, `HeroBoardFxLayer.tsx`, `heroFxStage.test.tsx`
- `shared/ui/SignatureMarks/SignatureMarks.tsx`, `.module.css`, `.test.tsx`, `yinEgg.ts` (the emblem's colours for both drawings)
- `domains/game-shell/components/KeyMoments/heroBoardFx.ts` (`yinhero`, `runSounds`), `heroBoardFx.test.ts`, `signatureFx.ts`
- `pages/DevFxPage.tsx`, `.catalog.ts`, `.test.tsx`: the hero shows 1 + 2; `?units=mr:3` or `?units=arinam:1,meer:2` puts the infantry elsewhere

QA: tsc exit 0; eslint exit 0; vitest 78 files, 618 tests passed, exit 0; `pytest tests/test_tickets.py tests/test_signature_fx_guard.py` 6 passed. Stills without console or page errors; the hero also played live and left nothing on the board.

Stills in `frontend/test-results/T-0063/`: `hero-1-and-2.jpg` first, then `hero-3-on-one.jpg`, `hero-small-planets.jpg`, `indoctrination.jpg`, `indoctrination-mech.jpg`; step 6: `exotrireme.jpg`, `singularity.jpg`, `devour.jpg` (both sides).

Skipped: a real game with a backend state (the battle stills are the `/dev/fx` mock field, which always shows a space fleet), sounds by ear, `npm run build` (no asset or Vite change), `npm run e2e` (forbidden).

### Step 5, the docs rows (text for the orchestrator)

`docs/rules/R64.md` 64.4, last cell of `yinhero`:

> one small violet pod for each infantry really placed comes down on its planet, its golden light goes out, it opens and the infantry sprite stands there (`drop`); planets and numbers come from the hero entry's `hero_planet` facts with a count, at most 3 pods over the whole board; an old entry without the count shows one pod per planet; the pods never cover planet names, values or unit counts

`docs/rules/R64.md` 64.5, last cell of `abilities:indoctrination`:

> a violet spinner thread winds round the rival's infantry sprite (the note's `victim`; without it the controller/ground-force guess) until the dark violet Yin egg with its small golden core closes over it; the egg opens without a flash and the unit the note names - an infantry or a mech sprite - stands in it in the Yin player's colour (`indoctrinate`, battle window)

`docs/rules/R64.md:119` (64.5, the destroyed ships) says "the sprite is never rotated": wrong after step 6. Instead:

> the sprite stands at the fixed angle of the ships of its side in the battle window (bow towards the owner, mirrored for the other side), ground units, structures and the war sun upright

`docs/ANIMATIONS_LORE.md`, "The Yin Brotherhood", from the third cell on:

> `hero:yinhero`: | One small violet pod for each infantry really placed (at most 3) comes down, its golden light goes out, it opens and the infantry stands there (T-0063; the three pods and seven brothers on every planet of T-0059 were too strong for a card of 3 infantry). | yes | The emblem `assets/factions/yin.png` (violet, pink rim, golden egg), `cardLore.ts:414` (gestation pods). | Done in T-0063. |

> `signature:abilities:indoctrination`: | A violet spinner thread winds round the rival's infantry sprite, closes into the dark violet egg with a golden core, the egg opens and the Yin infantry or mech stands in it (T-0063). | yes | `cardLore.ts:27` (genetic spinner loom), `:1240` (the holy egg), the emblem `assets/factions/yin.png`. | Done in T-0063. |

## Out of scope

- Other factions, Devotion and Van Hauge, engine code, `domains/tutorial`, `domains/agenda`.
