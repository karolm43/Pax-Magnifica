---
id: T-0513
title: Lobby chat and settings log use the game's chat store instead of a forked JSON store
status: done
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

The lobby chat and its settings-change log keep their own JSON store, separate from the in-game chat (`core.chat.ChatLog`).
Two stores mean two sets of bugs: T-0470 already saw the sequence number drop to 0 on a store swap. Players should see the
same chat behaviour in the lobby and in the game. This ticket moves the lobby log onto `ChatLog` with no visible change
except that the bugs of the fork disappear.

## Context

- Fork: `src/api/routers/network.py:128-153` (lobby log store), endpoints `GET/POST /lobby/chat` `:243-260`;
  T-0470 follow-ups (`docs/tickets/QUEUE.md` T-0470 row); T-0473 handles a `chat_seq` decrease on the client.
- Target: `src/core/chat.py` `ChatLog` (pure, no HTTP); how the game chat persists it (`rg -n "ChatLog" src`).
- Client: `frontend/src/domains/setup/room/useLobbyChat.ts`, `frontend/src/domains/network/useLobby.ts` (`chat_seq`).
- Tests: `tests/test_chat.py`, `tests/test_network_game.py`.

## Steps

1. `src/api/routers/network.py` - lobby chat + system lines stored in a `ChatLog` (one per lobby), persisted where the
   lobby meta is persisted; response shape unchanged (`chat_seq` monotonic across restarts).
2. Migrate an existing lobby log file once on load (or drop it with a one-line notice if migration is not worth it -
   write the choice in `## Result`).
3. `tests/test_chat.py` / `tests/test_network_game.py` - sequence never decreases across a reload; system lines and
   player lines interleave in order.

## Done when

- One chat store for lobby and game; the old store code is gone; tests above pass.

## QA

```bash
uv run pytest -q tests/test_chat.py tests/test_network_game.py tests/test_actor_guard.py
uv run ruff check src/api/routers/network.py src/core/chat.py
uv run mypy src/api/routers/network.py src/core/chat.py
```

## Out of scope

- Chat UI, in-game chat behaviour, faction offers, lobby guards.

## Result

- `src/core/chat.py`: `ChatMessage` gained `kind` (`"chat"`/`"system"`), `code`, `params`
  (and `sender`/`text` may be `None` for system lines); `ChatLog` gained a `high_water`
  seq that survives trimming and `cleared()`, an envelope `{"seq", "messages"}` JSON
  format (`to_json`/`parse`/`from_json` also accept the legacy bare list), a strict
  never-raising `ChatLog.parse(raw) -> (log, corrupted)` (the T-0512 corrupted criteria,
  now in core), and `append_entry(...)` for lobby/system lines that skip the in-game
  player/whisper validation. `post()` now also advances the high-water mark.
- `src/api/routers/network.py`: the forked lobby JSON store is gone — `_lobby_log` returns
  a `core_chat.ChatLog`, appends go through `core_chat.append_entry` (still bounded to
  `LOBBY_CHAT_LIMIT=200`), clears through `ChatLog.cleared()`, and `_ensure_clean_lobby_log`
  reads the corrupted flag from `ChatLog.parse`. Wire shape unchanged (`LobbyChatMessage`
  fields identical, `chat_seq` is the log's `last_seq` and never decreases across a clear).
  `src/api/lobby_draft.py` untouched (no helper needed there; `settings_events` dicts are
  adapted by `_append_lobby_log`).
- Migration (step 2 choice): migrate-on-load, no drop. The old lobby envelope is exactly
  `ChatLog`'s new envelope, so an existing `lobby_chat` meta loads as-is (seq high-water
  intact); the next save adds the `ChatMessage` fields `to`/`voice`/`kind`/`code`/`params`.
  Covered by `test_lobby_chat_migrates_pre_chatlog_store_on_load`.
- Tests: `tests/test_chat.py` (+3: high-water survives clear+JSON, system entry round-trip
  + legacy list loads, `parse` corruption flags); `tests/test_network_game.py` (+2:
  `test_lobby_chat_persists_through_chatlog_and_seq_never_decreases` — interleaved
  system/chat seq order, stored meta parses back through `ChatLog`, `chat_seq` holds across
  a reset clear and the next line continues the seq; the migration test above).

