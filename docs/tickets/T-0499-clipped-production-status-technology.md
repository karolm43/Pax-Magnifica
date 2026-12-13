---
id: T-0499
title: Production badge, Status window and Technology panel never cut content without a cue
status: open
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
