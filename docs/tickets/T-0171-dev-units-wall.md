---
id: T-0171
title: /dev/units wall - every unit preview on one page, one below another, playing by itself
status: done
owner: builder
scope: frontend
created: 2026-12-07
---

## Goal

One page shows every unit animation from `/dev/units` stacked one below another, each one playing by itself, so
the user can scroll and catch a wrong animation at a glance instead of clicking through URLs.

## Context

- User (2026-12-07, chat, verbatim): "a nie dało by rady zrobić tych wszystkich animacji na 1 stornie bez
  klikania tak 1 pod drugą szybko by się wyłapało".
- `frontend/src/pages/DevUnitHardwarePage.tsx`: query-driven previews (`?view=...&version=1|2&entry=1`, doc
  comment at the top), the list of previews `UNIT_VIEWS` (~:1350, also read by `npm run fx:sheets` /
  `fx:geometry` - keep its shape), the view switch in `DevUnitHardwarePage()` (~:1402-1535) with `height` props
  (`100vh`, `50vh`, `33.3vh`). Tests `DevUnitHardwarePage.test.tsx`, `fxSheetsViews.test.ts`,
  `fxGeometryViews.test.ts`.
- Dev menu from T-0157 (`/dev` preview menu) - add a link there.
- This is a dev tool: plain layout, no new visual design. Performance matters: ~50 battle previews at once will
  choke the browser.

## Steps

1. Add `?view=wall` (or `/dev/units/wall`, whichever fits the routing) that renders every `UNIT_VIEWS` entry as a
   row: a label (view, version I/II, salvo or entry) and the preview at a fixed height (about 360 px), version I
   and II side by side when both exist.
2. Only rows on screen are mounted (IntersectionObserver, with a small margin); a row that scrolls into view
   starts its animation from 0 and replays by itself on a loop (salvo and entry each with their own length, small
   pause between loops). A row leaving the screen unmounts.
3. Filters at the top: salvo / entry / both, and a text filter on the label. A link "open alone" per row to the
   existing single-preview URL.
4. Reuse the existing preview components; do not change how any unit looks.
5. Tests (vitest, `getByRole`): every `UNIT_VIEWS` entry appears as a row label; only intersecting rows mount the
   preview (mock IntersectionObserver); filters narrow the rows; the dev menu links to the wall.

## Done when

- `/dev/units?view=wall` (or the chosen route) lists every unit preview, rows play by themselves when on screen,
  the page scrolls smoothly; QA green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages
