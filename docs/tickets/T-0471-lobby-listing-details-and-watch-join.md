---
id: T-0471
title: Richer lobby listings and joining a running game as a spectator
status: done
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

The lobby browser can show, for each lobby or running game: seats taken / free / bots, map kind, content
set tags (PoK, Thunder's Edge, PAX), VP target, round and phase, and how long ago it last moved. Anyone on
the network can press Watch on a running game and see the board without a seat. The spectator sees exactly
what a seatless observer sees today: the redacted view, no hidden hands. They can never act.

## Context

- Listing: `LobbyListing{id,name,host_name,players,capacity,bots,status,url,own}` at
  `src/api/routers/network.py:242-254`. `GET /lobbies` at `:277-302`, UDP discovery in
  `src/api/lobby_discovery.py`, test `tests/test_lobby_discovery.py`.
- Seatless identity already exists: `src/api/seats.py:195-196` returns `Identity(network=True, member_id=...)`
  without `player_id`. Acting raises "You do not have a seat in this game." (`src/api/actor.py:40-45`).
  Web-data then uses strict observer projection (`src/api/actor.py:66-71`, `src/api/web_data.py:268-273`).
  WebSocket accepts it (`src/api/app.py:524-530,548`).
- What is missing: `POST /lobby/join` (`network.py:192-195`) is for a lobby. Check whether it refuses after
  `game_started`, and add a watch path that gives a seatless member token for a running game.
- Middleware 401 for unknown clients: `src/api/app.py:331-340`.
- Depends on T-0470 (same `network.py`). The VP target in the listing comes from T-0467 (`state.vps_to_win`).

## Steps

1. `src/api/routers/network.py` — extend `LobbyListing` with `vps_to_win`, `map_kind`
   (`"default" | "random" | "custom"`), `tags: list[str]` (content-set labels from the draft / state:
   `pok`, `thunders_edge`, `pax`), `round: int | None`, `phase: str | None`, `last_move_at: str | None`
   (ISO, from the injected clock; no `time.time()` in core), `seats: list[{kind: "human"|"bot"|"open"}]`.
   Advertise the same fields over discovery (`src/api/lobby_discovery.py`) so remote listings show them.
2. `src/api/routers/network.py` — `POST /lobby/watch {name}` works only while `game_started`. It returns
   `{member_id, name, token, spectator: true}` for a seatless member. Spectators do not count toward
   seats or bots. `LobbyView` / listing gains `spectators: int`.
3. `src/api/seats.py` — mark spectator identities (`Identity.spectator: bool`) so the frontend can render
   read-only. The existing seatless path keeps refusing every action.
4. `tests/test_network_game.py` — watch before start → 422; watch after start → token; the spectator's
   web-data has no other player's hand / secret objectives; any `POST` action as the spectator → 403/422.
   `tests/test_lobby_discovery.py` — new fields round-trip.

## Done when

- `GET /lobbies` rows carry the new fields for local and discovered lobbies.
- A spectator token opens the game read-only. Every mutating endpoint refuses it (actor guard green).

## QA

```bash
uv run pytest -q tests/test_network_game.py tests/test_lobby_discovery.py tests/test_actor_guard.py tests/test_web_data.py
uv run ruff check src/api/routers/network.py src/api/lobby_discovery.py src/api/seats.py
uv run mypy src/api/routers/network.py src/api/lobby_discovery.py src/api/seats.py
```

## Out of scope

- Accounts, global online counters, an internet-wide lobby list (we are LAN/ZeroTier only).
- Spectator chat. The spectator reads the in-game chat only if the existing rules allow it, with no change.
- Frontend (T-0475).

## Result

Changed files:

- `src/api/routers/network.py` — `LobbyListing` gains `vps_to_win`, `map_kind`, `tags`, `round`, `phase`,
  `last_move_at`, `seats` (`{kind}` summaries) and `spectators`; `LobbyView.spectators`; `NetworkMe.spectator`;
  `listing_details(ctx)` derives the details from live state (VP target, round, phase, per-seat human/bot
  kinds, content tags from enabled sources + PAX choice, last-move ISO from the current snapshot's commit
  time in the activity feed) and feeds both `GET /lobbies` and discovery; `POST /lobby/watch` (422 before
  the game starts, else a seatless spectator token with `spectator: true`).
- `src/api/lobby_discovery.py` — `LobbyAd` gains the same detail fields (with defaults, so older servers
  still parse); `build_ad` accepts caller-supplied game details and otherwise falls back to the draft
  (map kind from `mapString`: `""`→default, `"random"`→random, else custom; seat kinds from draft slots/
  owners; PAX tag from the draft); the UDP wire carries the fields, sanitised and tolerant of malformed
  optionals (older replies list with defaults).
- `src/api/seats.py` — `Identity.spectator`; spectators are stored apart from lobby members (never seated
  by draft reseating, never counted as players/bots), persisted in the seats JSON (old saves load with
  none), resolvable by token, kickable/leavable; `watch()`/`spectators()`/`spectator_count()`.
- Neighbour files (required for the public watch route to work remotely and for the actor guard to stay
  green — the ticket's `## Context`/QA name both): `src/api/app.py` (anonymous `/lobby/watch` allowed
  through the lobby-paths middleware for an open lobby; discovery responder passes `listing_details`),
  `src/api/actor.py` (`require_lobby_party` refuses spectators; `PublicJoin` docstring), and the one-line
  allow-list in `tests/test_actor_guard.py` (`/lobby/join` + `/lobby/watch`).
- Tests: `tests/test_network_game.py` (watch before start → 422; spectator web-data/`/state` hide other
  players' hands, secret objectives, held notes and the deck; spectator refused by `/turn/pass`, `/undo`,
  `/game/new`, `/network/seats`, lobby chat/draft/leave and private GETs; spectators not counted as
  players/bots/members and shown in the listing; kick kills a watch token; seats round-trip) and
  `tests/test_lobby_discovery.py` (detail fields round-trip over the wire, old-reply defaults, malformed
  optionals tolerated, `build_ad` draft/caller details, listing fields before/after start).

QA (all run in this session):

- `uv run pytest -q tests/test_network_game.py tests/test_lobby_discovery.py tests/test_actor_guard.py tests/test_web_data.py` → **494 passed**.
- `uv run ruff check` on all changed files → no issues.
- `uv run mypy src/api/routers/network.py src/api/lobby_discovery.py src/api/seats.py` (ticket QA) → no issues
  (also clean on `src/api/app.py`/`src/api/actor.py`).

### Anti-vacuity

Temporarily disabled the production changes by editing my own files (watch endpoint forced to 422 in
`network.py`; the `spectators` field dropped from `encode_reply` in `lobby_discovery.py`), then ran the new
tests: `test_spectator_token_is_observer_only_and_cannot_act` and
`test_spectator_not_counted_as_player_and_listed` failed (watch returned 422 instead of a token), and
`test_reply_round_trips_listing_details` failed with `AssertionError: spectators: 0 != 3`
(`tests/test_lobby_discovery.py:371`) — 3 failed, 2 passed. Restored both edits; the full QA set above then
ran green (494 passed).

Skipped: frontend QA and the full backend suite (out of scope per ticket). No server restart note beyond
the usual: `src/api/app.py` middleware/responder changed, so a restart is needed for a running server to
pick up watch/discovery details. Open questions: none. Note for the orchestrator/director: `POST /lobby/join`
still does not refuse after `game_started` (pre-existing behaviour; the ticket's step was to add the watch
path, which now exists and is the seatless route for a running game).

### Attempt 2

Reviewer fixes (privacy first):

- **SHOULD_FIX 1 (spectator hand leak):** new `seatless_viewer()` in `src/api/actor.py` (network identity
  with no seat and no see-everything right — spectators and pre-seating lobby members; local/host keep the
  active-player fallback, solo behaviour unchanged). Applied where the fallback leaked a private view:
  `src/api/routers/game.py` hand (empty lists for seatless), `src/api/routers/offers.py` (no offers —
  `offers_view(None)` listed everyone's), `src/api/routers/transactions.py` (empty transaction state).
  Also grepped the other `viewer or active_player_id` sites: `src/api/routers/thunders_edge.py` GET handed
  the active player's payment options to any viewer — seatless viewers now get empty `PaymentOptions`
  (board facts unchanged); `agenda.py` abstain and the Thunder's Edge POSTs are mutation routes already
  refused by the `ActorId` guard for spectators; `fleet_pool.py` GET reports only public board/capacity
  facts; web-data's strict branch already had no fallback (observer), and chat shows a seatless viewer
  only public messages. New test `test_spectator_private_views_are_empty` seeds an active player's hand,
  a pending offer, transaction partners and 7 TG, proves them to the owner/host (positive controls),
  then asserts a real watch token gets empties everywhere above.
- **SHOULD_FIX 2 (watch cap/dedup):** `MAX_SPECTATORS = 16` in `src/api/seats.py`; `watch(name, token=...)`
  returns the existing spectator when a token is re-sent, and raises `ValueError` → 422 beyond the cap.
  `WatchRequest` gained an optional `token`. Tested in
  `test_watch_dedupes_resent_token_and_caps_spectators` (same member/token back, count stays 1; 17th
  watcher 422; an existing watcher still re-enters a full room).
- **SHOULD_FIX 3 (spectator leave):** `require_lobby_party` now refuses spectators on every lobby-party
  route except `/lobby/leave`, which releases the watch token (`seats.leave` already removed the
  spectator). The flipped test now expects 200 on leave, then 401 on `/state` and `spectators == 0`;
  lobby chat/draft stay 403.
- NIT 7 done: `LobbyAd.seats` is `tuple[SeatKind, ...]` (`SeatKind` Literal in `lobby_discovery.py`), so
  the `# type: ignore` in `network.py` is gone. NIT 8 done in part: `POST /lobby/watch` is refused (422)
  once `winner_id` is set (`test_watch_after_game_end_is_422`); spectators already watching keep their
  read-only view of the final board (no clear-at-end pass — harmless and simpler). NIT 10 skipped: the
  lobby log is cleared when the game starts, so a `spectator_joined` entry would land in a fresh
  post-start log whose formatting of unknown codes I could not verify without touching the frontend.
- Reviewer items 4, 5, 6, 9: left as-is per instruction (notes only).

Anti-vacuity (attempt 2): temporarily disabled `seatless_viewer` (always `False`), restored the blanket
spectator refusal in `require_lobby_party`, and disabled the spectator cap — the three new/updated tests
(`test_spectator_private_views_are_empty`, `test_spectator_token_is_observer_only_and_cannot_act`,
`test_watch_dedupes_resent_token_and_caps_spectators`) all failed (cap test: `assert 200 == 422` with a
fresh token issued). Restored all three edits; full QA below ran green.

QA (attempt 2, all run in this session):

- `uv run pytest -q tests/test_network_game.py tests/test_lobby_discovery.py tests/test_actor_guard.py tests/test_web_data.py tests/test_ws_revalidate.py tests/test_offers.py tests/test_transaction.py tests/test_transaction_agenda.py tests/test_thunders_edge.py tests/test_status_api.py` → **583 passed**.
- `uv run ruff check` on all changed files → no issues.
- `uv run mypy` on `actor.py`, `seats.py`, `lobby_discovery.py`, `routers/{network,game,offers,transactions,thunders_edge}.py` → no issues.
