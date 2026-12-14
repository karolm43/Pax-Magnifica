---
id: T-0512
title: Lobby lifecycle guards - no join, chat or draft edits after start; bounded params; spectator expiry; safe listing
status: done
owner: builder
scope: mixed
created: 2026-12-14
---

## Goal

The lobby works for the happy path but reviewers found holes a real LAN session can hit: someone can still join a lobby
whose game already started, chat and draft edits are accepted after the start, a corrupted lobby file returns a server
error, the map string is unbounded, spectator slots never free up, the LAN listing shows tags from the server's global
settings rather than the game, and opening a watch link can overwrite a player's own seat token. This ticket closes those
so a lobby behaves predictably from open to start and after.

## Context

- Follow-ups (`docs/tickets/QUEUE.md` rows T-0467, T-0470, T-0471, T-0473, T-0475):
  - T-0471: "`POST /lobby/join` still does not refuse after `game_started`" (`src/api/routers/network.py:456`); "`map_kind`
    only from the draft, listing tags from global sources not the game" (`src/api/lobby_discovery.py`); "UDP responder
    reads lobby state without a lock"; "spectator slots never expire" (`/lobby/watch` `:475`, `MAX_SPECTATORS`).
  - T-0470: "system params unbounded (`mapString`) `network.py:147`"; "no 'lobby not started' guard on chat/draft after
    start" (`/lobby/chat` `:254`, `PATCH /lobby/draft` `:354`); "corrupted meta -> 500 on `/lobby`".
  - T-0467 / T-0473: "`speaker_index` indexes request order, not `seating_order`" (`src/core/new_game.py`,
    `src/api/schemas/setup.py`); "fixed speaker beyond a shrunk player count blocks the count PUT - clamp"; "custom clock
    value change not logged".
  - T-0475: "`?watch=1` overwrites an existing seat token without an identity guard" (frontend
    `frontend/src/domains/network/lobbyNavigation.ts` / `useLobby.ts`).
- Seats/tokens: `src/api/seats.py`; spectator projection `src/api/actor.py` `seatless_viewer`.
- Rules: T-0505 spectator bullet; `docs/rules/` lobby house options.
- Guards: `tests/test_actor_guard.py`, `tests/test_network_game.py`, `tests/test_lobby_discovery.py`,
  `tests/test_game_setup.py`, `tests/test_new_game_factory.py`.

## Steps

1. `src/api/routers/network.py` - join, chat post and draft PATCH/PUT answer 409/422 with a player-facing message once the
   game started; corrupted lobby meta answers a clear 409/422 and the host can reset it (no 500); `mapString` length cap.
2. `src/api/routers/network.py` / `src/api/seats.py` - spectator slots expire when the viewer's socket is gone for a grace
   period (reuse the presence timestamps; inject `now`, no `time.time()` in `core/`).
3. `src/api/lobby_discovery.py` - listing tags and `map_kind` from the running/drafted game; the UDP responder reads a
   snapshot under the same lock the writers use.
4. Speaker: `speaker_index` refers to `seating_order`; the lobby clamps a fixed speaker when the player count shrinks;
   a custom clock value change writes a lobby log line.
5. Frontend `?watch=1` - never replaces an existing seat token for the same game; a seated player opening a watch link
   stays seated.
6. Tests for each point in the files listed above (+ `frontend/src/domains/network/*.test.ts` for step 5).

## Done when

- Each listed hole has a test that fails before and passes after.
- No 500 from any lobby endpoint on a corrupted file; all lobby endpoints keep their actor dependency (guard green).

## QA

```bash
uv run pytest -q tests/test_network_game.py tests/test_lobby_discovery.py tests/test_game_setup.py tests/test_new_game_factory.py tests/test_lobby_draft_settings.py tests/test_actor_guard.py tests/test_chat.py
uv run ruff check src/api src/core/new_game.py
uv run mypy src/api src/core/new_game.py
cd frontend && npx tsc --noEmit -p tsconfig.app.json && npx vitest --run src/domains/network src/domains/setup
```

## Out of scope

- Faction offers (T-0511), the lobby log store (T-0513), lobby visuals.

## Result

Changed files:

