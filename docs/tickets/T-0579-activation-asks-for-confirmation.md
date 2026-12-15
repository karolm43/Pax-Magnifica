---
id: T-0579
title: Activating a system asks for confirmation on every path (map click, token drag, tile menu)
status: done
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

On my turn, whichever way I start an activation - left-click a legal system, drag my command token onto it, or pick
"Activate system" (active-mode click) - a small confirm bubble appears at that hex: "Activate Saudor (NE3c)?" with
"Places 1 command token from your tactic pool." and two buttons, **Activate** (Enter) and **Cancel** (Esc). Nothing
is sent to the server until I press Activate. Cancel (or a click outside) leaves the board untouched; a dragged token
glides back home. A left click on a legal system goes straight to the bubble (no menu in between), and the bubble
also offers "System details".

## Context

- User decision 2026-12-14 (reference UI asks "are you sure" after the click; ours must do the same, drag included).
  Recorded in `AGENTS.md` by T-0578.
- Three paths call `activateSystem` directly today:
  - Active-mode click: `MapTile.tsx:176` `pickActivateTile(position)` -> `appStore.ts:590-592` sets
    `activateRequest` -> effect `TurnControls.tsx:236-250` calls `activateSystem(position)` (`:242`).
  - Token drag: `frontend/src/domains/map/components/hooks/useTokenDrag.ts:89-115` - legal drop calls
    `activateSystem(position)` at `:100`, the token waits at the hex (`useTokenLanding`) until the state arrives;
    refusal glides home (`:109-113`).
  - Tile menu: `MapTile.tsx:166-178` left click opens `tileMenu` (`ContextMenu`, rendered `:317-322` at
    `tileMenu.position`); item "Activate system" `:196-205` calls `activateSystem` at `:204`. The Il Na Viroset label
    (`:188-201`, "Activate again ... your turn ends") must survive as the bubble's text in that case.
- Legality: `frontend/src/domains/map/useCanActivateSystem.ts:53-61` (`canActivateNow:15-34`,
  `isActivationTarget:48-51`).
- Window layout rule (AGENTS.md): no window covers the top bar (`--map-viewport-top`); z-index only from
  `frontend/src/styles/zIndexVariables.css`.
- Tutorial: `TUTORIAL_TARGETS.activateSystem` (`TurnControls.tsx:570`); grep `frontend/src/domains/tutorial` for
  copy that says a click activates at once and add "then confirm".
- No rules change (R19 activation is unchanged; only the UI asks first).

## Steps

1. `frontend/src/state/appStore.ts` - add `activationAsk: { position: string; x: number | null; y: number | null } | null`,
   `askActivation(position, point?) => Promise<boolean>` (stores a resolver; resolves `true` on Activate, `false` on
   Cancel/close; a new ask resolves the previous one `false`) and `answerActivation(ok: boolean)`.
   `pickActivateTile(position, point?)` passes the point through to `activateRequest`.
2. `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx:236-250` - the effect calls
   `askActivation(position, point)` and activates only when it resolves `true`.
3. `frontend/src/domains/map/components/hooks/useTokenDrag.ts:98-114` - on a legal drop keep the token landed at the
   hex, `await askActivation(position, {x: e.clientX, y: e.clientY})`; `false` -> clear landing + `glideHome`;
   `true` -> the existing `activateSystem(...).then(...)` branch unchanged.
4. `frontend/src/domains/map/components/MapTile.tsx` - (a) `:176` pass the click point to `pickActivateTile`;
   (b) `:178` when the viewer may activate this tile now (`useCanActivateSystem` target check) a left click calls
   `askActivation(position, point)` instead of opening `tileMenu`; other tiles keep the menu; (c) `:204` the menu item
   also goes through `askActivation`.
