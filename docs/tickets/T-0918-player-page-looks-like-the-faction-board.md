---
id: T-0918
title: The Player page looks like the printed faction board - portrait on a real scene, home planets, unit boxes with character
status: open
owner: designer
scope: frontend
created: 2026-12-25
---

## Goal

Opening the Player page feels like laying your faction board on the table: a strong portrait in front of space, the home planets behind it, glowing unit boxes, the faction's own colours. Today it is grey and flat.

## Context

- The user's words (2026-12-25): "panel player ma przypominać planszę gracza, a teraz jest taki jakby szary, słaby; na pewno na plus układ, ale potrzebny upgrade graficzny, szczególnie portret frakcji na lepszym tle i może te planety, plus ogólny upgrade".
- **The user's reference**: `C:\Users\Karol\Desktop\Pax Magnifica\fuzz_reports\ui-refactor\ref-player-board.jpg` (a printed faction board). Never commit it or parts of it. What it does well: deep starry space with a warm light behind the figure, two large
  planets half hidden by the boxes, a big faction name, unit boxes with a bright thin frame and cut corners, large ship silhouettes glowing in the faction's colour, stat numbers in their own dark cells, a framed ability panel, one large commodity number.
- **The page today**: `C:\Users\Karol\AppData\Local\Temp\opencode\t0880\after\late6-player-2560.png`. The director's reading:
  - every box is the same flat dark grey, so nothing stands out and nothing belongs to the faction;
  - the portrait is good, but it stands on a brown haze and fades out at the edges; there is no place around it;
  - no planets;
  - the ship pictures are small beside their text, and the stats are plain numbers on grey;
  - the leaders, the command sheet and the cards below look like panels of another application.
- **The layout is right and stays**: leaders on the left, the board in the middle with the units in the printed order, the command sheet on the right, technologies and cards below.
- This replaces, for this page only, "brown plates instead of the navy starfield" from T-0880. The frame of the application (top bar, row of players) stays as it is.

Code: `PT/` = `frontend/src/domains/player/components/PlayerTab/`.

- `PT/board/FactionSheet.tsx` and its css: backdrop, portrait, name, quote, abilities, commodities, unit grid. `PT/board/SheetUnit*` is one unit box, `PT/board/{LeaderWing,CommandWing}*` the sides, `PT/board/PlayerBoard.module.css` the shared colours (`--box`, `--pc`).
- Portraits: `portraitCandidates` in `frontend/src/domains/setup/FactionBackdrop.tsx`: own file, then the hero's picture, then the emblem. Some are cut-out figures, others are pictures with a background; the scene has to work with both and without any.
- Home planets: `homePlanetArt` in `frontend/src/domains/setup/introDossier.ts` gives the round planet pictures cut from the tiles (used by the opening story, `frontend/src/domains/setup/GameIntro.tsx`); `frontend/src/entities/lookup/planetTileArt.ts` is under it.
  They are cut as circles today, which is wrong for the Saar rocks and the station of the Last Bastion. T-0919 repairs that at the same time and gives a shared `PlanetGlobe`; do not edit these files, build with what is there and switch to it when the orchestrator has merged it.
- Faction accent: `useFactionAccent` in `FactionBackdrop.tsx`. Player colour is `--pc`; the two may differ, and whose board it is must stay clear.
- Pictures we already have: `assets/extra/starfield.png`, `assets/extra/factionbanner_background.png`. New art drawn in code (css, svg, canvas) is welcome.
- Hard limits: `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md`, 12 px floor, no icons or arrows in place of words, ARIA-role tests, desktop only, no backend or request changes. `frontend/src/styles/rawColourBaseline.json` counts raw colours per file: use tokens.

## Steps

1. The look of the board, then the sides and the cards below in the same spirit, so that the page is one piece. Everything on the page and every click stays.
2. Check in the open page, without saved shots: a faction with a cut-out portrait, one with a picture that has a background, one without a portrait, a home system with one planet and with three or more, The Nomad (more leaders), a light and a dark player colour, a PAX faction.
3. Tests that the new markup changes. One final set of shots (`docs/tickets/README.md`, `### Screenshots`), of at least three different factions.
4. `docs/UI_DECISIONS.md` (pages of the game) and `frontend/src/ds/STYLE.md` if a shared part changed.

## Done when

- At first sight the page looks like a faction board: the portrait stands in a scene, the home planets are there, and two factions side by side look different from each other.
- Nothing is grey on grey: unit boxes, stats, abilities and commodities are told apart at a glance.
- Every text is at least as readable as today, also where it lies over the picture. Rules text, "Build", "Upgrade" with its symbols, upgraded, locked, exhausted and unavailable stay clear.
- The home planets of the Saar and of the Last Bastion (a space station) have their own shape.
- Every fact and control of today is still there, in the same place.
- The board fits on the screen at 2560x1440 without scrolling, as today; nothing overlaps at 1920x1080.
- No picture is loaded that does not exist, and switching between players has no flash of an empty board.
- The user accepts the page in the running game.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/player src/domains/setup
npx vitest --run src/domains/player src/domains/setup src/styles
npm run build
```

## Out of scope

- The Players and Objectives pages, the hand dock, the row of players at the top.
- New facts on the page, rules texts, unit statistics.
- `frontend/src/domains/player/components/PlayerCardShared/**` and `frontend/src/domains/player/components/PromiseCard/**` (T-0889 works there).
