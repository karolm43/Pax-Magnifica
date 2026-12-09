---
id: T-0267
title: Expeditions only at the end of the turn, never mid-action or between two actions
status: done
owner: builder
scope: mixed
created: 2026-12-09
---

## Goal

A player can claim a Thunder's Edge expedition slice only at the end of their turn: after their last action
of the turn (both actions with Fleet Logistics) or after passing, with no tactical action in progress. Today
the button works as soon as any action was taken, also during movement/invasion of a tactical action and
between the two Fleet Logistics actions (user report 2026-12-09).

## Context

- Rulings (checked by `rulings` 2026-12-09): `docs/rules_tirules/R_expedition.md:13` (notes/2: "At the end of
  their turn, a player may perform an expedition"), `:23` (notes/5.1: one slice at the end of each of their
  turns). No LRR section; no timing in `assets/`.
- Our summary is wrong: `docs/rules/R50.md:12-13` says "after an action or pass". The ruling wins; fix R50
  first.
- Interpretation (orchestrator, told to the user 2026-12-09, no objection): "end of turn" = the player has no
  action left this turn (`action_budget.actions_left == 0`, `src/core/action_budget.py:56-66`) or has passed,
  AND no tactical action is in progress (`state.active_system` is None), AND the existing blockers still hold.
- Code: `src/core/expeditions.py:59-95` (`expedition_block_reason`, gate `:73`, blockers `:75-83`,
  `_require_expedition_moment` `:92-95`, `perform_expedition` `:193`); one-per-turn `:87` stays.
  API view `src/api/routers/thunders_edge.py:55-61`, POST `:99-125` (already has `actor`).
  UI gate `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx:303`
  (`canExpedition = isAction && (tookAction || hasPassed) && !windowOpen`); hint text
  `frontend/src/domains/thunders-edge/ExpeditionModal.tsx:183-187`.
- Check how a turn with no actions left ends today (explicit "End turn" step or automatic). If the turn ends
  automatically after the last action so that no end-of-turn moment exists for the player, stop, set
  `blocked` and describe it - do not invent a new turn step.
- Existing tests: `tests/rulings_general/test_rulings_objectives_2.py:482,597`, `tests/test_thunders_edge.py:408`.
  Ruling IDs `R_expedition/notes/2` and `/5.1` are not in `tests/rulings_status.json`.

## Steps

1. `docs/rules/R50.md` §50.1 - replace "after an action or pass" with the end-of-turn wording above, cite
   `R_expedition.md:13,23`.
2. `src/core/expeditions.py` - the gate becomes: (no actions left this turn or passed) and no tactical action
   in progress, plus the existing blockers. Use the existing `action_budget` / state helpers, not new flags.
   The block reason is a clear English sentence for the player ("Expeditions happen at the end of your turn").
3. `TurnControls.tsx` - drive `canExpedition` from the backend `can_perform` already in web-data / the
   thunders-edge view instead of a duplicated frontend rule, if that view is available there; otherwise mirror
   the new condition exactly. No visual change.
4. Tests: `@ruling("R_expedition/notes/2")` rejected while a tactical action is in progress; rejected between
   two Fleet Logistics actions; accepted after the last action and after passing. Update the existing tests
   that relied on the old moment. A vitest case for the button state if step 3 touches logic.
5. Make sure the bot (`src/engine/`) only offers the expedition at the new moment (it should read the same
   core predicate; check and say so).

## Done when

- A player cannot open/perform an expedition mid tactical action or with an action left; can after the last
  action or after passing; once per turn as before.
- R50 matches `R_expedition.md`.
- `tests/test_ruling_coverage.py` stays green with the new `@ruling` IDs.

## QA

```bash
uv run pytest -q tests/test_thunders_edge.py tests/rulings_general/test_rulings_objectives_2.py tests/test_ruling_coverage.py tests/engine/test_legal_choices.py
uv run ruff check src/core/expeditions.py src/api/routers/thunders_edge.py tests/test_thunders_edge.py tests/rulings_general/test_rulings_objectives_2.py
uv run mypy src/core/expeditions.py src/api/routers/thunders_edge.py tests/test_thunders_edge.py tests/rulings_general/test_rulings_objectives_2.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/TurnControls src/domains/thunders-edge
npx vitest --run src/domains/game-shell/components/TurnControls src/domains/thunders-edge
```

## Out of scope

- Expedition costs, rewards and slices (`expedition_state.py`) - they are correct.
- Any visual redesign of the expedition button or modal.
- Trailer files of the parallel session.

## Result

### The end-of-turn moment exists

`turn_flow.end_turn` (`src/core/turn_flow.py:228`) is an explicit click ("End turn") and the only
place that hands the turn over, so the end-of-turn moment is real: it is the window between the
player's last action (or pass) and that click. Nothing had to be invented.

### Changed files

- `docs/rules/R50.md` §50.1 — "after an action or pass" replaced by the end-of-turn wording
  (no action left this turn — one action, or two with Fleet Logistics — or passed, no tactical
  action in progress, existing blockers), citing `R_expedition.md` notes/2 and notes/5.1.
