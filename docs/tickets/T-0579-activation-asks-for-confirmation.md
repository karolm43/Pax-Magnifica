---
id: T-0579
title: Activating a system asks for confirmation on every path (map click, token drag, tile menu)
status: open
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
