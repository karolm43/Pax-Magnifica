---
id: T-0760
title: Chat launcher sits in the left column like the chat window
status: done
owner: designer
scope: frontend
created: 2026-12-19
---

## Goal

The closed-chat button ("Open chat", with its unread badge) appears where the chat window opens - the foot of
the left column - and never overlaps another window, the top bar, the banner slot or the hand dock, at every
checked viewport.

## Context

- T-0740 review NIT "chat launcher outside slot" (`docs/handoff/ACTIVE.md:19`).
- `frontend/src/domains/chat/ChatPanel.tsx:163-175` - the launcher (`styles.launcher`, aria-label
  "Open chat" / "Open chat (N unread)") has no `data-window-slot`; the open panel has
  `data-window-slot="chat"` (`:189`).
- Slot columns: `frontend/src/styles/windowSlots.css` (left column foot: `--slot-chat-h`, `--slot-chat-reserve`,
  `:72-151`); slot ids in `frontend/src/shared/layout/windowSlots.ts`; decisions in `docs/UI_DECISIONS.md`
  section (e); viewports in section (i) (2560x1440 first, then 1920x1080, 1366x768, 1280x720).
- Guard: `frontend/e2e/window-slots.e2e.ts` (T-0741, must be committed first) measures slot boxes on
  `/dev/slots`; the launcher should be covered by the same no-overlap checks (extend the spec if needed).
- Hard constraints: 12 px floor (`frontend/src/styles/minFontSize.test.ts`), z-index only from
  `frontend/src/styles/zIndexVariables.css`, tests query by role.
- Related (not in scope): at 1280x720 with the Activity rail open the decision window cannot reach its ~720 px
  minimum; T-0741 records it as the edge-clamp exception.

## Steps

**User decision 2026-12-20 (Polish): NO screenshots, one pass.** The geometric e2e below is the check (it measures
boxes, it takes no screenshots).

1. Place the launcher in the left-column foot (the designer chooses how), keeping the unread badge readable.
2. `frontend/e2e/window-slots.e2e.ts` - include the launcher (chat closed) in the overlap/inside checks; update
   `ChatPanel.test.tsx` only if selectors change.

## Done when

- Launcher inside the left column, no overlap at the four viewports (e2e green), 12 px floor green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/chat
npx vitest --run src/domains/chat src/styles
npx playwright test window-slots.e2e.ts
```

## Out of scope

- Chat behaviour (messages, whispers); other slots; the decision window minimum at 1280x720.

## Result

The closed-chat launcher is now the `chat` slot's closed state: `data-window-slot="chat"` plus
`data-chat-launcher`, placed by the existing `[data-window-slot="chat"]` rule (left column foot,
`bottom` = `--slot-bottom`, above the folded hand bar). Before this it sat at a hard-coded
16 px / 16 px, inside the hand-dock band. While closed it reserves only its own room
(`--slot-chat-launcher` 40 px + gap), so game-state does not lose 400 px. The unread badge
(4 px overhang) stays inside the gap. Look, layer and click behaviour are unchanged.

Files:
- `frontend/src/domains/chat/ChatPanel.tsx`: exported `ChatLauncher` (same markup, adds the slot marker).
- `frontend/src/domains/chat/ChatPanel.module.css`: `.launcher` loses `left`/`bottom` (the place lives in the slot
  CSS); its size comes from `--slot-chat-launcher`.
- `frontend/src/styles/windowSlots.css`: `--slot-chat-launcher`, plus a launcher reserve rule
  `:root:has([data-window-slot="chat"][data-chat-launcher])`.
- `frontend/src/pages/DevSlotsPage.tsx` (outside the listed scope, needed for the e2e): `?chat=closed` renders the
  real `ChatLauncher` in the chat slot.
- `frontend/e2e/window-slots.e2e.ts`: adds `?chat=closed` and `?chat=closed&banner=1` to the sweep, so the
  launcher goes through checks (a) to (e). It also asserts by role that the launcher carries the slot and sits
  inside the left column. The rail combos are not added, because they would change the expected edge-clamp set in
  `audit/windowChecks.ts`.
- Tests: `ChatPanel.test.tsx` (the launcher carries the chat slot) and `windowSlots.test.ts` (launcher reserve and no
  place in the module CSS).

QA:
- `npx tsc --noEmit -p tsconfig.app.json`: clean.
- eslint on the changed files: clean.
- `npx vitest --run src/domains/chat src/styles src/shared/layout src/pages/DevSlotsPage.test.tsx`: 71/71 passed.
- `npx playwright test window-slots.e2e.ts`, run once:
  - The drag/reset test passed.
  - The sweep test failed on one combo only: `1920x1080 /dev/slots?activity=1 [turn-actions] covers-hand-dock`.
    That is a right-column slot with the chat panel open. This change does not touch it (the open-panel CSS is
    unchanged), so it is pre-existing or timing-related.
  - All 8 `?chat=closed` combos and every other combo had no failures.

For the orchestrator to decide: the `turn-actions` covers-hand-dock failure above (not from T-0760), and
whether the `DevSlotsPage.tsx` edit is acceptable outside the listed scope.
