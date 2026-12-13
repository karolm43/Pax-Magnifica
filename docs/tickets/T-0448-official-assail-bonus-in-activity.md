---
id: T-0448
title: Official Assail's +1 against the puppeted player shows in the Activity feed
status: done
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

When the Obsidian's official Assail plot adds +1 to a roll against the puppeted player, the Activity feed says
so once per roll group ("used Assail: +1 to 3 combat rolls against <player>"), the same way the PAX Assail
flagship copy already appears. Every visible effect reaches the feed.

## Context

- User decision 2026-12-13: Assail's +1 gets one Activity entry per roll group (no rules source requires an
  announcement; this is a UI decision, not a rule).
- Card: `assets/data/genericcards/firmament_plots.json:24-28`. No tirules heading (`docs/rules_pax/F_firmament.md:28`).
  Summary: `docs/rules/R62.md:496` (combat, AFB, Space Cannon, Bombardment vs puppeted).
- Hook: `src/core/hooks/factions/firmament.py:723-728` - a pure MODIFY on `POINT_ROLL_VS_PLAYER` returning 1 iff
  the opponent is puppeted (`ASSAIL = "assail"` at `:116`). It runs per roll and must stay pure.
- Summed in `src/core/rules_hooks.py:2031-2050` `roll_vs()`. Call sites: `src/core/battle_units.py:263-266`
  (combat), `src/core/battle.py:894,916,933` (AFB and friends), `src/core/space_cannon.py:681`,
  `src/core/invasion_bombard.py:131`.
- Feed pattern to reuse: `ability_notes.note(...)` -> `ability_used` fact (`src/core/activity.py:1655-1712`);
  the PAX copy does exactly this at `src/core/hooks/factions/firmament_pax.py:430-437` (`_assail_note`), tested in
  `tests/test_activity.py:2251-2272`. Frontend renders `ability_used` generically
  (`describeActivity.tsx:578-581`, `:1280-1299`) - no frontend change.
- PAX Assail reuses the same MODIFY hook (`firmament_pax.py:451-456`); the note must appear in both content sets,
  once per roll group, never per die.
- Existing scenario that today says there is nothing to assert: `tests/factions/test_flows_generic_cards.py:98-101`.

## Steps

1. `src/core/hooks/factions/firmament.py` - add one helper next to the hook (e.g. `note_assail(state, roller,
   opponent, roll_kind, count)`) that writes one `ability_notes` entry for `genericcards:assail` when the
   Assail modifier for that pair is > 0. Keep the MODIFY hook pure.
2. Call the helper once per roll group (after the group is rolled, with the number of dice) at the call sites:
   `src/core/battle_units.py`, `src/core/battle.py`, `src/core/space_cannon.py`, `src/core/invasion_bombard.py`.
   Mark each call `HOOK-CANDIDATE` if it cannot go through a central point.
3. `tests/test_activity.py` - append: a combat round vs a puppeted player yields exactly one `ability_used` fact
   with value `genericcards:assail`; a roll vs a non-puppeted player yields none; official and PAX.
4. `tests/factions/test_flows_generic_cards.py:98-101` - replace the "nothing to assert" comment with an
   assertion on `/history/activity`.

## Done when

- One Assail fact per roll group vs a puppeted player, none otherwise, in both sets.
- `### Anti-vacuity`: the new activity test fails with step 2 reverted.
- Roll results are unchanged (existing Assail roll tests stay green).

## QA

```bash
uv run pytest -q tests/test_activity.py tests/factions/test_flows_generic_cards.py tests/factions/test_firmament.py tests/test_battle.py tests/test_pax_action_cards.py
uv run ruff check src/core/hooks/factions/firmament.py src/core/battle_units.py src/core/battle.py src/core/space_cannon.py src/core/invasion_bombard.py tests/test_activity.py tests/factions/test_flows_generic_cards.py
uv run mypy src/core/hooks/factions/firmament.py src/core/battle_units.py src/core/battle.py src/core/space_cannon.py src/core/invasion_bombard.py tests/test_activity.py tests/factions/test_flows_generic_cards.py
```

## Out of scope

- The PAX reveal clause and flagship copy (`firmament_pax.py:176-179`, `:430-437`), roll math, frontend.

## Result

Changed files:

- `src/core/hooks/factions/firmament.py` - `note_assail(state, roller, opponent, roll_kind,
  count, modifier)` next to the pure Assail MODIFY hook: writes one `genericcards:assail`
  `ability_notes` entry ("+1 to N <kind> roll(s) against <player>") only when the isolated
  applied modifier > 0, count > 0 and the opponent is puppeted for Assail. Both content sets
  register the same hook, so official and PAX get the note.
- `src/core/battle_units.py` - `combat_units` isolates the `roll_vs` share into a new
  `CombatUnit.assail_bonus` field (default 0); modifier sum unchanged. No note here:
  `combat_units` also builds odds/help previews, which must not write feed notes.
- `src/core/battle.py` - `roll_round` notes once per rolled combat group (after `roll_dice`
  and any miss-reroll, with `len(dice)`) using `unit.assail_bonus`; `resolve_afb` notes once
  per AFB group at all three roll sites (normal, champion, remote Trrakan) with the isolated
  `vs` already computed there. Each site marked `HOOK-CANDIDATE` (local import; the faction
  hooks layer sits above `battle`).
- `src/core/space_cannon.py` - `roll_cannon` isolates `assail_bonus` (immune units keep the
  `without_owner_unit_sources` skip) and notes once per shooter group after its dice.
