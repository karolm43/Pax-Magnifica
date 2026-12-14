---
id: T-0558
title: Space Cannon hit assignment finishes correctly after a destruction pause (no assert on a missing window)
status: open
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

When a Space Cannon hit destroys a ship whose owner gets a destruction offer (e.g. a "when destroyed" ability) and
answers it, the Space Cannon step continues to the next shooter / capacity check instead of crashing on
`assert state.pending_window is not None`.

## Context

- Source: `docs/audit/2026-12-14/STALE_DUMPS.md` section R3 (dump pax/combat seed 45, round 8 ACTION, p3 Jol-Nar
  deciding whether to use an ability). Trace: `core/destruction.py:421 resume` ->
  `core/space_cannon.py:1222 _assign_continuation` -> `:1277 _finish_assign` -> `assert state.pending_window is not None`.
- `src/core/space_cannon.py:1195-1208` pauses with `destruction.destroy(..., resume=data)`; `:1214-1281` the
  continuation and `_finish_assign`, which writes the log into `state.pending_window.context` and calls
  `_advance(state)`.
- `src/core/destruction.py:387-422` `resume` runs the continuation after the offer is answered.
- Root cause is not known yet: something between the pause and the resume closes or replaces the Space Cannon
  window (another offer resolution, a capacity window, a reaction pause, `timing.set_pending_window`). Find it from
  the replay before changing anything. Do NOT just replace the `assert` with `return state` - that would silently
  drop the rest of the Space Cannon step (other shooters, capacity).

## Steps

1. Replay the dump with a breakpoint / temporary print at `space_cannon.py:1195` and `:1277`: record which window
   was pending at the pause, what replaced or cleared it, and by which call. Write the finding in `## Result`.
2. Fix at the cause in `src/core/space_cannon.py` (and, only if the cause is there, `src/core/destruction.py`): the
   Space Cannon window must survive the destruction pause, or the continuation must reopen/locate the correct
   window and continue the same step. Keep `_finish_assign` failing loudly on a genuinely impossible state.
3. `tests/test_space_cannon.py` (next to its existing destruction-offer cases - `grep -rn "destruction" tests/test_space_cannon.py`):
   reproduce the minimal sequence from step 1 (Space Cannon hit -> destruction offer -> answer) and assert the step
   finishes with the next shooter / capacity, log entry carrying `destroyed` / `sustained`.
4. Replay the dump; it must get past round 8.

## Done when

- The minimal scenario test is red on HEAD (AssertionError) and green after; replay passes the old crash.
- `## Result` names the root cause in one or two sentences.

## QA

```bash
uv run pytest -q tests/test_space_cannon.py tests/test_battle.py
uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_combat_seed45.json
uv run ruff check src/core/space_cannon.py src/core/destruction.py
uv run mypy src/core/space_cannon.py src/core/destruction.py
```

## Out of scope

- Space Cannon rules (R77) and Jol-Nar abilities themselves; R1 (T-0556), R2 (T-0557).
