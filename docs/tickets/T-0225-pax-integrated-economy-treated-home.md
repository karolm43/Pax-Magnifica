---
id: T-0225
title: PAX Integrated Economy works from a dock treated as home
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

The Black Spectrum combo works: production by a PAX space dock that is treated as being in the home system
(Space Dock II, Floating Factory II, Dimensional Tear II, Helios V2) lets
Integrated Economy place units in adjacent systems, and its ACTION gives back the command token. The adjacent
allowance cannot be reused by producing several times in one production use.

## Context

- User decision 2026-12-08 (final): a treated-home dock counts for "in your home system" in both clauses of
  Integrated Economy (placement AND the ACTION's command token). This reverses `docs/rules/R67.md:176-177` and
  `docs/rules_pax/C_units.md:29` for Integrated Economy only.
- Card: `assets/data/technologies/black_spectrum.json:20`. Units: `assets/data/units/black_spectrum.json:86-87,
  106-107,122-123,314-315,334,351`.
- Engine: condition `src/core/production.py:1313-1317` (true home only, `board_graph.is_home_for_player(position=)`);
  treated-home helpers `board_graph.py:234-355` (`_dock_home`, `is_treated_home_dock`, `dock_home_positions`);
  ACTION refund `src/core/hooks/technologies_pax.py:1329`.
- Not in scope (user 2026-12-08): `bsp_celdauri_spacedock2` and `bsp_mykomentori_spacedock2` belong to another
  mod's factions, not to PAX. Leave them untouched.
- Night audit finding: `validate_adjacent` (`production.py:1215-1222`) checks only this call's items, so two
  produce calls put 2 units adjacent with an allowance of 1; must total `state.production_adjacent`.
- Check (test, fix only if broken): a produced fighter placed adjacent ignores the destination's capacity
  (`production.py:1173-1175`, `:1822-1831`).

## Steps

1. `src/core/production.py` — the home condition asks whether the producing dock is treated home (true home still
   counts); the allowance totals the whole production use.
2. `src/core/hooks/technologies_pax.py:1329` — the ACTION refund uses the same condition.
3. Docs: `docs/rules_pax/C_technology.md:221` → `[U]` (`user 2026-12-08`); `C_units.md:29` and `R67.md:176-177`
   note the Integrated Economy exception; `tests/pax_rulings_status.json`.
4. Tests: `tests/test_pax_tech_generic_b.py` — split :600-641 (plain non-home dock → 0; Space Dock II → allowance
   and adjacency); two produce calls cannot exceed the allowance; the token refund from a
   treated dock; fighter capacity case. API flow in `tests/factions/test_flows_pax_tech.py`.

## Done when

- A player producing at a Space Dock II outside the home system can place units into adjacent systems and gets
  the command token from the ACTION; the allowance holds across calls.

## QA

```bash
uv run pytest -q tests/test_pax_tech_generic_b.py tests/factions/test_flows_pax_tech.py tests/test_production.py tests/test_pax_ruling_coverage.py tests/test_tickets.py
uv run ruff check src/core/production.py src/core/board_graph.py src/core/hooks/technologies_pax.py
uv run mypy src/core/production.py src/core/board_graph.py src/core/hooks/technologies_pax.py
```

## Out of scope

- Objectives "outside your home system", the ground-force placement assumption (`C_technology.md:225`),
  `frontend/**` (the window follows `allowance`).

## Result

### Changed files

- `src/core/production.py` — new `production_in_home_system` (true home, or a producing space dock the PAX unit
  data treats as home: planet dock asks its own planet, a floating dock asks its position with
  `base_type="spacedock"` — same shape as `sarween_home_production`); `integrated_economy_allowance` reads it;
  `validate_adjacent` starts its total from `state.production_adjacent`, so the allowance is per PRODUCTION use.
- `src/core/hooks/technologies_pax.py` — the ACTION's token refund asks `production.production_in_home_system`
  (local import, cycle-safe) instead of the plain position check.
- `src/core/board_graph.py` — not changed (the helpers already existed); only ran through QA.
- `docs/rules_pax/C_technology.md` — Integrated Economy point 5 promoted to `[U]`, treated dock + per-use
  allowance, `user 2026-12-08`.
- `docs/rules_pax/C_units.md` — the treated-home point now says Integrated Economy returns the token (reverses
  the 2026-12-05 answer for this card only).
- `docs/rules/R67.md` §67.7 — the same exception in the Integrated Economy sentence.
- `tests/pax_rulings_status.json` — `C_technology/integrated-economy/5` → `covered-by-flow` with the API scenario.
- `tests/test_pax_tech_generic_b.py` — new `_ie_treated_dock_state`; tests: Space Dock II outside the home system
  gives allowance 1 and places a unit adjacent; the ACTION refunds the token from a treated dock; earlier
  placements count against the allowance; an adjacent fighter is placed without a destination capacity check.
- `tests/factions/test_flows_pax_tech.py` — API scenario: PAX game, dock on a non-home planet, ACTION through
  `/tactical/component-action`, token refunded, `/tactical/produce` places the destroyer in the adjacent system.
- `tests/test_production.py` — the cumulative-adjacent-allowance guard on a pre-filled `production_adjacent`.
- `docs/tickets/T-0225-...md` — Goal/Steps updated by the user's scope correction (other mod's docks removed;
  no data, hook or test for them). Nothing was changed for them before that correction either.