5. `+frontend/src/domains/map/components/ActivationConfirm.tsx` - mounted once; reads `activationAsk`; `role="dialog"`,
   `aria-label="Activate system"`; positioned at the point, clamped inside the viewport and below
   `--map-viewport-top` (no point -> centred under the top bar); text from the system name (`getTileById`) + position,
   the Il Na Viroset variant text when it applies; buttons Activate / Cancel / "System details"
   (`openSystemDossier`); Enter / Esc; outside click = Cancel; closes itself if the target stops being legal.
   Plain styles in `+frontend/src/domains/map/components/ActivationConfirm.module.css` (T-0582 polishes the look).
6. `frontend/src/domains/game-shell/components/layouts/PannableMapView.tsx:314` - mount `ActivationConfirm` next to
   `TacticalActionWindow`.
7. Tests: `+frontend/src/domains/map/components/ActivationConfirm.test.tsx` (dialog shows system name; Enter/Activate
   resolves true; Esc/Cancel/outside resolves false and never calls `activateSystem`);
   `frontend/src/domains/map/components/hooks/useTokenDrag.test.tsx` (drop asks first; `false` -> no `activateSystem`,
   token glides home; `true` -> called once with the position - update the `:86` expectation).

## Done when

- No path calls the activation endpoint without a confirmed bubble; tests above green; new tests red on HEAD.
- God-Mode, bots and the engine are untouched.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/state src/domains/map src/domains/game-shell/components/TurnControls src/domains/game-shell/components/layouts
npx vitest --run src/domains/map src/domains/game-shell/components/TurnControls src/state
```

## Out of scope

- Backend, the tactical window (T-0581), the step trail (T-0580), visual polish (T-0582).

## Result

### Changed files

- `frontend/src/state/appStore.ts` — `activationAsk`, `askActivation(position, point?)`, `answerActivation(ok)`, `ActivationAsk` type; `activateRequest` now carries the click point; `pickActivateTile(position, point?)`.
- `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx` — active-mode effect now asks first and activates only on `true`; ref guard makes the request idempotent under StrictMode double mount.
- `frontend/src/domains/map/components/hooks/useTokenDrag.ts` — legal drop lands the token and awaits `askActivation(position, {x, y})`; Cancel clears the landing and glides home; Activate runs the existing `activateSystem` branch.
- `frontend/src/domains/map/components/MapTile.tsx` — direct click on a legal target opens the bubble (point passed), active-mode click passes the click point, and the tile-menu "Activate system" item goes through `askActivation`.
- `frontend/src/domains/map/components/ActivationConfirm.tsx` (+ `.module.css`) — mounted-once `role="dialog"` bubble with system label, command-token text / Il Na Viroset text, Activate / Cancel / System details, Enter / Esc, outside click, viewport clamping below `--map-viewport-top`, auto-close when the target stops being legal.
- `frontend/src/domains/game-shell/components/layouts/PannableMapView.tsx` — mounts `ActivationConfirm` next to `TacticalActionWindow`.
- `frontend/src/domains/map/components/ActivationConfirm.test.tsx` — tests for system name, Enter/Activate true, Esc/Cancel/outside false (no `activateSystem`), details, Il Na Viroset text, legality auto-close, replacing ask, point passthrough.
- `frontend/src/domains/map/components/hooks/useTokenDrag.test.tsx` — drop asks first; Cancel sends nothing and glides home; confirmed drop calls `activateSystem("101")` once; refusal path updated.
- `frontend/src/domains/tutorial/{tutorialContent.ts,tourSteps.ts,coachHint.ts,guides/tacticalAction.ts,microHelps.ts}` — copy now says to confirm the bubble (ticket Context instruction).

### QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
# TypeScript: No errors found
npx eslint src/state src/domains/map src/domains/game-shell/components/TurnControls src/domains/game-shell/components/layouts src/domains/tutorial
# ESLint: No issues found
npx vitest --run src/domains/map src/domains/game-shell/components/TurnControls src/state
# PASS (303) FAIL (0)
npx vitest --run src/domains/tutorial
# 17 files / 182 tests passed
```

Skipped: frontend build / e2e (no asset/import/Vite change, out of scope).

