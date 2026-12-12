---
id: T-0361
title: Row B: API flow scenarios for the Illusion and Phantasm planet offers
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

A player who controls Illusion or Phantasm can exhaust it and place fighters through the real API, proven
by a flow scenario, and the flow guard accepts `@covers("planets:...")`.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave1_b_untested.md` (classification of all 332 row-B offenders) and its "Proposed fix slices" `:374-380`.
- Rule: a test may cite a ruling only after its body asserts every clause of that ruling (body-check);
  `(a)` rows are suspects - verify each before marking. Guard `tests/test_ruling_coverage.py`; sweep
  `src/audit/compliance_sweep.py`; gate row B `uv run python -m src.audit.gate --write`.
- `tests/rulings_status.json` edits for points this ticket proves: list the point ids in `## Result`; the
  orchestrator applies the deletions at commit time (shared file, many tickets).
- Rows (`wave1_b_untested.md:379`): `planets:illusion`, `planets:phantasm` (both sets, the only (b) rows).
  Flow harness: `tests/factions/flow_harness.py`; guard `tests/factions/test_flow_coverage.py:118-123`
  rejects keys outside faction components + action cards - extend its known set for planets with a
  player-usable offer. Depends on T-0358 (CARD_FILES).

## Steps

1. `+tests/factions/test_flows_planets.py` - one scenario per planet (offer pops up, exhaust, fighters placed,
   Activity entry).
2. `tests/factions/test_flow_coverage.py` - allow `planets:` keys of planets with an offer.

## Done when

- Both scenarios green; guard green; the rows leave `untested`.

## QA

```bash
uv run pytest -q tests/factions/test_flows_planets.py tests/factions/test_flow_coverage.py
uv run ruff check tests/factions/test_flows_planets.py tests/factions/test_flow_coverage.py
uv run mypy tests/factions/test_flows_planets.py
```

## Out of scope

- Frontend.

## Result

Changed files:

- `+tests/factions/test_flows_planets.py` — one API flow per planet (`@covers("planets:illusion")`,
  `@covers("planets:phantasm")`), sharing one helper: God-Mode gives `me` control of the planet
  (`controlled_planets` + `planet_owners` + `added_planets`, as a frontier token would) and a
  carrier in a plain system; activating that system and ending the turn pops the Flight Academy
  offer in `/offers` (asserted `source == planets:<id>`, inputs `position`/`count`, fleet position
  among the options, count max 2); accepting places 2 fighters, exhausts the legendary ability
  card (`exhausted_legendaries`) and leaves a `units`/`fighter` +2 Activity fact.
- `tests/factions/test_flow_coverage.py` — `planet_offer_keys()` adds `planets:<planet>` keys of
  planets with an optional/decide hook to the typo guard's known set.
- This ticket. No production code touched; no `tests/rulings_status.json` points proven by this
  ticket (flow rows only).

QA (all run in this session):

- `uv run pytest -q tests/factions/test_flows_planets.py tests/factions/test_flow_coverage.py`
  → `5 passed`.
- `uv run ruff check tests/factions/test_flows_planets.py tests/factions/test_flow_coverage.py`
  → no issues.
- `uv run mypy tests/factions/test_flows_planets.py tests/factions/test_flow_coverage.py`
  → no issues.
- Sweep spot-check (`compliance_sweep.collect` for official and PAX registries):
  `planets:illusion` and `planets:phantasm` now `flow=True, severity=ok` in both sets — the rows
  leave `untested`. (Read-only probe; no report files regenerated.)

### Anti-vacuity

Temporarily disabled only my guard hunk (`known |= planet_offer_keys(registry)` commented out in
`tests/factions/test_flow_coverage.py`) and ran
`uv run pytest -q tests/factions/test_flow_coverage.py::test_covers_wskazuje_prawdziwe_komponenty`:

```text
AssertionError: ['planets:illusion', 'planets:phantasm']
tests\factions\test_flow_coverage.py:144: AssertionError
1 failed
```

Then restored the line and re-ran the full QA above: `5 passed`, ruff/mypy clean. The two flow
scenarios themselves assert the visible API effects (offer in `/offers`, fighters placed,
legendary card exhausted, Activity fact), not just `@covers` presence.

Skipped checks: none of the ticket QA. Open questions: none.
