---
id: T-0941
title: Your turn cannot be missed, and the status phase and exploration look like the rest of the game
status: open
owner: designer
scope: frontend
created: 2026-12-25
---

## Goal

When the turn comes to the player they notice it at once, also while they look at another part of the screen, and during the whole turn a glance is enough to know that it is theirs. The status phase and the exploration belong to the same game as the new game screen.

## Context

- User, 2026-12-25: "I would make it even more visible that it is your turn, also when you are looking at the game."
- **When.** The hook of T-0940 (from `waitStatus()`, `frontend/src/domains/network/waitReasons.ts:25`): my turn; the game waits for my answer in somebody else's turn (vote, hits, a decision). It is the only source: a signal that depends on the hand, on playability or on
  passes would show who holds a card.
- **What the player needs.** (a) The moment the turn arrives: strong, short, needs no click, covers neither the map nor an open decision. (b) A lasting sign during the whole turn that is seen from the corner of the eye and is gone when the turn is over.
  (c) A weaker form for "the game waits for you" in another player's turn. The three can be told apart.
- **Bounds.** `AGENTS.md`, Window layout: one notice at the top that never asks, no window over the top bar, layers only from `zIndexVariables.css`. `docs/plans/ui-refactor.md`: gold means "your next step", at most one gold plate per view (:253), one home per fact (:249).
  Player colours differ: the sign must work for every one, also beside a neighbour of a similar colour. Reduced motion: no movement, the same information.
- **Status phase and exploration.** `StatusPhasePanel/**`, `frontend/src/domains/exploration/**`. References for the look: the game screen (T-0867), the technology window (T-0878), the Decisions panel after T-0909, `frontend/src/ds/STYLE.md`.
  Behaviour that stays as it is: the stop at the revealed objective (T-0930), one Draw per planet and cards that stay open to read (T-0929), every step and button there is today.
- **The agenda is not part of this ticket**: "probably fine as it is: no redesign for now" (`docs/plans/ui-refactor.md:174`, decision 84).

## Steps

1. The turn signal in its three forms on the game screen. Try it with a battle, an invasion, an open decision, the hand folded and unfolded, and the player looking at another page of the game.
2. Status phase and exploration in the style of the finished screens.
3. Update the tests and e2e selectors that the new markup changes. `docs/UI_DECISIONS.md`: how a turn is shown, and the two screens.
4. One set of final shots.

## Done when

- The user sees in the running preview, without searching, when their turn begins and that it lasts. The user judges it before tests and reviews.
- The signal does not hide or move anything that can be clicked, and does not appear in bots' turns of a solo game.
- Two players in one reaction window, one with and one without a fitting card, see the same.
- Status phase and exploration: nothing that could be done or read before is missing; at 1920x1080 nothing is cut off; text not under 12 px.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell src/domains/exploration
npx vitest --run src/domains/game-shell src/domains/exploration
npm run build
npx playwright test e2e/window-slots.e2e.ts e2e/solo-game.e2e.ts
```

## Out of scope

- The agenda phase, sounds and the title of the tab (T-0940), rules and requests, phones.
