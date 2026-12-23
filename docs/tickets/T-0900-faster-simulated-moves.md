---
id: T-0900
title: Make a simulated move at least three times faster with the same result
status: open
owner: builder
scope: backend
created: 2026-12-23
---

## Goal

The bot looks at three or more times as many moves in the same thinking time, and nothing about the rules or its choices changes. Today it manages
only a few of about 20 possible actions in 2 seconds. People's moves on the server get faster too.

## Context

- Source: `docs/audit/2026-12-23/BOT_PLAN_REVIEW.md` finding 5; phase 1 of `docs/plans/bot-architecture.md`, moved before `planner` with the user's yes on 2026-12-23.
- Measured by the director (throwaway script, 12 activations per position, `_lookahead` of `greedy`, CPU time; values of all simulations identical):

| Position of `src.arena.bench` | Today | `covered_components` kept | and the hook memo around two reads |
|---|---|---|---|
| 3 players, round 1 | 0.55 s | 0.30 s | 0.13 s |
| 3 players, round 3 | 0.57 s | 0.28 s | 0.14 s |
| 6 players, round 2 | 0.90 s | 0.28 s | 0.21 s |

- Applying moves is 82 % of a simulation, listing moves 16 %, evaluation 0.9 %, projection 0.3 %. Do not spend time on the last two.
- **1.** `rules_hooks.covered_components` (`src/core/rules_hooks.py:1405`) builds the same set again on every call; `faction_components.form`
  (`src/core/faction_components.py:517`) calls it for every component of every player. The set depends on the registered hooks (complete after
  `_ensure_loaded`, but tests register more), on the registry (`variant_replaced`, `variant_entries`, version in play) and on the exclusion list, which is already kept
  by `load_exclusions`. The key must be the registry object itself with a strong reference, never a bare `id()`, and a later registration must empty it.
- **2.** `reaction_pause.eligible_players` (`src/core/reaction_pause.py:524`) and `movement._auto_route` (`src/core/movement.py:645`) ask the hooks of one state again and again.
  `rules_hooks.memoize_hooks` (`:1859`) exists for this and is safe only for a state nobody changes inside the scope; the comment above `_HookMemo` says why.
  Prove for both calls that nothing under them changes the state. What a nested scope does to an outer one (`legal.py:91`, `web_data.py:386`) must be clear and tested.
- `_hooks_at_uncached` walks the whole hook registry for every question. An index by point is the next candidate if the target is not met.
- `docs/bot/ARENA.md` section 5 says about 20 ms per move: `src.arena.bench` times only the default candidate, usually a cheap one.
- T-0886 and T-0887 change `reaction_pause.py`; this ticket starts after their commit. T-0892 changes `movement.py` later.

## Steps

1. `src/arena/bench.py`: one more column, the time of a whole `greedy` simulation (mean of several activations), so that the number the bot feels is in the report. Record
   the numbers before any other change.
2. `src/core/rules_hooks.py`: `covered_components` is computed once per registry and hook set.
3. `src/core/reaction_pause.py`, `src/core/movement.py`: the read-only questions run inside a hook memo scope.
4. Only if the target is missed: profile again, take the next largest item in `src/core/rules_hooks.py` or `src/core/tactical.py`, and write the profile into `## Result`.
5. `+tests/engine/test_simulation_speed_parity.py`: on several positions (action phase, open fight, invasion, a reaction window, official and PAX) the state after
   each legal move is the same with and without the new caches. No test measures seconds.
6. `tests/test_rules_hooks.py`: a hook registered later, another registry and another content set get their own answer; a changed state is never
   answered from an old entry.
7. `docs/bot/ARENA.md` section 5: the new numbers and what they mean for 2 s and 10 s.

## Done when

- One simulation is at least 3 times faster than before on the 3-player positions and at least 2.5 times on the 6-player one, same machine, same load, run in turns (old, new, old, new).
- With the same seed and iteration limit `greedy` returns the same order as before on every position of `tests/engine/test_greedy_positions.py`.
- No cache lives longer than its registry or survives a new hook registration; no cached value can be changed by a caller.
- `## Result` has the table before and after and `### Anti-vacuity` for the parity test (a deliberately stale entry makes it red).

## QA

```bash
uv run pytest -q -n auto tests/test_rules_hooks.py tests/test_rules_hooks_points.py tests/test_faction_components.py tests/test_reaction_pause.py tests/test_movement.py tests/test_movement_route.py tests/engine/test_legal_cache.py tests/engine/test_simulate.py tests/engine/test_actions_parity.py tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/engine/test_simulation_speed_parity.py
uv run ruff check src/core/rules_hooks.py src/core/reaction_pause.py src/core/movement.py src/arena/bench.py tests/engine/test_simulation_speed_parity.py tests/test_rules_hooks.py
uv run mypy src/core/rules_hooks.py src/core/reaction_pause.py src/core/movement.py src/arena/bench.py tests/engine/test_simulation_speed_parity.py
uv run python -m src.arena.bench
```

The benchmark runs with no other heavy run beside it. The full suite is the batch run of the step.

## Out of scope

- A second, simplified copy of the rules (`engine/fast`), new dependencies, several cores for one decision.
- The evaluation and the choice of the bot (T-0899, T-0897); thinking time in `engine_config.json`.
- Whole bot games.
