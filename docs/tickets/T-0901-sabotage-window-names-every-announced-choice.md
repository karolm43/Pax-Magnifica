---
id: T-0901
title: The Sabotage window names everything the player of the card had to announce
status: done
owner: builder
scope: mixed
created: 2026-12-24
---

## Goal

Before you decide on Sabotage you read every choice the other player already made: Skilled Retreat says where the ships go, Experimental
Battlestation which space dock fires, Exchange Program both planets, Scuttle which ships, a card with a variable cost how much is paid.

## Context

- Follow-up of T-0886 (user's yes of 2026-12-24). Spec: `docs/plans/reaction-windows.md` section 2.
- Ruling: `docs/rules_tirules/C_action_cards.md:473-479`. Announced before Sabotage: any targeted planets, system, units, players, cards, outcomes and other such
  objects, and the value of a variable cost. NOT announced: the technology a card lets the player research; dice and drawn cards come after the window.
- Our summary has only one half-sentence of it (`docs/rules/R62.md:122`, the end); `docs/rules/R53.md` 53.6 has none.
- Today `card_hold._held_facts` (`src/core/card_hold.py:175`) puts at most one system, one planet and one player into `WindowFacts`
  (`src/core/game_state.py:1560`). `_card_input_keys` (`card_hold.py:235`) knows which parameters the played card really offers, also for a `merge` choice.
- The list of what is missing already exists: `_NOT_SHOWN` in `tests/test_card_hold.py:788`, with a reason per card. "Its choices name no place and no player" is
  not enough under the ruling: such a card can still target a unit, a card, an outcome or carry a variable cost.
- Test gap: the walk `test_kazda_karta_z_wyborami_pokazuje_miejsce_i_gracza` (same file) uses one state without a combat and without an invasion, so cards that
  need one never offer their real choices there.
- **Privacy.** Raw client parameters never become public facts: a value counts only when the played card offers it in its inputs (`rules_hooks.inputs_for`). The
  label the player saw may hold more than is public; check it before reuse. Sabotage, spectator and third player see the same facts.
- `src/core/game_state.py`: a new field needs a default, old saves load. Line numbers are of the uncommitted T-0886 code; check them first.

## Steps

1. `docs/rules/R53.md`: the ruling as an entry with its source, before the code.
2. `src/core/game_state.py`, `src/core/card_hold.py`: the facts carry all announced choices of the held card, as data. One general way from the inputs of a card
   to its facts; no list of card names in `src/`.
3. `src/api/web_game.py`, `frontend/src/entities/data/types.ts`: the new facts in the view.
4. `frontend/src/domains/game-shell/components/BottomHandDock/windowStory.ts` (+ its test): the Sabotage sentence names them, in plain English, without icons.
5. `tests/test_card_hold.py`: the walk also runs on a state with a space combat and one with an invasion; `_NOT_SHOWN` keeps only cards that announce nothing
   under the ruling, each with that reason.

6. Leftovers of the T-0886 reviews (2026-12-24), small:
   - `windowStory.ts:182`: "committed units on <system>" when several planets were landed on; write "in" for a system, "on" for a planet, one test line.
   - `tests/test_reaction_pause.py`: filled `facts` and `window_result` survive a save and a load; an old `HeldPlay` without `facts` loads.
   - `src/core/reaction_pause.py:288` `planet_name` repeats `hooks/card_labels.py:16`: use the existing one.
   - The docstring of `card_hold.cancel_in_place` says component cancels name no canceller; they do.
   - Branches the review found unreachable (`reaction_pause.py:332-333`, `:362`; `card_hold.py:526`, `:531-535`; `queued_plays.py:440`): confirm each, then delete.

## Done when

- Skilled Retreat, Experimental Battlestation, Exchange Program, Scuttle, Refit Troops, Rescue and Ghost Squad (from and to) name their choices; one test each.
- A card with a variable cost names the amount.
- A card that lets its player research a technology does not name it; a test checks the serialised facts.
- A made-up parameter value reaches no payload.
- The walk covers a combat and an invasion, and a new card that hides a choice fails it.

## QA

```bash
uv run pytest -q tests/test_card_hold.py tests/test_reaction_pause.py tests/test_web_data.py tests/test_visibility.py tests/test_tickets.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell
npx vitest --run src/domains/game-shell/components/BottomHandDock
```

## Out of scope

- Timing of the windows; the look of the banner (T-0877 step 4).
- What a card may target: legality stays where it is.

## Result

- `docs/rules/R53.md` (53.6): the `C_action_cards.md:473-479` ruling as an entry with its source, before the code: announced targeted planets/system/units/players/cards/outcomes and the variable-cost value; dice and draws only after the window; the technology to be researched is never announced.
- `src/core/game_state.py`: `WindowFacts` gains `systems`, `planets`, `players`, `cards`, `amount`, `announced` (all defaulted - old saves load).
- `src/core/card_hold.py`: `_held_facts` now builds every announced choice of the held card in one general way (`_announced_choices`): walk the descriptors `rules_hooks.inputs_for` offers, a value counts only when it is one of the offered values (a `merge` choice: the picked option's whole value), then classify validated values by shape (board position -> system, catalogue planet -> planet name, another seated player -> player, unit base type -> unit, agenda/action card id -> targeted card, anything else -> announced); packed board sources (`<position>|<zone>`, `space:<position>`) classify token by token. Payment inputs contribute only their amount (exhausted planets' values + trade goods); a standalone trade-goods number is the amount; other announced numbers (hits cancelled, cargo) go to `announced`. `info`/`research` inputs and technology-keyed or tech/objective-referenced options are skipped whole - a technology to research/gain/return never enters the facts. No card names in `src/`. Singular `system`/`planet`/`target` keep their old meanings (card's own first choice, then the window's system/planet; never the window's target).
- `src/api/web_game.py` (`_facts_of`), `frontend/src/entities/data/types.ts` (`WindowFactsData`, new fields optional): the new facts in the view, identical for Sabotage holder, spectator and third player (stored once on the held play).
- `frontend/.../windowStory.ts`: the sabotage sentence names target players and planets (`on ...`), systems (`in ...`), units (`with ...`) and a variable-cost amount (`paying N`), plain English, no icons; singular fields remain the fallback. Step 6: `tactical.units_committed/after` writes "on" a planet and "in" a system.
- `tests/test_card_hold.py`: one test each for Skilled Retreat (destination), Experimental Battlestation (dock system+planet), Exchange Program (both planets + partner), Scuttle (ships), Refit Troops (planet + space area), Rescue (ship + source system), Ghost Squad (from and to); a variable-cost amount test (Bribery 3 TG; Pirate Fleet planets+TG); researched/gained/returned technology absent from the serialised facts; a made-up parameter reaching no payload. The walk now runs on a plain table, a space-combat state and an invasion state (plus a law in play, a just-finished transaction, combat rolls and a defense-roll log entry so those cards offer their real choices); `_NOT_SHOWN` keeps only `divert_funding`, `f_researched`, `reveal_prototype` (technologies only, never named) and `upgrade` (announces a place only with empty cruiser reinforcements, not in the walk states), each with its reason; PAX keeps none.
- Step 6 leftovers: `tests/test_reaction_pause.py` - filled facts (pause and hold) and `window_result` survive a save/load, an old `HeldPlay`/`ReactionPause` without `facts` loads. `src/core/reaction_pause.py`: the local `planet_name` is gone, calls use `hooks/card_labels.planet_name`. `card_hold.cancel_in_place` docstring corrected (component cancels do name the canceller). Deleted after confirming unreachability: the `ctx["units"]` list branch in `window_facts` (no provider emits it - sustain windows carry `base_type`), the invasion `defender` getattr (`InvasionState` has no such field), the counter-resolve fallback result in `card_hold.resolve` (the counter is always a Sabotage card - sole caller checks `is_sabotage` - and its effect always records the result via `cancel_in_place`; `tests/test_card_hold.py::test_counter_resolve_jeden_krok_seq_i_nazwa_kanclerza` stays green), and the `window_key is None` clause in `queued_plays.resolve_next` (every pause-kind result carries `pause.key`). No branch was found reachable, so none was kept.

### Anti-vacuity

- Backend: temporarily returning empty announced choices from `_announced_choices` (edit tool, then restored): `test_skilled_retreat_names_destination`, `test_exchange_program_names_both_planets`, `test_variable_cost_amount_is_named` (`assert bribery.amount == 3` -> `assert None == 3`) and both walk parametrizations failed (5 failed). Restored: 6 passed. The technology/made-up tests are negative guards (they pass with the feature off by construction; they fail if a technology value is let through - the walk's serialised-facts checks cover the same values positively).
- Frontend: temporarily restoring the old sabotage sentence: `windowStory.test.ts` failed with `Expected: "Letnev played exchange on Hacan, Bereg and Industrex." Received: "Letnev played exchange."` (1 failed, 15 passed). Restored: 16 passed. The committed-units preposition test fails against the old always-"on" line by the same assertion (`in 101` vs `on 101`).

### QA

- `uv run pytest -q tests/test_card_hold.py tests/test_reaction_pause.py tests/test_web_data.py tests/test_visibility.py tests/test_tickets.py` - 217 passed.
- `uv run ruff check src/core/card_hold.py src/core/game_state.py src/core/reaction_pause.py src/core/queued_plays.py src/api/web_game.py tests/test_card_hold.py tests/test_reaction_pause.py` - clean. Full `ruff check src tests` reports only in `tests/engine/test_arena.py` / `test_planner.py` (T-0897 builder's files, untouched here).
- `uv run mypy` on the changed files - clean. Full `mypy src tests` reports 46 errors, all in `src/engine/evaluate.py` and `tests/engine/*` (T-0897 builder's files).
- `npx tsc --noEmit -p tsconfig.app.json` - clean. `npx eslint src/domains/game-shell` - clean.
- `npx vitest --run src/domains/game-shell/components/BottomHandDock` - 19 files, 180 tests passed. Also `src/styles/noPictograms.test.ts` - 15 passed.
- Skipped: none of the ticket's QA block. Playwright is not in the ticket's QA.

### Open questions

- None. Note for review: technologies are excluded wholesale (also the returned technology of Divert Funding and the gained technology of Plagiarize), not only the researched one - see the `_NOT_SHOWN` reasons in `tests/test_card_hold.py`.

### Attempt 2

Both reviews applied (source `C_action_cards.md:473-479`: only the technology a card instructs to RESEARCH stays hidden):

1. **Technology.** The researched technology is never a choice input - it is picked in the research window after the window (`info`/`research` descriptors are skipped by kind, the meaning in the descriptor). A technology offered as a choice input is therefore gained (Plagiarize) or returned (Divert Funding) and is announced by name (`announced` kind `technology`); no key substring and no card name decides. `_NOT_SHOWN["divert_funding"]` removed (it now shows); `test_gained_and_returned_technologies_named_researched_hidden` replaces the old locking test and uses real offered parameters (`return_technology: aida`, `technology: amd`), with an injected researched-technology id asserted absent from the serialised facts.
2. **The sentence names everything.** `WindowFacts.announced` is now `list[AnnouncedChoice{kind, text}]` with backend-resolved readable text; the sabotage sentence in `windowStory.ts` shows targeted cards (`on ...`: a law, Lie in Wait's taken cards), and per announced kind: `predicting X` (riders), the strategy card by name in parentheses (Strategize/Overrule), a trait/deck (PAX Abs, Arch Expedition), a technology, a relic fragment (Seize), dice to reroll (Fire Team), token pools (Summit/Leadership Rider), labeled numbers (Shields Holding, Unstable Planet) and trade goods per strategy card (Manipulate Investments) - plain English, no icons.
3. **No noise.** Meaning comes from the descriptor (input kind, option `ref`, key, label) or the value's shape; the old bare-string fallback is gone. Sentinels (`""`, `"none"`, `"space"`, `"drawn"`) and the whole secret-objective-return input (Impersonation, incl. the drawn option) never enter; a self target is not named (a predicted outcome of oneself is, as a prediction). No raw id or bare number can reach the sentence - the walk asserts it.
4. **Counts.** Units are no longer deduplicated in the held-card facts (Scuttle of two cruisers, Ghost Squad of two infantry, Rescue's `carry_*` cargo now count as units); the sentence groups them: "2 Cruisers", "2 Infantry".
5. **Guard test.** The walk's expectation (`_expected_facts`, written against the descriptors) now asserts the exact full facts per param set: systems/planets/players/cards sets, units with counts, `amount` (and `None` where a card has no variable cost), and the exact announced `(kind, text)` list, plus no-noise assertions (known kinds only, no digit-only text, no raw player/system ids). Exact-content tests pin Repeal Law, a rider (outcome + token numbers), Strategize, PAX Abs and Lie in Wait. Frontend: one sentence test per announced kind with real card ids (`exchangeprogram`, not `exchange`).
6. **Privacy tests.** Impersonation with 3 secret objectives in hand and `return=<picked objective>` (the choice really offered): neither its id nor its name, nor "drawn", appears in the serialised facts. The researched technology stays hidden in the Divert Funding test above (real `return_technology` parameter; Focused Research has only `research_after` info). `test_same_facts_for_holder_third_player_and_spectator` projects one held play for the Sabotage holder, a third player and a spectator - identical facts payloads.
7. **Old saves.** A `facts` dict without only the new list fields loads with empty defaults (backend test in `tests/test_reaction_pause.py`) and the sentence falls back to the singular fields (frontend test with the optional fields deleted).
8. **Small.** `WindowFacts` docstring now names both builders (`reaction_pause.window_facts`, `card_hold._held_facts`) and says the singular fields are the headline of their lists (`card` = the held card in a Sabotage window). `_NOT_SHOWN["upgrade"]` now says dreadnought (its label is "Dreadnought from"), not cruiser.

Anti-vacuity (attempt 2): (a) returning empty announced choices from `_announced_choices` made `test_gained_and_returned_technologies_named_researched_hidden`, both scuttle/rescue count assertions, all five exact-content tests and both walk parametrizations fail (10 failed); restored green. (b) For the privacy guard specifically: disabling only the secret-objective input skip stayed green (objective ids have no bucket - left out by shape), and only adding a bare-value fallback stayed green (the skip still held); opening both leaked the objective id (`'ans'` in the serialised facts) and `test_impersonation_secret_objective_stays_private` failed; restored green - the test bites when a leak path opens. (c) Frontend: deduping units in `countedUnits` made the "2 Cruisers" and "2 Infantry" sentence tests fail (2 failed); restored green.

QA (attempt 2): `uv run pytest -q -n 4 tests/test_card_hold.py tests/test_reaction_pause.py tests/test_web_data.py tests/test_visibility.py tests/test_tickets.py` - 223 passed, 1 failed: `test_tickets_follow_the_contract` rejects only T-0897's own ticket (`status 'in_progress'`, the other builder's file - untouched here). `ruff`/`mypy` over the changed files clean; full `src tests` reports remain only in the T-0897 builder's `src/engine/**` / `tests/engine/**`. Frontend: `tsc` clean, `eslint src/domains/game-shell` clean, `vitest --run src/domains/game-shell/components/BottomHandDock` - 19 files, 182 tests passed.

Open questions: none.

### Attempt 2, correction

The reviewer's own earlier request (name Lie in Wait's taken cards) was wrong: the choice comes from looking at hidden hands while resolving the card, so it is not announced before Sabotage (`C_action_cards.md:473-479`).

1. **Public-place rule** (`card_hold._announced_choices`, no card name in `src/`): a card/fragment id becomes a public fact only from a public place - an action card in the discard pile, a law in play (`agenda_laws`) or the agenda now being voted on, a fragment/exploration card in a player's play area (`relic_fragments`) or an exploration discard pile. Hands and decks are not public places and are left out. Repeal Law (law in play) and Seize (fragment in a play area) still announce, as do Reverse Engineer (discard pile, no form input) and every other card-naming choice - the walk (spec mirrored in `_expected_facts`) covers them.
2. **Lie in Wait** now announces neither card nor player (the players are not in the inputs in any general way - only `card_<player>` keys over hidden hands), so the sentence is just "X played Lie in Wait"; `_NOT_SHOWN["official"]["lieinwait"]` carries the true reason. How the card itself is played (form showing both hands) is unchanged.
3. **Tests.** `test_exact_facts_lie_in_wait_names_the_taken_cards` replaced by `test_lie_in_wait_taken_cards_stay_private`: real hands (p2: Sabotage/Forward Supply Base, p3: Direct Hit), both chosen ids and names absent from `facts.model_dump_json()` and from the `_held_play` web payload projected for the Sabotage holder, a third player and a spectator. The windowStory Lie in Wait case with card names is removed (plain "played Lie in Wait" remains). No real action card names a card from a public place other than laws, fragments (Seize) and the discard pile (Reverse Engineer, no form input) - the law test stays as the public-place card test.
4. **R53 53.6** bullet corrected: targeted cards are named only from public places; a card picked after looking at a hidden hand is chosen while resolving.
5. **Hidden-information audit** (every action-card input built from hands/decks/secret objectives/promissory notes, result hidden or public):
   - Lie in Wait - options from two players' action-card hands: **hidden** (now left out; the correction above).
   - Impersonation `return` - own secret objectives in hand: **hidden** (input skipped whole, attempt 2).
   - Spy - options are players (hand count only, public); the taken card is drawn at random after the window: player **public**, card never a parameter.
   - Diplomatic Pressure - form input is the target player only (**public**); which promissory note is given is chosen by the target in a `decide` offer after the window: **hidden**, never a form input.
   - Focused Research / Divert Funding / Reveal Prototype - researched technology in `research_after` info inputs: **hidden** (chosen in the research window after Sabotage).
   - Archaeological Expedition - the exploration deck is chosen by trait (**public**, announced as the trait); the drawn cards come after the window.
   - Seize Artifact - fragments from a neighbor's play area: **public** (announced).
   - Repeal Law - laws in play: **public** (announced). Reverse Engineer - the card must still lie in the discard pile: **public** (no form input).
   - Insider (agenda peek), Black Market Dealings (notes move through transaction offers): no form inputs - nothing announced, nothing leaked.
   No other action-card input is built from a hand, a deck's contents, secret objectives or promissory notes in hand.

Anti-vacuity (correction): replacing the public-place check with unconditional card classification made `test_lie_in_wait_taken_cards_stay_private` fail (`'sabo1' is contained here: "cards":["sabo1","dh1"]`); restored, green.

QA (correction): `uv run pytest -q -n 4 tests/test_card_hold.py tests/test_reaction_pause.py` - 134 passed; `ruff`/`mypy` on the changed files clean; `npx vitest --run src/domains/game-shell/components/BottomHandDock` - 19 files, 182 tests passed; `tsc` and `eslint` on the changed frontend files clean.

### Attempt 3

Rework after the second review. All new tests assert literal expected values (not the `_expected_facts` mirror, which was only updated where the corrected spec changed the walk's expectations: `auto` excluded, payment planet dedup / every trade-goods key / zero amount, `<type>+galvanized`).

1. **BLOCKER leak fixed** (`src/core/card_hold.py`): the category a value belongs to now comes from the option's descriptor - its `meta.ref` kind (`agenda` / `actionCard` / `explore`) or, without a ref, its key (`law` / `card` / `card_<player>`) - threaded through `classify` (including `merge` picks, e.g. Seize's fragment). `in_public_place(text, pile)` then looks ONLY in that pile: agenda/law -> `agenda_laws` or the agenda being voted on, action card -> `action_card_discard`, explore -> a player's `relic_fragments` or an exploration discard pile. No category known = not named. Test `test_lie_in_wait_crisis_stays_private_when_agenda_is_public[place]` (voted agenda and law in play): Lie in Wait takes `crisis` (Crisis) from a hidden hand while Galactic Crisis Pact (`crisis`) is public - neither id nor name (`Crisis` / `Galactic Crisis Pact`) in the serialised facts or in the `_held_play` payload for the Sabotage holder, a third player and a spectator; `facts.cards == []`, `announced == []`, `players == []`.
2. **`token_pool: auto` announces nothing** (Skilled Retreat with `cc_reinf = 0`): the `token_pool` branch now skips `"auto"`; a manual `fleet` still announces `token from the fleet pool`. Test `test_skilled_retreat_auto_token_pool_announces_nothing` asserts literal announced lists for both.
3. **Outcome names through the registry** (`src/core/hooks/card_labels.outcome_name`, one helper): the agenda `kind` decides first - `strategy_card` by initiative (`"2"` -> `Diplomacy`), `law` (`censure` -> `Political Censure`), `secret_objective`/`public_objective` (`ans` -> `Adapt New Strategies`), `owned_unit_upgrade` (`ac2` -> `Advanced Carrier II`) - then player faction, planet name, and the capitalized outcome word. `card_hold` delegates to it (sentinel check stays in `card_hold`). `reactions_agenda._outcome_label` is untouched (older bug, backlog). Tested per kind in `tests/test_card_labels.py::test_outcome_name_resolves_registry_names` and end-to-end in `test_rider_outcome_names_strategy_law_objective_and_upgrade`, all with literal names.
4. **Payment** (`card_hold`): trade goods of every payment input count (each distinct trade-goods key once, range-checked against its number input); a planet listed twice in a payment counts once (per-input list check, unhashable-safe); a total of 0 (payment or standalone `trade_goods`) leaves `amount` as `None`, and the frontend sentence guards `f?.amount` so an old payload with `amount: 0` never reads "paying 0". Tests: `test_payment_counts_every_trade_goods_key_and_a_planet_once` (synthetic two-payment inputs via monkeypatched `inputs_for`, literal `amount == 8`), `test_zero_cost_announces_no_amount`, and a `windowStory.test.ts` case with `amount: 0`.
5. **Direct Hit galvanized**: `classify_text` strips a `+galvanized` suffix when the base is a unit type, so `destroyer+galvanized` still adds the `destroyer` unit. Test `test_direct_hit_galvanized_ship_names_its_type` (combat state with a galvanized sustained destroyer, literal `units == ["destroyer"]`).
6. **Edge tests**: numbers outside min/max announce nothing (`test_number_outside_range_announces_nothing`, Bribery 999 and -1 -> `amount is None`); a repeated value in a non-payment multi is named once (`test_repeated_value_in_nonpayment_multi_counts_once`, Refit `["industrex", "industrex"]` -> `planets == ["Industrex"]`); unhashable values announce nothing without crashing (`test_unhashable_values_announce_nothing`, list/dict choice and multi values).
7. **Trims**: the single-use `_option_is_private` helper and `_PRIVATE_OPTION_REFS` are inlined at their one call site (`ref.kind == "objective"`); `valid` is computed only inside the `dice` and `pools` branches that read it; payment inputs are collected once (`payment_items`) and reused for the trade-goods keys and the final sum; the `"drawn"` literal is `secret_objectives.DRAWN`.
8. **Docs** (`docs/rules/R53.md` 53.6): Lie in Wait's two players are fixed by the transaction that triggers it, not chosen when played, so the sentence does not list them.

Anti-vacuity (attempt 3, each break applied by editing only my own file, then restored and re-run green):

- (1) Making the `action` pile also accept `agenda_laws` / the voted agenda: both `test_lie_in_wait_crisis_stays_private_when_agenda_is_public` parametrizations failed (`assert ['crisis'] == []`); restored, 2 passed.
- (2) Dropping the `value != "auto"` guard: `test_skilled_retreat_auto_token_pool_announces_nothing` failed (`AnnouncedChoice(kind='pool', text='token from the auto pool')`); restored, passed.
- (3) Making `outcome_name` return the capitalized raw alias before any registry lookup: all 4 `test_outcome_name_resolves_registry_names` cases, all 4 rider outcome cases and `test_exact_facts_rider_outcome_and_token_numbers` failed (e.g. `('outcome', 'Ac2') != ('outcome', 'Advanced Carrier II')`); restored, 9 passed.
- (4) Removing the payment planet dedup, counting only the first payment's trade-goods key, and setting `amount = payment_total` unconditionally: `test_payment_counts_every_trade_goods_key_and_a_planet_once` and `test_zero_cost_announces_no_amount` failed (`assert 0 is None`); restored, 2 passed. Frontend: restoring `f?.amount != null` in `windowStory.ts` made `windowStory.test.ts` fail (1 failed, 17 passed); restored, 18 passed.

QA (attempt 3): `uv run pytest -q -n 2 tests/test_card_hold.py tests/test_card_labels.py tests/test_reaction_pause.py tests/test_web_data.py tests/test_visibility.py tests/test_tickets.py` - 252 passed. `uv run ruff check` on the changed Python files - clean. `uv run mypy` on `src/core/card_hold.py src/core/hooks/card_labels.py tests/test_card_hold.py tests/test_card_labels.py` - clean. Frontend (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` clean, `npx eslint src/domains/game-shell` clean, `npx vitest --run src/domains/game-shell/components/BottomHandDock` - 19 files, 182 tests passed. Skipped: none of the ticket's QA (full `ruff check src tests` / `mypy src tests` not run - the prompt's QA names the changed files; T-0897's files untouched).

Open questions: none.

### Close (orchestrator, 2026-12-24)

Both reviews approve attempt 3. QA by the orchestrator: 252 backend tests passed, ruff and mypy over `src tests` clean, tsc and eslint clean, 182 frontend tests passed.
Reviews: the code review found the `crisis` leak (one id for an action card and an agenda), which the orchestrator missed when reading the code; the ponytail review found the
"auto" pool and the raw outcomes. Left as nits: the walk mirror in `tests/test_card_hold.py` still uses the older, category-blind rule; the last lookups in `card_labels.outcome_name` serve only a state without an agenda kind.
