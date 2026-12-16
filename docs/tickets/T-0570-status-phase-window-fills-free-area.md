---
id: T-0570
title: Status phase window uses the free area - objectives and redistribution never cut while space remains
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

The Status phase window is a short fixed rectangle: at 1366 it is 434 px tall and top-anchored, so objective cards
and redistribution rows are cut at its bottom (only the More-below pill hints at them) while free space remains below;
at 1920 it is anchored low, its bottom edge over the hand dock, with a dead empty grid cell in 3-player games. After
this ticket the window is centred in the free area and as tall as its content allows, and the grid has no empty cell.

## Context

- Findings `docs/audit/2026-12-14/SHELL_REVIEW.md`: SC-07 (`:82`, verified), SC-08 (`:83`), SC-09 (`:84`),
  SC-10 (`:85`); pattern 3 (`:132`).
- `frontend/src/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.module.css:148` (fixed height),
  `StatusPhasePanel.tsx:38` (`MoreBelowCue`, `useMoreBelow`).
- Clearance tokens: `--map-viewport-top`, `--banner-slot-h`, `--hand-dock-clear` (see `frontend/src/ds/FullscreenWindow.tsx:19-26`
  and `frontend/src/shared/ui/AppModal.tsx` for how they combine). The window never covers the top bar, the banner slot
  or the hand dock.
- WINDOWS_VERIFY K (status REDISTRIBUTE `no-clipped-button`) is the same problem.
- Opus screenshot check closes the ticket (T-0542).
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. `StatusPhasePanel.module.css` - height `min(content, free area)`, centred vertically in the free area; grid columns
   follow the player count (no empty cell at 3 players).
2. `StatusPhasePanel.tsx` - only if markup must change for the grid; cue stays.
3. Tests in `StatusPhasePanel/` for the grid class per player count.
4. Visual check: `AUDIT_ONLY=status- npm run e2e:windows` at 1366 and 1920 (REDISTRIBUTE and SCORE_OBJECTIVES);
   shots in `## Result`; `no-clipped-button` 0 on status keys.

## Done when

