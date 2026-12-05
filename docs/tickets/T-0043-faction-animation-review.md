---
id: T-0043
title: See every faction animation side by side and judge it
status: done
owner: designer
scope: frontend
created: 2026-12-04
---

## Goal

Every faction animation can be watched on one page without playing a game, and each one has a clear verdict:
keep, redraw, replace by another component of the faction, or drop. Missing ones are named. The verdicts are decided
by the orchestrator and the user; this ticket delivers the page, the pictures and the proposal.

## Context

- User, 2026-12-04: "I have seen some of them and I am not sure I like them. Look through all of them, check whether
  these are the ones that should be animated for the faction at all, and whether some are missing."
- 31 signatures: `game-shell/components/KeyMoments/signatureFx.ts` (21 on the map, 10 in the battle window), glyphs in
  `shared/ui/SignatureMarks`. Besides them: heroes (`heroBoardFx.ts`, `HERO_BOARD_FX`), tokens and special moments
  (`TOKEN_BOARD_FX`, `TETHER`, `TIDE`, `DIVE`, `GALVANIZE`, `ICON`, `CRIMSON`, `RALNEL`, `OBSIDIAN`), relic `stellarconverter`.
- Contract and list: `docs/rules/R64.md` 64.4-64.5. Open ideas: `docs/ANIMATIONS.md` section 1.
- Both stores can be driven without a game event: `useHeroFx.play(run)` and `useBattleSignatureFx.play(run)`.
- Precedent for a development page: `pages/DevUiPage.tsx` (`/dev/ui`).
- Faction texts: `assets/` data through the frontend lookups. Never judge an ability from memory.

### Handoff (2026-12-04, first session stopped for the usage limit)

- Steps 1, 2 and 6 are written: `pages/DevFxPage.{tsx,module.css,catalog.ts,board.ts,test.tsx}` and the lazy route in `main.tsx`.
  Vitest on `src/pages` and `KeyMoments` is green (218 tests). Nobody has looked at the page in a browser yet.
- Still mode: `/dev/fx?fx=<id>&at=<ms>`; the region "Stage" carries `data-frozen="<ms>"` when it is ready. `&camera=board`, `&short=1`, `&side=right`.
- Step 3 (pictures) goes to a `builder` (DeepSeek), step 4 and 5 (verdicts) to the orchestrator, with the ability facts collected by `explore`.
- The page plays board effects only, without hero portraits or captions. The battle field is a mock with ships standing still.

### Engine notes of the addition candidates (collected by `explore`, 2026-12-04)

A map animation needs the system in the `ability_used` note; "no system" = a small engine change (`position=`) comes first.

| Candidate | When | Note today |
|---|---|---|
| Pillage (Mentak) | a neighbour gains trade goods or trades | yes, no system (`mentak.py:258`) |
| Devotion (Yin) | after a space combat round | yes, no system (`yin.py:368`); battle window, so none needed |
| Harrow (L1Z1X) | end of a ground combat round | yes, no system (`l1z1x.py:279`) |
| Quash (Xxcha) | an agenda is revealed | no note (`xxcha.py:252`) |
| Genesis (Sol flagship) | end of the status phase | automatic, no system (`sol.py:229`) |
| Scavenge (Saar) | after gaining a planet | automatic, with the system (`saar.py:243`) |
| Fabrication (Naaz-Rokha) | ACTION | yes, no system (`naaz.py:261-274`) |
| E-Res Siphons (Jol-Nar) | another player activates a system with their ships | automatic, with the system (`jolnar.py:187`) |
| Vortex (Cabal) | ACTION | yes, with the system (`cabal.py:291`) |
| Van Hauge (Yin flagship) | it is destroyed | automatic, with the system (`yin.py:791`) |

### Verdicts of the user

- **Yin hero (Dannel of the Tenth): redraw.** 2026-12-04: "it literally has a yin sign, which makes no sense, the faction has nothing to do with it. Take inspiration from the lore of the
  faction, the cards and the internet when you invent animations." The sign is `Drop` in `domains/map/components/layers/HeroFxMarks.tsx:284-297` (`.yinYang` in the CSS module).
  In the lore the Yin is the holy egg in the Monastery of Lucas on Darien (`factionLore.ts`), the brothers are clones; the hero text: "they burned out their spinners, welcoming thousands of
  new brothers". Proposal, not decided: amber gestation pods fall, crack open, and rows of identical brothers in white step out while the spinner light burns out.
- Rule for every verdict: the motif must come from the lore or the card, with the source named. A pun on the faction's name or a generic symbol is a reason to redraw.
  The facts per animation are collected in `docs/ANIMATIONS_LORE.md`.

- **Rules for every redraw, from the user's judgement of T-0059 (2026-12-04, "too strong, this card only gives 3 infantry", "Yin is violet"):**
  1. The strength of the animation follows the effect of the card: a few infantry = small and short, a destroyed system = large. Never show more pieces than the card moves.
  2. The quiet violet version (T-0063) was accepted by the user ("jest super"): it is the measure for small effects.
  3. The colours come from the emblem of the faction (`assets/factions/<faction>.png`), not from a lore text.

