---
id: T-0614
title: Game intro spotlight look - each faction gets a cinematic moment with its home planet globe
status: open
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
