---
id: T-0913
title: One answer to "can the player pay" - Mirror Computing and commodities counted the same everywhere
status: done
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
  influence) still counts trade goods. `docs/rules/R43.md` 43.1a, `docs/rules/R62.md` 62.8.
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

## Result

### Call table (step 1, written before code; line numbers are those of attempt 3)

Mirror Computing card text (`assets/data/technologies/pok.json`, `mc`): "When you spend trade
goods, each trade good is worth 2 resources or influence instead of 1." Exception
(`docs/rules_tirules/F_mentak.md:41`): an effect that specifically requires trade goods spent
counts trade goods as pieces. "Pieces" below = the count itself is the limit/quantity (correct
raw); "value" = must multiply by `payment.trade_good_value`.

Resources-or-influence, WRONG raw sum (fixed):
- `src/core/payment.py:255` `can_pay` — generic resources/influence cost; `validate_payment`
  already multiplies. Fix: `* trade_good_value`.
- `src/core/hooks/frontier_cards.py:54` — Enigmatic Device "spend 6 resource"
  (`assets/data/explores/explores.json`). Fix in gate.
- `src/core/hooks/reactions_combat.py:715` — Reveal Prototype "Spend 4 resources"
  (`assets/data/action_cards/action_cards.json`). Fix.
- `src/core/hooks/action_card_inputs.py:291` — Impersonation "Spend 3 influence" (assets ibid.);
  `:301 as_payment` carried no value. Fix both.
- `src/core/hooks/action_card_inputs_economy.py:129` — Plagiarize "Spend 5 influence" (assets
  ibid.); `:143 as_payment` no value. Fix both.
- `src/core/hooks/action_card_inputs_board.py:152` — Pirate Fleet "Spend 3 resources"
  (`assets/data/action_cards/te_actioncards.json`); `:156 as_payment` no value. Fix both.
- `src/core/hooks/factions/yin.py:232` — Indoctrination influence funds; `:278 payment_planets`
  no value. Fix both.
- `src/core/hooks/factions/sol.py:201` — Orbital Drop DEPLOY resources `_funds`; inputs already
  go through `payment.payment_inputs`. Fix gate.
- `src/core/hooks/factions/empyrean.py:632` — Dynamo "spend 2 influence" per repair (`:717`
  docstring); `:705 payment_planets` no value. Fix both (`:668` already `pick_payment` worth).
- `src/core/hooks/factions/letnev.py:316` — Dunlain Reaper DEPLOY "spend 2 resources" (`:339`);
  inputs via `payment_inputs`. Fix gate.
- `src/core/hooks/relics_actions.py:642` — Titan structure "3 resources" per-player payment;
  `as_payment` no value, and the payer is `pid`, not the decider. Fix with `pid`'s value.
- `src/core/hooks/factions/saar.py:1057` — Deorbit Barrage "spend any amount of resources"
  (`:1067`); `payment_planets` no value. Fix.

Resources-or-influence, already correct (pieces used as a count, value applied where summed):
`payment.py:178,228,236` (validate/`payment_inputs` with worth, auto `ceil` at worth);
`exploration.py:174-176`, `expeditions.py:150-168` (fiveRes/fiveInf, `pick_payment` worth);
`objective_payment.py:165,180-182,287,293,445`; `objective_progress.py:319` pieces with callers
`:633,750,756` multiplying; `production.py:727,1668-1674,1696-1701`;
`technology.py:592-594` (`* trade_good_value`); `strategy_cards/leadership.py:131` and
`strategy_cards/technology.py:376-379` (view `trade_good_value`);
`hooks/agendas_pax.py:839` (probe offers the piece count; `plan_research` validates the value);
`engine/legal.py:167-170`, `engine/legal_tactical.py:1258`,
`engine/legal_strategy.py:134,322` (all `pick_payment`/view worth);
`hooks/factions/keleres.py:184` (`* trade_good_value`).
Number-input maxima at yin `:274`, saar `:1052`, empyrean `:698`, impersonation/plagiarize/
pirate `:317/:128/:151` are piece limits — correct as counts; only their payment markers lacked
the value.

