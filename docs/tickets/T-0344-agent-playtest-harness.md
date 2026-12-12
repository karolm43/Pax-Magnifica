---
id: T-0344
title: Agent playtest harness - watch full bot games in the real UI and screenshot every state change
status: done
owner: builder
scope: frontend
created: 2026-12-11
---

## Goal

Agents can "watch" a complete game the way a player sees it: a full bot game (official and PAX) runs on the
isolated e2e backend while a real browser shows the table, and the harness saves one screenshot for every
state change, from setup to the winner, plus every console error. The pictures are then read by Muse Ember
and spot-checked by Opus (T-0345). This ticket only builds the harness; it changes no game code.

## Context

- User decision 2026-12-11: "test the app further; Ember takes screenshots and looks, Opus may too; everything
  checked except trailer and animations". Decision windows from saved snapshots are already photographed by
  T-0294 (`frontend/e2e/audit/windows.audit.ts`); this harness covers the rest - the running game, phase to
  phase, combat, agenda, scoring, the end screen - in time order.
- Isolated servers to reuse (never :8000/:5173, never `saves/`): `scripts/e2e_server.py` already has `--bots`
  (`scripts/e2e_server.py:105-109`, passed to `create_app(bots=...)` at `:138-144`; runner
  `src/api/app.py:141`, `:455-458`). Precedent config with bots: `frontend/trailer/playwright.trailer.config.ts:71`
  (read only - trailer files are off limits).
- Audit config to copy (ports :8100/:5273, one worker, 1920x1080, no HTML report):
  `frontend/e2e/audit/playwright.audit.config.ts`. Audit specs are `*.audit.ts`; a second config keeps the
  window sweep (`npm run e2e:windows`) unchanged.
- All-bot game: `POST /game/new` (`src/api/routers/game.py:420`; frontend reaches it through the Vite proxy
  prefix `/bot`, see `frontend/e2e/fixtures.ts:45` `/bot/lobby/close`) with every player
  `control_type: "BOT"` (`src/api/schemas/setup.py:188`) and `pax: true|false` (`setup.py:224`,
  `src/api/routers/game.py:435`). The bot runner plays BOT seats (`src/api/bot_runner.py:176`). The local
  browser sees everything (`src/api/seats.py:43-45`) - acceptable for a rendering review.
- State-change signal: `GET /bot/history/activity` returns `current_seq` (`src/api/routers/history.py:61`);
  web-data has no seq (`src/api/web_data.py:308`). Poll `current_seq`; never rely on fixed sleeps alone.
- Console capture helper: `watchErrors` in `frontend/e2e/fixtures.ts:14-24` (reuse the function; the playtest
  must RECORD errors, not fail on the first one).
- Contact sheets: `scripts/window_sheets.py` groups crops by window key (`:208-215`), which is wrong for a time
  line, but its HTML-render + `--out` approach (`:405-453`) is the pattern to import from, not copy.

## Steps

1. `+frontend/e2e/audit/playwright.playtest.config.ts` - copy of the audit config with backend command
   `uv run python scripts/e2e_server.py --port 8100 --bots` (no `--seed-saves`), `testMatch: "**/playtest.audit.ts"`,
   `timeout` 4 h per test, one worker.
2. `+frontend/e2e/audit/playtest.audit.ts` - one test per game from a list selected by env
   `PLAYTEST_GAMES` (default all four): `official-6p`, `official-4p`, `pax-6p`, `pax-3p`, each with a fixed seed if
   the new-game request accepts one (record the seed or "none" in the sidecar). For each game:
   create it through the API with all seats BOT, open `/game`, skip the intro if shown, then loop: poll
   `current_seq` every 250 ms; when it changes, wait until it has been stable for 400 ms (or 3 s max), take a
   1920x1080 screenshot `fuzz_reports/playtest/<game>/<seq:06d>.png` and a sidecar `<seq:06d>.json`
   `{seq, game, phase, round, activeSeat, lastActivity (kind + text if available from the activity route),
   consoleErrors: [...since the previous shot], viewport}`. Every 10th shot also at 1366x768
   (`<seq:06d>__1366.png`). Stop on: game over (winner visible - also shoot the end screen), `--vp` reached, a
   stall (no seq change for 180 s: write `STALL.json` with the last seq and shot), or the time budget
   (env `PLAYTEST_MINUTES`, default 90 per game). The test itself passes unless the harness crashes; findings
   are data, not test failures.
