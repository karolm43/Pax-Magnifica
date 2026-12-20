---
id: T-0780
title: Riders resolve only after the agenda's own decisions are answered
status: done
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

## Result

### Attempt 2

**Changed files**

- `docs/rules/R51.md` — rider bullet aligned to the rulings (R_agenda_phase 58; C_agendas PAX 687):
  riders resolve after the agenda is fully resolved, including the decisions its outcome opens.
- `src/core/turn_flow.py` — new `agenda_decisions_reason(state)`: `open_decisions_reason` plus a
  standalone `production_grant` ("Finish the production window first."), the ONE predicate shared
  by `continue_agenda`, rider settlement/choice and the bot's legal moves.
- `src/core/agenda_phase.py` — `_resolve` settles collected riders only when
  `turn_flow.agenda_decisions_reason(state) is None`; `continue_agenda` uses the same helper for
  its open-decision + standalone-production gate.
- `src/core/agenda_riders.py` — `choose` refuses while `turn_flow.agenda_decisions_reason` is
  non-None (one `agenda's own decisions` raise; an open outcome offer is reported as the agenda's
  own decision, while a plain between-riders reaction window/no-offer window keeps its own
  message). Comment records that `pending_strategy` is included on purpose (RULES.md 30.5: no
  phase/round begins around an unresolved card primary; an Executive Order agenda is a component
  action).
- `src/core/step_settle.py` — central post-step chokepoint: after `_apply_rules` (so after
  `drop_unanswerable_offers`, elimination, limits) and before `_auto_advance`, `_settle_pending_riders`
  calls `agenda_riders.settle_available(after, registry)` when `agenda.pending_riders` and
  `agenda_decisions_reason` is None. Uses the passed `registry` (no `bound_registry()` bail-out).
- `src/engine/legal.py` — `_agenda_phase` gates `AgendaRider` candidates with the same
  `turn_flow.agenda_decisions_reason(s)` predicate, so it never offers a move core refuses.
- `tests/rulings_general/test_rulings_fix_riders.py` — four `@ruling("R_agenda_phase/notes/8")`
  tests: Grant Reallocation mandatory offer (single rider waits, then settles via `settle_step`;
  two riders: `choose_rider` raises while open, works after), standalone production window holds
  riders through `agenda_decisions_reason`/`continue_agenda`, and over-hand-limit outcome
  (`unconventional`: 8 cards) holds riders until `hand_limit.discard_excess` + `settle_step`.
- `tests/engine/test_legal_agenda_riders.py` (new) — bot offers no `AgendaRider` moves while
  another player is over the hand limit; after `discard_excess` + `settle_step` it offers both
  rider cards and core accepts every candidate.
