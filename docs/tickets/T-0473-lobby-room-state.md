---
id: T-0473
title: One-screen lobby room - state, settings and start gating
status: done
owner: builder
scope: frontend
created: 2026-12-13
---

## Goal

The data layer for a one-screen lobby room that replaces the 3-step wizard (Players → Faction → Colour).
Every seat's faction, colour and table position, plus all host settings, are editable from one place. Each
guest edits only their own seat, live. The host's Start button says exactly what is still missing. New
settings: VP 10/12/14, first speaker (Random or a seat), undo policy, time-limit preset, random faction pool,
"draw two, pick one".

## Context

- Today: steps `frontend/src/domains/setup/setupSteps.ts:57-61`, wizard `SetupWizard.tsx:97-101,216-256,291-302`,
  store `useSetupStore.ts` (players `:47-52`, map `:285`, seat factions `:267-279`, presets `:472-483`,
  request builder `:714-768`), sync `frontend/src/domains/network/setupSync.ts:24-38,93-95,374-390`.
  Random faction slots are resolved in `steps/Step_SeatColor.tsx:120-123`. Move that into the store so the
  room can call it.
- Backend contracts from: T-0467 (`vps_to_win`, `speaker_index`), T-0468 (`undo_policy`), T-0469
  (`factionPool`, `drawTwo`, `factionOffers`, `POST /lobby/deal-factions`), T-0470 (`/lobby/chat`,
  `chat_seq`). Existing `chess_clock{total_minutes,increment_seconds}` in `NewGameRequest` has no UI today.
- Time presets (user decision 2026-12-13): Off / Blitz 60 min + 30 s / Standard 120 + 60 s /
  Relaxed 240 + 120 s / Custom (minutes 1-1440, increment 0-3600 s). Undo: Everyone / Host only / Off.
- Keleres + pool constraint: `docs/rules/R28.md`, `docs/rules/R62.md:386` (backend validates; the UI only
  mirrors the error text).
- Start gating messages (host): "Seats 2 and 5 need a player or a bot", "Anna has not picked a faction yet"
  (draw two), "Two seats use the same colour". Bots: with draw two on, a bot seat takes its first offer.

## Steps

1. `+frontend/src/domains/setup/room/lobbySettings.ts` — types + constants: VP options, `TIME_PRESETS`,
   `UNDO_POLICIES`, defaults (10, Random, everyone, Off).
2. `frontend/src/domains/setup/useSetupStore.ts` — settings slice (vps, speakerIndex, undoPolicy, clock,
   factionPool, drawTwo); `resolveRandomFactions(pool)` moved from `Step_SeatColor.tsx`; the request builder
   sends `vps_to_win`, `speaker_index`, `undo_policy`, `chess_clock` (omitted when Off).
3. `frontend/src/domains/network/setupSync.ts` — host-only fields for the new settings; read
   `factionOffers`; a guest's faction pick is limited to its offer.
4. `+frontend/src/domains/setup/room/useLobbyRoom.ts` — one hook the room UI renders from: seats (owner,
   control, faction, colour, position, offer), settings + setters (host only), `deal()`, `startBlockers:
   string[]`, `canStart`, `start()` (the current submit path).
5. `+frontend/src/domains/setup/room/useLobbyChat.ts` — polls `/lobby/chat?after=` when `chat_seq` grows;
   `send(text)`; formats system `code`s into English lines.
6. Tests: `+frontend/src/domains/setup/room/useLobbyRoom.test.ts` (blockers, guest cannot edit another
   seat, draw-two pick limited to the offer, bot takes first offer, request body carries the new fields);
   `frontend/src/domains/setup/useSetupStore.test.ts` (random resolution honours the pool).

## Done when

