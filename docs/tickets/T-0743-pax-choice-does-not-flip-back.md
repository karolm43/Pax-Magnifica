---
id: T-0743
title: PAX DLC choice is one remembered setting - it never flips back to off by itself
status: open
owner: builder
scope: frontend
created: 2026-12-19
---

## Goal

When the player turns PAX 1.1 on - in the main menu tile or in the lobby creator - it stays on: the next lobby, a
reload and a network sync all show it on until the player turns it off. The menu tile's text tells the truth (today
it says "On by default for every new game you host" while the default is off).

## Context

- User decision 2026-12-19 (Polish): "niech tak się nie odznacza" (it must not uncheck itself). v1 ships official only
  (T-0742), so the default stays **off**; only the "flips back" bugs are fixed here. Director interpretation: the
  creator toggle and the menu tile are the same remembered choice (`settings.paxDefault`).
- Paths that drop the choice today:
  - creator reset on every open: `frontend/src/pages/StartScreen.tsx:88-90` `setup.reset()` ->
    `frontend/src/domains/setup/useSetupStore.ts:404-410` `initialPax()` from `settings.paxDefault`, seeded `:416` -
    a toggle made only in the creator is lost on the next lobby;
  - network sync fallbacks to `false`: `frontend/src/domains/network/setupSync.ts:322-326` `draftPax(d)` maps a
    missing field to `false`; `:478-480` role fallback `{ pax: false, ... }` without a draft; applied `:503`; only the
    host sends `pax` (`:697`);
  - edit mode locks the switch: `frontend/src/domains/setup/creator/LobbyCreator.tsx:517,528`.
- Default and copy: `frontend/src/state/appStore.ts:80` (`paxDefault: false`), `:136`; menu tile
  `frontend/src/pages/MainMenu.tsx:273-281` (copy `:279`); tile component `frontend/src/shared/ui/PaxDlcTile.tsx`.
- Backend: `src/api/routers/game.py:510-513` (`request.pax`), `frontend/src/api/useNewGame.ts:178`.
- Tests: `frontend/src/domains/setup/useSetupStore.test.ts`, `frontend/src/domains/network/setupSync.test.ts`,
  `frontend/src/domains/network/setupSyncRace.test.tsx`, `frontend/src/domains/setup/creator/LobbyCreator.test.tsx`,
  `frontend/src/pages/MainMenu.test.tsx`.

## Steps

1. `frontend/src/domains/setup/creator/LobbyCreator.tsx` / `useSetupStore.ts` - the host's creator toggle also writes
   `settings.paxDefault` (one remembered choice); the host may still switch PAX while the lobby is not started (edit
   mode keeps it enabled for the host until the game starts; guests stay read-only).
2. `frontend/src/domains/network/setupSync.ts` - a draft without a `pax` field keeps the local value instead of
   forcing `false`; the role fallback uses `settings.paxDefault` for the host.
3. `frontend/src/pages/MainMenu.tsx:279` - copy "Off by default. When on, every new game you host includes PAX 1.1."
   (`PaxDlcTile` look is T-0744's).
4. Tests: creator toggle on -> `setup.reset()` -> still on; draft without `pax` keeps on; host toggles in edit mode;
   guest cannot; menu copy.

## Done when

- Manual: turn PAX on in the creator, leave, open Play again -> on; reload -> on; menu tile -> on.
- Tests of step 4 pass; `### Anti-vacuity`: restore the `false` fallback in `draftPax` and its test fails.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup src/domains/network src/pages src/state
npx vitest --run src/domains/setup src/domains/network src/pages src/state
```

## Out of scope

- Where and how the PAX information looks in the menu (T-0744, designer).
- Backend content sets, `assets/enabled_sources.json`, the default value (stays off).
