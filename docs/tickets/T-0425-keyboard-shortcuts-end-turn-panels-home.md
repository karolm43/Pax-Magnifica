---
id: T-0425
title: Keyboard shortcuts - Shift+E end turn, L Activity, C chat, R transaction, M my home system
status: done
owner: builder
scope: frontend
created: 2026-12-12
---

## Goal

A player can end the turn with Shift+E (only when the End turn button is enabled), toggle the Activity panel
with L, the chat with C, the transaction window with R (only when the Transaction button is enabled), and centre
the map on their own home system with M. All five are listed in the "?" shortcuts help.

## Context

- User decision 2026-12-12 (tionline.app has Shift+E end turn and panel hotkeys).
- `frontend/src/hooks/useKeyboardShortcuts.ts`: props `:14-25`, `keyActions` `:77-96` keyed by
  `event.key.toLowerCase()` (`:114`), guards (typing / Ctrl/Alt/Cmd / modal open) `:98-102`, deps `:124-136`.
  Shift+E needs a check on `event.shiftKey` before the lookup (plain `e` stays free).
  Taken keys: `y t a p o g b h ? [ ] 1-8 + - = _ 0 Home` - L, C, R, M, Shift+E are free.
- Wiring: `frontend/src/domains/map/components/hooks/useMapKeyboardShortcuts.ts:6-14,23-45`; help list
  `frontend/src/domains/map/components/KeyboardShortcutsModal.tsx:18-47` (keep in sync).
- Panels are local state today: Activity `openPanel` in `FloatingMapToolbar.tsx:158,170,266-272`; chat `open` in
  `frontend/src/domains/chat/ChatPanel.tsx:86`; transaction `transactionOpen` in
  `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx:199,592,854-857`. Lift each to a
  small toggle in `frontend/src/state/appStore.ts` (store actions next to `toggleOverlays` `:867-876`), keep the
  components' behaviour otherwise identical.
- End turn: `TurnControls.tsx:598-620` (`run(() => endTurn())`, `disabled={busy || !canEndTurn}`,
  `canEndTurn` `:281`). Expose it through the store (e.g. `endTurnRequest` counter/callback registered by
  TurnControls) so the hotkey does nothing when the button is disabled.
- Centre on home: `findSearchHits([searchKey("system", id)])` + `jumpToSearchHit` (`frontend/src/domains/search/
  searchHits.ts:61-85`, `searchKeys.ts:9,24-26`), as in `jumpToSeatOnBoard` (`frontend/src/domains/navigation/
  tableNav.ts:105-112`). Home system id of the viewing player comes from web-data.

## Steps

1. `frontend/src/state/appStore.ts` - toggles for activity panel, chat, transaction window; end-turn request.
2. `FloatingMapToolbar.tsx`, `ChatPanel.tsx`, `TurnControls.tsx` - read/write those store fields.
3. `useKeyboardShortcuts.ts`, `useMapKeyboardShortcuts.ts` - the five keys.
4. `KeyboardShortcutsModal.tsx` - list them.
5. Tests next to `useKeyboardShortcuts` (create `+frontend/src/hooks/useKeyboardShortcuts.test.ts` if absent):
   each key fires; Shift+E no-op when End turn is disabled; keys ignored while typing in chat.

## Done when

