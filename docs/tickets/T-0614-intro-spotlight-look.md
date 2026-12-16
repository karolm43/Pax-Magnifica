---
id: T-0614
title: Game intro spotlight look - each faction gets a cinematic moment with its home planet globe
status: done
owner: designer
scope: frontend
created: 2026-12-15
---

## Goal

When the game starts, every faction steps forward one at a time: a large portrait, its home planet, both quotes and
a dossier panel styled like an intelligence file, with the player's name and colour. Then it takes its place in the
roster row. Players should feel that these factions are alive and that each one is theirs.

## Context

- User request 2026-12-15: "factions should appear earlier; I want the feeling that the factions are alive and the
  players identify with them"; show home system art ("not sure if the art looks good - check it"), the second quote
  and the `information` panel. Layout chosen by the user: spotlight one by one.
- T-0613 delivers the data, the schedule (`useIntroSpotlight`, start 3 s, ~9-14 s per faction) and an unstyled
  `role="region"` spotlight in `frontend/src/domains/setup/GameIntro.tsx`; keep its DOM roles and test contract.
- Existing look to keep in family: `GameIntro.module.css` (title, crawl `:165`, roster `:261`, card `:273-420`,
  `cardIn` `:305`, reduced motion `:507`); portrait chain + accent: `FactionBackdrop.tsx` (`portraitCandidates`,
  `useFactionAccent`); quote typography `frontend/src/entities/lore/typography`; menu transmission quote style
  `frontend/src/pages/home/Transmission.module.css` (whole-quote fade, T-0611).
- The crawl and the narrator (from 5 s, 1:35) keep running: the spotlight must not make the crawl text unreadable -
  give each its own zone (e.g. crawl narrowed to one side or above, spotlight in the lower/centre band), designer's
  call, checked at 1280, 1366 and 1920.
