---
id: T-0800
title: Directed hits count a Sustain Damage use as the hits it cancels - no dead COMBAT_ASSIGN_HITS window
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

When an effect directs hits at certain ships (L1Z1X flagship, Devotion, Dimensional Splicer, PAX Magen) and
the defender has Non-Euclidean Shielding (one Sustain Damage cancels 2 hits) or sustains another ship, the
loss plan the engine itself proposes is accepted - the combat never stalls in the hit-assignment window and no
extra ship is lost. Also: the step-by-step Sustain Damage button waits for a pending Courageous to the End
pick like the full assignment does, and rolling a Jol-Nar flagship 9-10 does not change the input state.

## Context

- Source: director audit 2026-12-19 wave 1 (`ponytail-audit` of `src/core/battle.py`), findings 1, 3, 5;
  re-read by the director in the code. Gate row D historically stalled in `COMBAT_ASSIGN_HITS`.
- Rules: `docs/rules/R62.md:133-137` and `docs/rules_tirules/F_yin.md` Devotion (only the targeted ship's
  own sustain is barred); Non-Euclidean Shielding = `sustain_cancels` 2 (`docs/rules/R62.md`, grep
  `sustain_cancels`). No new rule.
- Finding 1 - `_check_hit_targets` counts sustain USES, the rest of the module counts HITS:
  - `src/core/battle.py:491` `shielded = sum(_n(sustain, bt) ...)` (uses);
  - `:515-528` plain targets: `hurt=True` -> `landed = destroy_damaged - sustain`; `hurt=False` ->
    `sustain + destroy`; `hurt=None` -> `sustain + destroy + destroy_damaged`; `able` for undamaged ships
    ignores `cancels`;
  - the per-type block `:543-625` repeats the same counting;
  - versus `plan_losses` (`:2116, 2120-2125`, `destroyed = total - sustains_total * cancels`) and
    `battle_units.absorbable_hits` (`src/core/battle_units.py:672-682`, `cancels * u.sustainable`).
  - Concrete stall: Letnev + NES, one undamaged dreadnought, L1Z1X flagship directs 2 hits (setup of
    `tests/factions/test_l1z1x.py:487-515`): the only legal plan (`sustain={"dreadnought": 1}`) is rejected
    "Assign 2 hit(s)"; the bot planner (`src/engine/legal_tactical.py` `_loss_plan`) offers only that plan.
  - Wrong loss: Devotion on a damaged dreadnought + another undamaged dreadnought sustaining -> rejected,
    fallback destroys both.
- Finding 3 - `src/core/battle.py:1646` `natural_extra_hits(state, ...)` uses the INPUT state;
  `natural_extra_hits` (`:768-793`) writes an ability note (`ability_notes.note_point`) -> the caller's state
  mutates. Use the working clone.
- Finding 5 - `sustain_one` (`:2649-2651`) lacks `_require_ships_picked(state)` that `assign_combat_hits`
  has (`:2310`; guard `:666-669`).
- Not in scope: the four near-copy assign-window openers (`:628-652, 1919-1949, 2943-2969, 3194-3223`) -
  deferred until after the night run (risky refactor in the stall area).

## Steps

1. Tests first (TDD), in `tests/factions/test_l1z1x.py` (NES stall case), `tests/factions/test_yin.py`
   (Devotion on a damaged ship + another ship sustaining), `tests/test_battle.py` (`sustain_one` refuses while
   a Courageous pick is pending; `roll_round` leaves the input state's `ability_notes` /
   `ability_note_seq` unchanged with a Jol-Nar flagship rolling 9-10 - see `tests/factions/test_jolnar.py:134`
   for the setup). Each must fail on the current code.
2. `src/core/battle.py` - `_check_hit_targets`: count hits, not uses - `sustain * cancels` wherever a sustain
   lands a hit, `hurt=True` counts `destroy_damaged` only, `able` for sustainable undamaged ships includes
   `cancels`, `shielded` multiplies by `cancels`; same in the per-type block. Read `cancels` from the same
   source `plan_losses` uses (do not add a second one).
3. `src/core/battle.py` - `natural_extra_hits` on the working state; `_require_ships_picked` in `sustain_one`.

## Done when

- All Step 1 tests fail with Steps 2-3 reverted and pass with them (anti-vacuity in `## Result`).
- Battle, faction combat and legal-action tests stay green.

## QA

```bash
uv run pytest -q tests/test_battle.py tests/factions/test_l1z1x.py tests/factions/test_yin.py tests/factions/test_jolnar.py tests/factions/test_letnev.py
uv run pytest -q -n auto -k "battle or combat or sustain or hit" tests --ignore=tests/engine
uv run ruff check src/core/battle.py
uv run mypy src/core/battle.py
```

## Out of scope

- Raid Formation (T-0801), stalemate (T-0802), the assign-window opener refactor, frontend.
