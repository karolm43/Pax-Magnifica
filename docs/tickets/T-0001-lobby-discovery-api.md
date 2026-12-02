---
id: T-0001
title: Add lobby names, the lobby list endpoint and LAN discovery
status: done
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

A player who runs the game sees a list of lobbies opened by friends in the same
LAN / ZeroTier network, with the lobby name, the host's name, the number of taken
seats and whether it can still be joined. A guest can leave a lobby and their seat
becomes free again.

## Context

- Rules: `docs/rules/R44.md` §44.5b (spec of this block), §44.2 and §44.5a.
- Files to read: `src/api/seats.py`, `src/api/lobby_draft.py`,
  `src/api/routers/network.py`, `src/api/app.py` (identity middleware, `lifespan`),
  `src/api/__main__.py`, `packaging/launcher.py`, `tests/test_network_game.py`.
- Guards: `tests/test_actor_guard.py` (allows `LobbyParty` only for `/lobby/draft` -
  extend it to exactly `/lobby/draft` and `/lobby/leave`), `tests/test_locality_guard.py`.
- The frontend is built in parallel against the contract below. Do not rename fields.

### Contract

`POST /lobby/open` body (all optional, `extra="forbid"`):
`{"reset": bool=false, "name": str|null, "host_name": str|null, "listed": bool|null}`.
`null` keeps the stored value. Names are whitespace-normalised and cut to `MAX_NAME`.

`GET /lobby` (`LobbyView`) gains `name: str`, `host_name: str`, `listed: bool`.

`POST /lobby/leave` (`dependencies=[LobbyParty]`) -> `{"left": true}`. The host gets 422
"The host closes the lobby instead."; a member who already has a seat in a started game
gets 422 "The game has already started - your seat is kept.".

`GET /lobbies` -> `{"scanned": bool, "lobbies": [LobbyListing]}` where `LobbyListing` is:

| Field | Meaning |
| --- | --- |
| `id: str` | random id of the server process, stable while it runs |
| `name: str` | lobby name; fallback `"<host_name>'s lobby"`, then `"Open lobby"` |
| `host_name: str` | may be empty |
| `players: int` | human seats taken (host + guests that own a slot) |
| `capacity: int \| null` | human seats in the draft; `null` before the draft exists |
| `bots: int` | bot slots in the draft |
| `status: "open" \| "full" \| "in_game"` | see R44 §44.5b |
| `url: str \| null` | `http://<ip>:<port>`; `null` for the lobby of the answering server |
| `own: bool` | `true` for the lobby of the answering server |

## Steps

1. `src/api/seats.py` - `lobby_name`, `host_name`, `listed` (default `True`): load from and
   save to the JSON, cleared by `reset_lobby`, set by one method
   `set_lobby_info(name=None, host_name=None, listed=None)`. Property `in_game` =
   `host_home` set or any seat token bound. Method `leave(identity)` raising `ValueError`
   with the messages above; it reuses `kick`.
2. `src/api/lobby_draft.py` - in `normalize_owners`, a slot that loses its guest (owner not in
   `members`) also gets its `name` cleared, so a left or kicked player does not stay on the
   card. The host's slot is never touched by this.
3. `src/api/lobby_discovery.py` (new) - stdlib only (`socket`, `threading`, `json`):
   - `DISCOVERY_PORT = 47800`, protocol version field, packets capped at 1024 bytes.
   - `LobbyAd` (frozen dataclass): `id, name, host_name, players, capacity, bots, status`.
     `build_ad(seats, server_id) -> LobbyAd | None` (`None` when the network is closed) -
     pure, shared by `/lobbies` and the responder.
   - `encode_query`, `encode_reply(ad, http_port)`, `parse_reply(data, sender_ip)`,
     `is_query(data)`: pure and strict. Malformed JSON, wrong types, wrong version, a port
     outside 1..65535 or an unknown status -> `None`, never an exception. The address is
     `sender_ip`, anything address-like in the payload is ignored. Text fields are
     whitespace-normalised, stripped of control characters and cut to `MAX_NAME`; counts
     are clamped to 0..8.
   - `LobbyDiscovery(server_id, http_port, ad: Callable[[], LobbyAd | None], listed:
     Callable[[], bool], port=DISCOVERY_PORT)`: `start()` / `stop()` run a daemon thread that
     answers queries by unicast to the sender, only when an ad exists and is listed. A failed
     bind prints one `[discovery]` line and the game still starts. `SO_REUSEADDR` so two
     servers on one computer both answer.
   - `scan(timeout=0.6)`: for every local IPv4 address a socket bound to it with
     `SO_BROADCAST` sends the query to `255.255.255.255` and to that address's `/24`
     broadcast, plus a query to `127.0.0.1`; collects replies until the timeout, drops its
     own `server_id`, dedupes by `id` (a non-loopback address wins), sorts open first, then by
     name. Any `OSError` on one interface skips only that interface. Results are cached for
     2 s behind a lock, so several tabs do not flood the network.
   - Windows: ignore `ConnectionResetError` from `recvfrom` (ICMP port unreachable).
