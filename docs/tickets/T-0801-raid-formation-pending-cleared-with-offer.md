---
id: T-0801
title: Raid Formation never blocks hit assignment after its choice offer is gone
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

If the Argent Raid Formation ship choice disappears without an answer (no legal answer left, Argent eliminated,
God-Mode phase skip), hit assignment continues instead of refusing forever with "Raid Formation: the Argent
player must choose the ships to damage before hits are assigned".

## Context

- Source: director audit 2026-12-19 wave 1 (`battle.py` finding 2); re-read by the director.
- Code: `src/core/battle.py:1282-1336` `_afb_raid` sets `entry["settled"] = True` and `entry["pending"] = True`
  (`:1319, :1330`) before `faction_components.ability_used` creates the offer (`:1334`).
  `_raid_choice_pending` (`:1339-1353`) returns True on the flag alone; checked by `assign_combat_hits`
  (`:2335-2341`) and `sustain_one` (`:2668-2674`). Only `argent.raid_formation_choice`
  (`src/core/hooks/factions/argent.py:234`) clears the flag. Offers vanish without that hook through
  `triggers.drop_unanswerable_offers` (`src/core/triggers.py:778-818`, every settle via
  `src/core/step_settle.py:82`), `drop_player_offers` (`triggers.py:868`, elimination
  `src/core/elimination.py:294`), `drop_all_offers` (`triggers.py:855`).
- Result: `pending_offers` empty, flag True, `legal_actions` empty for the assigner -> dead game.
- Rule: RULES 62.11 (Raid damage lands before hit assignment); an unanswered / dropped choice applies no
  damage (no new rule - the choice simply did not happen).
- Ponytail: prefer deriving "pending" from the live offer over a second flag. E.g. store the created offer id(s)
  on the entry and let `_raid_choice_pending` require that one of them is still in `state.pending_offers`.

## Steps

1. Test first in `tests/factions/test_argent.py` (next to
   `test_raid_formation_wybor_dopiero_po_zamknieciu_okna`): open the Raid choice, drop the offer via
   `triggers.drop_unanswerable_offers` / `drop_player_offers`, then `assign_combat_hits` succeeds and no Raid
   damage is applied. Must fail on the current code.
2. `src/core/battle.py` - `_raid_choice_pending` true only while the entry's offer is still pending (offer id
   recorded in `_afb_raid`); keep the `argent.py` answer path working.

## Done when

- The test fails with Step 2 reverted and passes with it (anti-vacuity in `## Result`); Argent tests green.

## QA

```bash
uv run pytest -q tests/factions/test_argent.py tests/test_battle.py
uv run pytest -q -n auto -k "argent or raid or battle" tests --ignore=tests/engine
uv run ruff check src/core/battle.py
uv run mypy src/core/battle.py
```

## Out of scope

- `triggers.py` offer-dropping logic; other combat effects; T-0800's counting fix.
