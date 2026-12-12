---
id: T-0416
title: PAX Emergency Session copy is discarded right after the agenda it granted
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

With one or more PAX Emergency Session cards in the common play area, each copy leaves the table (to the agenda
discard pile) as soon as the additional agenda it granted has been resolved, instead of all copies staying in play
until the end of the agenda phase. Players see it go in the Activity feed at that moment.

## Context

- Card: `assets/data/agendas/absol.json:152` - "...the speaker reveals and the players vote on 1 additional
  agenda. Then discard this card."
- Ruling: `docs/rules_pax/C_agendas.md:669` (`C_agendas/emergency-session/6`): "A copy is discarded once the
  additional agenda it granted has resolved." User confirmed 2026-12-12.
- Code: `src/core/agenda_phase.py:208` `_place_emergency_session`, `:228` `_grant_emergency_session`, `:239`
  `_end_emergency_sessions` (called at `:1574` and `:1634`) - today a copy is only marked `granted=True` when its
  extra agenda ends and every copy is discarded at phase end (history: `docs/tickets/T-0372-pax-todo-ag-6-c-agendas.md:151-158`, T-0126).
- Discards go through the central deck piles helper (`deck_piles`) - same call `_end_emergency_sessions` uses.
- Keep: an Executive Order-drawn copy is still discarded at once (`C_agendas.md:667`); copies stack (`:665`).
- Test: `tests/factions/test_flows_absol.py:1771` `test_ag6_emergency_session_not_an_agenda_stacks_and_discards`
  (cites `/6` today but asserts only the marking) - make it prove the copy is in the discard pile right after its
  agenda resolves while a second copy is still in play.
- Activity: the discard must show in the feed (`core/activity.py`, `tests/test_activity.py`).

## Steps

1. `src/core/agenda_phase.py` - when the additional agenda granted by a copy finishes resolving, discard that
   copy (central discard helper); `_end_emergency_sessions` keeps handling only what is left (skipped / never
   granted).
2. `tests/factions/test_flows_absol.py` - strengthen the `/6` test as above.
3. Orchestrator at commit: drop the `todo` for `C_agendas/emergency-session/6`.

## Done when

- Two copies: after the first extra agenda, copy 1 is in the discard and copy 2 still in play; after the second,
  both discarded; phase-end skip behaviour unchanged.

## QA

```bash
uv run pytest -q tests/factions/test_flows_absol.py tests/test_agenda_phase.py tests/test_activity.py tests/test_pax_agendas_4.py
uv run ruff check src/core/agenda_phase.py
uv run mypy src/core/agenda_phase.py
```

## Out of scope

- Other agenda-phase changes (T-0413 owns the abstain change in the same file - run after it).

## Result

- `src/core/agenda_phase.py`: `_grant_emergency_session` (mark-only) replaced by
  `_discard_spent_emergency_session` - when an additional agenda resolves in
  `continue_after_wormhole`, the oldest ungranted copy is removed from the common play area and
  discarded at once via the central `card_draw.discard_agenda` helper plus a `discarded` history
  row, so the Activity feed shows it at that moment. Whether another agenda follows is captured
  before the discard. `_end_emergency_sessions` now only handles what is left (never-granted /
  legacy `granted` copies; skipped copies still kept for the next phase). `agendas_this_phase`
  counts already-resolved extras whose copies have left play, so `totalAgendas` stays correct
  (e.g. agenda 4 of 4) after the first copy is discarded.
- `tests/factions/test_flows_absol.py`: `test_ag6_emergency_session_not_an_agenda_stacks_and_discards`
  now proves copy 1 is in `agenda_discard` (with a discarded history row and an Activity fact)
  right after agenda 3, while copy 2 is still the only copy in play; agenda 4 still runs and
  both copies end discarded.
- `tests/pax_rulings_status.json`: deleted only the `todo` entry for
  `C_agendas/emergency-session/6` (the test cites it); no other entries touched.

### QA

- `uv run pytest -q tests/factions/test_flows_absol.py tests/test_agenda_phase.py tests/test_activity.py tests/test_pax_agendas_4.py` - 292 passed.
- `uv run pytest -q tests/test_pax_ruling_coverage.py` - 5 passed.
- `uv run ruff check src/core/agenda_phase.py` - no issues. `uv run mypy src/core/agenda_phase.py` - no issues.
- Adjacent emergency coverage: `uv run pytest -q tests/rulings_general/test_rulings_pax_absol_rules.py tests/test_flows_agenda.py tests/test_pax_agendas_1.py -k emergency` - 6 passed.
- Skipped: full suite (per instructions), frontend QA (no frontend files changed).

### Anti-vacuity

- With `_discard_spent_emergency_session` temporarily disabled (early `return` inserted by edit,
  production hunk only): `test_ag6_emergency_session_not_an_agenda_stacks_and_discards` FAILED at
  `assert "absol_emergency1" in state["decks"]["agenda_discard"]` (discard pile was
  `['mutiny', 'mutiny', 'mutiny']`).
- Disable removed; the same test passes again (1 passed, and green in the full QA run above).

### Attempt 2

Reviewer SHOULD_FIX (`agendas_this_phase` COMPLETE branch double-counted kept copies):

- `src/core/agenda_phase.py`: at `AgendaStep.COMPLETE`, `agendas_this_phase` now returns
  `agenda_number` directly - copies still in play at COMPLETE are Pax Magnifica "Against"
  leftovers kept for the NEXT phase and no longer inflate this phase's total. Mid-phase
  counting unchanged (scheduled total still counts already-resolved extras).
- `tests/factions/test_flows_absol.py`: new
  `test_ag6_pax_against_on_extra_agenda_keeps_second_copy` - two copies, Pax Magnifica
  "Against" on the first extra agenda (agenda 3): mid-phase `totalAgendas` is still 4; at
  COMPLETE (captured via a direct core `continue_agenda` on a clone, since the API commit
  auto-advances past COMPLETE) `agendas_this_phase == 3`, copy 1 is discarded (its agenda
  resolved), copy 2 stays in play undiscarded, and the kept-copy state survives the API
  continue too.

QA (attempt 2):

- `uv run pytest -q tests/factions/test_flows_absol.py tests/test_agenda_phase.py tests/test_activity.py tests/test_web_data.py tests/test_pax_agendas_4.py tests/test_pax_ruling_coverage.py` - 362 passed.
- `uv run ruff check src/core/agenda_phase.py tests/factions/test_flows_absol.py` - no issues.
  `uv run mypy src/core/agenda_phase.py` - no issues.

Anti-vacuity (attempt 2):

- With the COMPLETE branch temporarily restored to the old formula
  (`AGENDAS_PER_PHASE + extra + max(0, agenda_number - AGENDAS_PER_PHASE)`):
  `test_ag6_pax_against_on_extra_agenda_keeps_second_copy` FAILED at
  `assert agenda_phase.agendas_this_phase(completed) == 3` (`assert 4 == 3`).
- Fix restored; the new test and the original `/6` flow test pass again (2 passed), and the
  full QA run above is green.
