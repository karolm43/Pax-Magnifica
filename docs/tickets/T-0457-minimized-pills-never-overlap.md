---
id: T-0457
title: Minimized window pills never sit on top of each other
status: done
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

## Progress

- Done: tray, per-window keys, production pill in tray, PromptDock kept mounted while minimized, tests, QA.

## Result

Files:
- `frontend/src/shared/ui/PillTray.tsx` (new): ref-counted shared tray (`role="group"`, "Minimized windows",
  `data-pill-tray`), created in `document.body` with the first pill and removed with the last;
  `pillStorageKey(label)` = `minimizedPill.pos.v2:<window label>`.
- `frontend/src/shared/ui/DraggablePill.tsx`: `tray` prop - an undragged pill portals into the tray; once moved it
  portals to `body` at its own fixed position. Without `tray` (Decisions pill, top-right) nothing changes.
- `frontend/src/shared/ui/AppModal.tsx` + `AppModal.module.css`: pill uses `tray` + per-window key; `.tray` is the
  fixed flex row at the old default spot (`--z-minimized-pill`, `pointer-events: none` except its pills,
  `flex-wrap: wrap-reverse`); `.pill` lost its own fixed/centred placement; `pillIn` now only slides up.
- `frontend/src/domains/strategy/PromptDock.tsx`: per-window key + tray; **review follow-up from T-0456 done** -
  the dock stays mounted and `hidden` while minimized (picks survive; `DecisionFrame` keys go off via
  `closest("[hidden]")`), and drops `data-ds-window` while minimized so the Decisions column comes back.
- `frontend/src/domains/production/ProductionOverlay.tsx` + `.module.css`: "Open production" (`ReturnPill`)
  portals into the tray; lost its own fixed placement. `.returnPill[data-grant-window]` rule kept (guarded by
  `zIndexVariables.test.ts`); the tray layer 3490 is above the battle (2900) and grant (3180) layers.
- Tests: `PillTray.test.tsx` (new, 4), `PromptDock.test.tsx` (+1), `ProductionOverlay.grantLayer.test.tsx` (+1).
- `useDraggablePanel.ts`, `AbilityPrompts.tsx`: no change needed (Decisions pill has its own spot and key).

Decision (step 2): the old shared `minimizedPill.pos.v1` value is **dropped**, not read as a fallback - it was
the position that put every pill on one spot; after this change all pills start in the tray.

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint src/shared/ui src/domains/strategy src/domains/production src/domains/offers src/hooks` - exit 0.
- `npx vitest --run src/shared/ui src/domains/strategy src/domains/production src/domains/offers src/hooks src/styles`
  - 60 files, 377 tests passed (includes the T-0440 grant-layer tests and the z-index guard).

### Anti-vacuity

Six source files reverted to HEAD (`git checkout HEAD -- ...`, backups restored afterwards), new tests kept:
6 failed / 8 passed - all 4 `PillTray.test.tsx` tests, the new PromptDock minimize test and the new production
tray test went red. With the change restored: all green (above).

Skipped / for the orchestrator:
- Visual check deferred to T-0459 (tray placement, wrap with many pills, pill entry animation).
- `npm run build` not run (no Vite/asset change; one new module imported normally).
- Windows whose `minimizable` label is not a string share the key `minimizedPill.pos.v2:Window`.
- `BattleOverlay` has its own pill on `--z-minimized-pill` (`BattleOverlay.module.css:3047`) outside this
  ticket's Owns; if it sits at the same default spot it may still overlap the tray - follow-up if T-0459 sees it.
- A minimized `AppModal` still unmounts its content (only the PromptDock now keeps picks while minimized).

### Attempt 2

Review fixes (CHANGES_REQUESTED):
- SHOULD_FIX inert grant rule: "Open production" is never dragged out of the tray, so `.returnPill[data-grant-window]`
  and the pill's `data-grant-window` attribute and its own `z-index` were dropped
  (`ProductionOverlay.module.css` `.returnPill`, `ProductionOverlay.tsx` `ReturnPill`). Its layer is the tray's.
  Guard retargeted in `frontend/src/styles/zIndexVariables.test.ts`: `--z-minimized-pill` > `--z-battle-overlay`,
  > `--z-grant-window`, < `--z-app-modal`, < `--z-reaction-banner`; `.tray` and `.pill` in `AppModal.module.css`
  route through `var(--z-minimized-pill`. The `.overlay[data-grant-window]` check (production window) stays.
  The T-0440 grant test now asserts the pill is inside the "Minimized windows" tray.
- NIT 2 key collisions: the key stays label-based on purpose - the `useWindowStack` id is a per-session counter,
  so a position stored under it could never be found after a reload (documented on `pillStorageKey`).
  Instead: `labelText()` takes the text of a non-string title (`<b>One</b>` -> `One`; "Window" only for a
  component with no text), and `usePillKey()` gives a second live pill with the same key `#2`, `#3`... (picked
  once at mount, deterministic). Both in `frontend/src/shared/ui/PillTray.tsx`; used by `DraggablePill`.
- NIT 4: `zIndexVariables.css` comment on `--z-minimized-pill` now names the tray, PromptDock and Open production.
- NIT 5: `DraggablePill` holds the tray only while it sits in it (`usePillTray(inTray)`), so dragging the last
  pill out removes the empty tray.
- NIT 6: `PromptDock.test.tsx` "a minimized dock ignores Enter and Esc" (positive control first: shown dock
  answers Enter and Esc once each; minimized: neither fires).
- NIT 3 (BattleOverlay pill on `--z-minimized-pill`, `BattleOverlay.module.css:3047`): left as a follow-up, out of scope.

New tests: `PillTray.test.tsx` +3 (same-label keys, non-text titles, last pill dragged out), `PromptDock.test.tsx`
+1 (Enter/Esc), `zIndexVariables.test.ts` +2 (tray token routing, tray order).

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - exit 0.
- `npx eslint src/shared/ui src/domains/strategy src/domains/production src/styles src/domains/offers src/hooks` - exit 0.
- `npx vitest --run src/shared/ui src/domains/strategy src/domains/production src/styles src/domains/offers src/hooks`
  - 60 files, 383 tests passed.

Anti-vacuity (one mutation per fix, reverted afterwards; 6 mutations, each turned its target test red):
- `usePillKey` returning `base` -> "two windows with the same label keep their own pill keys" red.
- `pillStorageKey(stackLabel)` instead of `labelText(label)` -> "windows whose title is not text do not share one key" red.
- `usePillTray(tray)` instead of `usePillTray(inTray)` -> "dragging the last pill out of the tray leaves no empty tray" red.
- PromptDock `hidden={waiting || undefined}` -> the Enter/Esc test, the picks test and the T-0456 minimize test red.
- `--z-minimized-pill: 3000` -> "puts the pill tray above the battle and a granted production..." red.
- `.tray` z-index via `--z-overlay-window` -> "routes the pill tray and dragged-out pills through the minimized-pill token" red.
With all fixes restored: all green (above).

Skipped: `npm run build` (no Vite/asset change); visual check stays with T-0459.
Note: `zIndexVariables.css` / `zIndexVariables.test.ts` edited at the reviewer's request (outside the original Owns).