### QA (run in this session)

```text
uv run pytest -q tests/test_pax_tech_generic_b.py tests/factions/test_flows_pax_tech.py tests/test_production.py tests/test_pax_ruling_coverage.py tests/test_tickets.py
89 passed in 4.89s

uv run ruff check src/core/production.py src/core/board_graph.py src/core/hooks/technologies_pax.py
Ruff: No issues found

uv run mypy src/core/production.py src/core/board_graph.py src/core/hooks/technologies_pax.py
Success: no issues found in 3 source files
```

Skipped: the full suite (harness rule: targeted only), frontend QA (no `frontend/**` change),
`tests/engine/` (engine untouched), no full `test_pax_literal_guard.py` run (no data/literal change).

### Anti-vacuity

Temporarily reverted the production change (allowance → plain `is_home_for_player(position=)`, `total = 0` in
`validate_adjacent`, ACTION refund → plain position check) and ran the new tests:

- `test_pax_integrated_economy_treats_a_space_dock_two_as_home` — `tests/test_pax_tech_generic_b.py:680:
  assert production.integrated_economy_allowance(state, pax_registry, "p1") == 1` → `assert 0 == 1`.
- `test_pax_integrated_economy_action_returns_the_token_from_a_treated_dock` —
  `tests/test_pax_tech_generic_b.py:710: assert started.players["p1"].tactical_cc == tactical_before + 1` →
  `assert 3 == (3 + 1)`.
- `test_pax_integrated_economy_adjacent_allowance_is_per_production_use` — `Failed: DID NOT RAISE ValueError`
  (the earlier adjacent placement was no longer counted).
- `test_integrated_economy_adjacent_allowance_is_per_production_use` — `tests/test_production.py:412:
  Failed: DID NOT RAISE ValueError`.
- `test_pax_integrated_economy_adjacent_fighter_ignores_the_destination_capacity` — `ValueError: No effect lets
  you place produced units in an adjacent system` (no placement without the treated-home condition; the test
  covers the placement path, the capacity part is unchanged behaviour).
- `test_pax_integrated_economy_from_a_treated_space_dock_two` — `tests/factions/test_flows_pax_tech.py:90:
  assert 3 == (3 + 1)` (the API ACTION did not refund the token).

Restored the change and re-ran the QA block above: 89 passed, ruff/mypy clean.

### Open questions

- `integrated_economy_destinations` (the production window) still offers destinations after an earlier produce
  call used the allowance; only `validate_adjacent` enforces the per-use cap. The ticket puts the window out of
  scope ("the window follows `allowance`"), so the UI can show a destination the next call then rejects with 422
  — worth a follow-up if the window is expected to shrink after the first placement.

