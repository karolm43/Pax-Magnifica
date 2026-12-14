---
id: T-0523
title: Shell screenshot audit (menu, lobby, faction picker, codex) + centring metric for decision windows
status: done
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

The user reports that the main menu, the lobby, the faction picker and several windows (the exploration draw window
first) look ugly and are not centred. The in-game window sweep (`npm run e2e:windows`) never photographs the screens
before the game, and none of its checks measure centring. This ticket adds a small screenshot audit of the
pre-game screens at 1920x1080 and 1366x768 and a centring metric to the window checks, so the review (T-0524) and
the fixes after it work from pictures, not guesses.

## Context

- Existing sweep: `frontend/e2e/audit/windows.audit.ts:1-36` (header explains the harness), viewports
  `:61-64`, findings go to sidecar JSON and never fail the run. Config `frontend/e2e/audit/playwright.audit.config.ts`
  (`testMatch: "**/*.audit.ts"`, one worker, backend :8100 / frontend :5273 seeded by
  `scripts/e2e_server.py --seed-saves fuzz_reports/windows`). Gallery builder `frontend/e2e/audit/gallery.mjs`.
- Pure check helpers live in `frontend/e2e/audit/windowChecks.ts` (tested by `windowChecks.test.ts`):
  `evaluateBannerTopSlot`, `evaluateClippedButtons`, `evaluateStacked`, `parseViewportTopPx`.
- Lobby navigation in e2e: `frontend/e2e/network-game.e2e.ts:18-36` (`hostLobbyFor2`: "Lobby name" textbox,
  "Create lobby" button), `frontend/e2e/fixtures.ts:96-107` (`startSoloGame`, opens the picker with
  `/Faction for seat 1/`, dialog of the same name, "Choose for seat 1").
- Screens to photograph (routes from `frontend/src/pages/StartScreen.tsx:137,281-336`, public pages from T-0480):
  main menu `/`, lobby browser (Play), lobby room with 4 seats incl. 2 bots, faction picker open on seat 1,
  `/codex`, `/codex/sol`, the game intro if reachable without a full start.
- Free area for a centred window: horizontally the viewport; vertically from
  `max(--map-viewport-top, --banner-slot-h)` (`frontend/src/styles/themeSharedTokens.css:31`,
  `shared/ui/AppModal.tsx:50-53`) to the viewport bottom.
- Scenes that must be centred (from the 2026-12-14 investigation): `[data-fullscreen-overlay]` panels -
  exploration (`frontend/src/domains/exploration/ExplorationOverlay.module.css:6-41`), relic reveal, production,
  invasion, battle; centred `AppModal` dialogs (`frontend/src/ds/overlays.tsx:243-249`).

## Steps

1. `frontend/e2e/audit/windowChecks.ts` - add a pure `evaluateCentred(panel: RectLike, free: RectLike, tolerancePx = 24)`
   returning `{ dx, dy, ok }` (`dx`/`dy` = panel centre minus free-area centre; `ok` when both are within tolerance or the
   panel fills the free area on that axis). Unit cases in `frontend/e2e/audit/windowChecks.test.ts`.
2. `frontend/e2e/audit/windows.audit.ts` - for every visible `[data-fullscreen-overlay]` panel (its first dialog child)
   and every centred (non-floating) `AppModal` dialog, record a `centred` check in the sidecar (finding when not `ok`,
   with `dx`/`dy`). Windows that are docked on purpose (`StrategyPrompt` `.topDock`, decisions column, banners) are
   not measured.
3. `+frontend/e2e/audit/shell.audit.ts` - one test per screen listed in Context, at both viewports: navigate, wait for
   the screen to settle (fonts + images loaded, no transition running), screenshot to
   `fuzz_reports/shell/shots/<screen>__<width>.png`, sidecar JSON with: horizontal overflow (`scrollWidth > clientWidth`),
   text under 12 px, clipped buttons (reuse `evaluateClippedButtons`), `centred` for the picker dialog, and the console
   errors (`watchErrors` from `../fixtures`). Findings never fail the run; the run fails only when no screenshot was
   taken. Uses the same isolated servers (no `saves/` touched).
4. `frontend/package.json` - script `"e2e:shell": "playwright test -c e2e/audit/playwright.audit.config.ts shell.audit.ts"`.
5. `frontend/e2e/audit/gallery.mjs` - accept `--dir fuzz_reports/shell/shots` (or a second gallery call) so the shell
   shots get an `index.html` like the windows shots.

## Done when

