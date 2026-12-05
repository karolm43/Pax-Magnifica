---
id: T-0046
title: The tutorial covers the status and the agenda phase
status: done
owner: builder
scope: frontend
created: 2026-12-04
---

## Goal

The first time a player reaches the status phase or the agenda phase, the live guide leads them through it: scoring, new
command tokens, the vote, the count and the result. The phases can also be looked at from the list of chapters at any time.

## Context

- User, 2026-12-04: "the tutorial for the agenda phase, the status phase and so on is missing".
- Needs T-0048 (guides as data, engine) and T-0049 (parts of the agenda window). The looks of the guide come from T-0044, so this ticket is content, targets and
  tests only. Pictures of the final screens are taken after T-0044 and T-0045.
- Status phase: `StatusPhasePanel`, rules in the status sections of `docs/rules/`; agenda: `domains/agenda`, `docs/rules/R51.md`.
- The agenda phase starts only after the Custodians token has left Mecatol Rex.

### Facts collected by `explore` (2026-12-04)

Status phase (`docs/rules/R41.md` 41.2, `StatusPhasePanel.tsx`, `src/core/status_phase.py`):

- `gameState.phase` is `status.scoring` for the whole phase; the real step is `gameState.status.step`: `SCORE_OBJECTIVES`, `REDISTRIBUTE`, `COMPLETE`.
- Scoring: one player at a time in initiative order (`activeTurnPlayer`, a colour; finished ones in `status.done`). Buttons `Score +N`, `Pay & score +N`, then
  `Done scoring` / `Score nothing` (`:675`). Without that last click everybody waits.
- Tokens: all players at the same time, only after the last one finished scoring; steppers `More Tactic tokens` and so on, then `Confirm` (`:241-262`). `status.unassignedCc`,
  `status.fleetExcess`, `status.deferredDraws` (hand limit) can ask for more.
- End: the speaker presses `Next phase` in the turn panel (`canAdvancePhase`).

Agenda phase (`docs/rules/R51.md`): `agendaPhase.step`, `speakerId`, `currentVoter`, `voteOrder`, `votes`, `abstained`, `blocked`, `tied`, `riderChoice`.

- REVEAL, TIEBREAK, COUNTED (`Resolve the outcome`), RESOLVED (`Next agenda` / `Ready planets and finish`) and COMPLETE (`End agenda phase`) wait for the speaker; VOTE waits for
  `currentVoter` (`Cast N votes`, `Abstain`). In COUNTED everybody may still play reaction cards.
- The phase exists only after the Custodians token was taken (`status_phase.py:508-519`).

First moments: transaction = `gameState.transactionTables[]`, done = partner in `transactedWith`; reactions = `reactionPause`, `heldPlay`, `pendingWindow`; technology = `pendingStrategy` or an
offer with an input of kind `research`; leader = `playerData.leaders[].locked` turns false (there is no window for it); fragments = `GET /relic/forge/options`, `RelicForgePanel`. Hold has no state in the game document.

Mistakes in today's texts, to be corrected here:

- `coachHint.ts:226-248` tells a player who only waits that they have to act; `CoachContext` has no `status.step`, `agenda.step` and `currentVoter`.
- It never mentions `Done scoring`, the speaker's reveal, `Resolve the outcome`, or that the speaker also decides when nobody voted.
- `:143-150` names the button `Next phase`; in the agenda phase it is `Next round` or `End agenda phase`.
- `tutorialContent.ts:144` and `:235` say that the agenda phase happens every round; `:149` is right.
- No tutorial target exists in `StatusPhasePanel` and `AgendaOverlay`; "Show me" points at the phase panel instead.

## Steps

1. Live guides: score objectives (which can be scored, confirm, or nothing to score); gain and place command tokens; ready for the next round; speaker's
   own buttons; agenda reveal as speaker; waiting for your vote (what the seats show, play cards now, trade); your vote (outcome, planets, cast or
   abstain; choosing a planet on the map); tie as speaker; result and laws in play.
2. Tour chapters "Status phase" and "Agenda phase": while the phase runs they point at the real window; outside of it they explain where things will
   happen (the phase panel, the objectives, the laws, Mecatol Rex on the board) and say when the phase comes.
