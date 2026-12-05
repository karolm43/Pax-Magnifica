---
id: T-0053
title: The live guide never gets stuck and never covers a decision
status: done
owner: builder
scope: frontend
created: 2026-12-04
---

## Goal

A guide whose moment is over leaves and lets the next one in, a tick means that the player really did the step, and the tour
always steps aside when the game asks the player for something.

## Context

- Found by `reviewer` in T-0048 (logic) and T-0044 (looks); both stay in `review` until this ticket is done. T-0046 and T-0047 build on the
  same engine, so this comes first.
- Everything is in `frontend/src/domains/tutorial/`. The files are uncommitted, many are untracked: never restore or check out anything.
- Checked and **not** a fault: "You can pass once your Strategy Card is played" (`docs/rules/R31.md:28`,
  `docs/rules_tirules/R_action_phase.md:16`). In a game of three or four players both cards must be played (`R_action_phase.md:17`): make
  sure that the text does not say otherwise.

## Steps

1. `guides/engine.ts:101-116`: when no step is left to show, the guide is not finished **and** `current.active(world)` is false, the guide is cleared without being
   seen, and a waiting guide can start. While it is still active, the present behaviour stays (a `when` may be false for one render).
   Test: production step, nothing added, End turn -> `production` is gone, not seen, and `tactical-activation` or another lower guide starts.
   Add a test over **all** guides: after the moment ends (an idle world), no guide stays `current`, from any of its tick positions.
2. `TutorialTour.tsx:320-326`: a "Try it" step is only exempt from the window its own task opens. Any other decision window, also one known from the
   screen only (`domSignals`), pauses the tour. Test: step `cards/play` and `around/search`, an unrelated secondary question opens -> paused, no ring, no
   `data-tour-board`; the window of the task itself still does not pause it.
3. `guides/useGuideWorld.ts:92-104`: emptying the cart by hand is not "built". Judge it on the game document (what production really changed), not on the
   cart. Test for both: last unit removed -> no tick; produced -> tick.
4. `guides/tacticalAction.ts:32-40`: the cargo step points at the cargo strip or the ship whose cargo is chosen; the move step has a target when no source is in reach
   (the active system, or the button that goes on). Test: no step of any guide returns an empty list of targets in a realistic world, except
   those named in the test with a reason.
5. `domSignals.ts:104-134`: one shared observer for all users of the hook, as its docstring promises; disconnected when the last one leaves. Test with two users.
6. `tutorialStore.ts:179-185`: "Restart tour" also forgets the games in which the tour was already offered. Test.
7. Ground combat, live: own servers, a solo game in which an invasion reaches ground combat; a picture of the guide in that step at 1366 x 768 and 1600 x 900 in
   `frontend/test-results/T-0053/`. If the guide points at nothing there, correct the target. If it cannot be reached, say why.
8. At 1366 x 768 the folded line in the production window is cut ("The planets that pay are chosen for you; c..."): give short steps a short text for the folded line, or
   let it have two lines. See `frontend/test-results/T-0044/final-production-02.png`.

## Done when

