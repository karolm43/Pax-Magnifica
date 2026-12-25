---
id: T-0918
title: The Player page looks like the printed faction board - portrait on a real scene, home planets, unit boxes with character
status: done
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

## Progress

- All parts done, the final shots included. Next: the orchestrator's check, then the user in the running game.

## Result

The page is one printed board on a scene: stars and clouds drawn in code, light in the faction's colour, orbit lines, the home planets half behind the boxes, the figure
in front of them with its feet behind the PDS box. No new picture files.

- Two colours with fixed meaning: the faction's (`--fa`) for light, abilities, leaders, commodities, supply shelves; the player's (`--pc`) for the edge of the board, ships,
  stat cells, command sheet, upgraded units. The far side of the space is blue drawn towards the faction's colour, so the space differs too (violet, teal, navy).
- Unit boxes: cut corners, bright line, name plate, larger glowing ship, dark stat cells. A box without rules text gives its room to the ship. Upgraded = line and strip in
  the player's colour; the locked War Sun = faint line, grey ship.
- Portraits and accents of all seated players are loaded ahead and measured, so every figure has a similar visible size. Cut-out, picture with a background and emblem only
  are three separate cases.

Files: `PT/PlayerTab.tsx`, `PT/TablePanels.module.css`, `PT/board/` (`+BoardScene.tsx`, `+BoardScene.module.css`, `+BoardScene.test.tsx`, `+Plate.module.css`, `FactionSheet.*`,
`SheetUnit.*`, `LeaderWing.module.css`, `CommandWing.module.css`, `PlayerBoard.*`, `Playmat.tsx`), `frontend/src/domains/setup/FactionBackdrop.tsx` (`loadPortrait`, `usePortrait`,
`loadFactionAccent`), `frontend/src/styles/rawColourBaseline.json` (9 entries removed: no raw colours left there), `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md`.

QA: `tsc` clean, `eslint` clean, vitest 54 files / 465 tests passed, `src/styles` again after the baseline change 68 passed, `npm run build` passed.

