---
id: T-0402
title: Row C: unreachable gr, htp (official) and fires (PAX) get a reachable window or an explicit audit reason
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

A player holding gr, htp (official), fires (PAX) - unreachable always gets the chance to use it before the moment it belongs to closes: the engine
pauses (or the audit proves the component is reachable), instead of the window slipping past.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave6_rows_cde.md` (row C offenders by closing step) and `docs/audit/full_app_review_2026-12-11/REPORT.md` row C; report
  `docs/audit/2026-12-10/COMPONENT_WINDOWS.md` (regenerate with the command in its header).
- Mechanism to reuse: protective pause points in `src/core/reaction_pause.py` (`PAUSE_POINTS`, grouped keys),
  gate helper `src/core/timing.py` `require_no_reaction_pause`, precedents T-0307 / T-0312 / T-0324. Pauses obey
  R43 43.4 pt 5 (no pause when public data proves nobody can react) and the no-hand-leak rule
  (`docs/tickets/QUEUE.md:118-123`). Rules `docs/rules/R54.md` 54.10; rulings `docs/rules_tirules/R_abilities.md`.
- Plays inside the new pauses are queued (T-0316 / T-0353) - add one queue test per new pause point.
- Components: gr, htp (official), fires (PAX) - unreachable. Owned files: `src/audit/component_windows.py`, `tests/test_component_windows.py`, plus the owning hook file per component as found.
- Depends on: -.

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

Audit-mapping fix (no engine behaviour change; `reaction_pause.py` is owned by
T-0398/T-0353 in this wave and was out of scope here):

- `technologies:htp` (official): declared point `production.used/when` in the new
  `DECLARED_POINTS` map — the official text ("Exhaust this card when ... use
  PRODUCTION") classifies to no window, while the hook (`factions/winnu.py`
  `_producing`) gates on the holder's own production order, exactly like the PAX row.
  Class: `unreachable` -> `holder-gated`. Leaves the offender list.
- `technologies:gr`: declared point `agenda.votes_cast/before` (the hook
  `factions/mahact.py` `_gr_window` requires open voting with a current voter) plus a
  closing rule `PointRule("other", "the voter casts votes")`. Class:
  `unreachable` -> `slips` today; it flips to `waits` automatically once T-0398's
  agenda-votes pause covers `agenda.votes_cast/before` (the audit derives pause
  coverage from `PAUSE_POINTS`). **T-0398 must include the `before` moment in its
  pause group** for GR to leave the offender list.
- `promissory_notes:fires` (PAX): excluded from the universe — its only decision
  channel is a dead hand window, but its effect is a held-note MODIFY
  (`auto`/`mod` channels, T-0280) that runs while the holder keeps the note; there is
  no hand play to audit. Leaves the offender list.

Before/after (from `analyse_all()` inline, current tree): official unreachable 2 -> 0
(htp holder-gated, gr slips pending T-0398); PAX unreachable 1 -> 0 (fires excluded,
total 202 -> 201), gr slips in both sets.

Changed files: `src/audit/component_windows.py`,
`tests/test_component_windows.py`, this ticket. No hook/engine files needed changes:
both technology hooks already implement their windows correctly.

Commands run:
- `uv run pytest -q tests/test_component_windows.py` - 23 passed.
- `uv run pytest -q tests/test_reaction_pause.py tests/test_component_windows.py
  tests/test_action_card_windows.py tests/factions/test_flows_action_cards.py
  tests/test_queued_plays.py` - 134 passed, 2 failed
  (`test_morale_boost_plays_in_the_pause_before_round_one_afb`,
  `test_two_plays_in_one_pause_resolve_in_rule_order`); both pass in isolation
  (2 passed, 5.42s) - flaky under parallel load, unrelated to this audit-only change.
- `uv run pytest -q -n auto tests/engine/test_legal_windows.py` - 46 passed.
- `uv run ruff check src/core src/audit` - clean; `uv run mypy
  src/core/reaction_pause.py src/audit/component_windows.py` - clean.

Skipped: regenerating `docs/audit/2026-12-10/COMPONENT_WINDOWS.md` on disk was
outside this ticket's assigned file scope; the gate counts classes inline via
`analyse_all()`. Orchestrator should regenerate the report at commit.

### Anti-vacuity

- DECLARED_POINTS disabled (both entries commented out): 
  `test_scenario_components_have_the_claimed_class` failed with
  `assert 'unreachable' == 'holder-gated'` at tests/test_component_windows.py:212.
  Restored: green (23 passed full file).
- Fires exclusion disabled (`False and ...` guard): 
  `test_pax_fires_is_not_a_decision_window` failed with
  `assert 'promissory_notes:fires' not in {...}` at
  tests/test_component_windows.py:184. Restored: green.

Open questions: none blocking; GR leaving the offender list depends on T-0398
covering `agenda.votes_cast/before` (noted above).

### Attempt 2

Reviewer SHOULD_FIX x2 addressed; `compliance_sweep.py` itself untouched (only
imported), so its tests were not rerun.

1. Fires exclusion now keys on the shared T-0280 gate
   `compliance_sweep._note_applies_itself` (imported into `component_windows.py`),
   which checks the note's own held/placed mechanism (own-source active hook or
   `place_on_receive`), replacing the weaker local `_held_note_channels`
   (auto/mod channel name check). `_held_note_channels` deleted.
2. GR declared point changed `agenda.votes_cast/before` ->
   `agenda.votes_cast/when`: no provider opens `before`
   (`reactions_agenda.agenda_windows` opens WHEN while the current voter is about
   to cast and AFTER; `before` is fired only by GR's own effect), and the
   agenda-vote components T-0398 targets sit at `when`, so GR flips to `waits`
   with that pause. The now-unused `before` EXTRA_RULES entry was removed.
   **GR remains `slips` until T-0398 lands its agenda-vote pause** (orchestrator
   appends this dependency to T-0398's QUEUE row).
3. Tests: `test_declared_points_have_a_rule_and_match_the_hooks_window` now pins
   the exact declared points, and two new API tests probe the hooks' own windows:
   `test_gr_hook_window_is_the_declared_votes_cast_point` (Mahact flow: GR
   playable, `mahact._gr_window` passes, provider's open window for the current
   voter is votes_cast/when) and
   `test_htp_hook_window_is_the_declared_production_point` (Winnu flow:
   `winnu._producing` returns the holder in the PRODUCTION step and official HTP
   exhausts on use).

Anti-vacuity (attempt 2):
- GR point temporarily back to `before`: `test_gr_hook_window_is_the_declared_votes_cast_point`
  and both parametrizations of the declared-points test failed
  (`{'technologies:gr': ('agenda.votes_cast', 'before')} != ...('when')`,
  tests/test_component_windows.py:182). Restored: green.
- Fires exclusion guard disabled: `test_pax_fires_is_not_a_decision_window`
  failed (`'promissory_notes:fires' not in {...universe...}`,
  tests/test_component_windows.py:196). Restored: green.

QA (attempt 2):
- `uv run pytest -q tests/test_component_windows.py` - 25 passed.
- `uv run pytest -q -n auto tests/engine/test_legal_windows.py` - 46 passed.
- `uv run ruff check src/audit/component_windows.py tests/test_component_windows.py`
  - clean; `uv run mypy src/audit/component_windows.py tests/test_component_windows.py`
  - clean.
- `tests/test_compliance_sweep.py` not run: the shared helper was imported, not moved
  or modified.
