---
id: T-0735
title: API schema fuzz - every endpoint answers malformed input with 4xx, never 500 (Schemathesis)
status: open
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
