---
id: T-0882
title: Game setup and game lobby - from "Play" to the first round in the style of the main menu
status: open
owner: designer
scope: frontend
created: 2026-12-23
---

## Goal

The way from "Play" to the first round feels like one product with the main menu: the player finds or creates a game, takes a seat,
picks a faction and prepares the home system. Every setting that exists today stays.

## Context

- User decisions 11, 85 and 94, and row 5a, in `docs/plans/ui-refactor.md`: full redesign in the main menu's style, with the faction portraits. The main menu
  itself is not touched and is the reference.
- The screens, in order
  1. Play: `frontend/src/domains/network/LobbyBrowser.tsx`
  2. Create lobby, Random and Milty: `frontend/src/domains/setup/creator/{LobbyCreator,MiltyPreview,SliceSettingsModal}.tsx`
  3. The room: `frontend/src/domains/setup/room/**`, with the Milty draft in `room/milty/`
  4. Faction preview: `frontend/src/domains/setup/preview/**`, `frontend/src/domains/setup/FactionSummary.tsx`
  5. The setup window in the game (home system, starting technologies, two secrets, reveal): `frontend/src/domains/setup/{GameSetupOverlay,HomeSetupPanel}.tsx`
- What is wrong today (director's reading of shots at 2560x1440 and 1366x768, 2026-12-23; screen 5, the Milty draft and guests were not shot)
  - Play and Create lobby: a narrow block in the middle, half of the screen unused. In Create lobby the few controls float in large
    empty boxes; every setting has the same weight, so the important ones (players, points, map, how factions are chosen) do not stand out.
  - The room: six seats do not fit even at 2560x1440. A bot seat takes as much space as a person, with a name field, two selects and three buttons always
    open. With seat 6 selected, seat 1 is cut at the top.
  - The room: the map preview draws empty hexes also when the map is already known (Default map).
  - The room: the settings are a small table that repeats the creator, and the chat hides behind a tab.
  - The faction tiles are the best part (large portraits), but their text is cut with an ellipsis.
  - Faction preview: a good portrait beside a long column of small chips with much empty space.
- The look must hold for a host, a guest (read-only settings, own seat only), a solo game against bots, Milty with bans, and 2 to 6 players.
- `frontend/src/ds/PageFrame*` is shared with the public pages (rules, codex, news); they must not get worse. `LobbyCreator` is used twice, as a page and inside the
  room (`room/SettingsColumn.tsx`).
- **Backdrop:** `assets/extra/main_menu.jpg` is there and used by Play, the creator, the room and the setup window. The room gets
  `assets/extra/lobby.jpeg`, delivered by the user on 2026-12-23 (a city at dusk, 2986x1280); it replaces the earlier choice `strategy2.jpg`.
  Its path stands in one place. If the front end needs it in the asset manifest, regenerate with `uv run python -m src.audit --write-manifest`.
  Do not generate or download art.
- T-0838 (login, invite, online table list) comes right after and takes over the look settled here.
- Hard limits: `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md`, layers from `frontend/src/styles/zIndexVariables.css`, 12 px floor, ARIA-role tests, no icons in
  text (T-0876), no backend or request changes. The rules of the setup are in `docs/rules/R44.md` and `docs/rules/R45.md`.

## Steps

1. Baseline shots of all five screens at 2560x1440 and 1366x768: host, guest, solo, Milty draft with bans, a faction that chooses its
   starting technologies.
2. The room first, because it is the heart of the setup. The orchestrator starts the game and the user judges the direction there.
3. After the yes: the other four screens in the same style, shots of the same states, and again the user's judgement.
4. Then tests, selectors in `frontend/e2e/**`, `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md` if a shared part changed.

## Done when

- The user accepts the five screens in the running game.
- All six seats with player, colour, faction and bot or human are visible without scrolling at 2560x1440 and 1920x1080.
- "Start game", or the reason why it is blocked, is always visible.
- Every setting of today is still there; `## Result` lists the ones that moved. The number of clicks from "Play" to a started solo game is not higher.
- Every fact in the faction preview can still be opened for its full text.
- Keyboard use is not worse. Desktop only: the phone is parked (decision 96).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup src/domains/network src/ds e2e
npx vitest --run src/domains/setup src/domains/network src/pages src/ds src/styles
npm run build
npx playwright test e2e/opening.e2e.ts e2e/milty-draft.e2e.ts e2e/network-game.e2e.ts e2e/solo-game.e2e.ts e2e/training-game.e2e.ts
```

## Out of scope

- The main menu, and the opening story (`GameIntro`).
- Login, invitation and the online table list (T-0838).
- New settings, setup rules, lobby requests, map generation.