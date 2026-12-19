---
id: T-0740
title: Default places of the window slots - no two windows cover each other out of the box
status: open
owner: designer
scope: frontend
created: 2026-12-19
---

## Goal

With nothing moved, every window opens in a place where it covers neither the top bar, nor the reaction / held-play
banner slot, nor the hand dock, nor another window that can be open at the same time - at 2560x1440 first, then
1920x1080, 1366x768 and 1280x720, with and without a banner, with the Activity rail open and closed. The player can
still drag any window anywhere (T-0738) and put everything back with one button (T-0739); this ticket makes the
starting layout good enough that they rarely need to.

## Context

- User decision 2026-12-19: fixed starting places "tam gdzie trzeba", player moves windows afterwards. Window layout
  rule: `AGENTS.md` "Frontend conventions" (2026-12-09): the banner owns a fixed slot at the top and nothing covers
  it; decision windows sit under or beside it; the Decisions panel collapses to its pill while another decision
  window is open; nothing covers the top bar; layers only from `frontend/src/styles/zIndexVariables.css`.
- Read: `docs/UI_DECISIONS.md` sections (a) (the action panel has one fixed place for the whole tactical action),
  (e), (f) (no jumping), (h), (i) (2560x1440 primary, 1280x720 folds optional rails); `frontend/src/ds/STYLE.md`
  "Edge ownership" `:79-105`; the 12 px floor (`frontend/src/styles/minFontSize.test.ts`).
- Slots and their ids: `frontend/src/shared/layout/windowSlots.ts` (T-0738) - `WINDOW_SLOTS` and
  `EXCLUSIVE_SLOT_PAIRS` (only those pairs may overlap). The board that shows all slots at once:
  `/dev/slots` (`frontend/src/pages/DevSlotsPage.tsx`, T-0739), with `?banner=1` and `?activity=1`.
- Today's defaults are scattered: each window's own module CSS (`position: fixed` per component) plus the floating
  `Modal` centring (`frontend/src/ds/ds.module.css:118,126,156`) and the `AppModal` top clearance
  (`frontend/src/shared/ui/AppModal.tsx:47-50`, `:267-278`). Windows per slot: see the table in
  `docs/tickets/T-0738-window-slots-one-store-per-slot.md` "Context".
- Measured HUD variables to respect: `--map-viewport-top`, `--banner-slot-h`, `--hand-dock-clear`, `--hud-left-w`,
  `--hud-right-w`, `--hud-action-top`, `--hud-card-top`, `--activity-w` (`frontend/src/hooks/useHudMetric.ts:17-38`,
  `frontend/src/styles/themeSharedTokens.css:33,44`).
- Tests that pin today's placement and may need their expectations updated (not weakened):
  `frontend/src/shared/ui/AppModal.test.tsx:178-210`, `frontend/src/shared/ui/PillTray.test.tsx`,
  `frontend/src/domains/game-shell/components/TurnControls/TurnControls.test.tsx`,
  `frontend/src/domains/strategy/PromptDock.test.tsx`.

## Steps

1. Baseline shots of `/dev/slots` (plain, `?banner=1`, `?activity=1`, both) at 2560x1440, 1920x1080, 1366x768,
   1280x720, plus one real game screen with a decision window open at 2560x1440.
2. Decide and implement the default place of every slot. Constraint: the default place of each slot is declared once,
   in one stylesheet the windows read (for example `+frontend/src/styles/windowSlots.css`), not repeated per
   component; components keep only their look. Structure, naming and the visual choice are the designer's.
3. Update the tests of Context whose placement expectations change; keep them querying by role.
4. Verification shots of the same set as step 1; list in `## Result` what was checked per viewport (UI_DECISIONS (f)).

## Done when

- On `/dev/slots`, at all four viewports, in all four banner/activity combinations: no two slot boxes intersect
  except pairs in `EXCLUSIVE_SLOT_PAIRS`; no box covers the top bar, the banner slot or the hand dock; every box is
  fully inside the viewport (at 1280x720 a slot may fold to its pill per STYLE.md, never off screen).
- The action panel keeps one place for the whole tactical action (UI_DECISIONS (a)); nothing jumps when a banner
  opens beyond moving below it.
- No new `z-index` literal; no colour literal outside `ds/tokens.css`; no text under 12 px.
- `npx vitest --run src` green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src
npx vitest --run src
npm run build
```

## Out of scope

- Drag / storage / reset logic (`frontend/src/shared/layout/windowSlots.ts`, `frontend/src/hooks/useDraggablePanel.ts`
  behaviour) - T-0738; the Settings button - T-0739.
- Fullscreen scenes, the reaction banner's own slot and look, the z-index order.
- `frontend/e2e/**` (T-0741 writes the geometric test), backend.