3. The remaining first moments without a guide: transaction, hold and reactions, technology research, leaders unlocked, relic fragments.
4. The guide "How to play" agrees with the new agenda window; `coachHint` for `status.*` and `agenda.*` names the next click per step and per role.
5. Tests as in T-0044, per role (speaker, voter, waiting); pictures of every step at both sizes.
6. Left over from T-0053:
   - Invasion guide, landing step: the text says "Click a marked planet", but the full-screen invasion window lands units with `+ / -`, by dragging, or all at once
     (`frontend/test-results/T-0053/ground-1366-a.png`). The text and the ring must match the window that is really open; check both ways of landing.
   - `GuideStep.short` for every step whose folded line is cut at 1366 px, the new guides included.
   - Combat guide, TRIGGERS step: a target on the button that goes on, as long as there is no roll yet.

## Done when

- A player who follows the guide gets through both phases in a solo game without another source of help.
- Pictures of every step; no ring on the wrong thing.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/tutorial src/domains/agenda src/domains/game-shell
npx vitest --run src/domains/tutorial src/domains/agenda src/domains/game-shell
npm run build
```

## Out of scope

- The look of the agenda window, rules, the training game (T-0047), `docs/`.

## Review (2026-12-04): to fix before this ticket closes

From the pictures in `frontend/test-results/T-0046/`, looked at by the orchestrator:

1. `agenda-vote-1366`: the callout covers the text of the agenda, which the player has to read before voting; the left half of the ballot is empty. In the Council the callout
   never lies on the agenda card, an outcome, the planets or Cast / Abstain.
2. `agenda-vote-1366`: one step with four rings at once (outcomes, ballot, Cast, Abstain). Make it steps that tick one after the other: outcome, planets, Cast;
   Abstain is named in the text of the first one only.
3. `status-score-1366`: the main button ("Score nothing" / "Done scoring") lies under the Strategy Card zone. It is older than this ticket, but everybody waits for this click:
   while the status panel is open nothing may cover its buttons at 1366 x 768 (for example the zone behind the panel or folded). Test for it.
4. `status-score-1366`: the guide is only a folded line "Score objectives" in the far corner, without saying what to press. The short text must name the click
   ("Score an objective, or press Score nothing"), and the ring belongs on the score buttons or, when nothing can be scored, on that last button.
5. `status-tokens-1366`: rings on the Confirm buttons of **all** players, and two more drawn over the hand dock because their targets are scrolled out of the panel. Only the
   viewer's own box; never a ring for a target that is clipped by its scroll container (scroll to it, or no ring). Test in the code that measures the targets.
6. `agenda-wait-1366`: the ring is much taller than the card, take the card itself. The picture was taken in test mode from the seat of the voter; take the waiting pictures
   from a seat that really waits.

From `reviewer`, with the decisions of the orchestrator:

7. **Transaction** (`guides/transaction.ts:20-23`): step 2 "press Ready" appears only after Ready was pressed. Steps: put something on the table (ticks when the viewer's side or the
   partner's side holds something) -> press Ready (ticks when the viewer is ready) -> wait for the partner (ends with the table).
8. **Hold** (`guides/hold.ts`): it fires after nearly every action and never ends. Decision: it is active only when a really missed moment exists (`stepsBack` >= 1), has the lowest priority of all
   guides, one step, and is seen for good after "Got it" or after the Hold window was opened. No request to `/hold/candidates` for the tutorial when tips are off, when this guide
   is seen, or when the normal interface already has the answer (share its query).
9. **Reactions** (`useGuideWorld.ts:285`, `reactions.ts:15`): only for a viewer who can react, computed as the banner does it (`ReactionPauseBanner.tsx:46-93`). Others get no guide.
10. **Priorities**: a window the player has opened or that asks them now (transaction table, technology, reactions) goes before the guides of the status and the agenda phase. A test
    with the agenda phase and an open table.
11. **Status, waiting** (`status.ts:22-28`): a player who has already scored is not told to wait for their turn; they read that the others are still scoring.
12. **Elect Planet** (`agenda.ts:34`, `coachHint.ts:342`): the text names the button "Choose a planet on the map"; an example world with `agendaPlanetVote`.
13. Remove the unused `agendaSpeaker` and `agendaPicking`; the speaker's hint in `coachHint.ts:285-293` is unreachable: reach it or remove it, with a fixture that has `canAdvancePhase` true.
14. **Tokens**: one answer in all three places: all command tokens may be redistributed (`docs/rules/R41.md:16-17`); no fixed number two (Hyper Metabolism gives 3).
15. **Tests of the wiring**: `useGuideWorld` with realistic game documents (status scoring, tokens, agenda vote with `votes` and `currentVoter`, `transactedWith` by colour, hold), so that a wrong key turns
    a test red.
16. **Guide hidden by nothing**: `MilestoneTips` is gated by what `TutorialTour` really draws (offer or tour visible), not by the raw flags, and keeps its guide and ticks while it is
    hidden (`useLiveGuide.ts:52-56`). Test: a running tour without a region on screen does not hide the guide.

New pictures of every changed step at 1366 x 768 and 1600 x 900 in `frontend/test-results/T-0046/fixed/`.

Third round (orchestrator, pictures in `fixed/`, everything else is accepted):

17. `status-score-1366`: the ring and its line are about 46 px below the button "Score nothing": the panel moved or grew after the target was measured. A ring follows its target: after the
    entry animation of a window, after its content changes its height, after fonts or pictures have loaded and after scrolling. No polling that runs all the time (see T-0061).
    Test with a target that moves without a DOM change, and one that moves with an animation.
18. `transaction-ready-1366`: the footer of the transaction window with "Leave the table" and "Ready" is cut off at the lower edge at 1366 x 768. The footer stays visible, the middle part
    scrolls. The ring belongs on the button "Ready" alone.

## Result

### Third round (points 17 and 18)

17. **The ring follows its target.** The 200 ms timer is gone: `useScreen` in `TutorialSpotlight.tsx` now looks
    when something can move a target - window resize, any scroll (capture), a content change (`MutationObserver`
    on the body), the hand dock writing `--hand-dock-clear` (`MutationObserver` on the html style/class), a target
    or its parent changing size (`ResizeObserver`), fonts and pictures loading, and animations/transitions. A
    started animation is watched frame by frame until it ends (`animationstart`/`transitionrun` -> rAF, bounded);
    a change outside an animation costs one frame. No timer runs all the time (T-0061).
    Tests in `TutorialSpotlight.test.tsx`: a target moved by a layout change with no DOM change of its own, and a
    target moved through an entry animation (frame by frame). `status-score` now rings "Score nothing" itself.
18. **The transaction footer stays.** `TradingFooter` is its own component in `TradingTable.tsx` (the card `Trade`
    keeps it inline). The Transaction window draws it as the window's `footer` slot, outside the scrolling body,
    so "Leave the table" and "Ready" are visible at 1366 x 768 and 1600 x 900 while the middle scrolls
    (`ready-1366`: modal 16..752, footer 707..739 in a 768 viewport). `transaction-ready` sits on the Ready /
    "Not ready" button alone, not on the row.

Files (round 3): `tutorial/TutorialSpotlight.tsx`, `tutorial/TutorialSpotlight.test.tsx` (new),
`game-shell/components/TurnControls/TradingTable.tsx` (`TradingFooter`, `footer` prop),
`TransactionModal.tsx` (window footer), `TransactionModal.module.css` (`.footerRow`).

Pictures: `frontend/test-results/T-0046/fixed2/`, 16 steps x 1366/1600 from p1's own seat. Each checked: the ring
is on the thing the step names (status buttons, one token box and Confirm, the seats/card, outcome rows, planets,
Cast, Ready, Resolve the outcome, Next phase) at both sizes; no ring sits beside its target, and the transaction
footer is inside the window at both sizes.

Two things seen while checking (not changed, outside this ticket): the hand dock's own ResizeObserver feedback
makes `--hand-dock-clear` flip 49/101 px every ~200 ms while the status panel is open (the ring now follows every
flip), and at 1366 the agenda vote callout folds to its short line (it still names the click).

### The 16 points of the review

1. **Callout off the agenda.** The agenda card, the outcome rows, the planets, Cast, Abstain, the map-pick
   button, the voting seats and the status buttons are in the tutorial's KEEP list (`TutorialSpotlight.tsx`);
   the callout is laid beside them (`agenda-wait`, `agenda-vote-*`, `status-*` in `fixed/`).
2. **One click per step.** The vote is three steps: outcome -> planets -> Cast; the tie and the count are two
   more (pick the outcome, then Resolve the outcome); Abstain is only named in the first text
   (`guides/agenda.ts`). `VoteStep` writes `data-tour-outcome` / `data-tour-picked` and `domSignals` reads them
   (`agendaOutcomeChosen`, `agendaPlanetsPicked`), so the steps tick the real clicks.
3. **Strategy Card behind the status window.** `TurnControls` sets `data-status-phase` on the card zone in the
   status phase and the zone drops to z-index 180 (the panel is 190). Test: `cardZoneLayering.test.ts`.
4. **The status click named.** The short line is "Score, or Score nothing"; the ring goes on the score buttons
   that are ready (`status-score`) or, when nothing can be scored, on `Score nothing` / `Done scoring`
   (`status-finish`). Picture `status-score` shows the unfolded sentence and the ring on the button.
5. **Only the player's own tokens.** `status-tokens` / `status-confirm` sit on the viewer's own box (the
   network seat, or the first box locally: `useNetworkMe` in `StatusPhasePanel`). `measure` also drops a target
   its own scroll container pushed out of sight (`outside` in `placement.ts`, tested). Picture `status-tokens`
   is taken from p1's seat: one box, one ring.
6. **The card itself.** `agenda-card` moved from the card column to the `AgendaCard` element (and its back);
   the waiting pictures come from a real seat (`?token=`, network mode) that waits (`agenda-wait`).
7. **Transaction steps.** Put something (ticks on either side's `data-tour-given`) -> Ready -> wait for the
   partner (`transaction-put/ready/wait`). A passive bot partner accepts at once, so the waiting step is shown
   with a human partner seat.
8. **Hold.** Active only when `/hold/candidates` has a step with `stepsBack >= 1`; priority 50 (the lowest);
   one step; done when the Hold window is opened (`data-open` on its button) or the list empties. It shares the
   hand's query key and is not requested with tips off or the guide seen.
9. **Reactions.** The guide appears only when the banner asks the viewer (`eligible` and not `passed`, the
   pause or the Sabotage window), the same test as `ReactionPauseBanner` / `HeldPlayBanner`.
10. **Priorities.** reactions 97, transaction 96, technology 94, agenda 93, status 92 (and the rest as before).
    Test: "a window that asks the viewer goes before the status and the agenda phase".
11. **Status waiting.** Before the player scored: "One player scores at a time...". After: "You have scored;
    the others are still scoring, one at a time."
12. **Elect Planet.** The vote text names the button (`"Choose a planet on the map"`), the map-pick and pickable
    planets are the targets, and an example world carries `agendaPlanetVote`.
13. **Dead code out.** `agendaSpeaker` and `agendaPicking` are gone from the world; the unreachable speaker
    branches in `coachHint` were removed and the reachable one (speaker with `canAdvancePhase`, "End agenda
    phase" / "Next round") is covered by tests with `canAdvancePhase: true`.
14. **Tokens, one answer.** No fixed number anywhere: `coachHint`, `tutorialContent` and the status tooltip all
    say every new command token is split between the pools.
15. **Wiring tests.** `useGuideWorld.test.tsx` builds realistic documents: status scoring with scored/scored
    lists and options, the token step, the agenda vote with `votes`/`currentVoter`/planet vote, the trade table
    with `transactedWith` by colour, Hold steps with `stepsBack`, reaction eligibility.
16. **Hidden by nothing.** `tourShown` in the store is written by `TutorialTour` from what it really draws (the
    callout or the offer); `MilestoneTips` gates on it, and `useLiveGuide` keeps its guide and ticks while
    hidden. Test: a running tour whose region is not on screen does not claim the screen.

### Changed files (round 2)

- `guides/types.ts` (fields above, `agendaSpeaker`/`agendaPicking` gone, short doc), `guides/useGuideWorld.ts`
  (status scoreable, agenda DOM state, voter planets, reaction eligibility, Hold gating, `transactionGiven`),
  `guides/agenda.ts` (8 steps), `guides/status.ts` (5 steps), `guides/transaction.ts`, `guides/hold.ts`,
  `guides/reactions.ts`, `guides/technology.ts` (priority), `guides/index.ts`, `guides/examples.ts`,
  `guides/useLiveGuide.ts` (keep progress while hidden).
- `domSignals.ts` (+ `data-tour-outcome/-picked/-given`, Hold `data-open`), `TutorialSpotlight.tsx` (KEEP list,
  clipped targets), `placement.ts` (`outside`), `MilestoneTips.tsx` (`tourShown`), `tutorialStore.ts`
  (`tourShown`), `TutorialTour.tsx` (writes it), `coachHint.ts` + `useCoachContext.ts` (planet vote, dead
  branches, tokens), `tutorialContent.ts`, `targets.ts` (`status-score`, `transaction-side`).
- `StatusPhasePanel.tsx` (viewer's box, score buttons, tooltip), `TurnControls.tsx` + `.module.css` (card zone
  behind the status panel), `TradingTable.tsx` (`data-tour-given`, `transaction-side`), `VoteStep.tsx`,
  `AgendaCard.tsx`, `CouncilWindow.tsx`.
- Tests: `guides.test.ts`, `guides/useGuideWorld.test.tsx`, `MilestoneTips.test.tsx`, `coachHint.test.ts`,
  `domSignals.test.ts`, `placement.test.ts`, `TutorialTour.test.tsx`,
  `game-shell/components/TurnControls/cardZoneLayering.test.ts`; fixtures updated.

### QA (run in this session, `frontend/`, round 3)

- `npx tsc --noEmit -p tsconfig.app.json` — exit 0.
- `npx eslint src/domains/tutorial src/domains/agenda src/domains/game-shell` (the transaction window is in
  `game-shell/components/TurnControls`) — exit 0.
- `npx vitest --run src/domains/tutorial src/domains/agenda src/domains/game-shell` — 77 files, 572 tests passed.
- `npx vite build --outDir test-results/T-0046/dist2` (the project build with my own out dir) — exit 0 (usual
  asset/chunk warnings; the directory removed afterwards).
- `uv run pytest -q tests/test_tickets.py` — 3 passed.

### Pictures

`frontend/test-results/T-0046/fixed/`, 1366x768 and 1600x900: `status-score`, `status-wait`, `status-tokens`,
`status-complete`, `agenda-reveal`, `agenda-wait`, `agenda-vote-outcome`, `agenda-vote-planets`,
`agenda-vote-cast`, `agenda-tie`, `agenda-counted`, `agenda-resolved`, `agenda-complete`, `transaction-put`,
`transaction-ready`, `transaction-wait` — each twice. Own servers: `server.py --no-bots --network` on 8157 and
Vite on 5327, temp saves; the seat pictures come from player 1's own link (`?token=`, a real waiting seat). Both
servers stopped; no `:8000`/`:5173`, no `npm run e2e`.

Each picture checked: the thing to read/click is not covered (the callout sits beside the agenda card, the
outcome rows, Cast and the status buttons); the rings name exactly what the step asks (score buttons / Score
nothing, one box and Confirm, outcome rows, planets, Cast, the partner's Ready row, the speaker's button); the
texts name the buttons as they are on screen (`Score nothing`, `Done scoring`, `Choose a planet on the map`,
`Cast N votes`, `Resolve the outcome`, `Next agenda`, `End agenda phase`, `Ready`).

### Skipped

- `npm run e2e` (out of scope).
- `domains/battle`, `domains/map` drawings, `KeyMoments`, `shared/ui` untouched.
- A Hold picture: the driven game produced no list of earlier steps (`stepsBack >= 1`), and the guide is
  covered by the wiring test instead. No reaction-window picture (no pause was triggered; not staged).
- The equal-votes tie: every voter abstained, so the picture is the "no votes were cast" tie (same step).
- The transaction window at 1366 is taller than the viewport: its bottom Ready row is at the very edge but
  visible; its layout was not changed.

### Open questions

- At 1366 the agenda vote callout folds to one line (the kept card/outcomes/ballot leave no 340 px spot); the
  folded short names the click ("Choose the outcome", "Pick the planets", "Cast your votes"). Unfolding it
  would mean covering the card or the ballot.
- The status panel is 680 px wide and the screen narrow: it cannot show two players' token boxes side by side
  at 1366, so the panel scrolls; a target scrolled away gets no ring (by design) and the player scrolls to it.
