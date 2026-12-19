---
id: T-0738
title: Window slots - one named slot per floating window, one position store
status: done
owner: builder
scope: frontend
created: 2026-12-19
---

## Goal

Every floating window over the map opens in a named **slot** with a fixed default place. The player can still drag
any window; the slot remembers where it was put, so the next window of that slot opens there (user decision
2026-12-19: "pamięta slot" - moving one decision window moves where every later decision window opens). All saved
positions live in one store under one key family, so a single call can put every window back in its default place
(the Settings button is T-0739). Nothing changes visually in this ticket: the default places stay where the CSS puts
them today (T-0740 redesigns them).

## Context

- User decision 2026-12-19 (Polish, director session): "możemy zrobić stałe pozycje startowe okien tam gdzie trzeba a
  gracz sobie będzie je potem przesuwał; dajmy w ogóle przycisk reset pozycji okien". Window layout rule: `AGENTS.md`
  "Frontend conventions" (decision 2026-12-09) and `frontend/src/ds/STYLE.md:79-90` (edge ownership). Overrides the
  QUEUE freeze rule for T-0738..T-0741.
- Two drag implementations exist today, each with its own `localStorage` keys:
  - `frontend/src/hooks/useDraggablePanel.ts:65` - absolute `left/top`, key passed by the caller, `reset()` at `:168`,
    viewport clamp `:87-104` and refit `:177-203`, `isMoved` `:229` (frees the HUD slot via `useHudMetric`).
  - `frontend/src/ds/overlays.tsx:140-211` `useFloatingDrag` - `translate` offset from the centred default, key
    `ds.floating.<floatingKey ?? title>` (`:142`, `:289`), header double-click reset `:382`. No caller passes
    `floatingKey` today, so every floating `Modal` / `AppModal` keys by its title (one key per window title).
- Callers of `useDraggablePanel` (current key -> new slot id, binding for this ticket):

  | Caller | Current key | Slot id |
  |---|---|---|
  | `frontend/src/domains/offers/AbilityPrompts.tsx:128` | `decisionCenter.pos.v2` | `decisions-column` |
  | `frontend/src/domains/game-shell/components/TacticalActionWindow/TacticalActionWindow.tsx:43` | `POS_KEY` | `action` |
  | `frontend/src/domains/movement/MoveRouteBox.tsx:106` | `moveRouteBox.pos.v1` | `move-route` |
  | `frontend/src/domains/game-shell/components/TacticalActionWindow/SpaceCannonResponseWindow.tsx:45` | `POS_KEY` | `response` |
  | `frontend/src/domains/game-shell/components/StatusPhasePanel/StatusPhasePanel.tsx:92` | `statusPanel.pos.v3` | `phase` |
  | `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx:173` | `turnControls.cardZone.pos` | `turn-cards` |
  | `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx:174` | `turnControls.actionZone.pos` | `turn-actions` |
  | `frontend/src/domains/game-shell/components/GameStatePanel.tsx:1423` | `PANEL_POS_KEY` | `game-state` |
  | `frontend/src/domains/chat/ChatPanel.tsx:87` | `panel:chat` | `chat` |
  | `frontend/src/domains/clock/ChessClockPanel.tsx:47` | `chessClock.pos` | `chess-clock` |
  | every `Modal floating` / `AppModal floating` (`overlays.tsx:289`) | `ds.floating.<title>` | `decision` |

  Pills (`frontend/src/shared/ui/DraggablePill.tsx:78`, keys `minimizedPill.pos.v2:<label>`,
  `frontend/src/shared/ui/PillTray.tsx:57`) are not slots: they keep their per-label keys but must be cleared by the
  reset function too.
- Two decision windows never show at once: `AppModal` already keeps one floating stack, only the newest is shown and
  older minimizable ones wait as pills (`frontend/src/shared/ui/AppModal.tsx:73-120`, T-0435, T-0456). Keep it; one
  `decision` slot is therefore enough.
- Coordinates: positions are layout px (T-0703 UI scale) - reuse `frontend/src/utils/layoutViewport.ts`
  (`clientToLayoutPx`, `layoutViewportSize`, `clientRectToLayoutRect`), as `useDraggablePanel` does.
