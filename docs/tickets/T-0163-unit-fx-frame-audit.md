---
id: T-0163
title: Frame audit tool - contact sheets of every /dev/units preview over time
status: done
owner: builder
scope: frontend
created: 2026-12-07
---

## Goal

One command films every faction-unit preview (each `/dev/units` view, version I and II, entrance and salvo) and
writes one contact sheet per preview: a grid of frames over time with the millisecond under each frame. The
orchestrator and the user can then see clipped boxes, effects in the wrong place and broken motion at a glance,
instead of trusting single stills.

## Context

- User report 2026-12-07 (verbatim, `docs/ANIMATIONS_FEEDBACK.md`): "war sun muaat jak wchodzi to widać kwadrat
  animacji jak się odcina i przy II odpala się animacja gdzie indziej; jest pewnie mnóstwo takich rzeczy, np.
  cruisery mają popsutą animację". Single stills per ticket missed these.
- Views and their params: exported `UNIT_VIEWS` in `frontend/src/pages/DevUnitHardwarePage.tsx` (T-0157), which
  says per view whether `version`, `entry`, `afb` and `unit` apply. `/dev/units` mounts fresh on each visit
  (T-0158 nonce), so each capture starts at t = 0.
- Servers for captures: `uv run python scripts/e2e_server.py --port <p>` and
  `CUSTODIAN_BACKEND=http://127.0.0.1:<p> npx vite --port <q> --strictPort` (as the designers did). Playwright is
  in `frontend/node_modules` (`@playwright/test`).
- Live capture, not the `?at=` freeze: take real screenshots at fixed times after navigation (the freeze pauses
  WAAPI/CSS animations and can hide timing bugs).

## Steps

1. `frontend/scripts/fx-sheets.mjs` (or `.cjs`): starts nothing itself; takes `--base http://127.0.0.1:<q>`,
   `--out <dir>` (default `frontend/test-results/fx-sheets/`), optional `--only <viewId>`.
   For every `UNIT_VIEWS` entry x version (I, II where it applies) x mode (entrance where it applies, salvo):
   navigate, then screenshot at 0, 250, 500, ... ms up to 6000 ms for salvo and 11000 ms for entrance (step
   250 ms; the War Sun emergence is ~10.4 s). Viewport 1600x900.
   Read `UNIT_VIEWS` without importing TSX at runtime: either export a JSON from a tiny vitest/tsx step, or parse
   the list in the script - keep one source of truth.
2. Compose each preview's frames into ONE contact sheet PNG (e.g. 6 columns, frames scaled to ~400 px wide, the
   ms printed under each frame, the preview name at the top) by rendering a local HTML grid in the same Playwright
   browser and screenshotting it - no new npm dependency. File name: `<view>-<I|II>-<entry|salvo>.png`.
   Also write `index.html` in the out dir listing all sheets.
3. `npm run fx:sheets` script entry in `frontend/package.json` (document the server commands in the script header).
4. Run it once on the current tree (T-0160 uncommitted entrance changes included) and keep the output in
   `frontend/test-results/fx-sheets/` (not committed). Stop both servers afterwards.
5. A small vitest that the script's view list equals `UNIT_VIEWS` ids (guard against drift).

## Done when

- `npm run fx:sheets -- --base ...` produces one sheet per preview plus `index.html`; the full run on the current
  tree is in `frontend/test-results/fx-sheets/`.
