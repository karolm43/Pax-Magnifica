---
id: T-0916
title: Older payment faults found while reviewing T-0913
status: done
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

## Result

### Which of the eight are real (tests first)

1. **Real** - expedition `PaymentOptions` had no trade good value (Mirror Computing counted 1).
   Failing test: `test_expedition_payment_options_carry_the_trade_good_value`
   (`getattr(options, "trade_good_value", 1) == 2` -> `1 == 2`; serialized `tradeGoodValue`
   absent). Fixed with the invasion pattern; one schema field was added in the router's model
   (`src/api/schemas_thunders_edge.py`, immediate neighbour of `thunders_edge.py:41`).
   Frontend is out of scope, so `ExpeditionModal.tsx` does not consume the new field yet.
2. **Real** - Indoctrination's single payment marker used the cheapest cost while the effect
   charged the chosen unit. Failing test:
   `test_indoctrination_platnosc_wedlug_wybranej_jednostki` (`('mech', 1) == ('mech', 2)`,
   tests/factions/test_yin.py). Replaced by one payment block per cost conditioned on the unit
   (`when_in("unit", ...)`, Dynamo pattern).
3. **Real, all three** - conditions counted lent commodities but the effects spend/place raw
   trade goods (card texts checked in `assets/data/abilities/base.json` "spend 2 trade goods",
   `assets/data/leaders/pok.json` Suffi An unlock "Spend 1 trade good after you play an action
   card that has a component action.", `assets/data/breakthroughs/te_breakthroughs.json` /
   `black_spectrum.json` The Sowing "place up to 3 of your trade goods"; tirules `F_letnev`,
   `F_keleres` lines 83-90, `F_firmament`; `R_trade_goods.md`). Failing tests:
   `test_munitions_nie_oferowane_za_pożyczone_kommodity` (Munitions offer appeared with
   commodities only), `test_suffi_an_unlock_not_offered_with_lent_commodities_only`
   (Suffi An offer appeared), `test_the_sowing_not_offered_with_lent_commodities_only`
   (The Sowing offer appeared). Conditions now read raw owned trade goods. The old
   `test_xander_oferta_o_stalym_koszcie` asserted the pre-T-0916 behavior for Munitions
   Reserves; updated to `test_xander_munitions_nie_za_pozyczone_kommodity`.
4. **Real** - Reveal Prototype's gate ignored Doctor Sucaban's potential discount. Failing test:
   `test_reveal_prototype_gate_counts_the_doctor_sucaban_discount`
   (`reveal_can_pay(...) is True` -> `False` with 3 resources + 1 removable infantry; card
   text "Spend 4 resources" in `assets/data/action_cards/action_cards.json`, C_action_cards
   Reveal Prototype, F_jol_nar Doctor Sucaban). Gate now subtracts
   `research_offer.potential_discount` like `frontier_cards.can_pay`.
5. **Real** - Lazax Gate Folding PAX ACTION form had a legal answer when its 6 influence could
   not be paid (then refused). Failing test:
   `test_lazax_gate_folding_pax_action_not_offered_when_unpayable`
   (`offer_inputs.has_legal_answer(inputs) is False` -> `True`, tests/factions/test_winnu.py).
   Card text/rulings checked: `assets/data/technologies/pok.json` Lazax Gate Folding ACTION,
   `F_winnu.md` (Blood Ties makes it free for Winnu; the test uses a non-Winnu owner so the
   6-influence removal cost is real), `R_custodians_token`/R52. The form now returns a blocked
   required field with no options when `payment.can_pay` fails; paying with 6 trade goods is
   still offered.
