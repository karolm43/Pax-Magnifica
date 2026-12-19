---
id: T-0718
title: Phase and round changes wait for an unresolved primary; Crisis Pact Warfare runs with its owner active (PAX seed 37)
status: done
owner: builder
scope: backend
created: 2026-12-18
---

## Goal

A strategy card's primary can no longer be left half-done while the game moves to the next phase. A Warfare primary
elected by the PAX Galactic Crisis Pact can be played to the end in the agenda phase: the top voter moves, ends the
tactical action and redistributes, and then the agenda continues. Today PAX fuzz seed 37 freezes in AGENDA with
Warfare stuck at `tactical_action`.

## Context

- Rules: T-0717 (R30.5 phase/round block, R51 Crisis Pact Warfare, user decisions 2026-12-18). **Do not start
  before T-0717 is done.**
- Report: `fuzz_reports/pax/fuzz_mixed_seed37.json`. Phase AGENDA, `agenda_id 'crisis'`, `pending_strategy`
  Warfare owner p3 at step `tactical_action` (`resume_step redistribute_after`), `active_player_id = p1`. p1 played
  `fs4` Flank Speed during p3's tactical action, and `tactical_end` by p3 was refused ("allowed: p1").
- Phase gates missing `pending_strategy` (rulings + explore 2026-12-18):
  `src/core/turn_flow.py:141-152` (`open_decisions_reason`), `:162-195` (`can_advance_phase`), `:651-751`
  (`next_phase`); `src/core/phase_flow.py:80-133` (`ready_to_auto_advance`); `src/core/status_phase.py:607-653`
  (`finish_status`); `src/core/agenda_phase.py:1716-1724` (`finish_agenda`). The model to mirror is `held_play`
  (`turn_flow.py:667-668`, `status_phase.py:618-619`, `agenda_phase.py:1720-1721`, `phase_flow.py:108-109`).
- Crisis Pact primary: `src/core/hooks/agendas_pax_2.py:722-852` -> `strategic_action.begin_overrule_primary`
  (`src/core/strategic_action.py:738-761`). Warfare: `src/core/strategy_cards/warfare.py:60-89`, free tactical action
  `src/core/tactical.py:91-123,174-219`, resume in `end_tactical_action` `:590-659` (`:631-634`). The in-progress
  predicate `src/core/timing.py:279-304` (`strategy_tactical_action_in_progress`) requires
  `active_player_id == owner`. Action-card windows use the active player.
- Central point: set and restore the active player in one place (the primary begin/finish in
  `strategic_action.py`), not in the Warfare card or the hook. Restore must survive save/load (state field, not a
  local variable).
- Guards: `tests/test_activity.py` (an activity line for "X resolves Warfare during the agenda" only if a visible
  effect is new), `tests/test_actor_guard.py` (no new route expected), `tests/factions/test_flows_*.py` if a flow
  covers Crisis Pact (`rg "crisis" tests/factions`).

## Steps