- `useLobbyRoom` exposes everything the room needs. The old steps still work until T-0474 swaps the UI.
- The request to `/game/new` carries VP, speaker, undo policy and clock exactly as chosen.
- Unit tests above are green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup src/domains/network
npx vitest --run src/domains/setup src/domains/network
```

## Out of scope

- Any layout, CSS or new visual component (T-0474).
- Milty draft, players-build map, galactic events, 7-8 players.
- Backend files.

## Result

Changed files (in scope only):

- `frontend/src/domains/setup/room/lobbySettings.ts` (new) — VP options 10/12/14, `UNDO_POLICIES`,
  `TIME_PRESETS` (Off / Blitz 60+30 / Standard 120+60 / Relaxed 240+120 / Custom), clock
  normalisation (custom minutes 1–1440, increment 0–3600) and resolves, defaults
  (10 VP, random speaker, everyone undo, clock Off, pool `null` = all, draw two off).
- `frontend/src/domains/setup/useSetupStore.ts` — settings slice (`vpsToWin`, `speakerIndex`,
  `undoPolicy`, `clock`, `factionPool`, `drawTwo`) with validated setters and reset defaults;
  `resolveRandomFactions(slots, factions, rng, pool)` now honours a pool (draw only — explicit
  picks outside the pool stay, Tribunii mentor logic unchanged, sibling switch stays inside the
  pool) and `rollRandomFactions` draws from the store pool (the room calls it, not a step);
  `toNewGameRequest(..., settings?)` sends `vps_to_win`, `speaker_index` (index into `players`
  in request order, omitted when random), `undo_policy`, `chess_clock` (preset/custom resolved;
  Off omitted on the wire via an explicit `undefined`, which also overrides the settings-store
  clock in `createNewGame`'s spread; no `settings` argument keeps the legacy path untouched).
- `frontend/src/domains/network/setupSync.ts` — draft carries the new host-only settings
  (`vpsToWin`, `speakerIndex`, `undoPolicy`, `clockPreset`, `chessClock`, `factionPool`,
  `drawTwo` — the primary names already in the backend `SETTING_FIELDS` log table, log aliases
  accepted on read); snapshot/rebase/PUT/PATCH handle them (host only); `factionOffers` is read
  into `useLobbyRole`; a guest's outgoing faction pick outside their dealt offer is dropped.
- `frontend/src/domains/setup/room/useLobbyRoom.ts` (new) — `useLobbyRoom({factions?,
  seatPositions?, networkLobby?, onStart?})`: seats (owner/control/faction/colour/position/
  offer/canEdit), host-only settings + setters, guarded `updateSeat`/`pickFaction`/`pickColor`/
  `pickSeatPosition`/`setSeatControl` (guest: own seat, guest fields, dealt offers only),
  `deal()` (`POST /bot/lobby/deal-factions`, stores returned offers), bot first-offer picks
  (`applyBotOfferPicks`, host/local client), `startBlockers`/`canStart` (`computeStartBlockers`:
  "Seats 2 and 5 need a player or a bot", "<name> has not picked a faction yet",
  "Two seats use the same colour", duplicate faction, speaker out of range, remaining wizard
  validation), `start()` (default path: `createNewGame` with the settingsful request + lobby
  seating; `onStart` injectable). Pure helpers exported for tests/T-0474.
- `frontend/src/domains/setup/room/useLobbyChat.ts` (new) — polls `/bot/lobby/chat?after=`
  when `chat_seq` (passed in from the lobby poll) grows; a `chat_seq`
  decrease resets the list and refetches from 0 (store-swap case); `send(text)` trims and merges
  the returned log; `formatSystemLine(code, params)` renders every T-0470 system code in English.
- Tests: `useSetupStore.test.ts` (pool honoured by the pure resolver and by
  `rollRandomFactions`, request fields/clock off/custom clamp, setters + reset defaults);
  `room/useLobbyRoom.test.ts` (blockers, guest cannot edit another seat or the settings,
  draw-two pick limited to the offer, bot first offer, `deal()`, request body via injected
  `onStart`, start refused while blocked, chat growth/drop-reset/send/formatting).

QA (run in `frontend/` this session):

- `npx tsc --noEmit -p tsconfig.app.json` → no errors.
- `npx eslint src/domains/setup src/domains/network` → no issues.
- `npx vitest --run src/domains/setup src/domains/network` → **124 passed**.
- Skipped: backend QA (out of scope), e2e (no layout change; T-0474).

### Anti-vacuity

Temporarily disabled the new production behaviour (edit-tool on my own files only: seat/offer
guards in `updateSeat`, bot first-offer picks, chat_seq drop reset, pool filter in
`resolveRandomFactions`, chosen VP in the request builder), then ran
`npx vitest --run src/domains/setup/room/useLobbyRoom.test.ts src/domains/setup/useSetupStore.test.ts`
→ **9 failed**, incl. `a guest cannot edit another seat` (`expected true to be false`),
`draw two: a guest pick is limited to the offers` (`expected true to be false`),
`a bot seat takes its first offer` (`expected '__random__' to be 'sol'`),
`the request body carries VP…` (`expected 10 to be 12`),
`resolveRandomFactions honours the pool` (`expected 'hacan' to be '__random__'`),
chat drop reset (`expected [1, 6] to deeply equal [1]`).
All disables restored; the same suites then pass (124 passed above, tsc/eslint clean).

Open notes for the orchestrator / T-0474:

- Backend `lobby_draft.py` does not persist the new settings fields yet (`new_draft`/`apply_patch`
  drop unknown host keys; the T-0471 builder's in-flight `network.py` edits do not add them).
  The frontend sends/reads them under the `SETTING_FIELDS` primary names and keeps local values
  when a draft lacks them, so nothing resets — but guests will only see host setting changes
  live once the backend stores the fields. Backend persistence is out of this ticket's scope.
- `useLobbyChat` tests live in `useLobbyRoom.test.ts` (the only room test file in scope).
- `speakerIndex` is request order (T-0467 note), never `seating_order`; `chat_seq` decrease
  resets as instructed.

### Attempt 2

Backend draft persistence for the host settings (scope extended by the orchestrator;
`network.py`/`seats.py`/`actor.py`/`app.py`/`test_network_game.py` untouched):

- `src/api/lobby_draft.py` — `new_draft` and `apply_patch` now keep and accept the
  host-only keys `vpsToWin` (10/12/14, default 10), `speakerIndex` (index into
  `players` in request order or `null` = random, range-checked against the slot count),
  `undoPolicy` (everyone/host/off, default everyone), `clockPreset`
  (off/blitz/standard/relaxed/custom, default off) and `chessClock`
  (`{total_minutes 1-1440, increment_seconds 0-3600}` or `null`; missing increment
  defaults to 0, extra keys rejected — the `schemas/setup.py` ranges). Validators
  (`clean_vps_to_win`/`clean_speaker_index`/`clean_undo_policy`/`clean_clock_preset`/
  `clean_chess_clock`) raise `ValueError` → 422 like the existing keys; guests are
  rejected by the existing top-level-key rule in `apply_patch`. With the fields now
  carried, `settings_events` fires `vps_changed`/`speaker_changed`/`undo_policy_changed`/
  `clock_preset_changed` (verified end-to-end in the lobby chat log test).
- `tests/test_lobby_draft_settings.py` (new, 31 tests) — PUT persists all keys and a
  guest GET sees them; defaults when absent; host PATCH persists each key (guest sees
  each change); explicit `speakerIndex: null` clears a fixed speaker; 18 invalid-value
  patches → 422 with the draft unchanged; invalid PUT → 422; guest PATCH of each key →
  403; `settings_events` codes/params; host change reaches `/lobby/chat` as system lines.
- Frontend nits: `setupSync.ts` `settingsFromDraft` uses `"speakerIndex" in d` so
  explicit `null` overrides a stale fixed speaker; `useLobby.ts` `LobbyView` gains
  `chat_seq`; `useLobbyRoom.start()` is host-gated (`isGuest` → refused, with a test
  whose seats are all owned so only the gate can refuse); direct tests in
  `setupSync.test.ts` for `lobbySettingsWire`/`lobbySettingsPatch`/`settingsFromDraft`
  (defaults, resolved clocks, changed-fields-only patches, explicit-null speaker,
  absent/invalid keeps current, pool clear-vs-keep, preset inference, log aliases).

QA (all run this session):

- `uv run pytest -q tests/test_lobby_draft_settings.py tests/test_network_game.py tests/test_faction_deal.py`
  → **108 passed**.
- `uv run ruff check src/api/lobby_draft.py tests/test_lobby_draft_settings.py` → clean;
  `uv run mypy src/api/lobby_draft.py tests/test_lobby_draft_settings.py` → clean.
- Frontend: `npx tsc --noEmit -p tsconfig.app.json` → clean;
  `npx eslint <changed files>` → clean;
  `npx vitest --run src/domains/setup src/domains/network` → **136 passed**.
- Skipped: full backend suite (ticket QA scope); e2e (no layout change).

#### Anti-vacuity (attempt 2)

Temporarily disabled (edit-tool on my own files only, restored immediately):
`clean_vps_to_win` forced the default (ignoring chosen/invalid VP), the `start()`
host gate, and the `"speakerIndex" in d` fix (back to `??`). Results:

- Backend: `uv run pytest -q tests/test_lobby_draft_settings.py` → **5 failed, 26 passed**,
  incl. `test_put_with_invalid_settings_is_422` (`assert 200 == 422`) and
  `test_host_setting_change_reaches_the_lobby_log` (no `vps_changed` line for 14).
- Frontend: `npx vitest --run src/domains/network/setupSync.test.ts src/domains/setup/room/useLobbyRoom.test.ts`
  → **2 failed, 27 passed**: `explicit speakerIndex null…` (`expected 1 to be null`) and
  guest `start()` (`expected true to be false`).

Restored; the full QA above is green again (108 backend / 136 frontend).

Open notes: none new. The earlier attempt-1 note is resolved — the draft now persists
the settings, so guests see host changes live via the existing 1 s poll.
