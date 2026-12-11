---
id: T-0318
title: Parley returns every unit committed to the planet this invasion; test the Political Stability holder's initiative
status: done
owner: builder
scope: backend
created: 2026-12-10
---

## Goal

Two small user decisions of 2026-12-10 reach the code. (1) Parley returns every unit the attacker committed to that
planet during this invasion, not only the last batch. (2) A Political Stability holder takes their turn at the
initiative of their lowest kept strategy card. The engine already does this; a test fixes it.

## Context

- Rules after T-0315: `docs/rules/R53.md:243` (Parley), `:331` (Political Stability).
- Parley today: `src/core/invasion.py:1010-1052` `parley_return` reads only `inv.last_commit.get(planet)` (`:1022`),
  returns `min(count, units on the planet)` per type (`:1030-1041`), lowers `inv.committed` (`:1042-1045`), adds to
  `parley_locked` (`:1046`), clears `committed[planet]` / `last_commit[planet]` (`:1049-1051`).
  `InvasionState.committed` (`src/core/game_state.py:1150`) is the cumulative record of this invasion; writers
  `invasion.py:339-352`, `:406-442`, `:857`. Hook `src/core/hooks/reactions_invasion.py:741-755` (inputs `:725`,
  window ctx `:170-171` - the window still opens on a fresh commit). Card text
  `assets/data/action_cards/action_cards.json:668-669`.
- Parley tests: `tests/rulings_general/test_rulings_ac_meta_rules.py:400-414`, `tests/factions/test_rulings_sardakk.py:317`, `:432`.
- Political Stability: `src/core/initiative_zero.py:40-45` (`min(strategy_cards)` unless the Naalu "0" token),
  `src/core/turn_flow.py:48-52` `turn_order`; kept cards `src/core/hooks/reactions_stop.py:284-297`,
  `src/core/strategy_phase.py:33-35`. Existing tests: `tests/rulings_general/test_rulings_ac_agenda_riders.py:874-887`.
- T-0312 owns `src/core/invasion.py`: start after it is committed (and after T-0315).

## Steps

1. `src/core/invasion.py` `parley_return` - return every unit in `inv.committed[planet]` that is still on the planet
   (not only `last_commit`); keep the one-planet rule and `parley_locked`; update the docstring (drop the ⚠).
2. `tests/rulings_general/test_rulings_ac_meta_rules.py` - two commits to the same planet, then Parley returns both
   batches; units destroyed meanwhile are not returned.
3. `tests/rulings_general/test_rulings_ac_agenda_riders.py` - the holder of kept cards 2 and 6 acts at initiative 2 in
   the next action phase (a player with card 3 goes after them); with the Naalu "0" token the token still wins.

## Done when

- Parley returns both batches; the initiative test is green.

## QA

```bash
uv run pytest -q tests/rulings_general/test_rulings_ac_meta_rules.py tests/rulings_general/test_rulings_ac_agenda_riders.py tests/test_reactions_invasion.py tests/factions/test_rulings_sardakk.py tests/test_ruling_coverage.py
uv run ruff check src/core/invasion.py tests/rulings_general/test_rulings_ac_meta_rules.py tests/rulings_general/test_rulings_ac_agenda_riders.py
uv run mypy src/core/invasion.py tests/rulings_general/test_rulings_ac_meta_rules.py tests/rulings_general/test_rulings_ac_agenda_riders.py
```

## Out of scope

- Any other invasion change; the queued-play order (T-0316); trailer files.

## Result

Changed files:

- `src/core/invasion.py` — `parley_return` now returns every unit in `inv.committed[planet]`
  still on the planet (was: only `inv.last_commit[planet]`), capped per type by the units
  actually present; a planet whose committed units were destroyed meanwhile no longer leaves a
  remainder in `committed`. `parley_locked` and the one-planet rule unchanged; `last_commit`
  cleanup is now a tolerant `pop`. Docstring updated (English, ⚠ assumption dropped; user
  decision 2026-12-10, R53 53.5.d).
- `tests/rulings_general/test_rulings_ac_meta_rules.py` — new
  `test_parley_returns_every_batch_committed_to_the_planet`: two commits (2 + 1 infantry) to the
  same planet, one infantry destroyed meanwhile; Parley returns the 2 still there, locks them,
  and clears `committed`/`last_commit` for the planet.