Trade goods as such, correct raw (unchanged; tests name the first three):
- `src/core/hooks/factions/letnev.py:163` — Munitions Reserves "spend 2 trade goods to re-roll"
  (`:174`).
- `src/core/hooks/action_cards_board.py:268` — Mercenary Contract "Spend 2 trade goods"
  (`assets/data/action_cards/te_actioncards.json`).
- `src/core/hooks/factions/keleres.py:651` — Suffi An "Spend 1 trade good after you play an
  action card" (`:663`).
- `src/core/hooks/factions/saar.py:853` — Scavenger Zeta DEPLOY needs 1 trade good (`:854`).
- `src/core/hooks/factions/deepwrought.py:1069` — Visionaria Select join cost in trade goods
  (`:1075` "3 trade goods and a note").
- `src/core/research_offer.py:64` — Focused Research is trade-goods-only; `technology.pay_research`
  (`technology.py:1590`) forces pieces = cost.
- `src/core/expeditions.py:170,222` — the `tradeGoods` expedition slice costs trade goods.
- `src/core/hooks/factions/hacan.py:397,408` (Gila: spend TG, 2 votes each) and `:497,522`
  (Kenara: 1 TG per die); `hooks/reactions_agenda.py:943,945,1161` (Bribery: TG per vote);
  `core/agenda_phase.py:453` (TG as votes) — vote effects, pieces; agenda votes are out of scope.
- `src/core/hooks/factions/firmament.py:1369` — CORRECTION (attempt 2): The Sowing PLACES trade
  goods on its card ("place up to 3 of your trade goods on this card", `:1385`): neither a
  resources/influence payment nor a trade-goods SPEND. Its gate at `:1369` reads
  `spendable_trade_goods > 0` (in the wrapped potential scope that includes lendable
  commodities), while the inputs/effect use raw `trade_goods` pieces (`:1374,1380,1389`) -
  an inconsistency in the TG-as-such-conditions-counting-commodities backlog, unchanged here.
- `src/core/hooks/factions/keleres.py:1195` — Omniopiares: SEPARATE payments of 1 influence each;
  one trade good pays exactly one such payment however much it is worth (`:1193` ruling comment),
  so the raw count is correct.
- `src/core/economy.py:172-201` definitions; `src/api/routers/{thunders_edge,invasion}.py`
  pass the piece count into schemas (out of scope to change).

`payment_planets`/`as_payment` direct calls: `payment.py:236` already worth; the ones listed
under WRONG above lacked it. `technology.specialty_payment_planets` is not a payment marker.

### Risk cases (step 1, `docs/tickets/README.md` `### Wider checks`)

Tests must cover, for the named cards and generic gates: exactly enough (Mirror on: playable;
Mirror off with the same raw sum: not playable); one less (not playable); only trade goods (no
ready planets); no trade goods (planets alone); odd cost (Mirror worth 2 against cost 3/5:
Auto/minimal spends `ceil`, never one extra); Mirror Computing exhausted (tech exhausted — value
must still count: exhaustion does not remove the tech, `trade_good_value` reads ownership via
hook); Mirror lost/gained between offer and answer (form built without, answer validated with,
and vice versa — validation is at answer time); commodities allowed (Xander toggle: default
answer accepted by `validate_params`, pays the cost, spends no commodity when trade goods
suffice); two payments in a row; another player's payment (Titan: the payer `pid`, not the
decider, carries the value); save and load (payment marker survives a state round-trip — the
marker value is carried in the form inputs, not in `GameState`); bots (no illegal move offered:
`minimal_params` answers validate and pay).

### Changes

- Gates (step 2): `payment.can_pay`, `frontier_cards.can_pay`, `reactions_combat._can_pay`,
  Impersonation, Plagiarize, Pirate Fleet, Yin Indoctrination funds, Sol `_funds`, Empyrean
  `_funds`, Letnev Dunlain funds now multiply the trade-good count by `trade_good_value`.