- `tests/rulings_general/test_rulings_agendas_voting.py`,
  `tests/test_pax_agendas_1.py` — the two Committee Formation tests drive core directly
  (`triggers.accept_offer` bypasses the commit path), so they now call
  `step_settle.settle_step(..., "test")` as the real API/engine commit does; their expectations
  are unchanged (the rules source keeps riders after the agenda's own decisions).

Design choice (Code Review): settlement moved from `triggers._advance_window` (reverted; no
`triggers.py` diff) to `step_settle.settle_step` because the trigger hook missed paths that close
an agenda decision without a window advance (hand-limit discards, windowless parked-offer answers,
elimination, lapsed mandatory offers) and would soft-lock `continue_agenda`. `core/offers.py` is
untouched. Tests driving core directly call `settle_step` instead of changing expectations.

**QA (all run in this session, final design)**

- `uv run pytest -q tests/rulings_general/test_rulings_fix_riders.py tests/rulings_general/test_rulings_agendas_voting.py tests/test_pax_agendas_1.py tests/test_ruling_coverage.py tests/test_activity.py tests/rulings_general/test_rulings_agenda_phase.py tests/test_reactions_agenda.py tests/test_flows_agenda.py tests/test_pax_action_cards.py tests/test_agenda_phase.py tests/engine/test_legal_agenda_riders.py`
  — 514 passed.
- `uv run pytest -q -n auto -k "agenda or rider or vote or settle" tests --ignore=tests/engine`
  — 1387 passed, 8 skipped.
- `uv run ruff check` on all changed Python files — no issues.
- `uv run mypy` on all changed Python files — no issues.

**Skipped**: none.

### Anti-vacuity (final design)

Steps 2-4 reverted by editing only own hunks (agenda_phase `_resolve` unconditional settle,
`agenda_riders.choose` guard removed, `step_settle.settle_step` `_settle_pending_riders` call
removed):

```
FAILED tests/rulings_general/test_rulings_fix_riders.py::test_single_rider_waits_for_the_agenda_outcome_decision
tests\rulings_general\test_rulings_fix_riders.py:185: AssertionError: assert []
FAILED tests/rulings_general/test_rulings_fix_riders.py::test_rider_order_choice_waits_for_the_agenda_outcome_decision
tests\rulings_general\test_rulings_fix_riders.py:214: AssertionError: Regex pattern did not match.
  Expected regex: "agenda's own decisions"
  Actual message: 'Resolve the open reaction window first - players may react between two riders.'
FAILED tests\rulings_general\test_rulings_fix_riders.py::test_rider_waits_for_a_standalone_production_window
tests\rulings_general\test_rulings_fix_riders.py:246: AssertionError: assert AgendaPhaseState(...pending_riders=[]) (pending_riders empty)
FAILED tests\rulings_general\test_rulings_fix_riders.py::test_rider_waits_for_the_hand_limit_discard_and_settles_on_step_settle
tests\rulings_general\test_rulings_fix_riders.py:271: AssertionError: assert [] (pending_riders empty)
4 failed
```

Separately, `src/engine/legal.py` gate reverted (Steps 2-4 intact):

```
FAILED tests/engine/test_legal_agenda_riders.py::test_bot_offers_rider_choice_only_after_the_agenda_decision_closes
tests\engine\test_legal_agenda_riders.py:54: AssertionError: assert [AgendaRider(...trade_rider')] == []
```

Restored the edits: `tests/rulings_general/test_rulings_fix_riders.py` + `tests/engine/test_legal_agenda_riders.py`
= 9 passed, and the full QA above is green.

### Attempt 3

**Changed files (delta)**

- `src/engine/simulate.py` — `determinize`, after settling/parking redacted foreign offers, now
  runs `step_settle.settle_step(state, ctx.registry, ctx.now, "determinize")` when
  `state.agenda is not None and state.agenda.pending_riders`: a declined foreign optional outcome
  offer can close the agenda's last decision, and riders then settle on the filled, seeded state
  (projection-equality invariant unchanged when there is no foreign offer).
- `src/core/step_settle.py` — `_settle_pending_riders` after `_apply_rules` (the tentative
  `game_end.apply_victory(after)` re-run was withdrawn and removed: `objectives.award_points`
  already sets `winner_id`).
- `tests/engine/test_simulate.py` — fast test
  `test_determinize_settles_waiting_riders_after_a_foreign_optional_offer`: mid-agenda state with a
  pending rider and a foreign optional outcome offer; determinize declines the redacted offer,
  riders settle, VP pays, speaker `continue_agenda` works.
- `tests/rulings_general/test_rulings_fix_riders.py` — two more `@ruling("R_agenda_phase/notes/8")`
  tests: elimination of the offer holder in `settle_step` drops the offer first and the rider pays
  in that same step (ordering-sensitive); a winning rider ends the game in the same `settle_step`.
- `tests/test_settle_label_classification.py` — classified the new `"determinize"` label under
  `SETTLED` (guard `test_every_literal_label_is_classified`).

**QA (Attempt 3, all run in this session)**

- `uv run pytest -q tests/rulings_general/test_rulings_fix_riders.py tests/rulings_general/test_rulings_agendas_voting.py tests/test_pax_agendas_1.py tests/test_ruling_coverage.py tests/test_activity.py tests/test_settle_label_classification.py tests/engine/test_legal_agenda_riders.py`
  — 307 passed.
- `uv run pytest -q -n auto -k "agenda or rider or vote or settle" tests --ignore=tests/engine`
  — 1389 passed, 8 skipped.
- `uv run pytest -q -n auto <tests/engine/test_legal*.py tests/engine/test_simulate*.py>`
  — 137 passed (285 s; includes the heavy random determinize-and-play tests; no arena/fuzz).
- `uv run ruff check` / `uv run mypy` on all changed Python files (incl. `simulate.py`,
  `step_settle.py`, all new/changed tests) — no issues.

**Skipped**: none.

#### Anti-vacuity (Attempt 3)

- `simulate.py` determinize block removed: `test_determinize_settles_waiting_riders_after_a_foreign_optional_offer`
  fails at `tests/engine/test_simulate.py:323` — `assert not result.agenda.pending_riders`
  (actual `[PendingRider(effect_id='fx1', player='p2', card='imp_rider', predicted='p1')]`).
- `step_settle._settle_pending_riders` moved before `_apply_rules`: elimination test fails at
  `tests/rulings_general/test_rulings_fix_riders.py:275` — `settled.agenda.pending_riders` still
  `[PendingRider(effect_id='fx1', player='p2', card='imp_rider', predicted='p1')]` because the
  eliminated holder's offer was still open.
- `game_end.apply_victory(after)` re-run: withdrawn by the recheck (`objectives.award_points` sets
  `winner_id`; it could never fire) and deleted; the winning-rider test stays and passes.
- Restored all three edits: filtered run 12 passed and the full QA above is green.

#### Attempt 3 final touch

- Deleted the `game_end.apply_victory(after)` re-run and comment at `src/core/step_settle.py`;
  kept the winning-rider test.
- `src/engine/simulate.py`: the determinize guard is narrowed to `state.agenda is not None and
  state.agenda.pending_riders and turn_flow.agenda_decisions_reason(state) is None`, so the full
  settle runs only when riders can actually settle (imports `turn_flow`).
- QA: `tests/rulings_general/test_rulings_fix_riders.py`, `tests/test_settle_label_classification.py`,
  `tests/engine/test_legal_agenda_riders.py` — 15 passed; `tests/engine/test_simulate.py` — 16
  passed; ruff + mypy on `step_settle.py`, `simulate.py` clean.
