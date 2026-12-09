---
id: T-0276
title: Phases advance automatically once nothing is pending, with a notice instead of the speaker's click
status: done
owner: builder
scope: mixed
created: 2026-12-09
---

## Goal

Nobody has to click "Next phase" any more. As soon as a phase is finished and no player has anything left to
answer or use at that moment, the game moves to the next phase by itself and every player gets a short notice
("Action phase begins"). Every "end of phase" / "start of phase" / "end of your turn" ability still gets its
chance first, exactly as with the click. User decision 2026-12-09 ("the speaker does not know they must
advance, it can be any player - make it automatic with information; the windows we refine later").

## Context

- Overrides `docs/rules/R31.md:78-82` ("No auto-transition; phase transition is ANNOUNCED BY THE SPEAKER").
  Rewrite that section: automatic advance, and the list of gates below as the reason no window is skipped.
- Rulings (checked by `rulings` 2026-12-09): `R_abilities.md:29-30,33,37,72` (windows resolve in order, end of
  phase before start of next, never closed silently), `R_speaker.md:20`, `R_strategy_phase.md:12,16`,
  `R_status_phase.md:11,21`, `R_agenda_phase.md:12,61`, `R_action_phase.md:18,23-24`, `R_game_round.md:14`.
- Today (explore 2026-12-09): one path `src/core/phase_flow.py:42` `announce_next_phase` (speaker check `:54`,
  `turn_flow.can_advance_phase` `:58`, routes `:61-64`); route `src/api/routers/flow.py:109` `POST /phase/next`;
  bot `src/engine/legal.py:504,512,596,620,723` -> `act.PhaseNext`. Gates in `turn_flow.py:129-133`
  (pending window, pending offers, hand limit), `:641` (strategy-end reaction pause), `:636` (Sabotage
  `held_play`), `:173-174` ACTION->STATUS on `all_passed`.
- Orchestrator decision (consequence of the user's "do not skip windows"): auto-advance waits for ALL of:
  `pending_window`, `pending_offers`, hand limit, any open `reaction_pause`, `turn_end_window`, `held_play`,
  open combat/invasion/exploration, and for ACTION->STATUS the last passer's turn being over
  (`turn_flow.turn_is_over`, `:179-192`) so "at the end of your turn" abilities are not skipped
  (rulings conflict 1). `finish_status` / `finish_agenda` must check `held_play` too (conflict 2).
- One transition per settle: after a transition the new phase's start-of-phase offers/pauses open first
  (`reaction_pause.py:46-57` via `step_settle.py:99-127`); the next transition is only evaluated after they are
  answered (conflict 3).
- Notice UI exists: `PhaseNoticePanel.tsx:14-18,54-63` (role=status, `kind: "info"`, auto-dismiss) fed by
  `useAppStore.setNotice` (`frontend/src/state/appStore.ts:437-438`); `PhaseSweep.tsx` band; feed already logs
  `phase.start` (`activity.py:319-320`, `describeActivity.tsx:275-278`). Use the info notice; no new design.
- Starts after T-0269 (`turn_flow`/`triggers`) and T-0272 (`src/engine/legal.py`).

## Steps

1. `docs/rules/R31.md` §(2) - rewrite per above, dated user decision.
2. `src/core/phase_flow.py` (+ `turn_flow.py`, `status_phase.py`, `agenda_phase.py`) - one predicate
   `ready_to_auto_advance(state)` built from the gates above, and one auto step that performs at most one
   transition (as the speaker, so the Activity event stays "phase begins") when it is true.
3. Call that step from the single central post-change settle in core (`step_settle.py` or the equivalent that
   every committed action runs through - name it in `## Result`), so humans, bots and replays behave the same.
   `src/api/state_service.py` stays the only mutator.
4. `POST /phase/next` stays for God-Mode/back-compat but is no longer needed; the bot stops emitting
   `PhaseNext` (or it becomes a no-op) - `src/engine/legal.py`.
5. Frontend: remove the "Next phase" / "End agenda phase" / "Next round" buttons for players
   (`TurnControls.tsx:259-265,326,398,407-426`, `StrategyCardPicker.tsx:225-237`, `StatusPhasePanel.tsx:297-303`,
   `Ballot.tsx:268-281`, legacy `GameStatePanel.tsx:1342-1361` if player-facing); show an info notice on every
   phase change ("<Phase> phase begins" / "Round N begins") via `setNotice`. God-Mode keeps its skip.
6. Tests: core - each of the four transitions happens automatically when free; does NOT happen while each gate
   is open (one parametrized case per gate), happens right after the gate closes; ACTION->STATUS waits for the
   last passer's end of turn. Update `tests/test_turn_flow.py`, `tests/test_api.py:730-779`,
   `tests/test_status_api.py`, `tests/test_card_hold.py:351`, `tests/test_action_card_windows.py:443` to the new
   flow. Engine: `tests/engine/test_legal_choices.py` green (the fuzz corpus is run by the orchestrator, not the builder). Vitest for the notice and for the removed
   buttons.

## Done when

- A 3-player game runs strategy -> action -> status -> agenda -> strategy without anyone clicking "Next phase",
  with a notice at each change.
- Every gate holds the transition (tests), and no phase-start/phase-end offer is skipped.
- R31 rewritten.
- Fuzz corpus: NOT run by the builder (user decision 2026-12-09: parallel corpus runs starve each other). The orchestrator runs it once per batch before commit.

## QA

```bash
uv run pytest -q tests/test_turn_flow.py tests/test_api.py tests/test_status_api.py tests/test_card_hold.py tests/test_action_card_windows.py tests/test_reaction_pause.py tests/factions/test_naalu.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src/core/phase_flow.py src/core/turn_flow.py src/core/status_phase.py src/core/agenda_phase.py src/engine/legal.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell src/shared/ui/StrategyCardPicker src/domains/agenda
npx vitest --run src/domains/game-shell src/shared/ui/StrategyCardPicker src/domains/agenda
```

## Out of scope

- The final look of the phase notice (later design ticket).
- PAX Crown of Emphidia timing (T-0277). Moontree Staff is a `sigma` homebrew relic, not enabled anywhere - ignore it.
- Trailer files of the parallel session.

## Result

### Files changed

- `src/core/phase_flow.py` — `ready_to_auto_advance(state)` (the gate list) and `auto_advance(state,
  registry)` (one transition via `announce_next_phase`, so the flow is the speaker's).
- `src/core/step_settle.py` — the one central post-change settle now runs `_apply_rules` then
  `_auto_advance`; `_auto_advance` takes at most ONE transition and re-applies `_apply_rules` to
  the new phase so its start-of-phase windows/offers open before the next one. Exempt labels
  (God-Mode/setup/clock) still skip it. (`_apply_rules` keeps T-0273's
  `economy.settle_commodities(after)` untouched.)
- `src/core/status_phase.py` — `_require_start_of_status_resolved` blocks step-1 scoring until
  the status phase's opening offers (PAX Crown of Emphidia, step announcements) are answered;
  offers raised DURING scoring (Magmus, Pillage) do not block. `finish_status` refuses while
  `held_play` waits for Sabotage.
- `src/core/agenda_phase.py` — `finish_agenda` refuses while `held_play` waits for Sabotage.
- `src/engine/legal.py` — the bot no longer emits `PhaseNext` (all phase flow is automatic).
- `docs/rules/R31.md` — §31.4(1)(2), §31.5(3)(4)(5): automatic advance, the gate list, the
  notice, the Crown ordering.
- Frontend: `TurnControls.tsx`, `GameStatePanel.tsx`, `StrategyCardPicker.tsx`,
  `StatusPhasePanel.tsx`, `Ballot.tsx`, `agendaView.ts`, `CouncilStatus.tsx` remove the player
  "Next phase"/"End agenda phase"/"New round" controls; `PhaseSweep.tsx` + `keyMoments.ts`
  (`phaseNotice`) show the info notice (`setNotice`) on every phase change. God-Mode keeps
  "Skip phase".
- Tests: `tests/test_turn_flow.py` (new auto-advance/gate/notice/held-play tests),
  `tests/test_api.py`, `tests/test_status_api.py`, `tests/test_action_card_windows.py`,
  `tests/factions/flow_harness.py`, `tests/test_pax_agendas_1.py`, `tests/test_flows_agenda.py`;
  frontend `keyMoments.test.ts`, `StrategyCardTable.test.tsx`, `AgendaOverlay.test.tsx`,
  `agendaView.test.ts`.

### Central settle named

`src/core/step_settle.settle_step` is the single post-change settle every committed action runs
through (`StateService._draft`, `engine.apply_and_settle`, `simulate.Table.advance_clock`). The
auto step is called there, so humans, bots and replays behave the same.

### QA (real output, this session)

- `uv run pytest -q tests/test_turn_flow.py tests/test_api.py tests/test_status_api.py tests/test_card_hold.py tests/test_action_card_windows.py tests/test_reaction_pause.py tests/factions/test_naalu.py` — **223 passed**.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` — **9441 passed, 112 skipped, 1 failed**; the failure is `tests/test_transaction.py::test_stol_wymiana_po_dwoch_ready` — T-0273's area (utilities cap p2's commodities to 0 because the hand-built state has `commodity_value=0`), out of my scope, not fixed.
- `uv run ruff check src tests` — **All checks passed!**
- `uv run mypy src/core/phase_flow.py src/core/turn_flow.py src/core/status_phase.py src/core/agenda_phase.py src/engine/legal.py` — **Success: no issues found in 5 source files**.
- `uv run pytest -q tests/engine/test_legal_choices.py -n auto` — **56 passed**.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — clean.
- `cd frontend && npx eslint src/domains/game-shell src/shared/ui/StrategyCardPicker src/domains/agenda` — clean.
- `cd frontend && npx vitest --run src/domains/game-shell src/shared/ui/StrategyCardPicker src/domains/agenda` — **90 files, 527 tests passed**.
- Fuzz corpus: **not run** (ticket decision 2026-12-09: the orchestrator runs it once per batch).

### Anti-vacuity

1. `step_settle._auto_advance` call commented out: `test_strategy_phase_advances_to_action_by_itself`,
   `test_action_phase_advances_to_status_by_itself`, `test_action_to_status_waits_for_the_last_turn_to_end`,
   `test_auto_advance_starts_right_after_the_gate_closes`, `test_one_transition_per_settle` failed
   (`assert <Phase.ACTION> is <Phase.STATUS>`, `assert <Phase.STATUS> is <Phase.STRATEGY>`, …).
   Restored → `tests/test_turn_flow.py` + `tests/test_status_api.py` 71 passed.
2. `_require_start_of_status_resolved` body neutered: `test_status_scoring_waits_for_start_of_status_offers`
   failed with `DID NOT RAISE ValueError`. Restored → green.
3. `finish_status` / `finish_agenda` `held_play` guards neutered:
   `test_finish_status_refuses_while_a_card_waits_for_sabotage` and
   `test_finish_agenda_refuses_while_a_card_waits_for_sabotage` failed `DID NOT RAISE ValueError`.
   Restored → green.
4. Frontend: before the change `StrategyCardTable.test.tsx` failed on the presence of the
   "Next phase" button; `AgendaOverlay.test.tsx` failed on the removed "End agenda phase"; after
   the change they assert the button is absent and the passive/notice copy.

### Open questions / notes

- The Activity feed records the action that CLOSED the phase under its own label (e.g. `turn:end`),
  not a separate `phase.start` snapshot: the transition happens inside that one commit. The
  player-facing announcement is the `setNotice` info line (Step 5). Adding a second `phase:next`
  snapshot would need a `StateService` split (two drafts) and is not part of this ticket; flag for
  the orchestrator.
- Tutorial steps still point at `TUTORIAL_TARGETS.nextPhase` (`tourSteps.ts`, `guides/status.ts`,
  `coachHint.ts`); the anchor is gone. Not in this ticket's QA folders — flagged, not changed.

### Attempt 2 (review changes requested)

Rework addressing the review. T-0273 (`f93f0eda`) is committed; its `economy.settle_commodities`
call stays inside `_apply_rules` in `src/core/step_settle.py`.

**1. Tutorial copy + orphan target (SHOULD_FIX 1)**
- `frontend/src/domains/tutorial/coachHint.ts` — the `canAdvancePhase` hint now says the phase
  ends by itself (shown to the table, not "the speaker presses Next phase"); agenda variant says
  the next round starts by itself.
- `frontend/src/domains/tutorial/targets.ts` — removed the dead `nextPhase: "next-phase"` target
  and its `TARGET_SELECTORS` entry.
- `frontend/src/domains/tutorial/guides/status.ts` — COMPLETE step: "the phase ends by itself
  once nothing is pending", targets the status panel only.
- `frontend/src/domains/tutorial/tourSteps.ts` — the "speaker moves on" step is now "the phase
  moves on by itself", targeting the phase panel.
- `frontend/src/domains/tutorial/{coachHint.test.ts,guides/guides.test.ts,MilestoneTips.test.tsx}`
  updated to the new copy.

**2. Activity feed (SHOULD_FIX 2)** — no `StateService` split.
- `src/core/activity.py` — new `phase_started` fact (value = the new phase, detail = the round
  when it changed), added in `derive_activity` when the state diff shows a phase/round change and
  the label is not one of the dedicated flow labels (`phase:next`, `phase:skip`, `round:next`).
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` — one line:
  "Status phase begins" / "Round 3 begins".
- `docs/rules/R31.md` §31.4(2) now describes the fact instead of claiming a `phase.next` entry.
- `tests/test_activity.py` — three tests on the real `step_settle.settle_step` path
  (ACTION→STATUS fact, STATUS→new-round fact with the round detail, no duplicate on `phase:next`);
  `describeActivity.phaseStarted.test.tsx` renders both lines.

**3. NITs**
- Dead code removed: `useStrategyPicker` (`speakerPlayer`/`canAdvance`/`advance`), the
  `[data-speaker-cta]` + `.nextPhaseBtn`/`@keyframes nextPhasePulse` CSS, and
  `useBoardEditor.nextRound` (grep-confirmed unused). `nextPhase` stays for the back-compat route.
- `src/core/phase_flow.py` — `auto_advance` now sends an `AGENDA` + `agenda is None` state through
  `announce_next_round` (the `/round/next` path: TG on unchosen cards, card reset, round +1)
  instead of the bare `next_phase` wrap. `test_agenda_without_steps_advances_like_next_round`
  covers it.
- `src/core/status_phase.py` — `relic_instead_of_score` no longer keeps the old broad
  `turn_flow.require_no_open_decisions`; it uses the SAME `_require_start_of_status_resolved` gate
  as `score_objective` (opening offers only; offers raised during scoring pass). The rule for this
  choice: Crown of Emphidia (PHASE/START) resolves before step 1, while Magmus/Pillage are raised
  BY the scoring and keep their own order.

**QA (attempt 2, real output)**
- `uv run pytest -q` 7 named files + `tests/test_activity.py` — **349 passed**.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` — **9465 passed, 112 skipped, 0 failed**.
- `uv run pytest -q tests/engine/test_legal_choices.py -n auto` — **56 passed**.
- `uv run ruff check src tests` — All checks passed.
- `uv run mypy src/core/phase_flow.py src/core/turn_flow.py src/core/status_phase.py src/core/agenda_phase.py src/core/activity.py src/engine/legal.py` — Success: no issues found.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — clean.
- `cd frontend && npx eslint src/domains/game-shell src/shared/ui/StrategyCardPicker src/domains/agenda src/domains/tutorial src/api/useBoardEditor.ts` — clean.
- `cd frontend && npx vitest --run src/domains/tutorial` — **173 passed**.
- `cd frontend && npx vitest --run src/domains/game-shell src/shared/ui/StrategyCardPicker src/domains/agenda src/domains/tutorial` — **106 files, 702 tests passed**.
- Fuzz corpus: not run (orchestrator runs it once per batch).

**Anti-vacuity (attempt 2)**
- `activity.derive_activity` phase-fact branch disabled (`if False and ...`):
  `test_automatic_phase_advance_is_a_feed_fact` / `test_automatic_new_round_is_a_feed_fact`
  failed (missing `phase_started`); restored green.
- `phase_flow.auto_advance` agenda special case disabled: `test_agenda_without_steps_advances_like_next_round`
  failed `1 == 2` (round not incremented); restored green.
- `describeActivity` `case "phase_started"` renamed: the two vitest assertions failed (empty facts /
  "Round 3 begins" missing); restored green.

**Left as-is / flagged**
- `src/core/actor.py` still emits a "speaker is advancing the next phase" wait reason when
  `turn_flow.can_advance_phase` is true but an extra gate holds auto-advance. Not in the review
  list; the tutorial no longer tells anyone to click, but the wait reason copy could be reworked
  with the actor/wait-reason pass.



### Review (orchestrator)

reviewer round 2: VERDICT APPROVE, NITs (not fixed): `src/core/actor.py:481` still emits a blocking 'advancing to the next phase (speaker)' wait reason (misleading, no legality effect); the agenda coach hint's `agenda-action` target is gone at COMPLETE (text-only, nothing pulses); `round:next` exclusion untested and `initial`/`game:new` not excluded from `phase_started`. Orchestrator QA: 7 named files + flows 294 passed (round 1), `test_legal_choices.py` 56 passed on the final tree; reviewer: non-engine 9465 passed, vitest 702 passed, ruff/mypy/tsc/eslint clean. Includes T-0273's per-step `settle_commodities` call inside `step_settle._apply_rules`.