- Forms (step 3): `as_payment`/`payment_planets` calls in Impersonation, Plagiarize, Pirate
  Fleet, Yin Indoctrination, Empyrean Dynamo, Saar Deorbit Barrage and Titan Prototype (the
  offered player's own value) now pass `trade_good_value`.
- Commodities default (step 4): `spend_forms._merge` no longer copies the strict `payment`
  marker over the loose form; `spend_forms.build` marks the toggle required when a payment is
  payable only with lent commodities; `offer_inputs._number_max` respects the answer's opt-in
  and `_apply_payments` opts in when only commodities cover the cost.
- Frontend (step 5): `useActionCard` gate and `DecisionFields` paid sum + Auto use
  `tradeGoodValue` (default 1 when absent).
- Guard (step 6): `tests/test_central_points.py` AST guard (`_raw_tg_sums_in_source`) finds a
  raw trade-good sum added to a ready-planet value sum outside `src/core/payment.py`, through
  attribute calls, direct imports and variable aliases; multiplied forms and separate-payment
  generator counts are not flagged (self-test included).
- Tests (step 7): new `tests/test_payment_everywhere.py` (36 tests after attempt 3: the walk, TG-as-such
  unchanged, commodities, exhausted/lost/gained Mirror, two payments, another player's
  payment, save/load round-trip); C-2/C-3 in `tests/test_hidden_bugs_found.py` are normal
  tests now; frontend tests in `useActionCard.test.ts` and `DecisionFields.test.tsx`.

### Anti-vacuity

- Step 2 (frontier gate reverted to the raw sum): `test_named_cards_exactly_enough_and_one_less`
  FAILED at `assert frontier_cards.can_pay(_state(trade_goods=2), REGISTRY, "p1") is True`
  (`assert False is True`, test_payment_everywhere.py:169); green after restoring.
- Step 2 (`payment.can_pay` reverted to the raw sum): `test_generic_gates_match_engine`
  FAILED (`assert payment.can_pay(...) is _engine_can(...)` -> `assert False is True`,
  exact-True and only_tg-True); green after restoring.
- Step 4 (`_number_max` forced back to `baseMax` always): `test_commodities_default_answer_accepted_and_pays`
  FAILED at `assert payment.validate_payment(...) >= 3` (`assert 0 >= 3` - the default answer
  paid nothing); green after restoring. (Disabling only the opt-in flip passed, because the
  toggle-aware limit is the load-bearing half - recorded here honestly.)
- Step 5 (frontend worth forced to 1 in `useActionCard.ts` and `DecisionFields.tsx`):
  vitest FAILED - `buildActionCardParams(mirror, ...)` ready assertion and DecisionFields
  `Paid 2 / 3` (received `Paid 1 / 3`); green after restoring (35/35 in the two files).
- Step 6 (frontier gate reverted, same run as step 2): `test_raw_trade_good_sum_tylko_w_centralnym_miejscu`
  FAILED naming `core/hooks/frontier_cards.py:52 dodaje surowe trade goods do sumy planet`;
  green after restoring.

All reverts were single-hunk edits to the files above, restored with the edit tool; no
git stash/checkout/reset used.

### QA

- `uv run pytest -q -n 4 <ticket list>`: 2433 passed, 1 xfailed (235 s). This run predates
  the final cosmetic ruff/mypy fixes in the two test files; after them
  `tests/test_payment_everywhere.py tests/test_central_points.py` reran green (29 passed).
- `uv run ruff check src tests`: all checks passed.
- `uv run mypy src tests`: success, no issues in 918 source files.
- `npx tsc --noEmit -p tsconfig.app.json`: clean. `npx eslint src/api src/domains/offers`: clean.
- `npx vitest --run src/api src/domains/offers`: 30 files, 211 tests passed.
- Skipped: none of the ticket's QA. The three known graphics-missing failures
  (`test_demo_map`, `test_ds_codex_mirror`) are outside this ticket's QA list and were not run.
- Note: no `graphify-out/graph.json` exists in this worktree, so the graph query was
  unavailable; the audit used grep over `src/` (every hit confirmed by reading the file).

### Attempt 2

Supersedes the attempt-1 `Changes` items it contradicts (line numbers are attempt-2).
Points 1, 5 and the Sucaban part of 9 are superseded by attempt 3.

1. `_merge` HEAD marker restored: `spend_forms._merge` again copies the strict `payment`
   marker over the loose form. Dynamo (`empyrean.py:702`, marker built from
   `dynamo_limit`/`_funds` at `:630-655`): two damaged units, strict funds for one repair,
   commodities for a second - the merged marker cost is 2 (strict), not 4, so the browser
   accepts the legal one-repair payment. `test_dynamo_marker_stays_strict_and_repairs_pay`
   (Mirror on/off): marker cost 2, repairs baseMax/max 1/2, engine accepts payments >=2
   (repairs=1) and >=4 (repairs=2, opted in). No real case for the attempt-1 change was
   demonstrated beyond this hypothetical, so nothing else was built on it.
2. Gates now call `payment.can_pay` (`payment.py:255`): Impersonation
   (`action_card_inputs.py:291`), Plagiarize (`action_card_inputs_economy.py:129`), Pirate
   Fleet (`action_card_inputs_board.py:152`), Sol DEPLOY (`sol.py:201` in `_deploy_ready`;
   `_funds` dropped), Letnev Dunlain (`letnev.py:316`), Yin Indoctrination
   (`yin.py:232` per-unit `can_pay` replacing the funds sum). `frontier_cards.py:46-56` and
   `reactions_combat.py:710-717` keep `affordable_trade_goods`: `can_pay` counts
   `spendable_trade_goods` in the CURRENT scope, but both are pre-play gates whose research
   payment (with its commodities opt-in) happens later - commented at both sites.
3. `offer_inputs._apply_payments`: the missing part goes through `payment.pick_payment`
   (planets first, trade goods only for the gap) - the same pick as the browser Auto
   (ready 3+1, cost 5, TG worth 2 -> planet 3 + 1 TG; `test_minimal_answer_uses_the_central_pick_for_planets`).
   `_assert_default_pays` now compares planets as well as trade goods. The dead re-check and
   the missing-part flip are removed; `_loose_max` is gone (limits go through `_number_max`,
   with a synthetic opt-in params where the loose limit is asked); `_opt_in_commodities`
   never overwrites an answer already given (`FLAG in params`, `"no"` included).
   `payment_planets(required=True)` minimal also uses `pick_payment` now.
4. `trade_good_value` is a required keyword of `payment_planets` and `as_payment`
   (`offer_inputs.py:946,990`); every src caller passes it, tests pass `=1` explicitly.
5. `_only_payable_with_commodities` (`spend_forms.py:90`) skips `when`/`exclusive` markers:
   one such branch payable only with commodities does not force the toggle on every answer
   (game `test_only_payable_toggle_not_forced_by_conditional_branch`). The missing-part flip
   in `_apply_payments` is therefore REMOVED as unreachable for a person-facing default:
   unconditional payable-only-with-commodities forms get a required toggle (minimal picks
   `yes`, `_number_max` is loose); conditional branches either are not selected by the
   minimal answer or the toggle was already answered `no` (never overwritten). The remaining
   `_opt_in_commodities` fires only for a prefilled `minimal` over the strict limit with NO
   toggle answer in params. The opt-in is never preselected for a person (toggle still
   starts unanswered/`no` in the UI).
6. Tests: `test_commodities_not_spent_when_trade_goods_suffice` now runs unconditionally in
   a state where the forms differ (TG baseMax 3 vs loose max 4, asserted); the strict-limit
   raises check in `test_commodities_default_answer_accepted_and_pays` is unconditional;
   `test_forms_builders_importable` deleted; round-trips are REAL pipelines:
   `test_save_and_load_real_open_offer` (Sol Orbital Drop -> Thunderbolt offer serialized,
   marker value 2 on the loaded offer, accepted with 2 TG) and
   `test_save_and_load_held_play_with_answer` (Pirate Fleet held play, facts amount 3 =
   1 + 1x2, released after load). Markers with Mirror on/off:
   `test_payment_markers_carry_mirror_value` (Dynamo, Indoctrination, Deorbit Barrage,
   `payment_inputs`).
7. Guard (`test_central_points.py`, `_raw_tg_sums_in_source`): also tracks planet sums and
   counts held in variables (plain/annotated), `worth = payment.trade_good_value(...)`
   variables (correct code, not flagged), and aliased imports
   (`from ... import spendable_trade_goods as ...`); one self-test snippet each.
8. Browser: `DecisionFields.tsx` Payment type is now
   `NonNullable<Extract<ActionCardInput, {kind:"multi"}>["payment"]>` and `PaymentField`
   passes `tradeGoodValue` to `PaymentTiles` (its stepper hint "1 trade good = 2 ...").
9. Same fault, two more places: `card_hold.py:537-564` announced amount now multiplies each
   payment's trade goods by its marker `tradeGoodValue` (test: held Pirate Fleet facts
   amount 3). Doctor Sucaban (`jolnar.py:587-606` `_refund`): card text (assets leaders
   `jolnaragent`: "reduce the resources spent by 1" per infantry) settles it - resources
   spent includes a trade good at its payment value, so spent and refunded trade goods both
   multiply by `payment.trade_good_value(state, target)` (`:598`); `docs/rules_tirules/F_jol_nar.md:45-47`
   says nothing about Mirror and was not needed. Test:
   `test_sucaban_refund_counts_mirror_trade_goods_at_value`.