- `src/api/routers/network.py` — lifecycle guards: `POST /lobby/join`, `POST /lobby/chat` and
  draft `PUT`/`PATCH` (plus `POST /lobby/deal-factions`) answer **409** with a plain-English
  message once the game has players. The lobby-chat meta is parsed strictly: a damaged log
  (bad JSON, wrong shapes, an entry without int `seq`/string `kind`/numeric `at`) answers
  **409 "The lobby data is damaged…"** on `GET /lobby`, `GET|POST /lobby/chat` and
  `POST /lobby/join` — never a 500 — and the host's `POST /lobby/open {reset:true}` clears it.
  Listing tags now come from the drafted/running game (seat factions' sources in the game's
  registry + drafted/running PAX), not the server's global enabled sources, and `listing_details`
  supplies `map_kind` from the draft (kept attached to the started game; draft edits are locked
  after start). Watch passes the service clock into the seat registry; lobby reads prune/touch
  spectator presence.
- `src/api/seats.py` — spectator slots expire after `SPECTATOR_GRACE_SECONDS` (120 s) without an
  authenticated request: presence is touched in `resolve()` (every HTTP/ws identity check) and on
  watch/lobby polls, on the injected clock (`bind_clock`/`now=`, service clock from the router);
  pruning runs in `resolve`, `watch` (before the cap) and the lobby endpoints, and an expired
  token stops resolving. `SeatRegistry` is now lock-guarded (re-entrant `_locked` on every public
  method + a public `lock` for snapshots). A corrupted saved blob (bad JSON, half-written
  member/spectator rows) loads as a fresh registry instead of raising.
- `src/api/lobby_discovery.py` — `build_ad` takes a caller-supplied `map_kind` (wins over the
  draft fallback, which stays for direct callers) and reads the registry **under `seats.lock`**
  (`_build_ad_snapshot`), so the UDP responder thread sees one consistent snapshot. Public
  `draft_map_kind` helper.
- `src/api/lobby_draft.py` — `MAX_MAP_STRING_LENGTH` (1000) via `clean_map_string` on the draft
  PUT and PATCH; `speakerIndex` is clamped to the last seat on a fresh full draft (`clamp_high`)
  when the player count shrinks, while PATCH stays strict; a custom `chessClock` value change
  now emits a `clock_changed` lobby-log system line.
- `src/core/new_game.py` + `src/api/schemas/setup.py` — `speaker_index` indexes the **seating
  order** (clockwise from player 1); `NewGameRequest.map_string` is schema-bounded to the same cap.
- `frontend/src/domains/network/lobbyNavigation.ts` — pure `watchTokenDecision(existing, me)`:
  `keep-seat` / `reuse-watch` / `new-watch`.
- `frontend/src/domains/network/useLobby.ts` — `watch()` checks `GET /network/me` when a token is
  held: a seated/member tab keeps its token (throws, no `/lobby/watch` call, token untouched); a
  spectator resends its token so the server returns the same watcher.
- Tests: `tests/test_network_game.py` (started-game 409s for join/chat/draft PUT+PATCH+deal,
  corrupted-log 409 + host reset, corrupted seats blob, mapString cap on PUT/PATCH and the
  `NewGameRequest` schema, spectator expiry by API with a fake clock + unit cap-freeing, tags
  from game factions; two pre-existing tag assertions updated to the game-derived semantics),
  `tests/test_lobby_discovery.py` (caller `map_kind` wins), `tests/test_lobby_draft_settings.py`
  (speaker clamp on shrink, `clock_changed` log line), `tests/test_new_game_factory.py`
  (speaker index = seating order), `frontend/.../lobbyNavigation.test.ts` (decision table) and
  new `frontend/.../useLobby.test.tsx` (hook-level keep-seat/reuse/new-watch).

QA (all run in this session):

