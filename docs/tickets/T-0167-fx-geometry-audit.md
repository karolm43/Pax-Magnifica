---
id: T-0167
title: Geometry audit - find every unit effect that starts off its ship or shows a hard-edged box
status: done
owner: builder
scope: frontend
created: 2026-12-07
---

## Goal

A script measures, for every `/dev/units` preview, where each effect is drawn relative to the unit that owns it,
and lists the ones that are off: shots that leave from empty space instead of the hull, entrance parts drawn
beside the ship, auras not centred on the sprite, and rectangular boxes that show a hard edge. The orchestrator
turns the list into fix tickets instead of eyeballing 96 contact sheets.

## Context

- User report 2026-12-07 (verbatim, `docs/ANIMATIONS_FEEDBACK.md`): "war sun muaat jak wchodzi to widać kwadrat
  animacji jak się odcina i przy II odpala się animacja gdzie indziej; ... np. cruisery mają popsutą animację".
- Confirmed by the orchestrator on zoomed frames (`frontend/test-results/audit-2026-12-07/`, made with the
  `zoom.cjs` there):
  - `pws2-entry.png` (Prototype War Sun II entrance, `view=heavy&unit=pws&version=2&entry=1`): the sprite is
    revealed inside a hard-edged rectangle with a pale backdrop (3.7-6.0 s); the II gantry struts and slag drops
    appear ~150 px left of the sun; the corona is not centred on the sprite.
  - `ca-se2-salvo.png` (Saturn Engine II salvo, `view=cruiser&unit=se&version=2`): beams start from points in empty
    space beside or ahead of the hulls, not from the ship; a stray round glow sits under the top ship the whole time.
- Data available: ships carry `data-ship-base`, `data-ship-side`, faction attributes (`data-exo`, `data-proto`,
  `data-ca`, `data-dd`, `data-cv`, `data-hcf`, ...); volley bolts are `.beam` / `.muzzle` / `.impact` elements in
  the volley layer (`BattleVolley.tsx`), entrance parts are `::before/::after` of `.exoFx`, `.pwsFx`, `.cvFx`,
  `.hcfFx`, ... (`BattleOverlay.module.css`), plus `.corona`, `.pwsContain`. Pseudo-elements have no DOM box:
  read them via `getComputedStyle(el, "::before")` geometry or temporarily measure through
  `el.getBoundingClientRect()` of the host plus computed `left/top/width/height/transform`.
- Reuse the T-0163 tooling (`frontend/scripts/fx-sheets.mjs`: view list from `UNIT_VIEWS`, server setup).

## Steps

1. `frontend/scripts/fx-geometry.mjs` (`npm run fx:geometry`): for every `UNIT_VIEWS` battle view x version x mode,
   sample every 100 ms (salvo 0-4000, entrance 0-6000 / 11000 with a war sun) and record:
   a. each `.beam` / `.muzzle` at its first visible frame: distance from its start point to the nearest shooter hull
      box of the firing side (the bolt's `baseType` / faction attributes tell which); flag > 24 px outside the box;
   b. each entrance/aura part (`*Fx` hosts and their pseudo-elements, `.corona`, `.pwsContain`): centre offset from
      its ship's sprite centre, flag > 20 % of the sprite size unless the ticket of that unit states the offset is
      intended (list such exceptions in the script with the ticket id);
   c. hard-edged boxes: any element or pseudo-element inside a ship that is visible (opacity > 0.05) and has a
      non-transparent background or `backdrop-filter`/`filter` while `border-radius` is 0 and no `mask`/
      `clip-path` softens it; also hosts with `overflow: hidden` or `clip-path: inset(...)` whose clip cuts a
      visible child (child box extends past the clip) - report element, view, time;
   d. stray persistent elements: visible effect elements present on > 90 % of frames whose centre is not within
      a ship box (like the glow under the Saturn Engine).
2. Output `frontend/test-results/fx-geometry/report.md` (one table per view: time, unit, element, problem, numbers)
   and `report.json`. Run it once on the current tree (own servers 8167 / 5367, stop afterwards).
3. A vitest guard that the script's view list equals `UNIT_VIEWS` (reuse T-0163's).

## Done when

