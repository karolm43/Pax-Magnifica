---
id: T-0425
title: Keyboard shortcuts - Shift+E end turn, L Activity, C chat, R transaction, M my home system
status: open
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
