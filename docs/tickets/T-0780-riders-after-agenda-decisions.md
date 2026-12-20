---
id: T-0780
title: Riders resolve only after the agenda's own decisions are answered
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

When an agenda outcome opens a player decision (for example PAX Grant Reallocation's research choice), every
successful rider waits until that decision is answered: no rider pays out and no rider order is asked before
the agenda is fully resolved. Then riders resolve as today (automatically when the order needs no choice, the
chooser picks otherwise), and only then can the speaker continue.

## Context

- Source: director audit 2026-12-19 (`agenda_phase.py` finding 6), confirmed by the `rulings` check:
  `docs/rules_tirules/R_agenda_phase.md:58-59` "Riders are resolved after the agenda is fully resolved, in
  speaker order"; each rider card "will be resolved after the effect of the agenda"
  (`docs/rules_tirules/C_action_cards.md:61`); PAX `docs/rules_pax/C_agendas.md:687` "the riders and card
  decisions of this agenda finish first". Our summary `docs/rules/R51.md:50` says only "AFTER the agenda
  effect" - align its wording first (rules discipline: R section before code).
- Code:
  - `src/core/agenda_phase.py:1289-1298` `_resolve`: DURING fires (opens the outcome's offers), riders are
    withheld across AFTER, then `agenda_riders.collect` + `settle_available` run immediately (`:1294-1297`).
  - `src/core/agenda_riders.py:204-233` `choose`: checks `pending_window`, `held_play`, reaction pause - not
    open offers. `settle_available` `:195-201`.
  - `src/core/agenda_phase.py:1389-1398` `choose_rider` (step check only); `continue_agenda` `:1603-1620`
    already calls `turn_flow.require_no_open_decisions` (`src/core/turn_flow.py:141, 162`) and refuses while
    riders are pending.
- The missing piece is a trigger to settle riders once the last open decision closes. Find the place where an
  agenda-phase offer / decision is answered (`rg -n "pending_offers" src/core/offers*.py src/core/triggers.py`,
  and how `AgendaStep.RESOLVED` decisions finish) and call `settle_available` there when
  `state.agenda.pending_riders` and `turn_flow.open_decisions_reason(state) is None`. One call site; do not
  scatter it.
- Existing tests that must stay green: `tests/rulings_general/test_rulings_fix_riders.py:49-128`,
  `tests/rulings_general/test_rulings_agenda_phase.py:245-259`, `tests/test_reactions_agenda.py:474`,
  `tests/test_flows_agenda.py:92`, PAX riders `tests/test_pax_action_cards.py:2114-2249`.
- Guards: `tests/test_ruling_coverage.py` (the new test carries the `@ruling` marker for
  `R_agenda_phase` notes on riders, same style as `test_rulings_fix_riders.py`), `tests/test_activity.py`.
- Frontend: the rider chooser window already keys off `agenda_riders.options`; no frontend change expected - if
  the UI needs one, stop and report it in `## Result`.

## Steps

1. `docs/rules/R51.md:50` - "Riders resolve after the agenda is fully resolved, including the decisions its
   outcome opens (R_agenda_phase 58; C_agendas PAX 687)".
2. `src/core/agenda_phase.py` - `_resolve` settles riders only when no decision is open; otherwise riders stay
   collected and pending.
3. `src/core/agenda_riders.py` - `choose` refuses while a decision is open
   (`turn_flow.open_decisions_reason`).
4. The decision-answer path found in Context - settles pending riders when the last open decision closes.
5. `tests/rulings_general/test_rulings_fix_riders.py` - an outcome with an open mandatory offer and (a) one
   successful rider: no payout until the offer is answered, then it settles; (b) two riders of one player:
   `choose_rider` raises while the offer is open, works after.

## Done when

- Tests (a) and (b) fail with Steps 2-4 reverted and pass with them (anti-vacuity in `## Result`).
- All rider / agenda tests listed in Context stay green.

## QA

```bash
uv run pytest -q tests/rulings_general/test_rulings_fix_riders.py tests/rulings_general/test_rulings_agenda_phase.py tests/test_reactions_agenda.py tests/test_flows_agenda.py tests/test_pax_action_cards.py
uv run pytest -q -n auto -k "agenda or rider" tests --ignore=tests/engine
uv run pytest -q tests/test_ruling_coverage.py tests/test_activity.py
uv run ruff check src/core/agenda_phase.py src/core/agenda_riders.py
uv run mypy src/core/agenda_phase.py src/core/agenda_riders.py
```

## Out of scope

- Veto on an empty deck (T-0781), Predictive Intelligence (T-0782), frontend.