- `npm run fx:geometry` produces the report; the two confirmed defects above appear in it (proof the checks work);
  `## Result` summarises the counts per view.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages
npx vitest --run src/pages
```

## Out of scope

- Fixing any effect (fix tickets follow from the report); `frontend/src/domains/**`; committing the output.

## Result

### Changed files

- `frontend/scripts/fx-geometry.mjs` (new) — samples the live DOM of every `/dev/units` battle preview at
  10 Hz (salvo 0-4000 ms, entrance 0-6000 ms, 0-11000 ms when a row holds `[data-base="ws"]`), reusing
  `fx-sheets.mjs` for the preview list (`UNIT_VIEWS`), the URL and the ready signal (`[data-frozen]`).
  Per sample it records ships (`[data-ship-base]` with the `.hull` box, the `unit-sprite` box and every
  `data-*` attribute), effect hosts (`*Fx`, `.corona`, `.coronaRing`, `.pwsContain` plus glow-class parts)
  with their visible `::before`/`::after` boxes, painted squares, clipping hosts with their children, and the
  volley layer's `.beam`/`.muzzle`/`impact` bolts (a beam's start is its untransformed rod origin: `.beam`
  rotates about `0 0`, so `offsetLeft/offsetTop` *is* the muzzle point). Verdicts are computed in Node:
  - **off-hull shot** — a beam/muzzle visible for the first time whose start is > 24 px outside the nearest
    hull of the *firing* side (ships carrying the same faction attribute, e.g. `data-ca="se:2"`);
  - **off-centre part** — an `*Fx`/corona/pwsContain host or visible pseudo whose centre is > 20 % of the
    sprite size from the sprite centre (an `INTENDED_OFFSETS` list with ticket ids exempts by design);
  - **hard edge** — a painted square box (opaque ≥ 0.3 alpha, square corners, no mask) or a clip
    (`overflow: hidden`, `clip-path: inset(...)`) that cuts > 2 px off a visible child;
  - **stray glow** — a glow-class part visible on > 90 % of the frames whose centre is outside every hull.
  Writes `frontend/test-results/fx-geometry/report.md` (one table per preview: time span, count, unit, element,
  numbers) and `report.json`; `--only/--version/--mode/--raw` for one preview and for keeping samples.
- `frontend/scripts/fx-geometry.d.mts` (new) — declarations for the ESM tool so the TypeScript guard can
  import its pure checks.
- `frontend/src/pages/fxGeometryViews.test.ts` (new) — guard: the sampled list equals `UNIT_VIEWS` (via the
  T-0163 reader), the plan covers every view and mode, and the four rules: hull distance/tolerance, the 20 %
  sprite offset, `inset(...)` → box, child overflow, firing-side matching.
- `frontend/package.json` — `"fx:geometry": "node scripts/fx-geometry.mjs"`.
- `docs/tickets/T-0167-fx-geometry-audit.md` — this Result.

Output (not committed; `frontend/.gitignore` has `/test-results`): `frontend/test-results/fx-geometry/`
(`report.md` 25 kB, `report.json` 40 kB).

### The run

Live tree, own servers (`e2e_server.py --port 8167`, `vite --port 5367`), both stopped afterwards:
`node scripts/fx-geometry.mjs --base http://127.0.0.1:5367`. **5.1 min**, 53 previews (the in-flight
`death` view had appeared in `UNIT_VIEWS` by then; it samples clean), **78 finding groups**: 26 off-hull,
42 off-centre, 10 hard edge, 0 stray glow.

Per view (`report.md` has one table each):

| view | off-hull | off-centre | hard edge |
| --- | --- | --- | --- |
| battle-II-salvo | 3 | 0 | 0 |
| ground-I-salvo | 2 | 0 | 0 |
| ground-I-entry / -II-salvo / -II-entry | 0/2/0 | 6/6/6 | 0 |
| destroyer-I-salvo, destroyer-II-salvo | 2, 2 | 0 | 0 |
| cruiser-I-salvo, cruiser-II-salvo | 1, 3 | 0 | 0 |
| titan-II-salvo / -II-entry | 1 / 0 | 2 / 2 | 0 |
| all144-I-salvo / -II-salvo / -II-entry | 1 / 1 / 0 | 0 / 2 / 2 | 0 |
| heavy-I-entry / -II-entry | 0 | 3 / 5 | 3 / 3 |
| all145-I-entry / -II-entry | 0 | 3 / 5 | 2 / 2 |
| cvhcf-II-salvo | 2 | 0 | 0 |
| all146-II-salvo | 6 | 0 | 0 |

The other 33 previews (map, flight, dock, cannon, light salvo views, `death`) are clean.

**Both confirmed defects are in the report.**

`cruiser-II-salvo` (Saturn Engine II salvo):
```
0    r0:cruiser-1@left  beam [laser ca=se:2 hit off-hull]  starts 74 px outside the nearest left hull (464,229)
0    r0:cruiser-1@left  muzzle [ca=se:2]                  starts 35 px outside the nearest left hull (425,229)
304  r0:cruiser-2@left  muzzle [ca=se:2]                  starts 40 px outside the nearest left hull (316,300)
```

`heavy-II-entry` (Prototype War Sun II entrance):
```
3003-5611  r1:warsun-0@left  corona        off-centre 93 px right of the sprite (limit 17 x 20)
3003-5611  r1:warsun-0@left  pwsContain    off-centre 93 px right of the sprite
3411-9004  r0/r1 warsun      emerge > shipSprite  clip cuts 104 px off a visible child
                                               (inset(0px 0px 0px 91.2%)) -> the hard rectangle
4114-5117  r1:warsun-0@left  pwsFx         off-centre 61 px left of the sprite  (gantry/slag)
4114-5117  r1:warsun-0@left  pwsFx::after  off-centre 61 px left / 13 px down
4114-4208  r1:warsun-0@left  pwsFx::before off-centre 22 px left
```
The root cause of the sprite offset is visible in the numbers: the sprite is drawn ~51 px left of the hull box
inside `[data-proto="2"]`, so every hull-centred part (corona, `pwsContain`, `pwsFx`) measures off *the sprite*.

Three findings worth their own fix tickets, all new:

- `all146-II-salvo`: an HCF II beam starts at (369,100) while its fighter's hull is at (1242,185) - 876 px away,
  i.e. mirrored to the wrong half of the field (6 groups: carrier and fighter beams/muzzles).
- `battle-II-salvo`: the Super Dreadnought's muzzle starts 55 px outside its hull (224,578), its beam 41 px.
- `all146-II-salvo` / `cvhcf-II-salvo`: Advanced Carrier beams labelled `off-hull` start 57-59 px off the hull.

### QA

- `npx tsc --noEmit -p tsconfig.app.json` — **exit 0**.
- `npx eslint src/pages` — **exit 0** (`node_modules/.bin/eslint.cmd`; bare `npx eslint` sometimes aborts with
  "could not determine executable to run"). Note the repo config only matches `**/*.{ts,tsx}`, so the two
  `.mjs` tools themselves are not linted.
- `npx vitest --run src/pages` — **51 tests / 6 files passed** (`fxGeometryViews.test.ts` 10/10).

### Caveats / open questions

- **Stray glow reported 0.** The rule (visible on > 90 % of the frames, centre outside every hull) found no
  candidate on this tree. The Saturn Engine's round aura is `caFx::after`, which *is* visible on every frame
  but sits on the sprite centre, so by the ticket's wording it is not "stray"; its beams are what the report
  flags. Say the word and the rule can widen to "visible on every frame with no animation" (which would catch
  that aura) - it needs a new ticket because it changes the definition.
- Relay/strafe bolts (`data-off-hull`, `data-strafe`) are flagged like any other off-hull shot but the report
  names the flag, so they can be triaged as "by design" without opening the frames.
- The two servers ran while other workers edited `src/domains/battle` and
  `src/pages/DevUnitHardwarePage.tsx`: Vite logged transient parse errors and one page reload at 10:32, before
  this run started (10:46-10:52). The run itself loaded 53 previews without an error, but a view or effect
  added after it is not covered.
- Thresholds are the ticket's: 24 px off-hull, 20 % of the sprite for parts. For small sprites (infantry,
  35-40 px) 20 % is 7-8 px, so the six `infFx::after` rows (dust puff 16-21 px above/below the sprite) are
  borderline by design, not necessarily defects.

