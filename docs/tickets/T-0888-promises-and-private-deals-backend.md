---
id: T-0888
title: Promises and private deals in the engine - promise cards, chat proposals, privacy, Activity
status: done
owner: builder
scope: backend
created: 2026-12-23
---

## Goal

Two players can agree on anything and the game remembers it: a promise with its own text and, if they want, debt tokens; a proposal in the chat that both
accept; and a private version of both that nobody else can read. The game reminds, it never enforces.

## Context

- Spec: `docs/plans/promises-and-deals.md` (agreed 2026-12-23). Rules frame: `docs/rules_tirules/R_deals.md`, `docs/rules/R47.md` 47.3, 47.6, 47.7.
- **Promise**: from, to, own text (required unless debt is given), optional debt (`tg`, `commodities`), public or private, state open / kept / broken. Any phase, any turn,
  neighbour or not. It is not a promissory note: no card, objective or note limit counts it. Debt given without a text works as today.
- **State.** Promises live in `GameState`, beside `debt_tokens` (`src/core/game_state.py:2160`, shape holder > issuer > kind). Default empty; old saves load.
  Give, keep and break change no `PlayerState` record, so that `player_undo._others_changed` (`src/core/player_undo.py:95`) does not block the author.
- **Ending**: only the holder. Kept: the debt tokens of this promise go back (`debt.return_debt_tokens`). Broken: tokens stay until returned as today, Activity says so.
  A private broken promise shows its text to the table only when the holder asks for it.
- **Debt of a private promise** must be separable from public debt: `src/api/web_players.py:668-676` sends the full `debt_tokens` to every viewer, and
  `activity._debt_facts` (`src/core/activity.py:1305`) reports every change. `visibility.py:43-45` redacts only the `private` part of a player, so a new field of `GameState` needs its own
  redaction for a player, a spectator, the save-independent projections and the setup payload.
- **Activity has no viewer** (`GET /history/activity`, `src/api/routers/history.py:56`): labels and facts of a private promise carry only the two players. Labels are built in
  `src/core/settle_labels.py`; decide there what `cooperative._KEEP_LABELS` does with the new prefix.
- **Proposal**: "I give ... / You give ...", each side with components, debt and promises. Agree, Decline, Change (a counter-proposal that replaces the old one).
  - The chat is stored outside the game state and Undo does not touch it (`src/core/chat.py`, key `"chat"`). The message carries the proposal's id and a copy to show; whether it is still open is
    decided by the game state. After an Undo of the agreement the proposal is open again, never half accepted.
  - `chat.visible():247` skips every kind but `chat`; the router view (`src/api/routers/chat.py:24-47`) has no `kind` and `params`. A third player gets a private proposal like a whisper: that it exists, not what is in it.
  - On Agree, in one step: validate everything, create the promises, and open a filled-in transaction with what can change hands now. Model: `open_deal_table` (`src/core/transaction_table.py:577`,
    `prefilled=True`). Both still press Ready there; the transaction rules do not change (47.1, 47.1c). If something is no longer possible, nothing happens and the answer says so.
  - An error text never names what is in the other player's hand (compare `transaction_table.py:482-515`).
- **Bots** write neither. A bot answers a proposal with `transaction.bot_accepts` (`src/core/transaction.py:837`); promises are worth 0. Map or refuse the new actions in `src/api/bot_http.py`.
- Guards: `tests/test_actor_guard.py` (every route has an actor and uses it), `tests/test_activity_contract.py`, `tests/test_frontend_contracts_sync.py` (`scripts/gen_frontend_contracts.py` writes `activity.gen.ts`), `tests/factions/test_flow_coverage.py`.

## Steps