4. `src/api/routers/network.py` - the contract above. Move `_local_addresses` to
   `lobby_discovery.py` as `local_addresses` and import it here. `GET /lobbies` is a plain
   `def` route (threadpool, because `scan` blocks): own ad first (for the host also when
   unlisted; for others only if the lobby is open), then `scan()` only when
   `not identity.network or identity.host`. `scanned` says whether a scan ran.
5. `src/api/context.py` / `src/api/app.py` - `create_app(..., discovery_port: int | None = None,
   public_port: int = 8000)`. `discovery_port=None` (default, all tests) = no UDP at all;
   otherwise create `LobbyDiscovery`, keep it on `AppContext.discovery`, start and stop it in
   `lifespan`. `server_id` lives on `AppContext`. Add `lobbies` to `_public_paths` (works also
   with the lobby closed: a remote caller gets an empty list, not 403).
6. `src/api/__main__.py` - `build_server_app(args, public_port=5173)` passes
   `discovery_port=DISCOVERY_PORT`. Dev players enter through Vite on 5173.
7. `packaging/launcher.py` - pick the port BEFORE building the app and pass it as
   `public_port`.
8. `tests/test_actor_guard.py` - allow exactly the two `LobbyParty` paths.
9. `tests/test_lobby_discovery.py` (new) - see below.

New comments and docstrings are English.

## Done when

- `test_open_lobby_carries_name_and_host`: names normalised, visible in `GET /lobby`, survive
  `SeatRegistry.load(to_json())`, gone after `reset` without names.
- `test_lobbies_lists_own_lobby`: host and an anonymous remote both see it with `own: true`,
  `url: null`; counts follow the draft; status goes `open` -> `full` -> `in_game`.
- `test_unlisted_lobby_is_not_advertised`: the responder stays silent; a remote client
  connected to this server still sees it (they have the link).
- `test_closed_lobby_gives_empty_list_to_remote`: 200 and `[]`.
- `test_remote_caller_never_triggers_a_scan`: a fake discovery on the context is not called.
- `test_leave_frees_the_seat_and_name`, `test_host_cannot_leave`,
  `test_seated_member_cannot_leave`; after leaving the old token is not authenticated.
- `test_parse_reply_rejects_garbage` (parametrised) and
  `test_reply_address_comes_from_the_sender`.
- `test_scan_finds_another_server_on_loopback`: a real `LobbyDiscovery` on a free UDP port
  answers a second instance's `scan`; own ad is dropped. Must not depend on a LAN.
- No token, `member_id` or player id appears in an encoded reply.

## QA

```bash
uv run pytest -q tests/test_lobby_discovery.py tests/test_network_game.py tests/test_actor_guard.py tests/test_ws_revalidate.py tests/test_save_resume.py tests/test_bundle.py tests/test_locality_guard.py tests/test_tickets.py
uv run ruff check src/api packaging tests/test_lobby_discovery.py tests/test_actor_guard.py
uv run mypy src/api tests/test_lobby_discovery.py tests/test_actor_guard.py
```

## Out of scope

- `frontend/**` (T-0002, T-0003), `docs/PROGRESS.md`, `docs/rules/**`.
- A central / internet lobby server, passwords, chat in the lobby, spectators.
- `src/core/**`, `src/engine/**`, and committing.

## Result

Changed files

- `src/api/seats.py` — `lobby_name` / `host_name` / `listed` (default `True`) loaded from and
  saved to the seats JSON, cleared by `reset_lobby`, set by `set_lobby_info(name=, host_name=,
  listed=)`; `clean_name` helper (shared with `join`); `in_game` property; `leave(identity)`
  (reuses `kick`, exact 422 messages).
- `src/api/lobby_draft.py` — `normalize_owners` clears the `name` of a slot whose guest is gone
  (host slot untouched).
- `src/api/lobby_discovery.py` (new) — `DISCOVERY_PORT = 47800`, protocol/version, 1024-byte cap,
  `LobbyAd`, `build_ad`, `encode_query` / `encode_reply` / `parse_reply` / `is_query`,
  `local_addresses`, `LobbyDiscovery` (SO_REUSEADDR responder thread, per-interface broadcast
  `scan(timeout=0.6)`, 2 s locked cache, own-id drop, non-loopback address wins, open-first sort,
  Windows `ConnectionResetError` ignored).
