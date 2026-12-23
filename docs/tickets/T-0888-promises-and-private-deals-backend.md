---
id: T-0888
title: Promises and private deals in the engine - promise cards, chat proposals, privacy, Activity
status: open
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
uv run pytest -q -n auto --dist worksteal
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- The screens for it (T-0889) and the transaction window (T-0866).
- Enforcing promises, scores for trust, reminders, voice chat, Discord. The Trade card deal and the wash keep their flow (R47 47.4).
