---
id: T-0711
title: Designer - decision windows and the action panel fit their space (T-0574 O2, O3, O5, O9, N2, N5)
status: open
owner: designer
scope: frontend
created: 2026-12-18
---

## Goal

Decision windows do not hide their own content or sit on other panels. The player sees the rows they must choose
from and the confirm button. Strategy primary windows do not cover the turn panel, the action panels or the
battle header. The Status window shows the player's own decision first.

## Context

- Report `docs/audit/2026-12-15/WINDOWS_VERIFY.md` (shot lists in each row):
  - **O2 (med, 1366)**: the Capacity / Fleet pool removal modal shows one unit row, and the cue sits on the next.
    `frontend/src/domains/map/components/CapacityModal.tsx`, `FleetPoolModal.tsx`.
  - **O3 (med, both)**: action-panel scrollers (Production, Movement, Space Cannon) cut mid-row with no cue. At
    2560 the Production units grid is cut and "Spend more trade goods" is clipped in 11 windows
    (`no-clipped-button` red). `frontend/src/domains/production/ProductionOverlay.tsx` and the tactical action panel.
    The `not-covered` reds on Production at 1366 (4 keys) are not eye-verified. Check them here.
  - **O5 (med, both)**: the strategy primary window docks over other panels: Diplomacy `choose_system` over the turn
    panel header, Warfare over Space Cannon / Invasion titles and the battle centre header, Construction over the
    strategy card table. Placement goes through `frontend/src/shared/ui/AppModal.tsx`.
  - **O9 (low, 1366)**: the Thunder's Edge ingress prompt covers the STRATEGY PHASE heading of the card table.
  - **N2 (med, 1366)**: Politics `choose_speaker` has its confirm button below the fold behind the cue, and the
    window ends at the hand dock.
  - **N5 (med, 1366)**: Status window. REDISTRIBUTE wraps the player's own column out of view, and
    SCORE_OBJECTIVES puts secret objectives under the sticky "Score nothing" button.
    `frontend/src/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.tsx`.
- Window layout rule (AGENTS.md, user 2026-12-09): the reaction banner owns the top slot, decision windows lay out
  under or beside it, and nothing covers `--map-viewport-top`. Stacking comes only from
  `frontend/src/styles/zIndexVariables.css`.
- Floating max-height: `frontend/src/ds/ds.module.css:135-158`. The 120 px floor bug is T-0708, so run after it.
- Constraints: `frontend/src/ds/STYLE.md`, 12 px floor, ARIA-role tests, and 2560 first with no regression at 1920
  or 1366. Designer authority: look and layout, no flow logic. If placement needs logic (for example a free-area
  computation), record it in `## Result` for a builder.
- LORE-1 freeze: never touch `frontend/src/entities/lore/**`.

## Steps

1. Baseline with the narrowed sweep on the listed keys (QA) at 1366, 1920 and 2560.
2. Fix each finding: O2, O3, O5, O9, N2, N5.
3. Update vitest / e2e selectors the change touches.
4. Run the same narrowed sweep again. In `## Result`, give before and after per finding with the check verdicts.

## Done when

- O2: at least two unit rows are visible above the cue at 1366.
- O3: no scroller is cut mid-row without a cue, and "Spend more trade goods" is fully visible at 2560
  (`no-clipped-button` green on those keys).
- O5: the strategy primary window covers no panel title or header listed in the report.
- O9, N2, N5 as described in Goal, checked on their shots.
- tsc, eslint, vitest and the build are green. The user reviews the 2560 and 1366 shots.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/map/components src/domains/production src/domains/strategy src/domains/game-shell src/shared/ui src/ds
npx vitest --run src/domains/map src/domains/production src/domains/strategy src/domains/game-shell src/shared/ui src/ds
npm run build
$env:AUDIT_ONLY="CAPACITY,FLEET_POOL,productionGrant,PRODUCTION,SPACE_CANNON,ships_moved,pendingStrategy,strategy.action.when,invasion.start,thundersEdge-ingress,status-REDISTRIBUTE,status-SCORE_OBJECTIVES"; npx playwright test -c e2e/audit/playwright.audit.config.ts windows.audit.ts
```

Back up `fuzz_reports/windows/shots/catalogue.json` before narrowed runs and restore it after.

## Out of scope

- `useHandDockClear` (T-0708), battle and invasion scenes (T-0710), the strategy fan and HUD (T-0712), and the
  Council / Trade alignment (T-0713).
- `frontend/src/entities/lore/**`.
