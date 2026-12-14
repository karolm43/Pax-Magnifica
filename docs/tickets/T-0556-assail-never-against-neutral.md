---
id: T-0556
title: Assail is never evaluated when the roller or its opponent is the neutral side (AFB KeyError regression)
status: open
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