- SC-07..SC-10 gone on the shots; status windows centred (`centred` ok) and not over the hand dock.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/StatusPhasePanel
npx vitest --run src/domains/game-shell/components/StatusPhasePanel
```

## Out of scope

- Status phase rules and steps, the hand dock, other game-shell components.

## Progress

- Located the bottom anchor and two fixed tracks at StatusPhasePanel.module.css:12,341. StatusPhasePanel.tsx:127 filters actionable seats, so size the layout by those, not all players. Keep the non-modal phase window and well cue; next constrain drag and centre the frame, split scoring columns and test seat counts.
- Implemented measured boundaries and stable work area (StatusPhasePanel.module.css:10), side-by-side scoring, centred wrapping allocations (StatusPhasePanel.tsx:229), role tests for 1–5 pending seats (StatusPhasePanel.test.tsx:325). Ports clear; next inspect filtered audit images and run frontend checks.
- TypeScript and ESLint clean, Vitest 35/35. Filtered audit running; e2e/audit/windows.audit.ts:1009 uses the top limit but does not subtract the dock, and :637 measures overlays/modals only. Check actual phase panel against both edges visually; build next.
- Production build passed (chunk-size warning), git diff --check clean. Original IG-14 and SC shots reviewed; next check fresh shots and JSON for clipped controls after the audit finishes.
- First audit 40/40, zero clipped buttons, but at 1366 the open hand leaves 416px and the map toolbar covered Round. Added a compact height query and moved above the toolbar (StatusPhasePanel.module.css:22,517); aligned pools before optional tech. Next recapture only windows.audit.ts, not the unrelated nine-minute shell sweep.
- Final status-only capture passed 18/18. Reviewed all three steps at both sizes; no clipped buttons across 36 reports. Ready for the orchestrator's screenshot review.

## Result

- `StatusPhasePanel.tsx`, `StatusPhasePanel.module.css`, `StatusPhasePanel.test.tsx`: centred non-modal frame, bounded drag, public and secret columns, aligned token controls and centred incomplete rows. The frame reserves the longest step (up to 600px) instead of shrinking between decisions. One actionable seat gets one centred card; covered by role tests, not a solo save replay.
- Shots: `fuzz_reports/windows/shots/official/status-{COMPLETE-c8f152b9,REDISTRIBUTE-e0c73c61,SCORE_OBJECTIVES-7a446ea0}__official-mixed-seed2__{1366,1920}.png`. Checked 1366×768 and 1920×1080 by eye: top and hand clearance, frame centring, visible round, aligned three-seat pools and confirms, both objective headings and complete rows, centred finish action and completion message.
- TypeScript, ESLint, 35 Vitest tests, build (chunk-size warning) and diff check passed. `AUDIT_ONLY=status- npm run e2e:windows` 40 passed; after compact CSS refinement, filtered `windows.audit.ts` 18 passed, `no-clipped-button` 36/36. No backend checks (frontend only).
- Audit follow-up outside scope: `windows.audit.ts:637,1009` does not emit `centred` for the status aside; measure it against the free area excluding the dock. All 12 COMPLETE shots flag `enabled-action` because completion advances without a click; exempt that informational step, do not add a button. No e2e files changed. Opus visual sign-off pending.

### Attempt 2

- Reserved the game-state and toolbar tracks including on drag (StatusPhasePanel.module.css:16), lowered the panel below the transition sweep, attached drag.ref (StatusPhasePanel.tsx:138), used a tech class and added network/spectator/6-seat tests (StatusPhasePanel.test.tsx:331). Next verify the narrower controls, run checks and inspect new shots.
- First recapture confirmed the frame at x=324..1042, clear of the HUD; the token cue still displaced Confirm. Merged the instruction into the title (StatusPhasePanel.tsx:60) and reserved two-line names. ESLint and 38 tests passed; type-check blocked by concurrent ProductionPanelBody.test.tsx errors. Next recapture, build and retry type-check.
- Final QA: TypeScript retry clean, build passed (chunk-size warning), diff check clean, filtered `windows.audit.ts` 18/18, `no-clipped-button` 36/36. Only the 12 informational COMPLETE `enabled-action` findings remain. No e2e changes.
- Rechecked the six official mixed-seed2 shots at the paths above. At 1366 the 718px window clears the sidebar (including What now? and Learn more), toolbar and hand; three seats fit with aligned controls and all Confirm buttons visible. At 1920 the 1100px window retains horizontal pools. At both sizes scoring shows both columns and the finish action, COMPLETE stays centred, and neither step covers the side controls. Ready for review.

### Attempt 3

- StatusPhasePanel.module.css:13–24 now uses both measured HUD widths and the strategy fan top. The widths describe bottom tracks, not the upper sidebar (GameStatePanel.tsx:1431 publishes only its bottom), so StatusPhasePanel.tsx:90 observes the upper controls too. CommandPools.tsx:40–43 has no class prop and is outside scope; kept the scoped structural selectors. Next run targeted QA and inspect fresh 1366 shots.
- TypeScript, ESLint and all 39 StatusPhasePanel + styles tests passed. **Waiting for ports**: the listener check was clear but Playwright found `127.0.0.1:8100/docs` already in use at startup. No server killed or reused. Attempt 3 REDISTRIBUTE and SCORE_OBJECTIVES 1366 shots remain pending; existing shots are Attempt 2.
- Reviewer approved Attempt 3. Both ports now clear; recapturing all three steps at both sizes using the filtered windows audit and checking the measured clearances (StatusPhasePanel.module.css:13–24).
- **Attempt 3 shots:** filtered `windows.audit.ts` passed 18/18 (36 fresh shots). Inspected `fuzz_reports/windows/shots/official/status-{REDISTRIBUTE-e0c73c61,SCORE_OBJECTIVES-7a446ea0,COMPLETE-c8f152b9}__official-mixed-seed2__{1366,1920}.png`. All three steps keep the same frame at each size: 718×416 at (324,116) on 1366×768; 720×600 at (600,125) on 1920×1080 with the wide strategy fan. Both use three aligned seats with stacked pools and visible Confirm buttons, two scoring columns with the finish action visible, and centred completion text. Sidebar guidance, Learn more, toolbar, top bar, hand and strategy cards remain clear.
- `no-clipped-button` passed 36/36. Only the known 12 `enabled-action` findings on informational COMPLETE remain. Playwright stopped both servers; verified no listeners on 8100 or 5273 after teardown. No outstanding capture work.

Orchestrator: three attempts (one over the two-round rule, a one-line token fix after the shots were already good). Attempt 1: Opus shot check rejected - at 1366 the window covered the sidebar's What now? text and the map toolbar; reviewer: z-index above the phase banner. Attempt 2: reviewer - side clearance a magic number. Attempt 3: reviewer (Muse Ember) APPROVE, vitest 39 green; Opus shot check OK (`fuzz_reports/windows/shots/official/status-{SCORE_OBJECTIVES-7a446ea0,REDISTRIBUTE-e0c73c61}__official-mixed-seed2__{1366,1920}.png`). IG-14 fixed.
