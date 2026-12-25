# Online beta: accounts, lobby, many tables, tunnel

Director spec, grilled with the user 2026-12-21 (Polish session). Supersedes `docs/plans/PLAN_KONTA_LOBBY.md`
(Supabase accounts) and the Supabase part of `T-0248`. Status: **approved by the user 2026-12-21**; tickets T-0831..T-0844 (QUEUE Block 98 notes).

## Problem

Friends can join a game today only over LAN / ZeroTier, with a seat token in the URL and no identity across
games. The user wants to invite people for tests: everyone has an account, a polished login screen, a lobby
where anyone can start a table, and it must cost 0 zł for now.

Facts from the code (explore run 2026-12-21):
- The backend serves **one game per process**: one `EventStore`, `StateService`, `ConnectionManager` and
  `game_lock` in one `AppContext` (`src/api/app.py:256-260`, `src/api/context.py:77-114`). `/ws` has no game id
  (`app.py:619-633`); `game_id` in public routes is a discarded label (`src/api/routers/game.py:83-101`).
- Identity = seat tokens (`src/api/seats.py:129-162`), kept in `sessionStorage`
  (`frontend/src/api/actorIdentity.ts:40-76`). **Host = any request from loopback** (`app.py:182-193`,
  `seats.py:279-328`). Behind a tunnel every request arrives from `127.0.0.1` - today that would make every
  remote visitor the host. Must be fixed before anything is exposed.
- Lobby, lobby chat, per-game chat, Milty draft, save list already exist (`src/api/routers/network.py`,
  `routers/chat.py`, `domains/network/**`, `domains/setup/room/**`).
- Bot vs human is chosen only before the start (`lobby_draft.py:580`); no live hand-over, no per-seat online
  status (`connection_manager.py:67-69`).
- Production bundle already serves `frontend/dist` + API on one port (`src/api/bundle.py:27-74`,
  `packaging/launcher.py:97`); images come from `assets/` at `/static` (`app.py:662-666`).
- No account / password code exists.

## Solution (user decisions 2026-12-21)

| Topic | Decision |
|---|---|
| Hosting | The user's PC, 0 zł. Portable: the same app later runs on a VPS with no code change. |
| Address | **For now: Tailscale Funnel**, free, stable `https://<machine>.<tailnet>.ts.net`, no domain (user decision 2026-12-21). Funnel listens on 443/8443/10000 only and has a non-configurable bandwidth limit - measure image load on the first remote game. Later: own domain `custodianengine.com` (~11 USD/yr) + named Cloudflare Tunnel; only the tunnel script changes. |
| Accounts | Our own accounts, **no Supabase**. **Only the admin** creates **invite links**; a link lets one person register (nick + password). Holding the link is the approval. Password reset = admin action. No e-mail. |
| Admin | The user's account has the admin role (replaces "host = loopback" for remote traffic). The admin can **block / delete** an account, close any table and remove players from a table before its start; at somebody else's table the admin is otherwise an ordinary player (T-0921). |
| Login screen | Our own, polished, in the game's style (designer tickets). |
| After login | **Lobby**: table list (create / join / resume), players online, chat, history of finished games. |
| Tables | **Any** logged-in player may create a table and invite others. Several tables run at once (D1 = A). A table can be **public** (listed in the lobby) or **private** (visible to invited accounts only). If the creator leaves before the start, the next seated player becomes the table host. |
| Seat | Not bound to the account: picked per table in the lobby. |
| Disconnect | After **2 minutes** without a connection a bot takes the seat; on reconnect the seat goes back to the player **at once**. If the player never returns, the bot finishes the game and history records the seat as "bot (for <nick>)". |
| Local play | The packaged exe / `start.cmd` keeps a **solo / LAN mode without login** (as today). Login is required only for remote traffic through the tunnel. |
| Landing page | Static page (trailer embedded from a video host + "Play" + play hours) on free static hosting (Cloudflare Pages); stays up when the PC is off. |
| Beta date | None; after the user's full playtest (gate row F). |

## Implementation decisions

1. **Security first.** Behind the tunnel, loopback is not the host. Remote requests carry the account session;
   admin rights come from the account role, host rights only from the table's host account or the host token
   (T-0921). Local play without the tunnel (solo vs bots, LAN) keeps
   working as today.
2. **Accounts** live in a small SQLite file next to `saves/` (portable). Passwords hashed with a standard KDF
   with `hashlib.scrypt` from the Python standard library (no new dependency). Session = httpOnly
   cookie. Invite token: single use, expires, revocable.
