---
id: T-0357
title: PAX Enervate: the Obsidian player chooses the order of the puppeted players' strategic actions
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

When Enervate makes several puppeted players resolve a strategic action, the Obsidian (Firmament) player
picks who goes next each time, instead of the engine using plot-token order.

## Context

- User ruling 2026-12-12 (recorded by T-0354 in `docs/rules_pax/F_firmament.md:45`). Depends on T-0354.
- Code today: `src/core/hooks/firmament_pax.py:660-670` (`enervate_reveal_trigger` queues `fm.puppeted` in
  token order into `ENERVATE_QUEUE`), `:633-651` (`_enervate_advance` starts one borrowed primary at a time),
  `:683-691` (`enervate_next` on `SECONDARY_CLOSED`). Test `tests/test_pax_gate_plots.py:338-374`.
- The choice is a player decision: a pending input answered by the Obsidian player, the candidates are
  players (unavoidable list = large clickable player chips, AGENTS.md). One remaining candidate -> no input.
  Bots must be able to answer it (`src/engine/legal*.py` - check how other player-chip inputs are enumerated).
- Activity: who was chosen next appears in the feed.

## Steps

1. `src/core/hooks/firmament_pax.py` - before each borrowed primary, ask the Obsidian player to choose among
   the remaining puppeted players; keep one-at-a-time and next-after-secondary-close.
2. `tests/test_pax_gate_plots.py` - three puppeted players, Obsidian picks a non-token order, the actions
   follow it; one remaining -> no prompt; bot answers the input.

## Done when

- Tests green; the window smoke has no new stall on Enervate.

## QA

```bash
uv run pytest -q tests/test_pax_gate_plots.py tests/factions/test_firmament.py tests/test_pax_ruling_coverage.py
uv run pytest -q -n auto tests/engine/test_legal_windows.py
uv run ruff check src/core/hooks/firmament_pax.py tests/test_pax_gate_plots.py
uv run mypy src/core/hooks/firmament_pax.py tests/test_pax_gate_plots.py
```

## Out of scope

- Other plots.

## Result

Implemented (F_firmament Enervate 4, user ruling 2026-12-12):

- `src/core/hooks/firmament_pax.py`: `_enervate_advance` now fires a new mandatory decide offer
  (`ENERVATE_ORDER`, label "Enervate: who acts next", input `puppet` = one option per remaining
  puppeted player with a readied card) before each borrowed primary whenever at least two
  candidates remain. The `enervate_order` handler validates the pick against the queue, records
  "Enervate: chooses <player> to act next" (Activity feed via `ability_notes`), pops the chosen
  player and starts their borrowed action (`ENERVATE_REVEAL` then asks which readied card).
  With exactly one candidate left the action starts directly (no prompt); with none the queue
  effect is removed. One-at-a-time / next-on-`SECONDARY_CLOSED` is unchanged. No frontend change
  was needed: a `choice` input whose option values are player ids already renders as clickable
  player chips (generic `ChoiceField`/`classifyOptions`, same pattern as Assail's copy choice).
- `tests/test_pax_gate_plots.py`: `_enervate_state` now answers the order offer (picks p2), the
  existing one-at-a-time test also asserts the single feed note for the pick, and a new test
  `test_enervate_obsidian_chooses_the_order_of_borrowed_actions` covers three puppeted players
  picked in reverse token order (p4, then p3), the last remaining player starting with no order
  prompt, the feed note, and bot enumeration via `offer_param_variants` (the generic enumerator
  `src/engine/legal.py:_offers` uses for every choice input).

Proven ruling ids (orchestrator to flip in `tests/pax_rulings_status.json` - not edited here):

- `F_firmament/enervate/4` -> `tests/test_pax_gate_plots.py::test_enervate_obsidian_chooses_the_order_of_borrowed_actions`

QA (all run in this session):

- `uv run pytest -q tests/test_pax_gate_plots.py tests/factions/test_firmament.py tests/test_pax_ruling_coverage.py` -> 74 passed
- `uv run pytest -q -n auto tests/engine/test_legal_windows.py` -> 46 passed (window smoke: no new stall)
- `uv run ruff check src/core/hooks/firmament_pax.py tests/test_pax_gate_plots.py` -> clean
- `uv run mypy src/core/hooks/firmament_pax.py tests/test_pax_gate_plots.py` -> clean
- Extra spot checks: `tests/test_pax_action_cards.py -k enervate` 1 passed; `tests/test_activity.py -k enervate` 1 passed

### Anti-vacuity

Temporarily disabled the order branch in `_enervate_advance` (edit-tool on my own file only,
restored afterwards):

- Without the change: `test_enervate_obsidian_chooses_the_order_of_borrowed_actions` FAILED -
  `tests/test_pax_gate_plots.py:446: StopIteration` on
  `order_offer = next(o for o in _offers(state, "p1", "who acts next") if o.mandatory)`
  (token order started p2's card choice directly, no order offer existed).
- With the change restored: the new test and `test_enervate_resolves_one_borrowed_action_per_puppeted_player` -> 2 passed.

### Known follow-up outside this ticket's file scope

- `tests/factions/test_flows_firmament.py::test_pax_enervate_performs_one_borrowed_strategic_action_per_puppet`
  FAILS (verified): with two puppeted players the first "Enervate" offer is now the order choice
  (`['p2', 'p3']`) where the flow expected the initiative list (`[1]`). That file was outside the
  permitted scope, so it needs the order answer inserted before the initiative accept - a one-line
  follow-up for the orchestrator/reviewer. This is the intended new behaviour, not a regression.

### Attempt 2

Scope widened to `tests/factions/test_flows_firmament.py`: the Enervate flow now answers "who acts next" through the API (picks the second token first; the last remaining puppeted player starts with no order prompt), resolving the follow-up above - QA `pytest -q tests/factions/test_flows_firmament.py tests/test_pax_gate_plots.py tests/factions/test_flow_coverage.py` 52 passed (the coverage guard lives under `tests/factions/`), ruff + mypy on the touched test file clean.

### Attempt 3

Reviewer nit: added `@pax_ruling("F_firmament/enervate/4")` (import from `tests.test_pax_ruling_coverage`) to `test_enervate_obsidian_chooses_the_order_of_borrowed_actions` so the status entry can be cleaned - QA `pytest -q tests/test_pax_gate_plots.py tests/test_pax_ruling_coverage.py` 31 passed, ruff + mypy on the file clean.
