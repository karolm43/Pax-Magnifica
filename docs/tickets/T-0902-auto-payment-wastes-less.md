---
id: T-0902
title: Auto pays without waste, and the technology view knows every symbol you have
status: done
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

## Result

**Backend restart needed** — the running server must be restarted to pick up the new
`payment.pick_planets` and the `symbol_sources` field in `research_view`.

Changed files:

- `src/core/payment.py`: ONE central `pick_planets(values, need)` — exact subset-sum DP over the
  total value (fast for ~20 ready planets, no walk over all subsets): smallest surplus, then
  fewest planets, then lexicographically smallest planet-id list; zero-value planets are never
  picked; when the positive planets cannot reach `need`, all of them are returned (TG cover the
  rest at the caller's `trade_good_value`).
- `src/core/production.py`: `auto_pay` uses `pick_planets` (planets first, TG only for the
  remainder); `pay_value` (Freelancers: higher of resources/influence) untouched.
- `src/core/objective_payment.py`: `_pick_planets` delegates to `pick_planets`.
- `frontend/src/utils/pickPlanets.ts` (new) + `pickPlanets.test.ts` (new): the same choice once
  in the front end, identical tie-breaks; both `autoPay` functions use it
  (`productionMath.ts`, `techModel.ts`).
- `docs/rules/R33.md`: the `auto_pay` sentence now describes the least-loss pick.
- `src/core/strategy_cards/technology.py`: `research_view` sends `symbol_sources` per colour —
  technologies, planets with a specialty (one entry per specialty, `usable` false when exhausted
  unless Psychoarchaeology applies), and other effects granting virtual prerequisites (Brother
  Omar, the PAX Quantumcore) named after their component. `owned_colors` is unchanged (technologies
  only). `frontend/src/domains/technology/techModel.ts`: `SymbolSource` type, parser with an empty
  default for old/missing payloads, and `afterFirstResearch` updates the sources.
- Neighbours required by the change: `frontend/src/domains/offers/TechPickField.tsx` (one new
  empty field in its `ResearchOptions` literal) and
  `frontend/src/domains/production/ProductionPanelBody.test.tsx` (its payment test encoded the old
  greedy pick — Jord 4 over Lisis 2 for a cost of 2 — now expects the exact-fit Lisis; the
  component itself was not touched).
- Tests: `tests/test_production.py` (brute-force all-subsets comparison for `pick_planets`,
  cost 4 from 3/3/2/2/1 through `auto_pay`, Freelancers 0/3 planet by hand and Auto),
  `tests/test_objective_progress.py` (Monument 8 from 5/5/4/4/1 pays 4+4; Mirror Computing TG
  top-up), `tests/factions/test_yin.py` (Brother Omar among the sources, ready + exhausted
  specialty planets, a two-specialty planet, Psychoarchaeology making the exhausted one usable,
  `owned_colors` unchanged), `productionMath.test.ts`, `techModel.test.ts` (incl. the
  missing-`symbol_sources` default).

QA (run targeted first, then the ticket list once at the end):

- `uv run pytest -q tests/test_production.py tests/test_objective_progress.py tests/test_exploration.py tests/factions/test_yin.py tests/rulings_general/test_rulings_tech.py tests/rulings_general/test_rulings_economy.py tests/engine/test_greedy_positions.py tests/test_tickets.py` → **284 passed**.
- `uv run ruff check src tests` → all checks passed.
- `uv run mypy src tests` → Success, no issues in 902 source files.
- `npx tsc --noEmit -p tsconfig.app.json` → clean.
- `npx eslint src/domains/production src/domains/technology src/utils` → clean.
- `npx vitest --run src/domains/production src/domains/technology src/domains/strategy src/domains/offers src/utils` → **48 files, 329 tests passed**.
- No Playwright run (per test budget), no full pytest suite.

### Anti-vacuity

Each fix was temporarily edited out (never with git), the new tests ran red, then the edit was
put back and the tests ran green:

- Python picker: a temporary largest-first greedy early-return in `payment.pick_planets` →
  `test_pick_planets_matches_all_subsets[values0-4]`, `test_auto_pay_cost_4_loses_nothing` and
  `test_auto_payment_objective_loses_nothing` failed (3 failed, e.g.
  `assert ['0.0.0', 'thundersedge'] == ['acheron', 'ahkcreuxx']` at
  `tests/test_objective_progress.py:313`). Restored by edit → green (127 passed on the three
  targeted files, 284 on the ticket list).
- Symbol sources: removing the `symbol_sources` entry from `research_view` →
  `test_research_view_lists_every_symbol_source` failed with `KeyError: 'symbol_sources'`
  (`tests/factions/test_yin.py:436`). Restored by edit → green.
- TypeScript picker: a temporary greedy early-return in `pickPlanets.ts` → 4 tests failed across
  `pickPlanets.test.ts`, `productionMath.test.ts`, `techModel.test.ts` (e.g. expected planets
  `["a", "e"]`, got `["a", "b"]` at `techModel.test.ts:102`). Restored by edit → green
  (329 passed).

### Attempt 2 (rework round 1)

**Backend restart needed** (again: `payment.pick_payment` and the exploration payment changed).

1. **Mirror Computing fixed, one place per side.** New `payment.pick_payment(values, need,
   trade_goods, tg_value) -> (planets, trade_goods_spent)` and its mirror `pickPayment` in
   `frontend/src/utils/pickPlanets.ts`. When the positive planets cannot cover the cost, the
   smallest trade-good count closing the gap is spent (never more) and the planets are re-picked
   for `need - spent * tg_value` (5+2+1 vs cost 9 at worth 2 → 5+2 + 1 TG); when even all trade
   goods do not suffice, everything is returned (all positive planets + all trade goods) for the
   caller to reject. Production `auto_pay`, objective `auto_payment` and paid exploration all
   use it; both front-end `autoPay`s are now thin adapters over `pickPayment` (the `tgValue > 0`
   guard is gone — the backend value is at least 1). Tests on both sides compare against all
   subsets at worth 2 (same trade-good count, no subset loses less) plus the worked example.
2. **Dead tie-break removed** in both pickers: `dp` holds one subset per total, so the answer is
   simply the smallest total ≥ need; subtotals already reaching `need` are never extended.
3. `pickPlanets.test.ts` 20-planet test now expects exactly 13;
   `test_objective_progress.py` Mirror test compares sorted ids (and now uses 5/1/1 so the
   re-pick keeps a planet ready).
4. `src/core/exploration.py` `_payment_plan` uses `pick_payment`; new
   `test_paid_exploration_cost_picks_only_the_influence_one` (Preservation of Historical Sites,
   cost 1 with influence 0/0/1 exhausts only the 1).
5. Old-behaviour texts fixed: `docs/rules/R30.md:139`, `src/core/payment.py` module docstring,
   `DecisionFields.tsx` Auto comment.
6. Cleanup: the `_pick_planets` wrapper in `objective_payment.py` is dropped (inline
   `pick_payment`); the two front-end `autoPay`s share `pickPayment`.
7. `_symbol_sources` takes `usable` from `technology.specialty_skip_options` membership instead
   of re-deciding exhaustion. Tests: per colour, effect entries equal
   `technology.virtual_prerequisites` — Brother Omar (`test_yin.py`) and the PAX Quantumcore
   (`test_relics.py::test_pax_quantumcore_symbol_sources_match_virtual_prerequisites`); the
   Quantumcore's second colour is one effect entry and `owned_colors` still counts 1.

QA: ticket list plus `tests/test_pax_agendas_4.py tests/test_relics.py
tests/test_offer_inputs_structure.py tests/factions/test_rulings_mentak.py` → **587 passed**;
`ruff check src tests` clean; `mypy src tests` clean (902 files); `tsc` clean; `eslint
src/domains/production src/domains/technology src/utils` clean (plus the touched
`DecisionFields.tsx`); vitest → **48 files, 331 tests passed**. No Playwright, no full suite.

Anti-vacuity (points 1 and 4; edit out → red → restore by editing, never git):

- Point 1 (Python): temporarily returning all positive planets in `pick_payment`'s insufficient
  branch → `test_pick_payment_mirror_example`, two
  `test_pick_payment_worth_two_matches_all_subsets` cases and
  `test_auto_payment_objective_tg_top_up_mirror_computing` failed (4 failed, e.g.
  `assert 3 == 2` planets at `tests/test_objective_progress.py:335`). Restored → green.
- Point 1 (TypeScript): the same temporary revert in `pickPayment` → 2 failed in
  `pickPlanets.test.ts` (the Mirror example and the brute-force comparison). Restored → green.
- Point 4: temporarily restoring the old smallest-first walk in `_payment_plan` →
  `test_paid_exploration_cost_picks_only_the_influence_one` failed
  (`Extra items in the left set: '0.0.0', 'abaddon'` — the two 0-influence planets were
  exhausted too). Restored → green.

### Attempt 2, last points

R51 Preservation payment now reads "ready influence planets that lose the least
(`payment.pick_payment`), then trade goods"; R33's `auto_pay` reference is `pick_payment`.
`pick_payment`/`pickPayment` collapsed to the one-path form (gap → spent → `pick_planets` for
the remainder; `pick_planets` already returns `[]` for need ≤ 0 and all positive planets when
short) — same results, no test expectation changed — and the impossible Infinity check in
`pickPlanets.ts` dropped. New tests: exhausted two-specialty planet listed twice, not usable,
usable with Psychoarchaeology (`test_yin.py`); paid exploration with a trade good worth 2 —
cultural cost 2 with a 1-influence planet spends one Mirror Computing trade good and exhausts
no planet (`test_exploration.py`). QA: pytest list 177 passed; ruff/mypy on touched files clean;
tsc/eslint clean; vitest (utils+production+technology) 137 passed. Backend restart still needed.

### Orchestrator close (2026-12-24)

- Reviews (both Opus): `reviewer` CHANGES_REQUESTED, then APPROVE; `ponytail-reviewer` CHANGES_REQUESTED twice, the second time for one line in R51 only. The orchestrator checked
  the last small points in the diff. The first review found the wasted planet with a trade good worth 2.
- QA, once: the ticket's pytest list plus `test_pax_agendas_4`, `test_relics`, `test_offer_inputs_structure`, `test_rulings_mentak` -> 589 passed; `ruff` and `mypy` on `src tests` clean; `tsc`, `eslint` clean;
  vitest 331 passed.
- Left for a new ticket (backlog in `QUEUE.md`): the other largest-first pickers, `mixed_spend_plan`, Psychoarchaeology in the second research.
