---
id: T-0651
title: PAX 1.1 action cards Hack Election (move one voter's votes) and Overrule (strategy card of the player you took a planet from)
status: done
owner: builder
scope: mixed
created: 2026-12-16
---

## Goal

In a PAX game Hack Election is played after another player casts votes and moves all of that player's votes on
this agenda to another outcome you choose. Overrule is played after you gain control of a planet that another
player controlled: you perform the secondary of one of that player's strategy cards without a command token, or
its primary if the planet is in that player's home system. Both pop up automatically in the reaction banner when
legal and are dragged from the hand.

## Context

- Rules: `docs/rules/R53.md:290-291` and `docs/rules_pax/C_action_cards.md` after T-0648 (P1, P2, U2).
- New texts (`assets/data/action_cards/black_spectrum.json`):
  - `bsp_hack_election` window "After another player casts votes", text "All votes that player has cast on this agenda are cast for another outcome of your choice instead."
  - `bsp_overrule` window "After you gain control of a planet that was controlled by another player", text "Choose 1 of that player's strategy cards, even if it is exhausted. Perform its secondary ability without spending a command token, or its primary ability if that planet is in that player's home system."
- Hack Election today: `src/core/hooks/reactions_agenda.py:1264-1332` (swap between 2 players, window
  `AGENDA_OUTCOME_RESOLVED`), helper `src/core/agenda_phase.py:2032` (`swap_votes`). The new window is the
  per-voter "votes cast" point already paused for Political Secret / Hacan commander (`AGENDA_VOTES_CAST/WHEN`,
  `docs/rules/R54.md:47`, gate `agenda_phase.cast_vote` / `abstain`); use the AFTER side of that point (add it to
  the pause if missing, `src/core/reaction_pause.py`).
- Overrule today: `src/core/hooks/action_cards_board.py:480-526` (`_OVERRULE_PAX_VP_MARGIN` 487 - delete),
  inputs `src/core/hooks/action_card_inputs_board.py:235-249`, primary via `src/core/strategic_action.py:735`;
  secondary without a token: reuse the path Archon's Gift uses (`src/core/hooks/factions/xxcha.py:935-951`,
  `src/core/rules_hooks.py:335-341`). Planet control change event: `GameEvent.PLANET_CONTROL_GAINED` fired by the
  central point `src/core/control.py:85-172` (the event carries the previous owner via the paired
  `PLANET_CONTROL_LOST`); AFTER handling in `src/core/triggers.py:874`.
- Playability: `src/core/action_cards.py:105` (`playability`; only legal cards can be picked up).
- Tests now: `tests/test_pax_action_cards.py:474-505,577-631,1084-1096,1464-1490,1843-1861,2461-2595`,
  `tests/factions/test_flows_absol.py:680`, `tests/factions/test_flows_action_cards.py:1246`.
- Guards: `tests/factions/test_flow_coverage.py` (API scenario per card), `tests/test_activity.py`,
  `tests/test_action_card_windows.py`, `tests/test_ruling_coverage.py`, `tests/test_actor_guard.py`.
- Depends on T-0648, T-0647 (same data file).
- T-0648 dropped `C_action_cards/hack-election/4`, `/1`, `/2` and `C_action_cards/overrule/1` in PAX 1.1; remove or rewrite their citations at `tests/test_pax_action_cards.py:1464,2461,2486,2530`.

## Steps

1. `assets/data/action_cards/black_spectrum.json` - the two windows/texts.
2. `src/core/hooks/reactions_agenda.py` - PAX Hack Election: condition = another player has just cast >=1 vote on
   the current agenda; input = outcome (any outcome other than theirs, P1); effect moves all their votes on this
   agenda to it (helper beside `swap_votes` in `src/core/agenda_phase.py`). Remove the PAX swap registration.
3. `src/core/hooks/action_cards_board.py`, `src/core/hooks/action_card_inputs_board.py` - PAX Overrule per P2:
   trigger after control of a planet passes from another player to you; inputs = which of that player's strategy
   cards (exhausted allowed) and, if the planet is in their home system, primary, otherwise secondary without a
   command token; delete the VP-margin gate.
4. Activity: both effects described (`src/core/activity.py`, `describeActivity.tsx`, `tests/test_activity.py`).
5. Tests - rewrite the PAX Hack Election / Overrule tests to the new texts (legal / illegal / effect), API flows in
   `tests/factions/test_flows_action_cards.py`, official versions untouched (`tests/test_action_cards_board.py:506-538`).
6. `tests/rulings_status.json`; `uv run python -m src.audit.pax_coverage --write`.

## Done when

- PAX: after a player votes, the reaction banner offers Hack Election to holders; playing it moves that player's
  votes to the chosen outcome and the tally shows it.
