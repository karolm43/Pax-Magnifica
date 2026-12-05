---
id: T-0044
title: A tutorial that follows the game, points at the right things and never holds it up
status: done
owner: designer
scope: frontend
created: 2026-12-04
---

## Goal

The tutorial helps a new player with what is happening right now. When the game wants a decision from them, the things they can
click light up one after the other, with a short list that ticks itself off. The tour is offered only when nobody
waits for the player, steps aside the moment the game needs them, and comes back afterwards. The "First time"
panel is part of it: same look, next to the thing it talks about.

## Context

- **Needs T-0048** (logic, built by DeepSeek): needs, pause, offer timing, guides as data. This ticket keeps what is seen: callout, placement, rings, the
  looks of the live guide and of the paused bar, steps 7 and 8, and corrections of texts found while playing.

- User, 2026-12-04: the offer appears in the strategy phase before the player has picked a card, the tour hides the cards and
  everybody waits; offer it later. It should highlight much more: when a prompt asks for a decision, highlight the planet, the
  button and so on. Some callouts point at the wrong place. The ticks ("Try it") are a great idea, more of them. The "First time" panel
  was not improved, neither its look nor its behaviour. A player should also be able to move and click around; when
  it is not their turn, find something for them.
- `domains/tutorial/`: `TutorialTour` (offer after 1.5 s, `data-tour-board` hides the Strategy Card table), `tutorialStore`,
  `TutorialSpotlight` (one ring, one callout), `milestones.ts` + `MilestoneTips` ("First time": fixed at the top right, a 2.5 s pulse on
  "Show me", six moments), `coachHint.ts`, `useCoachContext`, `tourTasks.ts`, `targets.ts`.
- Decisions on the board already mark what is legal (legal planets and systems glow, `data-*` attributes and stores of the map
  pick); `useDecisionZone`, the decision centre, `SecondaryDecisionModal`, `TurnControls`, `StatusPhasePanel`.
- The tour never performs or fakes a game action. Texts are English, short, without numbers from cards, every sentence checked against the
  running game.

### Handoff of the first session (2026-12-04, reading and design only, no code written)

Findings, reported by the worker, paths under `frontend/src/`:

- Who owes something: `waitReasons` in web-data (`entities/data/types.ts:383`, built in `src/core/actor.py:256`); `waitStatus()` in
  `domains/network/waitReasons.ts` handles `blocking` and passed reactions. Outside network games every non-bot seat counts as the viewer.
- Open windows: `ASKS_VIEWER` in `domains/navigation/cleanView.ts:21`; ignore collapsed `DecisionFrame` rows (`data-collapsed`), they are optional.
- Tour: offer timer `TutorialTour.tsx:217`, return to place `:236`, `data-tour-board` `:249`. The last two depend only on
  `running` / `clearBoard`, so pausing needs its own flag.
- Legal places: `appStore.mapPick`, `moveRangeSources`, `moveDraft`, `movePlan`, `activateMode`; elements through
  `findSearchHits([searchKey(kind, id)], true)`.
- Local state that needs a data attribute: landing count (`InvasionStepPanel.tsx`), cart (`ProductionOverlay.tsx`). Simple landings also use `mapPick`:
  invasion ranks above "choice on the board".
- `--z-tutorial` (3400) lies below `--z-app-modal` (3500): a callout beside a modal needs more.
- `StrategyCardPicker` is in `shared/ui`: select its cards by CSS inside the `strategy-cards` target.
- `scripts/e2e_server.py` runs without bots; `create_app(bots=True)` exists for a walk with bots.

Design, accepted by the orchestrator:

- A pure `gameNeed()` returns a key and `turn` or `decision`. A new key pauses the tour, Resume allows that key only, no need resumes it. The offer
  shows only without a need or on an untouched own turn.
- Moments are data: `active(world)` and steps with `targets(world)`, `when`, `done(world)`. Ticks latch; a later tick also ticks earlier steps. Only a completed or
  closed guide is marked seen, under the old ids.
