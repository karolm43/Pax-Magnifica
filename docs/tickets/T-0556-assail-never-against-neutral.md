---
id: T-0556
title: Assail is never evaluated when the roller or its opponent is the neutral side (AFB KeyError regression)
status: done
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

A combat (AFB, combat rolls, Space Cannon, Bombardment) between a player and neutral units no longer crashes when
Obsidian / Firmament is in the game. Assail ("+1 to your combat and unit ability rolls against the puppeted player")
only ever applies between two real players: the neutral side can never own a plot and can never be a puppeted player.

## Context

- Source: `docs/audit/2026-12-14/STALE_DUMPS.md` section R1 (4 fuzz dumps: official/agenda 53, official/cards 12,
  official/siege 13, pax/agenda 60). Traceback: `core/battle.py:916 resolve_afb` ->
  `core/hooks/factions/firmament.py:742 assail_modifier` -> `:728 assail` -> `:388 puppeted` ->
  `state.players['neutral']` -> `KeyError`.
- Regression from T-0448 (`1b92ad47`): direct calls to `firmament.assail_modifier` / `firmament.note_assail` that
  bypass `rules_hooks` (which only asks real players). Call sites: `src/core/battle.py:914-919`, `:937-942`,
  `:962-967`, `:1631`; `src/core/combat_bombardment.py:168-170`, `:233-235`; `src/core/invasion_bombard.py:472`;
  `src/core/space_cannon.py:691`; `src/core/hooks/action_cards_economy.py:344-346`.
- `src/core/hooks/factions/firmament.py:385-390` `puppeted` reads `state.players[player_id]` (raises);
  `src/core/plots.py:136-141` `plots.puppeted` already uses `.get`. `note_assail` (`firmament.py:753-777`) guards only
  the roller.
- Rules decision (user, 2026-12-14): a plot's owner and its puppeted players are always real players chosen with
  control tokens; neutral can be neither. Assail is not evaluated at all if either side is not in `state.players`.
- Rulings: `docs/rules_tirules/F_obsidian.md` / `F_firmament.md` (Assail, Marionettes) - no change needed.

## Steps

1. `src/core/hooks/factions/firmament.py` - `puppeted`: `state.players.get(player_id)`; missing player -> `[]`.
   `assail_modifier`: return 0 when `roller` or `opponent` is not in `state.players`. `note_assail`: also return when
   `opponent` is not in `state.players`. Keep the MODIFY hook `assail` pure.
2. Check every call site listed in Context: none may index `state.players[...]` with the opponent / roller before
   these guards; fix the same way if one does. Do not reroute the calls (the T-0448 Activity note stays).
3. `tests/factions/test_firmament.py` (the existing Assail tests live there; confirm with
   `grep -rn "assail" tests/`): AFB and one combat round between an Obsidian player (with a revealed Assail plot)
   and neutral units, neutral rolling and being rolled against: no error, no Assail modifier, no Assail Activity
   note. Keep the existing player-vs-puppeted-player test green.
4. Replay the four R1 dumps (commands below); each must get past the old crash (a different later failure is
   allowed - write it in `## Result`).

## Done when

- AFB / combat / Space Cannon / Bombardment vs neutral units never raise with Obsidian or Firmament in the game.
- New test fails on HEAD (`KeyError: 'neutral'`) and passes after the fix (Anti-vacuity).
- The 4 R1 dumps no longer fail with `KeyError: 'neutral'`.

## QA

```bash
uv run pytest -q tests/factions/test_firmament.py tests/factions/test_flows_firmament.py
uv run pytest -q tests/test_activity.py tests/test_battle.py tests/test_space_cannon.py
uv run python -m tests.engine.fuzz --replay-file fuzz_reports/official/fuzz_agenda_seed53.json
uv run python -m tests.engine.fuzz --replay-file fuzz_reports/official/fuzz_cards_seed12.json
uv run python -m tests.engine.fuzz --replay-file fuzz_reports/official/fuzz_siege_seed13.json
uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_agenda_seed60.json
uv run ruff check src/core/hooks/factions/firmament.py
uv run mypy src/core/hooks/factions/firmament.py
```