### Anti-vacuity

- Temporarily disabled `_append_lobby_log` in `src/api/routers/network.py` (edit tool,
  restored after): both new network tests FAILED — `test_lobby_chat_persists_...` on the
  interleaved-messages assertion and `test_lobby_chat_migrates_...` with
  `assert [6, 7] == [6, 7, 8]` (`tests/test_network_game.py:955`). Green again after restore
  (5 passed for the new-test selection).
- Temporarily broke `ChatLog.cleared()` in `src/core/chat.py` to drop the high-water
  (restored after): `test_chatlog_high_water_survives_clear_and_json` FAILED with
  `assert cleared.last_seq == 2` → `assert 0 == 2` (`tests/test_chat.py:120`). Green after restore.

### QA

- `uv run pytest -q tests/test_chat.py tests/test_network_game.py tests/test_lobby_discovery.py tests/test_lobby_draft_settings.py tests/test_actor_guard.py tests/test_ws_revalidate.py` → 498 passed.
- `uv run ruff check src/api/routers/network.py src/core/chat.py tests/test_chat.py tests/test_network_game.py` → no issues.
- `uv run mypy src/api/routers/network.py src/core/chat.py tests/test_chat.py tests/test_network_game.py` → success, no issues.
- `cd frontend; npx vitest --run src/domains/network src/domains/chat` → 14 files, 89 tests passed (no frontend change; wire shape unchanged).
- Skipped: frontend `tsc`/`eslint`/`build` (no frontend files touched). Open questions: none.

### Attempt 2

Reviewer fixes (all in `src/core/chat.py` unless noted):

1. **T-0512 corrupted criteria restored in full.** `ChatLog.parse(raw, *, require_envelope=False)`:
   the lobby store now parses with `require_envelope=True` (`src/api/routers/network.py`
   `_lobby_log`/`_lobby_log_corrupted`), where a bare-list container is corrupted and every
   entry must carry a string `kind` (missing/non-string `kind` → entry dropped, log flagged).
   The `kind="chat"` default now applies ONLY on the tolerant path (legacy bare-list game
   chat via `from_json`), which still loads clean.
2. **Hashability (nit).** `ChatMessage.params` is `field(default_factory=dict, hash=False)` —
   equality still distinguishes params, but the frozen `ChatMessage`/`ChatLog` hash again
   (params dicts and list-valued params are unhashable). Stored JSON/wire shape unchanged.
3. **`visible()` never emits `sender=None` (nit).** The in-game projection skips system
   (`kind != "chat"`) and sender-less entries, so every row fits the chat router's
   `ChatMessageView(sender: str)`; normal in-game rows are byte-identical.

Tests added: `tests/test_chat.py` — `test_chatlog_parse_envelope_strictness` (kind-less,
non-string-kind and bare-list all corrupted under `require_envelope`, clean/tolerant on the
game path), `test_chatmessage_hashable_despite_params`, `test_visible_never_emits_system_or_none_sender`
(includes building `ChatMessageView` rows); `tests/test_network_game.py` —
`test_lobby_log_kindless_and_bare_list_are_409` (all three payloads → 409 on `/lobby`,
`/lobby/chat` GET+POST; host reset clears).

Anti-vacuity (edit-tool reverts, restored after each): strictness reverted (`require_kind`
off + bare list accepted) → `test_chatlog_parse_envelope_strictness` and
`test_lobby_log_kindless_and_bare_list_are_409` FAILED (`assert 200 == 409`,
`tests/test_network_game.py:1396`); `hash=False` removed →
`test_chatmessage_hashable_despite_params` FAILED (TypeError: unhashable); `visible()` skip
removed → `test_visible_never_emits_system_or_none_sender` FAILED (extra `(2, None, None)`
system row, `tests/test_chat.py:240`). All green after restore.

QA: `uv run pytest -q tests/test_chat.py tests/test_network_game.py tests/test_lobby_discovery.py tests/test_lobby_draft_settings.py tests/test_actor_guard.py tests/test_ws_revalidate.py tests/test_web_data.py` → 567 passed. `ruff check` + `mypy` on `src/core/chat.py src/api/routers/network.py tests/test_chat.py tests/test_network_game.py` → clean. Frontend untouched this attempt (not rerun). Open questions: none.
