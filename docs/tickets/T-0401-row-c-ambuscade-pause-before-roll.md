---
id: T-0401
title: Row C: protective pause before the Ambuscade unit-ability roll
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

A player holding ambuscade always gets the chance to use it before the moment it belongs to closes: the engine
pauses (or the audit proves the component is reachable), instead of the window slipping past.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave6_rows_cde.md` (row C offenders by closing step) and `docs/audit/full_app_review_2026-12-11/REPORT.md` row C; report
  `docs/audit/2026-12-10/COMPONENT_WINDOWS.md` (regenerate with the command in its header).
- Mechanism to reuse: protective pause points in `src/core/reaction_pause.py` (`PAUSE_POINTS`, grouped keys),
  gate helper `src/core/timing.py` `require_no_reaction_pause`, precedents T-0307 / T-0312 / T-0324. Pauses obey
  R43 43.4 pt 5 (no pause when public data proves nobody can react) and the no-hand-leak rule
  (`docs/tickets/QUEUE.md:118-123`). Rules `docs/rules/R54.md` 54.10; rulings `docs/rules_tirules/R_abilities.md`.
- Plays inside the new pauses are queued (T-0316 / T-0353) - add one queue test per new pause point.
- Components: ambuscade. Owned files: `src/core/reaction_pause.py`, `src/core/hooks/reactions_combat.py`, `src/core/hooks/reactions_invasion.py`, `tests/test_reaction_pause.py`.
- Depends on: T-0400 (same files).

## Steps

1. For each component: reproduce the slip with a test (the window closes before the holder can answer).
2. Add the pause point / gate (or the audit's window mapping for unreachable rows) in the owned files.
3. Regenerate `docs/audit/2026-12-10/COMPONENT_WINDOWS.md`; record before/after slips in `## Result`.

## Done when

- Each component's slip test is green; the component leaves the row C offender list.

## QA

```bash
uv run pytest -q tests/test_reaction_pause.py tests/test_component_windows.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py tests/test_queued_plays.py
uv run pytest -q -n auto tests/engine/test_legal_windows.py
uv run ruff check src/core src/audit
uv run mypy src/core/reaction_pause.py src/audit/component_windows.py
```

## Out of scope

- Other components; bluff timing (T-0338).

## Result

