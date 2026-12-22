---
id: T-0868
title: Action screen rebuilt - one top bar with resources, player seats, action bar, modern feed, sectioned hand
status: done
owner: designer
scope: frontend
created: 2026-12-22
---

## Goal

In a normal turn the board is the hero. One top bar shows your economy, command tokens and technologies at a glance.
Players are small portraits with VP and strategy cards. Your actions are a compact, modern bar that keeps its size and
place and lights up on your turn. The hand shows its card kinds side by side, and the feed reads as a clean timeline.

## Context

- Spec and order of work: `docs/plans/ui-refactor.md` (read "User decisions", "Direction" and "Working rules" first).
- Worktree `..\pax-game-screen-proto`, branch `ui-refactor`. The user judges the running game before tests and reviews.
- Hard limits: `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md`, layers only from
  `frontend/src/styles/zIndexVariables.css`, 12 px font floor, ARIA-role tests, no backend or request changes.
- Shots in `fuzz_reports/ui-refactor/` of the main tree: `porownanie-action.png` (its "after" only removes noise; the user
  wants a much stronger change), `ref-user-topbar.png` and `ref-user-hand.png` (TI Digital crops the user likes). Take
  them as inspiration, in the style the user picked in T-0869. Copy none of their art and commit none of these images.
- **Top bar** (`ref-user-topbar.png`): resources, influence, commodities and trade goods left; Tactics / Fleet / Strategy
  triangles in the middle; technology counts per colour right. Today there are two rows:
  `frontend/src/layout/SiteHeader.tsx` (`TurnStatusChip`, `TacticalTrail`) and the tab row in
  `frontend/src/pages/GameMapPage.tsx:207-244`.
  - `frontend/src/domains/game-shell/components/ResourceBar/ResourceBar.tsx` has all but technology colours: economy
    149-204, tokens 206-226 (your tactic tokens are dragged to activate a system: keep that), ships 105-135, fragments
    228-232. It has no test file.
  - Technology colours: derive from the owned technologies already in the client, see
    `frontend/src/domains/player/components/PlayerCardShared/PlayerCardDeck.tsx:45-52`.
  - Optimal values, ships and fragments may leave the resting view but stay reachable by mouse and keyboard.
  - A new height changes `--map-viewport-top` (`frontend/src/styles/themeSharedTokens.css:25-33` and 213-235),
    `APP_HEADER_HEIGHT` in `frontend/src/shared/ui/AppHeader.tsx:11` and `VIEWPORT_TOP` in
    `frontend/e2e/audit/windowChecks.test.ts:32`.
- **Players:** `frontend/src/domains/game-shell/components/GameStatePanel.tsx`, `buildSeats` 204-225 and `TurnOrder`
  419-448. VP and strategy cards are not shown there today but are in the player data. Portraits: see T-0866.
- **Action bar:** `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx` (Activate system, Pass,
  Component, Transaction, End turn, Expedition) is a tall stack of disabled buttons outside your turn. The user rejected
  a panel that shrinks between turns (as in the "after" shot): same size and place always. The user wants this and the
  other function buttons (map tools, lenses) modern, like the hexagonal icon buttons in `ref-user-hand.png`. T-0863
  changes this file and `GameStatePanel.tsx`; its end-of-turn window keeps working.
- **Feed:** `frontend/src/domains/game-shell/components/ActivityPanel/`. Nearly every entry is an outlined box, and long
  "everyone passed" lists drown the real events. Structure stays per `docs/UI_DECISIONS.md` (c): Round > Phase > Turn >
  Step, foldable, player colours, search, export. No effect may disappear from the feed.
- **Hand** (`ref-user-hand.png`): `frontend/src/domains/game-shell/components/BottomHandDock/`. Named sections visible
  together with overlapping cards instead of one tab at a time. The user also likes whole cards with their art, so a card
  shows its whole face on hover or focus. Dragging a legal card from the hand, exhausting planets while paying, the
  timing hint and Undo / Hold / Boosts keep working. Large hands (20+ cards) must stay usable.

## Steps

1. Baseline shots at 2560x1440: your turn, another player's turn, tactical action, secondary queue, small and large hand.
2. Top bar, player seats, action bar, feed and hand as one composition, not five separate restyles.
3. Remove repeats: active player lives in the seats, phase in the phase panel, your actions in the action bar.
4. Shots of the same states; the user judges in the running game.
5. After the yes: tests (including `+frontend/src/domains/game-shell/components/ResourceBar/ResourceBar.test.tsx`), E2E
   selectors and geometry constants, `frontend/src/ds/STYLE.md`, and `docs/UI_DECISIONS.md` (d) if tabs are gone.

## Done when

- The user accepts the screen in the running game.
- One top bar: resources, influence, commodities, trade goods, three token pools and four technology colours at rest.
- Every player's VP, strategy cards, passed and active state are readable without opening a panel; no WAITING labels.
- The action bar has the same size and place on your turn and on another player's turn;
  outside your turn its buttons are muted and it says who is playing. On your turn every current action is there.
  Icon-only buttons have an accessible name and a visible label on hover or focus.
- Every card kind in the hand is reachable, and a card is recognisable without opening it.
- The new hand also works in the battle and invasion scenes, where it stays visible: it covers no control there, and the
  scenes' own graphics and box layout are unchanged (shots of both in `## Result`).
- No control of the old rows is lost: search, lenses, tabs, live status, tools, tactical trail.
- Nothing overlaps or clips at 2560x1440, 1920x1080 and 1366x768.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src
npx vitest --run src
npm run build
npx playwright test e2e/window-slots.e2e.ts e2e/tactical-flow.e2e.ts
```

## Out of scope

- Map tiles and player panels on the map, tactical and production windows (next step), battle, council, backend.

## Result

Not built as its own ticket. Merged into T-0867 (director with the user, 2026-12-22): the user wants the whole game screen
in one step, in the accepted style D.
