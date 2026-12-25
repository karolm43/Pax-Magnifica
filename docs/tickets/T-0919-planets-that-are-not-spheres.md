---
id: T-0919
title: Planets that are not spheres and space stations are cut out along their real shape
status: done
owner: builder
scope: frontend
created: 2026-12-25
---

## Goal

Wherever the game shows a planet cut out of its tile, the player sees the whole planet or station in its own shape: the two rocks of the Saar as rocks, a space station as a station, without a piece of tile, a label or a number around it.

## Context

- The user (2026-12-25): "niektóre planety są nie do końca sferami, więc jak je wycinamy to dziwnie wygląda, widać to w Saar, ale też przy stacjach kosmicznych, gdzie jest to już w ogóle zepsute, a przyda się to tu i w innych miejscach".
- **Why**: `frontend/src/entities/lookup/planetTileArt.ts` knows only a centre and a radius (60 px, or `frontend/src/entities/data/planetArtRadius.json` for 14 large ones), and everybody who uses it cuts a circle.
- **Who uses it**: the opening story (`frontend/src/domains/setup/GameIntro.tsx` `PlanetGlobe`, through `homePlanetArt` in `frontend/src/domains/setup/introDossier.ts`), the invasion (`frontend/src/domains/invasion/InvasionFx.tsx` `globeSurface`,
  `globeShade`, `dome`; `InvasionPlanetCard.tsx`), the planet cards (`frontend/src/domains/player/components/PlanetCard/planetTileBackground.ts`), and soon the Player page (T-0918, home planets behind the portrait).
- **Contact sheets of all 147 planets with a tile** (official sources; left as the game cuts it, right the tile around it): `C:\Users\Karol\Desktop\Pax Magnifica\fuzz_reports\ui-refactor\planets\sheet0.png`, `sheet1.png`, `sheet2.png`; the script
  that made them is `sheet.py` beside them. The director's reading:

| Group | Planets | What is wrong |
|---|---|---|
| Space stations | `oluzstation`, `tsionstation`, `revelation`, `thewatchtower` | a round window onto the tile: cut-off towers, stars, neighbouring planet, the name plate |
| Not round | `lisisii` and `ragh` (Saar), `neutera` (New Terra), `phlegethon` | background in the corners of the circle, or a part of the rock is missing |
| Shape without a clear edge | `thedark`, `creuss`, `acheron`, `cormund`, `lethe`, `ahkcreuxx`, `elnath` | judge each one: some look fine as a circle, `thedark` shows its name plate |
| Wrong radius or centre | `ordinianc4`, `zohbat` | the number or the name plate is inside the circle |

- PAX planets are not on the sheets: check them too (sources in `src/core/sources.py`).
- Pictures are never committed (they live outside the repository), data about them is: `planetArtRadius.json` from `scripts/measure_planet_radius.py`, `frontend/src/entities/geometry/tileOutlines.generated.ts` from `scripts/gen_tile_outlines.py`. Do the same here: the outline of each
  odd planet, in the pixels of its tile, as data in the repository. An outline may be corrected by hand; the script must not overwrite such a correction.
- Round planets stay exactly as they are.

## Steps

1. `+scripts/gen_planet_outlines.py` finds the shape of the odd planets and stations and writes `+frontend/src/entities/data/planetOutlines.json`. It also makes a contact sheet like the one above. Look at the sheet and correct until every shape is right; thin masts of a station may
   have a soft edge.
2. `planetTileArt.ts`: the art of a planet also says its outline and the box around it. One shared way to draw a cut-out planet (`+frontend/src/shared/ui/PlanetGlobe/PlanetGlobe.tsx`), a circle for round ones, used by the opening story and the invasion.
3. Light and shadow of the globe follow the shape. The shield dome in the invasion stays round and covers the whole planet. A tall station fits into the same space as a globe, not cut.
4. Radius and centre of `ordinianc4` and `zohbat`.
5. Planet cards: look at the odd ones once and correct only what is cut badly.
6. Tests: a round planet gives the same result as before; an odd one gives its outline inside its tile; every station of the official sources has an outline (a new station without one fails the test); art missing on disk still falls back as today.
7. The final contact sheet, before and after, only of the odd planets: `fuzz_reports/ui-refactor/planets/after.png` in the main folder.

## Done when

- On the final sheet no odd planet shows background, a name plate, a number or a neighbour, and none is missing a part.
- The opening story shows the Saar and Last Bastion homes in their own shapes; an invasion of Lisis II and of New Terra shows a rock with its light, and strikes still hit it.
- Round planets are unchanged.
- No picture is added to the repository.
- `## Result` lists every planet that got an outline, and those left as a circle on purpose.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/entities/lookup src/shared/ui src/domains/setup src/domains/invasion src/domains/player/components/PlanetCard
npx vitest --run src/entities src/shared/ui src/domains/setup src/domains/invasion src/domains/player/components/PlanetCard src/styles
npm run build
cd ..
uv run ruff check scripts
```

## Out of scope

- The tiles on the map.
- Planets without a tile (Thunder's Edge, Avernus, Custodia Vigilia, the Lost Station token and others): they keep what they show today; list what that is in `## Result`.
- The Player page itself (T-0918).

