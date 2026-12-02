---
id: T-0018
title: Start the normal game with a chosen bot algorithm
status: done
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

A person who wrote an algorithm can play a normal game against it by adding one word to the start
command, without editing the config: `uv run python -m src.api --bot greedy`. Without the flag
nothing changes.

## Context

- Algorithm per difficulty: `assets/config/engine_config.json` -> `bot`, model
  `src/core/models.py::BotConfig` (`algorithm_for`, `executor`, `autonomy`).
- Server start and flags: `src/api/__main__.py` (`--no-bots`, `--save`, `--fresh`, `--network`),
  `src/api/app.py::create_app`, `src/api/bot_runner.py`.
- In `inline` mode an algorithm runs on the server's event loop and the whole app freezes while it
  thinks. A chosen algorithm must therefore run in `process` mode. Measured with `greedy`: the first
  decision 1.3 s including the worker start, the next ones 0.6-0.9 s, no fallback.
- Start only after T-0011 (it edits `bot_runner.py` and the config). `src/api/__main__.py` and
  `app.py` belong to a parallel session too: check `git status` first and keep the edits local.

## Steps

1. `src/api/__main__.py` - `--bot NAME[:key=value,...]` (the same form as the arena's `--bots`
   entry; reuse its parser, moved to `src/engine/` if `api` should not import `arena`) and
   `--bot-autonomy`. An unknown name ends with a message that lists the registered algorithms and
   the import errors of broken algorithm files. The start banner prints the algorithm in use.
2. The override applies to every difficulty, uses `executor="process"` and merges the parameters over
   `algorithm_params`. It is not written to the config file.
3. `src/engine/compute.py` / `bot_runner.py` - start the worker(s) when the server starts, so the
   first decision does not pay for it, and pass the flag's autonomy to new games.
4. `start.cmd` / `start.ps1` - forward the arguments if they do not already.
5. Tests: `tests/engine/test_bot_runner.py` - the override reaches the request (name, params,
   process mode); unknown name; a short game of one human seat and two `greedy` bots goes through a
   round without a fallback with a real process executor.

## Done when

- `uv run python -m src.api --bot greedy` starts and its bots play with `greedy`; without the flag
  the behaviour and the config are unchanged.

## QA

```bash
uv run pytest -q -n 4 tests/engine/test_bot_runner.py tests/engine/test_compute.py tests/test_actor_guard.py
uv run ruff check src/api src/engine tests/engine/test_bot_runner.py
uv run mypy src/api src/engine tests/engine/test_bot_runner.py
```

## Out of scope

- Choosing the algorithm in the app's setup screen, difficulty levels, frontend.

## Result

### Changed files

- `src/engine/contestants.py` (new) — `Contestant`, `parse_contestants` (moved verbatim from
  `src/arena/config.py`) and `parse_contestant` for the single-contestant `--bot` form.
- `src/arena/config.py` — imports `Contestant`/`parse_contestants` from `engine/contestants`
  and re-exports them (`__all__` unchanged), so every arena module and `tests/engine/test_arena.py`
  keep their imports; the grammar and behaviour are byte-for-byte the same.
- `src/api/bot_runner.py` — `BotChoiceError`, `BotOverride` (every difficulty, `executor="process"`,
  parameters merged over `algorithm_params`, optional autonomy) and `bot_override_from_cli`
  (unknown name lists the registered algorithms + import errors of broken files). `BotRunner.start`
  now warms the pool in the background; `stop` cancels the warm-up before closing the executor.
- `src/engine/compute.py` — `Executor.warm()` + `_worker_ping()`: submits one trivial task so the
  worker process and its registry start with the server (decisions are sequential, so one warm
  worker is enough; the pool spawns the rest on demand). A failed warm-up only logs a warning.
- `src/api/app.py` — `create_app(..., bot_override=None)`: the override is applied once, before any
  registry exists, and the result is given to `AppContext` and to `BotRunner`. The registry's engine
  config is no longer patched (the config FILE is never written).
- `src/api/context.py` — `AppContext.bot_config`: the server process's ONE effective `BotConfig`
  (the file's, or the `--bot` overlay). The runner and `/game/new` both read it, so a per-variant
  registry (which reloads `engine_config.json`) cannot lose the command line.
- `src/api/routers/game.py` — `post_new_game` takes `bot_autonomy` from `ctx.bot_config`, not from
  the per-variant `registry.engine_config.bot`.
- `src/api/__main__.py` — `--bot NAME[:key=value,...]`, `--bot-autonomy/--no-bot-autonomy`
  (default `None` = the config decides), validation before the save file is opened,
  a `[bot] ...` banner, and `parser.error` (exit 2, no traceback) for a bad `--bot`.
- `start.cmd`, `start.ps1` — arguments are forwarded to the backend (`start.cmd --bot greedy`).
- `tests/engine/test_bot_runner.py` — 8 new tests: override on every difficulty + merged params +
  process mode + file config untouched; unknown/broken algorithm message; CLI flags reach the
  runner and the context config; no override = the config decides; the override reaches
  `DecisionRequest` (algorithm + the WHOLE merged parameter set); a real 3-seat game (1 human +
  2 `greedy`) plays a whole round in worker processes without a fallback; a game with the
  `absol_agendas` module gets `bot_autonomy` on BOT seats (False on the human) and the flag's
  weights in the request although its registry reloaded the file; the same game without the flag
  follows the file.

### QA

- `uv run pytest -q -n 4 tests/engine/test_bot_runner.py tests/engine/test_compute.py tests/test_actor_guard.py`
  → **351 passed in 27.80s**
- `uv run pytest -q -n 4 tests/test_variants.py tests/test_new_game_factory.py` → **31 passed in 5.05s**
- `uv run pytest -q -n 4 tests/engine/test_arena.py tests/test_tickets.py` → **20 passed in 7.47s**
- `uv run ruff check src/api src/engine tests/engine/test_bot_runner.py` → **All checks passed!**
- `uv run ruff check src tests` → **All checks passed!**
- `uv run mypy src/api src/engine tests/engine/test_bot_runner.py` → **Success: no issues found in 103 source files**
- `uv run mypy src tests` → **Success: no issues found in 729 source files**
- Extra (shared code touched): `uv run ruff check src/arena`, `uv run mypy src/arena` → clean;
  `uv run python -m src.arena --list` and an arena run with `--bots "greedy=random:depth=3,first"`
  → the parser splits exactly as before (the run's stall is a known greedy/arena issue, untouched).
- CLI smoke (no server): `uv run python -m src.api --bot bogus` → exit 2,
  `python -m src.api: error: Unknown bot algorithm 'bogus'; registered: first, greedy, random.`
  and no save file was created; `--bot greedy [--bot-autonomy]` / `--no-bots --bot first` built an
  app whose `ctx.bot_config` carries the flag while the registry still shows the file (`random`,
  autonomy `False`).
- `uv run python -m src.api --help` prints both new flags.

### Skipped checks

- No real server was started: the user had a live server on :8000 and nothing was started or
  killed on that port. The flow is covered through `create_app` / `build_server_app` and the runner.
- The packaged `.exe` was not built. `packaging/launcher.py` already calls
  `multiprocessing.freeze_support()` first in its `__main__` block and passes `build_parser()`
  args to `build_server_app`, so `--bot` and the spawn workers are wired; not verified under
  PyInstaller.

### Open questions

- None blocking. `docs/PROGRESS.md` / `docs/bot/PLAN.md` entries are left to the
  orchestrator/scribe.
