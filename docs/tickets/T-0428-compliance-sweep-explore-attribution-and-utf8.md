---
id: T-0428
title: Compliance sweep credits exploration archetype tests, and prints on a Windows console
status: open
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Release-gate row B ("card does what the text says") counts only real gaps. Today 34 official / 41 PAX
exploration cards stay "untested" although archetype tests exist (T-0359), and
`uv run python -m src.audit.compliance_sweep` crashes on a Windows console with `UnicodeEncodeError` (cp1250,
the `✅` glyph). After this ticket an explore card is "untested" only if no test exercises its archetype, and the
command prints on any console.

## Context

- Definition of untested: `src/audit/compliance_sweep.py:55` (no `@covers` flow and no `@ruling` test names the
  component; a ruling status does not count, `:29-30`). Gate row B: `src/audit/gate.py:118-156`.
- Follow-up recorded in `docs/tickets/QUEUE.md:273` (orchestrator 2026-12-12): "17 explores stay `untested` in
  row B although tests exist; tirules sections empty so no @ruling ids". Archetype tests:
  `tests/rulings_general/test_rulings_exploration.py`, `tests/test_exploration.py` (T-0358/T-0359 owned the
  attribution for explores/planets via `tests/rulings.py`).
- Current untested explores (official): biotic, cm1-3, cybernetic, ds, dw, ent, exp1-3, gamma, gw, kel1-2, lc1-2,
  ls, majent, minent, mo1-3, ms1-2, mw, propulsion, pw, rw, toe, vfs1-3, warfare (run the command below for PAX).
- Attribution must be explicit and checkable: an archetype test names the explore ids it covers (a decorator or
  a module-level mapping the sweep reads), never a fuzzy name match. Copies of one card (cm1/cm2/cm3) are covered
  by one test of the archetype.
- Encoding: same fix pattern as T-0287 (`sys.stdout.reconfigure(encoding="utf-8")` guarded for non-reconfigurable
  streams) at `compliance_sweep.py:1437-1443` (`main`).

## Steps

1. `tests/rulings_general/test_rulings_exploration.py` / `tests/test_exploration.py` - mark each archetype test
   with the explore ids it proves (use the existing `@covers`/`@ruling` mechanism the sweep already reads if it
   fits; otherwise one explicit mapping the sweep imports).
2. `src/audit/compliance_sweep.py` - read that attribution; stdout reconfigure in `main`.
3. `tests/test_compliance_sweep.py` (or the sweep's existing test file) - a covered archetype id is not untested;
   an explore with no archetype test still is; `main` runs with a cp1250 stdout.
4. Regenerate: `uv run python -m src.audit.compliance_sweep --write` and `uv run python -m src.audit.gate --write`.

## Done when

- Explore ids with an archetype test leave the Untested list in both content sets; the remaining ones are listed
  in `## Result` with the reason. Command prints on PowerShell without `PYTHONIOENCODING`.

## QA

```bash
uv run pytest -q tests/test_compliance_sweep.py tests/rulings_general/test_rulings_exploration.py tests/test_exploration.py tests/test_ruling_coverage.py
uv run python -m src.audit.compliance_sweep
uv run ruff check src/audit/compliance_sweep.py tests
uv run mypy src/audit/compliance_sweep.py
```

## Out of scope

- New explore behaviour, other categories (T-0429..T-0432).