- `## Result` lists the sheet files and the run time; no judgement of the visuals is required from the builder.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint scripts src/pages
npx vitest --run src/pages
```

## Out of scope

- Any change to animations, battle or map code; `frontend/src/domains/**`; committing the output.

## Result

### Changed files

- `frontend/scripts/fx-sheets.mjs` (new) — the capture tool. Reads `export const UNIT_VIEWS` out of
  `src/pages/DevUnitHardwarePage.tsx` by extracting the array literal and evaluating it with stub helpers
  (`unitView`, `looksOf`, the look tables), so no second list exists. Captures live (`animations: "allow"`),
  viewport 1600×900, after the page's own `data-frozen` ready signal; labels each frame with the ms actually
  measured from that signal. Frames are JPEG q90 on the wire (a PNG encode of this page costs ~500 ms, twice
  the step; measured 507 ms vs 65 ms), the sheet is written as PNG.
  **Crop mode (default, `--crop units`):** every frame is clipped to the union of the battle row's
  `[data-formation]` boxes (both fleets) expanded by 160 px and clamped to the viewport, measured once at the
  last frame (ships home) and reused for every frame, so frames align. A page with several battle rows
  (ground/destroyer/all144: three; cruiser/heavy/cvcf/all145/all146: two) gets one sheet per row
  (`<view>-<I|II|both>-<salvo|entry>-r<n>.png`); a preview with no battle row (the map ones) keeps the whole
  viewport. Windows: salvo 0–4000 ms, entrance 0–6000 ms, entrance 0–11000 ms only when the row holds
  `[data-base="ws"]` (which covers the Prototype War Sun, whose async id is also `ws`). 4 columns, frames
  scaled to 600 px wide. `--crop none` keeps the first ticket's whole-viewport sheets (6 columns, 400 px,
  salvo 0–6000 ms, entrance 0–11000 ms). `--only <viewId> [--version 1|2] [--mode entry|salvo]` films one
  preview (still one sheet per row). Sheets are composed as an HTML grid in the same browser (no new
  dependency) and screenshotted; `index.html` lists every sheet.
- `frontend/scripts/fx-sheets.d.mts` (new) — declarations for the ESM script, so the TypeScript guard can
  import it without a build step.
- `frontend/src/pages/fxSheetsViews.test.ts` (new) — guard: the parsed list equals `UNIT_VIEWS`
  (id/label/version/entry/afb, same order), the plan per view is exactly versions × modes, every slug is
  unique, `sheetUrl` sets `version`/`entry` only for the params the view reads; and the crop contract:
  `sheetMaxMs` (4 s / 6 s / 11 s with a war sun, the old windows under `--crop none`), `cropRect` (union of
  the fleet boxes, +160 px, clamped, whole viewport when a preview has no fleets) and `sheetFileName`
  (`-r<n>` only for multi-row pages).
- `frontend/package.json` — `"fx:sheets": "node scripts/fx-sheets.mjs"`.
- `docs/tickets/T-0163-unit-fx-frame-audit.md` — this Result.

Output (not committed, `frontend/.gitignore` has `/test-results`): `frontend/test-results/fx-sheets/`.

### The run (crop mode, commit `0a19d61b`)

The live tree was being edited by another worker (T-0165), so the run films **commit `0a19d61b` (HEAD)** from
a throwaway worktree instead of the working tree:

```
git worktree add C:\Users\Karol\AppData\Local\Temp\t0163-wt 0a19d61b
cmd /c mklink /J ...\t0163-wt\frontend\node_modules ...\Pax Magnifica\frontend\node_modules
copy frontend/scripts/fx-sheets.{mjs,d.mts} into the worktree
uv run python scripts/e2e_server.py --port 8163                        (from the repo)
CUSTODIAN_BACKEND=http://127.0.0.1:8163 npx vite --port 5363 --strictPort   (from the worktree)
node scripts/fx-sheets.mjs --base http://127.0.0.1:5363 --out <repo>/frontend/test-results/fx-sheets
```

`npx tsc --noEmit -p tsconfig.app.json` in the worktree exited 0 before filming. Afterwards both servers were
stopped, the junction was removed (`cmd /c rmdir ...\node_modules`; the repo's `node_modules` untouched) and the
worktree dropped (`git worktree remove --force`).

- **Run time: 6.6 min** (wall 6.66 min), **96 sheets**, 114.1 MB, starting from an empty out dir. Printed
  frame labels: salvo sheets 4000–4044 ms, arrival sheets 6000–6046 ms, war sun rows 11000–11061 ms.
- Crop boxes seen: `1600×892` for the full-height single battle rows, `1180×512`/`870×516` for the heavy rows,
  `1600×336…398` for the 33.3 vh rows of ground/destroyer/all144, `1600×~450` for the 50 vh rows.
- Sheets per view — 1: `map-both-salvo`, `flight-both-salvo`, `ddflight-both-salvo`, `dockflight-both-salvo`,
  `caflight-both-salvo`, `cannon-both-salvo`, `heavyflight-both-salvo`, `heavyrest-both-salvo`,
  `cfflight-both-salvo`, `cfrest-both-salvo`; 2: `dock-I-salvo`, `dock-II-salvo`; 4 (one battle row each):
  `battle`, `titan`; 8 per view (2 rows × I/II × salvo/entry): `cruiser`, `heavy`, `all145`, `cvhcf`,
  `all146`; 12 per view (3 rows × I/II × salvo/entry): `ground`, `destroyer`, `all144`.
- File names, complete: `map-both-salvo`, `flight-both-salvo`; `battle-I-salvo`, `battle-I-entry`,
  `battle-II-salvo`, `battle-II-entry`; `ground-I-salvo-r1…r3`, `ground-I-entry-r1…r3`,
  `ground-II-salvo-r1…r3`, `ground-II-entry-r1…r3`; `destroyer-` same eight slugs with `-r1…r3`;
  `ddflight-both-salvo`; `dock-I-salvo`, `dock-II-salvo`; `dockflight-both-salvo`; `cruiser-I-salvo-r1`,
  `-r2`, `cruiser-I-entry-r1`, `-r2`, `cruiser-II-salvo-r1`, `-r2`, `cruiser-II-entry-r1`, `-r2`;
  `titan-I-salvo`, `titan-I-entry`, `titan-II-salvo`, `titan-II-entry`; `all144-` I/II × salvo/entry ×
  `-r1…r3`; `caflight-both-salvo`; `cannon-both-salvo`; `heavy-` I/II × salvo/entry × `-r1`, `-r2`;
  `all145-` I/II × salvo/entry × `-r1`, `-r2`; `heavyflight-both-salvo`; `heavyrest-both-salvo`; `cvhcf-`
  I/II × salvo/entry × `-r1`, `-r2`; `all146-` I/II × salvo/entry × `-r1`, `-r2`; `cfflight-both-salvo`;
  `cfrest-both-salvo` (all `.png`), plus `index.html` (96 cards).

### QA

- `npx tsc --noEmit -p tsconfig.app.json` — **exit 0** (both in the worktree before the run and in the repo
  after it; the earlier `fleetEntry.test.tsx` errors from the parallel session are gone).
- `npx eslint scripts src/pages` — **exit 0** (`node_modules/.bin/eslint.cmd`; bare `npx eslint` sometimes
  aborts with "could not determine executable to run"). Note the repo config only declares `**/*.{ts,tsx}`, so
  `scripts/fx-sheets.mjs` itself is not linted by it.
- `npx vitest --run src/pages` — **39 tests / 5 files passed**, `src/pages/fxSheetsViews.test.ts` 11/11.

### Caveats / open questions

- The sheets show **commit `0a19d61b`**, not the working tree: at run time another worker was editing
  `src/domains/battle` for T-0165, so the live tree would have been a moving target.
- Vite in the worktree refused the font files that live in the repo's `node_modules` (outside its `fs.allow`),
  so dev-page text fell back to system fonts. Positions, sizes and animations are computed, not text-driven;
  only glyph shapes differ from the app.
- A view that ignores `?version=` (the map views render I and II side by side) gets one sheet named
  `-both-salvo` instead of two identical `-I-`/`-II-` pairs. `?afb=1` is not a mode: it only applies to
  `destroyer`, and the ticket's modes are salvo and entrance; a sheet with AFB would need a third slug.
- Crop boxes are per row, not per side: the union of both formations shows the opponent and the effect flight
  path, which is what makes a misplaced effect visible.


