---
id: T-0642
title: Look of the action panel and the activation bubble - one calm window that changes content smoothly from step to step
status: open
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