Looked at in the open page: Last Bastion, Winnu (one planet), Sardakk, Saar (a game with PAX cards); with the faction swapped in the answer of the server: Hacan (three planets, black
player), Xxcha (black), The Nomad (five leaders, white), a faction without its own portrait (the hero's picture, 1920x1080, yellow). The board ends at 1107-1162 of 1440 px; no box
overflows. Changing between all six players: portrait, planets and colour are there on the first frame.

Not done or not checked:

- The Saar rocks and the Last Bastion station are still cut as circles, with a name plate visible on the station: T-0919.
- The final set of shots. No Playwright suite (as ordered). A Discordant Stars faction was not opened. The emblem-only case is covered by a test, not by a look.
- A faction without its own portrait file still asks for up to four names that do not exist before the hero's picture is taken (nothing broken is shown). No faction of the
  official sources is in this case.
- In the dev server the first frame after a change of player came after 110-290 ms. There is no number from before to compare with.

For the user in the morning (the other good solution):

- The lines of ordinary unit boxes are steel, as on the reference, so that an upgraded unit stands out in the player's colour. The other way was every box in the player's colour:
  more of a mood, but upgrades were hard to see. One line: `--line` in `.box`, `SheetUnit.module.css`.

Open the page (own ports, a copy of a save), in the worktree: `node scripts/ui_refactor_dev.mjs late6 --port=5318 --no-bots`, then `http://127.0.0.1:5318/game`, page **Player**. For the Saar:
`node scripts/ui_refactor_dev.mjs action --port=5319 --no-bots`, `http://127.0.0.1:5319/game`.

### Attempt 2 - reviews

Only the loading code, tests and one line of `STYLE.md`; the look is untouched. Still waiting for T-0919.

1. **Failures are forgotten.** `loadOnce` in `FactionBackdrop.tsx` drops a failed or thrown load, so the next mount tries again. No loop while the page is open: the loads hang on text (the list of
   addresses, the list of seats), not on arrays that are new after every move. A hero's picture or an emblem that did load counts as success: if a faction's own portrait is briefly unavailable,
   the stand-in stays until the page is reloaded.
2. **One load at a time**, the same helper for portraits and accents.
3. **`PortraitArt.image` deleted.** Measured in Chromium with the picture held and not held, garbage collection forced before every change of player: in both cases the portrait was complete on the
   first frame for five of five players, without a new request.
4. **The key is the list of addresses**, so the leaders count. Pictures are kept by address: a call without leaders may show the emblem, and the hero's picture takes over once it is loaded.
5. **`rim`** is divided by the number of pixels really counted, `2 * (w + h) - 4`; a full picture gives exactly 1.
6. Tests: nine new ones in `BoardScene.test.tsx`, `PlayerBoard.test.tsx`, `PlayerTab.test.tsx`, `FactionBackdrop.test.tsx`.
7. `STYLE.md` names `--t`.

Not done: the smaller cloud mask (optional). I did not measure whether it would open faster, and the computer was busy. The chain of names that do not exist stays, as ordered.

### Anti-vacuity

One production change taken back at a time, the four test files run, the file restored. Baseline 33 passed.

| Taken back | Fails |
|---|---|
| failures kept | "asks again after a failure on the next mount...", "forgets a failure: the next mount tries again" |
| no shared load for accents | "asks once however many scenes want it at the same time" |
| key without leaders | "finds the hero's picture also when the faction was first asked for without leaders", "draws only a portrait that exists" |
| old denominator of `rim` | "tells a cut-out figure from a picture with its own background" |
| always `figure`, or always `picture` | the same test, both ways |
| PlayerTab does not load portraits ahead | "asks for every seat's portrait when it opens and shows it on the first render after a change" |
| PlayerTab loads again on every new array | "does not ask for a missing portrait again on fresh game data" |
| loaded art not announced | "starts with the default and takes the colour of the icon once it is loaded" and five more |
| no `data-crowded`, or one card per slot | "gives each of The Nomad's five leaders its own card" |

QA: `tsc` clean, `eslint` clean on `src/domains/player` and `src/domains/setup`, vitest `src/domains/player src/domains/setup src/styles` 54 files / 474 tests passed. After that run one line of
`BoardScene.test.tsx` changed for `eslint` (how the canvas is stubbed); that file was run again. Skipped: `npm run build` (not in this round's QA), Playwright, final shots.

### Attempt 3 - planets and final shots

- `Globe` in `PT/board/BoardScene.tsx` draws with the shared `PlanetCutout` of `frontend/src/shared/ui/PlanetGlobe` (the part of `PlanetGlobe` without a name for screen readers: the scene is
  decoration) and gives it its own shade, so the light still comes from the figure. Nothing is missing in `PlanetGlobe`; it is unchanged. It takes pixels, so it is drawn at a radius of 100 px and
  scaled in css to its place.
- A planet with its own outline hangs higher than a round one. At the old place the Cruiser box hid most of Ragh and nearly the whole station.
- Seen in the open page: both Saar rocks, Ordinian with the Revelation station, three round planets (Hacan). No piece of tile and no name plate around them.
- New test in `BoardScene.test.tsx`: the Saar has two outlines, Hacan none, the Last Bastion one of each.
- This closes "Not done" of the first round about the Saar, the station and the final shots. The stand-in portrait stays until a reload, as decided.

Final shots, real saves without swapped data, in `frontend/test-results/T-0918/` (ignored by git):

| File | Shows |
|---|---|
| `1-saar-2560.png` | the two rocks, locked War Sun, a game with PAX cards |
| `2-last-bastion-upgraded-2560.png` | the station, Cruiser II and Infantry II upgraded, locked War Sun |
| `3-xxcha-exhausted-agent-2560.png` | exhausted agent, two round planets, blue player |
| `4-winnu-one-planet-2560.png` | one planet, purple player |
| `5-sardakk-yellow-2560.png` | yellow player |
| `6-jol-nar-cards-below-2560.png` | technologies, cards and the advisor below the board |
| `7-last-bastion-1920.png` | 1920x1080, the tallest board of these saves |

At 2560x1440 the board ends at 1107-1162 of 1440 px. At 1920x1080 no boxes overlap; the tallest board ends at 1112 of 1080 px, so its lowest edge needs a short scroll, and the wing of the
Last Bastion's figure covers a part of the station there.

QA, once, on the final code: `tsc` clean, `eslint` clean, vitest 54 files / 477 tests passed, `npm run build` passed. Skipped: Playwright (as ordered). Dev servers stopped.

### Closing (orchestrator, 2026-12-25)

- Opus shot check: OK (`frontend/test-results/T-0918/1`, `2`, `3`, `6` at 2560x1440 and `7` at 1920x1080; `4` and `5` not opened). At 1920x1080 the tallest board (Last Bastion) ends 32 px below the screen.
- Reviews on Muse Ember: round 1 both CHANGES_REQUESTED (a portrait that failed once was forgotten for the whole session, tests), round 2 both APPROVE.
- QA: tsc, eslint clean, vitest 477 passed (player, setup, styles), build OK. Not run: Playwright.
- Night run: the user has not accepted the page yet (morning of 2026-12-26). Open choice: steel or player-coloured lines of ordinary unit boxes.
