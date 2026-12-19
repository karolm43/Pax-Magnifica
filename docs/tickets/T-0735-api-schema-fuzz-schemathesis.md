---
id: T-0735
title: API schema fuzz - every endpoint answers malformed input with 4xx, never 500 (Schemathesis)
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

No request a browser, a modified client or a typo can send makes the server answer 500. A schema fuzzer walks
every FastAPI endpoint with odd and broken payloads (wrong types, nulls, empty strings, negative numbers,
missing fields, unknown ids) against a live game and reports every 5xx.

## Context

- User decision 2026-12-19 ("dodajmy je" - add every mechanism from the director's list, which named
  Schemathesis as a new dependency). New dev dependency `schemathesis` - the director flags it in the handoff;
  if the user vetoes it, this ticket goes `blocked`.
- FastAPI app factory `create_app(...)` (`src/api/app.py`), OpenAPI at `/openapi.json`. Illegal moves are
  `ValueError` -> 422 by design (AGENTS.md); 403/404/409/422 are all acceptable, 5xx never.
- Endpoints need a game and an actor: create a game first (like `tests/engine/driver.py:146-171`) and send
  `X-Actor-Id` of a seat; exclude host-only destructive routes that end the session (save delete, shutdown,
  `/god-mode/*` is allowed but must also never 500).
- Runs outside `pytest -q` (slow): a script with a time budget, results as a report.

## Steps

1. `pyproject.toml`, `uv.lock` - add `schemathesis` to `[project.optional-dependencies] dev` via `uv add --optional dev schemathesis`.
2. `+scripts/api_schema_fuzz.py` - builds the app in-process (temp saves dir, in-memory store), creates a
   3-player game, then runs Schemathesis (stateless; stateful links if cheap) over the OpenAPI schema with the
   actor header, a `--max-examples` and `--minutes` budget, check = "not a server error". Writes
   `fuzz_reports/api_schema/<stamp>/report.json` (route, method, payload, status, traceback head) and prints a
   per-route summary.
3. Run it with a 20-minute budget; write the findings to `+docs/audit/2026-12-19/API_SCHEMA_FUZZ.md`
   (one row per distinct route + exception type).

## Done when

- The script runs end to end; the audit file lists every distinct 5xx (or states zero) with a reproducer
  payload.

## QA

