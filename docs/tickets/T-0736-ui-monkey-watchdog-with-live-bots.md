---
id: T-0736
title: UI monkey with live bots - a browser seat that must always see a control when it is its turn
status: open
owner: builder
scope: mixed
created: 2026-12-19
---

## Goal

The browser plays one seat of a real game against live bots and clicks only what the UI offers. Whenever the game
says this seat must act (its turn, a pending window or offer for it) the screen must show an enabled control for
it within a short time; otherwise the run fails with a screenshot and a loadable save. Any page error, console
error or 5xx response also fails it. This catches what no backend fuzzer can: a decision that exists in the
engine but never pops up in the UI, a crashing render of a rare web-data, a dead screen.

## Context

- AGENTS.md: every player-usable component must pop up automatically in the UI; tests query by ARIA roles.
- Existing harness to reuse: `frontend/e2e/audit/playtest.playtest.ts` (all-bot games through the API, polls
  `current_seq`, records `failedRequests` >= 400, stall detection 180 s, `PLAYTEST_MINUTES`, game specs) and its
  config `frontend/e2e/audit/playwright.playtest.config.ts` (backend
  `uv run python scripts/e2e_server.py --port ${BACKEND_PORT} --bots`, `:49`). `watchErrors(page)` in
  `frontend/e2e/fixtures.ts:14-36` collects `pageerror` and console errors (ignores `ws-stomp`) but not 5xx.
- `scripts/e2e_server.py:99-159`: `--bots`, `--bot-workers`; it has no `--bot NAME:k=v` pass-through. The live
  server's parser is `bot_override_from_cli` (`src/api/bot_runner.py:93-120`), applied as `BotOverride`
  (`:69-90`). Bot seats are the seats with `control_type BOT` (`bot_runner.py:173-176`); a `HUMAN` seat waits for
  the browser (`tests/engine/test_bot_runner.py:199`).
- "Must act" comes from web-data for the browser's seat (`gameState.pendingWindow`, offers for this seat, active
  player in the action phase, strategy pick); see the window key logic in `tests/engine/fuzz.py:438-470` for the
  fields the frontend dispatches on.
- Never run together with T-0721 (`npm run e2e:windows`), T-0257 or another e2e/pytest -n run (CPU, ports).
- Do not click: undo, God-Mode, leave/new game, save delete, settings, bug report, browser navigation. Keep the
  deny list in one constant.

## Steps

1. `scripts/e2e_server.py` - optional `--bot NAME[:key=value,...]` forwarded to the bot config through
   `bot_override_from_cli` (only with `--bots`).
2. `frontend/e2e/fixtures.ts` - `watchErrors` also records responses with status >= 500 (method, path, status,
   detail head) so every spec using the fixture fails on a 5xx; keep the existing ignore rules.
3. `+frontend/e2e/audit/monkey.playtest.ts` - per game spec (default: official 4p and pax 4p, seat 1 = HUMAN in
   the browser, others BOT with `greedy:explore=0.3`): loop until the game ends, `MONKEY_MINUTES` (default 30)
   or a stall: when web-data says the seat must act, within `MONKEY_ACT_MS` (default 15 s) an enabled control
   for it must be visible (role-based: buttons/dialog of the decision UI, a draggable legal card, a clickable
   map target highlighted by the UI); then pick one uniformly with a seeded RNG (`MONKEY_SEED`) and act on it,
   map clicks included. On failure: screenshot, `failure.json` (seat, web-data excerpt, visible controls), and
   a save via the saves API into `fuzz_reports/monkey/<game>/`.
4. `frontend/e2e/audit/playwright.playtest.config.ts` - collect `*.playtest.ts` including the monkey spec
   (check its `testMatch`), pass the bot spec to the backend command.

## Done when

- `npx playwright test -c e2e/audit/playwright.playtest.config.ts monkey` with `MONKEY_MINUTES=5` runs one game;
  findings (if any) are in `fuzz_reports/monkey/**` and listed in `## Result`.
- A deliberately hidden control (local temporary patch, reverted) makes the watchdog fail: anti-vacuity.

## QA

```bash
uv run ruff check scripts/e2e_server.py
uv run mypy scripts/e2e_server.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint e2e/fixtures.ts e2e/audit/monkey.playtest.ts e2e/audit/playwright.playtest.config.ts
npx playwright test -c e2e/audit/playwright.playtest.config.ts monkey
```

## Out of scope

- Fixing what it finds (director tickets). `frontend/src/**` (no app code change).
- Screenshots review (T-0345 style); the default `npm run e2e` set.
