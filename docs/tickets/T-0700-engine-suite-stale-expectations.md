---
id: T-0700
title: Engine suite - stale test expectations after automatic phase advance / quick reaction windows, two fragile bot tests
status: open
owner: builder
scope: backend
created: 2026-12-17
---

## Goal

`uv run pytest -n auto tests/engine` stops failing on tests that check behaviour the game no longer has (a bot
pressing "next phase", a bots-only reaction pause that has to expire) or that depend on a random policy happening
to pick a move. Real failures then stand out before the T-0257 night run.

## Context

- Backlog 2026-12-17 engine suite items 2-4 (explore findings, all test-side; no rule changes).
- **Item 2 - passive games** (`tests/engine/test_passive_games.py:75`, scenarios `bots_6p`, `bots_6p_agenda`,
  `humans_4p_agenda`): expected kinds at `:18-30` (`_CORE_ROUND`) still include `phase_next` and
  `reaction_pause_release`.
  - `phase_next`: `src/engine/legal.py:596-598` deliberately never emits it since T-0276 (phase advances itself).
    `PhaseNext` still exists in `src/engine/actions.py:131-133` and `src/api/bot_http.py:70`; `/phase/next` stays a
    manual route.
  - `reaction_pause_release`: bots-only games auto-pass bot seats (`src/core/reaction_window.py:209-225`), no
    bluffing under 2 humans (`:267-281`), `quick_settle` (`:318-334`) closes the pause at once
    (`src/core/reaction_pause.py:620-627`), so nothing expires. It is still exercised in `humans_4p_agenda`.
  - Fix: drop `phase_next` from the scenario expectation and expect `reaction_pause_release` only in the
    human-seat scenario. Follow-on guard `tests/engine/test_actions_parity.py:105-109` (every `ACTION_KINDS` in
    `SCENARIO_KINDS | TARGETED_KINDS | NOT_YET_COVERED`): put `phase_next` in `NOT_YET_COVERED` with the reason
    "T-0276: phase advances by itself; bots never press it" (keep the action and route - the user's manual button
    uses it).
- **Item 3 - `test_greedy_takes_a_free_planet_next_to_home`** (`tests/engine/test_greedy.py:172`): fixture
  `_action_fixture` (`:42-101`) prepares only system 318 but p1 can also activate 201, 301, 302; greedy takes 201,
  later ends its turn, and at iteration 10 p2 is active so `legal_actions` for p1 is `[]` (`src/engine/legal.py:604-605`).
  Fix the fixture so 318 is the only neighbour with a free planet worth taking, and stop the loop (`:166-173`) once
  p1 is no longer active; assert the planet at 318 was taken.
- **Item 4 - `test_legal_choices` warfare seed 11** (`tests/engine/test_legal_choices.py:1448-1480`): records only
  actions the random policy *chose*; seed 11 never chooses a move. Record the kinds *offered* while
  `pending_strategy.step == "tactical_action"` and a system holds movable ships, and assert `tactical_move` was
  offered; keep `assert rejected == []`.
- Item 5 (`/relic/use`) is T-0701; item 1 (fuzz `setup`) is T-0699.

## Steps

1. `tests/engine/test_passive_games.py` - scenario expectations as above.
2. `tests/engine/test_actions_parity.py` - `phase_next` in `NOT_YET_COVERED` with the reason.
3. `tests/engine/test_greedy.py` - fixture and loop guard.
4. `tests/engine/test_legal_choices.py` - offered-kinds assertion for the warfare case.

## Done when

- The four files' tests pass; no assertion removed without the replacement named above.
- `uv run pytest -q -n auto tests/engine` shows only the T-0699 / T-0701 failures (or none if those landed first);
  list the remaining failures in `## Result`.

## QA

```bash
uv run pytest -q tests/engine/test_passive_games.py tests/engine/test_actions_parity.py tests/engine/test_greedy.py tests/engine/test_legal_choices.py
uv run pytest -q -n auto tests/engine
uv run ruff check tests/engine
uv run mypy tests/engine
```

## Out of scope

- `src/**` (no engine or core change; if a test exposes a real engine bug, stop and report it); retiring
  `PhaseNext`; `tests/engine/test_route_coverage.py` (T-0701).
