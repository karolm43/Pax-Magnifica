---
id: T-0902
title: Auto pays without waste, and the technology view knows every symbol you have
status: open
owner: builder
scope: mixed
created: 2026-12-24
---

## Goal

"Auto" in a production, a research or an objective exhausts the planets that lose the least: a Dreadnought for 4 is paid with 2 + 2 or 3 + 1, not with
3 + 3. The technology screen gets the data to say how many symbols of each colour the player has and where each one comes from.

## Context

- **Found on 2026-12-24** on the save `sgrant` (production from Freelancers): for the cost 4 Auto picks Bereg (3) and Lirta IV (3), "Paying 6 of 4 needed,
  2 surplus is lost", with 2, 2, 2, 1 and 1 also ready.
- Freelancers itself is right and stays: `production.pay_value` (`src/core/production.py:280`) takes the higher of resources and influence (`docs/rules/R46.md` X7).
  The user confirmed on 2026-12-24 that their report about it was a misreading of the card.
- **Auto today** takes the largest planets first and then drops the unnecessary ones. That is not the smallest loss. The same idea stands in:
  `src/core/production.py:1662` (`auto_pay`, used when no payment is sent, also by the bot), `frontend/src/domains/production/productionMath.ts:180` and
  `frontend/src/domains/technology/techModel.ts:417` (both `autoPay`; the second one also serves `strategy/PromptParts.tsx:134` and `offers/DecisionFields.tsx:461`).
  `src/core/objective_payment.py` `_pick_planets` is a different greedy with the same flaw.
- The order of preference stays: planets first, trade goods only for what the ready planets cannot cover (`docs/rules/R33.md`, "REAL payment").
- Excess is lost (`docs/rules/R33.md` 33.2). One trade good may be worth more than 1 (Mirror Computing), and values may be 0.
- **Technology symbols.** `research_view` (`src/core/strategy_cards/technology.py:169`) sends `owned_colors` (technologies only) and the specialties of READY planets.
  Not sent: `technology.virtual_prerequisites` (`src/core/technology.py:245`: Yin commander Brother Omar, PAX Quantumcore) and the planets with a specialty that are exhausted now.
  `technology.missing_prerequisites` already counts all of it correctly; no rule changes here.
- `owned_colors` keeps its meaning: objectives and tests read it as the number of technologies.
- Psychoarchaeology lets exhausted planets give their specialty (`POINT_TECHNOLOGY_SPECIALTY_FREE`): such a planet counts as usable.

## Steps

1. `src/core/payment.py`: one function that picks planets for a cost with the smallest loss; equal loss: fewer planets, then a stable order. `src/core/production.py`
   `auto_pay` and `src/core/objective_payment.py` `_pick_planets` use it.
2. `+frontend/src/utils/pickPlanets.ts` (+ `+frontend/src/utils/pickPlanets.test.ts`): the same choice once in the front end; both `autoPay` functions use it.
3. `docs/rules/R33.md`: the sentence about `auto_pay` follows the code.
4. `src/core/strategy_cards/technology.py`: the view lists the sources of symbols per colour: technologies, planets with a specialty (one entry per specialty, with
   "usable now" or exhausted), other effects with the name of their component. `frontend/src/domains/technology/techModel.ts`: the type and the parser, with an empty default.
5. Tests: `tests/test_production.py` (cost 4 from 3, 3, 2, 2, 1 loses nothing), `tests/test_objective_progress.py` or the objective payment tests, `tests/factions/test_yin.py`
   (Brother Omar among the sources), a planet with two specialties, an exhausted one, Psychoarchaeology.

## Done when

- For the same planets and cost, back end and front end lose the same amount, and no other choice of planets loses less; a test compares with all subsets of a small set.
- Auto still spends no trade good while ready planets can pay the whole cost.
- A production from Freelancers with one ready planet 0/3 pays a cost of 3 with it, by hand and with Auto.
- The view of a player with Brother Omar, a ready and an exhausted specialty planet names all three sources; `owned_colors` is unchanged.
- `## Result` says that the backend needs a restart.

## QA

```bash
uv run pytest -q tests/test_production.py tests/test_objective_progress.py tests/test_exploration.py tests/factions/test_yin.py tests/rulings_general/test_rulings_tech.py tests/rulings_general/test_rulings_economy.py tests/engine/test_greedy_positions.py tests/test_tickets.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/production src/domains/technology src/utils
npx vitest --run src/domains/production src/domains/technology src/domains/strategy src/domains/offers src/utils
```

## Out of scope

- How the technology screen looks (T-0878 `### Round 2`) and the production window (accepted). Do not touch `TechnologyOverlay*` or `ProductionPanelBody*`.
- Auto of the Empyrean payment (`docs/rules/R62.md` 62.20 describes its own order), weights of the bot.
