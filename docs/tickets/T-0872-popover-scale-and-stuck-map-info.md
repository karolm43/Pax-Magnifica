---
id: T-0872
title: Popovers open at their button at every UI scale, map token info closes when the pointer leaves
status: open
owner: builder
scope: frontend
created: 2026-12-23
---

## Goal

A help bubble opens next to the button that was pressed and is never cut off by the window edge, on a small and on a large
screen. Information about a map token (for example a Frontier Token) disappears as soon as the pointer leaves it.

## Context

Both defects were reported by the user on 2026-12-23 and checked by the director in the running game (`ui-refactor` worktree;
`frontend/src/ds/overlays.tsx` is identical on `main`).

**1. Popover position ignores the UI scale.**

- The whole UI is scaled with CSS `zoom` on `<html>`; read the header of `frontend/src/utils/layoutViewport.ts:1-36` first
  (client px versus layout px).
- `PopoverDropdown` (`frontend/src/ds/overlays.tsx:556-583`) uses the base-ui `Positioner` inside `#ds-portal-root`. That root
  has no height and stands at the end of the page, so the offset to a button in the top bar is about minus one window height.
- Measured at scale 0.85, window 1051x1254: button "Help: Trade goods and commodities" at y 18, popover at y 221. The inline
  transform was `translate(151px, -1215px)`: a client-px distance (39 - 1254) used as layout px. The error grows with
  the distance from the root: too low below scale 1, too high above scale 1. The user's screenshot shows the upper lines of the
  same popover cut off by the top of the window; their scale was not measured.
- The same `Positioner` is used by the tooltip (`frontend/src/ds/overlays.tsx:667`) and the select
  (`frontend/src/ds/forms.tsx:323`). Check both and fix them with the same change if they are wrong too.
- Fix the shared cause once. No per-caller offsets. `MapTooltipPositioner.tsx` is a different, own implementation.
- Portal order and layers stay (`frontend/src/styles/zIndexVariables.test.ts`, `FullscreenWindow.test.tsx`).

**2. Token info stays open after the pointer has left.**

- `TokenWithInfo` in `frontend/src/domains/map/components/Token.tsx` sets `armed` on `onMouseEnter` and starts a 500 ms timer.
- `armed` changes the element type around the target in `frontend/src/shared/ui/SmoothPopover.tsx`, so React removes the hovered
  `span` and mounts a new one. If the pointer is already gone, the removed node never reports `mouseleave`, nobody clears the
  timer, and the card opens and stays.
- Reproduced with synthetic events on 3 of 3 Frontier Tokens: the node did not survive the hover, and the card was open 1.2 s after
  the leave.
- The latch exists for a reason: hundreds of closed popovers must stay cheap, and T-0070 needs the first press to register. Keep both.
- Other `SmoothPopover` callers with a delayed hover open can have the same defect; check those that open from `onMouseEnter`.

## Steps

1. `frontend/src/ds/overlays.tsx` - popover (and tooltip, if affected) land at their anchor at any UI scale.
2. `frontend/src/ds/forms.tsx` - only if the select is affected.
3. `frontend/src/domains/map/components/Token.tsx`, `frontend/src/shared/ui/SmoothPopover.tsx` - leaving always cancels the
   pending open and closes the card, also when the leave happens during the first hover.
4. `frontend/src/domains/map/components/Token.test.tsx` - a fast pass over a token opens nothing; a normal hover opens and closes.
5. `+frontend/e2e/popover-scale.e2e.ts` - jsdom has no layout, so the position is proven in a browser: open a help popover in the
   top bar at UI scales below 1, equal to 1 and above 1.

## Done when

- At each of the three scales the popover is next to its button (gap no larger than its configured offset plus the arrow) and
  completely inside the window.
- A popover near the lower edge and one inside an open window are still placed correctly.
- A fast pass over a Frontier Token leaves no card; a normal hover shows it and leaving hides it.
- The first click on a token still selects the system (T-0070).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/ds src/shared/ui src/domains/map/components e2e
npx vitest --run src/ds src/shared/ui src/domains/map src/domains/tutorial src/styles
npx playwright test e2e/popover-scale.e2e.ts
```

## Out of scope

- The look of popovers, new help texts and new `?` buttons (T-0867).
- `frontend/src/api/actorIdentity.ts`, `frontend/src/domains/network/useBackendPush.ts`, `frontend/src/domains/account/**`: T-0836 has
  uncommitted work there.