- `src/api/routers/network.py` — contract fields on `LobbyView`, `POST /lobby/open {reset,name,
  host_name,listed}`, `POST /lobby/leave`, `GET /lobbies` (plain `def`, own lobby first, scan only
  for host / local mode, `scanned`).
- `src/api/context.py` — `server_id` and `discovery` on `AppContext`.
- `src/api/app.py` — `create_app(..., discovery_port=None, public_port=8000)`, discovery started /
  stopped in `lifespan`, `lobbies` added to `_public_paths`.
- `src/api/__main__.py` — `build_server_app(args, public_port=8000)`, passes
  `discovery_port=DISCOVERY_PORT`; `main()` advertises Vite's 5173.
- `packaging/launcher.py` — port picked before the app is built, passed as `public_port`.
- `src/api/actor.py` — `LobbyParty` docstring mentions `/lobby/leave`.
- `tests/test_actor_guard.py` — `LobbyParty` allowed for exactly `/lobby/draft` and `/lobby/leave`.
- `tests/test_lobby_discovery.py` (new) — 33 tests covering every `## Done when` item plus counts /
  clamping / text cleaning, lifespan start-stop, and a real loopback responder + scanner.

QA (run in this session)

- `uv run pytest -q tests/test_lobby_discovery.py tests/test_network_game.py tests/test_actor_guard.py tests/test_ws_revalidate.py tests/test_save_resume.py tests/test_bundle.py tests/test_locality_guard.py tests/test_tickets.py`
  → `418 passed in 24.03s`.
- `uv run ruff check src/api packaging tests/test_lobby_discovery.py tests/test_actor_guard.py`
  → `All checks passed!`
- `uv run mypy src/api tests/test_lobby_discovery.py tests/test_actor_guard.py`
  → `Success: no issues found in 85 source files`.

Skipped checks

- Full backend suite (`pytest -n auto …`) and `tests/engine/` — out of scope and slow; the eight
  ticket QA files are green.
- Frontend QA — parallel session owns `frontend/**`.
- Live server run — none started, no processes touched.

Open questions / notes

- `parse_reply(data, sender_ip)` returns `LobbyReply(ad, address, port)`, not a bare `LobbyAd`:
  the ticket's `LobbyAd` has no address/port but `GET /lobbies.url` needs both, and the address must
  come from the sender. `LobbyAd` itself keeps exactly the fields listed in the ticket.
- Own lobby before a draft: `players = 1` (host), `capacity = null`. With a draft, `players` counts
  human slots that have an owner (`"host"` or a member), `bots` counts `controlType == "BOT"` slots.
  A non-host client connected to an open lobby sees it even when unlisted (per Done-when).
- `POST /lobby/leave` from local mode / a host identity without `member_id` gets "The host closes the
  lobby instead." — only lobby members can leave.

### Fix round (review feedback, 2026-12-02)

Bug: on Windows a 3000-byte UDP datagram makes `recvfrom(MAX_PACKET + 1)` raise
`OSError` 10040 (`WSAEMSGSIZE`); `_serve` did `except OSError: break`, so one oversized
packet from anyone switched discovery off until restart; `_collect` dropped the whole
interface for the scan.

- `_serve`: only `stop()` ends the thread. An oversized datagram (`winerror 10040` /
  `errno.EMSGSIZE`, new `_is_oversized`) is ignored and the loop continues; any other
  `OSError` waits 50 ms on `self._stopping` before retrying (no kill, no busy loop).
  `is_query` stays outside the send `try`.
- `is_query` / `parse_reply`: `RecursionError` from `json.loads` is treated as "not ours"
  (project supports Python >= 3.12; on 3.14 the C decoder is iterative, so the decoder is
  stubbed in the test to exercise the guard).
- `scan`: the cache lock now spans the cache check *and* `_gather`, so two concurrent tabs
  run one scan and the second reuses the fresh result.
- New tests (fail on the previous code where the platform allows):
  `test_responder_survives_an_oversized_packet`,
  `test_scan_ignores_an_oversized_datagram`, `test_concurrent_scans_gather_once`,
  `test_deeply_nested_json_is_not_ours`, `test_recursion_error_from_json_is_not_ours`.

QA re-run: pytest list → `423 passed in 29.51s`; ruff → `All checks passed!`; mypy →
`Success: no issues found in 85 source files`.

`.gitignore`: not touched by this ticket. Note for the orchestrator: the working tree already
contains `docs/tickets` (line 28) in `.gitignore` from a parallel session, so
`docs/tickets/T-0001-…md` is ignored and is not a tracked file — `git add` needs `-f`.

### Verified by the orchestrator

Diff read, ticket QA re-run (423 passed, ruff and mypy clean), oversized-packet fix confirmed with
a live socket. Two packaged launchers on one computer: the second listed the first one's lobby
under its ZeroTier address and lost it after "invite only". Two separate computers: not tested.
