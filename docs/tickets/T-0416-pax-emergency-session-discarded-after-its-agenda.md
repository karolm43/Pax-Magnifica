---
id: T-0416
title: PAX Emergency Session copy is discarded right after the agenda it granted
status: open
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
