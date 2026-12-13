---
id: T-0450
title: Tests restore the bound rules registry, so the Hacan test stops flaking under xdist
status: open
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

The full parallel test run gives the same answer every time: a test that binds the PAX registry can no longer
leak it into the next test on the same worker.

## Context

- Flaky test: `tests/factions/test_rulings_hacan.py:637`
  `test_auto_factories_statki_nie_musza_zostac_by_dostac_zeton` (also its sibling at `:623`), red only under
  `-n auto --dist worksteal` ("excess 3 != 2"); first bad commit `136a982c` (T-0381).
- Leak: `tests/factions/test_flows_pax_notes.py` calls bare `rules_hooks.bind_registry(pax_registry)` at 17 sites
  (`:675, :702, :725, :746, :759, :773, :794, :814, :828, :851, :864, :889, :928, :956, :1040, :1084, :1125`)
  with no restore.
- Restore patterns: `tests/pax_kit.py:277-285` `bound_registry` context manager; inline try/finally in
  `tests/test_activity.py:1425-1455`.
- Closest autouse precedent: `tests/conftest.py:13-23` restores the global grid provider (T-0242); the root
  `conftest.py:27-37` binds the official registry once per worker session.

## Steps

1. `tests/conftest.py` - add an autouse fixture that saves `rules_hooks.bound_registry()` before each test and
   rebinds it after, mirroring `_restore_global_grid_provider`.
2. `tests/factions/test_flows_pax_notes.py` - replace the 17 bare binds with `pax_kit.bound_registry(...)` (or the
   fixture), so the file is clean on its own.
3. Prove it: run the Hacan file right after the PAX notes file on one worker (pytest keeps the command-line
   file order: PAX notes first) - green.

## Done when

- `uv run pytest -q -p no:xdist tests/factions/test_flows_pax_notes.py tests/factions/test_rulings_hacan.py` is green.
- `### Anti-vacuity`: the same command fails with both steps reverted.

## QA

```bash
uv run pytest -q -p no:xdist tests/factions/test_flows_pax_notes.py tests/factions/test_rulings_hacan.py
uv run pytest -q -n auto --dist worksteal tests/factions
uv run ruff check tests/conftest.py tests/factions/test_flows_pax_notes.py
uv run mypy tests/conftest.py tests/factions/test_flows_pax_notes.py
```

## Out of scope

- `src/` changes; other test files that bind with a restore already.
