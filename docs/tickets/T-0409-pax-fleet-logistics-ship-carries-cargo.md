---
id: T-0409
title: PAX Fleet Logistics moved ship carries its fighters and ground forces
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

When a PAX player uses Fleet Logistics to move one ship to an adjacent system, they can bring fighters and ground
forces with it up to its capacity, chosen explicitly in the same window (no automatic pick).

## Context

- Ruling: `docs/rules_pax/C_technology.md:244` (`C_technology/fleet-logistics/8`): "The moved ship may transport
  fighters and ground forces up to its capacity."
- Card: `assets/data/technologies/black_spectrum.json:148`.
- Code: inputs `fleet_logistics_pax_inputs` offer only the ship (`src/core/hooks/technologies_pax.py:1451-1486`);
  the effect moves exactly one ship (`:1497`, `:1521`, `:1543-1545`). Central mover:
  `src/core/direct_move.py:86` `apply_moves` (already supports transported units - reuse it, do not move units
  by hand).
- Strict xfail to flip: `tests/test_pax_tech_faction.py:1451`
  (`test_pax_fleet_logistics_moved_ship_transports_cargo`).
- Frontend: the input must render in the existing effect-input window (units = large clickable chips, see
  AGENTS.md "Frontend conventions"); if the new input kind is not rendered generically, report it in `## Result`
  for a designer follow-up instead of editing `frontend/`.
- Guards: `tests/factions/test_flow_coverage.py` (flow exists for this component - extend it if it asserts the
  input list).

## Steps

