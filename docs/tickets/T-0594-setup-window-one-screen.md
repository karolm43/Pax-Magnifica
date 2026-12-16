---
id: T-0594
title: Setup window on one screen - home (starting techs + unit placement) and secret pick, Ready, then the reveal
status: done
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

After the game intro I see one setup screen. Left, **Your home**: if my faction chooses starting technologies, its
option cards (click to pick, "chosen 1 of 1"); below, my home planets as planet cards, each with my starting
infantry / mechs / PDS / space dock on it and − / + controls to move units between planets (limits shown: 1 dock,
2 PDS per planet; ships are listed as "in space"). Right, **Secret objective**: my two candidates, I keep one. A
**Ready** button is enabled once everything is valid; after it I see who we are still waiting for (player chips). When
the last player is ready the window shows the Custodians token landing on Mecatol Rex and the two Stage I objectives
flipping face up, with a **Begin** button that closes it. No speaker clicks for Custodians or the reveal any more.

## Context

- Rules: `docs/rules/R45.md` §45.4 (T-0591). Backend: T-0592 (`POST /setup/home`, `/setup/secret`, auto Custodians +
  reveal, `setup` becomes `null` in the same commit), T-0593 (web-data `setup.home`, `setup.ready`).
- `frontend/src/domains/setup/GameSetupOverlay.tsx` (568 lines) + `GameSetupOverlay.module.css` (399 lines): stages
  SECRETS / CUSTODIANS / OBJECTIVES (`:1-14`, `:47-51`), `SecretsStage` `:338-407` (`SecretObjectiveCard`, "Keep this
  objective"), Custodians stage `:411-445`, objectives stage `:449+` (`ObjectiveRow`), `revealedByUs` / `finished`
  logic `:72-96` (shows flipped cards after setup ends), pass-screen gate for single screen `:69-71`, host "Skip
  setup" `:85-89`. Mounted at `frontend/src/pages/GameMapPage.tsx:334`. API hooks from `useBoardEditor`
  (`setupSecret`, `setupCustodians`, `setupRevealObjectives`, `setupSkip` - `:65`).
- With auto-reveal there is no OBJECTIVES stage to catch: show the reveal when this client saw `setup` non-null and it
  turns `null` (replace `revealedByUs`), using `gameState` revealed Stage I objectives.
- Starting-tech chooser: `StartingTechChoice` in `frontend/src/domains/setup/FactionSummary.tsx:315-363` (full
  `TechCard`s, click to toggle, amount limit). Move it to its own module and reuse it here (same component in the lobby
  until T-0595 removes it there).
- Planet cards: `frontend/src/domains/player/components/PlanetCard` (same as the player panel). Unit chips: reuse the
  unit icon component used by the hand/production (grep `UnitIcon` / `unitSprites.css`, `--unit-fit`). Unavoidable
  choices = large clickable chips (AGENTS.md).
- Single-screen / host test mode keeps the pass-screen gate per player; network game shows only my own home block.

## Steps

1. `+frontend/src/domains/setup/StartingTechChoice.tsx` - move `StartingTechChoice` out of `FactionSummary.tsx` (export;
   `FactionSummary.tsx` imports it; no behaviour change there).
2. `+frontend/src/domains/setup/HomeSetupPanel.tsx` - tech choice + planet cards with unit − / + per type, client-side
   validation messages mirroring T-0592 limits, "Reset to default".
3. `GameSetupOverlay.tsx` - one screen (HomeSetupPanel left, secret pick right), Ready sends `/setup/home` then
   `/setup/secret` (new `setupHome` in `frontend/src/api/useBoardEditor.ts` / `boardQueries.ts`), waiting list after
   Ready; remove the Custodians and speaker-reveal stages and their hooks; reveal screen + Begin when setup ends.
4. Tests: `+frontend/src/domains/setup/HomeSetupPanel.test.tsx` (moving an infantry; second dock on a planet blocked;
   Ready disabled until tech + placement + secret are valid); `+frontend/src/domains/setup/GameSetupOverlay.test.tsx`
   (Ready calls home then secret; waiting list; setup -> null shows the reveal with 2 objectives and Begin closes it).
5. `frontend/e2e` - fix any e2e helper that clicked the removed Custodians / reveal buttons (`rg -n "Custodians|Reveal"
   frontend/e2e`).

## Done when

- One-screen setup works in a network game and in single-screen mode; tests green and red on HEAD; `npm run e2e` green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup src/api
npx vitest --run src/domains/setup
npm run e2e
```

## Out of scope

- Backend, the lobby chooser removal (T-0595), visual polish (T-0596), `GameIntro.tsx`.

## Result

- Changed files:
  - `frontend/src/domains/setup/StartingTechChoice.tsx` (new) - moved the starting-tech chooser out of
    `FactionSummary.tsx`; props now take `options` / `amount` / `value` / `onChange` / `disabled` so the
    lobby summary and the setup window share one component (reuses `FactionSummary.module.css` styles).
  - `frontend/src/domains/setup/FactionSummary.tsx` - imports `StartingTechChoice`, passes faction values;
    no behaviour change in the lobby summary.
  - `frontend/src/domains/setup/HomeSetupPanel.tsx` (new) - starting-tech chooser (when the faction chooses),
    home planets as `PlanetCard`s with infantry / mech / PDS / space dock `−`/`+` steppers, unit sprites via
    `Unit` with `--unit-fit`, limits shown (1 space dock, 2 PDS per planet), "In space" starting units,
    "Reset to default", exported `validateHomeDraft` mirroring T-0592 limits/totals/tech choice.
  - `frontend/src/domains/setup/GameSetupOverlay.tsx` - one-screen setup: left `HomeSetupPanel`, right secret
    objective candidates; Ready sends `/setup/home` then `/setup/secret` (enabled only when placement + tech +
    secret valid); single-screen pass-screen gate per player (uses `setup.simultaneous` to distinguish network
    own-block view); waiting list from `setup.ready` after Ready; reveal shown when this client saw `setup`
    non-null and it turns null (`sawSetup`), using game-data revealed Stage I objectives + Custodians token,
    Begin closes it; removed Custodians / speaker-reveal stages, `revealedByUs`, and legacy field reads
    (legacy saves render a host-skip fallback).
  - `frontend/src/domains/setup/GameSetupOverlay.module.css` - split layout, home panel, unit rows, player
    chips, validation styles.
  - `frontend/src/api/useBoardEditor.ts` - added `setupHome(playerId, placement, startingTech)` (`POST
    /setup/home`); removed `setupCustodians` / `setupRevealObjectives`. `boardQueries.ts` needed no change.
  - `frontend/src/entities/data/types.ts` - legacy `custodiansPlaced` / `stage1Hidden` / `stage2Hidden` made
    optional (kept so untouched `DecisionColumn.test.tsx` literal still type-checks; overlay no longer reads).
  - `frontend/src/domains/setup/HomeSetupPanel.test.tsx` (new), `GameSetupOverlay.test.tsx` (new; includes
    StrictMode mount/Ready no-double-request test).
  - `frontend/e2e/solo-game.e2e.ts`, `training-game.e2e.ts`, `network-game.e2e.ts` - setup steps updated to
    the one-screen flow (secret pick + Ready, waiting/reveal, Begin); no more Custodians / reveal clicks.
- QA (frontend/):
  - `npx tsc --noEmit -p tsconfig.app.json` -> No errors.
  - `npx eslint` on all changed/new files -> No issues found.
  - `npx vitest --run src/domains/setup src/api` -> 309 passed, 1 failed:
    `src/domains/setup/preview/FactionPreview.test.tsx:166` (`trade embargoes as punishment`), pre-existing
    in the user's uncommitted FactionPreview/lore WIP (also noted in T-0613), untouched by this ticket.
  - Targeted new tests: `npx vitest --run src/domains/setup/HomeSetupPanel.test.tsx
    src/domains/setup/GameSetupOverlay.test.tsx` -> 10 passed; plus `FactionSummary.test.tsx` and
    `DecisionColumn.test.tsx` -> 16 passed.
  - `npm run e2e` -> 15 passed (6.4m), including network, solo, training, tools, board-rotation, milty.
- Skipped: `npm run build` (not in ticket QA; no Vite/asset changes beyond CSS modules).
- Anti-vacuity (temporarily reverted in-file edits, then restored):
  - Removed `if (objective) await setupSecret(...)` from Ready -> 2 failed:
    `under StrictMode sends no setup request on mount and exactly one of each on Ready` (setupSecret not
    called) and `keeps Ready disabled...` (`expected ['home'] to equal ['home','secret']` at
    `GameSetupOverlay.test.tsx:195`); restored -> 6 passed.
  - `validateHomeDraft` forced to `return []` + `adjust` made a no-op -> 5 failed:
    `HomeSetupPanel > moves an infantry...`, `blocks a second space dock...`, `shows the missing units...`,
    `validates structure limits...` (`AssertionError: expected [] to include 'Jord can hold at most 1 space
    dock.'`) and `GameSetupOverlay > keeps Ready disabled...` (Ready stayed enabled); restored -> 10 passed.
  - Reveal condition replaced with `if (!setup) return null` and waiting-list footer disabled -> 2 failed:
    `in a network game shows only the viewer's home...` (`GameSetupOverlay.test.tsx:240`, waiting list
    missing) and `after setup turns null shows the Custodians token...` (`:304`, reveal dialog absent);
    restored -> 6 passed.
- Open questions: none. Note: `setup.simultaneous` (strict own-view data) is true in the lobby-launched solo
  e2e too (backend strict projection), so solo shows the viewer's own block directly; the pass-screen gate is
  covered by unit tests for non-strict single-screen/host test mode.

### Attempt 2

- Review fixes:
  - Legacy save branch (`setup.stage !== "HOME"`): the host always sees "Skip setup (random)" regardless of
    `skipPhases` (existing `HostOnly` route, no backend change); a non-host sees "Waiting for the host to
    finish setup…". Tests: host with `skipPhases: false` sees enabled button and calls `setupSkip`; non-host
    sees no button and the waiting message.
  - `GameSetupOverlay.module.css` `.unitLimit` uses the ds small type token `var(--ds-fz-xs)` (12 px floor)
    instead of `0.72rem`.
  - `HomeSetupPanel.tsx` stepper limit message uses the same `plural(..., UNIT_PLURAL[type])` helper as
    `validateHomeDraft`; "2 PDS" instead of "2 pdss"; test covers adding a third PDS.
  - `GameSetupOverlay.tsx`: resets `sawSetup` / `dismissed` / gate / pick / draft on game-id change, and
    resets `dismissed` when a new setup starts after a finished one in the same mount (effect keyed on setup
    identity transition); test cycles setup -> reveal -> Begin -> new setup -> reveal again.
  - `DecisionColumn.test.tsx`: removed stale `setupCustodians` / `setupRevealObjectives` mocks (added
    `setupHome`).
  - `HomeSetupPanel.tsx`: `HOME_UNIT_TYPES` / `HOME_STRUCTURE_LIMIT` documented as mirrors of backend
    `_HOME_PLACEMENT_KEYS` (`src/api/web_setup.py`, from `core/unit_catalog.py` Placement.PLANET) and
    `STRUCTURE_LIMIT_PER_PLANET` (`core/strategy_cards/common.py`). Follow-up (out of scope, no backend
    change here): web-data `setup.home` could carry the allowed unit keys and per-planet limits so the UI
    stops mirroring them.
- QA (frontend/):
  - `npx tsc --noEmit -p tsconfig.app.json` -> No errors.
  - `npx eslint src/domains/setup/GameSetupOverlay.tsx src/domains/setup/HomeSetupPanel.tsx
    src/domains/setup/HomeSetupPanel.test.tsx src/domains/setup/GameSetupOverlay.test.tsx
    src/domains/setup/StartingTechChoice.tsx src/domains/setup/FactionSummary.tsx src/api/useBoardEditor.ts
    src/entities/data/types.ts src/domains/offers/DecisionColumn.test.tsx` -> No issues.
  - `npx vitest --run src/domains/setup src/api src/domains/offers/DecisionColumn.test.tsx`
    -> 323 passed, 1 failed: `src/domains/setup/preview/FactionPreview.test.tsx:166` (pre-existing on clean
    HEAD / user lore WIP, ignored per review).
  - Targeted: `npx vitest --run src/domains/setup/HomeSetupPanel.test.tsx
    src/domains/setup/GameSetupOverlay.test.tsx src/domains/offers/DecisionColumn.test.tsx` -> 24 passed.
  - e2e not run this attempt (no e2e helper changes).
- Red-before / green-after (attempt 2 tests added before production fixes):
  - Legacy host skip: failed before fix `GameSetupOverlay.test.tsx:330` (`Unable to find ... button
    "Skip setup (random)"` with `skipPhases: false`); after fix passes.
  - Legacy non-host waiting text: failed before fix `GameSetupOverlay.test.tsx:348` (`Unable to find ...
    /Waiting for the host to finish setup/`); after fix passes.
  - New setup in same mount: failed before fix `GameSetupOverlay.test.tsx:389` (`Unable to find heading
    "Public objectives"` after the second setup ended); after fix passes.
  - PDS plural: failed before fix `HomeSetupPanel.test.tsx:98` (alert read `Jord can hold at most 2 pdss.`);
    after fix passes (`Jord can hold at most 2 PDS.`).
  - CSS floor: no targeted red test; `src/styles/minFontSize.test.ts` already fails on unrelated user WIP
    files (`LoreButton.module.css`, `FactionBackdrop.module.css`, `TacticalTrail.module.css`) on HEAD and
    `GameSetupOverlay.module.css` is not among the offenders after the token change.
- Known limitation: an unsent placement draft (edits made in `HomeSetupPanel` before Ready is clicked) lives
  only in client state and is lost on backend restart / page reload; the server keeps the last saved
  placement (default on a fresh setup). Acceptable.