### Anti-vacuity

1. Temporarily disabled `askActivation` in `appStore.ts` (returned `Promise.resolve(false)` without setting `activationAsk`), ran `ActivationConfirm.test.tsx` + `useTokenDrag.test.tsx`: 11 failed, e.g. `ActivationConfirm.test.tsx:74` `expect(box).not.toBeNull()` ("expected null not to be null") and `useTokenDrag.test.tsx:90` `expect(...activationAsk).toEqual({ position: "101", x: 200, y: 200 })` ("expected null to deeply equal ..."). Restored.
2. Temporarily made `cancel` in `ActivationConfirm.tsx` answer `true`, also skipped the ask in `useTokenDrag.ts` (activated directly): 5 failed — Esc/Cancel/outside `expect(mocks.activateSystem).not.toHaveBeenCalled()` ("called 1 times"), `useTokenDrag.test.tsx:90` (`activationAsk` null), and "Cancel on the bubble sends nothing" (`activateSystem` called 1 times). Restored; both suites green again (18 passed).

### Attempt 2

Reviewer blockers/nits addressed:

- **BLOCKER (all paths activate on `true`)**: added central `frontend/src/domains/map/useConfirmAndActivate.ts` hook (`confirmAndActivate(position, point?)` asks first and awaits `activateSystem` only on `true`; rejects propagate to callers). Used by `MapTile` (direct click + tile-menu item), `useTokenDrag`, and `TurnControls` active-mode effect. Map click and tile-menu now call `activateSystem` once on Activate.
- **MapTile tests by role**: new `frontend/src/domains/map/components/MapTile.activation.test.tsx` — click -> bubble -> Activate calls `activateSystem` once; Cancel calls nothing; tile menu item -> bubble -> Activate calls once; Cancel calls nothing; unmounting the requesting tile cancels its pending ask; activate-mode illegal click shows notice reason.
- **SHOULD_FIX (clear pending ask on game change / requester unmount)**: `appStore.cancelActivationAsk()` settles the resolver `false` and clears `activationAsk`; `ActivationConfirm` now takes `gameId` (passed from `PannableMapView`) and cancels on mount/gameId change/unmount; `useConfirmAndActivate` cancels only its own still-pending ask on unmount. Tests: ActivationConfirm game switch + unmount, MapTile unmount, useTokenDrag pool unmount (stale confirm never posts).
- **NITs**: activate-mode illegal click now calls `setNotice(reason, "error")` (own token / not now / generic) and opens no bubble; `ActivationConfirm` closes on wheel zoom (`wheel` with Ctrl/Meta and `zoomLevel` change) and restores focus to the previously focused element on close (Activate focused on open). Tests for all three in `ActivationConfirm.test.tsx` / `MapTile.activation.test.tsx`.

Attempt 2 QA:

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
# TypeScript: No errors found
npx eslint src/state src/domains/map src/domains/game-shell/components/TurnControls src/domains/game-shell/components/layouts src/domains/tutorial
# ESLint: No issues found
npx vitest --run src/domains/map src/domains/game-shell/components/TurnControls src/state src/domains/tutorial
# 65 files / 496 tests passed
```

Attempt 2 anti-vacuity:

- Replaced `MapTile`'s `confirmAndActivate` calls with the old ask-only calls: `MapTile.activation.test.tsx` 3 failed (`expected "spy" to be called once with arguments: [ 'NE3c' ]` for direct click and tile menu; unmount test `activationAsk` not null). Restored.
- Disabled `cancelActivationAsk` on game change/unmount in `ActivationConfirm` and the unmount cleanup in `useConfirmAndActivate`: 4 failed (game switch, ActivationConfirm unmount, MapTile unmount, pool unmount). Restored.
- Disabled wheel-zoom close, focus management and the activate-mode notice: 3 failed (wheel dialog not null; focus expected element missing; notice `expected undefined to be 'This system already has your command token.'`). Restored; full QA green.

