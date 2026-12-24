---
id: T-0903
title: Three architecture guards are red after step 2 of the queue
status: done
owner: builder
scope: backend
created: 2026-12-24
---

## Goal

The full pytest suite is green again. The run after step 2 (2026-12-24, commit 93495309) gave 12736 passed, 3 failed, 112 skipped; all three
are guards of the code structure that the QA lists of the tickets did not contain. Nothing changes for the player.

## Context

- `tests/test_bot_seat.py::test_core_reads_bot_control_only_in_the_allowlist` (from T-0887): `src/core/player_undo.py:171` `_is_bot_seat` reads
  `ControlType.BOT` itself. Whether a seat is run by a bot is asked in `src/core/bot_seat.py` (`docs/rules/R65.md` 65.9). `engine_decides` there may mean something
  narrower (an autonomous bot is asked), and Undo needs "a bot sits here", so do not swap one for the other without checking.
- `tests/test_central_points.py::test_pola_stanu_zmienia_tylko_modul_wlasciciel` (from T-0899): `src/engine/algorithms/greedy.py:447` writes
  `player.exhausted_planets`. Owner of the field: `src/core/exhaust.py` (`ready_planets`, line 52).
- `tests/test_activity_contract.py::test_activity_actions_match_what_the_module_emits` (from T-0885): `reactions.quick` and `reactions.window` are listed but
  no longer emitted. Older saves hold such entries and must still render as they are (`tests/test_reaction_prefs.py:236-240`), so they stay in `ActivityAction`.

## Steps

1. `src/core/bot_seat.py`: one small function for "a bot sits here"; `src/core/player_undo.py` uses it. The allowlist of the guard does not grow.
2. `src/engine/algorithms/greedy.py`: ready the planets through `core/exhaust.py`. Check that this has no side effect in the simulated copy which the direct write
   did not have (hooks, activity, ocean cards).
3. `tests/test_activity_contract.py`: a named set of retired actions with the reason (old saves). The guard fails when a retired action is emitted again, when one is not in
   `ACTIVITY_ACTIONS`, and still fails for any other listed action that nothing emits.

## Done when

- The three tests are green, no allowlist of `test_bot_seat.py` or `test_central_points.py` was widened.
- Undo in solo still crosses the moves of passive and of autonomous bots as before; greedy gives the same decisions as before.
- `## Result` has `### Anti-vacuity` for step 3.

## QA