3. `+frontend/e2e/audit/playtest.mjs` or `package.json` script `e2e:playtest`
   (`playwright test -c e2e/audit/playwright.playtest.config.ts`) - add the npm script in
   `frontend/package.json`.
4. `+scripts/playtest_sheets.py` - chronological contact sheets per game: 6 shots per sheet (2x3, each scaled to
   ~960 px wide), caption under each tile `seq | phase round | active seat | last activity`, red caption when
   the sidecar has console errors; writes `fuzz_reports/playtest/<game>/sheets/sheet_<nnn>.png` + `index.md`
   (sheet -> seq range -> shot paths). Reuse the HTML-render helper of `scripts/window_sheets.py` by import;
   `--root` defaults to `fuzz_reports/playtest`.
5. `+tests/test_playtest_sheets.py` - unit test on a temp dir with 8 fake sidecars + tiny PNGs: 2 sheets, captions
   carry seq/phase, error captions marked, index lists every shot.
6. Smoke-run ONE short game yourself (`PLAYTEST_GAMES=official-4p PLAYTEST_MINUTES=5`) and record in
   `## Result`: shots taken, seq range, console errors seen, wall time per shot.

## Done when

- `npm run e2e:playtest` with `PLAYTEST_GAMES=official-4p PLAYTEST_MINUTES=5` produces numbered screenshots +
  sidecars under `fuzz_reports/playtest/official-4p/` and exits 0; `uv run python scripts/playtest_sheets.py`
  builds sheets for it.
- `npm run e2e`, `npm run e2e:windows` configs untouched and still select only their own specs.
- `fuzz_reports/` stays git-ignored (check `git status`); nothing under `src/`, `frontend/src/`, `saves/` or
  trailer folders changed.

## QA

```bash
uv run pytest -q tests/test_playtest_sheets.py tests/test_tickets.py
uv run ruff check scripts/playtest_sheets.py tests/test_playtest_sheets.py
uv run mypy scripts/playtest_sheets.py tests/test_playtest_sheets.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint e2e/audit/playtest.playtest.ts e2e/audit/playwright.playtest.config.ts
```

## Out of scope

- Judging the screenshots (T-0345), fixing anything the shots show, any change to game code or bots.
- Driving a human seat through the UI (decision windows are T-0294's sweep; interactive flows are the existing
  `npm run e2e` specs).
- Trailer files (`frontend/trailer/**`, `docs/trailer/**`).

## Result

Status: `review` (steps 1-5 done; step 6 smoke deliberately NOT run - see Skipped).

Changed files:

- `+frontend/e2e/audit/playwright.playtest.config.ts` - copy of the audit config on :8100/:5273,
  backend `uv run python scripts/e2e_server.py --port 8100 --bots` (no `--seed-saves`),
  `testMatch: "**/playtest.audit.ts"`, 4 h per-test timeout, one worker. It also sets
  `PLAYTEST_HARNESS=1` (see the testMatch note below).
- `+frontend/e2e/audit/playtest.audit.ts` - one test per game from `PLAYTEST_GAMES` (default all
  four: `official-6p`, `official-4p`, `pax-6p`, `pax-3p`; fixed seeds 340601/340401/340602/340301
  recorded in every sidecar). Creates the game via `POST /bot/game/new` (all seats BOT/EASY,
  `random_map: true` so the map fits the player count, `pax` per game), opens `/game` with
  `adminFastMode` + tips off and a best-effort Skip click, then polls
  `GET /bot/history/activity` `current_seq` every 250 ms; a shot is taken once the seq is
  stable for 400 ms (3 s max) as `fuzz_reports/playtest/<game>/<seq:06d>.png` + sidecar
  `{seq, game, seed, pax, players, phase, round, activeSeat, winnerId, vpReached, lastActivity
  {kind, text, action, actorId, targetId, subject, detail}, consoleErrors [...since previous
  shot], viewport}` (phase/round/activeSeat from `GET /bot/state`). Every 10th shot also at
  1366x768 (`<seq:06d>__1366.png`). Stops on winner (waits 1.2 s, re-shoots the end screen),
  VP threshold, stall (180 s without a seq change -> `STALL.json`), or `PLAYTEST_MINUTES`
  (default 90). Console errors come from `watchErrors` (fixtures) and are recorded, never
  failed on.