1. `docs/rules/R47.md`: a new section for promise cards and proposals (table aid, never enforced, privacy, who closes), source "user decision 2026-12-23".
2. `+src/core/promises.py`: give, keep, break, reveal; `src/core/game_state.py`, `src/core/settle_labels.py`, `src/core/save_migrations.py` only if a default is not enough.
3. `+src/core/proposals.py`: create, change, decline, agree; `src/core/chat.py`, `src/core/transaction_table.py` for the filled-in table.
4. `+src/api/routers/promises.py` for both, `src/api/routers/chat.py`, `src/api/schemas/**`, `src/api/app.py` (router), `src/api/bot_http.py`.
5. `src/api/web_players.py`, `src/core/visibility.py`, `src/core/activity.py` with `ActivityPanel/describeActivity.tsx` and the generated types: public and private version of given, kept, broken.
6. `+tests/test_promises.py`, `+tests/test_proposals.py`, `tests/test_activity.py`, `tests/test_web_data.py`.

## Done when

- A gives B a promise with text and 2 trade goods of debt; B marks it kept and the tokens are back; marked broken, Activity says it.
- A test sends a private promise and a private proposal with a marker text and marker amounts, then searches **every** output for a third player and a spectator: web-data, debt fields, `/history/activity`,
  `/history`, the chat, WebSocket messages, error answers. The marker is nowhere; that the two have a private deal is visible.
- Agree on a proposal creates the promises and one filled-in table; when one part is impossible, nothing is created.
- Undo of give and of Agree leaves no orphan promise, token or accepted proposal.
- An old save loads and shows its debt unchanged. Bots finish a game in which they are offered proposals.

## QA