```bash
uv run pytest -q -n auto tests/test_bot_seat.py tests/test_central_points.py tests/test_activity_contract.py tests/test_activity.py tests/test_reaction_prefs.py tests/test_player_undo.py tests/test_hold_rewind.py tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/engine/test_layer_guard.py tests/test_tickets.py
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Behaviour of Undo, of the bot or of the Activity feed; the other guards.

## Result

Changed files (only the four in scope; `docs/PROGRESS.md` / `QUEUE.md` untouched):

- `src/core/bot_seat.py`: new `is_bot_seat(player)` ("a BOT sits here", any autonomy) next to `engine_decides`/`autonomous`; added to `__all__`.
- `src/core/player_undo.py`: `_is_bot_seat` delegates to `bot_seat.is_bot_seat`; `ControlType` import dropped. No allowlist widened, solo Undo crosses passive and autonomous bot moves exactly as before (`tests/test_player_undo.py`, `test_hold_rewind.py` green).
- `src/engine/algorithms/greedy.py`: last-agenda spends ready through `exhaust.ready_planets(copy.state, owner, spent_planets)` instead of writing `player.exhausted_planets` directly.
- `tests/test_activity_contract.py`: `_RETIRED_ACTIONS = {reactions.quick, reactions.window}` with the old-saves reason. The guard now fails if a retired action is emitted again, if one is missing from `ACTIVITY_ACTIONS`, or if any other listed action is not emitted (emitted must equal listed minus retired). Neither retired action was removed from `ActivityAction`.

Step 2 side-effect check (simulated copy in `_resolve_agendas`, discarded after `_adjusted_evaluate`):

- `ready_planets` fires `COMPONENT_READIED`/`WHEN` (`component=planets`) only for planets actually newly readied. The only WHEN hooks for planets are Checks and Balances (`decide=True`: turns into a pending offer in the copy, handler never runs there; `evaluate` never reads `pending_offers`) and PAX Elder Qanoj (optional offer, condition requires `Phase.ACTION`; this branch is a non-executive agenda resolution). No REPLACE/non-optional WHEN-planets hook exists, and the event has no expiry scope.
- Ocean cards live in `exhausted_planets` like planets and are not pseudo-planets, so `ready_planets` removes them from the list exactly as the direct write did.
- A spent `relic:<id>` pseudo-planet would additionally leave `exhausted_relics`; no evaluation term changes with that (`planets_value` counts relic pseudo-planets regardless of readiness, `exhausted_planets_value` excludes them). No Activity is derived from the simulated copy.
- `tests/engine/test_greedy.py` + `test_greedy_positions.py` green: same decisions on the covered scenarios.

QA (this session):

- Before the fix, the three named tests failed as the ticket says (bot-seat allowlist `{'core/player_undo.py': 1}`, central point `engine/algorithms/greedy.py:447`, activity contract drift).
- After the fix, the three guards plus the whole activity contract file: `4 passed`.
- Full ticket QA list once at the end: `uv run pytest -q -n auto tests/test_bot_seat.py tests/test_central_points.py tests/test_activity_contract.py tests/test_activity.py tests/test_reaction_prefs.py tests/test_player_undo.py tests/test_hold_rewind.py tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/engine/test_layer_guard.py tests/test_tickets.py` → `435 passed in 170.76s`.
- `uv run ruff check src tests` → `All checks passed!`
- `uv run mypy src tests` → `Success: no issues found in 902 source files`
- Skipped: full suite and Playwright (per test budget; neither is in this ticket's QA).

### Anti-vacuity

Step 3 (`test_activity_actions_match_what_the_module_emits`), reverted by editing the test file only, never with git:

- `_RETIRED_ACTIONS` emptied → RED: `AssertionError: ... listed but not emitted: ['reactions.quick', 'reactions.window']` (line 330). Restored by editing → green again in the runs above.
- `_RETIRED_ACTIONS` given an emitted member (`turn.pass`) → RED: `AssertionError: retired action(s) emitted again: ['turn.pass']`. Restored by editing → green.
- Steps 1–2: the pre-existing guards were red before the change (captured above) and green after; no production behaviour changed.

### Attempt 2

Correction of Attempt 1: two claims above were wrong. (1) "handler never runs there" — with exactly 3 planets exhausted after the readying, Checks and Balances needs no player (`offer_inputs.needs_player` is false), so `triggers._decide` runs `_checks_ready` at once in the priced copy and readies those 3 planets for any player holding the effect; a vote then looked better than it is. (2) "no evaluation term changes" for The Triad — readied pseudo-planets do change objective progress, so the priced copy differs from the direct write before this ticket. The Checks and Balances hook itself is untouched (separate question).

Fix:

- `src/core/exhaust.py`: `ready_planets(..., *, announce: bool = True)` (same pattern as `exhaust_technology`); `announce=False` skips the `COMPONENT_READIED` event, pseudo-planets still ready. Default unchanged, so no other caller changes.
- `src/engine/algorithms/greedy.py`: the last-agenda readying now calls `exhaust.ready_planets(..., announce=False)` — no WHEN hook fires in the simulated copy. The Triad behaviour is kept on purpose (orchestrator decision): a Triad spent on the last vote readies in the copy, as it readies at the end of the agenda phase.
- `tests/test_bot_seat.py`: `is_bot_seat` asserted for a passive bot, an autonomous bot, a human and `None`, next to `test_engine_decides_only_for_a_passive_bot`. The guard allowlist is untouched.

New tests in `tests/engine/test_greedy.py` (all with `number_before=2, last_agenda=2`, a line no test reached before):

- `test_last_agenda_readies_only_the_vote_planet`: plain last-agenda vote readies only the vote planet; another exhausted planet stays exhausted.
- `test_last_agenda_readying_does_not_fire_checks_and_balances`: `agendas:checks:against` active, exactly 3 other planets exhausted — after resolution only the vote planet is ready, the three stay exhausted and the effect remains.
- `test_last_agenda_readies_a_spent_triad`: `relic:thetriad` spent on the last vote is ready again in the copy.

Anti-vacuity for the Checks test (reverted by editing `greedy.py` only, never with git): dropping `announce=False` (Attempt 1 behaviour) → RED: `AssertionError: assert set() == {'accoen', 'ahkcreuxx', 'alioprima'}` at `tests/engine/test_greedy.py:1065` — the handler readied the other three in the copy. Restored by editing → green (`1 passed`).

QA (Attempt 2, this session):

- Ticket QA list once at the end → `438 passed` (435 before + the 3 new greedy tests).
- Checks and Balances tests: `uv run pytest -q -n auto tests/test_agenda_effects.py tests/rulings_general/test_rulings_agendas.py -k checks` → `7 passed`.
- Extra for the `exhaust.py` touch: `tests/rulings_general/test_rulings_exhaust_ready.py` → `10 passed`.
- `uv run ruff check src tests` → `All checks passed!`; `uv run mypy src tests` → `Success: no issues found in 902 source files`.
- Skipped: full suite and Playwright (per test budget).

### Orchestrator close (2026-12-24)

- Reviews (both Opus): CHANGES_REQUESTED on attempt 1 (Checks and Balances ran in the simulated copy), APPROVE on attempt 2.
- QA, once: 438 passed in 182 s; `ruff` and `mypy` on `src tests` clean. The full pytest run of step 2 follows the commit.
- The Checks and Balances hook itself is in the backlog of `QUEUE.md`.
