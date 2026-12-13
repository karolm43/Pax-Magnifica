---
id: T-0462
title: Clicking a waiting-window chip moves keyboard focus into the restored window
status: open
owner: builder
scope: frontend
created: 2026-12-13
---

## Goal

When a player brings a waiting decision window to the front by clicking its chip in the front window's header,
keyboard focus lands inside the restored window, so Tab / Enter / Esc work on it at once. Today focus drops to the
page body.

## Context

- Chip: `frontend/src/shared/ui/AppModal.tsx:104-116` (`WaitingWindows`, `onClick={() => raiseWindow(entry.id)}`),
  rendered in the front window's header (`:166`). Stack logic (T-0435): `useFloatingStack`, `raiseWindow`,
  `front` / `waiting`; concealed frames use `hidden` (`frontend/src/ds/overlays.tsx:306,325`).
- Hidden frames ignore Enter/Esc (T-0435); the restored frame becomes visible on the next render, so focus must
  move after it is shown (effect on becoming `front`, not in the click handler).
- Same rule for the pill restore path (`DraggablePill` -> `onRestore`), after T-0457's tray.
- Tests: `frontend/src/shared/ui/AppModal.test.tsx:40-130` (stacking cases); query by role.

## Steps

1. `frontend/src/shared/ui/AppModal.tsx` - when a window becomes the front window after waiting (chip or pill
   restore), focus its dialog (first focusable element or the dialog itself), unless focus is already inside it.
2. `frontend/src/shared/ui/AppModal.test.tsx` - two windows, click the chip naming the first: `document.activeElement`
   is inside the first window's dialog; the same after a pill restore.

## Done when

- Focus is inside the restored window after a chip click or a pill restore.
- `### Anti-vacuity`: the new test fails with step 1 reverted.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui
npx vitest --run src/shared/ui src/domains/offers src/domains/strategy
```

## Out of scope

- Stack order, pills layout (T-0457), the banner focus trap noted in T-0434.
