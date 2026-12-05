---
id: T-0048
title: Tutorial logic - who waits for the player, pausing the tour, guides as data
status: done
owner: builder
scope: frontend
created: 2026-12-04
---

## Goal

The tutorial knows when the game needs the player at the screen. The tour is offered only when nobody waits for them, pauses by itself when the
game needs them and goes on afterwards. The content of the live guides exists as data with a tested engine. The looks come later (T-0044).

## Context

- Read `docs/tickets/T-0044-tutorial-that-follows-the-game.md` first: the part "Handoff of the first session" has the findings with `file:line` and the accepted
  design. This ticket is the logic half of its steps 1-6 and 9; T-0044 keeps callout, placement, looks and the walk through all steps.
- `frontend/src/domains/tutorial/`: `TutorialTour.tsx`, `tutorialStore.ts`, `useCoachContext.ts`, `coachHint.ts`, `milestones.ts`, `MilestoneTips.tsx`, `targets.ts`.
- `domains/network/waitReasons.ts` (`waitStatus`), `domains/navigation/cleanView.ts` (`ASKS_VIEWER`), `state/appStore` (`mapPick`).
- The tutorial never performs a game action. Texts are English, short, without numbers from cards.

## Steps

1. `gameNeed.ts`: a pure function from the game document, the viewer and the open windows to `null` or `{ key, kind: "turn" | "decision" }`, and a hook
   `useGameNeed`. A new pick, turn, window, battle or wait reason gives a new key. Collapsed optional decisions and passed reactions are no need.
2. `TutorialTour.tsx`, `tutorialStore.ts`: the offer appears only without a need or on the player's own untouched turn, never over a window, never before
   their Strategy Card is picked. A new need pauses a running chapter: no ring, no callout, no `data-tour-board`, the screen goes back to where it was, a small
   bar "Tour paused: the game needs you" with Resume and Close (plain `ds/` components). Without a need the tour goes on at the same step by itself; Resume allows the current key only.
3. The Strategy Card table is hidden by `data-tour-board` only while the player at the screen owes nothing.
4. `guides/types.ts`, `guides/engine.ts`: a guide is data: `id`, `active(world)`, steps with `text`, `targets(world)` (tutorial ids or keys of systems / planets on the
   board), optional `when(world)`, `done(world)`. Pure engine: the most urgent active guide, the current step, ticks that latch, a later tick also ticks the earlier ones,
   only a finished or closed guide is seen. `world` is built in one hook from data that exists; no new requests to the server.
5. `guides/*.ts`: one file per moment of T-0044 step 4, two to five steps each, replacing `milestones.ts` under the same ids where they exist. Every "done" uses real
   game or screen state. Where the state is local to a component, add one data attribute there (`InvasionStepPanel`, `ProductionOverlay`) and nothing else.
6. `MilestoneTips.tsx` shows the current guide with its ticks in today's plain card, so that the result works before T-0044 gives it its looks. "Show me" rings the targets of
   the current step.
7. `restartTour` also forgets the guides; old `localStorage` keys are still read. A switch "Tutorial tips" in the settings turns "Skip all" back on.
8. Tests: every kind of need and non-need; offer before and after the pick, with a window, on another player's turn; pause and resume at the same step; the engine; every
   guide from start to end with example worlds; memory.

## Done when

