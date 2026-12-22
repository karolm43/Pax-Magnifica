---
id: T-0867
title: Game screen in style D - top bar, players, activity, action wheel, strategy card, strategy fan, shared window colours
status: open
owner: designer
scope: frontend
created: 2026-12-22
---

## Goal

The real game looks like the accepted style D prototype, with the user's last corrections. One top bar, players with
portraits on the left, activity and the hexagon action wheel on the right, the hand dock below, the board in the middle.
In the strategy phase the cards stand in a fan above the dock and the screen says what is being chosen and by whom. Windows
that are not rebuilt yet take the same colours and frames, so they do not look like another game.

## Context

- Spec: `docs/plans/ui-refactor.md`, decisions 13-43. Later decisions win over earlier ones. This ticket replaces the old
  T-0867 and T-0868; the transaction window is T-0866 and stays as it is here.
- **Visual reference: prototype commit `a315f72d`** on `prototype/art-direction`, folder
  `frontend/src/prototype/artDirection/` (`StyleD.tsx`, `ChromeD.tsx`, `FanD.tsx`, `styleD.css`, `chromeD.css`, `fanD.css`,
  `base.css`). Shots: `fuzz_reports/art-direction/round3/` in the worktree `..\pax-game-screen-proto`. The code is
  throwaway: it hides the old HUD and presses its buttons. Do not merge or copy that trick; replace the old parts.
- Worktree `..\pax-game-screen-proto`, new branch `ui-refactor` from `main`. The user judges the running game first; tests
  and reviews come after the yes. Ports and saves must not touch `:8000`, `:5173` or the main checkout's `saves/`.
- New corrections by the user (2026-12-22), not in the prototype:
  - Players and activity get a delicate background: dark, slightly see-through, in the hand dock's colour, no strong frame.
  - Strategy pick: the fan stands higher, with a clear gap above the dock, and looks good. One heading over it names the phase
    and the task ("Strategy phase - choose your card"; for others "Xxcha is choosing"). Only the board is gently dimmed;
    top bar, players, activity and dock stay normal. The arrow puts the cards aside to see the map and brings them back.
  - The panel under the board is good as in the prototype. Its cards do not change.
  - A list of every player passing a pause becomes "Everyone passed"; who passed stays reachable by unfolding.
- Known prototype gaps to solve here: the fan has no recipient choice for the law Checks and Balances, and two strategy cards
  per player (games with few players) were never tried, neither in the fan, the player list nor the table card.
- Code to replace or restyle:
  - Header rows: `frontend/src/layout/SiteHeader.tsx`, `frontend/src/pages/GameMapPage.tsx` (tab row, `TabsControls` at 234),
    `frontend/src/domains/game-shell/components/TabsControls/TabsControls.tsx`,
    `frontend/src/domains/game-shell/components/ResourceBar/ResourceBar.tsx` (own tactic tokens are dragged to activate a
    system: keep that). Everything these rows offer stays reachable (decision 20).
  - Height constants: `--map-viewport-top` in `frontend/src/styles/themeSharedTokens.css:25-33` and `:214-235` (pinned in
    `frontend/src/styles/zIndexVariables.test.ts:236-244`), `APP_HEADER_HEIGHT` in `frontend/src/shared/ui/AppHeader.tsx:11`,
    `VIEWPORT_TOP` in `frontend/e2e/audit/windowChecks.test.ts:32`.
  - Players: `frontend/src/domains/game-shell/components/GameStatePanel.tsx` (`buildSeats` 204, `TurnOrder` 419; it also uses
    the picker's `panel` layout).
  - Actions: `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx`; the end-of-turn window and
    `expeditionButton.ts` rules (T-0863) keep working.
  - Strategy fan: `frontend/src/domains/game-shell/components/StrategyCardTable/StrategyCardTable.tsx`,
    `frontend/src/shared/ui/StrategyCardPicker/StrategyCardPicker.tsx` (recipient choice 224 and 392-412).
  - Activity: `frontend/src/domains/game-shell/components/ActivityPanel/` (grouped passers: `describeActivity.tsx:264-282`,
    `:993`, `:1432`). Structure per `docs/UI_DECISIONS.md` (c); no effect may disappear from the feed.
  - Board centring and fit: `frontend/src/domains/game-shell/components/layouts/PannableMapView.tsx` (decision 33).
  - Shared windows, colours and frames only: `frontend/src/shared/ui/AppModal.tsx`, `DecisionFrame`, `Surface`, `Panel`,
    `frontend/src/shared/ui/hudChrome.module.css`, `frontend/src/ds/FullscreenWindow.tsx`.
- Portraits: `portraitCandidates` in `frontend/src/domains/setup/FactionBackdrop.tsx`; files are large, check the load.
  The prototype knows where the face is for six factions only (`FACES` in `art.ts`); every faction needs a good crop. A
  faction without a portrait falls back to its emblem.
- Tutorial steps point at `tutorialTarget(...)` elements: every target on a replaced part moves to its new place.
- Hard limits: `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md`, layers only from
  `frontend/src/styles/zIndexVariables.css`, 12 px font floor, ARIA-role tests, no backend or request changes. No TI Digital art.
- Online beta runs beside this on `main`: do not touch `frontend/src/pages/MainMenu.tsx`, `frontend/src/main.tsx`,
  `frontend/src/domains/account/**` or `frontend/src/api/actorIdentity.ts`.

## Steps

1. Baseline shots at 2560x1440: your turn, another player's turn, tactical action, strategy pick (yours, theirs, set aside),
   a decision window, battle.
2. The game screen in style D with the corrections above. The parts it replaces are deleted, not hidden.
3. Shared windows take the new colours and frames; their layout and behaviour do not change.
4. Shots of the same states, plus two strategy cards per player, Checks and Balances, and an empty and a large hand. The
   orchestrator starts the game from the worktree and the user judges it.
5. After the yes: tests, E2E selectors, tutorial targets, `frontend/src/ds/STYLE.md` and `docs/UI_DECISIONS.md` (c)-(e), (j).

## Done when

- The user accepts the screen in the running game.
- Decisions 13-43 hold on the main screen, and nothing the old header rows offered is lost.
- Players and activity are readable over their background, also when the board is zoomed under them.
- In the strategy phase the phase, the task and the choosing player are clear at a glance, the fan touches neither the dock
  nor the player list, and the map is reachable and back by mouse and keyboard.
- Checks and Balances and two strategy cards per player work.
- The action wheel has the same size and place on every player's turn.
- A reaction banner that arrives at any time is visible and usable; nothing covers the top bar.
- Nothing overlaps or clips at 2560x1440, 1920x1080 and 1366x768.
- Battle and invasion keep their graphics and box layout, with the same hand dock.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src
npx vitest --run src
npm run build
npx playwright test e2e/window-slots.e2e.ts e2e/tactical-flow.e2e.ts e2e/network-game.e2e.ts e2e/tools.e2e.ts e2e/training-game.e2e.ts
```

## Out of scope

- The transaction window (T-0866), new layouts of the full views and decision windows, production, council, setup, battle
  layout, map tiles, main menu, card art, pick rules, backend.
