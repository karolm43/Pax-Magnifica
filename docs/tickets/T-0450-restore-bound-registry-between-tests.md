---
id: T-0450
title: Tests restore the bound rules registry, so the Hacan test stops flaking under xdist
status: done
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

## Result

Changed files (only the in-scope ones):

- `tests/conftest.py` — new autouse `_restore_bound_registry` fixture mirroring
  `_restore_global_grid_provider`: saves `rules_hooks.bound_registry()` before each test and
  rebinds it after, so a test that binds another registry (PAX or any other) cannot leak it
  into the next test on the same worker.
- `tests/factions/test_flows_pax_notes.py` — the 17 bare `rules_hooks.bind_registry(pax_registry)`
  calls are gone: the 15 in test bodies now wrap the rest of the body in
  `with bound_registry(pax_registry):` (from `tests.pax_kit`), the 2 in the state-builder helpers
  (`_ms_secondary_state`, `_pop_state`) were removed and their 5 caller tests wrap their bodies
  instead (the helpers only build state; the callers keep using the bound registry afterwards via
  `_core_play`/`_core_row`). Three lines pushed over the 100-char limit by the extra indent were
  re-wrapped. No bare binds remain in the file.

QA (commands from `## QA`, run in this session):

- `uv run pytest -q -p no:xdist tests/factions/test_flows_pax_notes.py tests/factions/test_rulings_hacan.py`
  — green: `76 passed in 25.22s`.
- `uv run pytest -q -n auto --dist worksteal tests/factions` — `3 failed, 2121 passed, 2 xfailed`.
  The 3 failures (`test_flows_jolnar.py::test_sucaban_sam_wyskakuje_przy_platnym_badaniu`,
  `test_flows_titans.py::test_tellurian_w_oknie_przypisania_trafien`,
  `test_flows_letnev.py::test_munitions_oferta_i_przerzut_sam_wyskakuje`) are **not** from this
  ticket: they fail identically single-worker with the new fixture temporarily disabled (and the
  `test_flows_pax_notes.py` wrap cannot affect them), i.e. they are red in the current tree with
  parallel builders' uncommitted `src/` changes. The Hacan autofactories tests passed under xdist.
- `uv run ruff check tests/conftest.py tests/factions/test_flows_pax_notes.py` — `All checks passed!`
- `uv run mypy tests/conftest.py tests/factions/test_flows_pax_notes.py` — `Success: no issues found in 2 source files`

Note on the sequential Done-when command: it already passed before the change in this tree
(`76 passed`), because in file order the Hacan module's own registry-requesting tests rebind the
official registry before the autofactories tests run; the leak only bites under xdist scheduling.
Anti-vacuity was therefore demonstrated with targeted one-worker sequences (below) instead of
that command.

### Anti-vacuity

Probe (temporary `tests/test_t0450_probe.py`, created for this proof and deleted afterwards):
`test_probe_a_binds_official` asserts `rules_hooks.bound_registry() is registry` (session fixture),
`test_probe_b_binds_pax_bare` then binds a PAX registry bare, `test_probe_c_bound_is_official_again`
asserts the bound registry is the session `registry` again.

- Baseline (both steps not applied), synthetic sequence
  `uv run pytest -q -p no:xdist tests/test_t0450_probe.py` — FAILED at
  `tests/test_t0450_probe.py:19: assert rules_hooks.bound_registry() is registry`
  (`1 failed, 2 passed`): the bare PAX bind leaked into probe_c.
- Baseline, real-leak sequence (`test_probe_a_binds_official`, then
  `test_pax_gift_token_survives_losing_the_strategy_card` from `test_flows_pax_notes.py`, then
  `test_probe_c_bound_is_official_again`) — FAILED at the same assertion line 19 (`1 failed, 2 passed`).
- With both steps applied: both sequences green (`3 passed` each).
- Revert check: the autouse fixture's decorator was commented out with the edit tool in
  `tests/conftest.py` only, the synthetic probe sequence failed again at line 19
  (`1 failed, 2 passed`), then the decorator was restored with the edit tool and the probe passed
  (`3 passed`). No git stash/checkout/restore was used.

Skipped checks: none from `## QA`. The probe file was removed before closing, so it is not part
of the change set.

Open questions: none. The 3 unrelated xdist failures above belong to the parallel builders'
in-flight `src/` changes in this tree, not to this ticket.
