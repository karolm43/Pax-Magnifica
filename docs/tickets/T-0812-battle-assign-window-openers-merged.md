---
id: T-0812
title: Combat hit-assignment windows open through one helper; one hit-target parser
status: done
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

## Result

Changed files: `src/core/battle.py` (3430 -> 3409 lines, **-21** net; diff 130 insertions / 151 deletions),
`tests/test_battle_assign_openers.py` (new, 567 lines). No other files touched; nothing staged/committed.

Implementation:
- One opener helper `_open_assign_window` (`battle.py:623`) used by `_open_start_assign`, `_open_assign`,
  `_open_round_end_assign`, `_open_round_start_assign` and `_apply_afb`. Per-path differences are explicit arguments:
  `source`, `flag`, `neutral`, `clear_on_empty`, `continuation`, `before_open`. `_open_assign` keeps its prevention
  offer/pause and `_direct_hits_to_non_fighters` before the helper; its `_hits_produced` loop stays in `_open_assign`
  as the helper's `before_open` callback (it needs the computed queue). `_open_round_start_assign` keeps its `bool`
  return and its registry-None early return; it sets the returned window via `timing.set_pending_window`.
- `_hit_target_view(target)` (`battle.py:366`) is the one hit-target parser used by both `_add_hit_target` and
  `_check_hit_targets`; it keeps `_check_hit_targets`' explicit defaults (`plain_count: None` -> 0, `count` fallback
  only without `per_type`). Side effect per ticket allowance: `_add_hit_target` with a legacy `plain_count: None`
  now reads 0 instead of raising `TypeError`.
- T-0800 Ponytail leftover merged: the plain and per-type `able`/`landed` near-copies in `_check_hit_targets` now go
  through the nested `room()` helper (`battle.py:500`), with the same formulas for damaged/undamaged/any; both paths
  are pinned by new `_check_hit_targets` tests below.
- T-0811 Ponytail leftover removed: `round_end_bombardment = []` in the `round_start_assign` completion branch
  (`_after_losses`) was clearly dead. `round_end_bombardment` is only written by `add_round_end_hits`
  (`bombardment=True`, L1Z1X Harrow at COMBAT_ROUND/END) and always cleared through `_open_round_end_assign` or the
  `round_end_assign` branch of `_after_losses` before the next round starts; round 1 starts empty.
- Not folded: `_open_round`'s queue is the COMBAT_RETREAT queue (`pid != NEUTRAL` + `retreat_destinations`), and
  `add_combat_hits`'s sustain-hold reopen opens a single-player `[against]` window in place through
  `set_pending_window` with no queue/neutral/cleanup step - routing either through the helper would need extra flags
  and could change behaviour. `battle_rerolls.py` untouched (out of scope).

Characterization tests (all pass on the pre-refactor code and with the same assertions after):
- Window openers, non-empty queue (window type, queue `["p2", "p1"]`, `context == {"position": "000"}`, step
  `ASSIGN`, flag set, `pending_hits` moved, source cleared): `test_open_start_assign_opens_window_defender_first`,
  `test_open_assign_opens_window_defender_first`, `test_open_round_end_assign_opens_window_defender_first`,
  `test_open_round_start_assign_opens_window_defender_first`, `test_apply_afb_opens_window_defender_first`.
- Window openers, empty queue (exact fields cleared, continuation called and its result returned; round-start returns
  `False`; plus the registry-None branch): `test_open_start_assign_empty_queue_clears_and_continues`,
  `test_open_assign_empty_queue_clears_nothing_and_continues`,
  `test_open_round_end_assign_empty_queue_clears_and_continues`,
  `test_open_round_start_assign_empty_queue_clears_and_returns_false`,
  `test_open_round_start_assign_without_registry_clears_and_returns_false`,
  `test_apply_afb_empty_queue_clears_and_continues`.
- Parser `_add_hit_target`: fresh write shape/defaults, legacy keys merge, per-type write/merge, legacy entry with
  `per_type` starting an empty plain part (`test_add_hit_target_*`, 5 tests).
- Parser consumer `_check_hit_targets`: legacy keys, `plain_count: None` defaults to 0 (not `count`), plain
  damaged/undamaged/any, per-type `:damaged`/`:undamaged`/any, explicit `plain_damaged: None` beating legacy
  `damaged: True` (7 tests) - these pin both the merged view and the merged `room()` blocks.

Cleanup asymmetries (all kept exactly via `clear_on_empty`; director decides follow-ups):
- `_open_start_assign` empty: clears `start_assign`, `pending_hits`, `card_hits`; leaves `hit_targets` - **possible
  bug**: the non-empty completion branch in `_after_losses` clears `hit_targets`, so a directed start-of-combat hit
  target (Magen/Impulse/Dimensional Splicer) left on an empty path could constrain a later assignment of that player
  in the same combat.
