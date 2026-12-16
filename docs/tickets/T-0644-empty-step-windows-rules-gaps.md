---
id: T-0644
title: Empty tactical steps still offer their timing windows - Emergency Repairs in a Space Cannon Offense step with no shooter, start-of-invasion cards when nothing can land
status: done
owner: builder
scope: mixed
created: 2026-12-16
---

## Goal

When the engine skips a tactical step because nothing happens in it, a player who holds a card that is played
"during the Space Cannon Offense step" or "at the start of the Invasion step" still gets the chance to play it, the
same way they would in a busy step. If nobody holds such a card, nothing changes and the step is skipped silently.

## Context

- Rulings check (director 2026-12-16, `rulings` agent) - pre-existing gaps, found while planning auto-skip (T-0639):
  - `docs/rules_tirules/R_tactical_action.md:26`: the five steps happen in every tactical action unless explicitly
    skipped; only space combat has an explicit skip (`:19`).
  - Emergency Repairs (`docs/rules_tirules/C_action_cards.md`, Emergency Repairs item 0: playable "during the Space
    Cannon Offense step of the current action"): its window exists only while `space_cannon.is_open`
    (`src/core/hooks/reactions_combat.py:500-509`); with no shooter `open_offense` opens no window
    (`src/core/space_cannon.py:906-910`, called from `src/core/tactical.py:453-456`), so the card is unreachable.
    No `PAUSE_POINTS` entry (`src/core/reaction_pause.py:124-196`). Test today only with a shooter
    (`tests/rulings_general/test_rulings_ac_combat_move.py:758-769`).
  - Disable (C_action_cards Disable item 2: "not played until the start of the Invasion step") and other
    `INVASION/START` windows (pause `reaction_pause.py:165`; hooks `src/core/hooks/reactions_invasion.py:516,537,559`):
    the event fires only when the invasion opens (`src/core/invasion.py:178-190`); with nothing to bombard and nothing
    landable (`invasion.py:178-181`) no window and no pause at all.
- R sections disagree with the rulings - the R section is the bug and is fixed first:
  - `docs/rules/R40.md:32` says the invasion "does not open if there is neither bombardment nor forces to commit" -
    keep that for the invasion UI, but add that the Invasion step itself still happens and its start window opens.
  - `docs/rules/R19.md:47-61` documents `advance_skipping_empty` / `auto_open_step` but not the empty-step rules
    (`tactical.py:408-433`) nor the step windows they must keep.
  - `docs/rules/R54.md:47` lists the `INVASION/START` pause but not the empty-step case.
- Window mechanics: reaction pauses open only when someone can play (quick windows, solo closes at once - R54 54.13,
  T-0421), so in most games this adds no waiting. Use the existing pause machinery; never `if card == ...` in
  `tactical.py` - the window point is generic (`PAUSE_POINTS`, `timing`), the cards already register on it.
- Guards: `tests/test_ruling_coverage.py` (both ruling items get a test or status), `tests/test_activity.py` if a
  visible effect changes (it should not: no new event kind expected), engine parity
  (`tests/engine/test_actions_parity.py`) if `src/engine/legal*.py` must offer the play in the empty step.

## Steps

1. `docs/rules/R19.md`, `docs/rules/R40.md`, `docs/rules/R54.md` - state the rule above with the ruling citations.
2. `src/core/tactical.py` (`advance_skipping_empty`) + `src/core/space_cannon.py` / `src/core/invasion.py` /
   `src/core/reaction_pause.py` - when Space Cannon Offense or Invasion is skipped as empty, still raise that step's
   start window (Space Cannon Offense step window; `INVASION/START`) through the generic pause path, then continue.
3. `src/engine/legal*.py` - only if the engine must see the play in the empty step (parity).
4. `tests/rulings_general/test_rulings_ac_combat_move.py` - Emergency Repairs playable in a Space Cannon Offense step
   with no shooter; Disable offered at the start of an invasion step with nothing to land; no pause at all when nobody
   holds such a card (step skipped, same state as today). Update `tests/rulings_status.json` notes if needed.

## Done when

- Both cards are playable in an empty step; without a holder the flow is unchanged (existing `tests/test_move_batch.py`
  `:171-186` and tactical tests green).
- R19, R40, R54 match the rulings.

## QA

```bash
uv run pytest -q tests/rulings_general/test_rulings_ac_combat_move.py tests/test_move_batch.py tests/test_reaction_pause.py tests/test_tactical.py tests/test_ruling_coverage.py
uv run pytest -q tests/engine/test_actions_parity.py
uv run ruff check src/core/tactical.py src/core/space_cannon.py src/core/invasion.py src/core/reaction_pause.py tests/rulings_general/test_rulings_ac_combat_move.py
uv run mypy src/core/tactical.py src/core/space_cannon.py src/core/invasion.py src/core/reaction_pause.py
```

## Out of scope

- Frontend; Emergency Repairs' other timings; any change to which steps are skipped.

## Result

Changed files (plus the two hook window providers named in Context as immediate neighbours):

- `docs/rules/R19.md` (19.1 empty-step rule), `docs/rules/R40.md` (40.2 invasion stays unopened
  while the step/window happens), `docs/rules/R54.md` (54.10 empty-step start windows).
- `src/core/tactical.py`: `advance_skipping_empty` keeps an empty Space Cannon Offense or Invasion
  step when `reaction_pause.would_pause_stay` says the start-window pause holds; `_step_is_empty`
  uses `invasion.is_empty_step`; leaving an empty Invasion step expires `Duration.INVASION` effects.
- `src/core/space_cannon.py`: `offense_step_window` (live pending window or empty step, log `"[]"`).
- `src/core/invasion.py`: `_invasion_work` extracted from `begin_invasion` and `is_empty_step`
  (probe carries a temporary `InvasionState`, no `state.invasion` created).
- `src/core/reaction_pause.py`: `PAUSE_POINTS[(COMBAT_STEP, START)]` (only the empty Space Cannon
  Offense context in `_key_windows`), and `would_pause_stay` mirroring `sync`/quick-settle/bluff.
- `src/core/hooks/reactions_combat.py`: Emergency Repairs provider also fires for the empty
  offense step (`offense_step_window`) keeping the `is_open` audit token.
- `src/core/hooks/reactions_invasion.py`: `invasion_windows` emits `INVASION/START` for the empty
  step; Blitz/Bunker/Disable conditions and effects read the active system in the empty step.
- `tests/rulings_general/test_rulings_ac_combat_move.py`: new tests (Emergency Repairs in an
  empty Space Cannon Offense step + pause, Disable at the start of an empty Invasion step + no
  `state.invasion` + duration expiry, silent skip without a holder).
- `tests/rulings_status.json`: no change needed (existing ruling ids already covered; the new
  tests reuse `C_action_cards/emergency-repairs/1`, `C_action_cards/disable/3`,
  `R_tactical_action/notes/1`).

QA (all run in this session):

- `uv run pytest -q tests/rulings_general/test_rulings_ac_combat_move.py tests/test_move_batch.py tests/test_reaction_pause.py tests/test_tactical.py tests/test_ruling_coverage.py` -> green (in the combined run with `tests/test_space_cannon.py tests/test_invasion.py`: 234 passed).
- `uv run pytest -q tests/engine/test_actions_parity.py` -> 12 passed (no `src/engine/legal*.py` change was needed: pause handling is generic).
- `uv run ruff check src/core/tactical.py src/core/space_cannon.py src/core/invasion.py src/core/reaction_pause.py tests/rulings_general/test_rulings_ac_combat_move.py` and the same on the two touched hook files -> clean.
- `uv run mypy src/core/tactical.py src/core/space_cannon.py src/core/invasion.py src/core/reaction_pause.py src/core/hooks/reactions_combat.py src/core/hooks/reactions_invasion.py` and on the test file -> clean.
- Extra touched-module / guard tests: `tests/test_reactions_combat.py tests/test_reactions_invasion.py tests/test_action_card_windows.py tests/test_component_windows.py` -> 137 passed.

### Anti-vacuity

Temporarily commented out both `reaction_pause.would_pause_stay` early-returns in
`tactical.advance_skipping_empty` (only via the edit tool), then ran
`tests/rulings_general/test_rulings_ac_combat_move.py -k "empty_space_cannon or empty_invasion"`:

- `test_emergency_repairs_in_empty_space_cannon_step_without_shooter` failed:
  `tests/rulings_general/test_rulings_ac_combat_move.py:783: AssertionError: assert None is <TacticalStep.SPACE_CANNON: 'SPACE_CANNON'>`.
- `test_disable_offered_at_start_of_empty_invasion_step` failed:
  `tests/rulings_general/test_rulings_ac_combat_move.py:809: AssertionError: assert None is <TacticalStep.INVASION: 'INVASION'>`.
Restored the two returns and reran all touched suites green (234 passed, then 12 parity, 137 module tests).

Open questions: none. Note for review: the two hook providers named in `## Context`
(`reactions_combat.py`, `reactions_invasion.py`) were touched as immediate neighbours because
the window providers and Blitz/Bunker/Disable card conditions/effects live there; no frontend or
engine legal files were changed.

### Attempt 2 (reviewer CHANGES_REQUESTED rework)

1. **Blocker fixed — Blitz in an empty Invasion step opens the invasion.** `_reopen_bombardment`
   (`src/core/hooks/reactions_invasion.py`) now handles `state.invasion is None` in an unresolved
   `INVASION` step: it calls the existing `invasion.begin_invasion(state, grid_from_state(...),
   registry)` and adopts the result when the effect created Bombardment work, so the phase is
   `BOMBARDMENT` and `invasion.bombard_groups` / `invasion.bombard` work; the fresh invasion's
   `INVASION/START` window (`_start_open`) stays live for Bunker. With no work created (e.g.
   Disable with no bombarders), `state.invasion` stays `None`. Docs `R19`/`R40`/`R54` state this.
   New tests: `test_blitz_opens_the_invasion_from_the_empty_step` (mirrors
   `tests/test_reactions_invasion.py:173-192`, checks Bombardment 6 from the card text, roll, and
   Bunker playable afterwards) and `test_bunker_offered_at_start_of_empty_invasion_step`.
2. **Should-fix decided from sources — bluff still pauses the empty step when a holder cannot
   play.** Source: `docs/rules/R54.md` 54.13 ("the bluff keeps an early close from revealing who
   held a playable card"), 54.10 opening/changing-holdings rule (43.4), and user decision
   2026-12-12 / T-0510 (fewer than two human seats have no bluff delay). `would_pause_stay`
   mirrors `sync`: with two or more human seats + quick windows + a bluff range, an all-auto-passed
   window stays until its private close moment even if the held card is unplayable now; with one
   human seat (no bluff) it quick-settles at once and the empty step is skipped silently (same
   as before). This is now written in `R54` (54.10 empty-step bullet) and `R19`. New tests:
   `test_unplayable_holder_keeps_empty_step_pause_under_bluff` (Emergency Repairs held, no
   damaged Sustain ship -> step kept, card unplayable, `closes_after` private bluff moment) and
   `test_unplayable_holder_skips_empty_step_without_bluff` (one human seat -> action ended, no
   pause).
3. **Nit fixed:** `test_empty_tactical_steps_skipped_silently_without_a_holder` now asserts the
   exact expected step (`tactical_step is None`).
4. **Nit fixed:** `R19`/`R40`/`R54` explicitly cite the existing code registration for Blitz and
   Bunker `INVASION/START` timing (`declare_reaction("blitz", points=_START, ...)` /
   `declare_reaction("bunker", points=_START, ...)` with `_START = ((GameEvent.INVASION,
   Moment.START),)` in `core/hooks/reactions_invasion.py`, tests `tests/test_reactions_invasion.py`)
   and note that tirules has no timing line for those two.

QA (all run in this attempt, after the final edits):

- `uv run pytest -q tests/rulings_general/test_rulings_ac_combat_move.py tests/test_move_batch.py
  tests/test_reaction_pause.py tests/test_tactical.py tests/test_space_cannon.py tests/test_invasion.py
  tests/test_ruling_coverage.py` -> 238 passed.
- `uv run pytest -q tests/test_reactions_invasion.py tests/test_reactions_combat.py` -> 89 passed
  (also reran the new test after restoring the anti-vacuity edit; targeted new tests 10 passed).
- `uv run pytest -q tests/engine/test_actions_parity.py` -> 12 passed.
- `uv run ruff check` on all touched core/hook/test files -> clean.
- `uv run mypy` on all touched core/hook/test files -> clean.

### Anti-vacuity (Attempt 2, blocker 1)

Temporarily made `_reopen_bombardment`'s new `state.invasion is None` branch return immediately
(edit tool only), then ran `tests/rulings_general/test_rulings_ac_combat_move.py -k
"blitz_opens"`:

- `test_blitz_opens_the_invasion_from_the_empty_step` failed:
  `tests/rulings_general/test_rulings_ac_combat_move.py:855: AssertionError: assert None is not None`.

Restored the branch and reran the targeted new tests (10 passed), then the full suites above green.
(The earlier Attempt 1 anti-vacuity note for the empty-step `would_pause_stay` stops still
applies; the new unplayable-holder tests depend on those same stops.)

Orchestrator: reviewer (Muse Ember) APPROVE on attempt 2 (attempt 1 blocker: Blitz in an empty Invasion step created no invasion and killed the Bunker window). Reviewer re-ran 366 + 12 parity tests, probes for Blitz/Bunker/Disable, save/load round-trip mid-pause, bots-only no stall; ruff + mypy clean. NIT: R40/R54 list Disable next to Blitz as creating bombardment work - only Blitz does. Backend restart needed.