New pause point `unit.ability_used/when` (Strike Wing Ambuscade, "when 1 or more of your
units make a roll for a unit ability") in `src/core/reaction_pause.py`:

- AFB branch (`ability=afb`): grouped into the round-start pause - same canonical
  `combat.round_start` key, one pause before the AFB dice (window_key + _GROUPED_ROUND_START
  family). The closing step `battle.resolve_afb` already gates on any open pause.
- Invasion Bombardment branch (`ability=bombardment`, no combat): grouped into the
  start-of-invasion pause - same `invasion.start` key, one pause before the first roll.
  `invasion_bombard.bombard` already gates.
- Space Cannon Offense (`ability=space_cannon, kind=offense`), Space Cannon Defense
  (`kind=defense`) and Harrow's in-combat Bombardment branches keep their own keys.
  `space_cannon.fire_offense`/`pass_offense` already gate.
- Eligibility: faction-note owners and reacting notes now count only grouped points with a
  live family window (`_family_relation_subjects` returns the present points) - so the
  Ambuscade point prompts the note holder at an AFB/invasion start only when that WHEN
  window is actually open, never at a plain combat start. Holders are prompted via the
  faction-note owner branch (Argent seated, public), with no action cards needed.
- Public filter (43.4 pt 5): in PAX sets the WHEN window opens no pause of its own when
  public data proves the roll is against Argent-controlled units (combat opponent / single
  invasion planet owner is the Argent player, `_ambuscade_pax_blocked`).

Gates added in the only closing steps that lacked one (immediate neighbours, precedent
T-0400's `tactical.py` gate): `invasion_defense.defense_fire`/`defense_pass` and
`combat_bombardment.roll` (Harrow) now call `timing.require_no_reaction_pause`.

Regenerated `docs/audit/2026-12-10/COMPONENT_WINDOWS.md` by tool: slips official 1 -> 0,
PAX 1 -> 0; `ambuscade` leaves the row C offender list in both sets (waits via protective
pause in both).

Changed files: `src/core/reaction_pause.py`, `src/core/invasion_defense.py` +
`src/core/combat_bombardment.py` (gates - outside the owned list, see above),
`tests/test_reaction_pause.py` (4 new tests: AFB grouped, Space Cannon Offense, invasion
Bombardment grouped, Space Cannon Defense - each with a queue test and a no-note guard),
`docs/audit/2026-12-10/COMPONENT_WINDOWS.md` (regenerated), this ticket.
`docs/rules/R54.md` 54.10 wording left for the orchestrator (not in owned scope).

QA (all run in this session):

- `uv run pytest -q tests/test_reaction_pause.py tests/test_component_windows.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py tests/test_queued_plays.py` — 167 passed.
- `uv run pytest -q -n auto tests/engine/test_legal_windows.py` — 46 passed.
- `uv run ruff check src/core src/audit` — clean. `uv run mypy src/core/reaction_pause.py src/audit/component_windows.py` — clean (also clean on the two gate files and the test file).
- Extra neighbour check for the new gates/pause: `pytest -q -n auto tests/test_reactions_invasion.py tests/test_reactions_combat.py tests/factions/test_flows_argent.py tests/factions/test_flows_l1z1x.py` — 108 passed (incl. the Argent AFB and L1z1x Harrow Ambuscade flows).

Skipped: full suite (not in ticket QA); frontend (backend-only ticket). The Harrow branch
has no dedicated pause test in `test_reaction_pause.py`; its gate is exercised by the
passing L1z1x Harrow Ambuscade flow above.

### Anti-vacuity

Disabled the production change in `reaction_pause.py` (grouped tuple reverted to plain
`_GROUPED_ROUND_START`, the WHEN `PAUSE_POINTS` entry removed, the invasion-start tuple
reverted; restored afterwards): all 4 new tests failed at their pause assertions — e.g.
`test_pauza_ambuscade_przed_space_cannon_defense_blokuje_ogien` at
tests/test_reaction_pause.py:2016 (`assert (None is not None)` — no pause opens).
Restored: 4 passed.

Open questions: none blocking. Note for the orchestrator: R54 54.10 paused-windows list
was left out of the owned-file scope.

### Attempt 2

Reviewer SHOULD_FIX + test gaps addressed:

1. The duplicated PAX logic is gone: `promissory_pax.ambuscade_pax_blocked(state, registry,
   player_id)` is now the one public helper (owner via `promissory_play.resolve`, opponent
   via `_ambuscade_opponent`), called by `_ambuscade_condition_pax` and by
   `reaction_pause._ambuscade_pax_blocked` (a thin PAX-set gate). No second copy remains.
2. PAX pause test (`test_pauza_ambuscade_pax_blokada_i_brak_wycieku_z_reki`): at the Space
   Cannon Defense pause point, the blocked shape (single planet owner = Argent roller,
   another seat holding a note so the bluff pause would otherwise open) opens no pause and
   the shot proceeds; the not-blocked shape (Argent seated elsewhere) pauses and holds the
   shot. No hand leak: swapping the roller's hidden note for another opens the same pause
   (same key/eligible) and p1's `project_strict` view of p2's hand is identical (empty
   hand, same public count).
3. Harrow test (`test_pauza_ambuscade_przed_harrow_kolejkuje_notke`): the pending Harrow
   offer pauses on its own key (not the grouped keys), `combat_bombardment.roll` waits,
   the note queues, and the Harrow roll gains the extra die.
4. `docs/rules/R54.md` 54.10 paused-windows list now includes the
   `UNIT_ABILITY_USED/WHEN` Ambuscade point in the T-0398/T-0400 style.

Changed files (attempt 2): `src/core/hooks/promissory_pax.py` (helper only),
`src/core/reaction_pause.py` (call the helper), `tests/test_reaction_pause.py` (2 new
tests + a shared defense-state builder), `docs/rules/R54.md`, this ticket.

QA (attempt 2, all run in this session):

- `uv run pytest -q tests/test_reaction_pause.py tests/test_component_windows.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py tests/test_queued_plays.py tests/engine/test_legal_windows.py` — 215 passed.
- `uv run ruff check` + `uv run mypy` on all touched files incl. tests — clean.
- Neighbour check for the helper refactor: PAX/Argent Ambuscade tests
  (`test_pax_gate_notes_relics_agendas.py`, `test_pax_promissory_notes.py`,
  `test_flows_pax_notes.py`, `test_flows_argent.py`, `-k ambuscade`) — 8 passed.
  Whole `tests/test_reaction_pause.py` re-run after the anti-vacuity restores — 61 passed.

Anti-vacuity (attempt 2): (a) with `_ambuscade_pax_blocked` temporarily forced to `False`
in `reaction_pause.py`, the PAX test failed at tests/test_reaction_pause.py:2089
(`assert blocked.reaction_pause is None` opened a pause for the other note holder) — this
first caught that the original blocked shape was vacuous (Argent as holder never prompts),
so the shape now carries another seat's note to make the filter do the work; restored:
green. (b) With the WHEN pause point disabled (grouped tuple + entry + invasion tuple
reverted, as attempt 1), the Harrow test failed at :2153 (`assert (None is not None)` —
no pause on its own key); restored: 6 ambuscade tests passed.
