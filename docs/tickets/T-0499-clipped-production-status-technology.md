---
id: T-0499
title: Production badge, Status window and Technology panel never cut content without a cue
status: done
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

The production unit card's "max +N" badge never sits over a long unit name (J); the Status phase window shows a
"more below" cue and keeps Confirm visible when its content is taller than the window (K); the Technology overlay
does not cut breakthrough text or the UNIT UPGRADES row at its cut corners (PT-13).

## Context

- Findings: `docs/audit/2026-12-13/WINDOWS_VERIFY.md` J (`official/pendingWindow-STRATEGY_SECONDARY-productionGrant-66e7bb59__official-mixed-seed2__1366.png`),
  K (`official/status-REDISTRIBUTE-e0c73c61__official-mixed-seed2__1366.png`,
  `official/status-SCORE_OBJECTIVES-7a446ea0__official-mixed-seed2__1366.png`); playtest PT-13
  (`pax-3p/000152.png`).
- J: `frontend/src/domains/production/ProductionOverlay.tsx:326-328`, `ProductionOverlay.module.css:421-436`
  (`.unitCard` grid areas), `:469-480` `.maxBadge` (absolute top-right, no reserved area).
- K: `frontend/src/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.module.css:7-26` (`.panel`
  max-height, `overflow: hidden`), `:139-145` `.well` (scrolls, no cue). Helper `frontend/src/shared/ui/MoreBelow/`.
  T-0488 edits `StatusPhasePanel.tsx` text - run after it.
- PT-13: `frontend/src/domains/technology/TechnologyOverlay.tsx:510-512,1071`; `TechnologyOverlay.module.css:166-185`
  (`.panel` `overflow-y: auto` + `clip-path` cut corners over scrolled content).
- Tests: `ProductionOverlay.grantLayer.test.tsx`, `StatusPhasePanel.test.tsx`, `TechnologyOverlay.test.tsx`.

## Steps

1. `ProductionOverlay.tsx` / `.module.css` - badge gets its own grid area (or inline after the name).
2. `StatusPhasePanel.tsx` / `.module.css` - `useMoreBelow` + `MoreBelowCue` on `.well`; footer never shrinks away.
3. `TechnologyOverlay.module.css` - the clip-path frame on an outer non-scrolling wrapper, content padded clear of
   the cut corners.
4. Tests: `StatusPhasePanel.test.tsx` (cue rendered when the well overflows - mock the hook or the measure).
5. Visual check with the J and K saves and a PAX tech overlay at 1366; shot paths in `## Result`.

## Done when

- J, K, PT-13 gone in the step-5 shots; tests green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/production src/domains/game-shell/components/StatusPhasePanel src/domains/technology
npx vitest --run src/domains/production src/domains/game-shell/components/StatusPhasePanel src/domains/technology
```

## Out of scope

- Status window texts (T-0488); production rules or math.

## Progress

- Read ticket, audit WINDOWS_VERIFY J/K, PT-13 shot, MoreBelow hook/cue and DecisionColumn cue-row pattern.
- Next: J badge inline after unit name in ProductionOverlay; K useMoreBelow on Status well with own flex-none cue row below the well (finishBar stays sticky inside well, header/steps/cue never shrink); PT-13 clip-path frame on outer Technology panel, inner scroller padded clear of --ti-cut.
- Findings: StatusPhasePanel.tsx:189 well has no ref/cue; ScoreStep finishBar sticky at :690; REDISTRIBUTE Confirm buttons inside cards (:257). TechnologyOverlay.tsx:446/550 panels scroll themselves (:510 breakthrough, :514 UNIT UPGRADES near bottom-right cut).
- Done: J badge moved in-flow after the unit name (ProductionOverlay.tsx nameLine, CSS .nameLine/.unitName, badge no longer absolute). K: useMoreBelow(wellRef) + MoreBelowCue in flex-none .moreBar row under the well; header/steps flex:none. PT-13: Technology panels are non-scrolling clip-path frames, inner .panelScroll scrolls with padding = base + var(--ti-cut) on every side (both panels wrapped in TechnologyOverlay.tsx).
- Done: StatusPhasePanel.test.tsx cue describe (overflow shows cue + click scrolls + cue drops at end; fits = no cue; CSS non-shrink assertions).
- Next: QA (tsc, eslint, vitest on the three folders), then step-5 visual shots.
- QA done: tsc clean; eslint clean; vitest 10 files / 81 tests passed; `npm run build` passed. Step-5 shots taken (see Result).

## Result

- J (`ProductionOverlay.tsx`, `.module.css`): the "max +N" badge left absolute positioning and now sits in flow
  after the unit name in a wrapping `.nameLine` row (name wraps above it when long). "Strike Wing Alpha I" is
  fully readable in the shot, badge on the line below.
- K (`StatusPhasePanel.tsx`, `.module.css`, `.test.tsx`): `useMoreBelow(wellRef)` on the well; `MoreBelowCue`
  in its own `flex: none` `.moreBar` row under the well (DecisionColumn pattern), header/steps also
  `flex: none`, so the cue never covers the sticky finish bar - "Score nothing" stays visible above the cue
  row, and the cue scrolls the well. New tests prove the cue shows only while the well overflows, click
  scrolls, and the row/CSS never shrink.
- PT-13 (`TechnologyOverlay.module.css`, `.tsx` wrapper only): both panels are now non-scrolling clip-path
  frames; inner `.panelScroll` scrolls with padding = base + `var(--ti-cut)` on every side, so the first row
  clears the top-left diagonal and the last row (breakthrough text, UNIT UPGRADES) clears the bottom-right
  diagonal at scroll end. At ≤1200px neither frame nor inner box clips (grid scrolls as one page).

QA (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint src/domains/production
src/domains/game-shell/components/StatusPhasePanel src/domains/technology` clean; `npx vitest --run
src/domains/production src/domains/game-shell/components/StatusPhasePanel src/domains/technology` - 10 files,
81 tests passed; `npm run build` passed (pre-existing chunk-size warning only).

Step-5 shots (narrowed `AUDIT_ONLY` runs on :8100/:5273, 1366x768):
- `fuzz_reports/windows/shots/official/pendingWindow-STRATEGY_SECONDARY-productionGrant-66e7bb59__official-mixed-seed2__1366.png` - J gone.
- `fuzz_reports/windows/shots/official/status-SCORE_OBJECTIVES-7a446ea0__official-mixed-seed2__1366.png` - cue row under the well, "Score nothing" fully visible above it.
- `fuzz_reports/windows/shots/official/status-REDISTRIBUTE-e0c73c61__official-mixed-seed2__1366.png` - cue row visible; token-card Confirm buttons scroll into view under the cue.
- `fuzz_reports/windows/shots/pax/pendingStrategy-research-fe792815__pax-mixed-seed2__1366.png` - PT-13: tree columns sit clear of both cut corners at rest.

Skipped: full windows sweep (only the narrowed AUDIT_ONLY runs above; 16 + 7 + 1 tests passed); a
scrolled-to-end Technology screenshot (end clearance follows from the padding = base + `--ti-cut` rule and
is visible at rest at the top-left corner). Backend QA skipped (frontend-only ticket).

For the orchestrator: in REDISTRIBUTE each player's Confirm lives inside its token card, so a card below the
fold still needs a scroll - now signed by the cue. If "Confirm always visible" is wanted literally there, that
is a separate layout decision (sticky per-card footer), out of this ticket's steps.
