---
id: T-0157
title: /dev index - one clickable menu for every animation preview, no URLs to remember
status: done
owner: builder
scope: frontend
created: 2026-12-07
---

## Goal

The user opens `http://localhost:5173/dev` and sees one menu of every animation preview: the faction-animation
catalogue, every faction-unit view (battle, entrance, map flight, map rest; version I / II) and every battle-window
scene. One click opens the preview; nobody has to know or type query parameters. Every preview page has a way
back to the menu.

## Context

- User request 2026-12-07: "see all the animations in the game without replaying the states (adding technologies,
  etc.) ... make it so no addresses are needed".
- Dev routes (dev-only, `import.meta.env.DEV`): `frontend/src/main.tsx:61-87` - `/dev/ui`, `/dev/fx`,
  `/dev/units`, `/dev/scene-fx`.
- `frontend/src/pages/DevUnitHardwarePage.tsx`: `view` param (default `battle`, line ~986), branches at
  ~1032-1091: `map`, `flight`, `battle`, `ground`, `destroyer`, `ddflight`, `dock`, `dockflight`, `cruiser`,
  `titan`, `all144`, `caflight`, `cannon`, `heavy`, `all145`, `heavyflight`, `heavyrest`; extra params used by
  those views: `version=1|2`, `entry=1`, `unit=...`, `side=...`, `zoom`, `at=<ms>`. Read the page header comment
  and each view's own params; T-0141..T-0145 `## Result` sections list them too.
- `frontend/src/pages/DevSceneFxPage.tsx`: `show` param (default `galvanize`): `galvanize`, `galvanize-space`,
  `proxima` (+ own/opponent param - read the page), `alraith`.
- `frontend/src/pages/DevFxPage.tsx`: `/dev/fx` already is a catalogue with its own list; just link to it.
- Reuse the design system `frontend/src/ds/` and large clickable chips (AGENTS.md frontend conventions).

## Steps

1. Single source of truth for the views: export a typed list of the unit views from `DevUnitHardwarePage.tsx`
   (id, short English label, which params apply: version I/II, entry, unit choices) and of the scenes from
   `DevSceneFxPage.tsx`. The pages keep reading `view` / `show` as today.
2. New `frontend/src/pages/DevIndexPage.tsx` at route `/dev` (dev-only, in the same `devRoutes` block): groups
   "Faction animations" (link to `/dev/fx`), "Faction units" (one card per view; chips for I / II, "entrance",
   unit choice where the view has one), "Battle scenes" (one card per scene, own/opponent where it applies),
   "UI" (`/dev/ui`). Plain, readable layout; no new animation.
3. A small fixed "Back to /dev" link on `/dev/fx`, `/dev/units` and `/dev/scene-fx` (dev pages only).
4. `frontend/src/pages/DevIndexPage.test.tsx`: the menu renders a link for every exported view/scene with the
   right href; a guard test that parses `DevUnitHardwarePage.tsx` / `DevSceneFxPage.tsx` source for every
   `view === "<id>"` / `show === "<id>"` branch and fails if one is missing from the exported lists (so a new
   view from a future designer ticket cannot be forgotten).

## Done when