6. **Real** - Malevolency's reaction condition was evaluated outside the potential commodities
   scope, and its form had a legal unpaid answer. Card text checked in
   `assets/data/promissory_notes/thunders_edge.json` ("At the end of one of your tactical
   actions: Spend 1 influence to give this card to one of your neighbors; you can use this
   ability even if you are the Obsidian player.") and `F_firmament.md` x-malevolency 1-3;
   influence is an ordinary payment, no rule bars commodities. Failing tests:
   `test_malevolency_playable_with_lent_commodities_only` ("You cannot spend 1 influence.") and
   the walk (`offered unpaid: promissory_notes:malevolency (False, 0, 0)`).
   `_reaction_window` now evaluates note conditions under `spend_scope.potential()` (same as
   `reaction_cards.matching_windows`), and the form blocks when unpayable.
7. **Real, both** -
   a) Titan Prototype's payment number read raw `state.players[pid].trade_goods`, never lent
   commodities. Card text checked in `assets/data/relics/codexii.json` ("that player may spend
   3 resources..."); R62.25 / `F_keleres` Xander allow commodities as trade goods for the
   resources payment. Failing test:
   `test_titan_prototype_offers_lent_commodities_to_the_paying_player` (no toggle; max 0).
   Now uses `economy.spendable_trade_goods(state, pid)`.
   b) technology abilities (`register_ability` / `register_ability_inputs`) were not wrapped by
   `spend_forms`, so PAX Psychoarchaeology's payment (PAX Hyper Metabolism influence) never
   offered lent commodities. Failing walk evidence (`_NO_LENDING` removed with the fix):
   `ability:pa: never paid with all funds` (`(False, 0, 9)` not reached). Registration now
   stores `spend_forms.wrap_effect` / `spend_forms.wrap_inputs` like effects/inputs.
8. **Not reachable by a real card - changed nothing.** `src/engine/legal.py` keeps the T-0913
   attempt-4 mandatory-offer fallback. Searched all `decide=True` hooks (`src/core/hooks/**`):
   only the Artemiris/Omniopiares toll decisions carry payment forms, and their pre-gates
   (`artemiris_blocks` via `_influence_available`; `omniopiares_blocks` via
   `_separate_payments`) ensure the payer can cover the toll before the offer exists (commodities
   deliberately excluded); other mandatory decisions have no payment marker (e.g. the PAX
   preservation explore choice checks `exploration.can_pay_exploration_cost` before offering).
   Optional payment offers keep a decline; no real card reaches a mandatory offer with nothing
   payable.

### Changed files

