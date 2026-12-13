---
id: T-0478
title: "Your saga" data hook - the last save turned into a short chronicle
status: open
owner: builder
scope: frontend
created: 2026-12-13
---

## Goal

One hook gives the home screen everything for the "Your saga" card: the last played save, your faction and
portrait, the standings, the round and phase, a one-line chapter title, and the 3 most dramatic key moments
so far (hero played, Mecatol taken, objective scored...). All of it comes from our own Chronicle and
KeyMoments logic.

## Context

- Data: `GET /saves/{name}/story` from T-0477. Save list: `GET /saves` (`src/api/routers/network.py:445-456`)
  used by `frontend/src/domains/network/LobbyScreens.tsx:18-88` and the menu recent games
  (`frontend/src/pages/MainMenu.tsx:104-148`).
- Reuse, do not re-derive: `buildChronicle({entries, players, currentSeq})`
  (`frontend/src/domains/chronicle/buildChronicle.ts:40-71`: chapters with `title`, `opener`, `standings`,
  `closing`) and the KeyMoments handlers (`frontend/src/domains/game-shell/components/KeyMoments/keyMoments.ts:1-4,265-284`)
  to rank moments.
- Which seat is "you": the local player name / last seat from the existing profile (`ProfileChip`,
  `MainMenu.tsx:154-175`). If unknown, show the leader's perspective.
- Guests (not host) get no saves. The hook returns `null` and the card shows the "first game" invitation.

## Steps

1. `+frontend/src/pages/home/useLastSaga.ts` — picks the most recent non-broken save, fetches its story, runs
   `buildChronicle`, returns `{saveName, round, phase, vpsToWin, you, standings, chapterTitle, opener,
   moments: KeyMoment[] (max 3), load()}` or `null`. `load()` = the existing load path.
2. `+frontend/src/pages/home/useLastSaga.test.ts` — with a mocked story: picks the newest save, ranks
   moments, falls back to the leader when "you" is unknown, returns `null` for no saves or a broken save.

## Done when

- The hook returns a ready-to-render saga for the newest save, or `null`, and its tests are green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages/home
npx vitest --run src/pages/home src/domains/chronicle
```

## Out of scope

- Any visual (T-0479). Backend (T-0477). Changing `buildChronicle` behaviour (import only).
