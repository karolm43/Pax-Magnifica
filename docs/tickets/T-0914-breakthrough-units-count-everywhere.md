---
id: T-0914
title: Units from a breakthrough keep their own numbers everywhere, not only in combat
status: open
owner: builder
scope: backend
created: 2026-12-24
---

## Goal

Mentak's Corsair carries 2 units and moves 3 in every part of the game, and Naaz-Rokha's Eidolon Maximum is treated as that unit wherever its numbers are read. Today several places see the ordinary
unit under the card, so a legal move of a full Corsair is refused.

## Context

- Found by T-0912: `docs/audit/hidden_bugs/REPORT.md` row C-1, with a table of the 29 calls that drop the breakthrough flags.
- Central place: `src/core/combat.py` `player_variant` (technologies, breakthrough unlocked, flipped). `resolve_unit_variant` has both flags as False by default, so a forgotten flag is silent.
- Numbers: `assets/data/units/te_units.json`, `assets/data/breakthroughs/te_breakthroughs.json`. Rulings: `docs/rules_tirules/F_mentak.md:89-94`, `docs/rules_tirules/F_naaz_rokha.md`.
- Open rule question Q-1 of the report: which cost Eidolon Maximum has where a cost is read. No ruling found. Do not decide it: keep today's result for cost and leave the question in `## Result`.

## Steps

1. Write the risk cases into `## Result` first: each of the 29 calls, what it reads, whether a player can notice.
2. `src/core/{capacity,movement,retreat,fleet_pool,production,capture,elimination,tactical,faction_components}.py`, `src/core/hooks/**`, `src/engine/{evaluate,legal_tactical,prescore}.py`: a call that has a player goes
   through `player_variant`. Calls without a player get the flags from their caller.
3. `src/core/combat.py`: make the flags of `resolve_unit_variant` required, or guard it, so that a new call cannot forget them.
4. `+tests/test_breakthrough_units.py`: a full Corsair moves 3 with 2 infantry through the API, retreats with them, counts for the fleet pool and capacity after the move; the same ship before the breakthrough and with
   a flipped breakthrough; Eidolon Maximum in the same places; bots are offered the move and the engine accepts it.
5. `tests/test_hidden_bugs_found.py`: the `xfail` test C-1 becomes a normal test.

## Done when

- A Corsair with 2 infantry moves, retreats and stays legal; without the breakthrough the limit is 1.
- No call in `src/` can drop the flags without a red test.
- No other unit changed its numbers: a test compares every unit of every faction before and after for players without a breakthrough unit.
- `## Result` has `### Anti-vacuity` for steps 2 and 3.

## QA

```bash
uv run pytest -q -n 4 tests/test_breakthrough_units.py tests/test_hidden_bugs_found.py tests/factions tests/rulings_general tests/engine/test_legal_choices.py tests/engine/test_parity_components.py tests/test_tickets.py
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- The cost of Eidolon Maximum (question Q-1).
- Pictures and names on screen beyond what the backend sends.