10. Result corrections: firmament `:1369` marking corrected above (placement, not a spend);
    card_hold and jolnar lines added here and in the table below; raw `player.trade_goods`
    gates (pieces as limits, not value sums - correct as counts): firmament
    `:1374,1380,1389,1813`, `relics_actions.py:647` (Titan number max), `hacan.py:185,382`,
    `keleres.py:330,342`, `cooperative.py:859`, `agendas_pax.py:871,901`; Mirror Computing
    is RULES `docs/rules/R62.md` 62.8 (and R43 43.1a). Line numbers updated to attempt 2.

Backlog (unchanged, out of scope): Yin's payment for the chosen unit, the expedition
window, trade-goods-as-such conditions counting commodities (incl. firmament `:1369`),
the Reveal Prototype discount.

### Attempt 2 anti-vacuity

- Pt1 (`_merge` strict-marker copy disabled): `test_dynamo_marker_stays_strict_and_repairs_pay`
  FAILED at `assert marker["cost"] == 2` (`assert 4 == 2`, both Mirror params); green after restoring.
- Pt3 (`_apply_payments` reverted to the largest-first planet pick + ceil trade goods):
  `test_minimal_answer_uses_the_central_pick_for_planets` FAILED -
  `{'planets': ['p1', 'p3']} != {'planets': ['p3']}`; green after restoring.
