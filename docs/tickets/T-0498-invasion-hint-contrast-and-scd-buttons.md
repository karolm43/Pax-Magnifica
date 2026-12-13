---
id: T-0498
title: Invasion window - readable hint over planet art, Space Cannon Defense buttons always reachable
status: open
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

The invasion hint line is readable over the planet art (F), and with many defenders (19 in the sweep) the Space
Cannon Defense buttons Auto / Fire / Don't fire stay on screen and clickable (S2).

## Context

- Findings: `docs/audit/2026-12-13/WINDOWS_VERIFY.md` F (`official/activeInvasion-BOMBARDMENT-e867ed05__official-combat-seed3__1366.png`),
  S2 (`pax/activeInvasion-SPACE_CANNON_DEFENSE-4b5ff9f1__pax-combat-seed17__1366.png`).
- F: `frontend/src/domains/invasion/InvasionOverlay.tsx:380-382` `<p className={styles.hint}>`;
  `InvasionOverlay.module.css:161-166` `.hint` (no background), art `:23-46`.
- S2: `frontend/src/domains/invasion/InvasionPlanetCard.tsx:445-474` (defenders mapped to `GroundToken` + structure
  chips), footer buttons `:678-721`; tokens `InvasionOverlay.module.css:328-338` (46x52), `.side` `:283-289`
  (min-height only), `.planet` `:187-195,201-208` (`overflow: hidden`, clip-path). Group identical units into a
  count badge (as the battle window does) or scroll the defender list; footer sticky.
- Helper: `expandForces` in `frontend/src/domains/invasion/invasionUi.tsx`.
- Tests: `frontend/src/domains/invasion/invasionStage.test.ts` only; no component test.

## Steps

1. `InvasionOverlay.module.css` - hint gets a scrim / text shadow meeting contrast.
2. `InvasionPlanetCard.tsx` / `InvasionOverlay.module.css` - defenders grouped by type with counts (or capped list
   that scrolls); footer buttons never pushed out.
3. `+frontend/src/domains/invasion/InvasionPlanetCard.test.tsx` - 19 defenders render as grouped counts and the
   Fire / Don't fire buttons are in the document and enabled.
4. Visual check with the F and S2 saves at 1366; shot paths in `## Result`.

## Done when

- F and S2 gone in the step-4 shots; test of step 3 green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/invasion
npx vitest --run src/domains/invasion
```

## Out of scope

- Battle window (T-0494); invasion rules or backend.
