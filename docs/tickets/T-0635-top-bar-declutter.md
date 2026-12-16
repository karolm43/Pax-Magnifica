---
id: T-0635
title: Top bar decluttered - short step trail, fewer chips, every function still reachable
status: open
owner: designer
scope: frontend
created: 2026-12-16
---

## Goal

The top bar during a game reads at a glance. Today it is cluttered: the step trail lists all four phases plus every
tactical step and its sub-steps, and next to it sit many separate chips and buttons (game tabs, seat badge, turn
status, live badge, PAX badge, invites, rules, bug report, God Mode). After this ticket the bar shows what a player
needs all the time (where we are in the round / in my tactical action, whose move it is) in a short, calm form, and
the rest is grouped or moved behind one control. Nothing is lost - every function stays reachable.

## Context

- User request 2026-12-16: "the top panel with the phases is clutter" - both the trail being too long and too many
  chips; the whole bar is the designer's to redo. Designer has full authority over the look (QUEUE block 87 notes);
  the problems and hard constraints below are binding.
- Director 2026-12-16 ("one panel that changes", `docs/UI_DECISIONS.md` (a)/(g) after T-0637): the action panel
  (T-0640..T-0642) shows the step title; the trail only shows position (phase, current step, sub-step) and marks
  steps the engine skipped as skipped - it is not a second title. The invasion window's own phase pill row goes away
  with T-0640, so the trail is the only place for invasion sub-steps.
- This ticket takes over the trail look from T-0582 (step 1 there is removed; T-0582 keeps the step box and the
  activation bubble).
- `frontend/src/layout/SiteHeader.tsx:15-27` renders `AppHeader` (`frontend/src/shared/ui/AppHeader.tsx:19`, height
  60 px `:11`, `:30`) with children:
  - `GamesBar` `:18` -> `frontend/src/layout/GamesBar.tsx:12` -> `HeaderMenu`
    (`frontend/src/domains/tabs/components/HeaderMenu.tsx:114`);
  - `WhoAmIBadge` `:20` -> `frontend/src/domains/network/WhoAmIBadge.tsx:34`;
  - `TurnStatusChip` `:22` -> `frontend/src/domains/network/TurnStatusChip.tsx:23`;
  - `TacticalTrail` `:23` -> `frontend/src/domains/game-shell/components/TacticalTrail/TacticalTrail.tsx:61`
    (phases `<ol aria-label="Phases">` `:83-98`, tactical steps `:99-140`; steps and sub-steps from `trailSteps.ts`
    `:55-81`, `:126-156`, `:175-210`; compact mode at <=1200 px `TacticalTrail.tsx:11-29`, `compactTrail`
    `trailSteps.ts:220-231`);
  - `LiveBadge` `:24` -> `frontend/src/domains/network/LiveBadge.tsx:8`;
  - children from `frontend/src/pages/GameMapPage.tsx:195-198`: `PaxBadge` and `HeaderGameControls`
    (`frontend/src/shared/ui/HeaderGameControls.tsx:31` - GodModeMenu host-only, InvitesButton, Rules link,
    BugReportButton); `MapHeaderSwitch.tsx:23-33` adds a toggle.
- Hard constraints: header height (`--app-header-height` 60 px, `frontend/src/styles/themeSharedTokens.css:29-32`) and
  `--map-viewport-top` unchanged; nothing covers the top bar; fits at 1280, 1366 and 1920 px; 12 px text floor
  (`frontend/src/styles/minFontSize.test.ts`); z-index only from `frontend/src/styles/zIndexVariables.css`; tests
  query by ARIA roles - the trail keeps `nav "Turn steps"` and the current step/sub-step stays readable by role;
  rule tooltips on trail steps stay. `docs/UI_DECISIONS.md` (a)-(f), especially (f) no jumping.
- Existing tests: `TacticalTrail/*.test.*`, `domains/network/*.test.*`, `shared/ui/*.test.*` - update a query only
  when the element really moved, never delete a behaviour check.
- Opus screenshot check closes the ticket.

## Steps

1. Shots before: a game in the action phase (my tactical action in movement and in invasion, and another player's
   turn) at 1280x720, 1366x768, 1920x1080 on :5273 (`npm run e2e` stack or dev server). List what clutters.
2. `TacticalTrail/**` - short trail: current phase and, during a tactical action, the current step with its
   sub-step; the full list available on demand (hover / focus / click), not always spread out.
3. `SiteHeader.tsx`, `HeaderGameControls.tsx`, `WhoAmIBadge.tsx`, `TurnStatusChip.tsx`, `LiveBadge.tsx`,
   `GameMapPage.tsx` (header children only) - group or merge the chips; rarely used actions (invites, rules, bug
   report, God Mode) behind one control; keep the turn status visible.
4. Shots after at the three widths in `## Result`, plus what was checked for (f).

## Done when

- The top bar shows phase / current step and turn status in a short form at 1280, 1366 and 1920 px; the full trail
  and every former chip/button is still reachable; header height unchanged.
- Existing tests green (queries updated only where an element moved); no text under 12 px.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/layout src/shared/ui src/domains/network src/domains/game-shell/components/TacticalTrail src/pages
npx vitest --run src/layout src/shared/ui src/domains/network src/domains/game-shell/components/TacticalTrail src/styles
```

## Out of scope

- The tactical step box and the activation bubble (T-0582); the map tab strip / `ResourceBar` under the header
  (T-0632 reviews it); what the wait reasons say (`waitReasons.ts`).