- `src/api/routers/thunders_edge.py`, `src/api/schemas_thunders_edge.py` (schema field needed
  for the router's `trade_good_value`)
- `src/core/hooks/reactions_combat.py` (Doctor Sucaban discount in Reveal Prototype gate)
- `src/core/hooks/relics_actions.py` (Titan Prototype offers spendable trade goods)
- `src/core/hooks/factions/yin.py` (one payment block per Indoctrination cost)
- `src/core/hooks/factions/letnev.py`, `keleres.py`, `firmament.py` (raw trade-goods conditions;
  Malevolency form gate)
- `src/core/hooks/factions/winnu.py` (Lazax Gate Folding PAX ACTION blocked when unpayable)
- `src/core/promissory_play.py` (note conditions under potential scope)
- `src/core/rules_hooks.py` (technology abilities wrapped by `spend_forms`)
- `tests/test_payment_everywhere.py` (new tests, `_NO_LENDING`/`_UNGATED` cleaned up)
- `tests/factions/test_{yin,letnev,keleres,firmament,winnu}.py`

### QA

- `uv run pytest -q -n 4 tests/test_payment_everywhere.py tests/test_offer_inputs_structure.py
  tests/test_central_points.py tests/test_tickets.py tests/factions/test_yin.py
  tests/factions/test_letnev.py tests/factions/test_keleres.py
  tests/factions/test_firmament.py tests/factions/test_winnu.py`: **289 passed** (60.39 s).
- Older tests of changed cards (17 files: `test_thunders_edge`, `test_reactions_combat`,
  `test_technologies_actions`, `test_flows_yin`, `test_rulings_yin`, `test_rulings_letnev`,
  `test_rulings_winnu`, `test_flows_winnu`, `test_flows_firmament`, `test_flows_relics`,
  `test_jolnar`, `test_flows_pax_notes`, `test_flows_pax_tech`, `test_pax_tech_faction`,
  `test_pax_unit_upgrades`, `test_pax_catalogue_guard`, `test_pax_errata_inherit`):
  **1840 passed** (109.37 s), before the final anti-vacuity restores; final QA reran green.
- `uv run ruff check src tests`: clean. `uv run mypy src tests`: clean.
- Skipped: frontend QA (no frontend files touched; frontend explicitly out of scope, no npm in
  this worktree), full pytest suite and `tests/engine` (test budget), Playwright (not in QA).
  Note: `PaymentOptions.trade_good_value` is now exposed as `tradeGoodValue`; wiring
  `ExpeditionModal.tsx` to show it is a frontend follow-up (out of scope).

### Anti-vacuity

Each change was reverted with the edit tool, its test run red, and the change restored
(then green in the final QA / focused set); no git stash/checkout/restore was used.

- Expedition router field removed: `test_expedition_payment_options_carry_the_trade_good_value`
  failed at `assert 1 == 2` (test_payment_everywhere.py:1034); restored -> green.
- Indoctrination back to one cheapest payment block:
  `test_indoctrination_platnosc_wedlug_wybranej_jednostki` failed at
  `assert ('mech', 1) == ('mech', 2)` (test_yin.py:568); restored -> green.
- Munitions condition back to `spendable_trade_goods`:
  `test_munitions_nie_oferowane_za_pożyczone_kommodity` failed at `assert not True`
  (`_offers` found Munitions, test_letnev.py:547); restored -> green.
- Suffi An condition back to `spendable_trade_goods`:
  `test_suffi_an_unlock_not_offered_with_lent_commodities_only` failed at
  `assert not [PendingOffer(id='of1', ...)]` (test_keleres.py:1588); restored -> green.
- The Sowing condition back to `spendable_trade_goods`:
  `test_the_sowing_not_offered_with_lent_commodities_only` failed at
  `assert not [PendingOffer(id='of2', ...)]` (test_firmament.py:1214); restored -> green.
- Reveal Prototype gate back to cost 4 without discount:
  `test_reveal_prototype_gate_counts_the_doctor_sucaban_discount` failed at
  `assert False is True` (test_payment_everywhere.py:1045); restored -> green.
- Lazax gate blocked branch removed:
  `test_lazax_gate_folding_pax_action_not_offered_when_unpayable` failed at
  `assert True is False` (`has_legal_answer`, test_winnu.py:320); restored -> green.
- Malevolency potential scope and form gate both reverted:
  `test_malevolency_playable_with_lent_commodities_only` failed with
  "You cannot spend 1 influence." (test_firmament.py:1244); the walk failed with
  `offered unpaid: promissory_notes:malevolency (False, 0, 0) mirror=True`
  (test_payment_everywhere.py:935); restored -> green.
- Titan Prototype back to raw `state.players[pid].trade_goods`:
  `test_titan_prototype_offers_lent_commodities_to_the_paying_player` failed at
  `assert False` (no FLAG toggle in the form, test_payment_everywhere.py:1061); restored -> green.
- Ability wrapping removed (`register_ability`/`register_ability_inputs` raw): walk failed at
  `ability:pa: never paid with all funds` (`(False, 0, 9)`, test_payment_everywhere.py:960);
  restored -> green.

### Attempt 2 - reviews

- **Titan Prototype** (clean central support, so no fallback restriction was needed):
  `offer_inputs.as_payment` now accepts `payer` / `payer_key` marker metadata;
  `spend_forms.build` builds one commodities toggle per payer that has lendable commodities,
  conditioned on the chosen answer (`when_in(payer_key, pid)`), keeps each payer's own
  `baseMax` limit, and `spend_forms.payer_scope` replaces the wrapper's actor scope with the
  chosen payer's opt-in scope. `titan_prototype_inputs` marks its payment markers with
  `payer=pid, payer_key="player"`; `jr_xs455_o` wraps its effect in `payer_scope`. Because
  the chosen payer is now the payer for the toggle, limits and effect, `_NO_LENDING` stayed
  empty and was removed from `tests/test_payment_everywhere.py`.
- **Titan end-to-end tests** (through `relic_cards.play_relic`):
  `test_titan_prototype_chosen_player_pays_with_lent_commodities`,
  `test_titan_prototype_users_commodities_do_not_pay_for_another_player`,
  `test_titan_prototype_chosen_player_pays_with_trade_goods_only`,
  `test_titan_prototype_user_pays_for_itself_with_lent_commodities`,
  `test_titan_prototype_copied_by_ssruu_pays_for_the_chosen_player`,
  `test_titan_prototype_bot_user_offers_the_chosen_human_payers_commodities`.
  They cover payer != user with only lent commodities, user commodities not leaking to another
  payer, payer's trade goods only, user paying for itself, Ssruu copying the relic, and a
  passive bot user offering the chosen human payer's commodities.
- **Expedition frontend**: `ThundersEdgeView.payment.tradeGoodValue?` added in
  `useThundersEdge.ts`; `ExpeditionModal` uses `paymentTotal` for the selected sum/button gate
  and passes `tradeGoodValue` to `PaymentPicker` (Auto and hint). Trade-goods-as-such slice
  still counts pieces. Vitest covers Mirror on (planet 3 + 1 TG pays 5), Mirror off, Auto
  spending at the Mirror value, and the trade-goods slice counting pieces.
- **Blocked form helper**: `offer_inputs.blocked_payment(value_kind, cost)` is used by
  `winnu._lgf_action_inputs` and the Malevolency form (`promissory_notes:malevolency`).
  The Indoctrination form's `test_payment_markers_carry_mirror_value` ActiveCombat now names
  planet `industrex`.
- **Changed files (Attempt 2)**: `src/core/offer_inputs.py`, `src/core/spend_forms.py`,
  `src/core/hooks/relics_actions.py`, `src/core/hooks/factions/winnu.py`,
  `src/core/hooks/factions/firmament.py`, `tests/test_payment_everywhere.py`,
  `frontend/src/domains/thunders-edge/useThundersEdge.ts`,
  `frontend/src/domains/thunders-edge/ExpeditionModal.tsx`,
  `frontend/src/domains/thunders-edge/ExpeditionModal.test.tsx`.

#### QA (Attempt 2)

- `uv run pytest -q -n 4 tests/test_payment_everywhere.py tests/test_offer_inputs_structure.py
  tests/test_central_points.py tests/test_tickets.py tests/factions/test_yin.py
  tests/factions/test_letnev.py tests/factions/test_keleres.py tests/factions/test_firmament.py
  tests/factions/test_winnu.py`: **295 passed** (27.94 s).
- Neighbour check: `uv run pytest -q tests/test_relics.py tests/factions/test_yssaril.py
  tests/factions/test_nomad.py -k "titan or xs455 or ssruu"`: **10 passed** (2.00 s).
- `uv run ruff check src tests`: clean. `uv run mypy src tests`: clean.
- `frontend`: `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint
  src/domains/thunders-edge` clean; `npx vitest --run src/domains/thunders-edge`: **16 passed**.
- Skipped: Playwright (not in QA), full pytest suite and `tests/engine` (test budget).

#### Anti-vacuity (Attempt 2)

Each production change was disabled with the edit tool, the named test(s) run red, and the
change restored; no git stash/checkout/restore was used.

- Before implementation (tests first): 5 new Titan tests failed, 2 passed (trade-goods-only
  and the earlier form test). Failures: toggle assertions `[] == [{'key': 'player', ...}]`
  (chosen player lent commodities, bot user), `KeyError: 'when'` (user commodities / user
  pays), and `ValueError: The number for Trade goods they spend is out of range.` (Ssruu) at
  test_payment_everywhere.py:1126, 1156, 1206 and 1231.
- Removed `payer=pid, payer_key="player"` from `relics_actions.as_payment`: the same 5 Titan
  tests failed at the toggle/validation assertions; restored -> 7 passed.
- Bypassed `spend_forms.payer_scope` (effect scope left on the actor): 3 failed —
  `test_titan_prototype_chosen_player_pays_with_lent_commodities`,
  `test_titan_prototype_copied_by_ssruu_pays_for_the_chosen_player` and
  `test_titan_prototype_bot_user_offers_the_chosen_human_payers_commodities`, all at
  `src/core/payment.py:180 ValueError: Not enough trade goods: 3 > 0.`; restored -> green.
- Frontend removed `tradeGoodValue={tradeGoodValue}` from `PaymentPicker`: 2 failed —
  Mirror hint assertion (test file:205) and Auto body assertion (test file:227, expected
  `trade_goods: 2`, got `3`); restored -> 16 passed.
- Frontend reverted `total` to `planets + tradeGoods`: 2 failed —
  `expect(claim()).toBeEnabled()` at test file:207 and :224; restored -> 16 passed.
- Removed `tradeGoodValue?: number` from `ThundersEdgeView.payment`: `tsc` failed with
  `TS2339: Property 'tradeGoodValue' does not exist ...` at `ExpeditionModal.tsx:140`;
  restored -> tsc clean.
- `offer_inputs.blocked_payment` is a pure refactor (same fields/labels) covered by the existing
  Lazax Gate Folding and Malevolency tests; no behaviour change to assert.

### Closing (orchestrator, 2026-12-25)

- Built by DeepSeek V4.1 Flash; reviews on Muse Ember: round 1 both CHANGES_REQUESTED (Titan Prototype with another payer, the expedition window did not read the new value), round 2 both APPROVE.
- QA: pytest 295 passed, ruff, mypy, tsc, eslint clean, vitest 16 passed. Full pytest runs before the merge into main. Not run: Playwright.