1. `src/core/hooks/technologies_pax.py` - add a cargo input (fighters / ground forces in the ship's start system
   that the player owns, max = the ship's capacity minus nothing else carried) and pass the chosen cargo to
   `direct_move.apply_moves` together with the ship.
2. Validation: cargo over capacity or not in the start system -> `ValueError`.
3. `tests/test_pax_tech_faction.py` - remove the xfail; add an over-capacity rejection test.
4. Orchestrator at commit: drop the `todo` for `C_technology/fleet-logistics/8`, and the stale `todo` for
   `C_technology/space-dock-ii/1` (superseded by `/5`, `docs/rules_pax/C_technology.md:281`; its test already
   passes - `docs/tickets/T-0389-pax-todo-te-3-c-technology.md:120-122`).

## Done when

- The moved ship arrives with the chosen cargo; illegal cargo is refused with a player-facing message.

## QA

```bash
uv run pytest -q tests/test_pax_tech_faction.py tests/factions/test_flows_pax_tech.py tests/factions/test_flow_coverage.py
uv run ruff check src/core/hooks/technologies_pax.py
uv run mypy src/core/hooks/technologies_pax.py
```

## Out of scope

- `src/core/battle_units.py` (T-0408); `frontend/`.

## Result

- `src/core/hooks/technologies_pax.py`: cargo support for the PAX Fleet Logistics ACTION.
  New helpers `_fl_cargo_zones` (transportable units in the ship's start system, space area
  first then planets, each as `<position>|<type>|<index>`), `_fl_cargo_options` (per-ship
  option list plus the max picks its capacity allows, via `movement.ship_capacity` /
  `movement.cargo_capacity_used`), and `_fl_chosen_cargo` (validation -> `ValueError`:
  cargo not from the ship's start system, unknown/duplicate/out-of-range pick, or total
  capacity used over the ship's capacity; validated before anything is exhausted or paid).
  `fleet_logistics_pax_inputs` adds one conditional `cargo` multi field per ship (shown only
  when that ship's move is chosen, same `when_in` pattern as the payment blocks); `multi` is
  an existing generic input kind, so it renders in the existing effect-input window as
  clickable unit chips - no designer follow-up needed. The effect loads picked planet ground
  forces into the space area (`unit_ops.transfer_units`, the Benediction pattern) and then
  moves ship + cargo through `direct_move.apply_moves(..., fighters_free=False)`.
- `tests/test_pax_tech_faction.py`: strict xfail removed from
  `test_pax_fleet_logistics_moved_ship_transports_cargo` (now also checks the cargo form
  field and that the unchosen infantry stays); added
  `test_pax_fleet_logistics_moved_ship_transports_ground_forces` (planet infantry + mech +
  fighter ride along) and `test_pax_fleet_logistics_cargo_over_capacity_is_refused`
  (7 units on a capacity-6 carrier, and cargo from the wrong system; both refused with the
  tech unexhausted, TG unspent and the ship unmoved).
- QA (all green):
  - `uv run pytest -q tests/test_pax_tech_faction.py tests/factions/test_flows_pax_tech.py tests/factions/test_flow_coverage.py`
    -> 104 passed, 2 xfailed.
  - `uv run ruff check src/core/hooks/technologies_pax.py` -> no issues.
  - `uv run mypy src/core/hooks/technologies_pax.py` -> no issues.
- Skipped: none of the ticket QA. Full suite not run (parallel builders; ticket QA only).
  No `tests/factions/test_flows_pax_tech.py` change needed - it passes unchanged.

### Anti-vacuity

Temporarily disabled the production change by editing only
`src/core/hooks/technologies_pax.py` (`cargo_counts, cargo_zones = {}, {}` in place of the
`_fl_chosen_cargo(...)` call), then ran the new/flipped tests:

- `test_pax_fleet_logistics_moved_ship_transports_ground_forces` FAILED:
  `assert arrived.get("carrier", 0) == 1 and arrived.get("fighter", 0) == 1` ->
  `AssertionError: assert (1 == 1 and 0 == 1)` (tests/test_pax_tech_faction.py:1514).
- `test_pax_fleet_logistics_cargo_over_capacity_is_refused` FAILED:
  `Failed: DID NOT RAISE ValueError` (tests/test_pax_tech_faction.py:1547).
- `test_pax_fleet_logistics_moved_ship_transports_cargo` also failed (cargo assertions).

Change restored; the same tests then pass (see QA above: 104 passed).

### Attempt 2

Reviewer (SubQ) fixes:

- BLOCKER: `tests/test_pax_tech_generic_b.py::test_pax_fleet_logistics_never_moves_a_fighter`
  rewritten - the no-fighter assertion now scans only the field with key `"move"` (a fighter
  must never be the moved ship), and additionally asserts `000|fighter|0` IS offered in the
  `cargo` field (fighters stay valid cargo, fleet-logistics/8).
- SHOULD_FIX: `_FL_CARGO` now aliases the central `movement.CARGO_BASE_TYPES` (top-level
  `movement` import; iterated via `sorted(...)` for a deterministic option order) instead of
  duplicating the tuple. Behaviour unchanged (same three types) - a refactor, no new test.
- NITs: planet cargo labels use the display name
  (`registry.planets[zone].name`, the `:1096` pattern); `_fl_cargo_used` argument order aligned
  to `_fl_capacity` (`state, registry, player_id, base_type`); the now-redundant local
  `movement` imports in both helpers dropped. Added a label assertion ("... on Jord", not the
  raw id `jord`) to `test_pax_fleet_logistics_moved_ship_transports_cargo`.
- `tests/pax_rulings_status.json`: only the `"C_technology/fleet-logistics/8"` todo entry
  deleted (exact small replace; JSON re-parses, 96 entries remain).

QA (all green):

- `uv run pytest -q tests/test_pax_tech_faction.py tests/factions/test_flows_pax_tech.py tests/factions/test_flow_coverage.py tests/test_pax_tech_generic_b.py tests/test_pax_ruling_coverage.py tests/test_pax_literal_guard.py`
  -> 229 passed, 2 xfailed.
- `uv run ruff check src/core/hooks/technologies_pax.py tests/test_pax_tech_generic_b.py tests/test_pax_tech_faction.py`
  -> all checks passed.
- `uv run mypy src/core/hooks/technologies_pax.py tests/test_pax_tech_generic_b.py tests/test_pax_tech_faction.py`
  -> success, no issues.

Anti-vacuity (Attempt 2): temporarily disabled the fighter skip in `_fl_options`
(`if False:`) -> `test_pax_fleet_logistics_never_moves_a_fighter` FAILED at
`assert not any(value.startswith("000|fighter|") for value in move_values)`
(tests/test_pax_tech_generic_b.py:2083); restored -> passes. Temporarily reverted the planet
label to the raw id -> `test_pax_fleet_logistics_moved_ship_transports_cargo` FAILED with
`AssertionError: Spec Ops I on jord` vs expected `on Jord`; restored -> passes. The
central-set reuse and argument-order alignment are behaviour-preserving refactors (named as
such; the full QA above covers them).
