---
id: T-0533
title: Lobby creator before the lobby - lobby type, every game setting; lobby keeps seats only; fixed vs editable settings
status: done
owner: builder
scope: mixed
created: 2026-12-14
---

## Goal

"Create lobby" no longer jumps straight into the lobby. It opens a creator where the host names the lobby, picks the
lobby type (Random or Milty - Milty's own options arrive in T-0535, here it is selectable but shows "Milty draft
settings" only as a placeholder section), and sets every game option: points, PAX / expansions + Shard copies, player
count, undo, clock, faction mode (Random factions | Players choose, with the faction pool and draw-two options),
map (Map string - empty = standard map | Random map) and first speaker. "Open lobby" opens it. The lobby itself only
shows seats (human / bot, names, colours, home positions), the faction board, the map, chat and a read-only summary of
the settings; the host has "Game settings" which reopens the creator in edit mode, where only the editable fields can
change and the fixed ones are disabled with the reason. The server refuses changes to fixed fields.

## Context

- Rules: `docs/rules/R44.md` §44.5c (T-0530): creator contents, fixed vs editable lists, Random faction mode.
- Create flow today: `frontend/src/domains/network/LobbyBrowser.tsx:169-185` (`create(solo)` -> `onCreate`),
  form `:370-414`, solo shortcut `:418-428`; `frontend/src/pages/StartScreen.tsx:155-163` (`createLobby`: reset setup
  store, name slot 0, solo -> `applyControlPreset("BOT")`, `lobbyActions.open(...)`, `go("setup")`), views `:140-142`.
- Settings UI to move: `frontend/src/domains/setup/room/SettingsColumn.tsx` - players `:170-179`, points `:181-190`,
  speaker `:192-211`, undo `:213-222`, clock `:224-272`, faction pool `:274-280` (`FactionPoolModal`), draw two
  `:282-305`, PAX / Shard `:307-330`, map `:332-388`, quick setup `:390-417` (All humans / Me vs bots / colours /
  shuffle / random factions). Settings / Chat tabs in the lobby: `frontend/src/domains/setup/room/LobbyRoom.tsx:374-409`.
- Store + sync: `frontend/src/domains/setup/useSetupStore.ts:301-317` (fields), `:366-379` / `:519-548` (setters),
  `RANDOM_FACTION` `:49`, `toNewGameRequest` `:748-822`; `frontend/src/domains/network/setupSync.ts` (`LobbyDraft`
  `:38-65`, first PUT `:471-489`, PATCH `:527-586`, `lobbySettingsWire:168`, `lobbySettingsPatch:184`,
  `settingsFromDraft:226`).
- Backend draft: `src/api/lobby_draft.py` (shape `:5-11`, `GUEST_FIELDS:34`, `RANDOM_FACTION:30`, `new_draft:212-244`,
  `apply_patch:312-388`, cleaners `:75-193`); endpoints `src/api/routers/network.py:399` (PUT), `:416` (PATCH);
  `/lobby/open` `:374` resets the lobby.
- Random factions today = slot `factionId` `RANDOM_FACTION`, resolved by the backend at start (`useSetupStore.ts:735`).
- Guards: `tests/test_actor_guard.py` (no new endpoint here), `tests/test_lobby_draft_settings.py:59-252`,
  `tests/test_network_game.py`.
- UI rules (AGENTS.md "Frontend conventions"): reuse components (move the existing setting controls, do not rebuild
  them), large chips for unavoidable choices, `getByRole` in tests; layout only structural here (look = T-0537).
- New draft fields need a backend restart; old lobbies are reset by `/lobby/open` anyway.

## Steps

1. `src/api/lobby_draft.py` - new draft fields `lobbyType` (`"random"` | `"milty"`, default `"random"`) and
   `factionMode` (`"choose"` | `"random"`, default `"choose"`) with cleaners; `FIXED_AFTER_OPEN = {lobbyType,
   factionMode, pax, paxShardCopies, factionPool, drawTwo}` + slot count. Once a draft exists (version >= 1), a PUT or
   PATCH that changes a fixed field -> `ValueError` (422) "fixed when the lobby opened"; `/lobby/open {reset}` starts
   clean. With `factionMode == "random"` every slot's `factionId` is `RANDOM_FACTION` and a guest PATCH of `factionId`
   is refused. Editable PATCH fields stay as today (`vpsToWin`, `undoPolicy`, `clockPreset`, `chessClock`, and for
   Random `mapString`, `speakerIndex`).
2. `tests/test_lobby_draft_settings.py` - fixed fields refused after the first PUT (each one), editable ones accepted,
   reset reopens them; random faction mode forces `RANDOM_FACTION` and refuses a guest faction patch. Fix existing
   tests that change a now-fixed field mid-lobby (keep their intent).
3. `+frontend/src/domains/setup/creator/LobbyCreator.tsx` (+ `+creatorModel.ts` pure helpers, + structural
   `+LobbyCreator.module.css`) - sections: Lobby (name, listed / invite-only), Lobby type (two large chips Random /
   Milty), Game (points, expansions + Shard, players - Milty fixed 6, undo, clock), Random block (faction mode chips,
   pool + draw two when "Players choose", map chips Map string / Random map + string field, first speaker), Milty block
   (placeholder heading only). Moves the existing controls out of `SettingsColumn.tsx`. Props: `mode: "create" |
   "edit"`, fixed fields disabled in edit mode with the reason as visible text.
4. `frontend/src/domains/network/LobbyBrowser.tsx` + `frontend/src/pages/StartScreen.tsx` - "Create lobby" opens the
   creator view (new view between `lobbies` and `setup`); the creator's "Open lobby" does what `createLobby` does now
   plus the first draft PUT with the creator settings, then `go("setup")`. "Solo vs bots" opens the creator with Random
   preselected and applies the bots preset on open (as today). Back returns to the browser without opening anything.
5. `frontend/src/domains/setup/room/SettingsColumn.tsx` -> read-only settings summary for everyone + host button "Game
   settings" (opens `LobbyCreator mode="edit"` as a modal; saving patches only editable fields). Keep the quick seat
   presets (All humans / Me vs bots / colours / shuffle) in the lobby seat area since they are about seats.
6. `frontend/src/domains/setup/useSetupStore.ts`, `frontend/src/domains/network/setupSync.ts` - `lobbyType`,
   `factionMode` in store, wire, `settingsFromDraft`; `toNewGameRequest` unchanged for Random.
7. Tests: `+frontend/src/domains/setup/creator/LobbyCreator.test.tsx` (type switch, Milty fixes players at 6, Random map
   modes, faction mode, edit mode disables fixed fields with the reason), `frontend/src/domains/setup/room/
   LobbyRoom.test.tsx` (summary visible to guests, "Game settings" only for the host), `frontend/src/domains/network/
   LobbyBrowser.test.tsx` (Create opens the creator), e2e `frontend/e2e/fixtures.ts` (`startSoloGame`) and
   `frontend/e2e/network-game.e2e.ts` go through the creator; `frontend/e2e/audit/shell.audit.ts` adds a creator shot.

## Done when

- Play -> Create lobby -> creator -> Open lobby -> lobby with seats, faction board, map, chat and a settings summary;
  no editable game settings left in the lobby except through the host's "Game settings".
- In edit mode only points, undo, clock and (Random) map and first speaker change; the server refuses the rest (test).
- Random faction mode: every seat shows Random and guests cannot pick; the game starts with random factions.
- Solo vs bots still reaches a bots lobby and starts a game; `npm run e2e` green.

## QA

```bash
uv run pytest -q tests/test_lobby_draft_settings.py tests/test_network_game.py tests/test_actor_guard.py
uv run ruff check src/api/lobby_draft.py tests/test_lobby_draft_settings.py
uv run mypy src/api/lobby_draft.py tests/test_lobby_draft_settings.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup src/domains/network src/pages e2e
npx vitest --run src/domains/setup src/domains/network src/pages
npm run e2e
```

## Out of scope

- Milty options, slice settings window, host preview, draft (T-0534..T-0536).
- Visual design of the creator (T-0537); main menu (T-0538, T-0539).
- `FactionPoolModal` behaviour, the draw-two deal, `/game/new` for Random (unchanged).

## Result

Implemented R44.5c for Random (Milty selectable with the placeholder block only).

Changed files:

- `src/api/lobby_draft.py` — `lobbyType` (`random`|`milty`, default `random`) and
  `factionMode` (`choose`|`random`, default `choose`) with cleaners;
  `FIXED_AFTER_OPEN = {lobbyType, factionMode, pax, paxShardCopies, factionPool, drawTwo}`
  plus the player count: once a draft exists, a PUT or PATCH changing any of them is
  refused with `ValueError` (422, "... fixed when the lobby opened"); re-sending the same
  value is allowed (idempotent retry); `/lobby/open {reset}` starts clean. With
  `factionMode == "random"` every slot's `factionId` is forced to `RANDOM_FACTION` and a
  concrete faction pick (guest or host) is refused. Editable PATCH fields unchanged
  (`vpsToWin`, `undoPolicy`, `clockPreset`, `chessClock`, `mapString`, `speakerIndex`).
  Older drafts without the new keys load/patch with the defaults.
- `src/api/seats.py` (neighbour, 3 lines) — passes the stored draft to `new_draft` so
  the PUT fixed-field check can compare; without it the ticket's PUT rule is unenforceable.
- `tests/test_lobby_draft_settings.py` — fixed fields refused via PATCH (each one) and
  via PUT, player count fixed via PUT, editable ones accepted, reset reopens them,
  same-value re-send allowed, random mode forces `RANDOM_FACTION` and refuses picks,
  old-shape draft round-trip; the T-0512 shrink test reworked to the first-PUT clamp
  (intent kept).
- `tests/test_network_game.py` (neighbour) — three scenarios that changed fixed fields
  mid-lobby now assert the 422 refusal with their original intent kept (guest still sees
  the host's PAX choice; draw-two deal still works and refuses pool/toggle changes;
  deal-with-draw-two-off checked on a fresh lobby; player-count PUT refused, no log line).
- `+frontend/src/domains/setup/creator/{LobbyCreator.tsx,creatorModel.ts,LobbyCreator.module.css,LobbyCreator.test.tsx}`
  — creator sections (Lobby, Lobby type, Game, Random block, Milty placeholder);
  `mode="create"|"edit"`; fixed fields disabled with "Fixed when the lobby opened."
  in edit mode; Milty fixes players at 6. Controls moved from `SettingsColumn`.
- `frontend/src/domains/setup/useSetupStore.ts` — `lobbyType`/`factionMode` fields,
  setters (Milty resizes to 6; random forces `RANDOM_FACTION` slots), `setFaction`
  refuses concrete picks in random mode, `reset()` defaults.
- `frontend/src/domains/network/setupSync.ts` — draft/snapshot fields, `creatorFieldsFromDraft`
  (absent in older drafts = keep local), both PUT sites carry them, PATCH never sends
  them, guest faction picks stripped client-side in random mode, exported
  `putInitialDraft()` for the creator's "Open lobby".
- `frontend/src/domains/network/LobbyBrowser.tsx` (+ test updates) — "Create lobby" and
  "Solo vs bots" now open the creator (name/visibility moved there); interrupt confirm kept.
- `frontend/src/pages/StartScreen.tsx` — new `creator` view between `lobbies` and
  `setup`; "Open lobby" commits creator settings, calls `/lobby/open {reset}`, sends the
  first draft PUT, then enters the lobby. Back returns to the browser, nothing opened.
- `frontend/src/domains/setup/room/SettingsColumn.tsx` (+ `.module.css` summary classes) —
  read-only settings summary for everyone, host-only "Game settings" opening
  `LobbyCreator mode="edit"` as a modal (saves patch only editable fields + lobby
  name/visibility), invite links, quick seat presets and the draw-two Deal button stay.
  `LobbyRoom.tsx` needed no change.
- `frontend/src/domains/setup/room/LobbyRoom.test.tsx` — summary/host-button semantics;
  PAX/shrink cases moved to the creator tests (covered there).
- `frontend/e2e/{fixtures.ts,network-game.e2e.ts}` — solo/network flows go through the
  creator; `frontend/e2e/audit/shell.audit.ts` — creator screen shot added
  (`lobby-creator__1920/1366.png`, all checks ok).

QA (all run in this session):

- `uv run pytest -q tests/test_lobby_draft_settings.py tests/test_network_game.py tests/test_actor_guard.py`
  → 456 passed.
- `uv run ruff check src/api/lobby_draft.py tests/test_lobby_draft_settings.py` → clean.
- `uv run mypy src/api/lobby_draft.py tests/test_lobby_draft_settings.py` → clean.
- `npx tsc --noEmit -p tsconfig.app.json` → clean.
- `npx eslint src/domains/setup src/domains/network src/pages e2e` → clean.
- `npx vitest --run src/domains/setup src/domains/network src/pages` → 406 passed (44 files).
- `npm run e2e` → 12 passed. Extra: `npm run e2e:shell` → 7 passed, creator shots all-ok.

### Anti-vacuity

- Backend: temporarily disabled the `lobbyType` fixed check in `apply_patch`
  (`if False and ...`), ran
  `test_fixed_fields_refused_after_open_via_patch[patch0]` → FAILED at
  `assert res.status_code == 422` (`assert 200 == 422`, draft carried
  `"lobbyType":"milty"`). Restored → `tests/test_lobby_draft_settings.py` 49 passed.
- Frontend: temporarily rendered the creator's fixed `<fieldset disabled={false}>`,
  ran `LobbyCreator.test.tsx -t "disables the fixed fields"` → FAILED at
  `expect(... radio "Random").toBeDisabled()`. Restored → 9 passed.

Skipped: full pytest suite (parallel builder runs it; ticket QA list used instead).

Open questions / follow-ups:

- `frontend/trailer/cinema.trailer.ts` still clicks "Solo vs bots" straight into the
  lobby (now lands in the creator) — outside this ticket's owns list; needs a
  one-line "Open lobby" click in that flow when the trailer next runs.
- Deviations from the owns list, all forced neighbours: `src/api/seats.py` (PUT check
  needs the previous draft), `tests/test_network_game.py` (step 2's intent fixes),
  `SettingsColumn.module.css` (summary classes). No other files touched; parallel
  workers' files untouched.

### Attempt 2

Reviewer CHANGES_REQUESTED fixes (seats.py kept as necessary/minimal):

1. Milty map/speaker (backend): `apply_patch` refuses a changed `mapString`/
   `speakerIndex` on a Milty draft (422, same-value/absent OK — map and speaker are
   editable after opening for Random only, R44.5c); the PUT fixed check applies the
   same rule. `new_draft` normalizes a Milty PUT to the neutral defaults
   (`factionMode="choose"`, `mapString=""`, `speakerIndex=None`). Tests:
   `test_milty_patch_of_map_and_speaker_refused`,
   `test_milty_put_normalizes_random_only_fields`.
2. `StartScreen` "Open lobby" commits `""`/`null` for map/speaker when the type is
   Milty instead of the Random block's leftovers.
3. Milty faction mode: creator/store reset it to "choose" on switching to Milty
   (`normalizeCreatorValue`, store `setLobbyType`/`setFactionMode` guards); the backend
   never forces `RANDOM_FACTION` slots for Milty (forcing is Random-lobby only) and the
   settings summary labels Milty factions "Milty draft", never "Random factions".
   Tests on both sides (creator switch + model, backend PUT normalization).
4. Random + draw-two: the creator clears `drawTwo` when entering random mode
   (`chooseFactionMode` via `normalizeCreatorValue`; store guards too) and `new_draft`
   refuses the combination with 422. Tests on both sides.

Nits: `SettingsColumn.saveCreator` sends one combined `lobbyActions.open` for
name+visibility; `putInitialDraft(queryClient)` seeds `LOBBY_KEY` with the PUT
response (StartScreen passes its client) so the room mount does not re-PUT —
`setupSyncRace.test.tsx` asserts the seeded cache and exactly one PUT under
StrictMode; the dead `useLobbyRoom` setters (`setPlayerCount`/`setFactionPool`/
`setDrawTwo`, no production callers) are removed (its two test call sites now use
the store directly, speaker clamp still covered).

QA (attempt 2, all run in this session):

- `uv run pytest -q tests/test_lobby_draft_settings.py tests/test_network_game.py tests/test_actor_guard.py`
  → 459 passed.
- `ruff` + `mypy` on `lobby_draft.py`, `seats.py`, `test_lobby_draft_settings.py` → clean.
- `npx tsc --noEmit -p tsconfig.app.json` → clean.
- `npx eslint src/domains/setup src/domains/network src/pages e2e` → clean.
- `npx vitest --run src/domains/setup src/domains/network src/pages` → 414 passed;
  after the eslint-driven mock tidy, the creator + sync-race files re-ran green (15 tests).
- `npm run e2e` → 12 passed.

### Anti-vacuity (attempt 2)

- Backend: temporarily disabled the Milty `mapString` guard in `apply_patch`, ran
  `test_milty_patch_of_map_and_speaker_refused` → FAILED at
  `assert client.patch(..., {"mapString": "6p-random"}).status_code == 422`
  (`200 == 422`). Restored → the three new backend tests pass.
- Frontend: temporarily removed the draw-two clearing from `normalizeCreatorValue`,
  ran `LobbyCreator.test.tsx -t "Random factions clears draw-two"` → FAILED at the
  submitted `drawTwo` assertion. Restored → creator + sync-race files green (15 tests).

Skipped: full pytest suite (another builder's lane). Open questions: none new;
the trailer follow-up from attempt 1 stands.
