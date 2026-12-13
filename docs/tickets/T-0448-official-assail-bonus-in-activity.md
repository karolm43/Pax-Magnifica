---
id: T-0448
title: Official Assail's +1 against the puppeted player shows in the Activity feed
status: open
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