- Per-browser settings pattern: `frontend/src/utils/localStorageSettings.ts`, `frontend/src/state/appStore.ts:130,161`.
- Tests that touch this: `frontend/src/shared/ui/AppModal.test.tsx`, `frontend/src/ds/overlays.test.tsx`,
  `frontend/src/shared/ui/DraggablePill.test.tsx`, `frontend/src/shared/ui/PillTray.test.tsx`,
  `frontend/src/domains/game-shell/components/TurnControls/TurnControls.test.tsx`.

## Steps

1. `+frontend/src/shared/layout/windowSlots.ts` - the slot registry and store:
   - `WindowSlotId` string-literal union of the ids in the Context table (`decision`, `action`, `move-route`,
     `response`, `phase`, `decisions-column`, `turn-cards`, `turn-actions`, `game-state`, `chat`, `chess-clock`) and a
     `WINDOW_SLOTS` list of them;
   - read / write / clear of one slot's saved position under `windowSlot.v1:<slotId>` (layout px, tolerant of a
     corrupt or missing entry, a failing `localStorage` only loses persistence);
   - `resetAllWindowPositions()`: clears every `windowSlot.v1:*` key, every `minimizedPill.pos.*` key and the legacy
     keys (`ds.floating.*`, the ten old keys of the table) and notifies mounted windows (a small subscribe API or a
     `window` event) so open windows jump back to their default places without a reload;
   - one-time legacy cleanup on first load: old keys are dropped, not migrated (everyone starts from the defaults);
   - `EXCLUSIVE_SLOT_PAIRS`: pairs of slots that are never open in one browser at the same time, so their default
     places may overlap. Start with exactly `action`/`phase`, `response`/`phase`, `move-route`/`phase` (the status
     phase has no tactical action), each with a one-line reason comment. T-0740 and T-0741 read it; adding a pair
     later needs the reason.
2. `frontend/src/hooks/useDraggablePanel.ts` - the argument becomes a `WindowSlotId`; storage goes through
   `windowSlots.ts`; subscribe to the reset notification; keep the clamp/refit/`isMoved` behaviour and the return
   shape. `DraggablePill.tsx` keeps its own per-pill key: give it a separate narrow entry point (for example an
   option or a sibling export) instead of widening the type back to `string`.
3. `frontend/src/ds/overlays.tsx` - `useFloatingDrag` stores under the `decision` slot by default (`floatingKey`
   becomes an optional `WindowSlotId`); subscribe to the reset notification; header double-click still resets.
4. The ten callers of the Context table - pass their slot id; delete the now-unused `POS_KEY` / `PANEL_POS_KEY`
   constants.
5. `+frontend/src/shared/layout/windowSlots.test.ts` - store round-trip per slot; corrupt entry -> default;
   `resetAllWindowPositions()` clears slot, pill and legacy keys and notifies a subscriber; legacy keys are removed on
   first load.
6. `+frontend/src/hooks/useDraggablePanel.test.ts` - a moved panel returns to its default style after `resetAllWindowPositions()` without remount.
7. `frontend/src/ds/overlays.test.tsx` - two floating modals with different titles share the `decision` slot
   position (drag one, open the other: same offset); reset puts it back to zero.
8. `docs/UI_DECISIONS.md` section (e) - add three lines: windows open in named slots
   (`frontend/src/shared/layout/windowSlots.ts`), the slot remembers the player's drag, one reset clears all
   (user decision 2026-12-19, T-0738..T-0741).

## Done when

- Every caller in the Context table passes a `WindowSlotId`; `tsc` rejects a plain string key.
- Dragging Secondary (any floating decision window) and then opening Transaction opens it at the dragged place.
- `resetAllWindowPositions()` puts every open window and pill back at its default place without a reload; tests in
  steps 5-7 prove it.
