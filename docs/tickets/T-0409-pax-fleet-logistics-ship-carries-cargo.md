---
id: T-0409
title: PAX Fleet Logistics moved ship carries its fighters and ground forces
status: open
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