- **Scope rule of the user (2026-12-04, late):** every faction has its own feel, in its own colours. **The hero always has an animation.** Besides the hero, only the most important, coolest things of
  the faction are animated: at least one, and **several if the faction really has several** (the user: "there can be a few, if the faction has them"). Not everything: no animation for small effects that are
  already visible elsewhere.
  Consequences: what exists and is good stays. Miniaturization and Galvanize go (T-0065). Letnev, Jol-Nar and Yssaril have only a weak signature (`munitions`, `jolnar_flagship`, `mi`): choose their
  coolest components from the cards before drawing. The six new ones (Devotion, Van Hauge, Vortex, Pillage, Harrow, Quash) are candidates again, each judged by this rule: is it one of the things the
  faction is known for? Pillage is the strongest, Quash the weakest (the agenda window shows it). Propose the list per faction and ask the user.
### Proposal of the orchestrator (2026-12-04, after all 11 sheets; **accepted by the user 2026-12-04, no exceptions**)

Faults shared by many animations, one fix for all ("stage" ticket, before any redraw):

- `.flash` (`HeroBoardFxLayer.module.css`) is centred on the whole map, not on the system where it happens, and is cut to the map
  rectangle: a beige veil with a hard edge over the board (Bastion, Crimson, Empyrean, Creuss, Nomad, Obsidian, Ral Nel, Keleres, Seethe).
- Signature glyphs are small thin icons at the centre of the tile (`Mark`, `HeroFxMarks.tsx:511-533`), so they lie between the planets,
  while the hex wash (`.hex`) is the loudest thing on screen. Wanted: larger, on the planet it concerns, the wash only as an outline.
- Ships, infantry and structures are drawn as triangles; the real unit sprites in the player's colour are available (`Unit`).

| Verdict | Count | Animations |
|---|---|---|
| keep | 56 | everything not named below (they still gain from the stage ticket) |
| small fix | 4 | heroes L1Z1X, Obsidian, Firmament: hard to read, larger and clearer; Keleres Harka: the Council star instead of the eye |
| redraw, heroes | 10 | Yin, Argent, Bastion (only the bird), Empyrean (only the eye), Jol-Nar, Letnev, Mentak, Saar, Xxcha, Ral Nel |
| redraw, signatures | 7 | `indoctrination`, `empyrean_mech`, `parasite-obs`, `mi`, `peace_accords`, `munitions`, `jolnar_flagship` |
| redraw, moments | 7 | `sundered`, `sever`, `mirrorswap`, `seethe`, `galvanize`, `icon` (only the phoenix), `miniaturize` |
| drop | 3 | `subatomic`, `nanomachines`, `deepwroughtbt`: puns or stock icons, and these factions have 3 to 8 better moments |
| add | 6 | ready in the engine: Devotion, Van Hauge (Yin), Vortex (Cabal); after a small engine change: Pillage (Mentak), Harrow (L1Z1X), Quash (Xxcha) |
| do not add | 4 | Genesis, Scavenge, E-Res Siphons (automatic and frequent), Fabrication (nothing happens on the board) |

The motif of each redraw is the last column of its row in `docs/ANIMATIONS_LORE.md`.

## Steps

1. `pages/DevFxPage.tsx` at `/dev/fx`, loaded like `/dev/ui`: a list grouped by faction with every signature, hero, token
   and special moment; a click plays it (replay, loop, slow motion x0.25, tier A / short) on a real
   map excerpt with real tiles and units, or over a battle field mock for the battle ones. It reuses the production layers
   (`HeroBoardFxLayer`, `BattleSignatureFx`), never copies of them. The page must not end up in the first chunk.
2. A still mode (`?fx=<id>&at=<ms>` freezes the animation at that time), so that filmstrips are repeatable.
3. Filmstrips of everything: one picture per animation with 6 frames over its length, grouped in contact sheets of at most 6
   animations, saved to `frontend/test-results/fx/` (git-ignored). Frames large enough to judge the drawing.
4. The proposal, in the report, one row per faction: component animated now, how often it fires in a normal game, is it what
   the faction is known for (with the ability text as the reason), quality of the drawing (readable in one second? does
   it look like the game or like an icon set? does it hide pieces the player needs?), verdict, and what to
   draw instead. Judge strictly: the user already doubts them.
5. Candidates the orchestrator wants judged as additions: Devotion (Yin), Pillage (Mentak), Harrow (L1Z1X), Quash (Xxcha),
   Genesis (Sol flagship), Scavenge (Saar), Fabrication (Naaz-Rokha), E-Res Siphons (Jol-Nar), Vortex (Cabal). Say for each whether the
   engine already writes an `ability_used` note and whether it carries the system (`src/core/hooks/factions/`, read only).
6. Test: the page lists every key of every recipe table, so a new animation cannot be forgotten there.

## Done when

- `/dev/fx` plays every animation; the sheets exist; the proposal covers every faction in the game.
- No recipe, glyph or timing has changed in this ticket.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/game-shell/components/KeyMoments
npx vitest --run src/pages src/domains/game-shell/components/KeyMoments
npm run build
```

## Out of scope

- Changing or adding animations (next ticket, after the verdicts), backend code, `docs/`.

## Result

- `/dev/fx` and the sheets exist, the proposal covers every faction, the user accepted it. Vitest `src/pages` + `KeyMoments`: 219 passed, eslint clean.
- Next: T-0054 (planet, flash, three removals), T-0055 (look of the stage), then the redraws in tickets of a few animations each, Yin first.