```bash
uv run pytest -q tests/test_promises.py tests/test_proposals.py tests/test_chat.py tests/test_transaction.py tests/test_activity.py tests/test_activity_contract.py tests/test_frontend_contracts_sync.py tests/test_web_data.py tests/test_visibility.py tests/test_player_undo.py tests/test_actor_guard.py tests/engine/test_parity_social.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- The screens for it (T-0889) and the transaction window (T-0866).
- Enforcing promises, scores for trust, reminders, voice chat, Discord. The Trade card deal and the wash keep their flow (R47 47.4).

## Result

### Risk cases (written before the code)

`P` = `tests/test_promises.py`, `Q` = `tests/test_proposals.py`.

| What can break | Test |
| --- | --- |
| A private promise (text, amounts) in any output for a third player, a spectator, an unseated host's table view: web-data, debt fields, `/state`, `/history`, `/history/activity`, `/chat`, `/transactions/state`, `/ws`, own action answers | P `test_private_promise_marker_is_in_no_output` |
| The same for a private proposal, its change, its agreement and its filled-in table | Q `test_private_proposal_marker_is_in_no_output` |
| Error answers to a stranger, and to a partner whose offer failed because of the other hand | P `test_errors_never_carry_private_content`, Q `test_impossible_part_creates_nothing_and_names_no_hand` |
| The table an agreed private proposal fills in: `/state` showed the content of every transaction table and waiting Trade deal to third players (older leak, found by the marker test) | Q `test_projections_hide_the_content_of_a_table_and_a_trade_deal`, `test_private_proposal_marker_is_in_no_output` |
| Projections (`project_strict`, `project_for_viewer`, `observe`), not only the routes | P `test_projections_hide_a_private_promise`, Q `test_projections_hide_a_private_proposal` |
| Labels in `/history` and inside `player-undo:` labels | P `test_private_promise_marker_is_in_no_output` (runs give, keep, break, undo, redo) |
| A reconnecting client (first message of a new WebSocket) | both marker tests (socket opened after the deal) |
| Private debt beside public debt of the same two players, partly returned by hand | P `test_private_debt_is_apart_from_public_debt`, `test_tokens_returned_by_hand_are_not_returned_twice` |
| Two open promises, one part paid by hand | P `test_tokens_returned_by_hand_are_not_returned_twice` |
| `/debt/give` asked for private debt would silently make it public | P `test_private_debt_is_returned_by_hand_and_never_given_loose` |
| Closing twice, or by the giver / a stranger | P `test_only_the_holder_ends_a_promise_and_only_once` |
| A private broken promise shows its text only on request; amounts stay hidden | P `test_reveal_shows_the_text_and_never_the_amounts` |
| Giver or holder eliminated | P `test_eliminated_player`, Q `test_eliminated_player` |
| Seat taken over by a bot: it answers like any bot (65.10), also when the components are impossible now | Q `test_covering_bot_answers_like_any_bot`, `test_bot_declines_components_that_are_not_possible_now` |
| Any phase, not the giver's turn, not a neighbour | P `test_any_phase_and_not_a_neighbour` |
| Components proposed in any phase or turn, or to a non-neighbour | Q `test_components_are_proposed_any_time_and_checked_on_agree`, `test_components_during_an_agenda` |
| Two answers to one proposal at the same moment | Q `test_second_answer_is_refused` |
| Agree after the hand, the trade goods or the turn changed | Q `test_impossible_part_creates_nothing_and_names_no_hand`, `test_components_are_proposed_any_time_and_checked_on_agree` |
| Change over a change; a private talk must not become public by a change | Q `test_change_over_change_stays_private` |
| Undo / redo by the player and by the host of give, keep, break, agree | P `test_undo_of_give_keep_and_break`, Q `test_undo_of_agree_opens_the_proposal_again` |
| The chat survives Undo, so an undone proposal's id must not be used again | Q `test_undone_proposal_id_is_never_used_again` |
| Old save without the fields; save and load with an open promise and proposal | P `test_old_save_loads_with_its_debt_unchanged`, Q `test_save_and_load_keep_an_open_proposal` |
| Boosts pruned by a promise although the game did not move on | P `test_promises_do_not_prune_boosts` |
| Bots: accept, refuse, and play on after being asked | Q `test_bot_answers_like_at_the_table`, `test_bots_play_on_after_proposals`, `test_bots_finish_a_game_with_proposals` |
| Bug report: any player may write one, and the file on the host's disk holds the whole state by design. Listing and loading are host only; no answer quotes the state | P `test_bug_report_answers_carry_no_private_content`, `test_a_broken_bug_report_is_refused_without_quoting_it` |
| Save download | no test: host only (`HostOnly`), the whole game file by design |
| A client without a seat token in a network game | P `test_logged_out_client_gets_nothing` |
| A host without a seat sees everything, private deals included (existing policy, 44.2a) | P `test_unseated_host_sees_everything_by_policy` |
| Voice line / lobby chat share `ChatLog` | existing `tests/test_chat.py`, `tests/test_network_game.py` |

### Changed files

- New: `src/core/promises.py`, `src/core/proposals.py`, `src/api/routers/promises.py`, `src/api/schemas/promises.py`, `tests/test_promises.py`, `tests/test_proposals.py`,
  `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.promises.test.tsx`.
- Core: `game_state.py` (`promises`, `private_debt_tokens`, `proposals`, all empty by default, so no save migration), `debt.py` (`private` ledger), `visibility.py`, `activity.py`,
  `chat.py`, `transaction_table.py` (`open_filled_table`, shared with the Trade deal), `settle_labels.py`, `cooperative.py`.
- API: `app.py`, `bot_http.py` (note only), `routers/chat.py` (`kind`, `params`), `routers/transactions.py` (`/debt/return` takes `private`), `schemas/`, `web_game.py`
  (`gameState.promises`, `gameState.proposals`), `web_players.py` (`privateDebtTokens`).
- Frontend: `describeActivity.tsx`, generated `activity.gen.ts`. Rules: `docs/rules/R47.md` 47.9.
- Guards: `tests/engine/test_route_coverage.py` (7 routes exempt: bots write neither), `tests/test_settle_label_classification.py`, `tests/test_activity.py`, `tests/test_web_data.py`.

### For the reviewer

- **Older leak fixed here.** `/state` and `/ws` sent the content of every open transaction table (the notes on it included) and of a waiting Trade deal to third players and spectators,
  although 47.1c says only the two sides know it. An agreed private proposal goes through that table, so `visibility.redact_private_deals` now cuts it for everybody else.
- Choices the spec leaves open, written in 47.9: the author may take an open proposal back (Decline); a change of a private proposal stays private. (Two more choices of
  attempt 1, about covering bots and components, were reversed in attempt 2.)
- An open hold-play window blocks the new routes like `/transactions` (they change the game state).

### QA

- `pytest`: the 12 files of `## QA` plus 33 older files on debt, chat, tables, labels, visibility, seats and bots: **1746 passed**.
- `ruff check src tests`: clean. `mypy src tests`: clean (922 files). `gen_frontend_contracts.py --check`: up to date.
- `npx tsc --noEmit -p tsconfig.app.json`: 0 errors. `npx eslint` on `ActivityPanel`: clean. `npx vitest --run .../ActivityPanel`: 46 files, 252 passed.
- `test_bots_finish_a_game_with_proposals` plays to a winner with a target of 2 points and takes about 15-35 s. A one-off run with the normal target also finished (round 9, 22 proposals).
- Skipped: the full pytest suite (orchestrator), Playwright (no screens in this ticket).

