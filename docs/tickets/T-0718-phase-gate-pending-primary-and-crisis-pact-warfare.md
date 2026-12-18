---
id: T-0718
title: Phase and round changes wait for an unresolved primary; Crisis Pact Warfare runs with its owner active (PAX seed 37)
status: open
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