- "Show me" opens the guide of the current moment even if seen; `coachHint` keeps targets only where no moment applies.
- One callout that avoids targets, prompts, hand and buttons and folds to one line without room. Places on the board get thin corner brackets, no glow.
- Steps that need a turn park their chapter, offer a look-around chapter and return on the player's turn.

Order of work: walk the 47 steps for a baseline; `gameNeed`, pause and offer with tests; callout and placement; moments and the live guide
(`GameMapPage.tsx:367`); `coachHint`, the "What now?" entry and the Settings switch (there is none); play round one with pictures; QA.

### Found by the orchestrator in the logic of T-0048

- `guides/production.ts`: the payment step has the same condition for `when` and `done` (`productionCart > 0`), so it is ticked before anybody sees it. Check every guide for
  steps that tick together with the one before them (`strategy-pick`, `combat`, `invasion`, `board-choice` look alike) and give each step its own condition, or merge the steps.
- `guides/examples.ts` and the tests show how a guide is played through.

## Steps

1. **When it is offered.** Never while the player at the screen owes the game something, never over a window. First chance: the
   strategy phase after they have picked their Strategy Card, otherwise the action phase while it is not their turn, or their
   own turn before they acted. `Not now` keeps the offer away for this game; a small entry stays in the "What now?" section.
2. **It steps aside.** When the game starts to need the player (their pick, their turn, a window, a battle) during a chapter, the tour folds to
   a chip ("Tour paused: your decision", with Resume), removes `data-tour-board` and every ring, and
   gives the screen back to where it was. It resumes by itself at the same step when the player is free again, unless they closed it.
   The Strategy Card table is never hidden while the player at the screen still has to pick (with few players: also the second card). Once they owe
   nothing, steps about the board may hide it on their own screen only; it is back at once when they have to pick again.
3. **Live guide ("First time", replaces `MilestoneTips`).** One guide per moment, a list of 2-5 short steps. Each step has its own
   target(s) and its own "done" test on the real game state or screen, so it ticks itself off when the player does it; the current step's
   target is ringed for as long as the step lasts, not for 2.5 s. Several targets at once are allowed (every
   legal planet, every system ships can come from). The callout is the same component as the tour's, placed beside the target, never
   over the target, the prompt, the hand or the buttons of a window. It can be folded to one line and dragged nowhere: placement is our job.
   After the last tick it says so for a moment and leaves.
4. **Moments**: strategy pick; tactical action (token on a system -> take ships -> cargo -> Fly -> the following steps); strategic action
   (point at the card -> Play -> the primary -> End turn); secondary (read -> follow or not -> its choice); a choice on the board (a planet or a system has
   to be clicked: ring the prompt, then the legal places); space combat (roll -> assign -> next round); invasion (choose a planet -> land
   -> ground combat); production (units -> planets to pay with -> build); exploration; an action card that can be played now; passing. Keep the content in data files, one entry per moment, so
   that T-0046 can add status and agenda.
5. **Every decision, not only the first time.** "Show me" in "What now?" uses the same targets: the first press rings the thing to click now, not
   the whole map. `coachHint` gets finer targets from the same table; no second list of targets.
6. **Outside your turn.** The live guide for a moment that is over waits for the next time. Tour chapters whose tasks only look around (board, getting
   around, cards, tabs, story, table) run at any time; "Your pieces" and "Your turn" say "goes on when it is your turn" at the steps
   that need a turn, offer the next look-around chapter meanwhile, and come back on their own.
7. **Wrong pointers.** Walk all 47 steps and all moments in the strategy, action and status phase at 1366 x 768 and 1920 x 1080, with a script that
   takes a picture of every step. List every step whose ring or arrow is on the wrong thing, too large, hidden behind a window or off screen, and
   fix it (finer targets instead of whole panels). The list goes into the report.
8. **Looks.** One callout design for tour and live guide from `ds/`: title, one or two sentences, ticks, at most two buttons, a pointer towards the
   target. Quiet: no second glow on top of the glow the board already gives legal places.
9. Memory: what was seen stays per browser as now, old keys are read; "Restart tour" resets the live guides too. "Skip all" still turns everything
   off, and Settings gets a switch to turn it on again if there is none.
