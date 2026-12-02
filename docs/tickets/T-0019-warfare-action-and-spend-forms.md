---
id: T-0019
title: Make the Warfare tactical action work and let bots pay "spend at least" costs
status: done
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

A player who plays Warfare can move ships and produce units in the tactical action the card gives
them, like in any other tactical action. A bot can use cards and offers that ask to spend at least a
given number of resources or influence.

## Context

- Warfare: rules `docs/rules/R30.md` (primary, step `tactical_action`: "the tactical action proceeds
  normally except for activation", `R_warfare.md` rulings). `src/core/timing.py::
  require_no_open_window` refuses every action while `pending_strategy` is set, also in the card's own
  `tactical_action` step. Callers: `movement.move_fleet` (line ~902), `production.produce` (~1277),
  activation. Measured with random bots: 14 of 14 moves and 6 of 6 productions rejected with "Finish
  resolving the strategy card's primary ability before any other action." People hit the same 422.
- History: `git log -S"require_no_open_window" -- src/core` (dbbf2e90, 38ca9420). The gate itself is
  right for every other step; `R_warfare` tests exist but did not move or produce through the gate.
- Spend forms: `src/core/spend_forms.py`, `src/core/offer_inputs.py::minimal_params` and
  `src/engine/legal_tactical.py::param_variants`. Random games show `action_card_play` and
  `offer_accept` rejected with "Spend at least 3 resources (you chose 0)".

## Steps

1. `src/core/timing.py` - the gate allows the actions of the tactical action while
   `pending_strategy.step == "tactical_action"` and that action is running, for the card's owner.
   Nothing else is opened: no second activation, no component action, no other primary step. One
   named predicate, used by the gate. Check every other gate that reads `pending_strategy` on the
   path of a tactical action (combat, invasion, Space Cannon, exploration, capacity, end of action)
   and fix those that block it.
2. `src/engine/legal_tactical.py` (or `offer_inputs` if the rule belongs there) - for an input with a
   minimum spend the candidates hold a sufficient payment: planets with the least waste, then trade
   goods; a variant that keeps the planets and pays with trade goods; no candidate when the player
   cannot pay (then "decline" / not playing stays).
3. Tests
   - `tests/rulings_general/test_rulings_strategy_te.py` or the Warfare test file: play Warfare through
     the real steps, then move a fleet, fight or land, produce, end, and finish `redistribute_after`.
     Also the negative cases: a second activation and a component action stay refused.
   - an API flow of the same (HTTP `/tactical/move` and `/tactical/move-batch`, `/tactical/produce`).
   - `tests/engine/test_legal_choices.py`: Warfare candidates are accepted inside the step; a spend
     form gets a sufficient payment; nothing is offered without money.
   - a random-game check: no `tactical_move` / `tactical_produce` rejection inside the Warfare step.
4. `docs/rules/R30.md` - one line for the gate.

## Done when

- Moving and producing in the Warfare action works over HTTP and in the bot catalog.
- Random games show no rejection with either of the two messages above.

## QA

```bash
uv run pytest -q -n 4 tests -k "warfare or strategy_te or timing or move_batch or production or spend" --ignore=tests/engine
uv run pytest -q -n 4 tests/engine/test_legal_choices.py tests/engine/test_legal_windows.py tests/engine/test_passive_games.py tests/engine/test_actions_parity.py
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Frontend, other strategy cards (report them if the same hole exists).

## Result

### Changed files

- `src/core/timing.py` — `STRATEGY_TACTICAL_STEP` (now the single source of the step name; re-exported
  by `core/tactical.py`) and the named predicate `strategy_tactical_action_in_progress(state)`
  (`pending_strategy.step == "tactical_action"` + open `active_system` + `tactical_step` + the card
  owner is the active player). `require_no_open_window` ignores `pending_strategy` only for it.
- `src/core/tactical.py` — `STRATEGY_TACTICAL_STEP = timing.STRATEGY_TACTICAL_STEP` (re-export, no
  behaviour change).
- `src/core/offer_inputs.py` — `minimal_params` now fills a SUFFICIENT payment for every input marked
  with `payment` when the form carries no explicit `minimal` (`_apply_payments`): largest planets
  first (least waste, fewest cards — same order as `payment_planets(required=True)`), then trade
  goods (1 each, never under-pays). Nothing is written when the player cannot pay, and a field that
  does not apply (a `when` condition, the other branch of an "A or B") is left untouched.
  `_number_max` honours `baseMax` (no lent commodities in the minimal answer).
  This is the place the rule belongs: the form itself carries the cost, the planet values and the
  trade-good limit, so `engine/legal_tactical.py` needed no change — its existing "number maximum"
  variant already produces the "keep the planets, pay with trade goods" candidate.
- `docs/rules/R30.md` — one paragraph in 30.11 for the gate (source: `R_warfare` rules-reference/1).
- `tests/test_strategy_construction_warfare.py` — Warfare tactical action through the real steps
  (move → land → produce → end → `redistribute_after`), the negative cases (second activation, a
  component action, another primary step, and move/produce outside the step), and the same flow over
  HTTP (`/tactical/move`, `/tactical/move-batch`, `/tactical/step/next`, `/tactical/produce`,
  `/tactical/end`).
- `tests/test_timing.py` — the predicate / gate unit tests (only that step, only the owner's running
  action; an open window still refuses).
- `tests/test_offer_inputs_structure.py` — "spend at least" payment forms (`spend` in the name so the
  ticket's `-k` filter picks it up).
- `tests/engine/test_legal_choices.py` — Warfare candidates inside the step are all accepted
  (`tactical_move` + `tactical_end` present); Pirate Fleet's default candidate pays 3 resources;
  without money the card is not offered; and a random-game check (seeds 11, 14) that no
  `tactical_move`/`tactical_produce` candidate is rejected with "Finish resolving the strategy card's
  primary ability" and no candidate with "Spend at least", while the Warfare action really is reached
  and ships move in it.

### What else reads `pending_strategy` on the tactical action path (checked)

- `action_budget.require_free_action` — kept: this is what still refuses a second activation, a
  component action and a new turn action (the free activation already set `took_action_this_turn`).
- `timing.require_tactical_step` — kept: it pins move to MOVEMENT and production to PRODUCTION.
- `turn_flow.end_turn` — kept (the action must end with "End action").
- `tactical.end_tactical_action` — unchanged (it resumes `redistribute_after`).
- `invasion._finish_forced_end`, `command_tokens.place_token(open_window=...)`,
  `expeditions.expedition_block_reason`, action-card/technology ability guards
  (`psychoarchaeology`, "after action" window provider) — not gates of the tactical action's own
  steps; left as they were (they must stay closed).
- `actor.describe_wait_reasons`, `visibility.redact_reaction_windows`, `api/web_game._pending_strategy`
  — read-only (diagnostics / redaction / web-data), no change needed.
- `engine/legal._primary_step` already routed `tactical_action` to the tactical catalog; no HTTP route
  keeps its own copy of the gate (checked `src/api/routers/tactical.py`).

### Same hole in other cards

None found. Only Warfare runs a tactical action inside a primary; Construction's production goes
through `production_grant` and `production.produce` deliberately skips the gate for grants.

### QA (this session, real output)

```
uv run pytest -q -n 4 tests -k "warfare or strategy_te or timing or move_batch or production or spend" --ignore=tests/engine
244 passed in 13.64s

uv run pytest -q -n 4 tests/engine/test_legal_choices.py tests/engine/test_legal_windows.py tests/engine/test_passive_games.py tests/engine/test_actions_parity.py
73 passed in 64.12s

uv run ruff check src tests
Ruff: No issues found

uv run mypy src tests
mypy: No issues found
```

Extra (not in the ticket, risk from the shared form code): `uv run pytest -q -n auto --dist worksteal
--ignore=tests/engine` → `6287 passed, 112 skipped in 75.04s`. A first run of that command failed
`tests/test_relics.py::test_titan_prototype_form_per_chosen_player` (a real bug in my first version:
the payment was filled for a field whose `when` branch was declined — fixed, see `_apply_payments`)
and `tests/factions/test_flows_naaz.py::test_perfect_synthesis_przez_api` ("Another timing window is
already open") which passes standalone and on the re-run — a pre-existing parallel flake, untouched
by this ticket.

### Skipped checks

- No frontend QA (backend-only ticket).
- `tests/engine/` full simulation and the arena were not run beyond the ticket's 4 files; the random
  game check inside `test_legal_choices.py` covers the Warfare step.

### Open questions

- The gate is state-based (no `player_id` argument): "for the card's owner" is expressed as
  `active_player_id == pending_strategy.owner_id`, which is the only way the variant can arise (only
  the owner can answer the primary). Confirm that reading is intended.
- A "spend at least" form whose controlling answer declines the whole payment (e.g. Titan
  Prototype's "none") is intentionally left with no payment; if any future form wants a payment
  raised for an *inactive* branch it needs its own marker.
