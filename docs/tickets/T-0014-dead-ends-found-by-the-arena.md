---
id: T-0014
title: Remove two dead ends where a player has no legal way to continue
status: done
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

Two situations stop the game for good, for people as well as bots, and must not happen any more:
using Sling Relay when no ship can be produced, and playing Strategize for Construction when no
structure can be placed.

## Context

- Found by the bot arena (T-0010). Repro files with the full state: copy of
  `arena_reports/failures/match_seed1-r2.json` (Sling Relay) and
  `arena_reports/failures/match_seed2-r0.json` (Strategize). `state` -> `GameState.model_validate`,
  `map` -> `HexGrid.from_placements`. The folder is git-ignored, so tests must build their own state.
- Sling Relay: `src/core/hooks/technologies_actions.py` (`sling_relay_inputs`, `sling_relay`) opens
  a `mandatory=True` grant; `production.skip_grant` refuses to skip it. With 0 resources and 0
  trade goods, or with no ship left in reinforcements, nothing can be produced. Check the rulings in
  `docs/rules_tirules/C_technology.md` and the Sling Relay entry in `docs/rules/` first.
- Strategize: `strategic_action.secondary_pass_forbidden` already promises "a Strategize secondary
  that cannot be resolved can still be passed (no dead end)" (user decision 2026-11-28), but
  `_resolvable` does not recognise Construction with an empty `placeable` (and no board source).
  Other cards signal this with `follow_blocked` in their options (see
  `core/strategy_cards/leadership.py`).
- Other mandatory grants and offers may share the first problem: search for `mandatory=True` on
  `ProductionGrant`.

## Steps

1. `src/core/hooks/technologies_actions.py` - offer only systems in which at least one ship can
   really be produced now (cost, reinforcements, blockade and zone rules through the existing
   `core/production` checks, not a copy of them); no such system = the card has no legal target, so
   `has_legal_answer` makes it unplayable. `sling_relay` itself rejects the same case.
2. The same guard for every other mandatory `ProductionGrant`, if its source can reach it.
3. `src/core/strategy_cards/construction.py` and / or `strategic_action._resolvable` - a secondary
   with nothing to place is not resolvable: it reports why (`follow_blocked`), and the Strategize
   player may pass. Check the remaining cards for the same hole (Diplomacy with no exhausted planet,
   Technology with nothing to research or pay, Warfare without a producer, Imperial with an empty
   deck) and cover them if they are dead ends.
4. `docs/rules/` - one line in the sections of these two components.
5. Tests: `tests/test_technologies_actions.py` or the file that covers Sling Relay today,
   `tests/test_strategic_action.py` or the Strategize test file: no money, no ships in
   reinforcements, one affordable ship (still works); Strategize + Construction with no legal
   placement may pass and the window closes; with a legal placement the pass stays forbidden.

## Done when

- In both states a legal action exists and the game goes on; normal use of both cards is unchanged.

## QA

```bash
uv run pytest -q -n 4 tests -k "sling or strategize or construction or secondary or production_grant" --ignore=tests/engine
uv run ruff check src/core tests
uv run mypy src/core
```

## Result

**Changed files**

- `src/core/production.py` — new read helper `producible_ships(state, registry, player_id, grant, *, grid=None)`:
  every ship type is validated by `validate_production` (grant limits, blockade, cost/budget) and by
  `board_reinforcements.can_place` (reinforcements or a unit taken from the board); the grant is
  installed on a shallow `model_copy` (no mutation). `grid` widened to `HexGrid | None` in
  `validate_production` / `remaining_production` / `production_limit` / `system_production_value`
  (the map graph is not part of the production limit — card effects have no grid).
- `src/core/hooks/technologies_actions.py` — `sling_relay_grant()` is the ONE definition of the
  grant; `sling_relay_inputs` offers only a dock system where at least one ship can really be
  produced now (no system ⇒ no option ⇒ `has_legal_answer` false ⇒ card unplayable);
  `sling_relay` rejects the same case before exhausting the card.
- `src/core/strategy_cards/construction.py` — secondary options (`step is None`) carry
  `follow_blocked` when `_placeable` is empty (incl. board sources), so `strategic_action._resolvable`
  is false and the Strategize player may pass; the `_secondary` raise stays as the backstop.
- `src/core/strategy_cards/warfare.py` — same `follow_blocked` for a secondary with no unit with
  PRODUCTION in the home system (the other card of the set that was a hard dead end).
- `docs/rules/R57.md` 57.1, `docs/rules/R30.md` 30.12 and 30.11 — one line each for the new rule.
- Tests: `tests/test_technologies_actions.py` (no money ⇒ no system offered, 1 TG ⇒ offered again;
  empty reinforcements without a board source ⇒ not producible, with a board source ⇒ producible),
  `tests/test_action_cards_board.py` (Strategize + Construction: no place ⇒ may pass and the window
  closes; a legal place ⇒ pass still forbidden and follow places the PDS).
  `tests/rulings_general/test_rulings_economy.py`, `tests/rulings_general/test_rulings_exhaust_ready.py`
  — those two Sling Relay states had 0 resources/0 TG (i.e. they were exactly the dead end); each
  now gives the player 1 TG so the ruling under test still has a payable production.

**Other cards checked (ticket step 3), no change needed:** Leadership and Technology already report
`follow_blocked`; Diplomacy (no exhausted planet), Imperial (empty secret deck) and Politics (empty
action deck) resolve as legal no-ops (`ready_planets_by_choice([])`, `draw` returns early, draw
returns 0) — no ValueError, so no dead end.

**QA (real output)**

- `uv run pytest -q -n 4 tests -k "sling or strategize or construction or secondary or production_grant" --ignore=tests/engine`
  → `125 passed in 11.21s`
- `uv run ruff check src/core tests` → `All checks passed!`
- `uv run mypy src/core` → `Success: no issues found in 262 source files`
- Extra (not in the ticket): `uv run pytest -q tests/test_technologies_actions.py tests/test_action_cards_board.py
  tests/rulings_general/test_rulings_economy.py tests/rulings_general/test_rulings_exhaust_ready.py` → `158 passed`.
- Extra: full `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` → `6244 passed, 112 skipped`,
  3 failures: `tests/test_central_points.py` (2) about `src/engine/simulate.py` `setattr`/field writes and
  one `tests/test_variants.py::test_effects_route_to_variant_version` that passes in isolation and did not
  fail in the previous run — all from other agents' in-flight `engine/`/`api/` edits, not these files.

**Skipped:** `tests/engine/` (slow, out of scope, being edited concurrently); frontend QA (backend-only).
Repro states verified directly: the Sling Relay repro now yields `producible_ships == []` (budget 0) and the
Strategize repro yields `pass_forbidden == False` + `follow_blocked`.

**Open questions:** none. Note for the orchestrator: `src/engine` still enumerates a technology ACTION even
when its form has no legal answer (params `{}` ⇒ `validate_params` error); it is out of this ticket's scope.

## Out of scope

- `src/engine/**`, `src/arena/**`, frontend.
