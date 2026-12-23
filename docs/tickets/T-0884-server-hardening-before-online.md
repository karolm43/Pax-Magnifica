---
id: T-0884
title: Close the seven known server gaps before friends play online
status: open
owner: builder
scope: mixed
created: 2026-12-23
---

## Goal

Before the first online game the server protects itself and the running table: nobody can try logins without end, replace a
running game by accident, use somebody else's seat, or download sound files we may not share. A two-player public table starts
with two people at it, not with an empty third seat. Everything a player does today still works.

## Context

- Plan: `docs/plans/online-beta.md`, hosting: `docs/ONLINE_HOSTING.md`. The seven gaps were found in the reviews of T-0832, T-0836,
  T-0837, T-0842 and T-0870 and were meant for T-0842, which closed without them. All seven were confirmed in the code on 2026-12-23.
- **1. Login limit per source address.** `AccountStore.login` (`src/api/accounts.py:551`) slows down one nick only; `register` (`:475`)
  has no limit. Behind Tailscale Funnel every visitor looks like `127.0.0.1`: `scripts/serve_public.ps1:54-55` sets
  `proxy_headers=False` and `BundleApp` strips `X-Forwarded-For` (`src/api/bundle.py:27-43`). The strip protects `_is_local`
  (`src/api/app.py:276-287`) from a forged header: keep that protection, no forwarded address may ever make a visitor the host.
  Pass the address on separately, only from a loopback peer, last entry of the header.
- **2. `POST /game/new`** (`src/api/routers/game.py:455-572`) replaces the running game of the table. Reuse
  `_ensure_game_not_started` (`src/api/routers/network.py:198-206`, 409). A solo game on the user's own PC may still be replaced as today.
- **3. Seat of account A with the login cookie of account B** is accepted: `_resolve_access` (`src/api/app.py:499-515`). `seats.py:55-60`
  already separates `account_id` and `login_account_id`. Decision: the seat does not work then; B stays logged in without that seat.
  A seat with no linked account (LAN) works as today.
- **4. `assets/extra/sfx/ui_candidates/`** (git-ignored, Sonniss audio that may not be passed on as files) is served by the `/static` mount
  (`src/api/app.py:1122-1126`) and listed by `build_manifest` (`src/api/routers/audio.py:59-73`). In network and public mode neither may
  happen. `/dev/sounds` in a local solo game keeps working. T-0894 runs first and takes the candidates out of the manifest and the
  page; then only the `/static` part is left, because the local folder may still exist.
- **5. The creator of a public table holds two seats**: `LobbyPage.tsx:94-127` joins the new table as a member while draft slot 1 is
  `"host"` (`src/api/lobby_draft.py:773-774`, `src/api/seats.py:741-767`). Reuse the account check in `SeatRegistry.join`
  (`seats.py:527-532`) and `member_for_account` (`seats.py:500-508`).
- **6. A spectator's "Leave"** always goes to `/?lobbies=1` (`frontend/src/domains/game-shell/components/SpectatorPill.tsx:27-36`). Copy
  the public branch of `StartScreen.leaveLobby` (`frontend/src/pages/StartScreen.tsx:235-255`, `useLeaveTable`).
- **7. LAN discovery** starts on a public server too (`src/api/__main__.py:251`, `src/api/app.py:898-905`).
- Guards: `tests/test_actor_guard.py`, `tests/test_public_mode.py`, `tests/test_bundle.py`. No `time.time()`: the throttle clock is injected.
- Line numbers are from 2026-12-23; T-0840 and T-0841 edit `app.py`, `accounts.py` and `LobbyPage.tsx` before this ticket.

## Steps

1. Read in the Tailscale documentation or source whether Funnel sets `X-Forwarded-For` for the visitor and put the link in `## Result`.
   If it does not, one shared limit for failed logins and registrations takes the place of the limit per address, high enough that a
   few friends who mistype a password never meet it.
2. `src/api/bundle.py`, `src/api/accounts.py`, `src/api/routers/accounts.py`: limit per source for login and register, with the injected clock and
   the same kind of answer as the limit per nick. Memory stays bounded.
3. `src/api/routers/game.py`: the guard for a game in progress.
4. `src/api/app.py`, `src/api/seats.py`: seat and login of different accounts.
5. `src/api/app.py`, `src/api/routers/audio.py`: candidates neither served nor listed in network and public mode, whatever the spelling of the path
   (encoded characters, `..`, upper case on Windows).
6. `src/api/routers/tables.py`, `src/api/seats.py`, `src/api/lobby_draft.py`, `frontend/src/pages/LobbyPage.tsx`: one account, one seat at a public
   table; the creator keeps the host's rights.
7. `frontend/src/domains/game-shell/components/SpectatorPill.tsx`; `src/api/__main__.py`.
8. A test for each point, in the files named in `## QA`; `docs/ONLINE_HOSTING.md` gets one line about the login limit.

## Done when

- Many different nicks from one address are slowed down; another address is not. A forged `X-Forwarded-For` gives nobody host rights.
- A second `POST /game/new` at a running network or public table answers 409 and the game is unchanged.
- Seat A with login B cannot act for A; A in the own browser and a LAN seat without an account still can.
- In network and public mode a file from `ui_candidates` answers 404 and the manifest does not name it.
- A public table created by A and joined by B starts a two-player game with exactly two human seats, both with an account.
- A spectator of a public table leaves to `/lobby`; a public server opens no discovery port.
- `## Result` has `### Anti-vacuity` for points 1 to 5.

## QA

```bash
uv run pytest -q tests/test_accounts.py tests/test_accounts_api.py tests/test_tables_api.py tests/test_public_mode.py tests/test_bundle.py tests/test_audio.py tests/test_lobby_discovery.py tests/test_actor_guard.py
uv run ruff check src/api tests
uv run mypy src/api tests/test_accounts_api.py tests/test_tables_api.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/pages src/domains/game-shell/components src/domains/setup/room
```

## Out of scope

- The look of any screen (T-0882), the bot that covers a seat (T-0840), the end-to-end test (T-0844).
- Other public artwork under `/static`: the user decided to leave it (T-0842).
- Firewalls, captchas, e-mail, bans.