- `/dev` lists every preview; each link opens the right view; I/II and entrance chips work.
- Every dev preview page links back to `/dev`.
- The guard test fails when a view branch is not in the exported list.
- No change to any animation, battle or map component; the shipped build still has no `/dev*` routes.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/main.tsx
npx vitest --run src/pages
npm run build
```

## Out of scope

- Anything under `frontend/src/domains/**`, `frontend/src/shared/**`, `src/` (backend); any visual change of the
  animations themselves; new preview views.

## Result

### What the menu (`/dev`) shows

- **Faction animations** - one link to `/dev/fx` (its own catalogue already lists every faction animation).
- **Faction units** - one card per `UNIT_VIEWS` entry, 17 in total:
  `map` (Map at rest I and II), `flight` (Map flight: Super Dreadnought), `battle` (Space battle: L1Z1X
  dreadnought salvo), `ground` (Ground battle: faction infantry), `destroyer` (Space battle: faction
  destroyers), `ddflight` (Map flight: destroyers), `dock` (Space dock production), `dockflight` (Map flight:
  Floating Factory), `cruiser` (Space battle: faction cruisers), `titan` (Ground battle: Hel-Titan), `all144`
  (Stack: Saturn Engine, Corsair, Hel-Titan), `caflight` (Map flight: Saturn Engine and Corsair), `cannon`
  (Map Space Cannon: Hel-Titan), `heavy` (Space battle: heavy ships), `all145` (Stack: Exotrireme, Prototype
  War Sun, Super Dreadnought), `heavyflight` (Map flight: Exotrireme and war sun gates), `heavyrest` (Map at
  rest: heavy ships).
  Chips: `I` / `II` for battle, ground, destroyer, dock, cruiser, titan, all144, heavy, all145; `Entrance I` /
  `Entrance II` for battle, ground, destroyer, cruiser, titan, all144, heavy, all145 (dock has no arrival);
  `AFB` for destroyer; unit looks - ground (Letani Warrior, Crimson Legionnaire, Spec Ops, All looks),
  destroyer (Strike Wing Alpha, Exile, Linkship, All looks), dock (Floating Factory, Dimensional Tear,
  4X41C "Helios", All looks), cruiser (Saturn Engine, Corsair, All looks), heavy (Exotrireme, Prototype War
  Sun, All looks).
- **Battle scenes** - 4 cards from `SCENE_VIEWS`: `galvanize` (Galvanize rally: ground round),
  `galvanize-space` (space round), `proxima` (Proxima Targeting VI volley, with `Opponent` / `Own forces`),
  `alraith` (Al'raith Ix Ianovar: The Fracture).
- **UI** - one link to `/dev/ui`.

### Changed files

- `frontend/src/main.tsx` - `/dev` added to the `devRoutes` block (dev-only, before `/dev/ui`).
- `frontend/src/pages/DevUnitHardwarePage.tsx` - exported `UnitView` + `UNIT_VIEWS` (single source of truth;
  unit look labels derived from `INFANTRY`/`DESTROYERS`/`DOCKS`/`CRUISERS`/`HEAVY_SHIPS`, not a second list);
  `<DevBackLink />` on the page.
- `frontend/src/pages/DevSceneFxPage.tsx` - exported `SceneView` + `SCENE_VIEWS`; `<DevBackLink />`.
- `frontend/src/pages/DevFxPage.tsx` - `<DevBackLink />` only.
- `frontend/src/pages/DevIndexPage.tsx` (+ `DevIndexPage.module.css`) - the menu at `/dev`.
- `frontend/src/pages/DevBackLink.tsx` (+ `.module.css`) - the small fixed "Back to /dev" chip. A separate
  file so the preview pages do not import the index page back (the index reads their lists).
- `frontend/src/pages/DevIndexPage.test.tsx` - route menu tests + the guard.

No file under `domains/`, `shared/`, `src/` (backend), and no animation component was touched.

### QA (run in `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint src/pages src/main.tsx` - exit 0.
- `npx vitest --run src/pages` - 3 files, 25 tests passed (`DevIndexPage` 8, `DevFxPage` 8, `MainMenu` 9).
- `npm run build` - green, built in 2m 12s. Afterwards `dist/**/*.js` grepped for `Dev previews`, `/dev/units`,
  `Back to /dev`, `DevIndexPage`: no match, so the shipped bundle still has no `/dev*` routes.
- Guard proven to bite: a temporary `view === "guardprobe"` branch made the guard fail with
  `expected [ 'guardprobe' ] to deeply equal []`; the probe was removed and the suite is green again.

Skipped: none of the ticket's QA commands. Not done: a manual browser smoke of `/dev` (dev server not
started in this session); the route and every href are covered by the tests above.

### Open questions

- The `UnitView` model carries an `afb` flag beyond the ticket's "version, entry, unit choices", because
  `/dev/units?view=destroyer&afb=1` is a documented preview variant in the page header and would otherwise
  stay an address to remember. `side` (battle), `zoom` (map) and `at` are still not offered in the menu.

