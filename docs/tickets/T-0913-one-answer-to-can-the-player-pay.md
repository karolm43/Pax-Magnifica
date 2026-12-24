---
id: T-0913
title: One answer to "can the player pay" - Mirror Computing and commodities counted the same everywhere
status: open
owner: builder
scope: mixed
created: 2026-12-24
---

## Goal

A player with Mirror Computing, whose trade good is worth 2 resources or influence, can play every card and ability they can really pay for, and Auto never spends more trade
goods than needed. A payment that may use commodities as trade goods has a default answer the engine accepts.

## Context

- The value has one central place: `src/core/payment.py` `trade_good_value`; `pick_payment` and `validate_payment` use it. Many gates add the raw number of trade goods instead, so a payable
  card looks too expensive. Found by the reviews of T-0910 and by T-0912 (`docs/audit/hidden_bugs/REPORT.md`, rows C-2, C-3, S-1).
- Rule: card text of Mirror Computing (`mc`) in `assets/data/technologies/pok.json`; exception in `docs/rules_tirules/F_mentak.md:41`: an effect that asks for trade goods as such (not for resources or
  influence) still counts trade goods. `docs/rules/R43.md` 43.1a, `docs/rules/R62.md` 62.9.
- Known gates: `src/core/payment.py` `can_pay`; `src/core/hooks/frontier_cards.py` `can_pay`; `src/core/hooks/reactions_combat.py` `_can_pay`; `src/core/hooks/{action_card_inputs,action_card_inputs_economy,action_card_inputs_board}.py`;
  `src/core/hooks/factions/{yin,sol,saar,empyrean,letnev,keleres}.py`; `src/core/hooks/relics_actions.py`. Forms that build a payment without `trade_good_value`: every direct call of `payment_planets` and `as_payment`.
- Commodities as trade goods: `src/core/spend_forms.py` copies the strict `minimal` into the loose form and `src/core/offer_inputs.py` `_number_max` always takes `baseMax`, so the default answer can pay too little or be
  over the limit.
- Browser: `frontend/src/api/useActionCard.ts` and `frontend/src/domains/offers/DecisionFields.tsx` count a trade good as 1; the backend already sends `tradeGoodValue`.
- Guard to extend: `tests/test_central_points.py` (`_payment_pick_loops` and its self-test).

## Steps

1. Write the risk cases into `## Result` first: every place of `spendable_trade_goods` and `affordable_trade_goods` in `src/`, each marked as payment of resources or influence, or as trade goods as such.
2. `src/core/payment.py`: `can_pay` counts with `trade_good_value`; every gate of the first kind uses it instead of its own sum.
3. Every form of the first kind passes the player's trade good value.
4. `src/core/spend_forms.py`, `src/core/offer_inputs.py`: the default answer with commodities as trade goods is accepted by `validate_params` and pays the cost, or is not offered.
5. `frontend/src/api/useActionCard.ts`, `frontend/src/domains/offers/DecisionFields.tsx`: gate, sum and Auto use `tradeGoodValue` (1 when absent).
6. `tests/test_central_points.py`: a guard that finds a sum of ready planets and raw trade goods outside `src/core/payment.py`.
7. `+tests/test_payment_everywhere.py`: a walk over every payment form of the first kind with Mirror Computing on and off: playable exactly when the engine accepts a payment, the default answer is accepted and
   wastes no trade good. The two `xfail` tests C-2 and C-3 in `tests/test_hidden_bugs_found.py` become normal tests.

## Done when

- Enigmatic Device, Reveal Prototype, Impersonation, Plagiarize and Pirate Fleet are playable with exactly enough under Mirror Computing, and not with one less.
- Effects that ask for trade goods as such did not change; a test names at least three.
- The payment window shows the same sum as the engine, with and without Mirror Computing.
- Bots use the same gates; no illegal move is offered.
- `## Result` has `### Anti-vacuity` for steps 2, 4, 5 and 6.

## QA

```bash
uv run pytest -q -n 4 tests/test_payment_everywhere.py tests/test_central_points.py tests/test_hidden_bugs_found.py tests/test_offer_inputs_structure.py tests/test_frontier_cards.py tests/test_reactions_misc.py tests/factions tests/engine/test_legal_choices.py tests/engine/test_parity_components.py tests/test_tickets.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/api src/domains/offers
npx vitest --run src/api src/domains/offers
```

## Out of scope

- Prices of cards, the order in which planets are picked, votes in the agenda phase.
- The look of the payment window.
