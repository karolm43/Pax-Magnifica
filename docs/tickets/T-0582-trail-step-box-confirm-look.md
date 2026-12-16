---
id: T-0582
title: Look of the step trail, the tactical step box and the activation confirm bubble
status: open
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

The three new tactical pieces read as one family in our design system: the top-bar trail is a slim, calm strip
(done steps dimmed with a tick, the current step bright with its sub-steps in a smaller line), the step box is
compact and sized to its content, and the activation bubble sits next to the hex with a small pointer, clear title
and the Activate button as the obvious primary action.

## Context

- Behaviour lands first: T-0579 (bubble), T-0580 (trail), T-0581 (step box). This ticket changes looks only.
- Reference (user decision 2026-12-14, "like tionline but in our style"): the reference trail is one line under the
  top bar, `1. Activation` ticked, `2. Movement` lit with sub-steps "Move ships" / "Space cannon offense", the rest
  muted, numbered labels in small caps, tooltips with the rule. Their decision prompt is a small banner with "Back
  (Esc)", a one-line title and a hint line; ship move shows "Fleet 0/3", "Capacity 0/0" counters.
- Files: `frontend/src/domains/game-shell/components/TacticalTrail/TacticalTrail.module.css`,
  `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.module.css`,
  `frontend/src/domains/map/components/ActivationConfirm.module.css`; tokens from `frontend/src/ds/` and
  `frontend/src/styles/`; z-index only from `frontend/src/styles/zIndexVariables.css`; 12 px text floor
  (`frontend/src/styles/minFontSize.test.ts`).
- Layout rules (AGENTS.md): nothing covers the top bar; header height (`--map-viewport-top`) must not change; the
  trail must fit next to `GamesBar` / `TurnStatusChip` at 1280, 1366 and 1920 px wide (collapse to "current step +
  sub-step" when there is no room).
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. `TacticalTrail.module.css` (+ class hooks in `TacticalTrail.tsx` only if needed) - strip look, narrow-width collapse.
2. `TacticalActionWindow.module.css` - compact step box, title line, footer buttons.
3. `ActivationConfirm.module.css` (+ class hooks in `ActivationConfirm.tsx` only if needed) - bubble with pointer,
   flips side near viewport edges.
4. Check by eye at 1280x720, 1366x768, 1920x1080 (dev server) and list what you saw in `## Result`.

## Done when

- The three pieces look finished at the three widths; existing tests stay green; no text under 12 px.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/TacticalTrail src/domains/game-shell/components/TacticalActionWindow src/domains/map/components
npx vitest --run src/domains/game-shell/components/TacticalTrail src/domains/game-shell/components/TacticalActionWindow src/domains/map src/styles
```

## Out of scope

- Behaviour, step bodies (movement, space cannon, invasion, production, battle windows), the header layout outside
  the trail.
