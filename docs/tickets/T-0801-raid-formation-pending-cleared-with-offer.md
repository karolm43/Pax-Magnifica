---
id: T-0801
title: Raid Formation never blocks hit assignment after its choice offer is gone
status: done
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

## Result

Changed files:
- `src/core/battle.py` — `_afb_raid` records the created Raid Formation offer id(s) on the
  `raid_formation` effect entry (`entry["offers"]`); `_raid_choice_pending` is true only while one of
  those offers is still in `state.pending_offers` (legacy entries without `offers` fall back to the
  roller's still-pending `raid_formation` offer).
- `tests/factions/test_argent.py` — added
  `test_raid_formation_porzucona_oferta_nie_blokuje_przypisania[unanswerable|player]` next to
  `test_raid_formation_wybor_dopiero_po_zamknieciu_okna`.

QA:
- `uv run pytest -q tests/factions/test_argent.py tests/test_battle.py` — 74 passed.
- `uv run pytest -q -n auto -k "argent or raid or battle" tests --ignore=tests/engine` — 139 passed.
- `uv run pytest -q -n auto -k "combat or sustain" tests --ignore=tests/engine` — 512 passed.
- `uv run ruff check src/core/battle.py tests/factions/test_argent.py` — no issues.
- `uv run mypy src/core/battle.py tests/factions/test_argent.py` — no issues.

Skipped: full `tests/engine` suite (slow, untouched).

### Anti-vacuity

Test: `tests/factions/test_argent.py::test_raid_formation_porzucona_oferta_nie_blokuje_przypisania`
(both params `unanswerable`, `player`).

With `_raid_choice_pending` temporarily reverted to the old flag-only body (edit tool, restored
after):
```
tests\factions\test_argent.py:480: in test_raid_formation_porzucona_oferta_nie_blokuje_przypisania
    src\core\battle.py:2354: in assign_combat_hits
E   ValueError: Raid Formation: the Argent player must choose the ships to damage before hits are...
```
both params failed (2 failed). Restored the change and ran
`uv run pytest -q tests/factions/test_argent.py -k "raid_formation"` — 16 passed; full QA above green.

Open questions: none.

### Attempt 2

Review fixes (Ponytail + Code Review):
- `src/core/battle.py` — folded the legacy fallback into one `live.intersection(ids)` check
  (`offers is None` keeps its meaning; an empty `offers` list stays "no pending offer").
- `tests/factions/test_argent.py`:
  - `test_raid_formation_porzucona_oferta_nie_blokuje_przypisania` gains a third param `all`
    (`triggers.drop_all_offers`, God-Mode phase skip);
  - `test_raid_formation_porzucona_oferta_nie_blokuje_sustain_one` — `sustain_one` proceeds after
    the offer is dropped, the dreadnought sustains, no Raid damage;
  - `test_raid_formation_koniec_kroku_afb_porzucona_oferta_wznawia` — a park via `_after_losses`
    (`afb_raid_end`) resumes via `resume_parked` after the offer is dropped;
  - `test_raid_formation_legacy_oferta_blokuje_przypisanie` — legacy entry without `offers`
    blocks while the offer lives, unblocks after it is dropped;
  - `test_raid_formation_offers_przetrwaja_zapis` — `model_dump_json` → `save_migrations.load_state`
    round-trip preserves `offers` and `_raid_choice_pending`.

QA (Attempt 2):
- `uv run pytest -q tests/factions/test_argent.py tests/test_battle.py` — 79 passed.
- `uv run pytest -q -n auto -k "argent or raid or battle" tests --ignore=tests/engine` — 144 passed.
- `uv run pytest -q -n auto -k "combat or sustain" tests --ignore=tests/engine` — 513 passed.
- `uv run ruff check src/core/battle.py tests/factions/test_argent.py` — no issues.
- `uv run mypy src/core/battle.py tests/factions/test_argent.py` — no issues.

### Anti-vacuity (Attempt 2)

All temporary edits made with the edit tool and restored afterwards.

1. Legacy fallback removed (`ids = set(entry.get("offers") or [])`):
   `test_raid_formation_legacy_oferta_blokuje_przypisanie` failed at
   `assert battle._raid_choice_pending(out, "p1")` (`AssertionError: assert False`).
2. Old flag-only `_raid_choice_pending` body: 5 failed —
   `porzucona_oferta_nie_blokuje_przypisania[unanswerable|player|all]` and
   `porzucona_oferta_nie_blokuje_sustain_one` with `ValueError: Raid Formation...` at
   `assign_combat_hits` / `sustain_one`, plus `legacy_oferta_blokuje_przypisanie` at
   `assert not battle._raid_choice_pending(out, "p1")`. The parked resume test stays green
   (that path never called the pending check; it guards the drop path).
3. `entry["offers"] = offers` removed: `test_raid_formation_offers_przetrwaja_zapis` failed with
   `KeyError: 'offers'` at the round-trip assertion.
4. Restored, then `-k "raid_formation"` — 21 passed; full QA above green.
