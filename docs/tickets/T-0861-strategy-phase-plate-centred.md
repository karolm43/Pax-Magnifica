---
id: T-0861
title: Strategy phase overlay is centred on the screen
status: done
owner: designer
scope: frontend
created: 2026-12-21
---

## Goal

The floating "STRATEGY PHASE" box (title, Skip phase, player chips) sits in the horizontal centre of the screen
instead of being pushed right.

## Context

- User report 2026-12-21 with screenshot (2000 px wide: box centre ~1130 px).
- `frontend/src/domains/game-shell/components/StrategyCardTable/StrategyCardTable.module.css:20-35` `.overlay` uses
  `left: min(324px, 22%)` and `right: var(--activity-w, 0px)` and centres in that band (T-0712, `16563bf6`).
  Component `StrategyCardTable.tsx:133-187`, picker `StrategyCardPicker.tsx:201-349`, drag offset
  `StrategyCardTable.tsx:158-160`.
- Acceptance: centred on the viewport whenever it fits without covering the left column (`--slot-left-w`,
  `windowSlots.css:44`) or the open Activity rail; only when it would cover them it shifts just enough to clear.
  The card fan under it follows the same rule. Window layout rules (AGENTS.md "Window layout"): the reaction banner
  slot on top stays uncovered.

## Steps

1. Baseline shots 1920x1080, 1366x768, 2560x1440, Activity rail open and closed.
2. Centre the plate per the acceptance rule.
3. Update tests/E2E if they pin the inset.
4. After shots in `## Result`.

## Done when

- Plate centre = viewport centre (+-4 px) at 1920 and 2560 with the rail closed; no overlap with the left column or
  rail at 1366; tsc, eslint, vitest green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/StrategyCardTable
npx vitest --run src/domains/game-shell/components/StrategyCardTable
```

## Out of scope

- Strategy card art, pick logic.

## Result

- `StrategyCardTable.module.css` `.overlay`: flex row with `::before`/`::after` spacers of basis `max(0, rail - left column)` / `max(0, left column - rail)` (flex-shrink 1000), so the plate and the fan centre on the viewport and slide only as far as needed to clear the left column (`min(324px, 22vw)`) or the Activity rail; the top inset (banner slot) is unchanged.
- QA: tsc green; vitest StrategyCardTable 4/4 green.
- Skipped (FAST ticket, user request): screenshots at 1366/1920/2560, eslint (CSS only), new tests.

Closed without reviewer/ponytail passes or screenshots - user asked to skip them and ship the exe (2026-12-21).
