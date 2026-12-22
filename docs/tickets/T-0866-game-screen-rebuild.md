---
id: T-0866
title: Trades and transaction rebuilt - small real cards, faction portraits, no scrolling
status: open
owner: designer
scope: frontend
created: 2026-12-21
---

## Goal

Trading is a clear full-screen view: pick a player by portrait, then see "You give" and "You get" side by side with both
faction portraits. Promissory notes and other items are small cards that look like cards, and an ordinary deal fits on
the screen without scrolling.

## Context

- Spec and order of work: `docs/plans/ui-refactor.md` (read "User decisions", "Direction" and "Working rules" first).
- Worktree `..\pax-game-screen-proto`, branch `ui-refactor`. The user judges the running game before tests and reviews.
- Hard limits: `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md`, layers only from
  `frontend/src/styles/zIndexVariables.css`, 12 px font floor, ARIA-role tests, no backend or request changes.
- Style: the direction the user picked in T-0869.
- User on the T-0865 mock (2026-12-21): the trade window is fine, but with smaller cards, like TI Digital, and less
  scrolling. 2026-12-22: rebuild the transaction completely. The other T-0865 variants are dropped.
- Mock: `b-transaction.png` in the worktree's `fuzz_reports/prototype_game_screen/`. Its cards print full rules text and
  lore, so three notes fill half the screen. Full text belongs on hover or focus.
- Behaviour of both views: `docs/plans/trades-rework.md`. The logic comes from T-0864; this ticket adds none.
- Code, in `frontend/src/domains/game-shell/components/TurnControls/`: `TransactionModal.tsx`, `TradingTable.tsx`
  (steppers 422-437, notes 438-463, fragments 464-484, relics and action cards from 485; lines before T-0864),
  `transactionItems.tsx` (`TradeCard` 93-134). Notes are thin text chips today, not cards.
- The view also opens from `CouncilWindow.tsx`, `frontend/src/domains/strategy/cards/Trade.tsx` and
  `frontend/src/domains/offers/TransactionOfferPrompt.tsx`.
- Card face to share: `frontend/src/domains/game-shell/components/BottomHandDock/HandCard.tsx` (no size variant today);
  full text: `frontend/src/domains/cards/components/PromissoryNoteCard/PromissoryNoteCard.tsx`.
- Portraits: `frontend/public/faction_portraits/` has 66 factions as large PNGs (up to 1792x2400); six originals as
  thumbnails may be heavy, so check the load. Resolver: `portraitCandidates` in
  `frontend/src/domains/setup/FactionBackdrop.tsx:39-49`. A faction without a portrait falls back to its emblem.

## Steps

1. Baseline shots at 2560x1440: choosing a player, empty deal, full deal, incoming offer.
2. One small card face shared by hand and trades. The dock itself is redesigned in T-0868.
3. Players view and transaction view on the focus surface from T-0867; the old look is deleted.
4. Shots of the same states plus a hand with many notes, relics and fragments; the user judges in the running game.
5. After the yes: tests and selectors.

## Done when

- The user accepts both views in the running game.
- Every tradeable item is a recognisable small card or token; its full text is reachable by mouse and keyboard.
- An ordinary deal (trade goods, commodities, promises, one note each way) needs no scrolling at 2560x1440 or 1920x1080.
- It is always clear who gives what, what is a non-binding promise and who is Ready. The partner's hand stays hidden.
- The same view opens from the action phase, the council, the Trade card and an incoming offer.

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

- Trade rules, requests and bots (T-0864), hand dock redesign (T-0868), chat.
