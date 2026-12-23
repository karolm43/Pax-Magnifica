---
id: T-0892
title: Heart of Ixth works on every die in the game - one shared step between a roll and its effect
status: open
owner: builder
scope: mixed
created: 2026-12-23
---

## Goal

"After any die is rolled" means any die. Whoever rolls, the owner of a ready Heart of Ixth is asked when +1 or -1 would change something, and only then the roll takes effect.

## Context

- Spec: `docs/plans/reaction-windows.md` section 6 with the decisions. Card: `assets/data/relics/te_relics.json:5`, PAX `black_spectrum.json:29`; rulings `docs/rules_tirules/C_relics.md:47`, `docs/rules_pax/C_relics.md:41-47`.
- Decided: rolls that "combat roll" modifiers do not touch are included; the "0" side is 10; a result stays within 1-10; rerolls come first (`R_rerolls.md:12`) and once Heart is used that roll is not rerolled.
- Today only combat dice: `battle_rerolls.adjust_die_with_relic:376` (reuse its limits and exhausting), hooks `src/core/hooks/relics_combat.py:157,238`, tools `dice_relic_tools:239`. Everywhere else roll and effect happen in one call.
- Two ways to draw a die exist, `dice.roll_dice` and `dice.next_rng` (`src/core/dice.py:25,48`). `record_table_roll:61` only shows a roll.

| Roll | Code (`src/core/`) | A changed result matters at |
|---|---|---|
| Combat and its rerolls | `battle.roll_round:1635`, `_reroll_misses:1628`, `battle_rerolls.py:188,287` | the unit's combat value |
| Crown of Thalnos dice (PAX) | `battle._roll_thalnos:1810` | 5 |
| Anti-Fighter Barrage | `battle.resolve_afb:915` | the ability's value |
| Space Cannon and reroll | `space_cannon.roll_cannon:628`, `reroll_entries:1413` | the ability's value |
| Bombardment | `invasion_bombard.bombard:367`, `combat_bombardment.py:123,199` | the ability's value |
| Gravity rift | `movement.roll_rift_exit:703`, `_resolve_rift_losses:775` | 4 |
| Breakthrough (The Fracture) | `fracture.roll_for_fracture:412` | 1 and 10 |
| The Silver Flame, official and PAX | `hooks/relics_actions.py:547`, `hooks/relics_pax_b.py:1556` | 10 |
| Metali Void Armaments (PAX) | `hooks/relics_pax_b.py:1718` | 3 |
| Plague, Courageous to the End, Tactical Bombardment (PAX) | `hooks/action_cards_units.py:353`, `hooks/reactions_combat.py:928`, `hooks/action_cards_economy.py:318,389` | 6; combat value; ability's value |
| Ixthian Artifact | `hooks/agendas_directives.py:254` | 6, PAX 7 |
| Infantry II, Spec Ops II, Letani Warrior II | `hooks/technologies_passive.py:178` | 6, 5, 6 |
| Ambush, Deorbit Barrage, Dimensional Anchor, Apollo | `hooks/factions/mentak.py:167`, `saar.py:1064`, `cabal.py:418`, `bastion.py:742` | combat value; 4; 4; combat value |

- **Asking**: any player's roll, neutral units included; card ready; +1 or -1 changes the outcome of at least one die. The card is public, so asking reveals nothing. Time: solo none, network 20 s, in combat 10 s.
- **Declining**: "Not now" and "Don't ask until the end of this combat". The Silver Flame and gravity rifts always ask.
- **The way to ask**: the pending choice is an ordinary decision (offer) with the die and the change as options and the outcome in words ("3 to 4: your Cruiser survives"), so that it works in the existing decision window at once. T-0893 adds
  the choice on the 3D table.
- Several rolls in one step (many ships in a rift, many infantry): one question for the whole batch, then the effects.
- Undo and replay: the same seed gives the same dice; asking takes nothing from the RNG stream.
- PAX readies the relic at the end of the turn and may be used on the dice of the Crown.

## Steps

1. `docs/rules/R59.md:20,35,46` (The Silver Flame always brings in The Fracture; Heart on every roll), `docs/rules/R53.md:299,301` (PAX Tactical Bombardment gets Assail's +1, the code already does it). Rules first.
2. `src/core/dice.py` or `+src/core/roll_step.py`: roll, rerolls, Heart, effect. The rest of the effect is stored as data in `game_state.py`, not as a function, so a save in the middle loads. Commit 1: this and the combat rows.
3. The remaining rows, in groups with their tests. Commit 2: abilities of units; commit 3: movement, cards, relics, agenda, technologies, factions.
4. `src/engine/{legal_components,actions_components}.py`: bots use Heart on every kind of roll; a bot that profits from the change takes it.
5. Activity: who changed which die from what to what (`src/core/activity.py`, `describeActivity.tsx`, `tests/test_activity.py`).
6. `+tests/test_heart_of_ixth.py`: one test per row, `+tests/test_roll_step_guard.py`: finds every draw of a d10 in `src/core` that goes around the shared step (shuffles and card draws are not dice).

## Done when

- Each row has a test in which the change alters the outcome, and one in which nobody is asked because it cannot.
- Without the relic in play every roll behaves and costs exactly as before; the seeds of existing tests give the same dice.
- A save written while the question is open loads and goes on. Undo out of the question works or refuses for the dice reason.
- No stall: `uv run python -m tests.engine.fuzz` style short runs with the relic given to a bot end without a hanging question; the exact command is in `## Result`.
- The guard fails when a new `randint(1, DIE_SIDES)` appears outside the step.

## QA

```bash
uv run pytest -q tests/test_heart_of_ixth.py tests/test_roll_step_guard.py tests/test_pax_relics_a.py tests/test_pax_relics_b.py tests/rulings_general/test_rulings_relics.py tests/test_battle.py tests/test_activity.py tests/engine/test_parity_components.py
uv run pytest -q -n auto --dist worksteal
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/offers src/domains/battle src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- Choosing a die on the 3D table (T-0893).
- Other relics or cards that change dice; new dice animations.
