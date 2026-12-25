---
id: T-0930
title: The status phase stops at the revealed objective, and no hand icon in the question about passing
status: open
owner: designer
scope: frontend
created: 2026-12-25
---

## Goal

When scoring ends, every player sees step 2 of the status phase: the new public objective turns over in the panel and stays until they go on. The question "Pass this round?" and the other Pass buttons have no hand icon.

## Context

- The user (2026-12-25): "w status phase chciałbym widzieć krok reveal nie za szybko, bo to ważny krok i ładnie zrobiony, a jest jeszcze emotka jak pasujesz, w tym pytaniu czy spasować".
- Why it is too quick: `src/core/status_phase.py` `_after_scoring` runs steps 2 to 5 in one commit, so the panel jumps from "1. Score" to "5. Tokens". The revealed card (`ObjectiveReveal`, the turning card) is only in the hover hint of step 2 (`StatusPhasePanel.tsx`, `StepTip`, entry `revealed` in `status.log`).
- `ObjectiveReveal` is in `frontend/src/domains/cards/components/ObjectiveDetailsCard/ObjectiveDetailsCard.tsx`; the opening of the game (`GameSetupOverlay.tsx:472-510`) uses it as a ceremony.
- Hand icon: `IconHandStop` in `frontend/src/domains/game-shell/components/TurnControls/TurnDialogs.tsx:77` ("Yes, pass") and `TurnControls.tsx:285`, `:386` (Pass). The rule is T-0876: no icons standing in for words.

## Steps

1. `frontend/src/domains/game-shell/components/StatusPhasePanel/**`: when `status.log` gets a new `revealed` entry, the panel shows step 2 ("2. Reveal public objective", the step marked as current): the card turns over at a calm pace and lies there large enough to read, with what the engine did after it in one short line each (action cards drawn, command tokens returned).
   It stays until the player presses "Continue"; it never goes on by itself.
2. Only this computer waits. Nothing is sent, the other players and bots go on, and the steps behind it are already done in the engine. The token step opens after "Continue".
3. Once per reveal: a reload, a second mount or a new state does not show it again after "Continue"; after a reload before "Continue" it may come back. A spectator and a player who has nothing to place see it too. A game that ends in this phase shows its end as today.
4. Reduced motion: the card is open at once. The PAX text of an objective as in `StepTip`.
5. The hand icon goes from the three places; the words stay.
6. Tests: the stop after scoring, Continue, no second time, reload, no reveal (no objectives left, last round), StrictMode, the Pass question without an icon.

## Done when

- After "Done scoring" the player sees the new objective turn over and can read it for as long as they want; the tokens come after "Continue".
- No request is sent by it and no other player waits because of it.
- The user accepts it in the running game. `## Result` has `### Anti-vacuity`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/StatusPhasePanel src/domains/game-shell/components/TurnControls
npx vitest --run src/domains/game-shell/components/StatusPhasePanel src/domains/game-shell/components/TurnControls src/domains/cards src/domains/tutorial src/styles
```

## Out of scope

- `src/`: the order and the commits of the status phase.
- The look of the scoring and token steps; hand icons of other decisions (Abstain, Don't fire, the transaction window).
