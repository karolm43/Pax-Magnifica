---
id: T-0916
title: Older payment faults found while reviewing T-0913
status: open
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

What the game offers can be paid, and what can be paid is offered, also in the places T-0913 left out. Trade goods asked for as such are never offered to a player who has only commodities.

## Context

Found by reading the code (reviews of T-0913), not in play: confirm each one with a failing test first. The mechanism is in T-0913 (`## Result`) and `docs/rules/R62.md` 62.8, 62.25: `payment.can_pay`, `spend_forms`, `offer_inputs.covers_payments`.

1. Expedition window: `PaymentOptions` in `src/api/routers/thunders_edge.py:41` has no trade good value, so Mirror Computing counts as 1. Pattern: `src/api/routers/invasion.py:128`. Asking for trade goods as such stays as it is.
2. Indoctrination (Yin): the payment follows the cheapest unit, the effect charges the chosen one (`factions/yin.py:275`). Pattern: one payment block per cost, as Dynamo in `factions/empyrean.py`.
3. Munitions Reserves (`factions/letnev.py:163`), the unlock of Suffi An (`factions/keleres.py:653`) and The Sowing (`factions/firmament.py:1369`) pass their condition with lent commodities and are then refused.
4. Reveal Prototype ignores the Doctor Sucaban discount in its gate (`hooks/reactions_combat.py:710`); `hooks/frontier_cards.py:50` does it right.
5. Lazax Gate Folding PAX is offered when its 6 influence cannot be paid (`factions/winnu.py:493`).
6. Malevolency cannot be played with lent commodities only, although its form takes them (`factions/firmament.py:1629`, `src/core/promissory_play.py:397`).
7. Titan Prototype reads raw trade goods (`hooks/relics_actions.py:646`) and technology abilities are not wrapped by `spend_forms` (`rules_hooks.register_ability_inputs`): lent commodities are never offered there.
8. A mandatory offer with nothing payable leaves a bot with an answer the engine refuses (`src/engine/legal.py` `_offers`). Find out whether a real card can reach this; if none can, say so and change nothing.

## Steps

1. Risk cases first in `## Result`: which of the eight are real, each with its failing test.
2. Check the card text in `assets/` and `docs/rules_tirules/` for 3, 5, 6 and 7 before changing anything. A rule without a source: `status: blocked`, `## Question`.
3. Fix the real ones with the central functions; remove the matching exceptions (`_NO_LENDING`, `_UNGATED`) in `tests/test_payment_everywhere.py`.

## Done when

- Each real fault has a test that failed before the fix; the others are named in `## Result` with the reason.
- Without Mirror Computing and lent commodities nothing changes, except 2, 4 and 5.
- `## Result` has `### Anti-vacuity`.

## QA

```bash
uv run pytest -q -n 4 tests/test_payment_everywhere.py tests/test_offer_inputs_structure.py tests/test_central_points.py tests/test_tickets.py tests/factions/test_yin.py tests/factions/test_letnev.py tests/factions/test_keleres.py tests/factions/test_firmament.py tests/factions/test_winnu.py
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Everything T-0913 already settled.
- The look of the payment window.
