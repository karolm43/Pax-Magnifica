---
id: T-0533
title: Lobby creator before the lobby - lobby type, every game setting; lobby keeps seats only; fixed vs editable settings
status: open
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