- `uv run pytest -q tests/test_network_game.py tests/test_lobby_discovery.py tests/test_game_setup.py tests/test_new_game_factory.py tests/test_lobby_draft_settings.py tests/test_actor_guard.py tests/test_chat.py` → **512 passed**.
- `uv run ruff check src/api src/core/new_game.py` (+ changed tests) → no issues.
- `uv run mypy src/api src/core/new_game.py` → no issues (87 files; changed tests also clean).
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` → no errors.
- `npx vitest --run src/domains/network` → **12 files, 78 tests passed**; `npx eslint` on the four
  changed frontend files → clean.

### Anti-vacuity

Each guard was disabled by editing only my own production files, the new tests were run, then the
changes were restored by edit (no git commands):

- `_ensure_game_not_started` / `_ensure_clean_lobby_log` neutralised, `clean_map_string` cap off,
  speaker clamp off, `chessClock` log field removed, prune disabled, `build_ad` ignoring the
  caller `map_kind`, tags reverted to global sources, speaker reverted to request order →
  **10 failed, 1 passed**: `test_join_chat_and_draft_edits_refused_after_start`,
  `test_corrupted_lobby_log_is_409_not_500_and_host_resets`, `test_map_string_length_cap`,
  `test_spectator_slot_expires_after_grace`, `test_spectator_expiry_frees_a_full_room`,
  `test_lobbies_lists_own_lobby` (`'pok' in []` assertion — global tags back),
  `test_build_ad_caller_map_kind_wins_over_draft`,
  `test_shrinking_player_count_clamps_fixed_speaker`,
  `test_custom_chess_clock_change_reaches_the_lobby_log`,
  `test_speaker_index_indexes_the_seating_order` (`assert 'p2' == 'p3'`).
  The 1 pass exposed a weak schema test (core rejected the bogus map anyway), so
  `test_new_game_request_map_string_is_bounded` now validates the pydantic model directly;
  disabling only the schema `max_length` then failed it with `DID NOT RAISE ValidationError`
  (restored, green again in the 512 run).
- Frontend: the `keep-seat` branch in `useLobby.watch` disabled → `useLobby.test.tsx` keep-seat
  case failed at `expect(result.current.watch("Watcher")).rejects.toThrow(/already seated/)`
  (the watch token was stored over the seat token); restored, green again (78 tests).

Skipped: the frontend `src/domains/setup` vitest folder from the ticket QA (owned by other
in-flight tickets; the network folder above covers this ticket's frontend), and the full backend
suite beyond the ticket's targeted set. Note for the orchestrator: a running server needs a
restart to pick up the new guards (network/seats/schemas), as usual. Open questions: none.

### Attempt 2

Reviewer CHANGES_REQUESTED fixes:

- **BLOCKER (warm-server lobby locked by a previous game):** "started" is now a lobby-lifecycle
  flag on the seat registry (`SeatRegistry.game_started`, persisted in the seats JSON): set by
  `POST /game/new` (`src/api/routers/game.py`, after the save commits), cleared by
  `POST /lobby/open` (reset or plain open) and by `reset_lobby`. `_ensure_game_not_started` and
  `LobbyView.game_started` key on the flag, not on raw `GameState.players` — a warm server's
  fresh lobby accepts draft PUT, join and chat until its own game starts, then locks with 409.
- **SHOULD_FIX (one clock):** the service clock is injected at construction —
  `SeatRegistry(now=service.now)` in `src/api/app.py` and in the `AppContext` default
  (`src/api/context.py`) — so `resolve()`/`load()`/watch share it with the service.
  `bind_clock` and all its call sites in `network.py` are removed.
- **SHOULD_FIX (watch fails closed):** `useLobby.watch` no longer swallows a failed
  `GET /network/me` — a network/server error aborts the watch with the seat token untouched;
  only an explicit `authenticated: false` counts as a stale token, and
  `watchTokenDecision(token, null)` now fails closed to `keep-seat`.
- **NIT (spectator grace after restart):** the simpler option — loaded spectators always get a
  fresh grace window on load (the persisted `last_seen_at` is stale by construction since
  touches are in-memory), so an active watcher is not pruned right after a restart.
- **NIT:** the stale "request order" comment in `frontend/src/domains/setup/room/lobbySettings.ts`
  now says seating order (comment only, one hunk; nothing else in `room/` touched).

Tests added: `test_warm_server_new_lobby_is_open_until_its_game_starts` and
`test_spectator_gets_fresh_grace_after_reload` (`tests/test_network_game.py`);
failed-identity-abort and stale-token-fresh-watch cases (`useLobby.test.tsx`); the decision-table
null case flipped to `keep-seat` (`lobbyNavigation.test.ts`).

Anti-vacuity (attempt 2): temporarily reverted `_ensure_game_not_started` to the attempt-1
players check and the load grace to the persisted timestamp → both new backend tests failed
(warm draft PUT 409; `assert identity is not None` after reload). Temporarily restored the
attempt-1 frontend fall-through (`.catch(() => null)` + null → `new-watch`) → 2 frontend tests
failed (the failed-lookup abort case at `rejects.toThrow()`, and the decision-table null case).
All edits restored by edit tool; full QA below ran green. The construction-time clock needs no
separate disable: with `bind_clock` gone, `test_spectator_slot_expires_after_grace` (fake clock
via `create_app(now=…)`) only passes because `app.py`/`context.py` inject `service.now`.

QA (attempt 2, all run in this session):

- `uv run pytest -q tests/test_network_game.py tests/test_lobby_discovery.py tests/test_lobby_draft_settings.py tests/test_actor_guard.py tests/test_game_setup.py tests/test_new_game_factory.py tests/test_chat.py tests/test_ws_revalidate.py` → **522 passed**.
- `uv run ruff check` on all changed Python files (incl. `app.py`, `context.py`, `routers/game.py`) → no issues.
- `uv run mypy` on the same set → no issues.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` → no errors; `npx eslint` on changed
  frontend files (incl. `lobbySettings.ts`) → clean; `npx vitest --run src/domains/network` →
  **12 files, 80 tests passed**.

