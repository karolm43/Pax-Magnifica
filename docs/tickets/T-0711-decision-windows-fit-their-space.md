---
id: T-0711
title: Designer - decision windows and the action panel fit their space (T-0574 O2, O3, O5, O9, N2, N5)
status: done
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

## Progress

- Verified scope against WINDOWS_VERIFY.md:98–113 and tests/test_tickets.py:32. Next: baseline including transactionTables and combat.end (O5).
- Traced removal to RemovalWindowModal.tsx:128, catalogue to ProductionPanelBody.tsx:469, primary docks to StrategyPrimaryStepModal.tsx:120, and seat selection to StatusPhasePanel.tsx:154. Added a desk-order regression in StatusPhasePanel.test.tsx:347. Await baseline before changing live surfaces; backup is fuzz_reports/windows/711-original.json.
- Baseline: 208 passed (53.5m), 832 PNG/JSON pairs preserved at fuzz_reports/windows/711-before. O2 rows now precede the explanation (RemovalWindowModal.tsx:177); N5 uses desk-first DOM order (StatusPhasePanel.tsx:156) and two objective lanes down to 490px. Next: tactical cues, docking and transaction column.
- O3: catalogue stepper moved to the balance (ProductionPanelBody.tsx:492); scroll cues have their own row above finish. StrategyPrompt.module.css:366,650 adapts seats and docks; AbilityPrompts.module.css:35 uses the side track for trades. Next: tsc, lint, Vitest and inspect compact shots before final sweep.
- First checks green (205 files, 1460 tests, lint and app tsc). Baseline primary probes hit off-scroll zone buttons at ProductionPanelBody.tsx:660, now moved to :516. StepScroll.tsx:7 mounts the DS observer with the actual response box. Next: inspect the compact samples, validate revised files, build and run the complete narrowed comparison.
- Ten-save intermediate sweep: all Black Market probes green, speaker and objectives in view, but a height cap hid the right-dock controls. Removed that cap and paired Construction actions with the heading (StrategyPrompt.module.css:663). Next: full narrowed comparison and final QA on revised code.
- Final app tsc, lint, Vitest (940 revised-scope tests), build and diff check passed. The baseline had 16 TG failures at 2560 including flows (not just the report's 11). The after sweep writes 711-after.log and restores catalogue.json in `finally`. Next: compare sidecars and inspect visuals before review.
- Comparison 1: 208 passed (47.8m), catalogue byte-identical. TG 16→0 and 1366 Production coverage 6→0, all transaction probes green; planet buttons still red on 13 TG keys. Moved the capacity breakdown after Units/Funds, keeping the fleet warning above (ProductionPanelBody.tsx:567). Next: validate revised production and recheck all affected shots.
- Revised Production: 73 tests, app tsc, lint, and 30 affected saves passed; catalogue restored byte-for-byte. Compared final sidecars and screenshots. Next: orchestrator review of residual card checks below.
- Attempt 2: preserved 120 shot pairs and catalogue in `fuzz_reports/windows/711-attempt2-before`. Replaced the fixed Production height (TacticalActionWindow.module.css:38) and tightened single-column figures (ProductionPanelBody.module.css:457). RemovalWindowModal.tsx:245 now registers the intro as a dialog description. Next: app tsc, lint, Vitest, build, then re-sweep production.
- Attempt 2: app tsc, build and 941 Vitest tests passed. Fixed the only lint error, a redundant async fixture at RemovalWindowModal.test.tsx:21. Next: verify lint and compare the 30-save sweep.
- Attempt 2 completed: lint clean, 30 saves passed, catalogue restored byte-for-byte. The 2560 Primor panel now shows three full unit rows; no new window-check failures. Ready for review.

## Result

Changed `domains/map/components/RemovalWindowModal.tsx`, `production/ProductionPanelBody` (TSX, CSS, test), `game-shell/components/StatusPhasePanel` (TSX, CSS, test), `game-shell/components/TacticalActionWindow` (StepScroll, SpaceCannonResponseWindow, TacticalActionPanel, CSS), `game-shell/components/StrategyPrimaryStepModal.tsx`, `strategy/PromptParts.tsx`, `strategy/StrategyPrompt.module.css`, `offers/TransactionOfferPrompt.tsx` and `offers/AbilityPrompts.module.css`. Paths are under `frontend/src/domains/`. No selectors or actions renamed; no e2e edits.

QA: app tsc and ticket ESLint including changed offers TSX passed. Ticket Vitest + TransactionOfferPrompt: 205 files, 1460 passed; after scroll and placement refinements, tsc, affected lint and 134 files / 940 tests passed. Build passed (chunk-size warning). Backend QA skipped, frontend only.

Playwright: ticket filter plus `transactionTables,0ce667bf` before and after: 208/208 each, 832 shots per pass. Final JSX-only reorder: rechecked all `productionGrant,PRODUCTION` saves (30/30), app tsc, affected lint, Production Vitest 73/73; build not repeated (no further import changes). Original catalogue restored and byte-compared. No battle, invasion, dock clearance, stacking, request or lore edits.

Residuals for review: across the paired sidecars `not-covered` 58→31, `no-clipped-button` 31→18, `visible-title` 156→0. All six 1366 Production coverage failures cleared, and **Spend more trade goods** 16→0 at 2560. Whole-window clipping is green on 14/16 of those saves; two still report planet cards, not the stepper (below). Recommend separate investigation of the shared planet rack/clip measurement and the Quetzecoatl Decisions slot; no audit assertions changed. No free-area logic added. User review requested at 1366 and 2560, particularly map picks near the shifted right dock.

Shot pairs: for every stem below, **before** `fuzz_reports/windows/711-before/<stem>__{1366,1920,2560}.png`, **after** `fuzz_reports/windows/shots/<stem>__{1366,1920,2560}.png`. Same-name `.json` files contain the individual checks. Also `__1280.png` for Black Market. Verdicts apply at all three widths unless noted; green means all per-window checks passed, not that every visual defect was detected by the audit.

| Finding | Stem | Verdict before → after |
|---|---|---|
| O2 | `official/pendingWindow-CAPACITY-21e55fef__official-agenda-seed4` | Green → green; both cargo rows above cue. |
| O2/O3 | `official/heldPlay-pendingWindow-FLEET_POOL-4444c86b__official-late-seed56` | Green → green; single eligible type, Movement cue at 1366. |
| O2/O3 | `official/pendingWindow-FLEET_POOL-productionGrant-f1531804__official-mixed-seed2` | 1366 Production not-covered red → green; others green. Three eligible rows visible. |
| O2 | `official/pendingWindow-FLEET_POOL-reactionPause-economy.commodities_replenished.when-b25fe276__official-siege-seed41` | Green → green; two complete rows at 1366. |
| O3 | `official/heldPlay-pendingWindow-SPACE_CANNON-fa4c654d__official-cards-seed19` | Green → green; Space Cannon cue at 1366. |
| O3 | `official/pendingWindow-REACTION-productionGrant-3f8a63a0__official-late-seed7` | Production green → green with cue; separate Quetzecoatl not-covered red → red at 1366. |
| O3 | `official/tacticalStep-PRODUCTION-65d1a5d7__official-mixed-seed2` | TG red → green at 2560; Primor/Ordinian no-clipped-button red → red at all three widths. |
| O3 | `pax/pendingWindow-REACTION-productionGrant-3f8a63a0__pax-mixed-seed2` | TG red → green at 2560; Ordinian no-clipped-button red → red at all three widths. |
| O3 | `pax/reactionPause-tactical.ships_moved.after-d20a4ab2__pax-mixed-seed16` | Green → green; Movement cue at 1366. |
| O3 | `official/productionGrant-8f01e9bc__official-mixed-seed2` | 2560 no-clipped-button red → green; others green, units and cue visible. |
| O5 | `official/heldPlay-reactionPause-strategy.action.when-6e4f1118__official-combat-seed3` | visible-title red → green; turn heading clear. |
| O5 | `official/pendingStrategy-tactical_action-76b05161__official-mixed-seed2` | visible-title red → green; Space Cannon title clear. |
| O5 | `pax/reactionPause-invasion.start-01949234__pax-mixed-seed2` | visible-title red → green; Invasion title clear. |
| O5 | `pax/pendingWindow-REACTION-reactionPause-combat.end-0ce667bf__pax-mixed-seed23` | Warfare reminder yields to battle; visible-title red gone. Battle centred red → red (out of scope). |
| O5 | `official/pendingStrategy-place_structure-beab1254__official-mixed-seed2` | visible-title red → green; card titles and actions clear. |
| O9 | `official/thundersEdge-ingress-1307c20d__official-cards-seed5` | Green → green; heading clear at 1366. |
| N2 | `official/pendingStrategy-choose_speaker-6e0dbe86__official-mixed-seed2` | visible-title red → green; confirm in view. |
| N5 | `official/status-REDISTRIBUTE-e0c73c61__official-mixed-seed2` | Green → green; Letnev first at 1366. |
| N5 | `official/status-SCORE_OBJECTIVES-7a446ea0__official-mixed-seed2` | Green → green; secret beside public, above finish. |
| T-0719 | `flows/transactionTables-c4e9b1ea__tests-factions-test_flows_action_cards.py-test_black_market_-56d641d9-gw3-{10,14}` | not-covered red at 1280/1366/1920 → all three windows green on both saves at all four widths. |

### Attempt 2

`TacticalActionWindow.module.css:38` now grows default Production frames to the hand clearance instead of stopping at 840 layout px. The existing grant and laptop caps, minimized frame and manual sizing still apply. `ProductionPanelBody.module.css:457` aligns the stepper beside both lines in single-column cards. `ProductionPanelBody.test.tsx` guards the height rule. `ds/overlays.tsx` and `ds/index.ts` expose Base UI's `Dialog.Description`; `RemovalWindowModal.tsx` now uses it to describe the dialog with the intro below the rows, verified via `RemovalWindowModal.test.tsx`.

Before `fuzz_reports/windows/711-attempt2-before/<stem>__{2560,1920,1366}.png` → after `fuzz_reports/windows/shots/<stem>__{2560,1920,1366}.png` (individual check verdicts in sibling JSON):

- `official/tacticalStep-PRODUCTION-65d1a5d7__official-mixed-seed2`: at 2560, 910→1065 physical px high, Carrier I partially visible → Carrier I, Cruiser I and Destroyer I fully visible above the cue, including reserve counts. At 1920 the first row now fits fully. The 1366 frame and cue are unchanged. Existing Primor/Ordinian planet checks remain red, not unit rows or trade spending.
- `pax/tacticalStep-PRODUCTION-65d1a5d7__pax-random-seed1`, `official/productionGrant-8f01e9bc__official-mixed-seed2` and `official/pendingWindow-FLEET_POOL-productionGrant-f1531804__official-mixed-seed2`: reviewed the same three widths; more rows at 2560, grant controls still clear the hand. All 30 paired Production frames grew at 2560 (25 to 1065 px; five banner-constrained to 918–964 px); all 1920 and 1366 frame heights unchanged.

QA: app tsc, ESLint (production, game-shell and changed DS/map files), Vitest (133 files, 941 tests), build (chunk-size warning), `AUDIT_ONLY='productionGrant,PRODUCTION'` 30/30 passed, 120 shots. No new per-window reds: centred 24→24, not-covered 9→9, no-clipped-button 9→9, no-clipped-text 8→8. Catalogue byte-identical after restore. No backend changes or checks.

Opus shot check: OK (fuzz_reports/windows/shots/official/pendingStrategy-choose_speaker-6e0dbe86__official-mixed-seed2__1366.png, status-REDISTRIBUTE-e0c73c61__official-mixed-seed2__1366.png, status-SCORE_OBJECTIVES-7a446ea0__official-mixed-seed2__1366.png, pendingStrategy-tactical_action-76b05161__official-mixed-seed2__2560.png, tacticalStep-PRODUCTION-65d1a5d7__official-mixed-seed2__{1366,2560}.png, flows/transactionTables-c4e9b1ea__...-gw3-10__1366.png). Attempt 1 Production at 2560 showed one unit row under the cue with free height below; fixed in Attempt 2 (three rows). At 1366 the Production units sit under the More below cue (unchanged, acceptable at that size).
