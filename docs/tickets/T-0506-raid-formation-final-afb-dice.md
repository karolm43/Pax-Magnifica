---
id: T-0506
title: Raid Formation counts the final AFB dice, after a Scramble Frequency reroll
status: open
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
