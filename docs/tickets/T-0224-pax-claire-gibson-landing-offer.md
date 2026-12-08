---
id: T-0224
title: PAX Claire Gibson lands infantry on planets along the route right after the move
status: open
owner: builder
scope: mixed
created: 2026-12-08
---

## Goal

When the Sol player with the PAX commander Claire Gibson unlocked finishes moving, a decision pops up: land the
transported infantry on their own planets along the movement path. The player picks the planets on the map and
how many infantry go to each; declining keeps the infantry in the space area.

## Context

- User decision 2026-12-08 (final): a post-move offer, planets along the route (intermediate systems included).
- Card: `assets/data/leaders/black_spectrum.json:118-119` ("... and you can land infantry on your planets along
  their movement path").
- Rulings: `docs/rules_pax/C_leaders.md:90-92` (landing point, `todo`), gap `:417-421`; `docs/rules/R61.md:87`;
  ticket T-0202 open question 3.
- Hook point: `movement.fire_ships_moved` (`src/core/movement.py:1361-1388`) fires `SHIPS_MOVED/AFTER` with `route`
  in ctx; same family of offers: `ghost.py:1002,1122`, `empyrean.py:284`. The reaction window opens at the same
  moment (`reactions_tactical.py:198`) — order the offer before or after it without a stall.
- Planets are chosen on the map (AGENTS.md frontend rule); the generic offer window must show a map pick.

## Steps

1. `src/core/hooks/factions/sol.py` — remove `declare_partial` (:424-428); register the optional PAX offer at
   `SHIPS_MOVED/AFTER` (only infantry carried by the Sol ships that moved; only Sol-controlled planets in route
   systems); the answer places infantry through `unit_ops`.
2. Docs: `C_leaders.md` point → `[U]` (`user 2026-12-08`), gap removed; `R61.md:87`; `docs/PAX_COVERAGE.md`
   via `uv run python -m src.audit.pax_coverage --write`.
3. Tests: unit + API flow `tests/factions/test_flows_sol.py`; bot answer in `tests/engine/test_legal_windows.py`;
   Activity line (`tests/test_activity.py`, append only).
4. Frontend: the offer shows planets as map targets (plain UI, existing offer form); vitest in
   `frontend/src/domains/offers`.

## Done when

- After a move, the Sol player sees the landing decision, picks planets on the map, infantry land there.

## QA

```bash
uv run pytest -q tests/factions/test_flows_sol.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/factions/test_flow_coverage.py tests/test_tickets.py
uv run pytest -q tests/engine/test_legal_windows.py
uv run ruff check src/core/hooks/factions/sol.py
uv run mypy src/core/hooks/factions/sol.py
cd frontend && npx tsc --noEmit -p tsconfig.app.json && npx vitest --run src/domains/offers
```

## Out of scope

- Movement rules, `move_fleet`, the move API schema, other leaders.
