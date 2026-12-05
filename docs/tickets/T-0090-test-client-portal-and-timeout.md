---
id: T-0090
title: The backend suite never hangs and spends less time on HTTP plumbing
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

`uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` finishes every time, faster than today, and a
stuck test fails with a traceback after a bounded time instead of freezing the whole run.

## Context

- 2026-12-05: two full runs froze (all 12 xdist workers idle for an hour). `faulthandler_timeout` dumps showed every
  worker inside `tests/factions/flow_harness.py` (`state`, `post`, `pass_reactions`) →
  `starlette/testclient.py:349 handle_request` → `_portal_factory` → `anyio.start_blocking_portal` → a new thread
  with a new asyncio loop → `socket.socketpair` fallback blocked forever in `accept()` (Windows Proactor loop).
- Cause: `TestClient` used **without** a context manager starts a new blocking portal (thread + event loop +
  loopback socket pair) for **every request** (`tests/factions/flow_harness.py:62`, and many `TestClient(create_app(...))`
  calls across `tests/`). Thousands of requests from 12 processes make the rare hang likely, and every request pays
  thread + loop start-up.
- `tests/factions -n auto` alone: 1759 passed in 36 s. The hang is intermittent under full load.
- `pytest-timeout` is not installed.
- Entering `with TestClient(app)` also runs the app lifespan (`src/api/app.py` lifespan: bot runner, discovery,
  service close). Tests must not start UDP discovery or bots unless they did before (`discovery_port=None` is the
  test default).

## Steps

1. Measure first: one full non-engine run with `--durations=30` and the wall time; record both in `## Result`.
2. `tests/factions/flow_harness.py` — keep one portal for the harness lifetime: enter the client as a context
   manager in `__init__` (or `client.__enter__()`), close it in a fixture finalizer / `close()`; make sure every
   flow test closes it (fixture or `contextlib.ExitStack`).
3. A shared helper/fixture (e.g. in root `conftest.py`) for API tests: `api_client(app)` yielding a client inside
   `with`; migrate the heaviest API test files found in step 1 (do not migrate all 300 files blindly; target the
   top time consumers).
4. Add `pytest-timeout` to the dev extras in `pyproject.toml` with a default `timeout = 300` (thread method on
   Windows) in `[tool.pytest.ini_options]`, so a hang becomes one failing test with a traceback. Mark the few
   legitimately long tests explicitly if any exceed it.
5. Measure again; record before/after wall time in `## Result`.

## Done when

- Two consecutive full non-engine runs finish green (no hang), with wall times recorded.
- Wall time is lower than the step-1 baseline; `## Result` states by how much.
- A deliberately hanging test (local check, not committed) fails after the timeout instead of freezing.

## QA

```bash
uv sync --extra dev
uv run pytest -q -n auto --dist worksteal tests/factions
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine --durations=30
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Changing what any test asserts, `src/` behaviour, `tests/engine` (slow by design), `src/core/variants.py`.

## Result

**status: done.** The hang is gone: a `TestClient` now keeps ONE portal per test instead of one
thread + event loop + socket pair per request, and a stuck test dies with a traceback after 5 min.

Baseline (2026-12-05, before any change, `uv run pytest -q -n auto --dist worksteal
--ignore=tests/engine --durations=30 -o faulthandler_timeout=120`): **80.77 s suite / 81.97 s wall**,
`6416 passed, 1 failed, 112 skipped`. The failure (`tests/test_legendary_planets.py::
test_fracture_planet_gives_a_relic_without_explicit_registry`) came from another builder's dirty
tree (T-0077 `src/core/variants.py` + `assets/config/pax.json`), not from this ticket, and it passes
now. A second baseline attempt (`--durations=0`) **hung at 99 %**; its faulthandler dump showed the
diagnosis from the ticket verbatim: `flow_harness.py:96 state` → `testclient.py handle_request` →
`anyio.from_thread.start_blocking_portal` → `socket.socketpair`; the run was killed after ~2 min of
no progress.

After: **74.70 s suite / 76.16 s wall** (`--durations=30`) and **74.68 s suite / 76.38 s wall**
(plain, second consecutive run), `6428 passed, 112 skipped` both times - **6.1 s (7.5 %) faster**
than the baseline while the tree grew by 11 tests (other builders added two modules). `tests/factions`
alone: 31.4 s (was 36 s).

Hang check (local, not committed): a module sleeping 3600 s run with `--timeout=5
--timeout-method=thread` fails after **6.0 s** with a normal pytest traceback into `time.sleep`.

Changed files:
- `pyproject.toml` - `pytest-timeout>=2.3` in `dev` extras; `timeout = 300`,
  `timeout_method = "thread"` in `[tool.pytest.ini_options]` (thread method works on Windows).
- `uv.lock` - `pytest-timeout==2.4.0` (+ its `typing-extensions` edge).
- `tests/setup_helpers.py` - `ApiClientFactory`, `enter_client`, `close_client`,
  `close_open_clients`. `enter_client` opens the portal once and remembers it; `close_client`
  closes it and re-binds `board_graph` to a snapshot of the closed app's grid (the lifespan
  shutdown closes the store while the global grid provider still pointed at it, which broke pure
  `core/` tests that ran later in the same worker).
- `conftest.py` - `api_client` factory fixture (`with`-managed, one portal per test) and the
  autouse `_close_flow_clients` teardown that closes anything a test left open.
- `tests/factions/flow_harness.py` - `Flow` enters its client in `__init__`, gained
  `close()` / `__enter__` / `__exit__`; `Flow` instances are closed by the autouse fixture.
- Heaviest API test files migrated to one portal per test (fixtures via `api_client`, inline
  `TestClient(app)` via `enter_client`): `tests/test_api.py`, `tests/test_web_data.py`,
  `tests/test_network_game.py`, `tests/test_status_api.py`, `tests/test_game_setup.py`,
  `tests/test_chat.py`, `tests/test_activity.py`, `tests/test_exploration_api.py`,
  `tests/test_http_audit.py`. No assertion changed.

QA (all run in this session):
- `uv sync --extra dev` - installed `pytest-timeout==2.4.0`.
- `pytest -q -n auto --dist worksteal tests/factions` - 1759 passed in 31.4 s.
- `pytest ... --ignore=tests/engine --durations=30` - 6428 passed, 112 skipped in 74.70 s.
- `pytest ... --ignore=tests/engine` - 6428 passed, 112 skipped in 74.68 s (second consecutive green).
- `ruff check src tests` - All checks passed.
- `mypy src tests` - no issues in 735 files.

Skipped / open:
- `tests/engine` not run (out of scope, slow by design). The new ini default of 300 s applies to it
  too; if a single engine simulation exceeds that, it needs `@pytest.mark.timeout(...)` - not added,
  because `tests/engine` is out of scope and the limit there was not measured.
- `tests/test_lobby_discovery.py` was left alone on purpose: entering its clients runs
  `discovery.start()` (UDP) in the lifespan, which the ticket says to keep off.
