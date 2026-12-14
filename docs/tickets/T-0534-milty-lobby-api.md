---
id: T-0534
title: Milty lobby API - host generate/reroll, accept, start draft, ban, pick, bots, start game from the draft
status: done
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

## Result

Implemented the Milty lobby API end to end (backend restart required: new routes and draft fields).

### API shape (for T-0535/T-0536)

- `POST /lobby/milty/generate` (`HostOnly`, stateless): body `{sliceCount=7, factionCount=9, bans=false,
  sliceSettings, pax, factionPool, slices, factions, reroll: "all"|"slice"|"factions", index, seed}` →
  `{slices: [{tiles, value, total, breakdown, optimal, features, ...}], factions, maxSliceCount, seed}`.
  Nothing is stored, so the preview reaches no guest view/broadcast/log; any generate after acceptance is 422.
- `POST /lobby/milty/accept` (`HostOnly`): flat config fields (or the same under `config`) + `slices` +
  `factions`; validates lobby type, 6 seats, tile pool/uniqueness/5-per-slice/count range, playable unique
  factions with exact count (+6 with bans). Stores `milty = {draft, config, sliceValues}` in the lobby draft
  via the server-only `__serverMilty` patch key; a second accept is 422.
- `POST /lobby/milty/start` (`HostOnly`, `{seed}`): refuses 422 naming empty seats (1-based) unless all 6
  are filled (owner or bot); draws the snake order and immediately chains bot turns.
- `POST /lobby/milty/ban` `{factionId, seat?}` / `pick` `{kind, value, seat?}` (`LobbyParty`): the seat's
  owner or the host for any seat (403 otherwise, core turn errors 422); bots chain after every action.
  Lobby-log codes `milty_accepted`, `milty_draft_started`, `milty_ban`, `milty_pick` (seat/kind/value only,
  no slice tiles).
- Lobby view: `draft.milty` (public shape: slices with values/features, factions, bans, remaining factions,
  picks, order, currentTurn, legalActions, history, config, phase, mapString), `draft.miltyMap`, and the
  same as top-level `LobbyView.milty` / `miltyMap`. All refused with 409 after the game started.
- `/game/new` on a Milty lobby: 422 unless the draft is `done`; map from `assemble_map_string`, each
  request player's (slot order) faction/home_position overwritten from the draft, speaker = position 1
  (index into the seating order that rotates to the first request player), content set from the draft's
  fixed PAX choice; names/colours/control/tech from the request as today.

### Changed files

- `src/api/routers/lobby_milty.py` (new), `src/api/app.py` (registration), `src/api/lobby_draft.py`
  (server-only `milty` key: PUT preserves/ignores, PATCH requires the server marker; slot factionId/seat
  and speaker fixed while a draft exists; `milty_draft_of`/`milty_config_of`/`project_milty_into`),
  `src/api/routers/network.py` (`LobbyView.milty/miltyMap`, projected view, PATCH rejects milty keys,
  damaged stored draft → 409), `src/api/routers/game.py` (Milty `/game/new` branch).
- `tests/test_lobby_milty.py` (new, 14 tests), `tests/test_actor_guard.py` (neighbour, strictly necessary:
  `LobbyParty` allowlist extended with `/lobby/milty/ban` and `/lobby/milty/pick`).

### QA (targeted only, as instructed)

```bash
uv run pytest -q tests/test_lobby_milty.py tests/test_lobby_draft_settings.py tests/test_network_game.py tests/test_actor_guard.py
# 483 passed in 42.75s
uv run ruff check src/api tests/test_lobby_milty.py   # No issues found
uv run mypy src/api tests/test_lobby_milty.py         # No issues found
```

Skipped: full suite (another builder runs pytest in parallel; ticket QA is targeted), frontend QA (out of
scope). Covered in tests: preview invisibility for guests (generate changes no lobby view; chat log carries
no tiles), guest 403 on generate/accept/start, accept validation (duplicate/unknown tile, wrong counts,
unknown/duplicate faction), reroll and double-accept after accept refused, PATCH/PUT of milty/faction/seat/
speaker refused (colours/names still patch, identical resend allowed), start with an empty seat refused,
bans + full snake draft with 2 humans + 4 bots, four bots in a row chaining from start, guest out of turn
(403 no-seat / 422 own-seat) and wrong-seat (403), host acting for a guest seat, double-submit pick refused,
guest leaving mid-draft keeps the seat's picks and a newcomer continues them, `/game/new` before done 422
and after done builds the draft map/factions/homes/speaker (parsed back with `build_grid_from_map_string`),
Milty endpoints 409 after game start, and restart round-trips of waiting/banning/picking/done drafts plus a
pre-Milty lobby loading unchanged.

### Anti-vacuity

- Disabled the seat authorization in `_authorize_seat` (`src/api/routers/lobby_milty.py`, temporary
  `if True: return`): `test_guest_out_of_turn_wrong_seat_and_double_submit` FAILED at
  `assert wrong.status_code == 403` (got 200). Restored → green.