- Pt5 (`_only_payable_with_commodities` when/exclusive skip disabled):
  `test_only_payable_toggle_not_forced_by_conditional_branch` FAILED -
  `assert ['yes'] == ['no', 'yes']` (toggle forced); green after restoring.
- Pt7 (frontier gate reverted to the raw sum): guard FAILED naming
  `core/hooks/frontier_cards.py:54 dodaje surowe trade goods do sumy planet`; green after restoring.

All reverts were single-hunk edits restored with the edit tool; no git stash/checkout/reset.

### Attempt 2 QA

- Ticket QA pytest list + `tests/test_card_hold.py` (factions already included):
  2517 passed, 1 xfailed. Targeted anti-vacuity reruns after restoring: 36 passed.
- `uv run ruff check src tests`: all checks passed. `uv run mypy src tests`: success (918 files).
- Frontend: `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint src/api src/domains/offers`
  clean; `npx vitest --run src/api src/domains/offers`: 30 files, 211 tests passed.
- Skipped: none.

### Attempt 3

1. **Default answer with lent commodities** (`offer_inputs.py:704` `minimal_params`). The answer is
   built with the toggle at "no"; when it does not pay (`covers_payments`, `:755`) it is built once
   more with "yes" and that one is returned if it pays. So the opt-in also works behind `when` and
   `exclusive`. A toggle already answered by the caller is never changed, and nothing is preselected
   for a person. Removed as dead: `_only_payable_with_commodities`, `_opt_in_commodities`, the
   `minimal` part of the marker and the `required=` parameter of `payment_inputs`/`payment_planets`.
2. **Payment marker** (`spend_forms.py:46` `_merge`). The loose marker is kept (Indoctrination paid
   only with commodities asked for 0 before). Dynamo (`empyrean.py:689`) has one payment block per
   number of repairs, so 1 repair asks for 2 and 2 repairs ask for 4. `_merge` matches fields by key
   AND condition, because forms repeat `planets`/`trade_goods` once per cost.
   Browser: an untouched number now counts as its default for the fields that depend on it
   (`useActionCard.ts` `activeInputs`), otherwise the payment for 1 repair would stay hidden.
