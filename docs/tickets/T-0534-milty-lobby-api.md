---
id: T-0534
title: Milty lobby API - host generate/reroll, accept, start draft, ban, pick, bots, start game from the draft
status: open
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

The server runs a Milty lobby end to end: the host generates and rerolls slices and factions (only the host sees the
proposal), accepts them into the lobby, starts the draft when all six seats are filled, players (or the host for them)
ban and pick in turn, bot seats act at once, everyone sees the draft live through the lobby view, and "Start game"
creates the game from the draft result (map, factions, home positions, speaker).

## Context

- Rules: `docs/rules/R44.md` §44.5c-44.5d (T-0530).
- Core: `src/core/milty_slices.py` (T-0531: `SliceSettings`, `generate_slices`, `reroll_slice`, `slice_value`,
  `slice_features`, `max_slice_count`), `src/core/milty_draft.py` (T-0532: `draw_factions`, `MiltyDraft`, `start`,
  `current_turn`, `ban`, `pick`, `bot_action`, `result`, `speaker_seat`, `assemble_map_string`).
- Lobby draft + fixed fields: `src/api/lobby_draft.py` (T-0533 adds `lobbyType`, `factionMode`, `FIXED_AFTER_OPEN`;
  `new_draft:212-244`, `apply_patch:312-388`, `SERVER_DEAL_KEY` pattern `:346-354` for server-only writes).
- Seats / view: `src/api/seats.py:522-565` (`set_draft`, `patch_draft`, `draft_view`, `bind_from_draft`,
  `game_started`); `src/api/routers/network.py` - `_lobby()` view `:320-352`, `_ensure_game_not_started` `:165-173`,
  `/lobby/deal-factions` `:449-509` as the model for a host-only server write + lobby log event, lobby chat log codes
  (T-0513, `src/core/chat.py`).
- Game start: `src/api/routers/game.py:423-496` (`/game/new`, `check_draw_two_picks` `:480-484`, `NewGameOptions`
  `:449-475`); `src/core/new_game.py:215-235` (map string, `map_seats`), `:269-273` (`home_position`),
  `:297-309` (`speaker_index` in seating order). `src/api/schemas/setup.py:175-195` (`NewGamePlayer.home_position`).
- Registry per content set (official / PAX): how `/lobby/deal-factions` builds it (`network.py:467-468`) - generation
  must use the lobby's sources.
- RNG: server seeds a `random.Random` per call (store the seed in the draft so a reload / test is reproducible); never
  global random in `core`.
- Guards: `tests/test_actor_guard.py` (every new state-changing route has `HostOnly` or `LobbyParty` / `actor`),
  `tests/test_network_game.py`. New routes and draft fields need a backend restart - say so in the Result.

## Steps

1. `+src/api/routers/lobby_milty.py` (registered in `src/api/app.py`), all refused with 409 after the game started:
   - `POST /lobby/milty/generate` (`HostOnly`) - body: `sliceCount`, `factionCount`, `bans`, `sliceSettings`,
     content set / pax + optional `factionPool`, optional current `slices` / `factions`, `reroll` (`all` |
     `slice` + `index` | `factions`). Returns `{slices: [{tiles, value, breakdown, optimal, features}], factions,
     maxSliceCount, seed}`. Stateless - nothing stored, nothing shown to anyone else. `ValueError` -> 422 with the
     rules message.
   - `POST /lobby/milty/accept` (`HostOnly`) - body: config + `slices` + `factions`; validates (lobby type milty,
     6 slots, tiles exist in the lobby's registry pool and are unique, 5 per slice, count in range, factions playable
     and unique, count = factionCount (+6 with bans)); stores `milty` in the draft through a server-only key
     (`MiltyDraft` in `waiting` + config + slice values); refused if a `milty` already exists (new lobby to change).
   - `POST /lobby/milty/start` (`HostOnly`) - all 6 slots filled (human slot with an owner, or bot), else 422 with
     which seats are empty; `start`, then run bot turns.
   - `POST /lobby/milty/ban` and `POST /lobby/milty/pick` (`LobbyParty`) - the caller must own the seat whose turn it
     is, or be the host; body `{factionId}` / `{kind, value}`; after each action run bot turns until a human's turn or
     `done`. Lobby log event per start / ban / pick (code + params, like `factions_dealt`).
2. `src/api/lobby_draft.py` - `milty` is a server-only draft key: PUT / PATCH from clients cannot set or change it;
   while a Milty draft exists, slot `factionId` / `seat` (home position) / `speakerIndex` cannot be patched by anyone
   (the draft decides them); colours and names still can.
3. `src/api/routers/network.py` - `_lobby()` returns `milty` to every lobby member (public: slices, values, features,
   factions, bans, picks, order, current turn, phase) and a `miltyMap` preview string from `assemble_map_string`.
4. `src/api/routers/game.py` - `/game/new` for a Milty lobby: refuse (422) unless the draft is `done`; take map string,
   each slot's faction and `home_position`, and the speaker from the draft result (ignore those fields of the request;
   colours and names from the request as today).
5. `+tests/test_lobby_milty.py` - generate returns valid slices and does not change the lobby view; a guest calling
   generate / accept / start -> 403; accept validates (duplicate tile, wrong count, unknown faction -> 422); start
   refused with an empty seat; full draft with 2 humans + 4 bots: bans, snake, guest out of turn -> 422, host picks for
   an absent guest, bots finish their turns, view shows picks to a guest; PATCH of `milty` / faction / seat refused;
   `/game/new` before `done` -> 422, after `done` creates a game whose map has the slices at the right positions,
   factions at their homes and the speaker = position 1; a guest who leaves mid-draft keeps the seat's picks.

## Done when

- A Milty lobby can be driven by HTTP alone from generate to a started game; bots never stall the draft.
- Tests above green, `tests/test_actor_guard.py` green, ruff + mypy clean.
- Anti-vacuity: letting a guest pick out of turn or skipping the `done` check in `/game/new` fails a test.

## QA

```bash
uv run pytest -q tests/test_lobby_milty.py tests/test_lobby_draft_settings.py tests/test_network_game.py tests/test_actor_guard.py
uv run ruff check src/api tests/test_lobby_milty.py
uv run mypy src/api tests/test_lobby_milty.py
```

## Out of scope

- Any frontend (T-0535, T-0536).
- Undo of a pick, pick timers, colour draft, minor factions, other player counts.
- Smarter bot picks (random legal only, user decision 2026-12-14).