1. Phase gate: `src/core/turn_flow.py` (`open_decisions_reason` -> reason "resolve the strategy card's primary
   first") so `next_phase`, `can_advance_phase` and `phase_flow.ready_to_auto_advance` refuse. Add the same check to
   `status_phase.finish_status` and `agenda_phase.finish_agenda`.
2. Crisis Pact Warfare: when an overrule primary begins outside the action phase, store the previous active player,
   make the owner active, and restore it when the primary finishes or is cancelled.
3. Tests: `tests/test_turn_flow.py` (`next_phase`, `finish_status`, `finish_agenda` refuse with `pending_strategy`
   set); `tests/test_pax_agendas_2.py` (Crisis Pact elects Warfare: the top voter activates a system, moves, ends
   the tactical action, redistributes, then the agenda continues with the speaker active; another player cannot play
   Flank Speed during it; save/load mid-action round-trips).
4. Replay seed 37 (QA). It runs past the old stall.

## Done when

- Seed 37 no longer stalls.
- New tests fail with the fix reverted.
- Turn flow, agenda and strategy suites are green.

## QA

```bash
uv run pytest -q tests/test_turn_flow.py tests/test_pax_agendas_2.py tests/test_status_phase.py tests/test_agenda_phase.py tests/test_strategic_action.py tests/test_timing.py
uv run pytest -q -n auto tests/rulings_general tests/factions
uv run ruff check src/core tests/test_turn_flow.py tests/test_pax_agendas_2.py
uv run mypy src/core tests/test_turn_flow.py tests/test_pax_agendas_2.py
uv run python -m tests.engine.fuzz --content pax --scenario mixed --replay 37 --out C:/Users/Karol/AppData/Local/Temp/opencode/fuzz_t0718
```

If the flags differ, check `--help` and record the command used. Never write into `fuzz_reports/pax/`.

## Out of scope

- `src/core/triggers.py` (T-0715) and `_finish_primary` secondary deferral (T-0716). Coordinate: T-0716 also edits
  `strategic_action.py`, so this ticket runs after it.
- Frontend.

## Result

**Changed files**

- `src/core/game_state.py` — new state field `strategy_restore_active: str | None = None` (default keeps old saves loading).
- `src/core/turn_flow.py` — `open_decisions_reason` returns "A strategy card's primary is still unresolved - resolve
  the strategy card's primary first."; `next_phase` refuses explicitly (same pattern as `held_play`); stale restore
  field cleared on `next_phase`/`next_round`.
- `src/core/phase_flow.py` — `ready_to_auto_advance` returns False while `pending_strategy` is set.
- `src/core/status_phase.py` — `finish_status` refuses while `pending_strategy` is set.
- `src/core/agenda_phase.py` — `finish_agenda` refuses while `pending_strategy` is set.
- `src/core/strategic_action.py` — `begin_overrule_primary` outside the action phase stores the previous active
  player in `strategy_restore_active` and makes the primary's owner active; `_finish_primary` restores and clears
  it; other primary entry points clear a stale value (no stale restore after a cancelled/cleared primary).
- `tests/test_turn_flow.py` — `pending_strategy` added to the auto-advance gate matrix plus explicit refusal tests
  for `next_phase`, `finish_status`, `finish_agenda`.
- `tests/test_pax_agendas_2.py` — Crisis Pact elects Warfare: top voter active, activates, moves, ends the tactical
  action, redistributes, speaker restored/active and agenda continues; another player cannot play Flank Speed;
  save/load mid-action round-trips and an old save without the new field loads with `None`.

**Seed 37 cause (confirmed in the report before coding):** in `fuzz_reports/pax/fuzz_mixed_seed37.json` the crisis
agenda (outcome 6 = Warfare, top voter p3) accepted the Crisis Pact offer (`of186`) in AGENDA while
`active_player_id` stayed the speaker `p1`. `begin_overrule_primary` never switched the active player, so
`timing.strategy_tactical_action_in_progress` refused p3's moves ("Finish resolving the strategy card's primary
ability…"), the tactical-action actor guard refused p3's `tactical_end` ("allowed: p1"), and p1 could play `fs4`
Flank Speed in the open activation window (p1 recorded as the window's player). Fixed by making the primary owner
active for the overrule primary/tactical action and restoring the speaker afterwards.

**QA**

- `uv run pytest -q tests/test_turn_flow.py tests/test_pax_agendas_2.py tests/test_status_phase.py tests/test_agenda_phase.py tests/test_strategic_action.py tests/test_timing.py tests/test_strategic_action_steps.py` — 241 passed (T-0716 regression file included).
- `uv run pytest -q -n auto tests/rulings_general tests/factions` — 3718 passed.
- `uv run ruff check src/core/turn_flow.py src/core/phase_flow.py src/core/status_phase.py src/core/agenda_phase.py src/core/strategic_action.py src/core/game_state.py tests/test_turn_flow.py tests/test_pax_agendas_2.py` — clean.
- `uv run mypy <same files>` — clean.
- Seed 37 replay (report params, never writing to `fuzz_reports/pax/`):
  `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_mixed_seed37.json --out C:/Users/Karol/AppData/Local/Temp/opencode/fuzz_t0718`
  — `OK seed=37 mixed players=3 round=9 steps=1481`, 0 failed. Old report stalled at step 1139 in round 6 AGENDA
  with Warfare at `tactical_action`; the replay now runs to round 9 past that stall.
- Skipped: full repo suite and `tests/engine/` (only seed 37 replay run); frontend QA (no frontend changes).

**Anti-vacuity** (production code temporarily disabled via `if False and …`, then restored)

- `tests/test_turn_flow.py::test_next_phase_refuses_while_a_primary_is_pending` — failed at
  `tests/test_turn_flow.py:829: assert None is not None` (`open_decisions_reason` returned None), green after restore.
- `tests/test_turn_flow.py::test_finish_status_refuses_while_a_primary_is_pending` — `tests/test_turn_flow.py:841:
  Failed: DID NOT RAISE ValueError`, green after restore.
- `tests/test_turn_flow.py::test_finish_agenda_refuses_while_a_primary_is_pending` — `tests/test_turn_flow.py:849:
  Failed: DID NOT RAISE ValueError`, green after restore.
- `tests/test_turn_flow.py::test_every_gate_holds_the_automatic_transition[pending_strategy]` — `tests/test_turn_flow.py:776:
  AssertionError: assert True is False`, green after restore.
- `tests/test_pax_agendas_2.py::test_crisis_pact_warfare_primary_runs_with_its_owner_active` —
  `tests/test_pax_agendas_2.py:923: AssertionError: assert 'p2' == 'p1'` (speaker stayed active), green after restore.

**Notes / open questions**

- No new visible effect was introduced, so the Activity feed was not touched (files not owned by this ticket).
- **Backend restart needed:** a new `GameState` field was added; existing in-memory games require a server restart
  to pick up the new code/state shape (old saves still load with the default).
- No blockers; no open questions.

### Attempt 2

**Reviewer blockers / requested fixes addressed**

- BLOCKER `POST /round/next`: `phase_flow.announce_next_round` and `turn_flow.next_round` now refuse with
  `ValueError` ("A strategy card's primary is still unresolved - resolve the strategy card's primary first.") when
  `pending_strategy` is set, matching the other gates; API route returns 422. Tested via core and via
  `TestClient` `POST /round/next` (speaker actor `p1` -> 422 with that detail).
- SHOULD_FIX 1 Executive Order: `begin_overrule_primary` now keys the active-player switch on
  `player_id != state.active_player_id` instead of `phase is not Phase.ACTION`; official Overrule's player is already
  active, so `action_cards_board.py` is unchanged. Added
  `test_crisis_pact_warfare_primary_under_executive_order_switches_active` (Crisis Pact Warfare inside an Executive
  Order agenda in ACTION: top voter p1 becomes active for the tactical action, executive player p2 is restored when
  the primary ends and the Executive Order completes).
- SHOULD_FIX 2 elimination: `elimination._clear_pending_primary` clears a pending primary whose owner is eliminated
  and restores the saved active player when alive; if the saved restore player is eliminated mid-primary, the field
  falls back to a live player the way `settle` does (`speaker_id or next seat`), never a non-player. Tests in
  `tests/test_elimination.py` for both cases (the second also completes the primary and asserts the restored active
  player is alive).
- NIT `skip_flow._clear_blockers` now clears `strategy_restore_active` too.
- NIT positive Flank Speed: the existing Crisis Pact Warfare test now also proves the top voter (active player) can
  play `fs4` during the tactical action while another player cannot.

**Files touched (Attempt 2)**

- `src/core/phase_flow.py`, `src/core/turn_flow.py` — round gates.
- `src/core/strategic_action.py` — active-player switch keyed on `player_id != active_player_id`.
- `src/core/elimination.py` — pending primary cleanup / restore fallback.
- `src/core/skip_flow.py` — clears `strategy_restore_active`.
- `tests/test_turn_flow.py`, `tests/test_pax_agendas_2.py`, `tests/test_elimination.py`.

**QA (Attempt 2)**

- `uv run pytest -q tests/test_turn_flow.py tests/test_pax_agendas_2.py tests/test_elimination.py tests/test_status_phase.py tests/test_agenda_phase.py tests/test_strategic_action.py tests/test_timing.py tests/test_strategic_action_steps.py` — 259 passed.
- `uv run pytest -q -n auto tests/rulings_general tests/factions` — 3718 passed.
- `uv run ruff check <all touched src/core + test files>` — clean.
- `uv run mypy <all touched src/core + test files>` — clean.
- Seed 37 replay (same `--replay-file` command, temp `--out`):
  `OK seed=37 mixed players=3 round=9 steps=1481`, 0 failed (`481.6s`).

**Anti-vacuity (Attempt 2)** (fixes disabled with `if False and …`, then restored)

- `tests/test_turn_flow.py::test_next_round_and_announce_next_round_refuse_while_a_primary_is_pending` —
  `tests/test_turn_flow.py:858: Failed: DID NOT RAISE ValueError`, green after restore.
- `tests/test_turn_flow.py::test_round_next_api_refuses_while_a_primary_is_pending` —
  `tests/test_turn_flow.py:878: assert 200 == 422`, green after restore.
- `tests/test_pax_agendas_2.py::test_crisis_pact_warfare_primary_under_executive_order_switches_active` —
  `tests/test_pax_agendas_2.py:1021: AssertionError: assert 'p2' == 'p1'`, green after restore.
- `tests/test_elimination.py::test_eliminating_the_primary_owner_clears_it_and_restores_the_active_player` —
  `tests/test_elimination.py:313: AssertionError: assert StrategyResolution(...) is None`, green after restore.
- `tests/test_elimination.py::test_eliminating_the_saved_restore_player_falls_back_to_a_live_player` —
  `tests/test_elimination.py:337: AssertionError: assert 'p2' == 'p3'`, green after restore.

No new visible effect; Activity feed untouched. No blockers or open questions.
