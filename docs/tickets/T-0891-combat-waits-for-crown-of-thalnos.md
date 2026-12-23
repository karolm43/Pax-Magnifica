---
id: T-0891
title: Combat waits for the owner of The Crown of Thalnos before hits are assigned
status: open
owner: builder
scope: mixed
created: 2026-12-23
---

## Goal

The owner of The Crown of Thalnos always gets the chance to reroll. Today the chance is gone as soon as the first player assigns hits, and the game never asks.

## Context

- Spec: `docs/plans/reaction-windows.md` section 5. User decision 2026-12-23. Rulings: `docs/rules_tirules/C_relics.md:31-35`, `R_rerolls.md:10-12`, order with The Thundarian `F_nomad.md:62-64`.
- Official card: rerolls the owner's own combat dice with +1, before other abilities; units whose reroll makes no hit are destroyed at the end of the Roll Dice step. Not Anti-Fighter Barrage, Space Cannon or Bombardment.
- **PAX card is another card**: it rolls its own dice (`battle._roll_thalnos`, `src/core/battle.py:1810`) and rerolls nothing (`docs/rules_pax/C_relics.md:239`). Nothing waits there.
- Today: permission in `src/core/hooks/relics_combat.py:144`, reroll in `battle_rerolls.reroll_with_relic:258`, guard `_require_dice_window:60`, buttons in `frontend/src/domains/battle/BattleRelicTools.tsx:200-227`. Proven on the live engine: after
  the first assignment the tool is gone, there was no pause and `has_playable_reaction` was false.
- The relic is public, so waiting reveals nothing. The table sees who it waits for.
- Wait only when the card is usable **and** a reroll can change something: an owner's die that missed can still hit with +1, or the owner may want to reroll. If every die of the owner already hits, there is no wait.
- Time: network at most 10 s, solo none. After the time, or "Keep the dice", the combat goes on.
- Bots already choose (`src/engine/legal_components.py:400-426`); they answer at once.
- A stalled combat is the worst result: check stalemate detection, automatic hit assignment (`src/core/combat_auto_assign.py`), Fire Team, Munitions Reserves and War Funding in the same step.

## Steps

1. `docs/rules/R59.md`: the wait, source "user decision 2026-12-23".
2. `src/core/battle_rerolls.py`, `src/core/battle.py`, `src/core/game_state.py`: one public state "waiting for the owner's reroll" between the roll and the first assignment, with a deadline settled in
   `StateService.settle_due`. Build it so that T-0892 can use the same place for Heart of Ixth, after all rerolls.
3. `src/api/routers/battle.py`: "Keep the dice", with an actor.
4. `BattleRelicTools.tsx`, `BattleCenter.tsx`, `battleStatus.ts`: the button, the waiting line for the others, no assigning before it.
5. Tests: core, API flow, bot parity, frontend by role.

## Done when

- Space and ground combat stop before the first assignment for both attacker and defender as owner; reroll or "Keep the dice" continues.
- No wait: relic not owned, all dice hit, PAX card, Anti-Fighter Barrage, Space Cannon, Bombardment.
- An owner who does nothing holds the network game for at most 10 s; a bot owner for no time.
- The Thundarian used after the Crown behaves as `F_nomad.md:64` says.

## QA

```bash
uv run pytest -q tests/test_battle.py tests/rulings_general/test_rulings_relics.py tests/test_pax_relics_b.py tests/test_combat_auto_assign.py tests/engine/test_parity_components.py tests/test_actor_guard.py
uv run pytest -q -n auto --dist worksteal
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/battle
```

## Out of scope

- Heart of Ixth (T-0892). New graphics.
