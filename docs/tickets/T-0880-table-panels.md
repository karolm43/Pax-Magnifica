---
id: T-0880
title: Table panels - Objectives and General become one screen, Player and Players in the style of the game screen
status: open
owner: designer
scope: frontend
created: 2026-12-23
---

## Goal

The top bar has four pages: Map, Objectives, Player, Players. Objectives shows everything about the race for points and the
shared table, large enough to read across a room. Player and Players look like the same game as the map.

## Context

- User decision 90 in `docs/plans/ui-refactor.md`: Objectives and General are joined. The rest is the director's reading of the shots
  taken at 2560x1440 on 2026-12-23; the user agreed that the panels need a review.
- What is wrong today
  - **Objectives** (`domains/objectives/components/ScoreBoard/ScoreBoard.tsx`): small text, half of the screen empty.
  - **General** (`domains/game-shell/components/GeneralArea.tsx`): seats in turn order (already on the map), unpicked strategy cards, card pool,
    laws in play, and a technology catalogue that takes most of the page.
  - **Player** (`domains/player/components/PlayerTab/`): the best of the four, but navy blue while the game is dark brown.
  - **Players** (`domains/game-shell/components/PlayersTab.tsx`): useful, dense and small.
- Where the parts of General go
  - Card pool with draw and discard piles, laws in play and unpicked strategy cards: into Objectives. Laws are listed there already
    (`ScoreLawsRow`); one list, not two.
  - Seats: dropped, but nothing that only this list says may be lost.
  - Technologies: the question "who has what" is answered on the technology screen (`domains/technology/`), which must open for browsing at any
    time, in one click from the game. Check whether the catalogue shows anything that screen does not, and bring it along.
- Things that point at the old page: `domains/game-shell/components/mainTabs.ts:36`, `domains/navigation/mainTabStore.ts:4`, `pages/GameMapPage.tsx:148-151` (a deck search
  opens "general") and `:295`, `domains/tutorial/targets.ts:40`, `domains/tutorial/tourSteps.ts:300,470`, the phone tab strip and drawer.
- Hard limits: `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md`, layers from `frontend/src/styles/zIndexVariables.css`, 12 px floor, ARIA-role tests, no icons in
  text (T-0876), no backend or request changes. The user judges the running game before tests and reviews.
- Paths without a prefix are under `frontend/src/`.

## Steps

1. Baseline shots of the four pages at 2560x1440, in an early and a late round, with six players.
2. The joined Objectives page, then the technology question, then Player and Players.
3. Shots of the same states and 1920x1080, 1366x768. The orchestrator starts the game and the user judges it.
4. After the yes: tests, selectors in `frontend/e2e/**`, tour and tutorial targets, `docs/UI_DECISIONS.md`.

## Done when

- The user accepts the four pages in the running game.
- `## Result` has a table: every fact and control of the old General and Objectives, and where it is now.
- Scored and open objectives, points of every player and the points needed to win are readable at a glance at 2560x1440.
- A search for a deck still leads to that deck, and an old stored "general" page opens Objectives.
- Desktop only: the phone is parked (decision 96), no work and no check there.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src e2e
npx vitest --run src
npm run build
npx playwright test e2e/window-slots.e2e.ts e2e/tools.e2e.ts
```

## Out of scope

- Rules of scoring, new statistics, backend.
- The look of the technology screen (T-0878); here only what moves into it.