- Default (never-moved) positions look exactly as before this ticket at 2560x1440 (designer reworks them in T-0740).
- Existing tests listed in Context stay green.
- `### Anti-vacuity`: revert the shared-slot change in `useFloatingDrag` and the step 7 test fails.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/layout src/hooks src/ds src/shared/ui src/domains/offers src/domains/game-shell src/domains/movement src/domains/chat src/domains/clock
npx vitest --run src/shared src/hooks src/ds src/domains/game-shell src/domains/offers src/domains/strategy
```

## Out of scope

- The look and the default geometry of any window (T-0740, designer).
- The Settings button (T-0739) and the geometric e2e test (T-0741).
- Fullscreen scenes (`FullscreenWindow`, `SceneShell`), the reaction banner slot (`ReactionBannerShell.tsx`), the
  strategy `PromptDock` (CSS-docked, not draggable), `AgendaOverlay`, `CouncilWindow`, `ProductionOverlay`.
- `frontend/src/styles/zIndexVariables.css` (layer order stays as decided).
- Backend, `frontend/e2e/**`.

## Result

Changed files:
- `+frontend/src/shared/layout/windowSlots.ts` — `WindowSlotId`/`WINDOW_SLOTS`, `windowSlot.v1:<slotId>` read/write/clear (finite-number guard, corrupt/missing -> default, failing storage only loses persistence), `resetAllWindowPositions()` (clears slot, `minimizedPill.pos.*` and legacy `ds.floating.*` + ten old panel keys; notifies slot and reset subscribers), one-time legacy cleanup on module load (`LEGACY_CLEANUP_FLAG_KEY`; drops old keys, keeps pill keys), `EXCLUSIVE_SLOT_PAIRS` with reason comments.
- `frontend/src/hooks/useDraggablePanel.ts` — argument is `WindowSlotId`, storage through `windowSlots`, subscribes to slot changes (reset without reload); clamp/refit/`isMoved` and return shape unchanged; sibling `useDraggablePill(storageKey)` for pills (own key, still listens to reset).
- `frontend/src/ds/overlays.tsx` — `floatingKey?: WindowSlotId`, default `decision`; `useFloatingDrag` stores in the slot, subscribes to slot changes/reset; header double-click still resets; old `readOffset`/`writeOffset` removed.
- `frontend/src/shared/ui/DraggablePill.tsx` — uses `useDraggablePill(ownKey)`.
- Caller files with slot ids: `AbilityPrompts.tsx` (`decisions-column`), `TacticalActionWindow.tsx` (`action`), `MoveRouteBox.tsx` (`move-route`), `SpaceCannonResponseWindow.tsx` (`response`), `StatusPhasePanel.tsx` (`phase`), `TurnControls.tsx` (`turn-cards`, `turn-actions`), `GameStatePanel.tsx` (`game-state`), `ChatPanel.tsx` (`chat`), `ChessClockPanel.tsx` (`chess-clock`); unused `POS_KEY`/`PANEL_POS_KEY` constants deleted.
- Tests: `+frontend/src/shared/layout/windowSlots.test.ts`, `+frontend/src/hooks/useDraggablePanel.test.ts` (`.ts` kept per ticket, no JSX), `frontend/src/ds/overlays.test.tsx` (shared `decision` slot + reset).
- `docs/UI_DECISIONS.md` section (e) — three lines added.

QA (run in this session, from `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` — no errors.
- `npx eslint src/shared/layout src/hooks src/ds src/shared/ui src/domains/offers src/domains/game-shell src/domains/movement src/domains/chat src/domains/clock` — no issues.
- `npx vitest --run src/shared src/hooks src/ds src/domains/game-shell src/domains/offers src/domains/strategy` — 1353 passed, 0 failed (includes AppModal, DraggablePill, PillTray, TurnControls, overlays tests).
- Targeted new/existing run: 82 passed, 0 failed.
- Skipped: e2e/Playwright (ticket QA does not require it; `frontend/e2e/**` out of scope); no backend QA (frontend-only). Default geometry unchanged: no CSS or default-position code touched; empty style until moved.

### Anti-vacuity

- Probe: temporarily changed `overlays.tsx` Modal from the shared `floatingKey ?? "decision"` slot to per-title slots (`title === "Secondary" ? "action" : "phase"`), simulating pre-T-0738 behaviour; ran `npx vitest --run src/ds/overlays.test.tsx`.
- Failure: `Modal floating window slot (T-0738) two floating modals with different titles share the decision slot; reset returns to zero` — `AssertionError: expected '0px 0px' to be '60px 34px'` at `frontend/src/ds/overlays.test.tsx:143:38` (second window did not pick up the dragged slot offset); 5 passed, 1 failed.
- Restored the single line to `useFloatingDrag(floatingKey ?? "decision")`; green again: targeted 82 passed / 0 failed and full QA vitest 1353 passed / 0 failed; tsc and eslint re-run clean after restore.

Open questions: none. New routes/state fields: none (frontend-only localStorage store).
