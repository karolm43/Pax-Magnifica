---
id: T-0224
title: PAX Claire Gibson lands infantry on planets along the route right after the move
status: done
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

## Result

### Changed files

- `src/core/hooks/factions/sol.py` - removed `declare_partial` for `leaders:solcommander`; new PAX offer at
  `SHIPS_MOVED`/AFTER (`_pax_landing_ready`, `_pax_landing_planets`, `_pax_landing_infantry`,
  `pax_landing_inputs`, `claire_gibson_pax_landing`). One planet pick per transported infantry, planets on the map;
  the answer lands via `unit_ops.transfer_units` and writes one `ability_notes` entry per planet.
- `src/core/game_state.py` - `MoveRecord` docstring: the one rule use (the landing offer needs the cargo list).
- `docs/rules_pax/C_leaders.md` - Claire landing point `[C]` -> `[U]` (`user 2026-12-08`, ticket T-0224);
  implementation-gap entry removed.
- `docs/rules/R61.md:87` - `solcommander` no longer `partial`; describes the post-move landing offer.
- `docs/PAX_COVERAGE.md` - regenerated with `uv run python -m src.audit.pax_coverage --write`.
- `tests/factions/test_flows_sol.py` - `_pax_landing_move` helper + landing and decline flows (incl. the
  `ref={"kind":"planet"}` map-target shape).
- `tests/engine/test_legal_windows.py` - the bot has an accepted answer that really lands the infantry.
- `tests/test_activity.py` (appended last) - two `ability_used` facts, one per planet, with `position`/`planet`/`units`.
- `tests/pax_rulings_status.json` - `C_leaders/claire-gibson/3` -> `covered-by-flow` (new flow test).
- `tests/test_pax_leaders_a.py` - solcommander case no longer `partial` (the card is `coded` now).
- `tests/test_pax_literal_guard.py` - updated `solcommander` counts after the `declare_partial` removal and the new
  hook (`_pax_landing_ready` carries the display word `tactical`).
- `frontend/src/domains/offers/SlotsMapField.test.tsx` - the landing input shape becomes one map field: one click per
  infantry, the same planet twice = x2.

`movement.py` / `move_fleet` / the move API were not touched (out of scope). The transported infantry are read from
the move's own `last_move.cargo`, capped by the infantry still in the destination space area - that answers "which
infantry counts as transported" when a reaction has already removed some (only those still there can land).

### QA

