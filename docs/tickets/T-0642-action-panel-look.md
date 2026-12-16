---
id: T-0642
title: Look of the action panel and the activation bubble - one calm window that changes content smoothly from step to step
status: done
owner: designer
scope: frontend
created: 2026-12-16
---

## Goal

The tactical action feels like one continuous thing: the activation bubble at the hex leads into the action panel,
and the panel stays in its place while its content changes from movement to space cannon, invasion and production
with a short, calm transition (no jump, no flash, no window closing and another opening elsewhere). The battle scene
opens from the panel and returns to it. The panel is compact where the step is small (movement) and grows smoothly
where it needs room (invasion, production) without moving its anchor. Step name appears once; the trail in the top
bar only shows where we are.

## Context

- User decisions 2026-12-16: "one panel that changes"; fluid, pleasant, pretty, readable UI; steps with nothing to
  decide are skipped (`docs/UI_DECISIONS.md` (a), (g) after T-0637). Designer has full authority over the look
  (QUEUE block 87 notes); problems and hard constraints are binding.
- Merges the earlier designer tickets T-0582 (step box + activation bubble look) and T-0566 (invasion scene look,
  SC-05, SC-06, AG-28 in `docs/audit/2026-12-14/SHELL_REVIEW.md:80-81,120`) - both closed as superseded.
- Behaviour lands first: T-0639 (no non-decision clicks), T-0640 (invasion body), T-0641 (production body).
- Files: `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.module.css`
  (+ class hooks in `TacticalActionWindow.tsx`, `TacticalActionPanel.tsx`), the bodies' CSS modules
  (`MovementStepPanel`, `SpaceCannonStepPanel`, `invasion/InvasionPanelBody`, `production/ProductionPanelBody`),
  `frontend/src/domains/map/components/ActivationConfirm.module.css`.
- Earlier reference (user decision 2026-12-14, "like tionline but in our style"): a small decision banner with
  "Back (Esc)", one-line title, hint line; ship move shows "Fleet 0/3", "Capacity 0/0" counters.
- The trail (`TacticalTrail/`) is restyled in T-0635 - the panel and the trail must read as one family; skipped
  steps are visibly skipped in the trail, not in the panel.
- Hard constraints: nothing covers the top bar or the reaction banner slot; the panel respects `--hand-dock-clear`
  and `--hud-right-w` (bottom zone, T-0636) and the feed rail width (T-0586); z-index only from
  `zIndexVariables.css`; 12 px floor; `prefers-reduced-motion` turns the transition into an instant swap; map picks
  stay clickable (the panel never covers the active system or its planets - step aside like T-0497 if needed);
  `docs/UI_DECISIONS.md` (f).
