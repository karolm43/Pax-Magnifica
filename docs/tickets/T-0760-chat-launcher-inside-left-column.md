---
id: T-0760
title: Chat launcher sits in the left column like the chat window
status: open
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
