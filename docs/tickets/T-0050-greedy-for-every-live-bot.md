---
id: T-0050
title: Every live bot plays greedy
status: done
owner: builder
scope: backend
created: 2026-12-04
---

## Goal

Bots in a normal game play with the `greedy` algorithm instead of random legal moves, on every difficulty, without a command
line flag and without freezing the server while they think.

## Context

- User decision 2026-12-04: "let all of them play greedy; easy, normal, hard is for later, when we have complex algorithms". It replaces
  the decision of 2026-11-18 ("all random, to test things") in `docs/rules/R65.md` 65.8.
- `assets/config/engine_config.json`, block `bot`: `default_algorithm`, `algorithm_by_difficulty`, `executor` (`inline` today).
- An inline algorithm freezes the whole server while it thinks: `BotOverride.apply` in `src/api/bot_runner.py` sets `executor` to
  `process` for `--bot`; `docs/bot/ARENA.md` line 109 says the same for a permanent choice.
- Tests that know today's values: `tests/engine/test_bot_runner.py` (for example line 325). The E2E backend runs without bots.
- The package for friends is started by the launcher in `packaging/`: worker processes of a frozen Windows program need
  `multiprocessing.freeze_support()` and must not open a second server or window.

## Steps

1. `engine_config.json`: `greedy` as default and for EASY, NORMAL and HARD, `"executor": "process"`; correct the `_comment`. `autonomy`, delays and deadlines stay as they are.
2. Check that every place that builds an app from this file (tests, `scripts/e2e_server.py`, arena, fuzzer, launcher) either wants worker processes or
   chooses its executor itself. Tests must not start process pools by accident and must not become slower.
3. `packaging/`: read how the program starts and whether worker processes work when frozen. If something is missing, add it; if it can only be proved by building the package, say so.
4. Tests: the shipped configuration names a registered algorithm for every valid difficulty, and uses `process` whenever an algorithm other than `first` / `random` is chosen.
   Adapt tests that assumed `random`; do not weaken them.
5. `docs/rules/R65.md` 65.8: the new decision with its date. `docs/bot/ARENA.md`: the sentence about the permanent choice.
6. Measure with a script against an isolated server (own port, temporary saves, bots on, no flag): a game with one human seat and five bots; response time of `GET /bot/state`
   while bots think, time per bot move, errors or fallbacks in the log. At least 30 bot moves.

## Done when

- The numbers of step 6 are in the result: the server answers while a bot thinks, and no move ended in a fallback because of the deadline (or how many did).
- No worker process is left after the server has stopped.

## QA

```bash
uv run pytest -q tests/engine/test_bot_runner.py tests/test_tickets.py
uv run pytest -q -n auto --ignore=tests/engine
uv run ruff check src tests scripts
uv run mypy src tests
```

## Out of scope

- Changes to the algorithm or its weights, different difficulties, bot autonomy, the frontend.

## Result

### Changed files

- `assets/config/engine_config.json` (block `bot` only): `default_algorithm` and EASY/NORMAL/HARD =
  `greedy`, `"executor": "process"`; the `_comment` describes the 2026-12-04 decision. `autonomy`,
  delays, deadlines, `workers` and the greedy weights stay untouched.