- `src/core/expeditions.py` — `expedition_block_reason` gate:
  `state.active_system is not None` → "finish your tactical action first";
  `action_budget.actions_left(state, actor_id) > 0` → "take your remaining actions or pass first"
  (`actions_left` is 0 after a pass too, so "passed" needs no separate flag). One slice per turn
  (`performed_by`) and all previous blockers unchanged.
- `frontend/src/domains/game-shell/components/TurnControls/expeditionButton.ts` (new) — the mirror
  of that gate as a pure `canExpedition(state)` function, used by `TurnControls.tsx`.
- `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx` — `canExpedition` now
  comes from the helper (no actions left / passed, no tactical action, no window; backend decides
  finally); `activeSystem`/`inTacticalAction` moved above it; button title mentions the tactical
  action. No visual change.
- `frontend/src/domains/thunders-edge/ExpeditionModal.tsx` — hint text only ("after your last
  action or after you pass, never during a tactical action").
- `tests/test_thunders_edge.py` — mid-tactical rejection in `test_expedition_moment_and_one_per_turn`.
- `tests/rulings_general/test_rulings_objectives_2.py` — three new `@ruling("R_expedition/notes/2")`
  tests: rejected while a tactical action runs, rejected between two Fleet Logistics actions,
  allowed after passing (the existing test already covers allowed after the last action).

The thunders-edge API view (`can_perform` / `block_reason`) needed no change: it calls
`expedition_block_reason`, so it follows the new gate and the modal now shows the new sentence.

### Bot (step 5)

No engine change was needed and none was made: `src/engine/legal_components.py::end_of_turn` and
`src/engine/legal.py` only call `expeditions.expedition_block_reason`, so the bot stops offering an
expedition mid tactical action and between Fleet Logistics actions without a second rule.

### QA

- `uv run pytest -q tests/test_thunders_edge.py tests/rulings_general/test_rulings_objectives_2.py tests/test_ruling_coverage.py tests/engine/test_legal_choices.py`
  → `2 failed, 144 passed`; both failures
  (`test_granted_sustain_plan_covers_two_hits_in_combat`, `test_granted_sustain_plan_covers_two_space_cannon_hits`)
  are the parallel builder's uncommitted T-0266 work: both test functions are additions in
  `git diff tests/engine/test_legal_choices.py` and `src/engine/legal_tactical.py` is dirty in the
  same session. Nothing in this ticket touches battle/hit plans. Everything else in that file passed.
- `uv run pytest -q tests/engine/test_parity_components.py -k "expedition or thunders"` → 2 passed
  (extra check: the bot's expedition action still matches the endpoint at the new moment).
- `uv run ruff check src/core/expeditions.py src/api/routers/thunders_edge.py tests/test_thunders_edge.py tests/rulings_general/test_rulings_objectives_2.py`
  → no issues.
- `uv run mypy …` (same files) → no issues.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` → no errors.
- `npx eslint src/domains/game-shell/components/TurnControls src/domains/thunders-edge` → no issues.
- `npx vitest --run src/domains/game-shell/components/TurnControls src/domains/thunders-edge`
  → 7 files, 26 tests passed (includes the new `expeditionButton.test.ts`, 7 cases).

### Anti-vacuity

- Backend: restored the old gate (`took_action_this_turn or passed`, tactical check disabled) →
  `tests/test_thunders_edge.py:418` `DID NOT RAISE ValueError` (tactical case),
  `test_rulings_objectives_2.py:505` `DID NOT RAISE ValueError` (tactical case),
  `test_rulings_objectives_2.py:523` `DID NOT RAISE ValueError` (Fleet Logistics case);
  `3 failed, 10 passed`. Restored → `91 passed` for the three backend files.
- Frontend: restored the old rule in `expeditionButton.ts` →
  `expeditionButton.test.ts:42` `expected true to be false` ("disabled during a tactical action")
  plus the Fleet Logistics case, `2 failed | 5 passed`. Restored → `7 passed`.

### Skipped checks

- `npx vitest` for the whole app and `npm run build`: not run, no import/asset or Vite change.
- Full `uv run pytest -q -n auto --dist worksteal`: not run (the engine suite is slow and
  `tests/engine/` is being edited by the parallel T-0266 builder).

### Comments language

Review note: every comment and docstring added or rewritten by this ticket (`expeditions.py`
docstring + two gate comments, `expeditionButton.ts`, and the three expedition comments in
`TurnControls.tsx`) is now English; no pre-existing Polish line was touched and the logic is
unchanged (ruff, eslint, vitest and `tests/test_thunders_edge.py` + `test_rulings_objectives_2.py`
re-run green: 81 passed, 6 vitest files / 24 tests).

### Open questions

- A bonus action outside the turn order (Puppets on a String, Puppets' `not_a_turn`) still reaches
  `actions_left == 0` at its end, so an expedition is offered there. That was already true with the
  old gate and is not an "end of their turn" in `R_expedition` terms; tightening it
  (`action_budget.outside_turn`) is a separate ticket.