### Anti-vacuity

Each production change was broken by an edit, the tests ran red, the edit was undone and the final run above is green.

| Broken on purpose | Red test: assertion |
| --- | --- |
| Private promises not redacted | P `test_private_promise_marker_is_in_no_output`: `('p3', '/api/public/game/g/web-data')`; 6 failed |
| Private ledger not redacted | P `test_projections_hide_a_private_promise`: `['73219', '86427'] == []`; 6 failed |
| Private debt kept in the public ledger | P `test_private_debt_is_apart_from_public_debt`: `{'tg': 5} == {'tg': 3}`; 10 failed |
| Private proposals not redacted | Q `test_private_proposal_marker_is_in_no_output`: `('p3', '/state')`; 2 failed |
| Table content not redacted | Q `test_private_proposal_marker_is_in_no_output`: `/state`; 2 failed |
| Trade deal not redacted | Q `test_projections_hide_the_content_of_a_table_and_a_trade_deal`: `['73219', '86427'] == []` |
| Activity tells private texts | `test_promise_entries_public_and_private[True]`: `{('promise', ...)} == set()`; 3 failed |
| Chat sends private content | Q `test_private_proposal_marker_is_in_no_output`: `('p3', '/chat')` |
| Kept returns no tokens | P `test_give_keep_returns_the_tokens`: `{'p2': {'p1': {'tg': 2}}} == {}`; 4 failed |
| Tokens paid by hand ignored | P `test_tokens_returned_by_hand_are_not_returned_twice`: `0 == 2` |
| Refusal passes the core reason on | Q `test_impossible_part_creates_nothing_and_names_no_hand`: `'... has only 0.' == 'This proposal is no longer possible.'` |
| Agreement makes public promises | Q `test_change_over_change_stays_private`: `[('c', False)] == [('c', True)]`; 3 failed |
| No table on Agree | Q `test_agree_creates_the_promises_and_one_filled_table`: expected 1, got 0; 8 failed |
| Covering bot answers | Q `test_covering_bot_does_not_answer_for_the_person`: `'agreed' == 'open'` |
| Number from the state, not the chat | Q `test_undone_proposal_id_is_never_used_again`: `[1] == [2]` |
| Labels not in `_KEEP_LABELS` | P `test_promises_do_not_prune_boosts`: `[] == ['b1']` |
| web-data without the private ledger | `test_web_data_promises_and_debt_per_viewer`: `[] == [2]`; 2 failed |
| No headline for `promise.broken` | `describeActivity.promises.test.tsx`: both `promise.broken` cases |

### Attempt 2

Fixes for the ten review points. Where attempt 1 above disagrees (its QA counts, the row "Covering bot answers"), this section is right.

1. Components may be proposed at any time. Only Agree checks the phase, the pair and both hands; the proposal stays open and the refusal never names the other hand.
2. A bot covering an absent player's seat answers like any bot; it declines components that are impossible now.
3. Promises are found by number, not by place. A new proposal number is above every number in the state and in the chat; a new promise number is above every one in the state.
   After an Undo of the newest promise its number is free again (promises have no chat message to clash with).
4. A state without players is redacted too (`project_for_viewer`, `project_all_redacted`).
5. Bug reports: the claim in attempt 1 was wrong, see the corrected risk row. **Behaviour change:** `GET /bug-report` is now host only (it listed the start of every description to
   every player; the frontend does not call it), and a broken report is refused without quoting the state. `bug_reports/README.md` says so.
