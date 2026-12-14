---
id: T-0506
title: Raid Formation counts the final AFB dice, after a Scramble Frequency reroll
status: done
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

When Argent's Anti-Fighter Barrage produces more hits than the opponent has fighters, Raid Formation damages that many
of the opponent's SUSTAIN DAMAGE ships. Today the excess is settled at the moment of the roll, before the opponent can
play Scramble Frequency to reroll the AFB dice, so a reroll never changes how many ships get damaged. Our rules summary
already says the opposite: "resolved after AFB rolls and rerolls (final dice count - F_argent 2.1)". After this ticket
a reroll changes the Raid Formation count, and ships are damaged only once the AFB dice are final (user decision
2026-12-14, confirmed).

## Context

- Rule: `docs/rules/R62.md:150` (62.11 Raid Formation: "resolved in `battle._apply_afb` after AFB rolls and rerolls
  (final dice count - F_argent 2.1), BEFORE hit assignment and fighter destruction"). Ruling: `docs/rules_tirules/F_argent.md`
  (raid-formation 2.1; 4.2 Waylay does not change the excess; `:16` cancelling hits does not prevent damage).
- Code today: `src/core/battle.py:1400-1425` `_apply_afb` calls `_raid_formation` (`:1246-1290`) right after the roll;
  the Scramble window is the ASSIGN step that follows (`afb_hits_pending` `:1293+`, `reroll_afb` `:1342-1395`), so
  `reroll_afb` recomputes the hits but never the raid. Strike Wing Alpha II already settles from the FINAL dice
  (`_AFB_INFANTRY` effect, `:1408-1418`, settled in `assign_combat_hits` / `_after_losses`) - follow that pattern.
- The excess is "hits minus the opponent's fighters" counted BEFORE the AFB hits destroy fighters - snapshot the
  fighter count at roll time (store it on the `AFB_RAID` effect entry), not after assignment.
- Choice: when there are more eligible ships than the excess, the Argent player chooses (`faction_components.ability_used`,
  `src/core/hooks/factions/argent.py:156-230` `raid_formation_choice`). The choice must now be offered after the AFB dice are
  final and before the opponent's AFB hit assignment continues (i.e. when the Scramble window of that roll closes).
- Tests to read: `tests/factions/test_argent.py`, `tests/factions/test_flows_argent.py`, `tests/test_reactions_combat.py`
  (Scramble on AFB, T-0301), `tests/rulings_general/test_rulings_ac_combat_move.py`.
- Guards: `tests/test_activity.py` (the `raidDamaged` log entry and the ability note keep reaching Activity),
  `test_flow_coverage.py`, `test_ruling_coverage.py`.

## Steps

1. `src/core/battle.py` - record the raid excess input (fighters at roll time) when AFB is rolled; settle Raid Formation
   (damage or the choice offer) from the final dice at the same point where Strike Wing Alpha II infantry settle; a
   reroll before that point changes the count. No damage is applied twice and none before the dice are final.
2. `src/core/hooks/factions/argent.py` - only if the resume path of the choice needs a new resume key.
3. `tests/factions/test_argent.py` - (a) no reroll: same damaged ships as today; (b) Scramble reroll lowers the hits ->
   fewer ships damaged; (c) reroll raises the hits -> more; (d) fighters destroyed by the AFB hits do not change the
   excess (snapshot); (e) the choice offer appears only after the window closes.
4. `tests/factions/test_flows_argent.py` - one API scenario: AFB with excess, opponent plays Scramble Frequency, Raid
   Formation uses the rerolled dice.

## Done when

- A Scramble Frequency reroll changes the Raid Formation count; without a reroll behaviour is unchanged.
- The tests above pass; the new reroll tests fail with the production change reverted (Anti-vacuity).
- `tests/test_activity.py`, `test_flow_coverage.py`, `test_ruling_coverage.py` green.

## QA

```bash
uv run pytest -q tests/factions/test_argent.py tests/factions/test_flows_argent.py tests/test_reactions_combat.py tests/rulings_general/test_rulings_ac_combat_move.py tests/test_activity.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py
uv run pytest -q tests/test_battle*.py tests/factions/test_nekro.py
uv run ruff check src/core/battle.py src/core/hooks/factions/argent.py tests/factions/test_argent.py tests/factions/test_flows_argent.py
uv run mypy src/core/battle.py src/core/hooks/factions/argent.py tests/factions/test_argent.py tests/factions/test_flows_argent.py
```

## Out of scope

- Waylay, Strike Wing Alpha II, Space Cannon rerolls; frontend.
- `docs/rules/R62.md` (already correct).

## Result

- `src/core/battle.py` — Raid Formation now settles from the FINAL AFB dice, mirroring Strike
  Wing Alpha II: `_record_afb_raid` snapshots each opponent's fighter count on the `AFB_RAID`
  effect entry when the dice are produced; `_afb_raid` computes the excess (final hits minus
  the snapshot) and damages ships or offers the choice (`settled` flag, exactly once). Rolls
  with no assignment window (no queued assigner, or a neutral opponent) settle in `_apply_afb`
  as before (parked in TRIGGERS with the existing `afb_apply` resume when a choice is needed);
  rolls with a pending assignment settle at assignment start (`assign_combat_hits` /
  `sustain_one` for that roller — a needed choice pauses the assignment with the window open,
  the assigner retries after answering), with a settle-all backstop in `_after_losses` (new
  resume key `afb_raid_end` parks a choice made at the step end, e.g. after a Scramble reroll
  left nothing to assign). `raid_damage` now also writes `raidDamaged` into the existing AFB
  log entry, so deferred damage reaches the Activity feed like the immediate path did.
- `src/core/hooks/factions/argent.py` — unchanged: the choice handler needed no new resume key
  (it reads the settled entry's `count`; damage lands through `battle.raid_damage`).
- `tests/factions/test_argent.py` — updated `test_raid_formation_przed_przypisaniem_i_bez_sustain`
  and `test_raid_formation_z_waylay` for the deferred timing (same final ships, damage at
  assignment start); new: Scramble reroll lowering hits damages fewer ships, raising hits
  damages more, fighter snapshot at roll time, choice offered only after the window closes.
- `tests/factions/test_flows_argent.py` — new API scenario: AFB with excess, the opponent plays
  Scramble Frequency through `/action-card/play`, Raid Formation damages the ships the
  rerolled dice dictate (seed-searched so the reroll changes the effective excess).

### Anti-vacuity

Temporarily reverted the production timing (every roll settles immediately in `_apply_afb`,
the old behaviour) by editing only that hunk, then ran the new tests:

- `test_raid_formation_po_przerzucie_mniej_trafien_mniej_statkow` FAILED:
  `assert not {'dreadnought': 3}` at `tests/factions/test_argent.py:376`
  (ships already damaged from the first roll before the reroll).
- `test_raid_formation_wybor_dopiero_po_zamknieciu_okna` FAILED:
  `assert combat.step is CombatStep.ASSIGN` — step was `TRIGGERS` with the choice already offered.
- `test_raid_formation_po_przerzucie_wiecej_trafien_wiecej_statkow` FAILED (same run).
- `test_raid_formation_po_scramble_frequency` FAILED:
  `assert {'dreadnought': 3} == {}` on the post-Scramble "nothing damaged yet" check.

Restored the change; the same 4 tests pass (`4 passed`), and the full argent unit+flow files
pass (51 passed) after the final ruff-driven refactor of the flow helper.

### QA

- `uv run pytest -q tests/factions/test_argent.py tests/factions/test_flows_argent.py
  tests/test_reactions_combat.py tests/rulings_general/test_rulings_ac_combat_move.py
  tests/test_activity.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py`
  — 332 passed.
- `uv run pytest -q tests/test_battle*.py tests/factions/test_nekro.py` — 73 passed
  (PowerShell has no glob expansion; the `tests/test_battle*.py` list was expanded explicitly).
- `uv run ruff check` on the 4 ticket files — clean (one B023 in the new flow test fixed by
  extracting `_assign_afb_fighters`).
- `uv run mypy` on the same 4 files — clean.
- Extra spot-check: `tests/test_reaction_pause.py -k afb` — 3 passed.

No skipped checks. No rule questions: R62.11/F_argent already describe the final-dice behaviour.
Frontend is untouched (another agent owns it); the assignment-abort returns the state with the
Raid Formation offer pending and the assign window still open for the retry.

### Attempt 2

Review fixes (CHANGES_REQUESTED):

1. **Legacy saves.** `save_migrations` schema 2 -> 3 (`CURRENT_SAVE_VERSION = 3`, step
   `settle_legacy_afb_raid`): legacy `raid_formation` effect entries (no `fighters` snapshot,
   no `settled`) are marked settled — the old code already resolved them at roll time — while
   a still-pending choice stays answerable (`pending` preserved, no snapshot invented).
   Belt-and-braces in `battle._afb_raid`: an entry without `fighters` is marked settled and
   skipped, so no save shape can double-damage or re-offer. Tests:
   `test_migration_settles_legacy_afb_raid_entries_and_keeps_the_choice`
   (`tests/test_save_migrations.py`) and
   `test_raid_formation_legacy_entry_nie_rostrzyga_sie_drugi_raz` (`test_argent.py`).
2. **Ordering.** `assign_combat_hits` and `sustain_one` now refuse (`ValueError` -> 422,
   "Raid Formation: the Argent player must choose the ships to damage before hits are
   assigned.") while `_raid_choice_pending` for that roller — the first call still surfaces
   the offer and returns the aborted state, retries are refused until the choice is answered,
   so raid damage always lands BEFORE hit assignment (R62.11). Covered in
   `test_raid_formation_wybor_dopiero_po_zamknieciu_okna` (both entry points refused, then
   assign works after accepting).
3. **NITs.** Citation fixed everywhere it appeared: the real ruling is
   `F_argent/raid-formation/2` ("occurs when hits are produced; cancelling hits does not
   prevent damage") plus "user decision 2026-12-14" for the final-dice timing — in
   `docs/rules/R62.md:150` (also `battle._apply_afb` -> `battle._afb_raid`), `battle.py`
   docstring/comment, and the new tests' docstrings. New test
   `test_raid_formation_koniec_kroku_afb_wznawia_po_wyborze` covers the `afb_raid_end`
   resume: choice parked at step end in TRIGGERS, accepted (damage lands), resume re-enters
   `_after_losses` and the combat reaches the next round's ANNOUNCE step, settled once.

#### Anti-vacuity (attempt 2)

Temporarily disabled, by editing only those hunks: the legacy guard in `_afb_raid`, both
refusal blocks, and migration step 2 — then ran the new tests:

- `test_raid_formation_wybor_dopiero_po_zamknieciu_okna` FAILED: `Failed: DID NOT RAISE ValueError`.
- `test_raid_formation_legacy_entry_nie_rostrzyga_sie_drugi_raz` FAILED:
  `assert not True` at `test_argent.py:482` (`_afb_raid` offered again for a legacy entry).
- `test_migration_settles_legacy_afb_raid_entries_and_keeps_the_choice` FAILED:
  `KeyError: 'settled'` at `test_save_migrations.py:175`.

Separately disabled the `_RESUME_AFB_END` branch: `test_raid_formation_koniec_kroku_afb_wznawia_po_wyborze`
FAILED (`step=<CombatStep.AFB>` instead of `ANNOUNCE` — the strengthened assertion caught the
fallthrough; an earlier weaker `is not TRIGGERS` version passed vacuously and was tightened).
Restored everything; all green again below.

#### QA (attempt 2)

- Ticket set + `tests/test_reaction_pause.py`, `tests/test_save_migrations.py`,
  `tests/test_relics.py`, `tests/factions/test_rulings_nekro.py`,
  `tests/factions/test_empyrean.py` — 616 passed.
- `tests/test_battle*.py` (expanded explicitly; PowerShell glob) + `tests/factions/test_nekro.py`
  — 73 passed.
- `ruff check` and `mypy` on `battle.py`, `save_migrations.py`, `argent.py` and the three
  changed test files — clean.

Note for the orchestrator: bumping `CURRENT_SAVE_VERSION` means a running server must restart
to pick up the new loader (existing saves migrate on load; no action needed from the user).

### Attempt 3

Review fixes (attempt 2, CHANGES_REQUESTED):

1. **Bot legality.** `src/engine/legal.py` `_assign_hits` now returns `[]` while
   `battle._raid_choice_pending(state, roller)` holds for the roller whose hits `pid` is
   assigning — the predicate is reused from core, not duplicated. This covers both call
   sites (the `COMBAT_ASSIGN_HITS` window branch and the pending-hits fallback); BattleAssign
   already carries the sustain plans, so no battle_assign/sustain candidate is offered while
   the choice is open. Test `test_raid_choice_pending_blocks_battle_assign`
   (`tests/engine/test_legal_windows.py`): with the raid offer pending the assigner gets no
   `battle_assign`, the offer owner gets `offer_accept`, and after applying the accept
   `battle_assign` returns.
2. **Migration narrowing.** `settle_legacy_afb_raid` now marks an entry settled only when
   `"fighters" not in entry` (the legacy shape, same test as `battle._afb_raid`); a
   current-shape unsettled entry carrying its snapshot is left exactly as saved. Covered by
   the extended `test_migration_settles_legacy_afb_raid_entries_and_keeps_the_choice`.
3. **Comment.** `src/core/hooks/factions/argent.py` raid-formation docstring now cites
   ``battle._afb_raid``. Nothing under `docs/audit/text_vs_code` was regenerated (per review;
   left for its own report refresh).

#### Anti-vacuity (attempt 3)

Temporarily disabled the `_assign_hits` guard and the migration narrowing, by editing only
those hunks, then ran the new tests:

- `test_raid_choice_pending_blocks_battle_assign` FAILED:
  `assert not True` at `tests/engine/test_legal_windows.py:119`
  (a `battle_assign` candidate was offered while the raid choice was pending).
- `test_migration_settles_legacy_afb_raid_entries_and_keeps_the_choice` FAILED:
  `assert 'settled' not in current` at `tests/test_save_migrations.py:180`
  (the current-shape entry with `fighters` was marked settled).

Restored both; green again below.

#### QA (attempt 3)

- Previous set + `tests/test_bug_report_cases.py` + `tests/test_lab.py` +
  `tests/engine/test_legal_windows.py` — 682 passed.
- `tests/test_battle*.py` (expanded explicitly; PowerShell glob) +
  `tests/factions/test_nekro.py` — 73 passed.
- `ruff check` and `mypy` on all changed files (`legal.py`, `save_migrations.py`,
  `battle.py`, `argent.py`, the changed tests) — clean.