- `tests/rulings_general/test_rulings_ac_agenda_riders.py` — new
  `test_stability_holder_acts_at_the_lowest_kept_card_initiative` (plus `initiative_zero` /
  `turn_flow` imports): a Political Stability holder keeping cards [2, 6] acts at initiative 2
  ahead of the card-3 player in the next action phase; with the Naalu "0" token on that player
  the token (0) still wins.

QA (all run in this session):

- `uv run pytest -q tests/rulings_general/test_rulings_ac_meta_rules.py
  tests/rulings_general/test_rulings_ac_agenda_riders.py tests/test_reactions_invasion.py
  tests/factions/test_rulings_sardakk.py tests/test_ruling_coverage.py`
  → **213 passed**.
- `uv run ruff check src/core/invasion.py tests/rulings_general/test_rulings_ac_meta_rules.py
  tests/rulings_general/test_rulings_ac_agenda_riders.py` → no issues found.
- `uv run mypy src/core/invasion.py tests/rulings_general/test_rulings_ac_meta_rules.py
  tests/rulings_general/test_rulings_ac_agenda_riders.py` → Success, no issues in 3 files.

Skipped checks: none.

### Anti-vacuity

New tests were added before the production change and run against the old `parley_return`:

- `test_parley_returns_every_batch_committed_to_the_planet` FAILED on the old code:
  `assert new.systems["000"].space_units["p1"]["infantry"] == 2` → `assert 1 == 2`
  (`tests/rulings_general/test_rulings_ac_meta_rules.py:468`) — the old code returned only the
  last batch of 1 instead of both batches. After the fix the same test is green
  (`2 passed`, together with the stability test).
- The Political Stability test passed both before and after the change, as expected: the ticket
  states the engine already acts at the lowest kept card; the test locks that behaviour in.

### Attempt 2

Reviewer fixes:

- `src/core/hooks/reactions_invasion.py` — the `action_cards:parley` handler docstring rewritten
  in English to match the new behaviour (every unit committed to that planet this invasion and
  still there; user decision 2026-12-10, `docs/rules/R53.md:244`); the ⚠ assumption is gone.
  Docstring only, no code change in that file.
- `tests/rulings_general/test_rulings_ac_agenda_riders.py` — the stability-initiative fixture no
  longer overlaps card 2 between p1 ([2, 6]) and p2 (now [1, 5] from `_status()`); the dead
  `state.phase = Phase.STRATEGY` line removed.

Notes for review:

- PAX Quantumcore (`src/core/hooks/relics_pax_b.py:1201`, `quantumcore_return`) also calls the
  central `invasion.parley_return`; it now likewise returns every batch committed to that planet
  this invasion, which fits its card text ("return the committed units to the space area",
  `relics_pax_b.py:1183-1185`). No separate change needed there.
- Known gap, pre-existing and not fixed here: the per-type cap in `parley_return`
  (`src/core/invasion.py:1043-1044`, `min(count, here)`) counts all of the attacker's ground
  units of that type on the planet, so with coexisting/pre-existing attacker units the
  count-based return cannot distinguish the physical units committed this invasion from units
  already there. Unchanged by this ticket.

Check of `tests/factions/test_rulings_yin.py::test_devotion_sustain_potem_direct_hit`:

- With this ticket's `invasion.py` change: FAILED —
  `assert flow.state()["systems"][position]["space_units"][flow.other]["dreadnought"] == 1`
  → `assert 2 == 1` (`test_rulings_yin.py:719`).
- With only the `parley_return` hunk temporarily reverted (restored immediately afterwards,
  verified by `git diff`): FAILED identically, same assertion and values.
- Conclusion: the failure is not caused by this change; it is pre-existing in the current tree.
  No other people's uncommitted files were touched (the temporary revert was confined to
  `src/core/invasion.py` and undone in the same session).

QA re-run (attempt 2):

- `uv run pytest -q tests/rulings_general/test_rulings_ac_meta_rules.py
  tests/rulings_general/test_rulings_ac_agenda_riders.py tests/test_reactions_invasion.py
  tests/factions/test_rulings_sardakk.py tests/test_ruling_coverage.py`
  → **213 passed**.
- `uv run ruff check src/core/invasion.py src/core/hooks/reactions_invasion.py
  tests/rulings_general/test_rulings_ac_meta_rules.py
  tests/rulings_general/test_rulings_ac_agenda_riders.py` → no issues found.
- `uv run mypy src/core/invasion.py tests/rulings_general/test_rulings_ac_meta_rules.py
  tests/rulings_general/test_rulings_ac_agenda_riders.py` → Success, no issues in 3 files.
