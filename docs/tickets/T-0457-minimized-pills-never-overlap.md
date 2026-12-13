---
id: T-0457
title: Minimized window pills never sit on top of each other
status: open
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

When two or more windows are minimized or waiting at the same time (for example a strategy dock and a fleet-pool
window, plus the "Open production" pill), every pill is visible and clickable: they line up side by side at the
default spot, and a pill the player dragged keeps its own place without dragging the others with it.

## Context

- Shared position today: `frontend/src/shared/ui/AppModal.tsx:189` and `frontend/src/domains/strategy/PromptDock.tsx:20`
  both pass `storageKey="minimizedPill.pos.v1"`, so every pill shares one stored spot
  (`frontend/src/shared/ui/DraggablePill.tsx:26`, `frontend/src/hooks/useDraggablePanel.ts:32,46,90-95,119-124,196`).
- Default spot: `frontend/src/shared/ui/AppModal.module.css:8-15` (`left: 50%; bottom: calc(var(--hand-dock-clear) + 12px)`).
- Other pills at the same default spot: "Open production" `frontend/src/domains/production/ProductionOverlay.tsx:939-950`
  + `ProductionOverlay.module.css:687-700` (not draggable); the Decisions pill
  `frontend/src/domains/offers/AbilityPrompts.tsx:196-221` (own key `decisionCenter.pill.v1`).
- After T-0456 the dock may already render through AppModal; read its result first.
- Tests: `frontend/src/shared/ui/DraggablePill.test.tsx:12-26`, `AppModal.test.tsx:47,83,94`,
  `frontend/src/domains/production/ProductionOverlay.grantLayer.test.tsx:118-124`.
- Layers only from `frontend/src/styles/zIndexVariables.css`.

## Steps

1. One shared pill tray (a fixed flex row at the default spot, portalled once) that every undragged pill joins, so
   pills line up instead of stacking. Put it in `frontend/src/shared/ui/` next to `DraggablePill`.
2. Stored positions are per window (key from the window label/id), so dragging one pill moves only that pill.
   Keep reading the old `minimizedPill.pos.v1` value only as a fallback for the first pill, or drop it - say which
   in `## Result`.
3. The "Open production" pill joins the same tray (keeps its grant layer from T-0440).
4. Tests: two minimized AppModals show two pills that do not overlap (distinct boxes or tray order); dragging one
   persists only its own key; production pill + a minimized window both visible.

## Done when

- No two pills overlap at the default spot; drag positions are per window.
- Tests of step 4 green; T-0440 grant-layer test green.
- Visual check deferred to T-0459.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui src/domains/strategy src/domains/production src/domains/offers src/hooks
npx vitest --run src/shared/ui src/domains/strategy src/domains/production src/domains/offers src/hooks
```

## Out of scope

- The stack logic of T-0456, the Decisions column layout, backend.