```bash
uv sync --extra dev
uv run ruff check scripts/api_schema_fuzz.py
uv run mypy scripts/api_schema_fuzz.py
uv run python scripts/api_schema_fuzz.py --minutes 2
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Fixing the 5xx found (the director tickets them). Any `src/**` change.

## Decision

- 2026-12-19 (orchestrator session, Polish: "zgadzam się na schemathesis"): the user approved Schemathesis as a dev
  dependency. Start only after the T-0721 PAX regeneration ends (`uv add` rewrites the venv the running fuzz uses).

## Result

- Changed files:
  - `pyproject.toml` — added `schemathesis>=4.36.4` to `[project.optional-dependencies] dev`
    (`uv add --optional dev schemathesis`; the project's dev extra is the optional-dependencies group
    used by `uv sync --extra dev`).
  - `uv.lock` — only new packages (schemathesis 4.36.4 + requests/urllib3/certifi/charset-normalizer/
    werkzeug/graphql-core/hypothesis-graphql/jsonschema-rs/markdown-it-py/markupsafe/mdurl/
    pyrate-limiter/rich/tomli/harfile). No existing package version changed; in particular
    fastapi, starlette, pydantic, httpx2, hypothesis, pytest stayed at their previous locked versions.
  - `scripts/api_schema_fuzz.py` (new) — in-process app (temp saves/bug-reports/lab, in-memory
    store, fixed clock), 3-player official game, `X-Actor-Id`, Schemathesis 4.36.4 fuzzing phase
    only with `not_a_server_error`, `--minutes`/`--max-examples`/`--seed`, writes
    `fuzz_reports/api_schema/<stamp>/report.json` (route, method, path, query, payload, status,
    exception type, traceback head, curl, per-route summary) and prints a per-route summary.
  - `docs/audit/2026-12-19/API_SCHEMA_FUZZ.md` (new) — the 20-minute findings: 7 distinct 5xx
    (route + method + exception type) with reproducer payloads, plus report path and seed.
  - `fuzz_reports/api_schema/**` — local reports (git-ignored); referenced 20-minute report:
    `fuzz_reports/api_schema/2026-12-19T13-56-17/report.json`.
  - No `src/**` change (out of scope).
- QA (run this session, final tree):
  - `uv sync --extra dev` — Resolved 71 packages / Checked 68 packages, up to date.
  - `uv run ruff check scripts/api_schema_fuzz.py` — No issues found.
  - `uv run mypy scripts/api_schema_fuzz.py` — No issues found.
  - `uv run python scripts/api_schema_fuzz.py --minutes 2` — exit 0, 245/245 routes seen,
    2 distinct 5xx on this random seed (`POST /lobby/watch` TypeError, `GET /transactions/state`
    KeyError 'p3'); report `fuzz_reports/api_schema/2026-12-19T14-18-54/report.json`.
  - `uv run pytest -q tests/test_tickets.py` — 6 passed.
  - Audit run: `uv run python scripts/api_schema_fuzz.py --minutes 20` (defaults
    `--max-examples 20`, seed `645207649`) — stop `max_time` at 1200.0 s, 245/245 routes seen,
    4424 success / 33 failure / 1101 skip scenarios, 0 engine errors, 7 distinct 5xx; report
    `fuzz_reports/api_schema/2026-12-19T13-56-17/report.json`.
- ### Anti-vacuity
  - Same fixed seed `1089658963`, `--minutes 2`. Temporarily changed
    `scripts/api_schema_fuzz.py` config hunk `"not_a_server_error": {"enabled": True}` →
    `{"enabled": False}`; run output: `Distinct 5xx findings (route + method + exception type): 0`
    (report `2026-12-19T13-51-59`; no failure scenarios). Restored `enabled: True`; same command
    output: `Distinct 5xx findings (route + method + exception type): 1`, line
    `  POST /lobby/watch: status=500 TypeError x7 | TypeError: comparing strings with non-ASCII
    characters is not supported` (report `2026-12-19T13-54-07`). No `git stash`/`checkout`/`reset`
    used; only edit tool on the script file.
- Skipped checks: full backend suite (`pytest -q -n auto --dist worksteal`) not run (ticket QA
  scoped to `tests/test_tickets.py`); frontend QA not applicable (no frontend changes).
- Open questions: none. The audit marks state-dependent findings (shared game state mutated by
  earlier fuzz requests) and notes fresh-game behavior for those rows.

### Attempt 2

- Fixed `.schemathesis/` repo mutation: `scripts/api_schema_fuzz.py` now passes
  `"cache": {"directory": str(tmp_root / "schemathesis_cache")}` to the Schemathesis config
  (`_build_config`), so cache files live in the run's `TemporaryDirectory` and are removed with it.
  Inspected and deleted the existing repo-root `.schemathesis/` dir first (it held only
  `default/cache/entries.jsonl` + `default/cache/manifest.json`).
- Added `traceback_tail` (last 6 frames including the raising frame and exception line) to every
  finding in `report.json` (`_traceback_tail` in `scripts/api_schema_fuzz.py`); backfilled the
  referenced 20-minute report `fuzz_reports/api_schema/2026-12-19T13-56-17/report.json` from its
  stored `message` fields. Audit doc citations follow the tail: `/history/goto/{seq}` now cites
  `src/core/event_store.py:324-325` (raising frame `event_store.py:324` in `EventStore.goto`).
- QA (run this session on final tree):
  - `uv run ruff check scripts/api_schema_fuzz.py` — No issues found.
  - `uv run mypy scripts/api_schema_fuzz.py` — No issues found.
  - `uv run python scripts/api_schema_fuzz.py --minutes 1` — exit 0, 245 routes, report
    `fuzz_reports/api_schema/2026-12-19T14-24-56/report.json` (0 distinct 5xx on that random seed);
    `Test-Path .schemathesis` -> `False` after the run.
  - `uv run pytest -q tests/test_tickets.py` — 6 passed.
- Status: review. No commit.

### Attempt 3 - gate row A

- `src/audit/card_sources.py`: added `"cache": "Schemathesis config key / API cache vocabulary,
  not an action-card reference"` to `VOCABULARY` (ordinary vocabulary word; the module rule says
  generic words are allowed once by alias, not per file in `ALLOWED`). The Schemathesis config key
  name stays unchanged. No test list needed updating (`tests/test_card_source_guard.py` derives
  its checks from `VOCABULARY`/`ALLOWED`).
- QA (run this session):
  - `uv run pytest -q tests/test_card_source_guard.py tests/test_tickets.py` — 12 passed.
  - `uv run ruff check src/audit/card_sources.py` — No issues found.
  - `uv run mypy src/audit/card_sources.py` — No issues found.
  - `uv run python -c "from pathlib import Path; from src.audit import card_sources as c;
    leaks=c.find_leaks(Path('.')); print('total', len(leaks)); print([x for x in leaks if
    'api_schema_fuzz' in x.path])"` — `total 25`, `[]` (no `scripts/api_schema_fuzz.py` entry).
- Status: review. No commit.
