---
id: T-0930
title: The status phase stops at the revealed objective, and no hand icon in the question about passing
status: done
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

## Progress

- Start 2026-12-25 13:05 CET. Trace status log, panel lifetime and the shared flip before writing the regression tests.
- `status_phase.py:323-364` logs the reveal and actual counts, sometimes in separate states. `PannableMapView.tsx:298` keeps the panel mounted, below timed Decisions (`zIndexVariables.css:85`). Regression tests ready in `StatusPhasePanel.test.tsx:337` and `TurnControls.test.tsx:456`; next run them red.
- Red: no article or Continue. `TurnControls.test.tsx:104` discarded the whole dialog in its mock; render open children and check the icon failure separately.
- Pass red confirmed (SVG received). Local recap and acknowledgement in `StatusPhasePanel.tsx:76`, 1.65s override in `StatusPhasePanel.module.css:145`, three hand icons removed. Next: ticket tsc, lint, Vitest and a local scoring seed from `action.seed.db`.
- `saves/t0867/reading.seed.db` now ends scoring with the host. ESLint flagged an unbound method at `StatusPhasePanel.tsx:266`; changed the handler to an arrow. Next verify lint and preview.
- tsc and ESLint green. 412/413 Vitest green; only `minFontSize.test.ts` repository scan hit the 5s timeout under load. Retry only that case with a longer timeout. `/game`, `/dev/fx` and `/api/public/game/local/web-data` return HTTP 200 on the isolated pair. Next capture one still using Chromium directly, then restore the demo to Done scoring.
- End 2026-12-25 13:22 CET. Font scan passed in 3.15s. Saw Build Defenses after Done scoring; restored demo and verified `SCORE_OBJECTIVES`, five done, p1 scored. Next: user acceptance.
- Attempt 2 start 2026-12-25 13:37 CET. User approved the look. Stopped the detached 5323/8150 demo. `StatusPhasePanel.tsx:78-104` retains a snapshot during fresh scoring and uses per-reveal storage. Next: cover undo, next round, same-tab restarts, winner, notices, the paused deal and agenda Pass before changing the hook.
- `StatusPhasePanel.test.tsx:397` and `TurnControls.test.tsx:466` now exercise the requested transitions and agenda button. For the red run only, restored the agenda hand and disabled the winner guard to check those two assertions.
- Nine red cases confirmed. Restored the winner guard and removed the temporary hand. `StatusPhasePanel.tsx:76-111` clears the single session acknowledgement and snapshot at scoring; `:271-289` shows notices and pending deal. Verified neither preview port listens. Next: tsc, ESLint and both component folders with three Vitest workers.
- Attempt 2 end 2026-12-25 13:40 CET. All checks passed. Ready for re-review; T-0931 left untouched.

## Result

- `StatusPhasePanel.tsx`, its CSS and test: a local step 2 with the shared PAX face, actual table totals, and session acknowledgement on Continue. A spectator can finish reading after the table advances. The surrounding board and timed Decisions remain live. `ObjectiveDetailsCard.module.css` keeps the original opening default and reduced-motion rule.
- `TurnControls.tsx`, `TurnDialogs.tsx`, `TurnControls.test.tsx`: word-only Pass buttons including confirmation.
- Ticket tsc and ESLint passed. Vitest 412 passed plus one timeout passed on targeted retry with `--testTimeout=30000`. No Playwright, build or backend suite by request. Chromium still: `frontend/test-results/T-0930/reveal.png` (2560×1440).
- User check: http://127.0.0.1:5323/game → Done scoring → read → Continue. Local launcher and demo files stay untracked. No commit.

### Anti-vacuity

Before production changes, the StrictMode scoring transition lacked the article, the spectator lacked Continue, and the Yes, pass assertion received an SVG instead of null. All three passed with the changes.

### Attempt 2

- `StatusPhasePanel.tsx`: live scoring removes the snapshot and resets one session value, including Undo and same-tab local restarts. A new reveal replaces the old one; leaving status without a new status keeps the reader's card. Continue now shows a step 3 waiting line for a pending deal. Fleet and deferred-draw notices appear under the recap. `StatusPhasePanel.module.css` bounds the width of that column when notices are present.
- `StatusPhasePanel.test.tsx`, `TurnControls.test.tsx`: StrictMode transitions, storage, notices, winner with and without a reveal, pending deal and agenda Pass. The approved normal reveal and opening ceremony are unchanged.
- App tsc, ESLint on both component folders, Vitest `--maxWorkers=3` (144/144 in 14 files) and `git diff --check` passed. No build, Playwright or new stills. Stopped the demo and verified ports 5323 and 8150 were free.

### Anti-vacuity

Before the fix, Undo and next-round scoring retained the article, redo lacked Continue, the same tab held two keys instead of one, and neither the waiting notices nor the deal line appeared. Temporarily disabling the winner guard failed both victory cases with a reveal but not the empty log; restoring the agenda hand failed the SVG assertion. All nine red cases passed after the fixes.