6. A host without a seat sees private deals (existing policy); written in 47.9 and pinned by a test. A logged-out client gets 401 on every output and a closed socket.
7. Agree with either player eliminated gives a clear refusal and changes nothing.
8. Tokens returned by hand are written down at once (`Promise.paid`), so Kept never takes newer loose debt. Limit, in 47.9 and pinned by `test_a_hand_return_counts_loose_tokens_first`:
   a token does not say which debt it stands for, so older loose tokens count as returned first.
9. Tests: all nine labels public and private, Decline by both sides, Undo of Change, `observe()`, status codes in `Table.outputs()` (this showed that `/undo/mine` of another player had
   been a 403 all along; the player's own is now read too), the two weak asserts replaced, the promise fact line in the feed.
10. Limits: 5 open proposals per pair, 10 promises per proposal; closed proposals leave the state with their chat message. One clone per action; one label helper (`settle_labels.deal_step`).

Extra files: `src/api/bug_reports.py`, `src/api/routers/bug_report.py`, `bug_reports/README.md`.

QA: `pytest` on 47 files (those of attempt 1 plus the bug report tests): **1825 passed**. `ruff check src tests`, `mypy src tests` (922 files), `gen_frontend_contracts.py --check`, `tsc`, `eslint`:
clean. `vitest` on `ActivityPanel`: 46 files, 254 passed. Skipped: the full pytest suite, Playwright (no screens).

#### Anti-vacuity (attempt 2)

Each change was undone by an edit, the tests ran red, the file was restored (hash of `src/` and `tests/` equal before and after), then the QA above ran green.

| Point: broken on purpose | Red test: assertion |
| --- | --- |
| 1: legal transaction needed at creation | Q `test_components_are_proposed_any_time_and_checked_on_agree`: `ValueError: You cannot make a transaction with this player now`; 8 failed |
| 1: author's hand checked at creation | Q `test_author_may_offer_what_they_get_later`: `ValueError: You cannot give 9 trade goods - has only 3.` |
| 2: covering bot skipped | Q `test_covering_bot_answers_like_any_bot`: `'open' == 'agreed'`; 2 failed |
| 2: impossible components stay open for a bot | Q `test_bot_declines_components_that_are_not_possible_now`: `'open' == 'declined'`; 5 failed |
| 3: promise found by place | P `test_a_promise_is_closed_and_shown_by_its_number`: `[(2, 'open', ...)] == [(2, 'broken', ...)]`; 2 failed |
| 3: promise number = list length + 1 | P `test_a_promise_is_found_by_its_number`: `[2, 3, 3] == [2, 3, 4]` |
| 3: proposal number from the chat only | Q `test_numbers_after_a_bug_report_without_chat`: `[1, 2, 3, 1] == [1, 2, 3, 4]`; 2 failed |
| 4: no redaction without players | P `test_projections_of_a_state_without_players_hide_it_too`: `['zzmarker', '73219', '86427'] == []`; 2 failed |
| 5: players may list reports | P `test_bug_report_answers_carry_no_private_content`: `200 == 403` |
| 5: refusal quotes the state | P `test_a_broken_bug_report_is_refused_without_quoting_it`: `['zzmarker', '73219'] == []` |
| 7: eliminated player not checked | Q `test_eliminated_player`: `Regex pattern did not match`; 4 failed |
| 8: hand returns not written down | P `test_new_loose_debt_is_not_taken_by_kept`: `{} == {'tg': 2}`; 3 failed |
| 8: paid amounts shown to others | P `test_projections_hide_a_private_promise`: `{} == {}` and `paid == {}`; 1 failed |
| 9: no fact line for a promise | `describeActivity.promises.test.tsx` "tells the public text of a promise as a fact": `Unable to find an accessible element with the role "listitem"` |
| 10: closed proposals kept | Q `test_closed_proposals_leave_the_state_with_their_message`: `[(1, 'declined'), ...] == [(2, 'open'), (503, 'open')]` |
| 10: no limit of open proposals | Q `test_limit_of_open_proposals_per_pair`: `DID NOT RAISE ValueError` |

### Attempt 3

1. `gameState.proposals` in web-data now carries `give` and `get`: a public proposal for everybody, a private one only for its two players (the others get no such keys).
   Type `ProposalData` in `frontend/src/entities/data/types.ts`. **T-0889 must list open proposals from `gameState.proposals`, not only from the chat:** the message can be gone after
   500 newer ones, and a loaded bug report has no chat.
2. 47.9 now says when a closed proposal is dropped (by the next new proposal or change) and that an Undo may bring it back, still closed. This corrects point 10 of attempt 2.
   The comment of `Proposal.replaces` says that its target may be gone.
3. 47.9 now names a source for each sentence: the plan, another section, or a ruling. Accepted by the user on 2026-12-24 and added to `docs/plans/promises-and-deals.md` (3.4, 4.6, 4.7):
   5 open proposals per pair, 10 promises per proposal, hand returns pay loose debt first and then the oldest open promise.
4. `debt._note_paid` takes the oldest open promise by number, not by place in the list.
5. `test_limit_of_open_proposals_per_pair` asserts the returned states.
6. The bot answer goes through `agree`, which works on its own clone, so a refusal half-way leaves nothing (`test_bot_answer_that_fails_half_way_leaves_nothing`).

Still `⚠️ ASSUMPTION` in 47.9, awaiting the user:

- Kept does not return again what already went back by hand, and does not touch newer loose debt.
- Binding terms (47.7) are not part of a proposal.
- If either player is out of the game, nobody can agree any more.

(The other ten of attempt 3 were answered by the user on 2026-12-24, see `### Closing fixes`.)

QA: `pytest -n 4` on promises, proposals, activity, web-data, both bug report files, visibility, hidden information walk, contracts sync and tickets: **459 passed**.
`ruff check src tests`, `mypy` on the 6 changed Python files, `gen_frontend_contracts.py --check`, `tsc`, `eslint` (`types.ts`, `ActivityPanel`): clean. `vitest` on `ActivityPanel`:
46 files, 254 passed. Skipped: the other files of attempt 2 and the full pytest suite, Playwright (no screens).

#### Anti-vacuity (attempt 3)

Same method as in attempt 2 (undone by an edit, red, restored with equal hashes, green in the QA above).

| Point: broken on purpose | Red test: assertion |
| --- | --- |
| 1: web-data without the terms | Q `test_private_terms_are_read_by_the_two_after_the_message_is_gone`: `KeyError: 'give'`; 5 failed |
| 1: private terms not redacted | Q the same test: `('p3', '/api/public/game/g/web-data')`; 6 failed |
| 4: oldest by place in the list | P `test_a_hand_return_pays_the_oldest_promise_by_number`: `{2: {'tg': 2}, 1: {'tg': 1}} == {1: {'tg': 2}, 2: {'tg': 1}}` |
| 5: no limit of open proposals | Q `test_limit_of_open_proposals_per_pair`: `DID NOT RAISE ValueError`; 2 failed |
| 6: bot answers on the caller's state | Q `test_bot_answer_that_fails_half_way_leaves_nothing`: `[Promise(...)] == []` |

### Closing fixes

- `visibility.redact_private_deals` builds the redacted promise with `model_copy(update=...)` into a new list instead of assigning the fields. The result is the same; the guard
  `test_pola_stanu_zmienia_tylko_modul_wlasciciel` is green without an exception.
- `web_data.build_web_data`: a state without players and without a viewer is projected too; it used the raw state (`test_web_data_without_players_hides_private_deals`).
- 47.9: ten assumptions became "user decision 2026-12-24"; three are left (list in attempt 3).

QA: `pytest -n 4` on central points, visibility, promises, proposals, web-data and tickets: **191 passed**. `ruff` and `mypy` on the 3 changed Python files: clean.
Skipped: the full pytest suite (orchestrator), frontend (unchanged).

Anti-vacuity: the guard was red before the change (`Naruszenie punktu centralnego`). Raw state without players put back: `test_web_data_without_players_hides_private_deals`,
`['zzmarker', '73219', '86427'] == []`. Dropping `text`, `paid` or `hidden` from the copy turns 3, 1 and 6 older tests red. Restored with equal hashes, green in the QA above.

### Open questions

None.
