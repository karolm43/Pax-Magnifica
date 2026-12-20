---
id: T-0771
title: Agenda phase - "when revealed" window reset per agenda, blocking an already-voted player, dead code, real tie test
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

Each new agenda opens its own "when revealed" window (Veto, Quash, Political Favor stay playable even when
the same agenda card comes back after a reshuffle and a rider was played on its earlier reveal). A player who
already voted or abstained is not also listed as "blocked". Dead helpers go, and the tie test really tests a
tie.

## Context

- Source: director audit 2026-12-19 (`ponytail-audit` of `agenda_phase.py`), findings 3, 7, 8, 9; findings
  3 and 7 re-read by the director in the code.
- Rules: `R_abilities` "when" before "after" (window closes once an AFTER card is played on THIS reveal);
  the field comment at `src/core/agenda_phase.py:152-161` (`note_reaction_played`) already says a new agenda
  is a new window. No rule changes.
- Findings, with the lines:
  1. `after_reveal_played` is written at `agenda_phase.py:161`, read at
     `src/core/hooks/reactions_agenda.py:185`, and never reset: `_clear_round_of_voting` (`:1404-1428`) resets
     every other per-agenda field. Same card id revealed again -> the WHEN window is missing.
  2. `block_voter` (`:1955-1964`) appends to `agenda.blocked` BEFORE the "already voted / abstained ->
     nothing to change" return (`:1960-1963`); the web payload then lists one player under both `votes`
     and `blocked`.
  3. Dead / duplicate (verified with `rg` over `src tests scripts frontend/src`): `is_agenda_phase`
     (`:1919`, no caller); `_ELECTION_KINDS` (`:1928`) is byte-identical to `_PLAYER_KINDS` (`:1741`);
     `_is_mecatol` (`:366-368`) is identical to `src/core/hooks/reactions_stop.py:307-309`.
     Keep `effects_of`, `pax_political_secret_giver` and `repeal_law` (tests call them; not worth the churn).
  4. `tests/test_agenda_phase.py:180` `test_tie_limits_choice_to_tied_outcomes` branches on
     `totals["p3"] == totals["p1"]`, which is never true with the fixture planets (influence 3 vs 1), so the
     tie assertions never run.
- Ponytail: one-line fixes; delete, do not wrap.

## Steps

1. `src/core/agenda_phase.py` - `_clear_round_of_voting` sets `agenda.after_reveal_played = None`.
   Test in `tests/test_agenda_phase.py`: rider played after reveal of card X, agenda resolved, X revealed
   again -> the AGENDA_REVEALED WHEN window is open (`reactions_agenda.agenda_windows`).
2. `src/core/agenda_phase.py` - `block_voter` returns before touching `blocked` when the player already voted
   or abstained. Test: block a player who voted -> not in `agenda.blocked`.
3. `src/core/agenda_phase.py` - delete `is_agenda_phase`; use `_PLAYER_KINDS` instead of `_ELECTION_KINDS`;
   one `_is_mecatol` (keep the `agenda_phase` one public as `is_mecatol` or move it to the module that owns
   planet stats if one exists - pick the smaller diff) used by `src/core/hooks/reactions_stop.py`.
4. `tests/test_agenda_phase.py` - `test_tie_limits_choice_to_tied_outcomes` builds equal totals (two planets
   of equal influence, or set the votes directly) and asserts the tie path unconditionally.

## Done when

- Tests of Steps 1, 2 and 4 fail with the production change reverted (Step 4: break the tie restriction in
  `decide_tie` temporarily) and pass with it (anti-vacuity in `## Result`).
- Agenda, rider and reaction tests stay green.

## QA

```bash
uv run pytest -q tests/test_agenda_phase.py tests/test_agenda_tally.py tests/test_agenda_effects.py tests/test_reactions_agenda.py
uv run pytest -q -n auto -k "agenda or rider or veto or quash" tests --ignore=tests/engine
uv run ruff check src/core/agenda_phase.py src/core/hooks/reactions_stop.py tests/test_agenda_phase.py
uv run mypy src/core/agenda_phase.py src/core/hooks/reactions_stop.py tests/test_agenda_phase.py
```

## Out of scope

- The "no additional votes" check (T-0770), the vote preview (T-0772), Predictive Intelligence / Veto on an
  empty deck / rider order (T-0780..T-0782 after the rulings check).

## Result

Changed files:
- `src/core/agenda_phase.py`: `_clear_round_of_voting` resets `after_reveal_played`; `block_voter` returns
  before touching `blocked` for a player who already voted/abstained; deleted `is_agenda_phase` and
  `_ELECTION_KINDS` (`is_player_election` uses `_PLAYER_KINDS`); `_is_mecatol` made public as `is_mecatol`.
- `src/core/hooks/reactions_stop.py`: uses `agenda_phase.is_mecatol`; removed duplicate `_is_mecatol` and
  `_MECATOL_NAME`.
- `tests/test_agenda_phase.py`: new tests `test_rider_after_reveal_resets_when_window_for_same_card` and
  `test_block_voter_does_not_mark_player_who_already_voted`; `test_tie_limits_choice_to_tied_outcomes` now
  uses two equal-influence planets and asserts the tie path unconditionally.

QA runs (all this session, all green):
- `uv run pytest -q tests/test_agenda_phase.py tests/test_agenda_tally.py tests/test_agenda_effects.py tests/test_reactions_agenda.py tests/rulings_general/test_rulings_agenda_phase.py` -> 148 passed.
- `uv run pytest -q -n auto -k "agenda or rider or veto or quash" tests --ignore=tests/engine` -> 1297 passed, 9 skipped.
- `uv run pytest -q -n auto -k "agenda or vote or rider" tests --ignore=tests/engine` -> 1361 passed, 8 skipped.
- `uv run pytest -q -k "crash or landing or reactions_stop" tests --ignore=tests/engine` -> 27 passed, 1 skipped.
- `uv run ruff check src/core/agenda_phase.py src/core/hooks/reactions_stop.py tests/test_agenda_phase.py` -> No issues found.
- `uv run mypy src/core/agenda_phase.py src/core/hooks/reactions_stop.py tests/test_agenda_phase.py` -> No issues found.

Skipped: `tests/engine/` (slow simulation, excluded by ticket QA); full suite not run (out of scope).

### Anti-vacuity

- `test_rider_after_reveal_resets_when_window_for_same_card`: with `agenda.after_reveal_played = None`
  commented out in `_clear_round_of_voting`, failed `tests/test_agenda_phase.py:237`
  `AssertionError: assert 'revolution' is None`. Restored -> green.
- `test_block_voter_does_not_mark_player_who_already_voted`: with the `blocked` append moved back above the
  voted/abstained return in `block_voter`, failed `tests/test_agenda_phase.py:252`
  `AssertionError: assert 'p3' not in ['p3']`. Restored -> green.
- `test_tie_limits_choice_to_tied_outcomes`: with the tie restriction in `decide_tie` disabled
  (`if False and agenda.tied ...`), failed `tests/test_agenda_phase.py:216`
  `Failed: DID NOT RAISE ValueError` on `pytest.raises(ValueError, match="tied")`. Restored -> green.