- A test proves for each state in which the player owes something that the offer is hidden and a running tour is paused.
- Every moment of T-0044 step 4 has a guide and a test; every target id used exists in a component (extend the existing test for that).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/tutorial src/domains/settings src/pages
npx vitest --run src/domains/tutorial src/domains/settings src/pages
```

## Out of scope

- New visual design, callout placement, animations, `domains/agenda` (T-0049), `domains/battle` and `domains/map` flight files (T-0041, T-0042), backend.

## Result

### Changed files

New (`frontend/src/domains/tutorial/`):
- `gameNeed.ts` + `gameNeed.test.ts` - pure `gameNeed(document, viewer, windows)` (turn / decision, stable key per pick, turn, window, battle and wait reason), `ownTurnFree`, `offerAllowed`, hook `useGameNeed` returning `{ need, offer, free }`.
- `domSignals.ts` + `domSignals.test.ts` - one MutationObserver: open windows that ask the viewer (reuses `ASKS_VIEWER`, skips `data-collapsed` rows and zero-sized nodes), `data-tour-landing`, `data-tour-cart`.
- `guides/types.ts` - `GuideTarget` (region / system / planet), `GuideId`, `GuideWorld`, `Guide`, `GuideStep`, `EMPTY_GUIDE_WORLD`.
- `guides/engine.ts` + `engine.test.ts` - pure engine: most urgent active guide, current step, latching ticks, a later tick ticks earlier ones, hidden steps skipped, only a finished or closed guide is seen.
- `guides/useGuideWorld.ts` - the world from the coach context, game state, map pick / movement stores, action-card playability and the two screen attributes; plus two latches scoped to the moment (production built, action card played).
- `guides/useLiveGuide.ts` - engine state in memory, seen guides in `tutorialStore`.
- `guides/resolve.ts` - target -> element (tutorial registry, or map search keys for systems / planets).
- `guides/{strategyPick,tacticalAction,strategicAction,secondary,boardChoice,spaceCombat,invasion,production,exploration,actionCard,passing}.ts`, `guides/index.ts`, `guides/examples.ts` (test worlds), `guides/guides.test.ts`.
- Removed `milestones.ts` and `milestones.test.ts` (replaced by `guides/`; the same ids and the same `tutorial:tips-seen` key are kept).

Changed:
- `tutorialStore.ts` - `pulseTargets` + `pulseMany` (several rings), `setTipsEnabled`, guide ids, `restartTour`/`skipAll` reset pulses.
- `TutorialTour.tsx` - gate as before, plus pause/resume: a new need folds the tour to the bar "Tour paused: the game needs you" (Resume / Close), no ring, no callout, no `data-tour-board`, the place is restored; Resume allows the current key only; no need resumes by itself at the same step. `data-tour-board` is set only while the player owes nothing.
- `MilestoneTips.tsx` / `MilestoneTips.module.css` - plain live-guide card: title, steps ticking off, current step marked, "Got it" closes, "Show me" rings every target of the current step.
- `frontend/src/domains/navigation/cleanView.ts` - `ASKS_VIEWER` exported (no behaviour change).
- `frontend/src/domains/invasion/InvasionStepPanel.tsx` - `data-tour-landing={total}`.
- `frontend/src/domains/production/ProductionOverlay.tsx` - `data-tour-cart={queued}`.
- `frontend/src/domains/settings/components/SettingsModal.tsx` - Display > Tutorial > switch "Tutorial tips" (`setTipsEnabled`), turns "Skip all" back on.
- Tests extended: `TutorialTour.test.tsx` (offer gate, pause per need kind, resume, close), `tutorialStore.test.ts` (pulseMany, switch, memory key), `tourSteps.test.ts` (target coverage now includes the guides).

### Guides (id, steps -> done conditions)

- `strategy-pick` (90): pick a card -> `myCardPicked`; the number is the initiative -> when `myCardPicked`.
- `tactical-activation` (70): activate a system -> `activeSystem != null`; move ships -> `moving || moved`; cargo -> when `canCargo`, done `cargoHeld`; Fly -> `moved`; the tactical window -> `tacticalStep` past `ACTIVATION`/`MOVEMENT`.
- `strategic-action` (65): play the card -> `myCardPlayed`; follow the primary -> `!pendingStrategy`.
- `secondary` (95): read the prompt -> `myDecision`; follow or decline -> `!myDecision`.
- `board-choice` (60): lit places -> `pick.selected`; click one -> `pick.selected` (pick is gone).
- `combat` (100): roll -> `combatRound > 1`; assign -> `combatRound > 1`; rounds end -> `!inCombat`.
- `invasion` (88): land -> `landing > 0` (or phase `GROUND_COMBAT`/`ESTABLISH`); commit -> phase `ESTABLISH`; ground combat -> phase `ESTABLISH`.
- `production` (85): pick units -> `productionCart > 0`; payment -> when `productionCart > 0`; Build -> `productionBuilt` (cart filled then empty in the same step).
- `exploration` (80): read the cards -> `!exploring`; take what it offers -> `!exploring`.
- `action-card` (55): drag it from the hand -> `actionCardPlayed` (a playable card was in hand and is gone); follow the prompt -> `tookAction || !myTurn`.
- `passing` (50): pass -> `passed`; End turn -> `!myTurn`.

### QA (run in this session, `frontend/`)

- `npx tsc --noEmit -p tsconfig.app.json` - no errors ("TypeScript: No errors found").
- `npx eslint src/domains/tutorial src/domains/settings src/pages` - "ESLint: No issues found".
- `npx vitest --run src/domains/tutorial src/domains/settings src/pages` - 15 files, 123 tests passed (tutorial alone: 12 files, 110 tests).

### Skipped checks

- `npm run build` - not part of this ticket's QA (T-0044 owns the visuals/build).
- Backend QA - frontend-only change.
- No servers on :8000/:5173, no `saves/`, no `npm run e2e` (as instructed).

### Open questions / notes

- Latches are scoped to the moment in `useGuideWorld`: `productionBuilt` resets when the tactical step leaves PRODUCTION, `actionCardPlayed` resets when the turn ends. If T-0044 wants a guide to survive across an interruption, the engine keeps only the current guide (progress restarts when another moment wins) - by design in step 4, easy to extend with per-guide progress later.
- `domains/agenda`, `domains/battle`, `domains/map` flight files and `entities/replay` were already dirty in the working tree from other workers; left untouched. `tsc`/`eslint`/`vitest` over the assigned QA paths are green.
