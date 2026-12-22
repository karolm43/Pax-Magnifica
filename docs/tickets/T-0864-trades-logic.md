---
id: T-0864
title: Trades logic - both columns editable, requests from the partner's note catalogue, promises as debt tokens
status: done
owner: builder
scope: mixed
created: 2026-12-21
---

## Goal

Backend and frontend logic for the new Trades (spec `docs/plans/trades-rework.md`): at a trading table both players
may edit both columns - "you give" (own items) and "you get" (a request for the partner's TG, commodities and at most
one promissory note chosen from the catalogue of notes that partner could own; their hand stays hidden). Any edit
clears both Ready flags; the exchange runs on two Ready. "Promised for later" TG / commodity rows become debt tokens on
exchange. The look comes later (T-0866); this ticket ships working logic with minimal markup.

## Context

- Rules check 2026-12-21 (rulings agent): compatible with tirules (`R_transactions.md:12,16`, `R_promissory_notes.md:16-18,24-28`,
  `R_deals.md:10-18`, `F_hacan.md:13`). The proposed §47.1c text is in the rulings report quoted below in Steps 1.
- **Director decisions (user delegated authority 2026-12-21):**
  1. A player who cannot Ready because a requested note is missing reveals only that; accepted (like refusing a verbal
     request). The 422 text naming the note goes only to the player who clicked Ready.
  2. Catalogue = common notes of the partner's colour + their faction notes (`src/core/game_setup.py:71-95`). Foreign
     notes the partner holds can still be placed by the partner on their own column.
  3. One value per field per side; the last edit wins (no owned / requested split); any edit clears both Ready.
  4. Debt tokens get two kinds, `tg` and `commodities`; old saves load as `tg`.
  5. Bots value promise rows at 0 (non-binding); a bot that is asked for a note it does not hold removes it (counter)
     instead of stalling.
  6. Deal terms (§47.7) stay own-column only, validated against the side owner (no partner-hand dry run).
- Current code: `src/core/transaction_table.py` (`open_table` 85-99, `_validate_place` 113-150, `set_side` 153-168
  writes only `sides[player_id]`, `set_ready` 181-208, `_execute` 226-259, wash check 128-130 requires
  `holder == partner_id`); `src/core/transaction.py` (`TransactionSide` 57-83, `is_empty` 101-109, `validate_own_side`
  253-279, `side_value` / `bot_accepts` 683-712); `src/core/debt.py`; `game_state.py:1511-1526` (`TransactionTable`),
  `:2147` (`debt_tokens`); router `src/api/routers/transactions.py:73-94,120-201`; schemas `src/api/schemas/cards.py:12-138`.
- **Leak to fix:** `src/api/web_game.py:636-637` public `stamp = crc32(repr(sorted(t.sides.items())))` hashes note ids
  -> replace with a counter / salted value that carries no content.
- Bots: `src/engine/legal_social.py:123-273`, `src/engine/actions_social.py:48-99`.
- Frontend: `frontend/src/api/useBoardEditor.ts:42-126,636-701` (types + calls), `TradingTable.tsx`,
  `TransactionModal.tsx`, `transactionItems.tsx` in `frontend/src/domains/game-shell/components/TurnControls/`.
- Guards: `tests/test_actor_guard.py`, `tests/test_activity.py` (a promise adds a debt fact), `tests/test_ruling_coverage.py`.

## Steps

1. `docs/rules/R47.md` - add §47.1c (both columns open, catalogue, one note per side in total, Ready rule, promise rows
   -> debt tokens with kinds, promise-only table is not a transaction), mark 47.1a / 47.1b historical, §47.3 kinds,
   §47.4 wash check "Trade holder is one of the two parties", §47.5 ref -> 47.1c, §47.7 terms own-column only; renumber
   the second `47.6` (Space stations) to 47.8; fix the stale `POST /transactions/resolve` line; add "transactions stay
   legal while the end-of-turn window is open" (for T-0863).
2. `src/core/transaction.py`, `src/core/transaction_table.py`, `src/core/game_state.py`, `src/core/debt.py` - `set_side`
   takes a target side; validation by side owner at Ready / execute; requested note must be in the catalogue; promise
   fields; debt kinds + save migration; wash check fix; empty / value checks count promises.
3. `src/api/routers/transactions.py`, `src/api/schemas/cards.py`, `src/api/web_game.py` - target side in the request,
   `partnerNoteCatalog` in the state view, stamp without content.