- `uv run pytest -q tests/factions/test_flows_sol.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/factions/test_flow_coverage.py tests/test_tickets.py` -> **131 passed**
- `uv run pytest -q tests/engine/test_legal_windows.py` -> **31 passed**
- `uv run ruff check src/core/hooks/factions/sol.py` -> **All checks passed**
- `uv run mypy src/core/hooks/factions/sol.py` -> **Success: no issues found in 1 source file**
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` -> **exit 0**
- `cd frontend && npx vitest --run src/domains/offers` -> **16 files, 80 tests passed**
- Extra (guards touched by the change): `uv run pytest -q tests/test_pax_literal_guard.py tests/test_pax_leaders_a.py tests/test_pax_coverage.py tests/test_pax_windows_guard.py` -> **81 passed**
- Extra: `uv run pytest -q tests/factions/test_sol.py tests/factions/test_rulings_sol.py tests/test_movement_route.py tests/test_pax_ruling_coverage.py` -> **79 passed**
- Extra: `uv run python -m src.audit.pax_coverage --write` -> wrote `docs/PAX_COVERAGE.md`.
- Not run: the full backend suite and `tests/engine/` (out of the ticket QA); no engine simulation files touched.

### Anti-vacuity

Temporarily disabled the production hook (`_pax_landing_ready` returned `False`), ran the four new tests, restored.

| Test | Failing line (disabled) | Green (restored) |
|---|---|---|
| `tests.factions.test_flows_sol::test_pax_claire_gibson_lands_infantry_along_the_route` | `test_flows_sol.py:252: AssertionError: assert False` (`has_offer('Claire Gibson')`) | 1 passed |
| `tests.factions.test_flows_sol::test_pax_claire_gibson_keeps_infantry_in_space_when_declined` | `test_flows_sol.py:273: AssertionError: assert False` (`has_offer('Claire Gibson')`) | 1 passed |
| `tests.test_activity::test_pax_claire_gibson_landing_reaches_the_feed` | `test_activity.py:2291: StopIteration` (no offer) | 1 passed |
| `tests.engine.test_legal_windows::test_pax_claire_gibson_landing_offer_has_a_landing_answer` | `test_legal_windows.py:983: AssertionError: assert [] == ['p1']` (no offer) | 1 passed |

Frontend: no production change in `frontend/src` (the existing `SlotsMapField`/`GroupedMapField` already renders
this input shape). The vitest is a contract test for that renderer with the Claire inputs; the flow test now pins the
backend side of the same contract (`meta.ref = {kind: planet}`).

### Open questions

None blocking.

- `docs/PAX_COVERAGE.md` regeneration also refreshed rows that were stale relative to already-merged code
  (`bsp_gls`, `bsp_ie`, `bsp_confusing_legal` -> `coded`; `bsp_solagent` change class). They are generated, not
  edited by hand; no code of this ticket changed those cards.

### Fix round 1 (review)

Changes:

- **Intermediate systems + ownership tests.** `_pax_landing_move` now starts the infantry in the source space area, so the
  middle system is a pure intermediate system, and takes `middle_owner` / `target_owner`.
  - `test_pax_claire_gibson_lands_on_an_intermediate_system` - both the intermediate and the destination Sol planet are
    offered (map refs), and landing on the intermediate one moves the infantry there.
  - `test_pax_claire_gibson_skips_a_route_planet_of_another_player` - a foreign-owned route planet is not an option.
  - `test_pax_claire_gibson_no_offer_without_own_planet_on_the_route` - every route planet foreign => no offer.
- **Count only the carried infantry** (`sol.py`): `min(carried, present)` -> `carried` when the destination space area
  still holds all of them, otherwise 0 (a reaction that removed carried infantry leaves a pool that no longer proves
  which infantry were carried). The dead `if total > available` check is gone.
- **Cargo comes from `build_move_record`.** The bot test builds `last_move` with the production
  `movement_paths.build_move_record` and asserts the cargo it filled; a new parametrized test proves empty cargo,
  another move's record and a partially removed cargo all give no offer.
- **Hook coverage regenerated**: `uv run python -m src.audit.hook_coverage --write` (`docs/POKRYCIE_HOOKOW.md`,
  `docs/pokrycie_hookow/hooki.md`; the generated total also picks up recently merged agenda hooks).
- Nits: dead check dropped; extra blank lines removed (`tests/test_activity.py`,
  `tests/engine/test_legal_windows.py`); the `bsp_solagent` note in the Result above corrected (stale committed row).
- Follow-up recorded, engine unchanged: the bot's one-input variants vary only the first choice, so of two
  transported infantry only one gets a landing answer (`tests/engine/test_legal_windows.py` comment).

QA (fix round):

- `uv run pytest -q tests/factions/test_flows_sol.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/factions/test_flow_coverage.py tests/test_tickets.py tests/test_hook_coverage.py` -> **142 passed**
- `uv run pytest -q tests/engine/test_legal_windows.py` -> **34 passed**
- `uv run ruff check src/core/hooks/factions/sol.py ...` -> **All checks passed**
- `uv run mypy src/core/hooks/factions/sol.py` -> **Success: no issues found in 1 source file**
- `uv run pytest -q tests/test_pax_literal_guard.py tests/test_pax_leaders_a.py tests/test_pax_coverage.py tests/test_pax_windows_guard.py` -> **81 passed**
- `cd frontend && npx vitest --run src/domains/offers` -> **16 files, 80 tests passed**
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` -> **fails outside my scope**: one unused import in
  `src/domains/cards/components/ActionCardDetailsCard.tsx` from another builder's in-flight T-0232 work (working tree);
  no error in `src/domains/offers`. That file was not touched.

Anti-vacuity (fix round):

| Temporarily broken | Test | Failing line |
|---|---|---|
| `_pax_landing_planets` narrowed to `route[-1:]` | `test_pax_claire_gibson_lands_on_an_intermediate_system` | `test_flows_sol.py:258: assert {'205|newalbion', 'none'} == {'103|lodor', ...}` |
| ownership filter dropped | `test_pax_claire_gibson_skips_a_route_planet_of_another_player` | `test_flows_sol.py:287: assert '103|lodor' not in {...}` |
| ownership filter dropped | `test_pax_claire_gibson_no_offer_without_own_planet_on_the_route` | `test_flows_sol.py:301: assert not True (has_offer('Claire Gibson'))` |
| count read from the space pool (`present`) | `test_pax_claire_gibson_no_offer_without_carried_infantry[cargo0-route0]` | `test_legal_windows.py:1048: assert not [PendingOffer(...)]` |
| count read from the space pool (`present`) | `test_pax_claire_gibson_no_offer_without_carried_infantry[cargo2-route2]` | `test_legal_windows.py:1048: assert not [PendingOffer(...)]` |
| old `max(0, min(carried, present))` | `test_pax_claire_gibson_no_offer_without_carried_infantry[cargo2-route2]` | `test_legal_windows.py:1048: assert not [PendingOffer(...)]` |

Each was restored and the full fix-round QA above is green.
