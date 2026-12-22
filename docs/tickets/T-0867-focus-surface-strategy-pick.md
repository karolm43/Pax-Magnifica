---
id: T-0867
title: Focus surface for blocking decisions, first used by the strategy card pick
status: open
owner: designer
scope: frontend
created: 2026-12-22
---

## Goal

Picking a strategy card feels like the one thing on the table: the board is blurred and dimmed, the cards stand large and
centred on the screen, and nothing lies over them or shows through. The player can look at the map and come back.

## Context

- Spec and order of work: `docs/plans/ui-refactor.md` (read "User decisions", "Direction" and "Working rules" first).
- Worktree `..\pax-game-screen-proto`, branch `ui-refactor`. The user judges the running game before tests and reviews.
- Hard limits: `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md`, layers only from
  `frontend/src/styles/zIndexVariables.css`, 12 px font floor, ARIA-role tests, no backend or request changes.
- Style: the direction the user picked in T-0869; this ticket also writes it into `frontend/src/ds/STYLE.md` and
  `frontend/src/ds/tokens.css`. Copy no TI Digital art.
- Accepted direction: local shot `porownanie-strategy.png` in `fuzz_reports/ui-refactor/` of the main tree (before /
  after). The "after" is injected CSS (`mock.css` beside it), a sketch and not code to copy.
- Problem today: the scrim lies only under the arc, so the phase panel, player panels and feed show through and beside
  the cards.
- Code: `frontend/src/domains/game-shell/components/StrategyCardTable/StrategyCardTable.tsx` (collapse button 170-181,
  phase gating 91-92 and 128-129), `frontend/src/shared/ui/StrategyCardPicker/StrategyCardPicker.tsx` (layouts `fan` and
  `panel`; `GameStatePanel.tsx` uses `panel` and must keep working).
- Parallel surfaces to replace over time, not in this ticket: `frontend/src/shared/ui/AppModal.tsx`,
  `frontend/src/shared/ui/hudChrome.module.css`, `DecisionFrame`, `Surface`.
- E2E that use the pick and the collapse button: `frontend/e2e/network-game.e2e.ts:198-233`,
  `frontend/e2e/tools.e2e.ts:28`, `frontend/e2e/training-game.e2e.ts:55-58`.

## Steps

1. Baseline shots at 2560x1440: your pick, someone else's pick, collapsed.
2. One focus surface in `frontend/src/ds/` that owns backdrop, layer, title and the "look at the map" toggle; callers
   pass content and actions only. Build what the strategy pick needs, no options for later screens.
3. Strategy pick on that surface. Current picker, pick order, speaker, trade goods on cards and taken cards stay readable.
4. Shots of the same states; the user judges in the running game.
5. After the yes: tests, E2E selectors and a short "Focus surface" entry in `frontend/src/ds/STYLE.md`.

## Done when

- The user accepts the screen in the running game.
- During a pick nothing overlaps a card at 2560x1440, 1920x1080 and 1366x768; the top bar and the banner slot stay free.
- The map is reachable during the pick and the way back is obvious; both work by keyboard.
- A reaction banner that arrives during the pick is visible and usable.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src
npx vitest --run src
npm run build
npx playwright test e2e/window-slots.e2e.ts
```

## Out of scope

- Other decision windows, the action screen (T-0868), Trades (T-0866), card art, pick rules.