4. `src/engine/legal_social.py`, `src/engine/actions_social.py` - bots handle partner edits and missing-note requests.
5. Frontend logic: `useBoardEditor.ts` types / calls; the existing table component gets a "you get" editor (steppers,
   catalogue cards, promise steppers) with plain markup - styling is T-0866.
6. Tests: `tests/test_transaction.py` (partner edits clear Ready, requested missing note blocks Ready, catalogue never
   leaks the hand, one note per side total, promises -> debt kinds, promise-only table across phases, wash by holder
   on partner side), `tests/test_debt.py` or existing debt tests (kinds, old save), `tests/test_transaction_agenda.py`,
   `tests/test_trade_deal.py`, `tests/engine/test_legal_choices.py`, a web-data test that the stamp has no note id;
   frontend vitest for the request editor by ARIA roles.

## Done when

- Two players can ask for and counter each other's items; exchange on two Ready; promises leave debt tokens.
- The partner's hand is never sent to the requester; the public stamp carries no content.
- Backend suite green (`-n auto`, including `tests/engine`), frontend tests green.

## QA

```bash
uv run pytest -q tests/test_transaction.py tests/test_transaction_agenda.py tests/test_trade_deal.py tests/rulings_general/test_rulings_deals.py tests/rulings_general/test_rulings_leaders_2.py tests/test_actor_guard.py tests/test_activity.py
uv run pytest -q -n auto --dist worksteal
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/api src/domains/game-shell/components/TurnControls
npx vitest --run src/domains/game-shell/components/TurnControls src/api
```

## Out of scope

- Trades look and the full-screen players view (T-0866), lobby / online, binding deal term kinds.

## Result

Implemented the Trades logic per director decisions 1-6 and `docs/rules/R47.md` §47.1c.

Changed files:
- Docs: `docs/rules/R47.md` (47.1c added, 47.1a/47.1b marked historical, 47.3 debt kinds, 47.4 wash check, 47.5 ref, 47.7 own-column terms, Space stations renumbered 47.8, stale route fixed, held end-of-turn note).
- Core: `src/core/{transaction,transaction_table,debt,game_state,save_migrations,activity}.py`.
- API: `src/api/{routers/transactions,schemas/cards,web_game,web_players,bot_http}.py`.
- Engine: `src/engine/{actions_social,legal_social}.py`.
- Frontend: `src/api/useBoardEditor.ts`, `TurnControls/{TradingTable,transactionItems,TransactionModal.test}.tsx`, `ActivityPanel/describeActivity.tsx`, generated `entities/data/activity.gen.ts`.
- Tests: `tests/{test_transaction,test_trade_deal,test_activity,test_cooperative_turn_end,engine/test_legal_choices,engine/test_parity_social}.py`, `tests/rulings_general/test_rulings_deals.py`.

