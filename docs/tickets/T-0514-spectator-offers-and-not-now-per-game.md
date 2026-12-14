---
id: T-0514
title: Spectators never see decision offers; "Not now" remembers per game; battle offers not shown twice
status: open
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

A spectator or a seatless host watching a game sees the "you have offers" line and ability prompts meant for players,
because an empty seat id is treated as "show everything". A "Not now" click on a reaction prompt is remembered for the
whole browser session, so it also hides the same card in the next game. Battle offers can appear both in the battle
window and in the decision column. After this ticket a viewer without a seat sees no offers, a dismissal belongs to one
game, and every offer shows in exactly one place.

## Context

- `frontend/src/domains/offers/OffersModal.tsx:263` `decisionOffersForPlayer(offers, forPlayer, shownElsewhere)` - falsy
  `forPlayer` means "all"; same pattern at `frontend/src/domains/offers/AbilityPrompts.tsx:130` (T-0502 nits,
  `docs/tickets/QUEUE.md` T-0502 row). Consumers: `GameStatePanel.tsx` (T-0502), `DecisionColumn`, `AbilityPrompts`.
- "Not now": `frontend/src/domains/offers/HandReactionPrompts.tsx:90,110` `useDismissedReactionKeys` /
  `dismissReactionKey` - module-level store, not keyed by game (T-0423 nit); component dismissals in `AbilityPrompts`
  are local state (lost on remount).
- Spectator flag: central `useIsSpectator` (T-0475).
- `shownElsewhere` has no battle entry (T-0502 nit): offers rendered by `frontend/src/domains/battle/**` must be excluded
  from the column while the battle window is open.
- Tests query by role (`AGENTS.md`); T-0502 tests used text - convert the ones you touch.

## Steps

1. `frontend/src/domains/offers/OffersModal.tsx` - empty / missing seat returns no offers; callers that want "all"
   (God-Mode / dev pages) pass an explicit flag.
2. `frontend/src/domains/offers/AbilityPrompts.tsx` - same rule; component dismissals use the same per-game store as
   reactions.
3. `frontend/src/domains/offers/HandReactionPrompts.tsx` (+ the store file it imports) - dismissals keyed by game id
   (and cleared when the game changes).
4. `shownElsewhere` - add battle offers while the battle overlay is open.
5. Tests: `+frontend/src/domains/offers/decisionOffersForPlayer.test.ts`, extend `AbilityPrompts.test.ts`,
   `GameStatePanel.test.tsx` (spectator: no offers line, by role).

## Done when

- Spectator / seatless host: no offers line, no ability prompts (test).
- A dismissal in game A does not hide the prompt in game B (test).
- A battle offer is listed once (test).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/offers src/domains/game-shell/components
npx vitest --run src/domains/offers src/domains/game-shell/components
```

## Out of scope

- `AbilityPrompts.module.css`, `DecisionColumn.tsx` layout (T-0496); backend offers.