(`fuzz_reports/` is git-ignored; the dumps exist on the user's machine.)

## Out of scope

- Moving Assail back behind `rules_hooks` or changing the T-0448 Activity note text.
- Other plots, R2 (T-0557), R3 (T-0558).

## Result

Changed files:

- `src/core/hooks/factions/firmament.py` — `puppeted` uses `state.players.get(...)` (missing player -> `[]`);
  `assail_modifier` returns 0 when roller or opponent is not in `state.players`; `note_assail` also returns
  when the opponent is not in `state.players`. The MODIFY hook `assail` is unchanged (still pure).
- `tests/factions/test_firmament.py` — new `test_assail_never_evaluated_against_neutral_units`: Obsidian with a
  revealed Assail plot vs neutral destroyers through `battle.start_combat` -> `battle.resolve_afb` ->
  `battle.roll_round`; asserts no error, no Assail modifier in either direction, no `genericcards:assail`
  Activity note, and `note_assail` writes nothing for a neutral on either side. Also asserts the puppet case
  still gives +1 (existing `test_assail_adds_one_to_rolls_against_the_puppet` stays green).
- Step 2 check: every listed call site (`battle.py`, `combat_bombardment.py`, `invasion_bombard.py`,
  `space_cannon.py`, `hooks/action_cards_economy.py`) was read — none indexes `state.players[...]` with the
  roller/opponent before the guards, so no call-site edits were needed.

### Anti-vacuity

The new test was written and run BEFORE the production fix (on HEAD production code):

- Failing run: `uv run pytest -q tests/factions/test_firmament.py::test_assail_never_evaluated_against_neutral_units`
  -> FAILED with `KeyError: 'neutral'` at `src/core/hooks/factions/firmament.py:388` in `puppeted`
  (`state.players[player_id]`), via `battle.py:916 resolve_afb` -> `firmament.py:742 assail_modifier`
  -> `:728 assail` — the exact R1 traceback.
- Green run after the fix (same command, together with the puppet test): `2 passed`.

QA (run in ticket order):

- `uv run pytest -q tests/factions/test_firmament.py tests/factions/test_flows_firmament.py` — 70 passed.
- `uv run pytest -q tests/test_activity.py tests/test_battle.py tests/test_space_cannon.py` — 206 passed.
- `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/official/fuzz_agenda_seed53.json` —
  OK, 1 game / 1363 steps / 0 failed, exit 0 (past the old crash).
- `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/official/fuzz_cards_seed12.json` —
  OK, 1 game / 1325 steps / 0 failed, exit 0 (past the old crash).
- `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/official/fuzz_siege_seed13.json` —
  OK, 1 game / 1403 steps / 0 failed, exit 0 (past the old crash).
- `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/fuzz_agenda_seed60.json` —
  past the old `KeyError: 'neutral'` crash (188 steps, incl. `battle_afb`), then a DIFFERENT later failure
  (allowed by the ticket): `ValueError: Unknown option ref kind 'player'` at agenda round 1
  (p1 titans deciding whether to use an ability), exit 1. Not an Assail/neutral failure.
- `uv run ruff check src/core/hooks/factions/firmament.py tests/factions/test_firmament.py` — no issues.
- `uv run mypy src/core/hooks/factions/firmament.py tests/factions/test_firmament.py` — no issues.

Skipped checks: whole-suite run (ticket forbids it; targeted suites + the 4 replays above were run).
Open questions: none.

### Orchestrator verification

- Reviewer (Muse Ember): VERDICT: APPROVE; all T-0448 call sites checked, none indexes `state.players` before the guards; save shape unchanged.
- QA rerun: firmament + flows + activity + battle + space cannon 276 passed; ruff and mypy clean; `official/fuzz_siege_seed13` replays clean.
- New finding (not this ticket): the `pax/fuzz_agenda_seed60` failure `ValueError: Unknown option ref kind 'player'` comes from `src/core/hooks/planets_legendary.py:1302` (Tarrock, T-0552 `2d23a8e5`): it builds a `("player", outcome)` ref, and `offer_inputs.REF_KINDS` has no `player` kind. Needs a director ticket before T-0257 (PAX games with Tarrock crash).
