---
id: T-0811
title: Proxima Targeting VI stops writing the Harrow round-end bombardment marker
status: done
owner: builder
scope: backend
created: 2026-12-20
---

## Goal

Proxima Targeting VI (Bastion, Thunder's Edge) keeps working exactly as today, but no longer writes the L1Z1X Harrow
marker `round_end_bombardment`, so a later change to the Harrow / "Make an Example of Their World" scoring cannot
accidentally start crediting Proxima's round-start roll.

## Context

- Rulings check 2026-12-20 (director, `rulings` agent): card text `assets/data/technologies/te_techs.json:3-14`;
  rulings `docs/rules_tirules/F_bastion.md:27-30` are implemented and tested (`tests/factions/test_bastion.py:358,372,
  382,451`). Proxima's roll IS a BOMBARDMENT roll (`R62.md:434`) - that stays.
- The problem: `src/core/battle.py:306-331` `add_round_start_hits(..., bombardment: bool)` appends `against` to
  `combat.round_end_bombardment` when `bombardment=True` (`:330-331`). Only callers with `True`:
  `src/core/hooks/factions/bastion.py:469,474`. That field is the Harrow marker (`src/core/game_state.py:1164-1166`),
  read only by `src/core/objective_events.py:621-626` (gated on `combat.round_end_assign`, credits `mew`). For Proxima
  it is dead: written at round START, wiped at `battle.py:2834` / `:3215` before any round end.
- `objective_events.py:621-626` is correct and stays (Harrow exception `C_objectives.md:250-251`; `mew` = "during the
  bombardment step", `secret_objectives.json:96`). Proxima does not score `mew` - current behaviour, unchanged.
- `_open_round_start_assign` (`battle.py:3194-3223`) clears `round_end_bombardment` on its empty-queue path
  (`:3213-3218`); after this ticket that clear is not needed for Proxima - drop it only if nothing else writes the
  field at round start (grep).
- Line numbers from 2026-12-20; T-0800 / T-0801 land first in `battle.py` - re-locate by name.

## Steps

1. `src/core/battle.py` - remove the `bombardment` parameter of `add_round_start_hits` and its `round_end_bombardment`
   write; drop the now-useless clear in `_open_round_start_assign` per the grep above.
2. `src/core/hooks/factions/bastion.py` - drop `bombardment=True` at the two calls.
3. `tests/factions/test_bastion.py` - one test: after a Proxima round-start roll, `combat.round_end_bombardment` stays
   empty and the round-start hits are still assigned as today.

## Done when

- `uv run python -m tests.rulings bastion` unchanged (all F_bastion rulings still green).
- New test passes; `### Anti-vacuity`: re-add the write -> the new test fails.

## QA

```bash
uv run pytest -q tests/factions/test_bastion.py tests/factions/test_flows_bastion.py tests/test_battle.py
uv run python -m tests.rulings bastion
uv run ruff check src/core/battle.py src/core/hooks/factions/bastion.py tests/factions/test_bastion.py
uv run mypy src/core/battle.py src/core/hooks/factions/bastion.py tests/factions/test_bastion.py
```

## Result

### Changed files
- `src/core/battle.py` — dropped `bombardment` parameter and `round_end_bombardment` write from
  `add_round_start_hits`; dropped the now-dead clear in `_open_round_start_assign`'s empty-queue path
  (grep confirmed no other round-start writer; `add_round_end_hits` for Harrow untouched).
- `src/core/hooks/factions/bastion.py` — dropped `bombardment=True` at the two `add_round_start_hits` calls.
- `tests/factions/test_bastion.py` — updated existing `test_proxima_hits_are_assigned_before_the_roll` call
  (removed `bombardment=True`); added `test_proxima_round_start_hits_do_not_mark_round_end_bombardment`
  (Proxima round-start roll: hits assigned as before, `round_end_bombardment` stays empty through ASSIGN).

### Anti-vacuity
- Temporarily re-added the `bombardment` parameter/write in `add_round_start_hits` and `bombardment=True`
  at the two `bastion.py` calls; ran the new test:
  `tests/factions/test_bastion.py:453: AssertionError: assert ['p2'] == []` (failed).
- Restored the change; new test green in the full run below.

### QA
- `uv run pytest -q tests/factions/test_bastion.py tests/factions/test_flows_bastion.py tests/test_battle.py` — 79 passed.
- `uv run pytest -q -n auto -k "bastion or proxima or bombard or harrow" tests --ignore=tests/engine` — 175 passed.
- `uv run python -m tests.rulings bastion` — ran clean (all F_bastion rulings green).
- `uv run ruff check src/core/battle.py src/core/hooks/factions/bastion.py tests/factions/test_bastion.py` — no issues.
- `uv run mypy src/core/battle.py src/core/hooks/factions/bastion.py tests/factions/test_bastion.py` — no issues.

### Skipped / open
- None. `tests/engine` skipped per instructions.

### Attempt 2
- Test now uses `state.rng_seed = 5` (both Proxima rolls hit once) and asserts
  `combat.start_hits.get("p1", 0) == 1` alongside `p2 == 1` and `round_end_bombardment == []`.
- Anti-vacuity, own-forces call only: temporarily re-added the `bombardment` param/write in
  `add_round_start_hits` and `bombardment=True` only at the own-forces call in `bastion.py` → new
  test failed: `tests/factions/test_bastion.py:454: AssertionError: assert ['p1'] == []`; restored.
- Anti-vacuity, enemy call only: temporarily re-added the same and `bombardment=True` only at the
  enemy call → new test failed: `tests/factions/test_bastion.py:454: AssertionError: assert ['p2'] == []`;
  restored.
- Restored change green; `battle.py:2865` left for T-0812.
- QA re-run: `uv run pytest -q tests/factions/test_bastion.py tests/factions/test_flows_bastion.py
  tests/test_battle.py` — 79 passed; `uv run pytest -q -n auto -k "bastion or proxima or bombard or harrow"
  tests --ignore=tests/engine` — 175 passed; `uv run python -m tests.rulings bastion` — clean;
  `uv run ruff check ...` — no issues; `uv run mypy ...` — no issues.

## Out of scope

- Whether Proxima's roll may score "Make an Example of Their World" (no source; stays "no", literal card text).
- The opener refactor (T-0812); `objective_events.py`.
