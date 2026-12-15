---
id: T-0594
title: Setup window on one screen - home (starting techs + unit placement) and secret pick, Ready, then the reveal
status: open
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