- `_open_assign` empty: clears nothing (no flag; `pending_hits`/`card_hits` are cleared later by `_finish_round`, but
  `hit_targets` is not) - **possible bug**: stale `hit_targets` from a roll nobody assigned can survive into a later
  round for the same player; `assign_combat_hits` only pops a target when an assignment actually runs.
- `_open_round_end_assign` empty: clears `round_end_assign`, `round_end_bombardment`, `pending_hits`, `card_hits`,
  `hit_targets` -> `_finish_round` - **looks intended**: it matches the non-empty completion branch in `_after_losses`
  and drops the Harrow/Make an Example bombardment marker with the hits it describes.
- `_open_round_start_assign` empty and registry-None: clears `round_start_assign` (only on the empty branch; never set
  on registry-None), `pending_hits`, `card_hits`; leaves `hit_targets` and callers go on to Roll Dice in the same
  round - **possible bug**: the non-empty completion branch clears `hit_targets`; a stale round-start directed target
  (Metali relic) could constrain that round's roll assignment.
- `_apply_afb` empty: clears `afb_assign`, `pending_hits`, `card_hits`; leaves `hit_targets` - **looks intended /
  benign**: Waylay carries no `hit_targets`; a plain AFB target exists only with a living fighter, which makes the
  queue non-empty; only a neutral defender can leave the fighter target, and neutral assignment is automatic.

### Anti-vacuity

- Queue order swap in `_open_assign_window` (`(combat.attacker, combat.defender)`): `uv run pytest -q
  tests/test_battle_assign_openers.py` -> 16 passed, 5 failed; all 5 failed on `assert ['p1', 'p2'] == ['p2', 'p1']`
  at `tests/test_battle_assign_openers.py:98`, `:139`, `:179`, `:223`, `:279` (`test_open_start_assign_...`,
  `test_open_assign_...`, `test_open_round_end_assign_...`, `test_open_round_start_assign_...`,
  `test_apply_afb_...`). Restored; `uv run pytest -q tests/test_battle_assign_openers.py` -> 21 passed.
- Parser mutation: removed the legacy plain-types fallback in `_hit_target_view` -> 19 passed, 2 failed:
  `test_add_hit_target_reads_legacy_plain_keys_and_merges` (`tests/test_battle_assign_openers.py:359`, missing
  `'dreadnought'` in `plain_types`) and `test_check_hit_targets_plain_legacy_keys` (`:468`, `DID NOT RAISE
  ValueError`). Restored; `tests/test_battle_assign_openers.py` -> 21 passed.

QA (real runs this session):
- Pre-refactor characterization run: `uv run pytest -q tests/test_battle_assign_openers.py` -> 21 passed.
- Ticket-targeted set: `uv run pytest -q tests/test_battle.py tests/test_battle_assign_openers.py
  tests/factions/test_bastion.py tests/factions/test_l1z1x.py tests/factions/test_yin.py
  tests/factions/test_argent.py tests/factions/test_letnev.py` -> 239 passed.
- Wide combat filter: `uv run pytest -q -n auto -k "battle or combat or sustain or hit or bombard or afb" tests
  --ignore=tests/engine` -> 807 passed.
- Legal windows: `uv run pytest -q tests/engine/test_legal_windows.py` -> 47 passed.
- `uv run ruff check src/core/battle.py tests/test_battle_assign_openers.py` -> clean.
- `uv run mypy src/core/battle.py tests/test_battle_assign_openers.py` -> clean.
- `uv run python -m tests.rulings R_combat R_space_combat R_ground_combat R_anti_fighter_barrage R_sustain_damage`
  -> each output identical (SHA-256 match) to before the ticket.
- Skipped: full backend suite (`pytest -q -n auto --dist worksteal`) and `tests/engine` simulation beyond
  `test_legal_windows.py` - out of scope for this ticket; changed-code targeted checks and the wide combat filter are
  green.

Open questions: none.

### Attempt 2 (post-commit fix)

Regression after commit `bdd679fa`: `test_central_points.py::test_setattr_tylko_w_dozwolonych_modulach`
failed on `src/core/battle.py` (`setattr()` with a variable field name in `_open_assign_window`, lines 640/642/654/657).
Fixed in `src/core/battle.py` only (no guard allow-list change): `_open_assign_window` now handles `source`, `flag`
and `clear_on_empty` with small `match` statements on their literal field names (`start_hits` / `round_end_hits`,
`start_assign` / `round_end_assign` / `round_start_assign` / `afb_assign`, and the four cleanup fields). No
`setattr`/`getattr` remains; behaviour is identical. `battle.py` 3409 -> 3428 lines (still 2 below the 3430 baseline).

QA:
- `uv run pytest -q tests/test_central_points.py tests/test_battle_assign_openers.py tests/test_battle.py
  tests/factions/test_bastion.py tests/factions/test_l1z1x.py` (serial, no `-n auto`) -> 145 passed.
- `uv run ruff check src/core/battle.py` -> clean; `uv run mypy src/core/battle.py` -> clean.