QA (real outputs):
- `uv run pytest -q tests/test_transaction.py tests/test_transaction_agenda.py tests/test_trade_deal.py tests/rulings_general/test_rulings_deals.py tests/rulings_general/test_rulings_leaders_2.py tests/test_actor_guard.py tests/test_activity.py` (+ contract/sync/migrations/parity): **668 passed** (targeted ticket list after final edits, including `test_activity.py`, `test_activity_contract.py`, `test_frontend_contracts_sync.py`, `test_save_migrations.py`, `test_parity_social.py`).
- `uv run pytest -q -n 4 tests/factions tests/engine/test_legal_choices.py`: **2282 passed**.
- `uv run ruff check src tests`: **No issues found**.
- `uv run mypy src tests`: **No issues found**.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json`: **No errors found**.
- `cd frontend && npx eslint src/api src/domains/game-shell/components/TurnControls`: **No issues found**.
- `cd frontend && npx vitest --run src/domains/game-shell/components/TurnControls src/api`: **PASS 105, FAIL 0**.
- Skipped: `uv run pytest -q -n auto --dist worksteal` (full suite; orchestrator runs it, per instruction).

### Anti-vacuity

Done by temporarily editing/commenting the production hunk, running the named test, then restoring and re-running green.
- `test_any_edit_clears_both_ready_and_edit_racing_ready`: with `new_table.ready = []` commented out in `set_side`, failed at `tests/test_transaction.py:422` (`assert ['p1'] == []`); restored -> green.
- `test_stamp_changes_on_every_edit_and_carries_no_content`: with `new_table.stamp += 1` commented out, failed at `tests/test_transaction.py:573` (`assert False = all(...)`); restored -> green.
- `test_requested_missing_note_only_tells_the_player_who_clicked_ready`: with the own-side `_holds_note` Ready check disabled, failed at `tests/test_transaction.py:482` (wrong error detail from execute validation instead of `You do not hold <note> - remove it to continue.`); restored -> green.
- `test_catalogue_never_depends_on_the_hand`: with the hand appended into `note_catalog`, failed at `tests/test_transaction.py:550` (`Left contains one more item: 'red_ceasefire'`); restored -> green.
- `test_promise_rows_become_debt_tokens_with_kinds_and_promise_only_table`: with promise debt giving disabled in `_give_debts`, failed at `tests/test_transaction.py:651` (`assert {} == {...}`); restored -> green.
- `test_debt_kinds_and_old_saves_load_as_tg`: with the schema 3->4 `debt_token_kinds` wrap disabled, failed at `tests/test_transaction.py:677` (`ValidationError ... Input should be a valid dictionary, input_value=4`); restored -> green.
- `test_promise_adds_a_debt_fact`: with `_debt_facts` removed from `_facts`, failed at `tests/test_activity.py:931` (`assert [] == [...]`); restored -> green.
- `test_a_requested_note_the_bot_lacks_is_countered_not_stalled`: with `_counter_side` short-circuited to `None`, failed at `tests/engine/test_legal_choices.py:209` (`the bot stalled on an impossible request`); restored -> green.
- `Trade request editor` first frontend test: with `putTheirs` dropping the target argument, failed at `TransactionModal.test.tsx:313` (`expected 'p1' to be 'p2'`); restored -> green.

Existing callers of `set_side` (own-side default when `target_player_id` is omitted) and `TransactionTable` (new fields default) keep working; router and engine callers pass the target where needed. Open questions: none.

### Attempt 2

Fixed all MUST/SHOULD review items:
- Execution never leaks the other side's invalid item: `_execute` validates the other side without raising; if invalid, clears their Ready, keeps the clicker's Ready, commits a 200, and names nothing in the response, web-data, Activity feed or WebSocket (note, fragment, action card, secret covered; anything else goes through the same `validate_side` path).
- Ready carries the public `stamp` from web-data (required in `TransactionTableReadyRequest`, sent by UI and bots). A stale stamp returns the neutral `The table changed - refresh and try again.` without setting Ready or committing; the UI refreshes on the rejection. Flow harness/direct flow callers and `TableReady` action/bot_http/parity migrated.
- A standing requested missing note is shown as a removable card on the owner's column; owner edits of other fields merge and succeed, only Ready refuses until the note is removed. Core and vitest cover both.
- Side edits are a per-field merge: router passes `model_fields_set`, core overlays only sent fields, UI sends only the changed field. Owner deal terms stay owner-only and survive partner/omitting edits; stale-window edits keep other fresh fields.
- Partner edits accept only trade goods, commodities, promises and one catalogue note; every other field is refused with the same neutral text regardless of whether the partner holds the item (and deal terms are owner-only).
- Debt kinds are exposed per kind in web-data (`{tg, commodities}`), with return controls per kind and Return all working across mixed kinds (HTTP + vitest).
- Trade step-3 deals skip trade-goods/commodity ownership at Ready (they arrive after replenishing) but validate every other component before debts or the free secondary are granted.
- Bot counter drops every requested component the bot lacks (note, fragments, relics, action cards, secret objectives, planets, captured units) and offers only core-accepted counters.
- Restart test writes a table with requests/promises to a real EventStore file, loads it in a new app and completes it.
- Cleanup: removed unused `total_held_tokens`, one `debtFactText` helper in describeActivity, `SocialSide.from_side` builds the bot counter side.
- `docs/rules/R47.md` §47.1c marks stamp-on-Ready and per-field merge as our own table procedure (not a tirules claim).

Changed files (Attempt 2): `docs/rules/R47.md`; `src/core/{transaction_table,debt,activity}.py`; `src/api/{schemas/cards,routers/transactions,web_players,bot_http}.py`; `src/engine/{actions_social,legal_social}.py`; `frontend/src/api/useBoardEditor.ts`; `frontend/src/domains/game-shell/components/TurnControls/{TradingTable,TransactionModal,transactionItems,TransactionModal.test}.tsx`; `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`; `frontend/src/domains/player/components/{DebtTokens/DebtTokens,PlayerTab/board/CommandWing}.tsx`; `frontend/src/domains/strategy/cards/Trade.tsx`; `frontend/src/entities/data/{types,activity.gen}.ts`; tests `tests/test_transaction.py`, `tests/test_trade_deal.py`, `tests/test_transaction_agenda.py`, `tests/rulings_general/test_rulings_deals.py`, `tests/engine/{test_legal_choices,test_parity_social}.py`, `tests/factions/{flow_harness,test_flows_action_cards,test_flows_ghost}.py`.

QA (Attempt 2, real outputs):
- `uv run pytest -q tests/test_transaction.py tests/test_transaction_agenda.py tests/test_trade_deal.py tests/rulings_general/test_rulings_deals.py tests/rulings_general/test_rulings_leaders_2.py tests/test_actor_guard.py tests/test_activity.py tests/test_activity_contract.py tests/test_frontend_contracts_sync.py tests/test_save_migrations.py tests/engine/test_parity_social.py tests/test_bot_seat.py`: **712 passed**.
- `uv run pytest -q -n 4 tests/factions tests/engine/test_legal_choices.py tests/engine/test_parity_social.py tests/engine/test_bot_runner.py tests/test_save_migrations.py`: **2323 passed**.
- `uv run ruff check src tests`: **No issues found**; `uv run mypy src tests`: **No issues found**.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json`: **No errors found**.
- `cd frontend && npx eslint src/api src/domains/game-shell/components/TurnControls src/domains/game-shell/components/ActivityPanel src/domains/player src/domains/strategy/cards/Trade.tsx src/entities/data/types.ts`: **No issues found**.
- `cd frontend && npx vitest --run src/domains/game-shell/components/TurnControls src/domains/game-shell/components/ActivityPanel src/api`: **PASS 334, FAIL 0**.
- Skipped: full suite `uv run pytest -q -n auto --dist worksteal` (orchestrator runs it).