npx vitest --run src/pages
```

## Out of scope

- Any unit's look or timing, `/dev/fx` heroes, `frontend/src/domains/**` (other workers are editing battle and
  hero files right now), backend.

## Result

**URL:** `/dev/units/wall` (dev only; linked from the "Faction units" section of `/dev`). Each row is the
existing `UnitPreview` of `/dev/units`, a text filter on the label and a phase filter (Both / Salvo / Entrance),
plus "open alone" links to the single-preview URLs.

- **Row model** (`wallRows`): one row per view × look × phase. A view with `?unit=` looks expands into one row
  per look (the `all` stack is skipped, every look gets its own row); a view with `?entry=` gets a salvo row and
  an entrance row; version I and II sit side by side in the same row. 56 rows today.
- **Mounting:** `IntersectionObserver` with `rootMargin: 400px 0px` mounts a row only while it intersects; a row
  that leaves is unmounted. The last measured height (ResizeObserver, guarded) becomes the off-screen
  placeholder, so scrolling does not jump.
- **Loop:** a mounted row gets a fresh arrival nonce every `SALVO_LOOP_MS = 4500` (a ~4 s salvo + pause) or
  `ENTRY_LOOP_MS = 11500` (the Prototype War Sun entrance is 10 s, per the page docs), remounting `UnitPreview`
  exactly like the page's Replay chip - the animation starts from 0 every loop.
- **Reuse:** the branch body of `/dev/units` was moved into `UnitPreview`; the single page renders the same
  component, so there is no second copy of any animation. `height`/`stackHeight` are new props (page passes no
  `stackHeight`, so its layout is unchanged; the wall uses `360px`). `UNIT_VIEWS` shape untouched
  (`fx:sheets` / `fx:geometry` tests still green).

Changed files:

- `frontend/src/pages/DevUnitWallPage.tsx` (new page)
- `frontend/src/pages/DevUnitWallPage.test.tsx` (new, 8 tests)
- `frontend/src/pages/DevUnitHardwarePage.tsx` (extracted/exported `UnitPreview`, `UnitPreviewParams`,
  `EntryNonceContext`, `nextMountKey`; optional `height` on `DeathView`; doc line)
- `frontend/src/pages/DevIndexPage.tsx` + `DevIndexPage.test.tsx` (wall link + test)
- `frontend/src/main.tsx` (`/dev/units/wall` in `devRoutes`)

QA (inside `frontend/`, this session):

- `npx tsc --noEmit -p tsconfig.app.json` - clean (exit 0; no errors from the parallel `src/domains` work at
  the time of the run).
- `npx eslint src/pages` - clean (exit 0).
- `npx vitest --run src/pages` - 7 files, 63 tests passed (wall file: 8).

Skipped checks:

- No live-browser pass (no e2e/browser QA in this ticket): the mount/loop/filter behaviour is covered with a
  mocked `IntersectionObserver` and fake timers, not with a real viewport.
- No `npm run build` (no import/asset/Vite change beyond a lazy route; tsc covers the graph).

Notes / open questions:

- Map and map-flight previews keep their natural canvas (320-900 px tall); only battle previews are clamped to
  the 360 px row frame. Stacked comparison views (`all144`-`all146`, death) become 2-3 × 360 px rows.
- Every entry loop remounts with a fresh arrival key, which appends to `sessionStorage["battle:arrived"]`
  (`BattleFleet` keeps seen arrivals for the tab). Dev-only and small, but it is unbounded for a long session.
- `frontend/src/pages/DevUnitHardwarePage.tsx` was edited concurrently by the T-0170 designer in this session
  (cruiser `side`); that hunk was preserved and is still in the file.

### Fix after the scroll report (2026-12-07)

User report: the wall could not be scrolled and the Super Dreadnought entrance kept covering the page.

**Cause.** `BattleView` (`?view=battle`) was the only battle preview without a sized, transformed wrapper: it
rendered `.overlay` from `BattleOverlay.module.css` (`position: fixed; inset: 0`) directly, so the page got it
from the viewport. On `/dev/units` (one preview, one viewport) that looked right; on the wall every mounted
`battle` row painted a viewport-sized fixed layer over the page, which also swallowed the wheel. The browser
pass also showed a second defect of the same root: inside a flex column the fixed overlay gives the column no
intrinsic width, so each battle collapsed to the caption's ~120 px instead of a 1100 px canvas.

**Fix.**

- `DevUnitHardwarePage.tsx` (minimal hook): `BattleView` takes an optional `height` (default `100vh`, so
  `/dev/units` is unchanged) and wraps its overlay in
  `position: relative; height; overflow: hidden; transform: translateZ(0)` - the containing block every other
  battle preview already had. `UnitPreview` passes the frame height to it. The T-0170 cruiser hunk is untouched.
- `DevUnitWallPage.tsx`: every preview sits in a `data-wall-frame` box with
  `position: relative; overflow: hidden; transform: translateZ(0); isolation: isolate`, and each version column
  states `minWidth: 1100` (`PREVIEW_WIDTH`) so a battle keeps its canvas width.
- New vitest `contains the fixed battle overlay inside the row, so the page still scrolls` asserts the frame
  styles, the 360 px sized wrapper around the overlay, and the column's canvas width.

**Real-browser verification** (Chromium via Playwright, `frontend/test-results/T-0171/check.cjs`; servers
`scripts/e2e_server.py --port 8171` + `vite --port 5371`, both stopped afterwards):

- `wall-top.png` - header + first row (`map-one-salvo`), 48 of 48 rows.
- `wall-scrolled-3000.png` - after `mouse.wheel(0, 3000)`: different rows (`battle-one-entry`,
  `ground-letani-salvo`, `ground-letani-entry`), no full-screen battle.
- `report.json`: `scrolledDown: true` (scrollY 0 -> 3000, scrollHeight 21275), `rowsChanged: true`, every
  `space`/`ground` overlay 1100 x 360 inside its row frame, 2-5 rows mounted, `consoleErrors: []`.
  (`[data-kind="tracer"]` volley beads are absolutely positioned and legitimately reach past a frame's edge;
  they are clipped by the frame's `overflow: hidden`.)

QA re-run after the fix (inside `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` - clean.
- `npx eslint src/pages` - clean.
- `npx vitest --run src/pages` - 7 files, 64 tests passed.

The browsers script and screenshots live under `frontend/test-results/` (git-ignored) and are not committed.

### Fix after the version II clipping report (2026-12-07)

User report: at 1440 px the version II column was cut off at the right edge - I and II were not really side by
side, because each column kept its natural 1100 px canvas.

**Fix (wall only, `DevUnitWallPage.tsx`).**

- A row measures its own content width (`ResizeObserver` on the mounted row) and splits it into version columns
  (`wallColumnWidth`: `(rowWidth - 24 px gap * gaps) / columns`).
- Each preview still renders at its natural layout - a battle canvas is 1100 x 360, the map view is wider
  (measured per frame by a second `ResizeObserver`, `min 1100`) - and its frame is scaled down by
  `wallScale = columnWidth / naturalWidth` (never up), `transform-origin: top left`.
- Because a transform leaves layout untouched, the frame sits in a `data-wall-frame-box` that reserves
  `naturalHeight * scale`; the containment (`transform` on the frame, `overflow: hidden`) and the IO mount logic
  are unchanged. The row no longer scrolls horizontally (`overflow: hidden`).
- Guards added to `DevUnitWallPage.test.tsx` (mocked `ResizeObserver`): two battle columns of 692 px with
  `scale(692 / 1100)` and the reserved height; a wider map canvas scales by its own measured width.

**Real-browser verification** (Chromium/Playwright, 1440 x 900, servers 8171/5371, both stopped):
`wall-top.png` (map row at natural 1608 -> scaled to 1408) and `wall-scrolled-3000.png` (Letani/Crimson rows,
Version I and II fully visible side by side). `report.json`: `scrolledDown: true` (0 -> 2886), `rowsChanged: true`,
`allColumnsFit: true` (columns 16-708 and 732-1424 inside 1440), all `space`/`ground` overlays 692 x 226 inside
their frames, `consoleErrors: []`.

QA after this fix: `npx tsc --noEmit -p tsconfig.app.json` clean, `npx eslint src/pages` clean,
`npx vitest --run src/pages` 7 files / 66 tests passed (wall file: 11). `DevUnitHardwarePage.test.tsx` failed
twice mid-run because the concurrent T-0173 work added `HeavyDeathRow` to `DeathView` (4 `[data-fleet]` rows
instead of 2); that worker updated the tests and the full run is green.

### Orchestrator check (2026-12-07)

- Scroll and side-by-side fit verified on `wall-scrolled-3000.png`. Committed together with T-0170/T-0173
  (`DevUnitHardwarePage.tsx` holds hunks of all three).