- `src/core/invasion_bombard.py` - `bombard` notes once per assignment after its dice; the
  opponent/bonus are the ones `bombard_modifier` applied (planet owner). `bombard_modifier`
  itself stays a pure query.
- `tests/test_activity.py` (append only) - `_assail_combat_entry` plus three tests: official
  combat round vs puppeted = exactly one `genericcards:assail` fact with detail
  "+1 to 2 combat rolls against ..."; same for PAX; no plot/puppeted = no such fact.
- `tests/factions/test_flows_generic_cards.py` - the T-0431 "nothing to assert" comment
  replaced with an `/history/activity` assertion (`ability_used` / `genericcards:assail` by
  me, detail starts "+1 to " and names combat).
- This ticket. No frontend change (generic `ability_used` rendering, per Context).

Design note for the reviewer: Step 2 lists `battle_units.py` as a call site, but combat dice
are actually rolled in `battle.roll_round`; `combat_units` is also called for previews/odds
on the live state, so noting there would spam the feed before any roll. The isolation lives
in `battle_units` and the note fires at the real roll in `battle.py` (both files touched,
one entry per roll group as required). Roll sites outside the ticket's list
(`combat_bombardment.py` Harrow rolls, `action_cards_economy.py` PAX Tactical Bombardment)
were left untouched per scope.

QA (exact ticket commands):

- `uv run pytest -q tests/test_activity.py tests/factions/test_flows_generic_cards.py
  tests/factions/test_firmament.py tests/test_battle.py tests/test_pax_action_cards.py`
  -> `315 passed in 36.73s`
- `uv run ruff check <ticket files>` -> `All checks passed!`
- `uv run mypy <ticket files>` -> `Success: no issues found in 7 source files`
- Skipped: none of the ticket QA; frontend tests not run (no frontend change, per ticket).

### Anti-vacuity

- Disabled the production change only (early return at the top of `note_assail` in
  `firmament.py`, edited in place, no git revert), then ran:
  `uv run pytest -q tests/test_activity.py::test_official_assail_bonus_reaches_the_feed_once_per_roll_group
  tests/test_activity.py::test_pax_assail_bonus_reaches_the_feed_once_per_roll_group`
  -> `2 failed`, failing assertion:
  `tests\test_activity.py:3271: AssertionError: [] / assert 0 == 1` on `assert len(facts) == 1, facts`
  (official test failed the same way at its identical assertion).
- Restored the helper body and re-ran the three new tests ->
  `3 passed in 3.41s`; the full ticket QA above then passed (315).

### Attempt 2

Reviewer CHANGES_REQUESTED addressed (scope extended by the orchestrator to
`combat_bombardment.py` and `action_cards_economy.py`):

- SHOULD_FIX 1 - `src/core/combat_bombardment.py`: `roll()` (Harrow / in-combat Bombardment)
  now calls `firmament.note_assail` once per rolled group after its dice, with the planet
  owner's Assail share (`assail_modifier`) - the same opponent `invasion.bombard_modifier`
  read. `fixed_roll()` (the component's own in-combat Bombardment roll in the same file)
  got the same note for consistency.
- SHOULD_FIX 2 - `src/core/hooks/action_cards_economy.py`: `_pax_bombard_rolls` (PAX Tactical
  Bombardment) notes once per target owner after the dice are rolled/adopted, with that
  owner's Assail share; only the puppeted owner clears the gate.
- NIT (a) - `src/core/battle.py` AFB (all three sites): `note_assail` now receives only
  Assail's share via the new `firmament.assail_modifier(...)` (pure hook value, 0 when the
  unit ignores owner sources), not the whole `roll_vs_player` `vs` sum. `vs` still drives hits.
- NIT (b) - `tests/factions/test_flows_generic_cards.py`: the official Assail flow now asserts
  the exact count (`len(assail_facts) == 1`) - one fact for the single boosted carrier group.
- Tests appended in `tests/test_activity.py`:
  `test_harrow_assail_bonus_reaches_the_feed` (official; one dreadnought die = one fact,
  detail "+1 to 1 Bombardment roll against ...") and
  `test_pax_tactical_bombardment_assail_bonus_reaches_the_feed` (PAX mixed-owner tactical
  state; exactly one fact, for the puppeted p2 only).

#### Attempt 2 anti-vacuity

- Removed only the two new note calls in place (Harrow call in `combat_bombardment.roll`,
  per-owner loop in `_pax_bombard_rolls`; no git revert), then ran the two new tests ->
  `2 failed`, failing assertion at `tests\test_activity.py:3329`:
  `AssertionError: [] / assert 0 == 1` on `assert len(facts) == 1, facts`
  (Harrow test failed identically).
- Restored both calls -> `2 passed in 1.91s`; Assail subset re-run after the final mypy fix
  -> `6 passed`.

#### Attempt 2 QA

- Ticket pytest command -> `317 passed in 23.18s` (315 + the 2 new tests).
- Harrow coverage (there is no `tests/test_combat_bombardment.py`):
  `uv run pytest -q tests/factions/test_l1z1x.py tests/test_pax_tech_generic_a.py`
  -> `119 passed in 8.95s`. PAX Tactical Bombardment is covered by
  `tests/test_pax_action_cards.py`, already in the ticket command above.
- `uv run ruff check <ticket files + combat_bombardment.py + action_cards_economy.py>`
  -> `All checks passed!`
- `uv run mypy <same 9 files>` -> `Success: no issues found in 9 source files`
  (one fix along the way: `int(...)` around the decorated `assail` hook call).
- Skipped: none of the above; frontend untouched.