- Home art = the planet only, cut out of its tile as a globe (user 2026-12-15: "not the whole tile, rather just the
  planet"); never show the hex. T-0613 provides the planets and the crop (`getPlanetTileArt` + `artStyle`); the
  invasion window already renders such globes - `frontend/src/domains/invasion/InvasionOverlay.module.css:890`
  (`--globe-r`) and `InvasionPlanetCard.tsx:202-203` are the visual reference (atmosphere rim, shading). Multi-planet
  homes (Hacan 3, Jol-Nar 2): first planet large, the others smaller beside it, each named. Judge the crop
  sharpness at spotlight size in the shots (tile art is 345x299, a planet is ~120 px across): if it is soft when
  large, cap the globe size rather than upscale. Missing art (404) must leave no empty frame.
- Dossier: a `<dl>` from T-0613; style it as a classified file card (title = location, rows label/value); Keleres
  rows differ (`Location`, `Agents`, ...) - same layout.
- Design system `frontend/src/ds/`; z-layers only from `frontend/src/styles/zIndexVariables.css`; 12 px font floor
  (`frontend/src/styles/minFontSize.test.ts`). No new dice/audio. Reduced motion: no spotlight motion, all cards
  visible (T-0613 behaviour).
- Shots: the e2e flows skip the intro (`frontend/e2e/fixtures.ts:112-116`); take your own Playwright shots of the
  intro at 3 s, ~15 s and after the last spotlight, 6 players incl. Creuss and Keleres, at 1280/1366/1920.

## Steps

1. `frontend/src/domains/setup/GameIntro.module.css` - spotlight layout, entrance/exit motion, roster settle motion,
   dossier card, planet globe(s), quote pair; zones so the crawl stays readable.
2. `frontend/src/domains/setup/GameIntro.tsx` - presentation markup only (wrappers, class names); no timing or data
   changes (those belong to T-0613).
3. Shots saved under `fuzz_reports/intro/` (paths listed in `## Result`), with a one-line verdict on the planet
   crop sharpness and the chosen globe size.

## Done when

- Each faction has a clear cinematic moment; the crawl stays readable; nothing overlaps at 1280/1366/1920; the
  roster after the last spotlight matches the old card family.
- T-0613 tests still green; tsc/eslint clean; shots attached in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup
npx vitest --run src/domains/setup src/styles
```

## Out of scope

- Schedule, data, quotes parsing (T-0613); audio; crawl text; lobby / Milty screens (T-0609).

## Progress

- Read: GameIntro.tsx/.module.css, test contract (Creuss globe inline 152px, Hacan 3 imgs), planetTileArt.
- Plan: horizontal stage band (portrait | globes | name+quotes | dossier card) in `.rosterSlot`, which
  reserves the band height from the first frame so the crawl route (measured on mount) stays valid.
- Finding: tile art is not uniformly 345 px (51_Creuss.png is 416x386, 16_Arretze.png 345x299).
- Done: band markup/CSS, globe cap after load (`MAX_ART_UPSCALE`), author font fix (Handel Gothic has no
  NBSP glyph -> "@"), roster nowrap (6 cards wrapped over the title at 1366), band sized to content.
- Shots: harness in session scratchpad `shoot.mjs` (Vite :5173 + backend :8000, mounts GameIntro via dynamic
  import); output `fuzz_reports/intro/<WxH>-NN-<faction>.png`. Re-shot and verified; Result written.

## Result

Files (presentation only; schedule/data untouched):
- `frontend/src/domains/setup/GameIntro.tsx` - Spotlight band markup: portrait | globe(s) | kicker
  "Delegation i of n", faction `h2`, player row (colour dot, name, Human/Bot tag), accent rule, quote pair |
  dossier card (tab, `h3` title, `dl` rows with `--r` stagger). `PlanetGlobe` is now a `figure` with a
  name caption; extra home planets render beside the first at `MOON_SCALE` 0.55; after load the globe is
  capped so the art is never upscaled past `MAX_ART_UPSCALE` 1.25 of its real pixels. Spotlight gets
  `--accent` (`useFactionAccent`) and `--slot` (`spotlightSeconds`) for the exit fade.
- `frontend/src/domains/setup/GameIntro.module.css` - `.rosterSlot` reserves `--stage-h`
  (= roster card height) from frame 1, so the crawl zone never changes; band in the card family (cut
  corners, accent outline); entrance/exit (`spotIn`/`spotOut`) + staged reveals (portrait, globes, name
  unveil, rule, quote 1, quote 2 +1.4 s, dossier rows); globe atmosphere rim/terminator after the invasion
  recipe; roster `flex-wrap: nowrap` (6 cards wrapped over the title at 1366); reduced-motion block
  extended (spotlight still not rendered there).

Crop verdict: tile art is noisy/soft past ~1.3x (Arretze at 152 px = 1.41x looked grainy). Globe size =
`globeRadiusOf` capped at 1.25x real pixels after load: standard 345 px tiles give ~132 px globes,
Creuss (416 px tile) keeps 152 px. The T-0613 test value (152 px before load) is unchanged.

Shots (`fuzz_reports/intro/`, 6 seats: Creuss, Hacan, DS Augurs (synthetic entry, DS is not enabled in
the backend), Keleres-Mentak, Jol-Nar, Sol; each spotlight at +4.5 s of its slot):
`{1280x720,1366x768,1920x1080}-{00-before-spotlight,01-ghost,02-hacan,03-augers,04-keleresm,05-jolnar,06-sol,99-roster}.png`
(24 files). Nothing overlaps at any size; crawl keeps its own zone above the band.

QA (frontend/): `tsc -p tsconfig.app.json` exit 0; `eslint src/domains/setup/GameIntro.tsx` exit 0;
`vitest GameIntro.test.tsx introDossier.test.ts` 25/25 passed. `src/styles/minFontSize.test.ts` fails on
5 pre-existing offenders in other files (TacticalTrail, LoreButton, FactionBackdrop:798,
GameSetupOverlay:500) - none in GameIntro. Skipped: `npm run build` (no import/asset/Vite change).

For the orchestrator:
- Creuss globe shows the "CREUSS" tile label inside the crop (51_Creuss.png is 416x386, the crop math
  assumes 345x299 positions) - crop data belongs to `planetTileArt`/T-0613, not fixed here.
- Lore author reads "Emissary Talvra" (factionLore) while the asset quote says "Emissary Taivra".
- Harness script is in the session scratchpad (the edit tool was denied for `fuzz_reports/`); it can be
  re-created on request.

### Attempt 2

User feedback 2026-12-16 (items 1-5) + reviewer findings on attempt 1.

1. Band shows ONLY the second quote (`secondQuote`); the roster card keeps the lore quote. A band with no
   quote and no dossier (DS, lore quote only) renders as a compact emblem band (`.spotlightCompact`: band
   shrinks to portrait + larger name + full-width accent rule, centred) - no empty right half.
2. Slots longer: `spotlightSeconds` = `clamp((105 - 3) / n, 13, 19)` (was `clamp((75 - 3) / n, 9, 14)`,
   +4/+5 s). 6 seats = 17 s, 8 seats end at 107 s < 110 s music/crawl end (new test).
3. `factionLore.ts:753` "Emissary Talvra" -> "Emissary Taivra"; tests updated (now asserted on the roster card).
4. Roster cards are real buttons (`.cardHit` covering the card, `aria-label="Show <faction>"`,
   `aria-pressed`). Click/Enter/Space opens that faction's band (same `Spotlight`, `reopened` mode: no exit
   fade, short fade-in, no staged reveal); same card or click on the band closes, another card switches,
   Esc closes the band (Esc with no band still ends the intro). Begin/Skip unchanged. Reduced motion: the
   band appears/disappears instantly (tested). Placement (user answer 2026-12-16): the band floats over
   the crawl cell above the roster (the crawl rests on its motto by then); the band is opaque there.
5. Symmetry / no jumping: explicit grid rows; the reopen layer shares the crawl's grid cell, so title and
   roster never move - measured in the shot run: roster and title bounding boxes identical before/after
   opening (1366: roster y=394 h=292, band y=160 h=222; 1920: roster y=577 h=400, band y=182 h=378).
   Band side columns are equal (`--side-w`: portrait = dossier + right padding); band and roster centred.

Reviewer: post-load globe cap test added; `--stage-h` is one custom property on `.content` (slot, band and
card `min-height`); `.spotlightName` and `.planetName` get `overflow-wrap: anywhere`; `.planet` is
`width: min-content`, so a caption wraps under its globe instead of widening a moon.

Files: `GameIntro.tsx`, `GameIntro.module.css`, `GameIntro.test.tsx`, `introDossier.ts`,
`introDossier.test.ts`, `entities/lore/factionLore.ts` (one string).

#### Anti-vacuity

- `caps a globe after load...`: with the `setMaxR` branch disabled (`&& natural < 0`) the test is RED
  (`Expected width: 134px, Received width: 152px`); restored -> GREEN.
- Reopen tests, each mutation run on its own: Esc branch disabled -> both reopen tests RED (Esc ends
  the intro instead of closing the band); `data-intro-card` guard disabled -> `reopens a faction's band...`
  RED (`expected "spy" to not be called at all, but actually been called 1 times`: Enter on a card
  ended the intro). Restored -> 29/29 GREEN.

#### QA (frontend/)

- `npx tsc --noEmit -p tsconfig.app.json`: no errors in my files; the only errors are in
  `src/domains/setup/room/LobbyRoom.test.tsx` (`startingTech` on `SetupSlot`) - another builder's work.
- `npx eslint` on the 5 changed TS/TSX files: exit 0.
- `npx vitest --run GameIntro.test.tsx introDossier.test.ts src/entities/lore`: 58/58 passed;
  `src/styles/minFontSize.test.ts` 6/6 passed. Skipped: `npm run build` (no import/asset/Vite change).

#### Shots (`fuzz_reports/intro/`, 1366x768 and 1920x1080, 6 seats, 17 s slots, real time)

`{1366x768,1920x1080}-{00-before-spotlight,01-ghost,02-hacan,03-augers,04-keleresm,05-jolnar,06-sol,`
`99-roster,98-reopen-hacan,97-reopen-ghost,96-reopen-augers,95-after-esc}.png` (24 files). The DS
stand-in is still a synthetic `augers` entry (DS sources are not enabled in the backend).

#### For the orchestrator

- My backend start at 09:38 for the shots (`uv run python -m src.api` kills the holder of :8000) likely
  killed a backend that came with a `npm run dev` window opened at 09:32 (user's `start.cmd`?). Any
  in-memory game there is gone; restart `start.cmd`. Both of my servers are stopped now.
- Still open from attempt 1: the Creuss globe shows the "CREUSS" tile label (crop data, `planetTileArt`).

### Attempt 3

1. "Bellum Gloriosum" under "Fourth Edition" (1366 roster shot) - cause: not a mid-animation frame. The
   crawl rests with its text bottom at `CRAWL_REST_FRACTION` (0.6) of the crawl box, but the end card
   (two mottos + closing line, motto size `min(5.2vw, 10vh)`) was ~230 px tall in a ~225 px box at
   1366x768, so its top rested above the box top; `overflow: hidden` clipped "Pax Magnifica" and the top
   of "Bellum Gloriosum" right at the box edge, under the subtitle. Fix (`GameIntro.tsx` Crawl,
   `GameIntro.module.css`): the crawl box is a size container and the motto is `min(5.2vw, 15cqh)`, so the
   end card always fits the box; the rest position is `max(0.6 h, (h + endCardHeight) / 2)` (end card
   centred when the box is short). The box keeps `overflow: hidden` + edge mask, so crawl text never draws
   over the title block. Measured at rest (shot run, title-block bottom / crawl box / end-card lines, y px):
   1280: 140 / 152-358 / 178-313; 1366: 147 / 160-382 / 187-332; 1920: 165 / 182-560 / 256-463.
2. Reviewer NITs: the reopened band closes through a real full-layer button `Close <faction>` (click, or
   Tab + Enter/Space), tested by role; Enter/Space on it never ends the intro (`data-intro-local` marker
   shared with the roster cards). `shownRef` is written in an effect, not during render. StrictMode test
   asserts exactly one window keydown listener remains after the double mount.

#### Anti-vacuity (each mutation run on its own, then restored)

- keydown cleanup removed (`return () => undefined`) -> StrictMode test RED (`expected 2 to be 1`).
- `data-intro-local` removed from the Close button -> Close-button test RED (`expected "spy" to not be
  called at all, but actually been called 1 times`).
- Restored -> 30/30 GREEN.

#### QA (frontend/)

- `npx vitest --run GameIntro.test.tsx introDossier.test.ts src/styles/minFontSize.test.ts`: 36/36 passed.
- `npx eslint src/domains/setup/GameIntro.tsx src/domains/setup/GameIntro.test.tsx`: no issues.
- `npx tsc --noEmit -p tsconfig.app.json`: no errors outside `room/LobbyRoom.test.tsx` (other builder).
- Skipped: `npm run build` (no import/asset/Vite change).

#### Shots (`fuzz_reports/intro/`, all re-shot; ports 8000/5173 were free, my servers stopped after)

`{1280x720,1366x768,1920x1080}-{00..06 spotlights,99-roster,98-reopen-hacan,97-reopen-ghost,`
`96-reopen-augers,95-after-esc}.png` (36 files). Roster/title bounding boxes still identical before and
after opening a band at all three sizes.

Opus shot check: OK after attempt 3 (fuzz_reports/intro/1366x768-99-roster.png, 1366x768-98-reopen-hacan.png, 1920x1080-98-reopen-hacan.png, 1920x1080-03-augers.png). Reviewer APPROVE on attempt 3. Open: Creuss globe shows the tile label (planetTileArt crop assumes 345x299; 51_Creuss.png is 416x386).