- PAX: invading a planet of another player offers Overrule; home-system planet -> primary; other planet ->
  secondary with no token spent; with the VP lead gone the card is playable at any score.
- Official Hack Election / Overrule unchanged.
- Guards listed in Context green.

## QA

```bash
uv run pytest -q tests/test_pax_action_cards.py tests/factions/test_flows_action_cards.py tests/factions/test_flows_absol.py tests/test_action_cards_board.py tests/test_reactions_agenda.py tests/test_reaction_pause.py tests/test_action_card_windows.py tests/test_activity.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_actor_guard.py
uv run ruff check src tests
uv run mypy src/core
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- Confusing Legal Text (keeps D7).
- New UI components; reuse the reaction banner and existing pickers (players as chips, planets on the map).


## Result

status: done (T-0651). PAX 1.1 Hack Election and Overrule implemented from the quoted Beta 0.1 texts; official texts/effects untouched.

Changed files
- `assets/data/action_cards/black_spectrum.json`: new `bsp_hack_election` window/text and `bsp_overrule` window/text.
- `src/core/hooks/reactions_agenda.py`: PAX Hack Election at `AGENDA_VOTES_CAST/AFTER` (OTHER, voted window), input = outcome other than the voter's, effect moves all the voter's votes incl. additional votes and records `OUTCOME_CHANGED`; removed PAX swap registration.
- `src/core/agenda_phase.py`: new `move_votes` helper replacing `swap_votes`; `decide_tie`/`confirm_outcome` also wait for the protective pause.
- `src/core/reaction_pause.py`: added `AGENDA_VOTES_CAST/AFTER` pause point and label.
- `src/core/hooks/action_cards_board.py`: PAX Overrule reaction at `PLANET_CONTROL_GAINED/AFTER`; previous controller's strategy card (exhausted allowed), home-system primary via `begin_overrule_primary`, otherwise secondary with `begin_strategize_secondary` + `grant_no_cost`; one-play-per-gain marker effect (silent) and rule that previous controller must hold a card; deleted VP-margin gate.
- `src/core/hooks/action_card_inputs_board.py`: PAX Overrule form lists only that player's strategy cards (exhausted included).
- `src/core/activity.py`: `_pax_hack_overrule_facts` (`votes_moved`, `overrule_performed`) appended at end and wired into `_facts`.
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`: descriptions for `votes_moved` and `overrule_performed`.
- `tests/test_pax_action_cards.py`: PAX Hack/Overrule cases and tests rewritten, dropped-ruling citations (`hack-election/1,/2,/4`, `overrule/1`) removed/rewritten, bribery/hack interaction updated.
- `tests/factions/test_flows_action_cards.py`: PAX Hack Election and Overrule API flow scenarios (`pax:action_cards:*`); official Distinguished Councilor flow releases the new after-votes pause.
- `tests/factions/test_flows_absol.py`: removed the obsolete old Hack Election outcome-change API scenario (ruling dropped by T-0648).
- `tests/test_activity.py`: appended feed tests for `votes_moved` and `overrule_performed`.
- `tests/pax_rulings_status.json`: removed T-0651 TODO entries now covered by `@pax_ruling` tests.
- `tests/test_pax_literal_guard.py`: classified the two new bare `overrule` literals.
- `docs/PAX_COVERAGE.md`: regenerated with `uv run python -m src.audit.pax_coverage --write` (shared working tree also had T-0649 objective data, so the generated diff includes those rows).
- `frontend/.../describeActivity.paxActionCards.test.tsx`: appended rendering tests for both facts.

