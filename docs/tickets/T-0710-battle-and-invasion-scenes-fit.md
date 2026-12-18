---
id: T-0710
title: Designer - battle and invasion scenes keep their actions reachable at 1366 and 2560 (T-0574 O1, S2, N3)
status: open
owner: designer
scope: frontend
created: 2026-12-18
---

## Goal

In the battle and invasion scenes, the player can always see and press the step's main action without hunting
under a "More below" cue. At 1366x768 the battle centre column shows the current step, its buttons and the Victory
summary. At 2560x1440, Space Cannon Defense shows Fire / Don't fire with one defender. A Capacity / Fleet pool
modal over a battle sits cleanly over the scene.

## Context

- Report `docs/audit/2026-12-15/WINDOWS_VERIFY.md`:
  - **O1 (high, 1366)**: the battle centre column is too short. Primary step content and buttons sit under the cue,
    the sticky assign-hits box covers the step tracker, and the Victory title and summary are cut. 9 shots are listed
    in the report row. The same keys are clean at 2560.
  - **S2 (high, 2560, regression)**: `flows/activeInvasion-SPACE_CANNON_DEFENSE-4b5ff9f1__...-gw3-22__2560.png`,
    `no-clipped-button` "Fire" / "Don't fire" cut. T-0498 fixed it (`docs/tickets/T-0498-invasion-hint-contrast-and-scd-buttons.md`
    Result). Later rewrites changed the planet card grid and are the likely cause: `910d5779` (`.sides` floor 104 ->
    60 px) and `eae9da64` (fixed `.planet` grid rows with a 92 px footer, `overflow:auto`, the
    `@container (height < 470px)` rules). Files: `frontend/src/domains/invasion/InvasionPlanetCard.tsx:743-787`,
    `frontend/src/domains/invasion/InvasionOverlay.module.css:157-169,237-248,421-430,834-913`.
  - **N3 (low, 2560)**: a Capacity / Fleet pool modal over an open battle sits on the centre column and leaves a
    sliced "Your move" line above it (`official/pendingWindow-CAPACITY-reactionPause-combat.won.after-f602d79d__official-combat-seed17__2560.png`,
    `pax/pendingWindow-FLEET_POOL-reactionPause-combat.end-de0c2d89__pax-mixed-seed30__2560.png`).
- Battle layout: `frontend/src/domains/battle/BattleOverlay.module.css` `.field` `:170-181`, `.center`
  `:1453-1478`, low-height media `:1947-2001`, sticky `.actionCard[data-assign]` `:4595-4605`, `.closeBar`
  `:4573-4585`, `.cueDock` `:4612-4624`; `frontend/src/domains/battle/BattleCenter.tsx:357-370,581-638,680-706`.
  At 1366x768 the UI scale is 0.85 (floor), so the layout viewport is about 1607x904.
- Layout contract tests that must stay meaningful: `frontend/src/domains/battle/battleCenterLayout.test.tsx`
  (`:183-331`), `frontend/src/domains/invasion/InvasionPlanetCard.test.tsx:201-230`. The T-0498 test `:221` passes
  with the regression. Tighten it so it would have caught S2, for example by asserting the footer row can never be
  squeezed by the sides.
- Constraints: `docs/UI_DECISIONS.md` (scene under the top bar and the banner slot), `frontend/src/ds/STYLE.md`,
  12 px floor, stacking only from `frontend/src/styles/zIndexVariables.css`, ARIA-role tests. 2560 is the primary
  viewport, and 1920 and 1366 must not regress.
- Designer authority (QUEUE.md): look and layout only. `--hand-dock-clear` is fixed by T-0708 (builder); do not
  rewrite the hook.
- LORE-1 freeze: never touch `frontend/src/entities/lore/**`.

## Steps

1. Baseline: the narrowed sweep on the O1, S2 and N3 keys (QA). Look at 1366, 1920 and 2560.
2. Layout fixes in the battle scene (O1), the invasion planet card (S2) and the modal-over-scene placement (N3).
3. Tighten the layout contract tests so they guard O1 and S2, and update selectors you touch.
4. Run the same narrowed sweep again. List the before and after shots in `## Result` with the `no-clipped-button` /
   `not-covered` verdicts.

## Done when

- O1 keys at 1366: the active step's buttons and the Victory summary are visible without scrolling, or reachable
  with a cue that does not cover them. The assign-hits box does not cover the step tracker.
- S2 key at 2560: Fire and Don't fire are fully inside the window (`no-clipped-button` green). 1366 and 1920 stay
  green.
- N3 keys: no sliced line of the battle shows above the modal.
- tsc, eslint, vitest (battle + invasion) and the build are green. The user reviews the 2560 and 1366 shots.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle src/domains/invasion src/domains/map/components
npx vitest --run src/domains/battle src/domains/invasion src/domains/map
npm run build
$env:AUDIT_ONLY="activeCombat,COMBAT_RETREAT,COMBAT_ASSIGN_HITS,combat.won,combat.start,combat.end,combat.round.start,4b5ff9f1,f602d79d,de0c2d89"; npx playwright test -c e2e/audit/playwright.audit.config.ts windows.audit.ts
```

Back up `fuzz_reports/windows/shots/catalogue.json` before narrowed runs and restore it after.

## Out of scope

- Battle logic, dice, hit assignment rules.
- `useHandDockClear` (T-0708).
- `frontend/src/entities/lore/**`.
