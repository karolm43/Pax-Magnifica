---
id: T-0919
title: Planets that are not spheres and space stations are cut out along their real shape
status: open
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