3. **Seat tokens stay** as the in-game session layer (`seats.py`); an account maps onto a seat when it joins a
   table - the account layer does not replace the seat layer.
4. **Many tables** - open decision D1 below.
5. **Bot hand-over**: per-seat presence from the WebSocket; on disconnect (after a short grace) the seat's
   `control_type` switches to BOT and `BotRunner` plays it; on reconnect it switches back at once. Visible in
   the Activity feed.
6. **History**: when a game ends, the backend (never the client) writes a row per table: players, factions,
   VP, winner, rounds.
7. **Ops**: one run script for the tunnel (`cloudflared` named tunnel to the bundle port), a `/wizard` script for
   the steps only the user can do (buy domain, Cloudflare account, tunnel login, DNS).
8. FFG graphics stay behind login; the landing page shows only the trailer and text.

## Decision D1 - how several tables run

Chosen: **A** (user 2026-12-21: "check A; if it is a lot of work, C first" - A measured at 4-5 tickets, no
router changes). B and C kept below for the record.

- **A. Many tables in one process** (chosen): a table registry maps `table_id -> AppContext`;
  every request / WebSocket carries the table id (header + `?table=`), the routers keep reading "the context"
  through one dependency. Static data (registry) is loaded once. Risk: hidden module-level state in `src/api`
  / `src/core` shared between tables - the first ticket is an audit + a test that two tables never see each
  other's state.
  Effort (explore run 2026-12-21): **0 of 46 router files** change - all 242 call sites go through
  `Depends(get_ctx)` (`src/api/context.py:319-322`), so the table is resolved inside `get_ctx`. About 10-15
  backend files (`context.py`, `app.py` middlewares + WebSocket, `actor.py`, `seats.py`, `bot_runner.py`
  self-POSTs carry the table in a header, `lobby_discovery.py`, `__main__.py`, a new table registry) and 3-6
  frontend files (one fetch wrapper `actorIdentity.ts:114-167`, one WS URL builder `actorIdentity.ts:185-189`).
  Process-global state to make per-table first: `rules_hooks._BOUND_REGISTRY` (`src/core/rules_hooks.py:1514-1527`,
  193 readers) + `_unit_sources_cached` (`:1654-1660`) - wrong only when tables use different content sets
  (official vs PAX); `board_graph._PROVIDER` (`src/core/board_graph.py:32-44`) - last table wins;
  `triggers._depth` / `_RESOLVING` (`src/core/triggers.py:69,74`) - low risk (sync). Fix direction: per-task
  ContextVar binding. Rough size: 4-5 tickets.
- **B. One process per table** behind a small hub (accounts, lobby, proxy). Strong isolation, no refactor of the
  routers, but every table reloads static data (more RAM), and the hub needs a reverse proxy and per-table ports.
- **C. One table at a time** for the first beta, many tables later. Least work; contradicts "anyone can create".

## Testing seams

- Identity: a request through the tunnel (loopback + forwarded headers) without a session is never host
  (regression test first).
- Accounts: register via invite (single use, expiry, revoke), login, logout, wrong password, admin reset.
- Tables (A): two tables in one app, moves in one never change the other's state / feed / chat / WebSocket.
- Hand-over: disconnect -> 2 min (injected clock, `create_app(now=...)`, never `time.time()` in core) -> bot
  moves -> reconnect -> human at once; no double move across the switch (reuse the stale-seq guard from T-0813).
- Tables: private table not listed for non-invited accounts; creator leaves before start -> next seated player
  is table host.
- Local mode: exe / `start.cmd` without the tunnel still plays solo vs bots with no login.
- History: a finished game writes exactly one history row; the client cannot write one.
- Guards: `test_actor_guard.py` (new mutating routes take `actor` or `HostOnly`), `test_activity.py` (hand-over
  events in the feed).
- E2E: login -> lobby -> create table -> second browser joins via lobby -> game starts.

## Phases (indicative ticket split)

1. Security: loopback-is-host fix behind a proxy.
2. Accounts + invites backend; login / register / lobby screens logic (builder); their look (designer).
3. Tables per D1 (audit ticket first if A).
4. Presence + bot hand-over.
5. History of finished games + lobby panel.
6. Tunnel run script + `/wizard` for domain / Cloudflare; landing page on Pages.
7. Bot CPU measurement on a 2-vCPU box (before any VPS move; not needed for the PC start).

## Out of scope

- VPS / paid hosting (later, its own ticket).
- E-mail, OAuth, Supabase, password self-service.
- Statistics beyond the history list; ranking.
- Spectator accounts beyond what the seat layer already supports.
