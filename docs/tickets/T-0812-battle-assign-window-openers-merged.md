---
id: T-0812
title: Combat hit-assignment windows open through one helper; one hit-target parser
status: open
owner: builder
scope: backend
created: 2026-12-20
---

## Goal

Every combat step that hands hits to players (start of combat, after a round roll, round start, round end, AFB) opens
the "assign hits" window the same way, through one function, and the legacy hit-target record is read by one parser.
Nothing changes for the player; the next stall fix lands in one place instead of four. User decision 2026-12-20
(Polish): do it BEFORE the night bot run, so the night run exercises the merged code.

## Context

- Hot-spot audit wave 1, deferred item (`docs/plans/hotspot-audit.md`, QUEUE Block 95 notes). Stall area of gate row D:
  behaviour must not change.
- Openers in `src/core/battle.py` (lines from 2026-12-20; T-0800, T-0801, T-0811 land first - re-locate by name):
  - `_open_start_assign` `:628-652` - start-of-combat hits (RULES 62.8); `pending_hits = start_hits`, sets
    `start_assign`, neutral auto-assign `:636-638`; empty queue clears `start_assign`, `pending_hits`, `card_hits`
    (NOT `hit_targets`) and returns `_after_start`.
  - `_open_assign` `:1919-1949` - post-roll hits; extra steps: ground-force prevention offer + TRIGGERS pause
    `_RESUME_ASSIGN_X89` (`:1927-1932`), `_direct_hits_to_non_fighters` (`:1933`), `_hits_produced` per queued pid
    (`:1939-1940`); no neutral loop (done in `roll_round:1714-1716`); empty queue -> `_after_losses`, no cleanup.
  - `_open_round_end_assign` `:2943-2969` - round-end hits (RULES 62.10); sets `round_end_assign`; neutral auto-assign;
    empty queue clears `round_end_assign`, `round_end_bombardment`, `pending_hits`, `card_hits`, `hit_targets` ->
    `_finish_round`.
  - `_open_round_start_assign` `:3194-3223` - round-start hits (RULES 62.27, Proxima); takes `(state, grid)` only, uses
    `rules_hooks.bound_registry()`; returns `bool` and wraps `timing.set_pending_window(...)`.
  - Same queue comprehension also in `_apply_afb` `:1538-1564` and `_open_round` `:3167-3178`; reopen in
    `add_combat_hits` `:2793-2798`. Similar but different: `src/core/battle_rerolls.py:82-126` (reuses the open window) -
    leave it, it does not open a window.
  - Shared pieces already exist: `required_hits` (`src/core/battle_units.py:646`), `timing.open_window`,
    `_auto_assign_neutral` (`battle.py:2037`), `_hits_produced` (`battle.py:2763`).
- Parser duplicate: `_add_hit_target` `:369-429` (normalizes legacy keys at `:382-396`, writes back old + new keys
  `:412-428`) vs `_check_hit_targets` `:470-625` (same normalization at `:493-507`, read-only, plus Duranium repair
  `:509-513`). Semantics match except `plain_count: None` / missing - the merged parser must keep `_check_hit_targets`'
  explicit defaults.
- Tests today: `_open_assign` 16 tests in 7 files (e.g. `tests/test_pax_tech_generic_b.py:1256-1324`,
  `tests/test_relics.py:2084-2202`, `tests/engine/test_legal_windows.py:1252`); `_check_hit_targets`
  `tests/factions/test_l1z1x.py:519-520`. **`_open_start_assign`, `_open_round_end_assign`, `_open_round_start_assign`,
  `_add_hit_target` have no direct test** - only indirect coverage.
- The cleanup asymmetries above (which flags / `hit_targets` each empty path clears) may be deliberate or a latent bug.
  Do NOT change them in this ticket: keep each path's exact cleanup via a parameter, and list every asymmetry in
  `## Result` with one line "looks intended because ..." or "possible bug: ..." - the director decides follow-ups.

## Steps

1. Characterization tests first (`tests/test_battle.py`, or a `+tests/test_battle_assign_openers.py` if it grows past
   ~150 lines): for each of the 5 window openers (4 + AFB) one case with a non-empty queue (window type, queue order
   defender-then-attacker, `context.position`, flag set, `pending_hits` moved, source cleared) and one with an empty
   queue (exact fields cleared, the continuation called). Plus the parser: legacy keys, `per_type`, `plain_count: None`.
   They must pass on the current code before step 2.
2. `src/core/battle.py` - one opener helper used by the 4 openers and `_apply_afb` (and the queue comprehension of
   `_open_round` / `add_combat_hits` if it fits without a flag soup; if it does not, say so in `## Result`). Per-path
   differences are explicit arguments (source field, flag name, neutral auto-assign yes/no, cleanup set, continuation).
   `_open_assign`'s extra steps (prevention offer + pause, directed hits, `_hits_produced`) stay in `_open_assign` before
   it calls the helper. `_open_round_start_assign` keeps its `bool` return and its callers.
3. `src/core/battle.py` - one `_hit_target_view(target)` (name free) used by both `_add_hit_target` and
   `_check_hit_targets`.
4. Run the wide combat set below; no test edits allowed except new ones from step 1.

## Done when

- Characterization tests green before AND after step 2-3 (same assertions, unchanged).
- The 4 openers + AFB call one helper; one parser; net `battle.py` lines go down.
- `## Result` lists the cleanup asymmetries with a verdict each.
- `### Anti-vacuity`: in the helper, swap the queue order (attacker first) -> characterization tests fail; restore.
- `uv run python -m tests.rulings R_combat`, `R_space_combat`, `R_ground_combat`, `R_anti_fighter_barrage`,
  `R_sustain_damage` unchanged versus before the ticket.

## QA

```bash
uv run pytest -q -n auto tests/test_battle.py tests/factions tests/rulings_general tests/test_pax_tech_generic_b.py tests/test_pax_unit_upgrades.py tests/test_pax_mechs_breakthroughs.py tests/test_relics.py
uv run pytest -q tests/engine/test_legal_windows.py
uv run ruff check src/core/battle.py tests/test_battle.py
uv run mypy src/core/battle.py tests/test_battle.py
```

## Out of scope

- Fixing any cleanup asymmetry (report only); `battle_rerolls.py`; space cannon / invasion bombard windows; T-0800,
  T-0801, T-0811 logic.
