---
id: T-0933
title: Exchange Program asks the other player, Memoria counts mechs where they stood, Eidolon Maximum costs 2 and is never produced
status: open
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

Exchange Program places infantry only when the other player agrees to the two named planets. Memoria reaches the systems whose mechs stood there before the whole flight, not those a mech has just landed in. While the Naaz-Rokha card Eidolon Maximum is in play,
no window offers to produce a mech, and wherever a cost is read it counts as 2.

## Context

Checked against the rulings on 2026-12-25; check the line numbers first.

1. **Exchange Program.** `docs/rules_tirules/C_action_cards.md:165-166`: the player of the card does not have to agree, and the agreement includes the planets. So both must agree. Today the player of the card sends `agreed` and both planets alone
   (`src/core/hooks/action_cards_board.py:378-420`, `src/core/hooks/action_card_inputs_board.py:178-203`); the other player is never asked. `docs/rules/R53.md` 53.4 calls it a gap.
   Decision of the app (no ruling on the form): the player of the card names the other player and either a proposal (both planets) or "no agreement"; when the card resolves, the other player gets one required decision, Agree or Decline.
2. **Memoria.** `docs/rules_tirules/F_nomad.md:37` (ruling 5): adjacent to the system the mech is in **before** movement, also when that mech is transported during that movement. `R_movement.md:24`, `:36`: all movement is simultaneous.
   `src/core/movement_batch.py:82-115` moves leg by leg on the state the previous leg left, and `src/core/hooks/factions/nomad.py:182-197` reads the mechs from it. So a mech that arrives in the first leg counts for the second, and one that left in the first does not.
   `docs/rules/R62.md:310` promises the position before the move; `docs/rules/R32.md` 32.4 says nothing about it.
3. **Eidolon Maximum** (`naaz_voltron`). Card text (`assets/data/units/te_units.json:342`): "Game effects cannot place or produce your mechs." User decision 2026-12-25: it cannot be produced; a read cost is 2.
   - `src/core/hooks/technologies_combat.py:69-83` `_unit_cost` gives 0; `combat.cost_variant_for` (`src/core/combat.py:177`) gives 2 and says that nothing is decided.
   - `src/core/tactical.py:764-807` `production_help` still lists the mech. `src/core/production.py:1071` skips `forbidden_types` when a free grant is active, so the order is refused only at placement.
   - `docs/rules/R62.md:223` calls ruling 2.1 "not in tirules, not implemented"; it is in `F_naaz_rokha.md:74` and tested in `tests/factions/test_naaz.py:687`.
   - The exception of Articles of War (`F_naaz_rokha.md:80`) has a test and stays.

Guards: `tests/factions/test_flow_coverage.py`, `tests/test_ruling_coverage.py`, `tests/test_activity.py`.

## Steps

1. `docs/rules/R53.md`, `docs/rules/R32.md`, `docs/rules/R62.md`: the rules above with their sources, before the code. `R53.md` loses the gap note.
2. Exchange Program: the decision of the other player through the central offers (`src/core/offers.py`, `src/core/triggers.py`), so it opens by itself, waits, survives save and load and can be answered by a bot. The Sabotage window still names the proposal
   (T-0901). Planets are checked again at the answer; a proposal that is no longer possible counts as no agreement. Nobody but the two players decides. Activity says whether they agreed.
3. Memoria: a flight plan reads the mechs from the state before its first leg, for every leg. No other rule of the batch changes; look whether another reader in the batch has the same fault and name it in `## Result`.
4. Eidolon Maximum: every cost reader through `combat.cost_variant_for`; `production_help` and `validate_production` honour `production.forbidden_types`, also with a free grant.
5. Tests: `tests/test_action_cards_board.py` and an API scenario with two players in `tests/factions/test_flows_action_cards.py`; `tests/factions/test_nomad.py`; `tests/factions/test_naaz.py`; `tests/test_breakthrough_units.py:385` states the old list and changes.

## Done when

- Agree places both infantry in coexistence; Decline, or "no agreement" by the player of the card, costs each player 1 fleet token, or nothing for a player without one. The player of the card cannot answer for the other one (403 or 422).
- An autonomous bot as the other player answers; the game does not wait for it.
- One flight plan, first leg lands a mech in a system, second leg needs Memoria there: refused. A mech that leaves in the first leg still counts for the second.
- With Eidolon Maximum: no mech in the production window, an order with a free grant is refused with a clear message, and Assault Cannon, Scuttle and the fleet windows read 2.
- `## Result` has the list of risk cases and `### Anti-vacuity`.

## QA

```bash
uv run pytest -q tests/test_action_cards_board.py tests/test_card_hold.py tests/factions/test_nomad.py tests/factions/test_naaz.py tests/test_breakthrough_units.py tests/rulings_general/test_rulings_ac_eco_planets.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_activity.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/offers src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- The votes of Representative Government on the screen (T-0934), PAX versions of these cards, the movement interface.