### Anti-vacuity (Attempt 2)

Each production hunk was temporarily disabled, the named test run, captured failing, then restored and rerun green:
- Execution leak: disabling the `_other_side_valid` branch made `test_other_side_invalid_at_execute_drops_their_ready_without_leak[note]` fail at `tests/test_transaction.py:842` (`422 == 200`, detail named `blue_an`).
- Stale Ready: disabling the stamp check made `test_stale_ready_is_refused_neutrally_and_never_executes` fail at `tests/test_transaction.py:885` (`200 == 422`).
- Owner standing request: disabling the standing-missing-note exemption made `test_owner_edits_while_requested_note_stands_and_removes_it` fail at `tests/test_transaction.py:917` (`422 == 200`).
- Per-field merge: replacing `_merge_side` with `return side` made `test_stale_window_field_edits_do_not_wipe_fresh_edits` fail at `tests/test_transaction.py:985` (`assert (2 == 2 and 0 == 2)`).
- Partner field limit: disabling the `PARTNER_FIELDS` check made `test_partner_may_only_edit_request_fields_with_same_refusal_text` fail at `tests/test_transaction.py:1018` (`200 == 422`).
- Debt kind return: forcing `/debt/return` to `kind="tg"` made `test_commodity_debts_split_and_http_return` fail at `tests/test_transaction.py:1064` (`{'commodities': 2, 'tg': 2} == {'tg': 3, 'commodities': 1}`).
- Deal currency exemption: removing the deal currency zeroing in `_validate_own_ready` made `test_deal_ready_does_not_demand_future_trade_goods_or_commodities` fail (`ValueError: You cannot give 1 trade goods - has only 0.`).
- Bot counter components: short-circuiting `_counter_side` to `None` made `test_bot_counter_drops_every_requested_component_it_lacks` fail at `tests/engine/test_legal_choices.py:248` (`assert ([])` no table_side offered).
- UI requested-note card: disabling `requestedMissingNote` made the vitest `shows a requested note the owner lacks as a removable card` fail (no `Remove from deal` button).
- UI changed-field-only: sending `{...mine, tradeGoods}` made `edits another own field while the missing request stands` fail at `TransactionModal.test.tsx:370` (13 extra fields in body).
- UI stale refresh: removing `await refresh(true)` on error made `refreshes the table view after a stale-stamp Ready is refused` fail at `TransactionModal.test.tsx:322` (`invalidateQueries` called 0 times).

Open questions: none.

### Attempt 3