10. Tests: offer timing (strategy before / after the pick, window open, other player's turn), pause and resume, ticks per moment, several
    rings, placement never covers the target, memory.

## Done when

- A new player can play the first round of a solo game guided by the live guide only; the report has a picture of every step.
- In a network game nobody ever waits because of the tutorial: a test proves that each state in which the player owes something pauses it.
- Esc, arrow keys, reduced motion and screen readers work as before.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/tutorial src/pages
npx vitest --run src/domains/tutorial src/pages src/domains/game-shell
npm run build
```

## Out of scope

- The status and agenda phase (T-0046), the training game (T-0047), the agenda window (T-0045), translations, phones, `docs/`.

## State on 2026-12-04, 14:45 (designer stopped for the usage limit)

- Built in `frontend/src/domains/tutorial/`: new `Callout`, `placement` (+ test); rewritten `TutorialSpotlight`, `MilestoneTips`, all `guides/*` step conditions (no step ticks with the one
  before it); extended `TutorialTour`, `tutorialStore`, `targets` (exact buttons), `tourSteps`, `coachHint`, `domSignals`, `gameNeed`. Other domains got attributes only.
- Behaviour: the offer withdraws when the game needs the player; the live guide helps while the tour is paused; turn steps park ("Meanwhile: ...") and come back; "Show me" reopens the guide.
- Look: one quiet card joined to its target by a fine line; thin ring for regions, corners for board places and card groups; folds to one line without room.
- Wrong pointers fixed: flight plan, Back to map, four hand steps, deals, fold tabs, Next phase, End turn, "X's turn", tab pages. Battles and explorations of others open no guide.
- QA reported by the designer: `tsc`, eslint (`tutorial`, `pages`) clean, vitest 634 passed. Skipped: `npm run build`, reduced motion, screen reader, network game.
- Left: (1) live check of `back-to-map` (`targets.ts:93`), the Chronicle task (paused the tour on the own turn; fix `tried` in `TutorialTour.tsx` untested live) and the hand-card task (click timed out);
  (2) with a system window open the tour callout lies behind it (z-index in `TutorialSpotlight.module.css`, picture `07-dossier.png`); (3) play from the first tactical action through every
  other guide, a picture of every step; (4) the 47-step walk again at both sizes, also in the strategy and status phases.
- Decided by the orchestrator: the Pass guide appears only once the tactic pool is empty, so that it does not push a new player to pass early.
- Scripts and pictures: `frontend/test-results/T-0044/` (`scripts/walk.js`, `act.mjs`, `walk1.txt`, `server_bots.py`). A `playwright test` run wipes them.

### Play-through by a builder, 16:10

- Nine guides seen live. Fixed: callout above an open window, `back-to-map`, Chronicle and hand-card tasks, guides that ended one render early, the payment step of production, texts.
  vitest tutorial + game-shell + pages 470 passed, `tsc`, eslint, `npm run build` OK. Pictures in `frontend/test-results/T-0044/steps/`.
- Looked at by the orchestrator: `tactical-activation-02.png` is good. `tour-strategy-1366-board-02.png` has a "Try it" without any mark on the board.
- In work, same builder (`ses_dbec41ea9ffeT1JkEn7dxWXTFe`): a ring for every "Try it", the pause while the speaker must press the button, buttons on the folded line, seat buttons in the avoid list,
  last step of combat, passing with its dialog, exploration step 1, the guides never seen live (action card, board choice, ground combat).

## Progress (last round, 2026-12-04 16:30)

- Done: rings for task/visible steps (own system), strategy (a)/(b) counted, folded Next/Back, seat buttons kept clear, combat wait, passing confirm + empty-pool rule, exploration draw, action-card and board-choice reached live; ground combat covered by a store-state test.
- QA green: tsc, eslint, vitest 483, build.

## Result

Written 2026-12-04, 17:00; faults found in the review were fixed in T-0053.

Changed: 	utorial/targets.ts (own-system, pass-confirm), 	utorial/tourSteps.ts (home-system and main-tabs targets), map/components/MapTile.tsx (the own-system mark on the tile with the viewer's home planet), 	utorial/Callout.tsx + .module.css (oldedActions), 	utorial/TutorialTour.tsx (folded Next/Back, auto-resume on the player's turn, auto-unpark), 	utorial/TutorialSpotlight.tsx (seat buttons in KEEP), 	utorial/domSignals.ts (another player's bare decision frame is not a need; watches pass-confirm), 	utorial/guides/spaceCombat.ts (last step waits for the roll), 	utorial/guides/exploration.ts (draw step hidden once the card is drawn), 	utorial/guides/passing.ts (empty pool, confirm target, priority above the generic turn), 	utorial/guides/engine.ts (a more urgent moment takes the card over), game-shell/.../TurnControls.tsx and GameStatePanel.tsx (pass-confirm). Tests: TutorialTour, MilestoneTips, domSignals, gameNeed, guides, 	ourSteps.

1. **Rings.** Every "Try it" step starts with a concrete target (test). "Systems and planets" and "Stories on the cards" ring the viewer's home system through own-system (thin corners), "Clean view" rings the main tabs, "Move your ships"/"Take cargo"/"The flight plan" fall back to the home system. The three steps left without a ring in the walk are about nothing concrete now (see 2). Pictures: inal-rings-systems.png, inal-turn-no-seat-cover.png.
2. **Strategy counts.** (a) others still picking: 41 steps shown, **3 without a ring** - board:0 "The galaxy" (the whole board), board:4 "Choosing on the board" (no legal places yet), table:0 "Hands over the board" (no other hands in solo). (b) all picked, the viewer is the speaker: the tour is **paused** (0 rings, paused bar, no data-tour-board), and it resumes by itself in the action phase after Next phase; a non-speaker is on the same path as (a), with the table hidden on their screen. Live: inal-strategy-speaker-paused.png, inal-strategy-speaker-resumed.png; tests in gameNeed and TutorialTour.
3. **Folded line.** The tour's folded line has its own small Back and Next (existing Button), live inal-folded-line.png; test "a folded tour line keeps its own small Back and Next".
4. **Seat buttons.** They are in the callout's hard KEEP list (the soft void still covered them in the walk); inal-turn-no-seat-cover.png shows no seat button under the callout.
5. **Combat.** The last step now waits (when: screen includes battle-roll); it appears for the roll and completes when the battle ends; test in guides.
6. **Passing.** Appears only with an empty tactic pool. While the confirmation dialog is open it points at its "Yes, pass" (pass-confirm, watched on screen); pictures inal-passing-01.png (pool 0, Pass ringed), inal-passing-02.png (the dialog, confirm ringed), inal-passing-03.png (End turn). The earlier "seen after Pass" with 6 tokens was the old rule and is gone.
7. **Exploration.** The draw step has when: !choice: a card drawn as the planet is taken starts the guide at the choice, without a ticked-out draw step; test in guides.
8. **Never seen live.** Reached live: action-card (inal-action-card-01.png card ringed, inal-action-card-02.png End turn) and board-choice (inal-board-choice-01.png marked system, inal-board-choice-02.png the confirm). Ground combat was **not** reachable live: the invasion overlay is full-screen and the map pick planet was not rendered (the guide callout was covered); covered by a MilestoneTips test with a realistic GROUND_COMBAT world. The production guide also now takes over from the tactical one inside the action; live inal-production-01/02/03.png (after Produce it stays on "Build more, or finish the action").
9. **Pictures.** All above under rontend/test-results/T-0044/ (prefix inal-); the walk pictures from the previous round stay.

QA: 
px tsc --noEmit -p tsconfig.app.json clean; 
px eslint src/domains/tutorial src/pages clean; 
px vitest --run src/domains/tutorial src/domains/game-shell src/pages 69 files / 483 tests passed; 
pm run build OK (only chunk-size warnings).

Skipped: a clean second non-speaker walk (clicks repeated while a callout was covered); the ground-combat picture (see 8). Open: the full-screen invasion overlay hides the map the invasion step asks to click - outside the tutorial.