- `frontend/package.json` - one line: `"e2e:playtest": "playwright test -c e2e/audit/playwright.playtest.config.ts"`.
- `+scripts/playtest_sheets.py` - chronological sheets per game: 6 shots (2x3, ~960 px tiles),
  caption `seq | phase round | active seat | last activity` (+ `CONSOLE ERRORS (n)` suffix and
  red caption colour when the sidecar has errors), `sheets/sheet_<nnn>.png` + `index.md`
  (sheet -> seq range -> every shot/sidecar path). Rasterizes through the imported
  `scripts.window_sheets._render` helper (its `SHEET_SIDE` is pointed at this tool's 1944 px
  width); `--root` defaults to `fuzz_reports/playtest`.
- `+tests/test_playtest_sheets.py` - 8 fake sidecars + tiny PNGs in a temp dir: 2 sheets
  (6+2) in seq order, captions carry seq/phase/activity, the error shot is marked (suffix +
  red in the HTML, absent from the clean sheet), `index.md` lists every shot. Rendering is
  exercised separately (see QA note), the unit test uses `render=False`.

QA (all run in this session):

- `uv run pytest -q tests/test_playtest_sheets.py tests/test_tickets.py` -> 9 passed.
- `uv run ruff check scripts/playtest_sheets.py tests/test_playtest_sheets.py` -> no issues.
- `uv run mypy scripts/playtest_sheets.py tests/test_playtest_sheets.py` -> no issues.
- `cd frontend; npx tsc --noEmit -p tsconfig.app.json` -> no errors;
  `npx eslint e2e/audit/playtest.audit.ts e2e/audit/playwright.playtest.config.ts` -> no issues.
- testMatch isolation by reading + `--list` (no servers started):
  - default config (`**/*.e2e.ts`): `npx playwright test --list` -> 12 tests in 5 files, no
    playtest entry.
  - playtest config: `--list` -> the 4 games; with `PLAYTEST_GAMES=official-4p` -> 1 test.
  - windows config (`playwright.audit.config.ts`, untouched): `--list` -> 485 tests in 2 files.
    Honest caveat: its `**/*.audit.ts` glob DOES match the file name `playtest.audit.ts`, so the
    spec registers a single skipped placeholder ("playtest harness (only via npm run
    e2e:playtest)") unless `PLAYTEST_HARNESS=1`, which only the playtest config sets - the
    windows sweep therefore never starts a bot game from this file.
- Extra render smoke (NOT step 6): `build_sheets(render=True)` on 8 fake shots in a temp root
  outside the repo produced 2 real sheet PNGs (11793 + 5072 bytes) via the imported
  `window_sheets` renderer; temp files deleted afterwards.
- `git status` check: `fuzz_reports/` absent (git-ignored); `git diff frontend/package.json`
  is exactly the one script line; the existing audit/default configs are untouched; no changes
  by this ticket under `src/`, `frontend/src/`, `saves/` or trailer folders (other builders'
  concurrent edits in the shared tree were left alone).

### Anti-vacuity

Temporarily mutated `PER_SHEET = 6` to `99` in `scripts/playtest_sheets.py` (edit tool only),
ran `uv run pytest -q tests/test_playtest_sheets.py`:

```text
FAILED tests/test_playtest_sheets.py::test_eight_shots_make_two_chronological_sheets
assert [path.name for path in built[GAME]] == ["sheet_001.png", "sheet_002.png"]
E       AssertionError: assert ['sheet_001.png'] == ['sheet_001.p...heet_002.png']
1 failed, 2 passed
```

Restored `PER_SHEET = 6`; re-run green: `uv run pytest -q tests/test_playtest_sheets.py
tests/test_tickets.py` -> 9 passed (plus ruff/mypy clean above).

Skipped:

- Step 6 (the Playwright smoke game) was NOT run, per the orchestrator's instruction (shared
  CPU with parallel pytest batches). Exact smoke command for the orchestrator (PowerShell, from
  the repo root; then build the sheets):

  ```powershell
  cd frontend
  $env:PLAYTEST_GAMES = "official-4p"
  $env:PLAYTEST_MINUTES = "5"
  npm run e2e:playtest
  cd ..
  uv run python scripts/playtest_sheets.py
  ```

  Expected: numbered screenshots + sidecars under `fuzz_reports/playtest/official-4p/`, exit 0,
  then `sheets/sheet_001.png`... from the sheet builder. Shots/seq range/console-error counts
  and wall time per shot are for that run to record.