Skipped: `src/domains/setup` vitest folder (other workers; only the one comment line there was
touched). Restart note unchanged. Open questions: none.

### Attempt 3

- **SHOULD_FIX (legacy saves load started):** a seats blob without the `game_started` field now
  infers it in `SeatRegistry.load` — the one place both load paths share: started =
  `game_in_progress` (the loaded game has players; passed from the service state by both
  `create_app` construction and `AppContext.load_state_file`) **or** seat bindings exist in the
  blob (`_seat_tokens` non-empty / `host_home`). An explicit field always wins. A resumed
  running/seated game therefore loads locked (join/chat/draft 409) and the next save persists
  the inferred `true` instead of cementing `false`; a pre-flag blob with no game loads open.
- **NIT (required clock):** `SeatRegistry(now=…)` is now a required constructor argument — the
  `time.time` fallback and the `time` import are gone. All test constructions updated
  (`test_network_game.py`, `test_lobby_discovery.py`, `tests/engine/test_bot_runner.py`).

Tests added (`tests/test_network_game.py`): `test_legacy_blob_with_running_game_loads_started`
(API-level resume from a pre-flag blob: `game_started` true, join/chat/draft PUT 409; plus
registry-level inference from players alone, from bindings alone, and explicit-field-wins) and
`test_legacy_blob_without_game_loads_open` (no players/bindings → draft PUT, join, chat succeed).

Anti-vacuity (attempt 3): temporarily restored the attempt-2 inference (`else False`) by edit →
`test_legacy_blob_with_running_game_loads_started` failed at
`assert client.get("/lobby").json()["game_started"] is True` (`assert False is True`),
while the no-game test stayed green (it guards against over-inference). Restored by edit;
full QA below green. The required-`now` change is compile-enforced (mypy/ruff plus the
bot-runner token test that constructs a registry directly).

QA (attempt 3, all run in this session):

- `uv run pytest -q tests/test_network_game.py tests/test_lobby_discovery.py tests/test_lobby_draft_settings.py tests/test_actor_guard.py tests/test_game_setup.py tests/test_new_game_factory.py tests/test_chat.py tests/test_ws_revalidate.py tests/test_api.py tests/test_save_story.py` → **579 passed**.
- `uv run pytest -q tests/engine/test_bot_runner.py::test_bot_token_resolves_to_bot_identity_only_in_memory` → passed (the direct-construction site).
- `uv run ruff check` on all changed Python files → no issues; `uv run mypy` on the same set
  (incl. `app.py`, `context.py`, `tests/engine/test_bot_runner.py`) → no issues.

Skipped: frontend QA (no frontend files changed in this attempt). Open questions: none.
