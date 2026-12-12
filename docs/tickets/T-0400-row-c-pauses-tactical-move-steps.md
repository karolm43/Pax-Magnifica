---
id: T-0400
title: Row C: protective pauses at tactical move-on steps (Sardakk hero, Stymie, Ragh, Malevolency, Nomad and Titans agents)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

A player holding sardakkhero, stymie, ragh (PAX), malevolency, nomadagentthundarian, titansagent always gets the chance to use it before the moment it belongs to closes: the engine
pauses (or the audit proves the component is reachable), instead of the window slipping past.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave6_rows_cde.md` (row C offenders by closing step) and `docs/audit/full_app_review_2026-12-11/REPORT.md` row C; report
  `docs/audit/2026-12-10/COMPONENT_WINDOWS.md` (regenerate with the command in its header).
- Mechanism to reuse: protective pause points in `src/core/reaction_pause.py` (`PAUSE_POINTS`, grouped keys),
  gate helper `src/core/timing.py` `require_no_reaction_pause`, precedents T-0307 / T-0312 / T-0324. Pauses obey
  R43 43.4 pt 5 (no pause when public data proves nobody can react) and the no-hand-leak rule
  (`docs/tickets/QUEUE.md:118-123`). Rules `docs/rules/R54.md` 54.10; rulings `docs/rules_tirules/R_abilities.md`.
- Plays inside the new pauses are queued (T-0316 / T-0353) - add one queue test per new pause point.
- Components: sardakkhero, stymie, ragh (PAX), malevolency, nomadagentthundarian, titansagent. Owned files: `src/core/reaction_pause.py`, `src/core/hooks/factions/sardakk.py`, `src/core/hooks/factions/nomad.py`, `src/core/hooks/factions/titans.py`, `src/core/hooks/reactions_tactical.py`, `src/core/hooks/reactions_misc.py`, `tests/test_reaction_pause.py`.
- Depends on: T-0348 and T-0399 (same files); T-0356 (`sardakk.py`).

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

New pause points in `src/core/reaction_pause.py` (`PAUSE_POINTS`, labels, grouped keys, `_key_windows` filters):

- `tactical.ships_moved/after` (Sardakk hero, Stymie, Rescue): public eligible via the hero
  window-use user and the faction-note owner branch (Stymie holder). Closing steps gated:
  `tactical.next_step` and `tactical.end_action` now call `timing.require_no_reaction_pause`.
- `planet.control_gained/after` grouped with `when` (PAX Ragh, Infiltrate, Reparations):
  ending the tactical action clears the gain trace, so the gate above covers it.
- `tactical.action/end` (Malevolency): no new gate needed - activation, component/strategic
  declarations and end/pass turn already gate on any open pause.
- `combat.hits_assigned/before` (Titans agent): inside a combat the windows share the
  grouped after-the-roll key (one pause, canonical `combat.roll_after`); outside a combat
  (Space Cannon Offense/Defense) `_key_windows` keeps only windows where
  `titans.hits_pause_live` proves a ready agent with pending hits on its owner (public data,
  43.4 pt 5). Assignment steps already gate on any pause. Tellurian stays a cooperative pull
  component (54.15): hits on other players still reach the agent via the boost request.
- `combat.step/after` (Nomad Thundarian catalog moment) joins the grouped
  `_GROUPED_ROLL_AFTER` family with `combat.roll/after`: same public moment
  (`nomad.roll_step_window_live`: `step=roll_dice` + `battle.roll_step_open`), one pause.

Helpers: `titans.hits_pause_live` (titans.py), `nomad.roll_step_window_live` (nomad.py).
Regenerated `docs/audit/2026-12-10/COMPONENT_WINDOWS.md` by tool: slips official 5 -> 1,
PAX 6 -> 1; the only remaining slip rows are `ambuscade` in both sets (T-0401). All six
ticket components (sardakkhero, stymie, ragh PAX, malevolency, nomadagentthundarian,
titansagent) leave the row C offender list (malevolency official also flips
holder-gated -> waits).

Changed files: `src/core/reaction_pause.py`, `src/core/hooks/factions/nomad.py`,
`src/core/hooks/factions/titans.py`, `src/core/tactical.py` (gate - outside the owned list
in Context but the only closing step for the ships-moved/planet-gain windows; precedent
T-0399 attempt 2/3 gates), `tests/test_reaction_pause.py` (6 new tests, one queue test per
new pause point), `tests/test_component_windows.py` + `tests/test_action_card_windows.py`
(scenario-class assertions flipped slips/holder-gated -> waits; needed for the QA gate),
`docs/audit/2026-12-10/COMPONENT_WINDOWS.md` (regenerated), this ticket.
`docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md` was not regenerated (not listed in the
ticket); `docs/rules/R54.md` 54.10 wording left for the orchestrator (not in owned scope).

QA (all run in this session):

- `uv run pytest -q tests/test_reaction_pause.py tests/test_component_windows.py tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py tests/test_queued_plays.py` — 163 passed.
- `uv run pytest -q -n auto tests/engine/test_legal_windows.py` — 46 passed.
- `uv run ruff check src/core src/audit` — clean. `uv run mypy src/core/reaction_pause.py src/audit/component_windows.py` — clean (also clean on tactical.py, titans.py, nomad.py, test_reaction_pause.py).
- Extra neighbour check for the tactical gate: `pytest -q -n auto tests/test_tactical.py tests/test_capacity.py tests/test_fleet_pool.py tests/test_reactions_tactical.py tests/test_invasion.py tests/test_space_cannon.py tests/test_battle.py` — 147 passed.

Skipped: full suite (not in ticket QA); frontend (backend-only ticket).

### Anti-vacuity

Disabled the new `PAUSE_POINTS` entries and the `combat.step/after` group member in
`reaction_pause.py` (commented out, restored afterwards): all 6 new tests failed —
`test_pauza_po_ruchu_sardakkhero_...` at tests/test_reaction_pause.py:1500
(`assert (None is not None)`), stymie :1554, ragh :1605, malevolency :1656, titans :1708
(same assertion), thundarian :1759
(`assert ('combat.step', 'after') in covered`). Restored: 6 passed.

Open questions: none blocking. Note for the orchestrator: R54 54.10 list and
`ACTION_CARD_WINDOWS.md` regeneration were left out of the owned-file scope.

### Attempt 2

Reviewer SHOULD_FIX x1 + nits addressed:

1. The Titans-specific `_key_windows` filter is dropped entirely (and
   `titans.hits_pause_live` deleted): `leaders.state_of(...) == UNLOCKED` was true by
   default for every non-owner, so the filter restricted nothing, and for an exhausted
   Titans agent it suppressed the pause for every other hits-assigned reactor. Outside a
   combat the normal eligibility now decides, like `SHIPS_MOVED/AFTER` (live relations +
   window-component users); inside a combat the hits windows still yield to the grouped
   roll-after window. Docstrings/comments in `reaction_pause.py` updated. Guard test
   extended in `test_pauza_przed_przypisaniem_titans_kolejkuje_agenta`: with the Titans
   agent exhausted, the target's Maneuvering Jets still opens the pause and holds the
   assignment; with no reactor at all (empty hands/deck) there is still no pause and the
   assignment proceeds.
2. Ruff E501 in `tests/test_reaction_pause.py` fixed; ruff now run on tests too.
3. `docs/rules/R54.md` 54.10 paused-windows list updated with the five T-0400 points
   (ships moved, planet gained, tactical-action end, hits assigned + the Thundarian
   grouped moment), same style as the T-0398/T-0399 entries.
4. `docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md` regenerated by tool: waits official
   60 -> 68, PAX 58 -> 67 (experimental/rescue/reparations/salvage-PAX leave rewind;
   infiltrate and mjets1-4 leave holder-gated; all to waits via the new pause points).

Anti-vacuity (attempt 2): temporarily suppressed all `hits_assigned/before` windows in
`_key_windows` (own-file edit, restored after): the titans test failed at
`tests/test_reaction_pause.py:1708` (`assert bare.reaction_pause is not None` in the
maneuvering-jets guard). Restored: green.

QA (attempt 2):

- `uv run pytest -q tests/test_reaction_pause.py tests/test_component_windows.py tests/test_action_card_windows.py tests/test_tactical.py tests/engine/test_legal_windows.py` — 173 passed.
- `uv run ruff check` on all touched files incl. tests — clean.
- `uv run mypy` on all touched files (core, audit, tests) — clean, 12 files.