## Result

### Risks (written before the frontend code)

| What can break | Test |
|---|---|
| A round planet changes its crop, size or place | `planetTileArt.test.ts` "keeps a regular tile's frame as before" (old, untouched), "leaves every official round planet as it was"; `PlanetGlobe.test.tsx` round case |
| An outline leaves its tile or its globe, so something is cut | `planetTileArt.test.ts` "keeps every outline inside its tile and its globe" |
| A new official station without an outline | `planetTileArt.test.ts` "has an outline for every official space station" |
| Strikes miss a shape narrower or lower than a globe | `planetStrikes.test.ts` "hits ... itself from every place" (all 10 shapes) and "passes a thin arm" |
| Strikes on a round planet move | `planetStrikes.test.ts` "keeps the path to a round planet" |
| Fire of a hit shows in the empty space around a rock | `InvasionPlanetCard.test.tsx` "cuts the hits to the shape" |
| The dome is cut by the outline | `InvasionPlanetCard.test.tsx` "keeps the shield dome round" |
| Tile image missing on disk | `GameIntro.test.tsx` image failure case (old) and "drops a failed shaped planet" |
| PAX planets are not in the static table, only in the variant payload | `planetTileArt.test.ts` "corrects the centre of a PAX planet", "corrects exactly the PAX planets with a tile" |
| Hand-made outlines are lost at the next run of the script | no unit test (needs the pictures and OpenCV): the script was run twice and the file compared, see QA |
| Save and load, bots, hidden information, two uses in a row | not touched: drawing only, no state |

### What was done

- **Own outline (10, all official)**: Oluz Station, Tsion Station, Revelation, The Watchtower, Lisis II, Ragh, New Terra (`neutera`), Phlegethon, Acheron, El'nath.
  By hand or corrected by hand (`"hand": true`): the four stations, Ragh, Acheron, El'nath. The rest comes straight from the script.
- **Circle with a corrected centre or radius, official (3)**: Zohbat, Ordinian Rex, The Dark (a nebula without an edge: a circle on the vortex, clear of the numbers and the plate).
- **Circle with a corrected centre or radius, PAX (all 27)**: their tile data has one rounded centre per layout, up to 11 px off, so numbers showed at the rim; Echo, Prism, Silence and Tarrock are large planets
  and showed only their middle. No PAX planet needs an outline.
- **Left as a circle on purpose**: Creuss, Ahk Creuxx, Lethe, Cormund (a round body, the rest is effects around it). All other official planets are untouched.
- The name plate covers the foot of The Watchtower and the root ends of Oluz Station on the tile, so both end just above the plate. Badges that lie on a rock leave a small notch (Lisis II, New Terra).
- `PlanetGlobe` / `PlanetCutout` draw the planet in the opening story and the invasion. A shape is scaled so that its furthest point touches the globe circle: a tall station fits whole, the round dome covers it.
  Light, shadow, glow and the fire of hits follow the outline; bombardment, Space Cannon Defense shots and the landing height use its real surface.