- The tests of steps 1 to 6 exist and are green; without the change they are red.
- The pictures of steps 7 and 8 exist.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/tutorial
npx vitest --run src/domains/tutorial src/domains/game-shell
npm run build
```

## Out of scope

- New guides and chapters (T-0046), the training game (T-0047), the look of the callout beyond step 8, `domains/battle`, `domains/agenda`, backend code.
- `npm run e2e` (it wipes `frontend/test-results`), the servers on :8000 and :5173, `saves/`.

## Result

### Changed

- `guides/engine.ts` - `startPending` helper. When no step is left to show, the guide is finished only if every remaining step was really done; while the moment still runs the old wait stays (a `when` may be false for one render); once `active` is false the guide is dropped **without** being marked seen and whatever moment waits now takes the card in the same evaluation.
- `TutorialTour.tsx` - a "Try it" step is exempt only from a window that does not ask: any open window whose element (or a child) carries `data-decision-zone`, `data-needs-viewer`, `data-fullscreen-overlay` or `data-reaction-banner` pauses the tour (ring, callout and `data-tour-board` gone). A `decision` need is never run through even on the viewer's own free turn.
- `domSignals.ts` - `OpenWindow.asks`; ONE `MutationObserver` for every user of `useDomSignals`, opened by the first subscriber and disconnected when the last one leaves; every user gets the same snapshot.
- `guides/useGuideWorld.ts` - `productionBuilt` from the game document (`unitsOnBoard` + `trackProduction`): a build is more of the viewer's units on the board than when the PRODUCTION step began; the cart only says what is ordered.
- `guides/tacticalAction.ts` - the move step falls back to the active system (then `tacticalNext`) when no source is in reach; the cargo step rings the cargo strip and the active system's ship.
- `guides/strategicAction.ts` - the last step points at the open window (`decision`) instead of an empty list, else `endTurn`.
- `guides/invasion.ts` - the ground-combat step rings the battle roll, or the "Fight for <planet>" button that starts it.
- `guides/production.ts`, `guides/types.ts`, `MilestoneTips.tsx` - `GuideStep.short` for the callout folded to one line; the three production steps have one ("Add your units", "Press Produce", "Finish the action").
- `targets.ts` - `cargoStrip` / `invasionFight`.
- `domains/map/components/MultiSelectHud.tsx` - `data-tutorial-id="cargo-strip"` on the cargo strip at the pointer.
- `domains/invasion/InvasionPlanetCard.tsx` - `data-tutorial-id="invasion-fight"` on the "Fight for <planet>" button.
- `tutorialStore.ts` - `restartTour` also forgets `tourSeenGames` (state and `tutorial:tour-seen`), so the offer comes back in a game where it was already shown.
- Tests: `guides/guides.test.ts` (drop on end of moment + a waiting guide starts; every guide at every tick against an idle world; every current step points at something; production short lines), `guides/useGuideWorld.test.tsx` (new: `unitsOnBoard`, `trackProduction`, cart cleared by hand vs produced), `domSignals.test.ts` (asks vs quiet window; one observer for two users, disconnected with the last), `TutorialTour.test.tsx` (`cards/play` and `around/search` paused by a secondary window with no ring and no `data-tour-board`; the task's own dossier window does not pause), `tutorialStore.test.ts` (restart offers the game again), `gameNeed.test.ts` (`asks` on window fixtures).

### QA (run in this session, `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` - clean (`TSC-EXIT=0`).
- `npx eslint src/domains/tutorial src/domains/invasion/InvasionPlanetCard.tsx src/domains/map/components/MultiSelectHud.tsx` - clean (`ESLINT-EXIT=0`).
- `npx vitest --run src/domains/tutorial src/domains/game-shell` - 68 files, 484 tests passed (`VITEST-EXIT=0`).
- `npm run build` - built in 2m 17s, exit 0; only the usual "chunks larger than 500 kB" warnings.
- `uv run pytest -q tests/test_tickets.py` - 3 passed (ticket format).
- Without the change the new tests are red: engine keeps `current` (production after End turn, and every tick of `tactical-activation` against an idle world), `tried` ignores an asking window, the cart 3->0 sets `productionBuilt`, the tactical move/cargo and the windowed strategic step return `[]`, `OpenWindow.asks` does not exist and two hooks open two observers, `restartTour` keeps `tourSeenGames`.

### Pictures and live run

- Own servers and temp saves only: backend `frontend/test-results/T-0053/server.py` on **127.0.0.1:8153** (`bots=True`, `tempfile` saves), Vite on **5325** with `CUSTODIAN_BACKEND`; both stopped afterwards. No `:8000`/`:5173`, no `saves/`, no `npm run e2e`.
- `frontend/test-results/T-0053/ground.mjs`: solo game, a p2 infantry on Atlas next door, activate/move/invade, commit through the engine (the full-screen invasion covers the map pick), then ground combat.
  - `ground-1366-a.png`, `ground-1600-a.png` - the invasion guide's ground-combat step with the "Fight for Atlas" ring (before the target fix it pointed at nothing).
  - `ground-1366-b.png`, `ground-1600-b.png` - the battle guide once the fight starts.
- `frontend/test-results/T-0053/production.mjs`: `production-1366-a.png` (step "Add your units"), `production-1366-b.png` / `-c.png` - the folded line saying "Press Produce" with no ellipsis (`scrollWidth === clientWidth`), where `final-production-02.png` was cut after "chosen for you; c...".

### Skipped

- `npm run e2e` (out of scope), backend QA (frontend only), the agenda/battle/map-flight files of other workers.

### Open questions / notes

- `short` is only on the production guide (the step named in the ticket). Other guides' folded lines still cut their long sentence at 1366; adding `short` while writing the guides of T-0046 is the cheap follow-up (the field is already supported).
- In a ground battle the battle guide's first step (`Your first battle`, TRIGGERS before the roll) still points at nothing until the roll exists, and at 1600 its callout sits over the battle window's header. Pre-existing behaviour of the combat guide (T-0044/T-0048), left out of this ticket.

