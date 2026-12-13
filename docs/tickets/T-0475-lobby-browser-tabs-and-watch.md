---
id: T-0475
title: Lobby browser tabs (Open / Your games / Watch), search, filters and read-only spectating
status: done
owner: builder
scope: frontend
created: 2026-12-13
---

## Goal

The Play screen gets three tabs with counts:
- **Open lobbies:** listed lobbies you can join.
- **Your games:** our saved games, with Load.
- **Watch:** running games on the network.

A search box filters by lobby, host or player name. A Filters popover narrows by free seats, VP target, map
kind and content tags (PoK, Thunder's Edge, PAX). Watch opens the game read-only. A "Spectating" pill sits in
the top bar, every action control is hidden or disabled, and a Leave button returns to the browser.

## Context

- Visual reference: `docs/tickets/ref/TIONLINE_REFERENCE.md` - read it first, especially "Lead with our strengths": take tionline.app's information layout, not its look; our faction portraits, quotes/lore and existing UI lead (user decision 2026-12-13). You may view https://tionline.app/ read-only in the browser tools; never create lobbies or log in.
- Browser today: `frontend/src/domains/network/LobbyBrowser.tsx` (layout `:1-9`, rows `:78-109`, own-lobby
  actions `:227-265`, create form `:333-391`, join by address `:454-484`), polling
  `frontend/src/domains/network/useLobby.ts:98-111`, navigation `lobbyNavigation.ts:34-42,70-74`, test
  `LobbyBrowser.test.tsx`.
- Saves list: `frontend/src/domains/network/LobbyScreens.tsx:18-88` (`describeSave`, `LoadGameModal`) and
  the menu's recent games (`frontend/src/pages/MainMenu.tsx:104-148`). Reuse the same data source.
- Backend from T-0471: listing fields `vps_to_win, map_kind, tags, round, phase, last_move_at, seats,
  spectators`, `POST /lobby/watch` → spectator token, `Identity.spectator`.
- Read-only game: the server already refuses every action for a seatless member. The UI must not offer
  them. Find the identity/`you` source the game shell reads (`frontend/src/state/appStore.ts`) and add
  `isSpectator`. Hide the hand, turn controls and decision windows behind it.
- Create panel (name, lobby name, Listed / Invite only, Solo vs bots) stays.
- Depends on T-0471. Must not touch `frontend/src/domains/setup/**` (T-0473/T-0474).

## Steps

1. `+frontend/src/domains/network/lobbyFilters.ts` — pure `filterListings(rows, {query, freeSeats, vps,
   mapKind, tags})` and tab partitioning (open / in game / own saves).
2. `frontend/src/domains/network/LobbyBrowser.tsx` — `tablist` with 3 tabs + counts, `searchbox`, Filters
   button + popover, Refresh. Watch rows call `POST /lobby/watch` then navigate to the game.
3. `frontend/src/domains/network/useLobby.ts` / `lobbyNavigation.ts` — watch join + storing the spectator
   token like a member token.
4. `frontend/src/state/appStore.ts` + the game-shell gate that renders hand / controls — `isSpectator` hides
   action UI. Add a top-bar "Spectating · Leave" pill (existing chip/button components).
5. Tests: `+frontend/src/domains/network/lobbyFilters.test.ts`; `LobbyBrowser.test.tsx` (tabs by role,
   search narrows rows, Watch button only on in-game rows); a game-shell test asserting no turn controls for a
   spectator.

## Done when

- Three tabs with live counts; search and filters work together; Your games loads a save.
- Watch enters a running game read-only, with no actionable control visible, and Leave returns to the browser.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/network src/state src/domains/game-shell
npx vitest --run src/domains/network src/state src/domains/game-shell
```

## Out of scope

- Row visual design (T-0476), home hero (T-0472).
- Backend. Accounts or friends.

## Result

Implemented the Play-screen tabs (Open lobbies / Your games / Watch with live counts), a search
box (lobby + host name on listings, file + seated player names on saves — the T-0471 listing
carries no seated player names), a Filters popover (free seats, VP target, map kind, content
tags; search and filters combine), Refresh, Watch via `POST /lobby/watch`, Your-games save
loading, and read-only spectating (hand dock, turn controls, secret-hand entry and decision
surfaces hidden; "Spectating · Leave" pill).

Changed files:

- `frontend/src/domains/network/lobbyFilters.ts` (+ `.test.ts`, new) — pure `partitionListings`,
  `filterListings`, `filterSaves`, `freeSeatCount`, `tabCounts`.
- `frontend/src/domains/network/LobbyBrowser.tsx` (+ `.test.tsx`) — `tablist` with counts,
  `searchbox`, Filters button/popover, Refresh, Watch rows, Your-games rows (reuses
  `describeSave`/`formatSavePhase` from `LobbyScreens`), enriched row meta (VP, round/phase,
  tags, watching count) only when the fields are present. No CSS changes (T-0476 owns visuals;
  toolbar reuses the existing segment/input classes plus minimal inline layout).
- `frontend/src/domains/network/useLobby.ts` — T-0471 listing fields (`vps_to_win`, `map_kind`,
  `tags`, `round`, `phase`, `last_move_at`, `seats`, `spectators`) and `spectators` on
  `LobbyView`; `watch` action (own server: stores the spectator token like a member token) and
  exported `watchAt` (cross-origin mint for a friend's server).
- `frontend/src/domains/network/lobbyNavigation.ts` — `watchUrl(origin, token)` (token rides in
  `?token=`, picked up and stripped by `actorIdentity` on the host page).
- `frontend/src/domains/network/useNetworkMe.ts` — neighbour edit: `spectator?: boolean` on
  `NetworkMe` (the backend already sends it; built on T-0473's `chat_seq` pattern).
- `frontend/src/state/appStore.ts` — `isSpectator` + `setSpectator`.
- Game-shell gate (exact files): `components/TurnControls/useDeskPlayer.ts` returns no desk
  player for a spectator — both `BottomHandDock` and `TurnControls` render from it and return
  `null` without one, so hand + turn controls hide centrally; decision windows were already
  hidden via `canActAs` (spectator `player_id` is null).
  `components/SecretHand/useSecretHandAccess.ts` — explicit spectator exclusion.
  `components/SpectatorPill.tsx` (new, + `.test.tsx`) — syncs `appStore.isSpectator` from
  `/network/me`, renders the "Spectating · Leave" pill; Leave calls `leave()` (spectators may
  `/lobby/leave`), clears the flag and returns to the browser (remembered home when visiting).
 -Mounted in `components/layouts/PannableMapView.tsx` next to `TurnControls` (the top bar lives
  in `pages/**`, out of scope here; the pill therefore shows with the map tab).
  `components/TurnControls/useDeskPlayer.test.tsx` (new) — no desk player for a spectator.

QA (in `frontend/`, real output this session):

- `npx tsc --noEmit -p tsconfig.app.json` — exit 0, no errors.
- `npx eslint src/domains/network src/state src/domains/game-shell` — exit 0.
- `npx vitest --run src/domains/network src/state src/domains/game-shell` — 102 files,
  616 tests passed (LobbyBrowser 15 incl. new tabs/search/filters/Watch/Refresh/Your-games
  tests and the three pre-existing tests moved to the Watch tab; lobbyFilters 5;
  useDeskPlayer 2; SpectatorPill 3).

### Anti-vacuity

Each production change was temporarily disabled by editing only my own file, the new tests were
run red, then the change was restored and run green (final full run above: 616 passed):

- `useDeskPlayer.ts` spectator early-return commented out →
  `useDeskPlayer.test.tsx > gives a spectator no desk player...` FAILED (spectator got
  "Desk: sol" instead of no desk player); restored → green.
- `lobbyFilters.ts` partitioning forced everything to Open →
  6 failures, incl. `lobbyFilters.test.ts > partitions running games onto Watch...`,
  `LobbyBrowser.test.tsx > Watch opens a running game... / shows three tabs with live counts`;
  restored → green.
- `SpectatorPill.tsx` store-sync effect disabled →
  `SpectatorPill.test.tsx > shows Spectating + Leave for a spectator and flags the store`
  FAILED (1 failed, 2 passed); restored → green.

Skipped / notes:

- No backend, `pages/**`, `setup/**` or CSS files touched (per scope). Remote-server Watch
  lands directly on the host's `/game` (preserving the remembered home needs a StartScreen
  entry param — `pages/**` is the designer's; noted for follow-up if wanted).
- Live end-to-end watch against a running server not exercised in a browser here; the flow is
  covered by component tests with a stubbed fetch (own-server `/lobby/watch` + token storage +
  `onEnterGame`, cross-origin mint via `watchAt`/`watchUrl` helpers).
- Unrelated uncommitted changes from parallel sessions (`T-0477`, `src/api/routers/network.py`,
  `src/api/saves.py`, `tests/test_save_story.py`) were present in the tree and left untouched.

### Attempt 2

Reviewer CHANGES_REQUESTED fixes (frontend only; no backend, no `pages/**`):

**SHOULD_FIX 1 — spectator action surfaces.** New central helper
`frontend/src/domains/network/useIsSpectator.ts` (+ test): reads `/network/me` and mirrors
`appStore.isSpectator` (NIT 3: the store flag is now written/read through this one hook, no
dead state). `useDeskPlayer`, `SpectatorPill` (own sync effect dropped) consume it.

Surface sweep (each checked; guard = one `useIsSpectator` check unless noted already-safe):

| Surface | Verdict |
|---|---|
| Tactical Action wizard (`TacticalActionWindow.tsx`) | **Was exposed** (desk undefined defeated its desk check) → `if (spectator) return null`. New test: hidden even when desk is the turn player. |
| Activate-system consumption (`TurnControls.tsx` effect) | **Was posting** for a null-desk spectator → effect returns early for spectators (does not consume or post). |
| Offers / DecisionCenter (`domains/offers/AbilityPrompts.tsx`) | Server sends a seatless viewer no offers, but rows/heroes were not explicitly gated → `if (spectator) return null` before render. |
| Reaction banners + hand drag (`BottomHandDock`) | Already safe: component returns `null` without a desk player (spectator has none) before any banner/dock renders. No change. |
| Transaction modal | Already safe: opened only from `TurnControls` (hidden), Council trader (`owners` empty for spectator → no button), or an offer invite (none for seatless). No change. |
| Chat send (`ChatPanel.tsx`) | Already safe: compose only renders when `me` (seat owner) exists; spectator sees "only seated players can write", and `send()` guards `!me`. No change. |
| Strategy prompt dock (`StrategyCardTable`, `StrategyPrimaryStepModal`) | Already safe via `canActAs` (spectator `player_id` null → false). No change. |
| Strategy picker god mode (`useStrategyPicker.ts`) | **Was exposed** via the local `skipPhases` setting → `godMode && !spectator`. |
| Production overlay (`ProductionOverlay.tsx`) | Already safe: `canActAs(view.playerId)` gate → null for spectator. No change. |
| God-mode unit drag (`domains/map/.../useUnitDrag.ts`) | **Was exposed** (persisted `freeUnitDrag` + drag start had no spectator check) → drag `start()` returns early for spectators. |
| Space Cannon windows (`SpaceCannonResponseWindow`, `SpaceCannonStepPanel`) | Already safe: role derives from desk (undefined → null); panel only lives inside the two windows above. No change. |
| ResourceBar / secret hand | Already safe: null without desk (`ResourceBar`), explicit spectator exclusion (`useSecretHandAccess`). No change. |

**SHOULD_FIX 2 — cross-origin Watch.** Removed `watchAt` (cross-origin POST, CORS-blocked).
Watch on a remote lobby now navigates with a watch intent, mirroring join-by-address:
`watchUrl(origin, name, home)` → `/?watch=1&name=...&home=...`
(`lobbyNavigation.ts`, plus `readWatchEntry`; `stripStartEntry` also strips `watch`).
On load, `LobbyBrowser` (mounted by the start screen on the host page) reads the intent,
POSTs same-origin `/lobby/watch`, stores the spectator token and enters the game — no
`pages/**` change needed. Same-server Watch keeps the direct fetch.

NITs: (4) search placeholder now "Search lobby or host" (listings carry no player names;
saves still search player names). (5) `SpectatorPill` Leave test now uses the real
`useLobbyActions().leave` against a fetch stub and asserts the stored seat token
(sessionStorage + in-memory) is cleared. (6) Own-server Watch test now uses a network guest
identity (`network: true, host: false`), not the local host.

Changed in attempt 2: `useIsSpectator.ts` (+test, new), `useDeskPlayer.ts`, `SpectatorPill.tsx`
(+test rewritten), `TacticalActionWindow.tsx` (+test), `TurnControls.tsx`,
`AbilityPrompts.tsx`, `useStrategyPicker.ts`, `useUnitDrag.ts`, `useLobby.ts` (watchAt
removed), `lobbyNavigation.ts` (+test), `LobbyBrowser.tsx` (+test: remote-navigation,
on-load watch, network-identity watch), `StrategyCardTable.test.tsx` (mock gains
`useNetworkMe` for the helper).

QA (frontend/, this session): `npx tsc --noEmit -p tsconfig.app.json` — exit 0;
`npx eslint` on all changed files — exit 0;
`npx vitest --run src/domains/network src/state src/domains/game-shell src/domains/offers`
— 121 files, **715 tests passed**. Also ran `src/domains/chat` and `useUnitDrag.test.tsx`
targeted (green; outside the ticket QA dirs).

Anti-vacuity (attempt 2): disabling the `TacticalActionWindow` spectator guard →
`never renders for a spectator...` FAILED (1 failed, 2 passed); disabling the on-load watch
effect in `LobbyBrowser` → `on load, a ?watch=1 arrival...` FAILED (1 failed, 16 passed).
Both restored → green (targeted rerun 25 passed; full QA above was run on the restored code
for tsc/eslint and on identical restored logic for the final targeted rerun).