- Planet cards: looked at before and after; only the corrected centre changes them (better for Revelation and Zohbat), `planetTileBackground.ts` needed no change.
- Planets without a tile (Thunder's Edge, Avernus, Custodia Vigilia, Mirage, the Lost Station, the oceans, Triad and others): no picture, as before. The invasion shows the CSS globe in the colour of the planet type, the opening story leaves them out,
  the card has no background picture.

### Changed files

`+scripts/gen_planet_outlines.py`, `+frontend/src/entities/data/planetOutlines.json`, `frontend/src/entities/lookup/planetTileArt.ts` and its test,
`+frontend/src/shared/ui/PlanetGlobe/{PlanetGlobe.tsx,PlanetGlobe.module.css,shapeClip.ts,index.ts,PlanetGlobe.test.tsx}`, `frontend/src/domains/setup/GameIntro.{tsx,module.css,test.tsx}`,
`frontend/src/domains/invasion/{InvasionFx.tsx,InvasionPlanetCard.tsx,InvasionPlanetCard.test.tsx}`, `+frontend/src/domains/invasion/planetStrikes.test.ts`. No picture in the repository.

### QA

- `tsc`: no errors. `eslint` (ticket paths): no issues. `vitest` (ticket paths): 98 files, 855 tests passed. `npm run build`: built. `uv run ruff check scripts`: passed.
- The script run twice gives an identical file, hand-made entries included.
- Contact sheet `fuzz_reports/ui-refactor/planets/after.png` (main folder): opened and checked, with enlarged views of all 10 outlines. The real style sheets on a static page in headless Edge: 10 shapes, a round planet and Zohbat, with and without the dome.
- Skipped: Playwright and full pytest (brief), backend tests (no change in `src/`). The live opening story and invasion windows were not opened, and the strike animation was checked by its geometry only.

### Anti-vacuity

Each change was switched off by editing the file, then restored:

| Switched off | Failing tests | Assertion |
|---|---|---|
| Outlines in `getPlanetTileArt` | 20 | `oluzstation: expected undefined to be defined` |
| Circle corrections | 2 (Zohbat / Ordinian, PAX centre) | `expected 40.71854614300466 to be greater than 54`; `expected { x: 135, y: 85 } to deeply equal { x: 137, y: 92 }` |
| Shape in `shellPath` | 3 (`planetStrikes.test.ts`) | `-125: expected false to be true` |
| Cut of the hits | 1 | `expected [] to have a length of 1 but got +0` |
| Cut of the light | 3 | `expected [ Array(1) ] to have a length of 2 but got 1` |

Restored: 48 of 48 passed.

### Open points

- `planetArtRadius.json` still holds the wrong measured radii of Ordinian Rex, Revelation, The Dark and The Watchtower: `measure_planet_radius.py` writes them, and `planetOutlines.json` now goes before them.
- Another solution for the shapes: masks as pictures with soft edges. Not taken: pictures do not go to the repository, and a polygon is easy to correct by hand.

### Attempt 2 - reviews

1. **Hits on thin parts**: a shot aims at the highest part at least 12 px thick with 4 px of room on both sides, or at the nearest such place. Bombardment and Space Cannon Defense share it.
   `planetStrikes.test.ts` checks all 10 outlines from 321 ship places each (-160 to 160 px), and 40 guns per shape; a made-up shape checks a thin arm.
2. **Pods**: on a shaped planet every pod has its own `--land-y`, the surface in its own column. Beside the shape it takes the height of the nearest surface: it still falls straight down, as beside a round globe. Round planets keep the common height.
3. **Clip polygon**: `PlanetGlobe.test.tsx` pins the first point of Lisis II (`33.3px 21.6px`).
4. **Stations**: every official station must have an outline; the only named exception is `loststation`, and the test also checks that it is the only one without a tile.
5. **Circles**: all 30 lie inside their tile, and the keys are exactly the PAX planets of `pax.json` with a tile plus `ordinianc4`, `thedark`, `zohbat`. The PAX entries are read from `assets/planets`.
   Search window widened from 10 x 14 to 16 x 22 px: no circle moved. Zohbat stays at (206, 203), now well inside the window.
6. **Dead `.globeArt`** removed, the comment above it corrected.
7. **Script**: `HAND_ONLY` names Revelation, Tsion Station and The Dark. If one is missing, or a hand entry has no guide, the script stops with a message and writes nothing
   (tried by deleting `thedark`: exit 1, file untouched; the second case was not run). Two runs give the same file, equal to the one from attempt 1.
8. **Last Bastion** in the opening story: Ordinian as a circle, Revelation in its own shape.

QA: `tsc`, `eslint` (changed folders), `ruff check scripts`: clean. `npm run build`: built. `vitest` over `entities/lookup`, `PlanetGlobe`, `invasion`, `GameIntro`, `introDossier`, `styles`: 234 of 235 passed; the one failure was
a bound one step too strict in the new thin-arm test. It was corrected and only `planetStrikes.test.ts` run again: 34 passed. Skipped: full vitest, Playwright, pytest (brief). The animation was not watched in a live window.

Anti-vacuity (switched off by editing the file, then restored; 69 of 69 passed after it, before the thin-arm test was added):

| Switched off | Failing tests | Assertion |
|---|---|---|
| Thickness of the target | 1 (thin arm) | `expected 31 to be greater than 60` |
| Room at the sides of the target | 8 | `expected [ -37, -36, 52, 53 ] to deeply equal []` |
| Height per pod | 11 | `pod at 43: expected false to be true` |
| x and y in the clip swapped | 1 | `expected 'polygon(21.6px 33.3px, ...' to contain 'polygon(33.3px 21.6px,'` |
| Tile lookup of Tsion Station | station test and others | `tsionstation: expected undefined to be defined` |
| One PAX circle removed | 2 | key lists differ |
| Circle outside its tile | 1 | `nairb: expected 339 to be less than or equal to 299` |
| Outline of Revelation removed | 7, the Last Bastion test among them | - |

The thickness rule changes nothing for today's 10 shapes; it guards a new outline with a thin arm.

### Closing (orchestrator, 2026-12-25)

- Shot check: the contact sheet `fuzz_reports/ui-refactor/planets/after.png` is right; nobody has watched the invasion animation in a live window yet.
- Reviews on Muse Ember: round 1 both CHANGES_REQUESTED (strikes beside The Watchtower, landing height), round 2 both APPROVE.
- QA on the code merged with T-0841: full pytest 13262 passed; vitest 4697 passed, one timeout in `manoeuvres.test.ts` under load that passes alone (27 of 27), two fx files that do not load in a worktree (line endings); tsc, eslint, ruff, mypy clean, build OK; the script gives the same file again. Not run: Playwright.