- `src/api/app.py`: `create_app(..., bot_config=None)` — the server's effective bot settings
  (default: the registry's file). A test can pass an `inline` copy, so it never starts a worker
  pool; a live/arena/launcher app keeps the file's `process`. The `--bot` overlay still applies
  last.
- `tests/engine/test_bot_runner.py`: the hand-driven app chooses `inline`; the shipped-config test
  is added (registered algorithm for every valid difficulty, `process` for anything but
  `first`/`random`); the override tests no longer assume the file is `random` (one test now proves
  a different `--bot` replaces the file's greedy on every difficulty) and the default path asserts
  the file's `process` executor. No assertion was weakened.
- `tests/test_wait_reasons.py`: the stall test drives `step` by hand and therefore chooses `inline`.
- `docs/rules/R65.md` 65.8: the 2026-12-04 decision (all bots play `greedy`) with its date, replacing
  the 2026-11-18 "all random" record; `random` stays for tests and the arena.
- `docs/bot/ARENA.md` §4: the permanent choice now names `greedy` and `"executor": "process"`.
- `packaging/`: no code change needed. Checked: `packaging/launcher.py` already calls
  `multiprocessing.freeze_support()` in its `__main__` guard (before `main()`, so a frozen child
  never starts a second server or browser), and `pax_magnifica.spec` bundles the whole `src`
  package (`collect_submodules("src")`), so the worker's `src.engine.compute` + algorithm modules
  are present; `CUSTODIAN_ROOT` and the working directory are inherited from the parent.
- Measurement script lives outside the repo (`%TEMP%\opencode\measure_live_bots.py`), not committed.

### Step 2 audit (who builds an app from the file)

- tests: `create_app(bots=True)` sites now pick `inline` explicitly (above); `tests/engine/driver.py`
  builds apps without bots, so no executor. Nothing starts a pool by accident.
- `scripts/e2e_server.py`: `create_app(...)` without `bots=True` → no runner/executor.
- arena: builds no app; `src/arena/match.py` runs algorithms inline and `tournament.py` owns its
  job pool. Fuzzer: no app; owns its seed pool. Launcher / `python -m src.api`: `bots=True` and the
  file's `process`, which is what they want.

### Measurement (step 6)

One human seat (Sol) + five bots (Letnev, Hacan, Jol-Nar, Arborec, Mentak, NORMAL), app created with
`create_app(bots=True)` and **no flag**, uvicorn on 127.0.0.1:8120, temporary `saves/` dir. The human
seat was driven over the real HTTP routes (one strategy pick, one skipped action turn); `GET /state`
was sampled continuously (~30-40 ms) and every `Executor.run_async` call was timed. Two runs:

| metric | run 1 | run 2 |
| --- | --- | --- |
| bot moves (`runner.moves`) | 37 | 37 |
| bot decisions | 38 | 38 |
| decision ms mean / p50 / p95 / max | 291 / 104 / 1102 / 1307 | 345 / 113 / 1460 / 1530 |
| walls-clock per bot move (incl. 1 s pace) | ~1.3 s | ~1.3 s |
| `GET /state` all: n / p50 / p95 / max ms | 1711 / 3.6 / 6.1 / 80.7 | 1730 / 4.8 / 6.5 / 116.5 |
| `GET /state` overlapping a decision: n / p50 / p95 / max ms | 378 / 4.1 / 17.0 / 80.7 | 436 / 4.9 / 6.8 / 108.5 |
| fallbacks / deadline messages | 0 / 0 | 0 / 0 |
| leftover worker processes after shutdown | none | none |

The server answered in single-digit milliseconds (worst case ~0.12 s) while `greedy` was computing
for up to 1.53 s in a worker: no visible freeze, no fallback because of a deadline, no warning in
the log (`using the default move` / `passed its deadline` never appeared). Workers were gone after
`BotRunner.stop()` (`multiprocessing.active_children()` empty within the 15 s check window).

### QA

- `uv run pytest -q tests/engine/test_bot_runner.py tests/test_tickets.py` → 19 passed.
- `uv run pytest -q -n auto --ignore=tests/engine` → 6361 passed, 112 skipped.
- `uv run mypy src tests` → success, 731 files.
- `uv run ruff check src tests` → clean.
- `uv run ruff check src tests scripts` → **4 pre-existing E501s in untracked-by-me scripts**:
  `scripts/gen_lore_template.py` lines 4, 5, 274 and `scripts/gen_tile_brightness.py` line 60.
  `git diff -- scripts` is empty; the failures are in HEAD and unrelated to this ticket.
- Extra (not in QA): `uv run pytest -q tests/engine/test_bot_runner.py tests/test_tickets.py
  tests/test_wait_reasons.py tests/test_registry.py` → 71 passed.

### Skipped checks

- Frozen-package runtime: not executed. The launcher has no port flag (it scans 8000+), and running
  it would need a full `build_release` with assets/frontend. Statically the frozen path is prepared
  (`freeze_support` in `__main__`, whole `src` bundled, env/cwd inherited); proof needs launching
  the built `PaxMagnifica.exe`.

### Open questions

- None. The chosen numbers are the file's existing limits (2 s / 10 s) and were not tuned.