3. **Doctor Sucaban** (`technology.py:1612`, `jolnar.py:597`). `last_research_payment` stores
   `trade_good_value`, what one trade good was worth in that payment: 1 for Focused Research, else
   `payment.trade_good_value` before the technology is gained. The field is a free dict; a save
   without the value counts 1.
4. **Tests.** `test_walk_reaches_every_form` finds every function in `src/core` that writes a payment
   marker (AST) and fails when the walk does not reach it.
   `test_default_answer_of_every_form_passes_the_effect` runs each form in both content sets, Mirror
   on and off, with 15 mixes of funds (planets, trade goods, commodities, mixed, none) through
   `validate_params` and the real effect, also for every option that has its own cost. The tables
   and the exceptions, each with a reason, are in the test file (`_TABLES`, `_NO_LENDING`,
   `_UNGATED`, `_FREE_AMOUNT`). The silent `continue`/`skip` of `test_generic_gates_match_engine`
   are gone; the oracle in `tests/test_card_hold.py` counts trade goods at the marker's value.
5. **Found on the way and fixed**, same fault (default or bot answer refused):
   - Imperial Arbiter PAX (`agendas_pax_2.py:928`): the amount started at 1 even when the cheapest
     card on offer cost more. It starts at that card's initiative now.
   - Bot answers (`engine/legal_tactical.py:411` `param_variants`): an option the seat cannot pay for
     is left out, and each option decides about commodities on its own. This file is not named in
     the Steps; it is the place where bots get these answers ("no illegal move is offered").

Older faults, not fixed (the first two are new finds): Lazax Gate Folding PAX is offered when the 6
influence cannot be paid and is then refused (`winnu.py:493`); technology abilities
(`register_ability_inputs`, Psychoarchaeology PAX) never offer lent commodities; Indoctrination's
marker shows the cheapest unit's cost, not the chosen one's; the expedition window;
trade-goods-as-such conditions counting commodities; the Reveal Prototype discount; Malevolency's
play condition ignores lent commodities (`firmament.py:234`, reached through
`promissory_play.py:397`); Titan Prototype's form offers each player's raw trade goods, without lent
commodities, also for the player themselves (`relics_actions.py:646`).

### Attempt 3 anti-vacuity

Each change was undone with the edit tool, the tests run, and the change put back.

- Fix 1 (second pass in `minimal_params` off): 10 tests failed, among them
  `test_only_payable_toggle_not_forced_by_conditional_branch`
  (`assert ('pay', 'no') == ('pay', 'yes')`), `test_dynamo_asks_for_the_chosen_number_of_repairs[2-*]`
  (`ValueError: The number for Dreadnought I: units to repair is out of range`) and all 4 cases of
  the walk (`units:keleres_flagship (False, 0, 9)`: `assert False is (0 < 2)`).
- Fix 2 (Dynamo marker back to the highest number):
  `test_dynamo_asks_for_the_chosen_number_of_repairs[1-*]` (`assert (4, 1) == (2, 1)`) and
  `test_dynamo_default_is_one_repair_without_commodities` (`assert (1, 'yes') == (1, 'no')`) failed.
  Browser part off: vitest failed with
  `expected [ 'repairs' ] to deeply equal [ 'repairs', 'planets', 'trade_goods' ]`.
- Fix 3 (value read after the payment): `test_sucaban_refund_of_focused_research_counts_pieces` and
  `test_sucaban_refund_after_the_research_gained_or_lost_mirror` failed (`DID NOT RAISE ValueError`).
  The first version of the Focused Research test stayed green here and was rewritten.
- Arbiter amount back to 1: the PAX walk failed (`the effect refused its default answer: Choose a
  strategy card with an initiative no higher than the influence spent`). Bot filter off:
  `test_bot_variants_leave_out_a_number_the_seat_cannot_pay_for` failed (`assert {1, 2} == {1}`).