- Style: `frontend/src/ds/STYLE.md` (designer's own, T-0633).
- Opus screenshot check closes the ticket, on the T-0638 per-step shots.

- **Regression to fix first (orchestrator 2026-12-16, user decision: T-0641 committed with it):** at 1366 the tactical production body makes the action panel so wide that the hand dock collapses to a vertical strip mid-screen (`--hud-left-w`), and the order box overlaps the fleet-pool section (`fuzz_reports/windows/shots/official/tacticalStep-PRODUCTION-65d1a5d7__official-random-seed1__1366.png`); a granted production (Construction / Warfare secondary) renders as an ~80 px strip bottom-left under the dock with its finish controls out of sight (`productionGrant-8f01e9bc__official-random-seed1__1366.png`). Done when: both shots at 1366 and 1920 show the full production body, a dock of normal width and every control reachable.

## Steps

1. Shots before: `npm run e2e:flow` (T-0638) at 1366x768 and 1920x1080, plus a reaction banner over the invasion.
2. Panel frame: header (step title once, system name), body, one footer row; size per step without moving the anchor;
   content transition between steps.
3. Step bodies: movement (route, counters), space cannon, invasion (target header, unit chips, roll buttons),
   production (grid, cost, payment) - one family of chips and buttons.
4. Activation bubble: pointer to the hex, title, Activate as the obvious primary, flips near viewport edges.
5. Shots after: `npm run e2e:flow` at both widths; the position assertion stays green; list what was checked for
   (f) in `## Result`.

## Done when

- The whole tactical action reads as one window changing content; no jump between steps (position assertion green);
  SC-05, SC-06, AG-28 gone; existing tests green; no text under 12 px.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/TacticalActionWindow src/domains/invasion src/domains/production src/domains/map/components
npx vitest --run src/domains/game-shell/components/TacticalActionWindow src/domains/invasion src/domains/production src/domains/map src/styles
npm run e2e:flow
```

## Out of scope

- Behaviour and step logic, the battle scene (T-0567), the top bar and trail (T-0635), the bottom zone (T-0636).

## Progress

- Located the width feedback (`TacticalActionWindow.tsx:65`, `BottomHandDock.module.css:35`) and unreserved sticky order (`ProductionPanelBody.tsx:784`). Grant uses the same frame but not the tactical HUD reservation (`ProductionOverlay.tsx:98`). Next: isolated before shots, then separate order from scrolling content and constrain both frames.
- Split planning from the cost/action row (`ProductionPanelBody.tsx:469,855`); laptop production now uses normal panel width, grants sit beside expanded guidance and above the measured hand (`TacticalActionWindow.module.css:35`). Next: run both regression saves on isolated audit ports, finish step surfaces and bubble.
- Added fixed step heights and reduced-motion swap, bubble edge flip (`ActivationConfirm.tsx:155`), shared chip surfaces and compact paired force rows (`InvasionOverlay.module.css:293`). Added role checks for the tip and production scroll boundary. Regression saves shot; before-flow at 1366 reached combat then timed out waiting for Assign hits (`tactical-flow.e2e.ts:278`). Next: isolated post-flow, inspect crops, type/lint/tests.
- Before 1920 showed a 426px anchor shift after combat as guidance folded (`hudRoom.ts:30`). Changed the tall layout to stand alongside it; laptop reserves the folded header (`TacticalActionWindow.module.css:10,46`). Initial audit 12 passed but captured loading text at 1920. Next: capture settled production, invasion reaction and run frontend QA.
- tsc and ESLint clean, Vitest 1195/1197: restored the auto-fill grid and scroll floor guarded by `ProductionPanelBody.test.tsx:190` and `InvasionPlanetCard.test.tsx:214`. Moved planet heading before orbit and retained the fixed animation floor (`InvasionFx.tsx:58`). Next: recheck the two failures, final shot validation.
- Both affected suites passed (18/18); flow passed all widths with zero anchor delta (`flowBudget.ts`, isolated config). Settled audit showed clipped long titles: reserved two lines in `TacticalActionWindow.module.css:79`. Its detector chooses first non-chrome action even below catalogue fold (`windows.audit.ts:364`); next verify real finish hit target and scrolled controls. Both reaction saves report 422 (retired PAX 1.0); check the banner slot via a measured-clearance stress shot instead.
- Final production audits green at all sizes. Trial clicks before/after scrolling and every enabled catalogue button centre passed (8 grant, 14 tactical); invasion starts at 232px for a 220px banner slot. Ready for screenshot review.

- Attempt 2: isolated landing controls and planet scroll in `InvasionPanelBody.module.css:77` and `TacticalActionWindow.module.css:193`; scoped short-screen stage collapse to tactical landing (`InvasionOverlay.module.css:840`), restored component stage shrink. Next: three flow shots with full-visibility checks and frontend QA.

- Fullscreen check: `InvasionOverlay.tsx:338` renders a distinct component dialog, sharing only planet cards. Next: exercise that branch with a browser-only component fixture based on the official COMMIT save, without changing server state or rules.

- TypeScript, ESLint and 906/906 tests green. The fullscreen probe showed clipped bottom controls at 720px, so compacted short component cards with steppers too (`InvasionOverlay.module.css:852`). Next: verify every All here/Clear button in that dialog and retry any cold-boot flow timeout (`tactical-flow.e2e.ts:430`).

- Component landing dialog verified at all widths, with All here / Clear and Continue fully visible. First flow pass had two cold boot timeouts and one invalidated stylesheet during live CSS editing; rerunning serially without concurrent edits, with a longer startup allowance. Landing list fills available height (`InvasionPanelBody.module.css:78`).

## Result

- `game-shell/components/TacticalActionWindow/TacticalActionWindow.{tsx,module.css}`, movement rules in `GameStatePanel.module.css`, `SpaceCannonStepPanel.module.css`: stable frame and width, height transition and reduced-motion swap, shared heading, one cannon title. `invasion/{InvasionPanelBody,InvasionOverlay}.module.css`: target heading above orbit, compact paired forces, selected units and banner clearance.
- `production/ProductionPanelBody.{tsx,module.css,test.tsx}`: catalogue including Order scrolls separately from cost/finish. Granted frame clears the hand beside the phase plate. `map/components/ActivationConfirm.{tsx,module.css,test.tsx}`: hex pointer, edge flip, full-width Activate. No rules, click budget or assets changed.
- QA: tsc and ESLint clean, diff check clean. Requested Vitest folders: 1195/1197 initially, both CSS contract failures fixed, both affected files rerun 18/18 green. No build (no import, asset or config changes), no backend QA.
- `npm run e2e:flow` via temporary isolated Playwright copies (8142/5342 before, 8144/5344 after; viewport/shot path, bubble capture and timeout overrides). After: 3/3 passed, click budgets intact, non-battle movement 0px at (20,164) on 1280/1366 and (332,116) on 1920. Before: partial 1366 combat timeout and 1920 anchor failure. Final header wrapping/force-row CSS followed flow capture; production and bombardment re-shot with the audit on 8143/5343.
- Shots under `frontend/fuzz_reports/642/`: `before/{1366,1920}/`, `after/{1280,1366,1920}/{bubble,02-move-ships,03-space-cannon-offense,05-invasion-bombardment,06-invasion-commit,11-production}.png`. Final audit `final/official/{productionGrant-8f01e9bc,tacticalStep-PRODUCTION-65d1a5d7}__official-random-seed1__{1280,1366,1920}{,-order}.png` (all six production sidecars green), `final/official/activeInvasion-BOMBARDMENT-e867ed05__official-mixed-seed2__{1280,1366,1920}{,-slot}.png`.
- (f) Checked dock width, two-line titles, order/capacity separation, pinned finish, aligned chips and counters, centred orbit, visible map picks and stable return from combat. All three final audit scenarios passed; invasion sidecars still expect the retired fullscreen selector. Real invasion reaction unavailable: both PAX 1.0 saves rejected by 1.1. `-slot` tests CSS clearance only, not a live reaction. Orchestrator: review shots and consider refreshing that audit selector/fixture separately.

### Attempt 2

- `InvasionPanelBody.tsx`, its test and CSS, `TacticalActionWindow.module.css`: grouped the unit picker with Land, above a fresh scrolling target list. `InvasionOverlay.module.css`: show each card's landing controls before its forces, collapse landing art at heights up to 900px and restore fullscreen stage shrink. Updated the stage comment.
- tsc and ESLint clean; requested Vitest folders 131 files, 906 tests passed. No backend or build changes. Playwright on 8146/5346 passed all three flow runs with unchanged click budgets and anchor positions. Added temporary full-visibility checks for the picker, Land and the first planet's stepper, All here and Clear; restored the spec after capture.
- Fullscreen check on 8147/5347: browser-only fixture using the official random COMMIT save with the non-trivial component branch selected. All here, Clear and Continue fully visible at each width. No backend edits or fixture retained.
- Checked `frontend/fuzz_reports/642/attempt2/{1280,1366,1920}/` shots `05-invasion-bombardment.png` through `10-invasion-close.png`, `11-production.png` and `component.png`. At both laptop sizes the first unit row and actions are fully visible without scrolling; no cut planet in Commit. Production still has a visible finish row and normal hand.

Opus shot check: OK (frontend/fuzz_reports/642/after/1366/11-production.png, after/1366/bubble.png, after/1920/02-move-ships.png, attempt2/{1280,1366,1920}/06-invasion-commit.png); attempt 1 invasion commit at 1366 was clipped by the empty stage, fixed in attempt 2.