QA (real output, this session)
- `uv run pytest -q tests/test_pax_action_cards.py tests/factions/test_flows_action_cards.py tests/factions/test_flows_absol.py tests/test_action_cards_board.py tests/test_reactions_agenda.py tests/test_reaction_pause.py tests/test_action_card_windows.py tests/test_activity.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_actor_guard.py tests/test_pax_ruling_coverage.py tests/test_pax_literal_guard.py` -> **930 passed**.
- `uv run ruff check src tests` -> **All checks passed!**
- `uv run mypy src/core` -> **failed only in `src/core/objective_payment.py:179,185`** (uncommitted parallel T-0649 objective work, not touched by this ticket). Targeted `uv run mypy src/core/agenda_phase.py src/core/reaction_pause.py src/core/hooks/reactions_agenda.py src/core/hooks/action_cards_board.py src/core/hooks/action_card_inputs_board.py src/core/activity.py` -> **Success: no issues found in 6 source files**.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` -> clean.
- `cd frontend && npx vitest --run src/domains/game-shell/components/ActivityPanel` -> **40 files / 199 tests passed**.

Anti-vacuity
- Hack: temporarily disabled `agenda_phase.move_votes` in `reactions_agenda.hack_pax`; `tests/test_pax_action_cards.py -k hack_election` failed 5 tests (e.g. `test_pax_hack_election_moves_additional_votes` line 2625 `AssertionError: assert ('p2', 7) == ('p1', 7)`); restored -> 7 passed.
- Overrule no-token: temporarily disabled `strategic_action.grant_no_cost`; `-k overrule` failed 3 tests (e.g. `test_pax_overrule_secondary_without_token_and_home_primary` line 2787 `assert 'p1' in ... no_cost`, and secondary token spend error when strategic pool is empty); restored -> 7 passed.
- Activity facts: temporarily disabled `facts.extend(_pax_hack_overrule_facts(...))`; the two feed tests failed at `tests/test_activity.py:3781` and `:3801` (`assert [] == [...]`); restored -> 2 passed.

Skipped / notes
- Full `mypy src/core` could not be green because of parallel `objective_payment.py` errors (T-0649); our changed core files pass mypy.
- `tests/rulings_status.json` unchanged: official Omega Hack Election stays the active official card, guard green.
- The Overrule reaction window uses the existing `reactions_tactical.control_gained` window (planet-control trace recorded by `control.set_planet_control` during a tactical action); no out-of-scope control/triggers files were edited.
- Open questions: none blocking.

### Attempt 2 - reviewer changes (Overrule scope, audit report, activity attribution)

Option 2 (known gap) chosen for Overrule outside a tactical action. A safe central widening is not small with the
allowed scope (`src/core/control.py` only): `set_planet_control` appends to `GameState.control_changes` only when
`state.active_system is not None`, and the `reactions_tactical.control_gained` provider reads that trace without
expiring it outside a tactical action (the trace is cleared only in `tactical.activate_system` /
`end_tactical_action`). Appending non-tactical gains from `control.py` alone would leave the WHEN/AFTER windows
live until the next tactical action, letting Overrule and official Infiltrate/Reparations be played outside their
moment and making `eligible_players` / future pauses see stale windows. A safe fix needs trace-lifetime clearing
(`action_budget` / `game_state` / `step_settle`) and provider liveness (`reactions_tactical`), which is outside
this ticket's core scope and would also change official window behaviour.

Changed in Attempt 2
- `docs/rules_pax/C_action_cards.md`: Overrule known gap dated 2026-12-16: PAX 1.1 offered only after gains during
  a tactical action; non-tactical gains are a known gap.
- `tests/pax_rulings_status.json`: marked `C_action_cards/overrule/4` as `covered-by-flow` (tactical tests) with
  the known-gap reason and flow test reference.
- `docs/audit/2026-12-09/ACTION_CARD_WINDOWS.md`: regenerated with `uv run python -m src.audit.action_card_windows
  --write`; PAX `hack` row now shows `After another player casts votes` (line shifts elsewhere are generator
  refresh on the shared tree).
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`: `votes_moved` now attributes
  the move to the card player (from the entry's `action_card` fact, fallback actor), naming the voter's votes;
  both `explicitFactHeadline` and `describeFact` share `votesMovedHeadline`.
- `frontend/.../describeActivity.paxActionCards.test.tsx`: updated the test to assert headline and fact line say
  `Jace moved all 5 of Arborec's votes from For to Against` (mover != voter).

QA (Attempt 2, real output)
- `uv run pytest -q tests/test_pax_action_cards.py tests/factions/test_flows_action_cards.py tests/factions/test_flows_absol.py tests/test_action_cards_board.py tests/test_reactions_agenda.py tests/test_reaction_pause.py tests/test_action_card_windows.py tests/test_activity.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_actor_guard.py tests/test_pax_ruling_coverage.py tests/test_pax_literal_guard.py` -> **930 passed**.
- `uv run pytest -q tests/test_pax_ruling_coverage.py` -> **6 passed**.
- `uv run ruff check src tests` -> **All checks passed!**
- `uv run mypy src/core` -> **Success: no issues found in 287 source files** (parallel objective fix landed).
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` -> clean.
- `cd frontend && npx eslint src/domains/game-shell/components/ActivityPanel/describeActivity.tsx src/domains/game-shell/components/ActivityPanel/describeActivity.paxActionCards.test.tsx` -> clean.
- `cd frontend && npx vitest --run src/domains/game-shell/components/ActivityPanel` -> **40 files / 199 tests passed**.
- `tests/test_control*.py` skipped/not run: `src/core/control.py` was not touched (option 2).

Anti-vacuity (Attempt 2 nit)
- Temporarily made `votesMovedHeadline` use the voter as mover (`fact.player_id ?? ...` in `describeActivity.tsx`);
  `npx vitest --run .../describeActivity.paxActionCards.test.tsx` failed at line 74 (`getAllByText(/moved all 5 of/)`
  found none; DOM showed `Arborec moved all 5 votes from For to Against`); restored -> **4 passed**.