- Not undone on their own: the loose marker and the key-and-condition match in `_merge`, the reset
  of the toggle between bot variants (`_picks`), the `tests/test_card_hold.py` oracle.
- Green after restoring: the QA run below.

### Attempt 3 QA

- `uv run pytest -q -n 4`: the ticket's list, `tests/test_card_hold.py`, `tests/test_technology.py`,
  `tests/rulings_general` and 34 more root files that use payment forms: 6130 passed, 1 xfailed
  (389 s).
- `uv run ruff check src tests`: clean. `uv run mypy src tests`: no issues in 918 files.
- `npx tsc --noEmit -p tsconfig.app.json`: clean. `npx eslint src/api src/domains/offers`: clean.
  `npx vitest --run src/api src/domains/offers`: 30 files, 212 tests passed.
- Skipped: the full suite and the rest of `tests/engine` (test budget); no Playwright in `## QA`.

### Attempt 4

1. **Bots** (`engine/legal.py` `offer_param_variants`, `_offers`; `engine/legal_tactical.py`
   `param_variants`): an answer that does not pay its own cost is left out, the default one too. A
   payable option behind an unpayable default is still found. Callers with an empty list:
   - optional offer: the decline is always added, so it is the only move;
   - action cards, relics, notes, technologies, planets, faction components: they only add to a list
     that also has the ordinary moves of that moment, so the component is just not offered. This now
     covers Lazax Gate Folding PAX; when it is offered to a person is unchanged (backlog);
   - **mandatory offer: today's behaviour is kept.** There is no decline, so the default answer stays
     and `core` decides. An unpayable toll is still refused and the bot runner still logs a stall.
2. **Walking test.** `_marker_functions` also counts the functions that call a payment helper, so
   Malevolency and Extract behind `_pay_inputs` are two forms.
   `test_walk_builds_every_registered_form` compares the walk with every registered hook, effect and
   ability form: one that is not granted, raises or is in play in neither content set fails by name,
   unless `_NOT_BUILT` gives a reason (5 functions, none asks for a payment; a stale entry fails
   too). A form that runs a payment function but shows no payment fails the reach test. The reason
   for `relics:titanprototype` in `_NO_LENDING` is corrected.
3. Stale text about `required=` and `minimal`: `docs/rules/R62.md:397`, `core/payment.py:213`.
4. `_slot`: `test_each_payment_block_keeps_its_own_limits_without_the_toggle`. `_picks`:
   `test_bot_variant_built_on_another_decides_about_commodities_again`. Both pieces of code stay.

Anti-vacuity (undone with the edit tool, then put back):

- Default answer always kept: `test_bot_declines_an_offer_it_cannot_pay_for`
  (`assert ([{'planets': [], 'trade_goods': 0}], True) == ([], True)`) and the 4 cases of the walk
  (`units:keleres_flagship`) failed. Fallback for mandatory offers off: the same test failed
  (`assert 0 == 1`).
- Unpaid answers not used as a base for dependent options:
  `test_bot_finds_the_payable_option_behind_an_unpayable_default` failed (`('pay', 'small')` missing).
- `raise ValueError` in `malevolency_inputs`: `test_walk_reaches_every_form` (extra items
  `malevolency_inputs`, `malevolency_inputs_pax`) and `test_walk_builds_every_registered_form`
  (`promissory_notes:malevolency|`: `ValueError('probe')`) failed.
- `_slot` by key only: `assert (2, 4) == (3, 4)`. `_picks` without the reset:
  `assert [('small', 'no')] == [('small', 'no'), ('big', 'yes')]`.

QA: `uv run pytest -q -n 4` on `test_payment_everywhere`, `test_offer_inputs_structure`,
`test_card_hold`, `test_central_points`, `test_tickets`, `test_pax_gate_plots` and, in
`tests/engine`, `test_legal_*`, `test_fuzz_probes`, `test_parity_components`, `test_fuzz_seats`:
421 passed (193 s), no timeouts. A line was wrapped in `test_payment_everywhere.py` after that run;
that file and `test_tickets` were run again: 45 passed. `uv run ruff check` on `src/core`,
`src/engine` and the two changed test files, `uv run mypy` on the changed files: clean. Not run: the
full suite and the frontend (not touched in this round).