- Disabled the Milty branch in `/game/new` (`is_milty = False` in `src/api/routers/game.py`):
  `test_game_new_before_done_refused_and_after_done_uses_the_draft` FAILED at
  `assert res.status_code == 200` with `Duplicate faction 'sol'` — without the draft override the
  deliberately wrong request fields reach setup. Restored → both tests green
  (`2 passed`), then the full targeted QA above.

### Open questions

None. Note for the frontend tickets: request players for `/game/new` are in lobby slot order, and the
speaker index handed to `create_game` is computed in seating order (clockwise from the first request
player), which is why position 1 is not always index 0.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed (both blockers, the should-fix, and the nits).

**BLOCKER 1 — accept validates slices against the settings.** New public
`validate_slices(registry, slices, settings) -> list[str]` in
`src/core/milty_slices.py` (empty list = valid), reusing the generation gates
(`_set_ok`, `_optimal_ok`, `_value_of_ordered`, `_qualities_of`,
`_whole_draft_ok` as the safety-net gate) with one clear message per violation:
slice size, pool membership, duplicate tiles, tier composition (1H/1M/1L+2R, or
3 blue + 2 red with tiers off), per-slice ≤1 alpha/beta/legendary, minimum
optimal R/I as R+F / I+F, value range, and the whole-draft alpha/beta minima,
legendary min/max and quality counts. Accept (and the reroll-factions echo)
refuse 422 with the first violation. Unit tests in `tests/test_milty_slices.py`
(generated sets pass tiers on/off; value/wormhole/legendary/quality limits,
tier swaps and double-alpha named), refusal tests in `tests/test_lobby_milty.py`
(crafted loose-drawn set outside 9..13, tier swap, stored tight alpha/legendary/
optimal limits).

**BLOCKER 2 — stored Milty creator settings, fixed at open.** New draft field,
written by the creator via the existing `PUT /lobby/draft` (T-0535) and read by
every guest live:

```json
"miltySettings": {
  "sliceCount": 7, "factionCount": 9, "bans": false,
  "sliceSettings": { "...every camelCase SliceSettings key, normalised..." }
}
```

Defaults 7 / 9 / false / Milty defaults (`useTiers: true`, value 9–13, …) for
older drafts without the key (`clean_milty_settings` /
`lobby_draft.milty_settings_of`; counts ≥6 enforced, unknown keys and bad
`sliceSettings` refused). `miltySettings` is in `FIXED_AFTER_OPEN`: PUT/PATCH
changes are 422 (same value is an idempotent retry; guests 403).
Generate/reroll/accept/start read ONLY the stored copy — a body-supplied
`sliceCount`/`factionCount`/`bans`/`sliceSettings` that differs is refused 422
("fixed for this lobby"), identical echoes are ignored; before any draft
exists the body's values (or defaults) drive the preview. The accepted
draft's `config` is now copied from the stored settings.

**SHOULD-FIX — faction family/mentor on accept.** `_validate_factions_supplied`
also refuses two factions of one family (`registry.faction_family`) and a
variant together with its mentor (`setup_service.variant_mentor`), the rules
the generation deal enforces. Refusal tests: `keleresa`+`keleresx` (same
family), `keleresm`+`mentak` (mentor).

**NITs.** Start ignores any client `seed` (kept on the wire for compatibility)
and draws the snake order from a server-side RNG: `create_app(milty_rng=...)` /
`AppContext.milty_rng` factory (system entropy by default; tests inject a
seeded factory and assert a contrary client seed does not move the order).
Generate keeps its optional test `seed`; ban/pick bot turns use the same
server factory. Reroll-`factions` (and the reroll-slice result) now validate
the echoed slices structurally and against the settings like accept does.

Neighbours beyond attempt 1, strictly necessary: `src/api/context.py`
(`AppContext.milty_rng` field) and `src/core/milty_slices.py` +
`tests/test_milty_slices.py` (allowed by the attempt-2 brief).

QA (targeted):

```bash
uv run pytest -q tests/test_lobby_milty.py tests/test_lobby_draft_settings.py tests/test_network_game.py tests/test_actor_guard.py tests/test_milty_slices.py
# 532 passed
uv run ruff check src/api src/core/milty_slices.py tests/test_lobby_milty.py   # No issues found
uv run mypy src/api src/core/milty_slices.py tests/test_lobby_milty.py         # No issues found
```

Anti-vacuity (attempt 2): skipping the `validate_slices` refusal in
`_validate_echoed_slices` failed
`test_accept_refuses_slices_violating_the_stored_settings` (`assert 200 == 422`
on the crafted set); disabling the differing-body refusal in
`_resolve_settings` failed `test_stored_milty_settings_fixed_and_body_loosening_refused`
(generate with `sliceCount: 7` returned 200). Both restored and green again
(full targeted set re-run: 532 passed).
