---
id: T-0784
title: Battle window and hand dock - no empty fields on the left and right
status: done
owner: designer
scope: frontend
created: 2026-12-19
---

## Goal

During a battle the battle window and the hand dock under it use the width they are given: no empty fields on the
left and right. User (2026-12-19, Polish): "mam chyba problem z panelami bitwy i ręką pod nią, są puste pola po lewej
i prawej".

## Context

- Battle window: `frontend/src/domains/combat/**` (BattleOverlay) on `FullscreenWindow`; hand dock: the hand dock
  component under it.
- **User decision 2026-12-20 (Polish): NO screenshots, no pixel hunting** ("builder się męczył na 3 px odstępach,
  nie ma sensu"). One pass from reading the CSS (widths, max-widths, margins, centring of the battle panels and the
  hand dock); the user checks it in the game. Do not iterate on 1-3 px differences.
- Window layout rules (AGENTS.md): slots from `windowSlots.css`, nothing covers the top bar.

## Steps

1. Find in the CSS what leaves empty side fields (fixed max-width, asymmetric margins, a column that does not grow)
   and write it in 2-3 lines in `## Result`.
2. Let the battle panels and the hand dock fill the free width (or centre them as one block with even margins)
   without covering the Activity rail.

## Done when

- The cause and the fix are named in `## Result`; QA below green.
- No screenshots, no e2e runs; the user reviews in the game.
- No behaviour, request or label change.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/combat
npx vitest --run src/domains/combat src/styles
```

## Out of scope

- Backend; game logic.
- `frontend/e2e/visual/**` (T-0748), `frontend/src/domains/exploration/**` (T-0775).
- `frontend/src/styles/windowSlots.css` only if the fix needs it - say why in Result.

## Result

**Cause.** The battle scene (`BattleOverlay.module.css:14-24`) fills the screen with a ~12-28 px side inset and
reserves a full-width band of `--hand-dock-clear + 10px` at the bottom for the hand. The hand dock under a
keeps-hand scene (`BottomHandDock.module.css`, `body:has([data-keeps-hand]) .dock`) still used the map formula
`--dock-w: min(880px, ...)` centred, so on any screen wider than ~930 px the band showed empty dark fields left and
right of an 880 px tray. The battle field itself already fills its width (`.field` grid `1fr | centre | 1fr`,
fleets centre in their halves) - no change there.

**Fix.** Under a keeps-hand scene (battle, invasion) the dock now spans the scene frame edge to edge:
`--scene-side: clamp(12px, calc(1.4vw / var(--ui-scale)), 28px)` (the same inset as the battle/invasion `.overlay`
padding), `--dock-w: calc(100% - 2 * var(--scene-side))`, `left: var(--scene-side)`. Hand + battle read as one
block with even margins. The Activity rail is not visible under fullscreen scenes (`activityRailWidth()` returns 0
with `[data-fullscreen-overlay]`), so nothing is covered. Cards stay centred in the wider fan (`justify-content:
safe center`); the header already spreads tabs/tools with `space-between` in this mode. No behaviour, request,
label or z-index change; `windowSlots.css` untouched.

**Files.**
- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.module.css` - keeps-hand dock override.
- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.test.tsx` - CSS guard (T-0784 test).

**QA (frontend/).**
- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint src/domains/battle src/domains/game-shell/components/BottomHandDock` - exit 0.
- `npx vitest --run src/domains/battle src/domains/game-shell/components/BottomHandDock src/domains/game-shell/components/TurnControls src/styles`
  - Test Files 78 passed (78), Tests 670 passed (670).

**Skipped.** Screenshots and e2e (user decision 2026-12-20); backend QA (frontend-only).

**For the orchestrator.** The ticket names `domains/combat/**`; the battle window lives in `domains/battle/**`
(not edited). The change also widens the hand under the invasion scene (same `data-keeps-hand`, same frame inset) -
intended, same defect there.

### Attempt 2

Ponytail Review fixes:
1. MUST mobile overflow: the keeps-hand rule now also sets `width: var(--dock-w)`, so `.mobile .dock { width: 100% }`
   no longer wins width next to `left: <inset>`.
2. SHOULD shared inset: new ds token `--ds-scene-side: clamp(12px, calc(1.4vw / var(--ui-scale)), 28px)` in
   `frontend/src/ds/tokens.css` (Space section, next to `--ds-hud-gap`); used by `BattleOverlay.module.css` `.overlay`
   padding, `InvasionOverlay.module.css` `.overlay` padding and `.backdrop` inset, and the dock rule. Same computed
   values as before.
3. SHOULD: dead `--dock-left-min` / `--dock-right-clear` / `--dock-side` assignments removed from the keeps-hand rule
   (only the map-mode formulas read them, and `--dock-w` / `left` are overridden directly).
4. NIT: `not.toContain("880px")` removed; the test now asserts the token, `width: var(--dock-w)`, and the battle +
   invasion padding/inset use the token.

Files: `ds/tokens.css`, `domains/battle/BattleOverlay.module.css`, `domains/invasion/InvasionOverlay.module.css`,
`BottomHandDock/BottomHandDock.module.css`, `BottomHandDock/BottomHandDock.test.tsx`.

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint` on the changed test file - exit 0 (CSS files are not linted by eslint).
- `npx vitest --run src/domains/battle src/domains/invasion src/domains/game-shell/components/BottomHandDock src/domains/game-shell/components/TurnControls src/ds src/styles`
  - 94/96 files, 766/768 tests passed. The 2 failures were `src/styles/minFontSize.test.ts` and
  `src/domains/battle/manoeuvres.test.ts > patrols` (load timing in a 105 s parallel run: 6.3 s and 20 s). Run alone
  both pass: `npx vitest --run src/styles/minFontSize.test.ts src/domains/battle/manoeuvres.test.ts` - 2 files, 30
  tests passed. Neither one reads the changed rules (the token holds no font size, and no animation changed).
