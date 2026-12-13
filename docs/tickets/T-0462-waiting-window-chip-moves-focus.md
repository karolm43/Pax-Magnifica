---
id: T-0462
title: Clicking a waiting-window chip moves keyboard focus into the restored window
status: done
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

## Result

- `frontend/src/shared/ui/AppModal.tsx`: `useWindowStack` now also returns `front`. In `AppModal`,
  an effect watches the waiting/minimized → front transition (chip click, pill restore, or the
  window in front closing) and moves focus into the restored dialog - the dialog itself first
  (the same target the Modal focuses on open, so window-level Enter/Esc shortcuts keep working),
  falling back to the first focusable element; skipped when focus is already inside. A per-window
  marker class (`classNames.content`, forwarded onto the portal popup) locates the dialog.
  Restoring from minimized takes two renders (re-register, then front) and the portal remounts
  deferred, so the flag is consumed only on the front render and the lookup retries on animation
  frames (bounded, cancelled on cleanup/deps change).
- `frontend/src/shared/ui/AppModal.test.tsx`: two new stacking tests (chip click, waiting-pill
  restore) asserting `document.activeElement` is inside the restored dialog and not `body`,
  queried by role.
- QA (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` - exit 0. `npx eslint
  src/shared/ui` - exit 0. `npx vitest --run src/shared/ui src/domains/offers
  src/domains/strategy` - 47 files, 302 tests passed. Nothing skipped.
- Note: a minimized-pill test was written, run, and removed - it stayed green with the
  production change disabled because Base UI's own `initialFocus` focuses the popup on a fresh
  open (the minimized path remounts). The effect still covers that path; the two kept tests
  cover the mounted-but-concealed paths where only this change moves focus.
- Open follow-up (out of this ticket's file scope): the strategy `PromptDock` shares
  `useWindowStack` but is not an `AppModal`, so chip/pill-restore focus for the dock is not
  covered; it can reuse the new `front` return with its own ref in a follow-up ticket.

### Anti-vacuity

- Disabled the production change only (replaced the `tryFocus();` call in
  `frontend/src/shared/ui/AppModal.tsx` with `void tryFocus;`), then ran
  `npx vitest --run src/shared/ui/AppModal.test.tsx -t "T-0462"`: 2 failed -
  "clicking the waiting chip moves focus into the restored window (T-0462)" and "restoring the
  waiting pill moves focus into the restored window (T-0462)", both
  `AssertionError: expected false to be true` on
  `expect(restored.contains(document.activeElement)).toBe(true)`.
- Restored the call exactly; `npx vitest --run src/shared/ui/AppModal.test.tsx` - 10 passed.
  Full ticket QA slice re-run green afterwards (302 passed).

### Attempt 2

Reviewer SHOULD_FIX + NITs addressed:

- `focusRestoredDialog` (module-level in `AppModal.tsx`) now refuses to move focus when the
  active element is a typing target (`HTMLInputElement`/`HTMLTextAreaElement`/
  `HTMLSelectElement`/contentEditable - the pattern `useKeyboardShortcuts.isTypingTarget`
  uses; kept local to `shared/ui`, no other file touched) or is inside the reaction banner
  (real attribute verified: `[data-reaction-banner]` in `ReactionBannerShell.tsx:94`). This
  covers restores the player did not cause by clicking the chip/pill (front window closes).
  The already-inside-the-dialog check still runs first.
- New test "a restore not from a click does not pull focus out of a textbox (T-0462 review)":
  focus in a chat textbox, front window closes (`second=false`), the waiting window becomes
  front and `document.activeElement` stays the textbox.
- NIT (a): the rAF retry loop is dropped. It only ever fired when the dialog was absent at
  the front render - exactly the minimized/remount case Base UI's `initialFocus` already
  covers (attempt-1 evidence: that path passed with the focus call disabled). Waiting
  windows are already mounted, so one attempt at the front render is the live path; no
  untested retry remains.
- NIT (b): `focusRestoredDialog` returns whether focus actually landed inside the dialog
  (already-inside counts as landed; dialog focus, then first-focusable fallback, verified
  against `document.activeElement`'s containment).
- QA (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` - exit 0. `npx eslint
  src/shared/ui` - exit 0. `npx vitest --run src/shared/ui src/domains/offers
  src/domains/strategy` - 47 files, 303 tests passed. Nothing skipped.
- Anti-vacuity (new test): temporarily replaced the two guard lines in `focusRestoredDialog`
  with `void isTypingFocus;` (edit only) and ran the new test - FAILED:
  `AssertionError: expected <div data-open ...> to be <input aria-label="Chat message">` at
  `expect(document.activeElement).toBe(textbox)` (focus was stolen into the restored
  dialog). Restored the guard exactly; full file 11 passed, QA slice above green.
