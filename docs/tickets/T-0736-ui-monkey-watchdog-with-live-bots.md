---
id: T-0736
title: UI monkey with live bots - a browser seat that must always see a control when it is its turn
status: done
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

## Result

### Changed files
- `scripts/e2e_server.py`: `--bot NAME[:key=value,...]` (only with `--bots`, parsed via `bot_override_from_cli`, forwarded as `bot_override`); optional `--saves-dir DIR` so the monkey can copy a failing game's save through `GET /bot/saves`; default temp saves dir and seeding cleanup unchanged.
- `frontend/e2e/fixtures.ts`: `watchErrors` also records responses with status >= 500 (`http <status> <method> <path+query>` + `detail` head), keeping the existing console ignore rules.
- `+frontend/e2e/audit/monkey.playtest.ts`: live-bot browser monkey: seat 1 HUMAN, other seats BOT, `MONKEY_GAMES` (default `official-4p,pax-4p`), `MONKEY_MINUTES` (30), `MONKEY_ACT_MS` (15000), `MONKEY_SEED` (736). Web-data is read from the seat's perspective (`viewing_player`); must-act = blocking `waitReasons` for the seat (with seat-own `passed` filtering for reaction windows), pending window for the responder, or offer for the seat. Candidates are visible enabled decision-surface buttons, legal draggable hand cards (`data-playable`/draggable), and UI-highlighted map targets (map picks, planet picks, route picks, move highlights, activation crosshair). Deny list in `DENY_CONTROL_NAMES` (one constant); window chrome excluded from candidates. Failure bundle: `failure.png`, `failure.json` (seat, web-data excerpt, visible controls, recent actions, failed >= 400 requests with detail, errors, save), `failure.db` (current save copied from the saves dir found by `GET /bot/saves`); every run writes `summary.json`.
- `frontend/e2e/audit/playwright.playtest.config.ts`: `testMatch: **/*.playtest.ts` (playtest + monkey), backend command passes `--bot greedy:explore=0.3` (override with `E2E_BOT`) and `--saves-dir fuzz_reports/monkey/saves`.

### Monkey runs (MONKEY_MINUTES=5, one game at a time)
- `official-4p`: FAILED at 256 s (startup 39 s, 277 actions) — `failed:page-error`:
  console error `Failed to load resource: the server responded with a status of 422 (Unprocessable Content)`,
  from `POST /bot/transactions/table/side` -> 422 `There is no transaction table with this player.`
  (clicked `Transaction` then trading-table player buttons like `The Federation of Sol at the table` / `Less Debt tokens`; details in `failure.json.recentActions` / `failedRequests`).
  Decisions seen: `setup:choosing their setup` 1, `turn:picking a strategy card` 2, `secondary:following Strategy Card 3 (Politics)` 1, `secondary:following Strategy Card 5 (Trade)` 1, `turn:taking a turn` 1.
  Finding files: `fuzz_reports/monkey/official-4p/failure.png`, `failure.json`, `failure.db` (save `game-20261219-142729.db`), `summary.json`.
  (An earlier 5-min run hit the same 422 console failure at 179 s.)
- `pax-4p`: PASSED `time-budget` in 300 s (startup 38 s, 360 actions), no failure files; decisions seen: `setup:choosing their setup` 1, `turn:picking a strategy card` 2, `secondary:following Strategy Card 1 (Leadership)` 1, `secondary:following Strategy Card 5 (Trade)` 1, `turn:taking a turn` 1; `fuzz_reports/monkey/pax-4p/summary.json`.

### QA
- `uv run ruff check scripts/e2e_server.py` — clean.
- `uv run mypy scripts/e2e_server.py` — clean.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — clean.
- `npx eslint e2e/fixtures.ts e2e/audit/monkey.playtest.ts e2e/audit/playwright.playtest.config.ts` — clean.
- `npx playwright test -c e2e/audit/playwright.playtest.config.ts monkey` with `MONKEY_MINUTES=5` — run per game (`MONKEY_GAMES=official-4p` failed on the finding above; `MONKEY_GAMES=pax-4p` passed). The bare command defaults to 30 min x 2 games.
- `uv run pytest -q tests/test_tickets.py` — 6 passed.
- Existing e2e suite after the 5xx fixture change: `npm run e2e` — 14 passed, 3 failed (`tactical-flow.e2e.ts`, `tools.e2e.ts`, `training-game.e2e.ts`; none mention 5xx/http errors or the fixture error array; timeouts under parallel CPU load). Retry of those 3 specs: 4 passed, 1 failed (`tools.e2e.ts` Ctrl+wheel zoom stays at 40% — unrelated to this change; the other two flaps passed).

### Anti-vacuity
- Temporary local patch in `frontend/src/domains/setup/GameSetupOverlay.tsx` (`PassScreenGate` button `style={{ display: "none" }}`), then reverted (`git status -- frontend/src` clean after revert).
- Hidden-control run: test `monkey official-4p` FAILED with `watchdog: no enabled control visible for setup (choosing their setup) within 15000 ms` (59 s, actions 0, decisions `setup:choosing their setup`: 1), writing `failure.png/json/db`.
- Restored run: `monkey official-4p` / `pax-4p` progressed through setup (normal `setup:choosing their setup` -> strategy pick), green in pax-4p; official-4p later failed only on the independent 422 finding.