- Full `npm run e2e` / `npm run e2e:windows` runs not executed (only `--list` + testMatch
  reading), same CPU reason.

Open questions: none blocking. The windows-glob overlap above is mitigated by the
`PLAYTEST_HARNESS` guard; if the orchestrator prefers, the audit config could later exclude
`playtest.audit.ts` explicitly - out of this ticket's file scope.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed (status stays `review`; step 6 smoke still not run):

1. `scripts/playtest_sheets.py`: `_shot_seq` now accepts only numeric stems (`<seq>` main,
   `<seq>__end` end-screen). `STALL.json` (seq in its body, non-numeric stem) and any other
   non-shot JSON are skipped - no phantom tile. New test
   `test_stall_json_is_not_a_shot_but_end_screen_is` covers STALL plus the `__end` tile.
2. `index.md` Shots table: captions' ` | ` separators are escaped (`\|`) via `_md_cell`;
   asserted in the existing 8-shot test.
3. `playtest.playtest.ts` comment fixed: `random_map_string` always builds the 6-player
   layout (`src/core/map_string.py:260-283`), so the 4p/3p games run on a 6p map
   (behaviour unchanged, now documented in code and here).
4. Before polling, the harness waits for the `[aria-label='Loading']` overlay to clear
   (20 s, same pattern as `windows.audit.ts`), so the first shot is the table.
5. End screen is its own shot: `<seq>__end.png` + `<seq>__end.json` sidecar (`endScreen: true`,
   its own drained console errors); the main `<seq>` shot is no longer overwritten.
   `playtest_sheets.py` tiles `__end` shots right after their seq's main shot
   (caption suffix `END SCREEN`).
6. Spec renamed `playtest.audit.ts` -> `frontend/e2e/audit/playtest.playtest.ts`;
   `testMatch: "**/playtest.playtest.ts"` in the playtest config; `PLAYTEST_HARNESS` flag and
   placeholder dropped entirely.

QA re-run (this session):

- `uv run pytest -q tests/test_playtest_sheets.py tests/test_tickets.py` -> 10 passed.
- `uv run ruff check scripts/playtest_sheets.py tests/test_playtest_sheets.py` -> no issues.
- `uv run mypy scripts/playtest_sheets.py tests/test_playtest_sheets.py` -> no issues.
- `cd frontend; npx tsc --noEmit -p tsconfig.app.json` -> no errors;
  `npx eslint e2e/audit/playtest.playtest.ts e2e/audit/playwright.playtest.config.ts` -> no issues.
- `--list` checks (no servers started): windows config -> `Total: 484 tests in 1 file`, no
  playtest entry; default config -> `Total: 12 tests in 5 files`, no playtest entry; playtest
  config -> `Total: 4 tests in 1 file` (official-6p, official-4p, pax-6p, pax-3p).

Anti-vacuity (attempt 2): temporarily mutated `_shot_seq`'s non-numeric-stem branch to
`return 0, False` (STALL accepted as a phantom shot), ran the new test:

```text
FAILED tests/test_playtest_sheets.py::test_stall_json_is_not_a_shot_but_end_screen_is
>       assert [(shot.seq, shot.is_end) for shot in shots] == [(1, False), (2, False), (2, True)]
E       assert [(0, False), ...e), (2, True)] == [(1, False), ...e), (2, True)]
1 failed
```

Restored `return None`; re-run green (10 passed above). Step 6 smoke remains skipped per
instruction - same command as in the first Result.

### Step 6 smoke (orchestrator, 2026-12-12, code `3825570b`, CPU alone)

- `PLAYTEST_GAMES=official-4p PLAYTEST_MINUTES=5 npm run e2e:playtest`: 1 passed, exit 0, 5.3 min wall,
  stopped by the time budget (round 1, ACTION -> STATUS).
- 118 shots + 118 sidecars under `fuzz_reports/playtest/official-4p/`, seq 13..135 (one shot per state change,
  some seqs merged), about 2.6 s per shot.
- Console errors: 16 of 118 shots carry errors, 64 in total - 63x "Failed to load resource: 422 (Unprocessable
  Content)" and 1x "404 (Not Found)". Not judged here; T-0345 reads them.
- `uv run python scripts/playtest_sheets.py`: 20 sheets (`sheet_001..020.png`, 6 shots each, last 4) + `index.md`.
- `git status` clean apart from this ticket (`fuzz_reports/` git-ignored).
