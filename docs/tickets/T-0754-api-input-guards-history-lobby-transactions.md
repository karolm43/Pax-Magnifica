---
id: T-0754
title: Three API routes answer 4xx instead of 500 on odd input (history goto, lobby watch token, transactions state)
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

Out-of-range history steps, spectator tokens with unusual characters, and a transaction query while the
active player id is stale return a clean client error or an empty answer, never a server error.

## Context

- Source: `docs/audit/2026-12-19/API_SCHEMA_FUZZ.md` rows 25, 26, 30 (reproducers in its Details section).
- History: `src/api/routers/history.py:81-89` `post_history_goto(seq: int)` -> `StateService.goto`
  (`src/api/state_service.py:349-352`) -> `EventStore.goto` (`src/core/event_store.py:317-331`); a seq beyond
  SQLite INTEGER raises `OverflowError` at `:324`. No range check anywhere.
- Tokens: `src/api/seats.py` uses `hmac.compare_digest(str, str)` at `283`, `285`, `291`, `296`, `307`
  (`resolve`, `:271-317`) and `434` (`watch`, `:413-454`); a non-ASCII str raises `TypeError`.
- Transactions: `src/api/routers/transactions.py:120-156`; viewer guarded at `:131`, but `:138` reads
  `state.players[active]` unguarded (`KeyError` when `active_player_id` names a missing player, reachable via
  `/god-mode/patch`, `PUT /state`, an old snapshot).

## Steps

1. `src/api/routers/history.py` - bound `seq` (FastAPI `Path(ge=0, le=2**63 - 1)`), so an out-of-range seq is
   a 422.
2. `src/api/seats.py` - one small helper that compares tokens as bytes
   (`hmac.compare_digest(a.encode("utf-8", "surrogatepass"), b.encode("utf-8", "surrogatepass"))`); use it at
   all six call sites. A non-ASCII wrong token is simply "no match".
3. `src/api/routers/transactions.py:138` - treat an `active` that is not in `state.players` like no active
   player.
4. Tests (extend the existing modules; find them with `rg -ln "history/goto|lobby/watch|transactions/state" tests`):
   goto with the fuzz seq -> 422; `/lobby/watch` with the fuzz non-ASCII token after one real spectator ->
   not 500; `/transactions/state` with `active_player_id` patched to a missing id -> 200.

## Done when

- The three reproducers of `API_SCHEMA_FUZZ.md` return non-5xx.
- Each new test fails with its production line reverted (anti-vacuity), green after.
- `tests/test_actor_guard.py` green.

## QA

```bash
uv run pytest -q tests/test_actor_guard.py tests/test_transaction.py tests/test_tickets.py
uv run pytest -q -n auto -k "history or lobby or seat or spectator or transaction" tests
uv run ruff check src/api/routers/history.py src/api/seats.py src/api/routers/transactions.py
uv run mypy src/api/routers/history.py src/api/seats.py src/api/routers/transactions.py
```

## Out of scope

- A `GameState` validator tying `active_player_id` to `players`; the other `state.players[...]` reads listed
  by explore (only `transactions.py:138` is a reported 5xx); the sustain trace 5xx (T-0753).

## Result

Changed files:

- `src/api/routers/history.py` â€” `post_history_goto(seq: int = Path(ge=0, le=2**63 - 1))`.
- `src/api/seats.py` â€” `_token_matches` compares token bytes (`utf-8`, `surrogatepass`); used at all six
  `resolve`/`watch` call sites.
- `src/api/routers/transactions.py` â€” `get_transaction_state` ignores an `active_player_id` absent from
  `state.players`.
- `tests/test_api.py` â€” `test_history_goto_out_of_range_is_422`.
- `tests/test_network_game.py` â€” `test_watch_non_ascii_token_is_not_500` (fuzz payload, JSON-escaped).
- `tests/test_transaction.py` â€” `test_transactions_state_with_stale_active_player_is_200`.

QA (all run in this session):

- `uv run pytest -q tests/test_actor_guard.py tests/test_transaction.py tests/test_tickets.py` â€” 374 passed.
- `uv run pytest -q -n auto -k "history or lobby or seat or spectator or transaction" tests` â€” 408 passed.
- `uv run ruff check src/api/routers/history.py src/api/seats.py src/api/routers/transactions.py` â€” clean.
- `uv run mypy src/api/routers/history.py src/api/seats.py src/api/routers/transactions.py` â€” clean.
- Targeted new tests â€” 3 passed.
- Skipped: full suite, e2e, fuzz/schemathesis, arena (per brief).

### Anti-vacuity

- `test_history_goto_out_of_range_is_422`: reverted the `Path(...)` bound -> failed with
  `OverflowError: Python int too large to convert to SQLite INTEGER` at `src/core/event_store.py:324`;
  restored -> 422, green.
- `test_watch_non_ascii_token_is_not_500`: reverted `_token_matches` to `hmac.compare_digest(given, expected)`
  -> failed with `TypeError: comparing strings with non-ASCII characters is not supported` at `src/api/seats.py:89`;
  restored -> 200, green.
- `test_transactions_state_with_stale_active_player_is_200`: removed `and active in state.players` -> failed
  with `KeyError: 'ghost'` at `src/api/routers/transactions.py:141`; restored -> 200, green.

Open questions: none.