- The five shortcuts work in a live game and are listed under "?"; nothing fires while typing or with a modal open.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/hooks src/domains/map src/domains/chat src/domains/game-shell/components/TurnControls src/state
npx vitest --run src/hooks src/domains/map src/domains/chat src/domains/game-shell/components/TurnControls
```

## Out of scope

- Bot pause/speed (not chosen by the user), map lenses, technology overlay hotkey.

## Result

Status: review. Shortcuts Shift+E (end turn), L (Activity), C (chat), R (transaction), M (my home system) are wired and listed in the "?" help.

### Changed files

- `frontend/src/state/appStore.ts` - `activityPanelOpen`, `chatOpen`, `transactionOpen` (+ setters/toggles), `transactionAvailable`, `endTurnHandler` / `requestEndTurn`.
- `frontend/src/hooks/useKeyboardShortcuts.ts` - five optional callbacks, Shift+E branch (no repeat), repeat guard for the new toggles.
- `frontend/src/hooks/useKeyboardShortcuts.test.ts` (new) - keys fire, plain E stays free, Shift+E no repeat, typing/modal guards, store gating.
- `frontend/src/domains/map/components/hooks/useMapKeyboardShortcuts.ts` - wires the store toggles plus `M` centring on the viewer's homeworld tile via `findSearchHits`/`jumpToSearchHit`.
- `frontend/src/domains/chat/ChatPanel.tsx` - chat open state from the store.
- `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx` - transaction window state from the store; `run` lifted above the early return; registers the end-turn handler only while the End turn button is enabled (same `run(() => endTurn())` path, no new API calls) and reports whether a Transaction button is available.
- `frontend/src/domains/game-shell/components/FloatingMapToolbar/FloatingMapToolbar.tsx` - Activity panel open state from the store (hand stays local).
- `frontend/src/domains/game-shell/components/KeyboardShortcutsModal/KeyboardShortcutsModal.tsx` - lists the five shortcuts.

### QA (frontend/)

- `npx tsc --noEmit -p tsconfig.app.json` - no errors.
- `npx eslint src/hooks src/domains/map src/domains/chat src/domains/game-shell/components/TurnControls src/state src/domains/game-shell/components/KeyboardShortcutsModal src/domains/game-shell/components/FloatingMapToolbar` - no issues (exit 0).
- `npx vitest --run src/hooks src/domains/map src/domains/chat src/domains/game-shell/components/TurnControls src/state` - 300 passed, 0 failed (the new file alone: 7 passed).

### Anti-vacuity

1. Disabled the Shift+E branch in `useKeyboardShortcuts.ts` (commented out) and ran `npx vitest --run src/hooks/useKeyboardShortcuts.test.ts`:
   `Shift+E requests the end turn exactly once (held key does not repeat)` failed -
   `AssertionError: expected "spy" to be called 1 times, but got 0 times` at `useKeyboardShortcuts.test.ts:78`.
   Restored the branch: 7 passed, 0 failed.
2. Made `toggleTransaction` in `appStore.ts` always toggle (dropped the `transactionAvailable` gate):
   `R toggles the transaction window only while its button is available` failed -
   `AssertionError: expected true to be false` at `useKeyboardShortcuts.test.ts:138`.
   Restored the gate: 7 passed, 0 failed.

### Skipped checks

- `npm run build` - not required: no assets or Vite config changed (only TS module imports, covered by `tsc`).
- Live-game / e2e check of the five keys - needs running backend and frontend servers; covered by the hook tests instead.

### Open questions

- None.

### Attempt 2 (review: CHANGES_REQUESTED)

Status stays `review`. T-0434 is committed (`829361a7`); BottomHandDock/, AppModal.tsx and zIndexVariables.css were not touched.

Fixes:
1. SHOULD_FIX - decision windows own the keyboard: `useKeyboardShortcuts.ts` now checks `DECISION_ZONE_SELECTOR` (from `useDecisionZone`) and makes Shift+E and the new L/C/R/M keys back off while a `data-decision-zone` element is open (existing map keys keep working). New test mounts a `role="group"` + `data-decision-zone` element and asserts the new keys stay silent while `o` still fires.
2. SHOULD_FIX - C no longer steals focus: `ChatPanel.tsx` focuses its input only when the panel was opened from its button (a `pendingFocus` ref) or when the whisper target changes; the store toggle used by C only opens/closes. New test in `ChatPanel.test.tsx`.
3. NITs - `canEndTurn`/`isAction`/`windowOpen`/`hasPassed`/`tookAction`/`bonusAction` are declared once before the early return and reused by both the button and the shortcut effect; dropped the dead `planets` fallback in `useMapKeyboardShortcuts.ts` (extracted `homeSystemPosition` with its own test); added M to the repeat guard; translated the two Polish comments in `TurnControls.tsx`; removed the misleading `MODAL_ATTR` from the test; removed the redundant `setLastPanel` in `FloatingMapToolbar.tsx`; reset `transactionOpen` on TurnControls unmount.

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json` - no errors.
- `npx eslint <changed>` - no issues (exit 0).
- `npx vitest --run src/hooks src/domains/map src/domains/chat src/domains/game-shell/components/TurnControls src/state` - 304 passed, 0 failed.

Anti-vacuity (fix 1): with both decision-zone guards removed, `the new keys stay silent while a decision window owns the keyboard` failed - `AssertionError: expected "spy" to not be called at all, but actually been called 1 times` at `useKeyboardShortcuts.test.ts:149`. Restored: 8 passed in that file. Also re-checked fix 2: with the old `if (open) focus()` effect, `C toggles without stealing focus; opening from the button still focuses` failed at `ChatPanel.test.tsx:67` (`expected <input> not to be <input>`); restored: 4 passed.