Final review items fixed:
- Standing `trade_secondary` / `wash` no longer lock a table after the Trade step ends: `clear_trade_flags` (called when `pending_strategy` closes in `_finish_primary`, skip-flow, elimination and Coup) clears both flags on open tables, clears both Ready flags and bumps the stamp when anything changed. `_validate_place` checks each flag only when that field is sent, and `_execute` drops stale flags outside Trade so they never execute; an old save's leftover flag recovers through partial edits and ordinary Ready. Tests cover each flag, step end without a deal, both players editing/completing an ordinary trade, and old-save recovery.
- Passive bot side cleanup now uses the same core `transaction.drop_unheld_components` helper as the autonomous bot counter (`engine.legal_social._counter_side`), dropping/clamping every unheld component through one implementation; a passive bot no longer withdraws Ready forever (test: impossible side cleaned, next Ready completes the trade).
- `TradingTable.tableStamp` is a required prop (default removed; both callers already pass the web-data stamp).
- New `GameState.table_stamp_seq` gives newly opened/prefilled tables monotonic stamps across close/reopen/reset; a delayed Ready with the old table's stamp is refused. Stamp remains an integer with no table content (web-data shape unchanged).
- `_sent_fields` inference branch removed: `fields=None` is an explicit full-side replace; test callers that edit the partner's column now pass their `fields`.
- `test_other_side_invalid_at_execute_drops_their_ready_without_leak` now includes relics; fixed the garbled owner-request sentence in `docs/rules/R47.md` §47.1c.

Changed files (Attempt 3): `docs/rules/R47.md`; `src/core/{game_state,transaction,transaction_table,strategic_action,skip_flow,elimination,action_budget}.py`; `src/core/hooks/reactions_stop.py`; `src/engine/legal_social.py`; `frontend/src/domains/game-shell/components/TurnControls/TradingTable.tsx`; tests `tests/test_transaction.py`, `tests/test_trade_deal.py`, `tests/test_bot_seat.py`.

