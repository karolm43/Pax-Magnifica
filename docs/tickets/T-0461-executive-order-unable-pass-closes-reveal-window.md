---
id: T-0461
title: In an Executive Order agenda an unable first voter's pass closes the reveal window
status: done
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

In a PAX game, when the Keleres player reveals an agenda with Executive Order during the action phase and the first
voter cannot vote, that voter's pass closes the "after the agenda is revealed" window: Veto, riders and similar
cards are no longer playable, the same as in the agenda phase.

## Context

- Rule: `docs/rules/R51.md` voting bullet added by T-0460 (user decision 2026-12-13).
- Window check: `src/core/hooks/reactions_agenda.py:113-135` `_reveal_window_open`; the Executive Order branch
  `:129-132` returns True until someone votes or abstains, because the unable pass does not set `passed` there.
- Unable pass: `src/core/agenda_phase.py:1144-1157` - PAX unable voter goes to `agenda.blocked`; `passed` is set
  only outside Executive Order (`:1155-1156`), since under Executive Order `passed` carries the action-phase pass
  and must not change (R62 Executive Order, `docs/rules/R62.md:389`).
- Signal to add: a per-agenda record of "this voter acted with an unable pass" that does not touch `passed` (for
  example a list on the agenda state reset where `blocked` is reset, `agenda_phase.py:1383`, `:1503`), used by
  `_reveal_window_open` in both branches; or another signal that does not confuse pre-filled / card-blocked voters
  (the trap T-0419 avoided: `current_voter != first voter` also moves after a rider/Assassinate block).
- Existing tests: `tests/test_reactions_agenda.py` -
  `test_reveal_window_closes_after_pax_unable_first_voter_passes` (`:150-170` area) and the control
  `test_reveal_window_open_with_prefilled_blocked_before_anyone_acts`. Executive Order fixtures: grep
  `executive` in `tests/test_reactions_agenda.py` and `tests/factions/test_keleres.py`.
- New state field needs a server restart for manual play (say so in `## Result`); saves must still load (default
  empty).

## Steps

1. `src/core/agenda_phase.py` (and the agenda state dataclass it uses) - record the unable pass per agenda,
   independent of `passed`; reset it with `blocked`.
2. `src/core/hooks/reactions_agenda.py` - `_reveal_window_open` uses that record in both branches; drop the
   Executive Order residual comment.
3. `tests/test_reactions_agenda.py` - Executive Order (PAX): first voter unable -> after their pass Veto / rider
   not playable; control: before anyone acts, open; a pre-filled blocked voter does not close it. Agenda-phase tests
   stay green.

## Done when

- Executive Order and agenda phase close the reveal window on the first voter's unable pass; `passed` under
  Executive Order unchanged.
- `### Anti-vacuity`: the new Executive Order test fails with step 2 reverted.
- Old saves load (new field defaults empty).

## QA

```bash
uv run pytest -q tests/test_reactions_agenda.py tests/test_agenda_phase.py tests/factions/test_keleres.py tests/factions/test_flows_absol.py tests/test_reaction_pause.py
uv run ruff check src/core/agenda_phase.py src/core/hooks/reactions_agenda.py tests/test_reactions_agenda.py
uv run mypy src/core/agenda_phase.py src/core/hooks/reactions_agenda.py tests/test_reactions_agenda.py
```

## Out of scope

- Official (non-PAX) voting, Executive Order's other clauses, frontend.

## Result

- `src/core/game_state.py` (agenda state dataclass): new `AgendaPhaseState.unable_passed`
  (default empty), recording an unable pass per agenda independently of `passed`.
- `src/core/agenda_phase.py`: `abstain` appends an unable voter to `unable_passed` (alongside
  `blocked`); `_clear_round_of_voting` resets it with `blocked` for each new agenda.
- `src/core/hooks/reactions_agenda.py`: `_reveal_window_open` closes on a non-empty
  `unable_passed` in both the agenda phase and Executive Order; the Executive Order residual
  branch now just falls through (the `passed` check remains as a fallback for pre-field saves
  in the agenda phase). `passed` under an Executive Order is untouched.
- `tests/test_reactions_agenda.py`: Executive Order (PAX) test — window open before anyone
  acts, closed for Veto/rider after the unable first voter's pass, `passed` unchanged;
  control — a card-blocked voter does not close the window; old-save load default test.
- New state field: manual play needs a server restart; old saves still load (default empty).
  QA (all run in this session):
  - `uv run pytest -q tests/test_reactions_agenda.py tests/test_agenda_phase.py tests/factions/test_keleres.py tests/factions/test_flows_absol.py tests/test_reaction_pause.py` — 267 passed.
  - `uv run ruff check src/core/agenda_phase.py src/core/hooks/reactions_agenda.py tests/test_reactions_agenda.py` — clean (also `src/core/game_state.py` — clean).
  - `uv run mypy src/core/agenda_phase.py src/core/hooks/reactions_agenda.py tests/test_reactions_agenda.py` — clean (also `src/core/game_state.py` — clean).
- Skipped: full suite and frontend (not in ticket QA); no other checks needed for this scope.

### Anti-vacuity

Reverted step 2 only (removed the `unable_passed` check in `_reveal_window_open`, restoring
the Executive Order early-`True` behaviour, own-file edit, restored afterwards):
`test_reveal_window_closes_after_pax_unable_first_voter_passes_executive_order` FAILED at
tests/test_reactions_agenda.py:222 (`assert not _playable(after, registry, "p1", "veto")` —
Veto still playable), while the blocked-voter control still passed. Restored: the three new
tests pass (3 passed), and the full ticket QA above is green.

Open questions: none.