### Open findings (reported, not fixed)
- `POST /bot/transactions/table/side` 422 `There is no transaction table with this player.` from the trading-table UI flow (console error fails the monkey; reviewer reclassified it as a stale-click race, see Attempt 2).

### Attempt 2 — reviewer changes
- `monkey.playtest.ts` watchdog: `needSince` and `lastProgressAt` are reset only on real progress (current_seq advanced or the seat's must-act key changed), never on a click. The `MONKEY_ACT_MS` timeout is checked on every must-act poll, including while other visible controls remain: it fails as `no progress for <need> within <ms> ms while controls stayed visible (...)` (and keeps the old `no enabled control visible...` message when the candidate list is empty). This catches a hidden required control masked by unrelated visible controls.
- `monkey.playtest.ts` stale clicks: candidates stamp their DOM node (`data-monkey-id`) during collection; right before clicking a button/card `validateCandidate` re-resolves the node and re-checks connected/visible/enabled/name/hit-test, returning its current centre or skipping the stale candidate. Map targets keep their coordinates.
- Reviewer reclassification: the official-4p `POST /bot/transactions/table/side` 422 (`There is no transaction table with this player.`) is the stale-click race (clicked player-at-table controls after the table state moved on). Backend rejection is correct; minor UI note for the director: `TradingTable` controls stay enabled on stale data.
- NITs: `E2E_BOT` is now emptiable to opt out of `--bot` and the value is shell-quoted via `JSON.stringify`; `MONKEY_REPORT_DIR` / `MONKEY_SAVES_DIR` live once in `frontend/e2e/fixtures.ts` and are imported by config and spec; `failure.json` records `screenshot: null` plus `screenshotError` when the screenshot failed; `fixtures.ts` documents the 5xx detail head as best-effort (the synchronous `http ...` line already fails the test).
- Anti-vacuity for the new watchdog (executed): temporarily hid the `Ready` button in `GameSetupOverlay.tsx` (`style={{ display: "none" }}`) while the home steppers and secret-objective buttons stayed visible. `MONKEY_MINUTES=2 MONKEY_GAMES=official-4p npx playwright test -c e2e/audit/playwright.playtest.config.ts monkey` FAILED in 70 s (startup 54.5 s, 30 actions, decisions `setup:choosing their setup`: 1) with `watchdog: no progress for setup (choosing their setup) within 15000 ms while controls stayed visible (button:Reset to default, button:Remove Infantry from [0.0.0], button:Add Infantry to [0.0.0], button:Add Mech to [0.0.0], button:Add PDS to [0.0.0])`; it wrote `failure.json` / `failure.png` / `failure.db` (log kept at `fuzz_reports/monkey/anti-vacuity/attempt2-hidden-ready.log`). Restored the button; `git status --short frontend/src` and `git diff -- frontend/src` are clean.
- QA this attempt (code-only round, before the e2e window): `npx eslint e2e/fixtures.ts e2e/audit/monkey.playtest.ts e2e/audit/playwright.playtest.config.ts` clean; `npx tsc --noEmit -p tsconfig.node.json` only the two pre-existing `e2e/audit/shell.audit.ts:611,702` errors; `uv run ruff check scripts/e2e_server.py` clean; `uv run mypy scripts/e2e_server.py` clean; `uv run pytest -q tests/test_tickets.py` 6 passed. Full `npm run e2e` was not rerun because `fixtures.ts` semantics did not change in Attempt 2 (comment only).
- Monkey 5-min runs (same seeds as Attempt 1: game seeds 360401/360402, `MONKEY_SEED=736`):
  - `pax-4p` — FAILED `watchdog` at 165 s (startup 48.9 s, 108 actions): `no progress for turn (taking a turn) within 15000 ms while controls stayed visible (button:Activate system, button:Component, button:Transaction, button:Show waiting window: Transaction, button:About Ahk-Syl Siven)`. `recentActions` shows the monkey spent >15 s in open Component/Transaction UI clicking non-committing controls (`Cancel`, `About …`, `Sling RelayTechnology`, `What just happened`, `Show less`, `Show`, trading-table players) while the seat's must-act stayed `turn (taking a turn)` and `current_seq` did not advance; required turn controls were visible the whole time, so this is the new strict progress timer, not a missing-control finding. Bundle: `fuzz_reports/monkey/pax-4p/failure.png`, `failure.json`, `failure.db` (save `game-20261219-154208.db`, no failed requests/errors), `summary.json`. Decisions seen: setup 1, strategy pick 2, secondary Leadership 1, Diplomacy 1, Politics 1, turn 1.
  - `official-4p` — PASSED `time-budget` in 301 s (startup 37.6 s, 308 actions), decisions seen: setup 1, strategy pick 2, secondary Leadership 1, Trade 1, turn 1; no failure files; the stale-click 422 did not recur (no failed requests/errors). `fuzz_reports/monkey/official-4p/summary.json`.
- `failure.db` load check (from the pax-4p bundle, on a temporary copy): `src.core.event_store.EventStore(copy).current()` -> round 1, phase ACTION, factions `nomad, saar, bastion, ghost`, active `p1`; read-only `sqlite3 ...?mode=ro` + `save_migrations.load_state` -> round 1, ACTION, 4 players; original sha256 unchanged. Because the 5-min official-4p run cleaned its game dir before running, the anti-vacuity bundle was written then removed by that cleanup; its full log is preserved under `fuzz_reports/monkey/anti-vacuity/`.

### Attempt 3 — split watchdog: no-control vs no-progress with commit-set bias
- `monkey.playtest.ts`: split the watchdog into (a) `noControlSince` + `MONKEY_ACT_MS` (15 s): must act but no enabled control visible -> `no enabled control visible for <need> within <ms> ms`; and (b) `needProgressSince` + `MONKEY_STALL_MS` (env-configurable, default 120000 ms): must act, controls visible, but no real progress (`current_seq` advanced or the seat's must-act key changed) -> `no progress for <need> within <ms> ms while controls stayed visible (...); commit-set clicks tried: ...`. Only real progress resets either timer; clicks never do.
- `monkey.playtest.ts`: added one constant list `PROGRESS_CONTROL_NAMES` of commit-set accessible names from the real UI (TurnControls `End turn`/`Pass`/`Next player`; StrategyCardPicker `Take <card>`; GameSetupOverlay `Ready`/`Begin the Strategy Phase`; tactical primary actions `Next step`/`No movement - next step`/`Finish action`/`Start space combat`/`Return to battle`; DecisionFrame/OffersModal `Use`/`Use and pay`/`Accept deal`/`Confirm`/`Don't use`/`Decline`/`Skip`; modal `Done`/`Continue`/`Finish`). After `PROGRESS_BIAS_AFTER` (5) non-progress clicks the pick prefers matching visible controls; `progressTried` records which were clicked for the (b) message. Attempt 2's stamped-DOM `validateCandidate` stale-click re-validation is kept.
- Anti-vacuity for Attempt 3 (executed): temporarily hid only the `Ready` button in `GameSetupOverlay.tsx` (`style={{ display: "none" }}`) while home steppers and secret-objective buttons stayed visible. `MONKEY_MINUTES=4 MONKEY_GAMES=official-4p npx playwright test -c e2e/audit/playwright.playtest.config.ts monkey` FAILED via watchdog (b) in 189 s (startup 67.3 s, 245 actions, decisions `setup:choosing their setup`: 1): `no progress for setup (choosing their setup) within 120000 ms while controls stayed visible (button:Reset to default, button:Remove Infantry from [0.0.0], button:Add Infantry to [0.0.0], button:Add Mech to [0.0.0], button:Add PDS to [0.0.0]); commit-set clicks tried: none`; bundle written (`failure.json`/`failure.png`/`failure.db`, log at `fuzz_reports/monkey/anti-vacuity/attempt3-hidden-ready.log`). Restored; `git status --short frontend/src` and `git diff --stat -- frontend/src` clean.
- Monkey 5-min runs (same seeds: game 360401/360402, `MONKEY_SEED=736`, default `MONKEY_STALL_MS=120000`):
  - `pax-4p` — PASSED `time-budget` in 300 s (startup 61.0 s, 264 actions); decisions seen: setup 1, strategy pick 2, secondary Leadership 1, Diplomacy 1, Politics 1, turn 1; `fuzz_reports/monkey/pax-4p/summary.json`.
  - `official-4p` — FAILED `page-error` at 201 s (startup 60.4 s, 138 actions): console error 422, `POST /bot/transactions/table/side` -> 422 `There is no transaction table with this player.` Classification: real minor UI stale-data issue in the trading table, not a stale DOM-node click — the clicked button existed/enabled and passed `validateCandidate`; `recentActions` show a trading-table `Ready` click followed by a `Less Debt tokens` side control that stayed enabled while the table view was stale (table already closed/completed server-side), so the backend correctly rejected `table/side` and the browser logged the 422. Finding for the director: `TradingTable` controls stay enabled on stale trade data. Bundle: `fuzz_reports/monkey/official-4p/failure.png`, `failure.json`, `failure.db` (save `game-20261219-160230.db`), `summary.json`. Decisions seen: setup 1, strategy pick 2, secondary Leadership 1, Trade 1, turn 1.
- `failure.db` load check (official-4p bundle, temporary copy): `EventStore(copy).current()` -> round 1, phase ACTION, 4 players, active `p1`; read-only `sqlite3 ...?mode=ro` + `save_migrations.load_state` -> round 1, ACTION, 4 players; original sha256 unchanged.
- QA Attempt 3: `npx eslint e2e/fixtures.ts e2e/audit/monkey.playtest.ts e2e/audit/playwright.playtest.config.ts` clean; `npx tsc --noEmit -p tsconfig.node.json` only pre-existing `e2e/audit/shell.audit.ts:611,702`; `uv run pytest -q tests/test_tickets.py` 6 passed. Full `npm run e2e` not rerun (fixtures semantics unchanged in Attempt 3).