QA (Attempt 3, real outputs):
- `uv run pytest -q tests/test_transaction.py tests/test_transaction_agenda.py tests/test_trade_deal.py tests/rulings_general/test_rulings_deals.py tests/rulings_general/test_rulings_leaders_2.py tests/test_actor_guard.py tests/test_activity.py tests/test_activity_contract.py tests/test_frontend_contracts_sync.py tests/test_save_migrations.py tests/engine/test_parity_social.py tests/test_bot_seat.py`: **719 passed** (306.28s).
- `uv run pytest -q -n 4 tests/factions tests/engine/test_legal_choices.py tests/engine/test_parity_social.py tests/engine/test_bot_runner.py tests/test_save_migrations.py`: **2323 passed** (787.35s).
- `uv run ruff check src tests --exclude tests/test_tables_api.py`: **No issues found** (`tests/test_tables_api.py` is another builder's untracked off-limits file with 12 pre-existing lint issues); `uv run ruff check <changed files>`: **No issues found**; `uv run mypy src tests`: **No issues found**.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json`: **No errors found**.
- `cd frontend && npx eslint src/api src/domains/game-shell/components/TurnControls src/domains/game-shell/components/ActivityPanel src/domains/player src/domains/strategy/cards/Trade.tsx src/entities/data/types.ts`: **No issues found**.
- `cd frontend && npx vitest --run src/domains/game-shell/components/TurnControls src/domains/game-shell/components/ActivityPanel src/api`: **PASS 334, FAIL 0**.
- Skipped: full suite `uv run pytest -q -n auto --dist worksteal` (orchestrator runs it).

### Anti-vacuity (Attempt 3)

Each production hunk was temporarily disabled, the named test run, captured failing, then restored and rerun green:
- Clear flags on step close: skipping `transaction_table.clear_trade_flags(state)` in `_finish_primary` made `test_trade_only_flag_clears_when_step_ends_and_table_still_trades[flag0]` fail at `tests/test_trade_deal.py:230` (`assert True is False` for `trade_secondary`); restored -> green (2 passed).
- Flags validated only when sent: removing the `"trade_secondary" in fields` / `"wash" in fields` guards made `test_old_save_with_leftover_trade_flag_recovers[trade_secondary]` raise at `tests/test_trade_deal.py:275` (`ValueError: Only the Trade holder choosing players for the free secondary can offer it.`); restored -> green (2 passed).
- Stale flags never execute: disabling the `_execute` stale-flag clearing made both `test_old_save_with_leftover_trade_flag_recovers` params fail at `tests/test_trade_deal.py:292` (`ValueError: The Trade deal can only be agreed while choosing players for Trade.`); restored -> green (4 passed with the step-close tests).
- Passive bot shared helper: forcing `_clean_passive_bot_side` to return `None` made `test_passive_bot_side_drops_requested_components_it_lacks` fail at `tests/test_bot_seat.py:192` (Ready was not cleared / impossible side stayed); restored -> green.
- Reopen stamp monotonic: making `_next_stamp` reuse `0` made `test_closed_and_reopened_table_never_matches_the_old_stamp` fail at `tests/test_transaction.py:1174` (`assert 200 == 422`: delayed Ready accepted the new table); restored -> green.
- Relic leak parameter: disabling `_other_side_valid` in `_execute` made `test_other_side_invalid_at_execute_drops_their_ready_without_leak[relic]` fail at `tests/test_transaction.py:850` (`assert 422 == 200`); restored -> green.
- The `_sent_fields` cleanup is an explicit-full-replace refactor with migrated callers (no new behaviour beyond removing the inference branch); `tableStamp` required prop is compile-checked by `tsc`; R47.md sentence fix is docs-only.

Open questions: none.

### Attempt 4 (tests only)

Added tests only; no production code changed.
- `tests/test_trade_deal.py`:
  - `test_trade_flag_and_ready_clear_on_every_real_step_end` parametrized over `way` (`elimination`, `skip`, `coup`) and both flags (`trade_secondary`, `wash`): opens the Trade-step table with the flag and Ready set, ends the step through the real entry point (`elimination.eliminate` of the holder, `skip_flow.skip_player`, `action_cards.play_action_card(..., "coup")`), asserts the flag/Ready clearing and stamp sequence higher. Real outcomes documented: elimination leaves the open table entry (holder gone) cleared with stamp higher; `skip_player` resets the turn and clears every open table, so the monotonic `table_stamp_seq` records the bumped stamp; Coup (after clearing Trade's internal `_when_fired` marker so the declared-action window is offered) holds the end-of-turn window in this setup, so the table survives cleared and the branch also handles a handed-over turn.
  - `test_reset_turn_preserves_stamp_sequence_for_a_reopened_table`: loads an old-save-shaped state (no `table_stamp_seq`), `action_budget.reset_turn` clears the table, reopening gets a higher stamp, and Ready with the old stamp is refused with `The table changed`.

QA (Attempt 4, real outputs):
- `uv run pytest -q tests/test_trade_deal.py tests/test_transaction.py tests/test_bot_seat.py`: **81 passed** (165.25s).
- `uv run ruff check tests/test_trade_deal.py`: **No issues found**; `uv run mypy tests/test_trade_deal.py`: **No issues found**.
- `git diff --stat -- src`: identical before any test edit and after all restores for every production file we touched; globally the concurrent tree gained only another builder's off-limits `src/api/routers/audio.py` (`+3`) during this round, which this round never touched.

### Anti-vacuity (Attempt 4, tests only)

Each production call/hunk was temporarily removed with the edit tool, the named test run, captured failing, then restored:
- `elimination._clear_pending_primary`'s `clear_trade_flags(state)` removed -> `test_trade_flag_and_ready_clear_on_every_real_step_end[elimination-flag0]` failed at `tests/test_trade_deal.py:341` (`assert True is False`, flag still set); restored -> green.
- `skip_flow._clear_blockers`'s `clear_trade_flags(state)` removed -> `... [skip-flag0]` failed at `tests/test_trade_deal.py:368` (`assert 1 > 1`, stamp sequence not advanced before table reset); restored -> green.
- `reactions_stop.coup_detat`'s `clear_trade_flags(state)` removed -> `... [coup-flag0]` failed at `tests/test_trade_deal.py:365` (`assert True is False`, surviving table kept the flag); restored -> green.
- `action_budget.reset_turn`'s stamp-sequence loop removed -> `test_reset_turn_preserves_stamp_sequence_for_a_reopened_table` failed at `tests/test_trade_deal.py:383` (reopened stamp stayed `0`, not `> old_stamp`); restored -> green.
- `strategic_action._finish_primary`'s `clear_trade_flags(state)` removed -> `test_trade_only_flag_clears_when_step_ends_and_table_still_trades[flag0]` failed at `tests/test_trade_deal.py:238` (`assert True is False`); restored -> green.

Open questions: none.