- `npm run e2e:shell` writes the shots and sidecars for all listed screens at both widths and an `index.html` gallery.
- The window sweep sidecars carry a `centred` check for scenes and centred modals.
- Test: `windowChecks.test.ts` covers centred, off-centre horizontally, off-centre vertically, and fills-the-axis.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint e2e/audit/windowChecks.ts e2e/audit/windowChecks.test.ts e2e/audit/windows.audit.ts e2e/audit/shell.audit.ts e2e/audit/gallery.mjs
npx vitest --run e2e/audit
npm run e2e:shell
```

## Out of scope

- Fixing any layout found (T-0524 reviews; the director tickets the fixes).
- Running the full window sweep (`npm run e2e:windows`) - the orchestrator runs a narrowed one in T-0524.
- `frontend/src/**` (no application code changes).

## Result

Changed files (in-scope only):

- `frontend/e2e/audit/windowChecks.ts` — pure `evaluateCentred(panel, free, tolerancePx = 24)`
  returning `{ dx, dy, ok }`; per-axis ok = within tolerance or the panel fills the free area
  on that axis (`CENTRED_TOLERANCE_PX = 24`).
- `frontend/e2e/audit/windowChecks.test.ts` — 7 new `evaluateCentred` cases: centred,
  within-tolerance, off-centre horizontally, off-centre vertically (viewport-centred panel vs
  the free area below `--map-viewport-top`, dy −57), fills-the-axis, per-axis independence,
  custom tolerance.
- `frontend/e2e/audit/windows.audit.ts` — `centred` sidecar check for every visible
  `[data-fullscreen-overlay]` panel (first dialog child, else its single visible content
  child — the Exploration/GameSetup panel — else the full scene itself, which passes by the
  fills rule) and every centred non-floating ds/AppModal dialog (`data-ds-window` popup in the
  fixed viewport-sized modal inner; the strategy `.topDock` carries `data-ds-window` too but
  is a plain shell div, so it stays unmeasured, as do the Decisions column and banners).
  Free area: viewport horizontally, `max(--map-viewport-top, --banner-slot-h)` to the bottom
  vertically (both probed in the browser, judged in Node; unresolvable top = finding).
  Check carries structured `dx`/`dy` plus a detail line.
- `+frontend/e2e/audit/shell.audit.ts` (new) — one test per screen (menu, lobby browser,
  lobby room with 4 seats incl. 2 bots, faction picker on seat 1, `/codex`, `/codex/sol`) ×
  both viewports (1920×1080, 1366×768): navigate, wait for the screen marker, settle (fonts +
  images loaded, no finite animation running), screenshot to
  `fuzz_reports/shell/shots/<screen>__<width>.png`, sidecar JSON with horizontal overflow,
  sub-12px text, clipped buttons (reusing `evaluateClippedButtons`), `centred` for the picker
  dialog and `watchErrors` console errors. Findings never fail; `afterAll` fails only when no
  screenshot was taken. Lobby staging: create lobby → "Number of players" radio 4 → "Add a
  bot as seat 3/4" → open seat-1 faction picker (`/Faction for seat 1/` dialog).
- `frontend/e2e/audit/gallery.mjs` — `--dir <dir>` support (default unchanged: windows shots);
  flat shell sidecars (`screen` field) render their own `index.html` inside that directory.
  Also tolerates a BOM in sidecars.
- `frontend/package.json` — one script line: `e2e:shell` = playwright audit run on
  `shell.audit.ts` && `gallery.mjs --dir fuzz_reports/shell/shots` (the gallery call is chained
  so the Done-when "shots + sidecars + index.html" holds from the single script, mirroring
  `e2e:windows`).

Notes / deviations:

- The game-intro screen from Context is not photographed: it is reachable only via a full
  game start (ticket: "if reachable without a full start"), and the orchestrator's brief for
  this ticket lists the six screens above.
- `npm run e2e:shell` was NOT run (per brief: ports :8100/:5273 busy; orchestrator runs it
  when free). The run is pending — discovery verified instead (below). Gallery shell mode was
  smoke-tested on fake sidecars in a temp dir (correct `index.html`, relative links, findings).

QA (inside `frontend/`), all run in this session:

- `npx tsc --noEmit -p tsconfig.app.json` — pass (no output).
- `npx eslint e2e/audit/windowChecks.ts e2e/audit/windowChecks.test.ts e2e/audit/windows.audit.ts e2e/audit/shell.audit.ts e2e/audit/gallery.mjs` — pass (no issues).
- `npx vitest --run e2e/audit` — pass: 1 file, 37 tests (30 existing + 7 new `evaluateCentred`).
- `npx playwright test -c e2e/audit/playwright.audit.config.ts --list shell.audit.ts` — pass:
  6 tests discovered (menu, lobby-browser, lobby-room, faction-picker, codex, codex-sol).
- Skipped: `npm run e2e:shell` (pending, see above) and the full window sweep
  `npm run e2e:windows` (out of scope; orchestrator runs a narrowed one in T-0524).

### Anti-vacuity

Temporarily disabled the `evaluateCentred` verdict in `windowChecks.ts` (`ok` forced `true`,
edited only that file, no git commands), ran `npx vitest --run e2e/audit/windowChecks.test.ts`:
4 failed / 33 passed — e.g. `evaluateCentred > honours a custom tolerance`:
`AssertionError: expected true to be false` at `windowChecks.test.ts:299`
(`expect(evaluateCentred(panel, free).ok).toBe(false)`), and the off-centre-horizontal,
off-centre-vertical and fills-X-but-off-Y cases likewise. Restored the verdict and re-ran
`npx vitest --run e2e/audit`: 37 passed. The `centred` wiring in `windows.audit.ts` and the
shell screenshots are not unit-testable here and remain pending the orchestrator's run.
