---
id: T-0872
title: Popovers open at their button at every UI scale, map token info closes when the pointer leaves
status: done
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

## Result

Cause 1 (scale): `#ds-portal-root` stands at the end of the page with height 0 and is the offsetParent of every
Base UI Positioner. Floating UI derives the ancestor scale as `rect/offsetSize`; at height 0 the Y scale falls
back to 1, so under CSS `zoom` client px were written into a layout-px transform. Fix (once, shared):
`ensurePortalRoot` in `frontend/src/ds/overlays.tsx` gives the root `height: 1px` (inline, with a comment), so
the scale is detectable on both axes. Affected by the same cause, fixed by the same change: the ds `Tooltip`
(same Positioner + portal — measured in the e2e, see below) and the ds `Select` in
`frontend/src/ds/forms.tsx` (same BaseSelect Positioner + portal by construction; `forms.tsx` needed no edit
and the select was not separately measured). `MapTooltipPositioner` untouched.

Cause 2 (stuck token info): shared fix in `frontend/src/shared/ui/SmoothPopover.tsx`. The dormant and armed
branches now render the same provider elements around `children`, and `SmoothPopover.Target` always renders
the ds target (clone + anchor ref), so the target keeps its DOM node across the arming transition and a leave
during the first hover always fires `mouseleave` on the live node. Only the dropdown mounts the Base UI
root/portal (once armed, mirroring the ds outside-press/Escape close logic); closed popovers still pay only
contexts + a state slot + a ref callback, and the Token latch (arm on enter, T-0070) is unchanged in behaviour.
`PopoverContext`/`PopoverOptions` are now exported from `ds/overlays.tsx` and re-exported in `ds/index.ts`
(extra file, neighbour). Checked other `SmoothPopover` callers: Token is the only delayed-hover caller with a
latch (StrategyCardPicker/TurnControls pass `armed` always; PlanetCard opens on click) — no other caller
needed a touch. `Token.tsx` changed only its latch comment.

Changed files: `frontend/src/ds/overlays.tsx`, `frontend/src/ds/index.ts`,
`frontend/src/shared/ui/SmoothPopover.tsx`, `frontend/src/domains/map/components/Token.tsx` (comment),
`frontend/src/domains/map/components/Token.test.tsx`, `+frontend/e2e/popover-scale.e2e.ts`, this ticket.

QA (in `frontend/`, real output):
- `npx tsc --noEmit -p tsconfig.app.json` → exit 0, no output (no errors in the other builder's files either).
- `npx eslint src/ds src/shared/ui src/domains/map/components e2e` → exit 0 (after removing a stray
  `eslint-disable` comment for a rule that is not loaded).
- `npx vitest --run src/ds src/shared/ui src/domains/map src/domains/tutorial src/styles`
  → `Test Files 96 passed (96)`, `Tests 761 passed (761)`.
- `npx playwright test e2e/popover-scale.e2e.ts` → `1 passed (1.7m)`: at UI scales 0.85 / 1 / 1.25 (3440x1080,
  automatic scale 1, slider = effective scale, asserted from `--ui-scale`) it measures client-px gaps and
  window bounds for the top-bar help popover, a ds Tooltip on the top-bar Settings lens, the help popover
  inside the open tactical-action panel, and a planet-card popover anchored in the bottom hand dock. Two
  earlier runs failed on the errors fixture (transient console/5xx collected by `fixtures.ts`); the final two
  runs (post-restore and tooltip-inclusive) passed clean. Skipped: none of the ticket QA. The select is
  covered by construction (same portal), not by a browser measurement.

Test note: the pre-existing "plain click" Token test was vacuous (the remount swallowed the click and the
mock was never cleared between tests, so the count stayed at the previous test's 1). The mock is now cleared
in `afterEach`, so that test genuinely asserts the first click registers (T-0070).

### Anti-vacuity

Popover scale fix (portal height): disabled by commenting out `root.style.height = "1px"` in
`ensurePortalRoot`, ran the e2e →
`scale 0.85: top popover gap within offset+arrow` — `Expected: <= 19.6`, `Received: 165.22`
(`e2e/popover-scale.e2e.ts:315`). Restored the line, re-ran → `1 passed`.

Token fix: disabled `SmoothPopoverTarget`'s stable rendering (dormant branch returned the child bare again),
ran `Token.test.tsx` → 2 failures, incl. the new fast-pass test at
`expect(entered.isConnected).toBe(true)` (`Token.test.tsx:94`, received `false`) and the plain-click test
(`expected "spy" to be called 1 times, but got 0`). Restored, re-ran → `5 passed (5)`.

Open questions: none.

### Attempt 2

1. (Must) Portal roots out of flow: `#ds-portal-root`/`#ds-scene-portal-root` are now
   `position:absolute; top/left/right:0; height:1px; pointer-events:none` in
   `frontend/src/ds/base.css` (the measurable box stays, the inline height in
   `ensurePortalRoot` is gone). Direct children opt back in via
   `#ds-portal-root > *, #ds-scene-portal-root > * { pointer-events:auto }`, with two
   stronger exceptions keeping their own `none`: `.modalInner` (`ds.module.css`, so outside
   clicks reach the backdrop) and the tutorial rings/line (`TutorialSpotlight.module.css`).
   E2E proof: on `/` with both roots mounted (scene root via the overlays module import),
   `scrollHeight == clientHeight` and `scrollWidth == clientWidth` at 0.85/1/1.25, roots
   assert absolute + click-through + offsetHeight > 0; popover gaps still hold at all
   scales, plus a SmoothPopover measured on the scrolled `/rules` page (inner scroller).
2. (Should) De-duplicated: `BasePopover.Root` with its onOpenChange moved into ds
   `PopoverDropdown` once (logic verbatim). `SmoothPopover` is back on
   `Popover`/`Popover.Target`/`Popover.Dropdown` + `DormantContext` only — no Base UI
   import, no context exports (removed from `ds/index.ts` and `overlays.tsx`), no `useMemo`.
   All ds Popover users pair Root+Target+Dropdown (checked: HelpPopover, AudioSettingsButton,
   TabDropdownView, TacticalTrail, ThemeSwatches, SeatRow, ReactionSettings, DevUiPage), so
   moving the root into the dropdown changes nothing for them; `DecisionColumn.test.tsx`'s
   mount-open Popover still renders its content. Target node still survives arming (Token
   tests + e2e green).
3. (Should) Dormant stays cheap: ds `PopoverTarget` now uses a stable `useCallback` merged
   ref (no detach/attach on parent re-renders); `PopoverRoot` keeps the anchor in a ref and
   only syncs it into state when a dropdown mounts (`syncAnchor`), with memoized context
   values — so a dormant popover (no dropdown mounted) gets no state update on mount.
   New `frontend/src/shared/ui/SmoothPopover.test.tsx`: a dormant popover attaches the
   target ref exactly once across mount + 3 parent re-renders (probe renders once per
   parent render), and the same node survives arming/opening.
4. (Should) Shared board scenario moved to `frontend/e2e/tacticalScenario.ts`
   (`createScenario`, `boardZoom`, `clickTileAt` with an optional budgeted click,
   `dismissStartOverlays`), used by both specs. `tactical-flow.e2e.ts` keeps a thin
   budgeted `clickTile` wrapper; its click budget is unchanged (see QA).
5. (Small) `+6` slack is now `ROUNDING_PX` with a comment (fractional client px at
   zoom 0.85/1.25 + Floating UI DPR rounding; defect is 100px+). In-Modal measurements:
   the battle scene window's help popover (ds Dialog/FullscreenWindow, flown to in the
   same scenario) and one ds Select inside the God Mode player-editor AppModal — both
   measured at scale 1. (The lobby-creator slice cards are not in a Modal at that stage,
   and Settings/pass-confirm modals contain no tooltip/help.) Token test added: unmounting
   during the hover delay clears the timer (`vi.getTimerCount()` 1 → 0).

Changed files (attempt 2): `frontend/src/ds/overlays.tsx`, `frontend/src/ds/base.css`,
`frontend/src/ds/ds.module.css`, `frontend/src/ds/index.ts` (exports removed),
`frontend/src/shared/ui/SmoothPopover.tsx`, `frontend/src/domains/tutorial/TutorialSpotlight.module.css`,
`frontend/src/domains/map/components/Token.test.tsx`, `+frontend/src/shared/ui/SmoothPopover.test.tsx`,
`frontend/e2e/popover-scale.e2e.ts`, `frontend/e2e/tactical-flow.e2e.ts` (shared-module rewiring only),
`+frontend/e2e/tacticalScenario.ts`, this ticket. T-0837 files untouched.

QA (attempt 2, real output):
- `npx tsc --noEmit -p tsconfig.app.json` → exit 0.
- `npx eslint src/ds src/shared/ui src/domains/map/components e2e` → exit 0.
- `npx vitest --run src/ds src/shared/ui src/domains/map src/domains/tutorial src/styles
  src/domains/game-shell src/domains/cards src/domains/player src/domains/strategy`
  → `Test Files 254 passed (254)`, `Tests 1804 passed (1804)`.
- `npx playwright test e2e/popover-scale.e2e.ts e2e/tactical-flow.e2e.ts` → `3 passed (5.1m)`
  (both popover-scale tests incl. battle-window help and in-Modal Select; tactical-flow
  click budget unchanged, all steps slack 0). Two intermediate runs failed on transient
  `createRoot` console warnings coinciding with the parallel T-0837 builder's edits/HMR in
  the same tree; the final combined run is clean.

### Anti-vacuity (attempt 2)

Point 1: temporarily changed both roots back to `position: relative` in `base.css`, ran the
scroll-height test → `scale 0.85: portal root out of flow — Expected: "absolute", Received: "relative"`.
Restored `absolute`; the combined run above passes.

Point 3: temporarily restored the old churn in `overlays.tsx` (fresh merged ref per render +
anchor always written to state), ran `SmoothPopover.test.tsx` → both tests failed with ref-spy
call pairs `[null], [node]` repeating (`expected [[node]]` at `SmoothPopover.test.tsx:73` etc.).
Restored the stable ref + ref-only anchor; tests pass (8/8 with Token tests).

### Attempt 3

1. Portal opt-in is now zero-specificity (`:where(#ds-portal-root) > *, :where(#ds-scene-portal-root) > *`
   in `ds/base.css`), so a surface's own class rule beats it at any stylesheet order — dev or
   production bundle. Deleted what that made unnecessary: the ring/line exception in
   `TutorialSpotlight.module.css` and the dead `:global(#ds-portal-root) > .modalInner` rule in
   `ds.module.css` (both files are back to their pre-T-0872 state). Comment corrected: Base UI
   puts its `data-base-ui-portal` wrapper directly under the root and `.modalInner` sits deeper,
   keeping its own `none` over the inherited `auto`; the rings (direct `createPortal` children)
   keep `none` from their own class rule. Verified in the browser (below): a real element with
   the module's ring class under the root computes `pointer-events: none`, the callout `auto`.
2. `PopoverRoot` is back to `({ children, ...options }: PopoverProps)` with
   `<PopoverOptions value={options}>` — the 22-prop re-declaration and its memo are gone. The
   PopoverContext memo, anchor ref and sync-on-dropdown-mount are kept; the close-flag defaults
   live in `PopoverDropdown`'s destructuring as before. `SmoothPopover.test.tsx` stays green
   (stable ref, one probe render per parent render).
3. E2E: header comment corrected (battle-window help + God Mode editor Select, not a
   lobby-creator Modal). The scrolled `/rules` measurement now runs at scale 0.85 (asserted
   from `--ui-scale`; the zoom bug cannot show at 1), with the gap bound scaled by 0.85.
   Added computed `pointer-events` checks: real elements carrying the TutorialSpotlight
   module's ring/callout classes appended under `#ds-portal-root` compute `none`/`auto`
   (a live tutorial spotlight was disproportionate to reach in this spec).

Ports :8100/:5273 were free at the final run (checked). T-0837 files untouched; no errors
were reported from them.

QA (attempt 3, real output):
- `npx tsc --noEmit -p tsconfig.app.json` → exit 0.
- `npx eslint src/ds src/shared/ui src/domains/tutorial e2e` → exit 0.
- `npx vitest --run src/ds src/shared/ui src/domains/map src/domains/tutorial src/styles`
  → `Test Files 97 passed (97)`, `Tests 764 passed (764)`.
- `npx playwright test e2e/popover-scale.e2e.ts` → `2 passed (2.6m)` (main scales test incl.
  battle-window help + in-Modal Select; portal-roots/scrolled test incl. ring check at 0.85).

### Anti-vacuity (attempt 3)

Ring check: temporarily dropped `:where()` from the portal-root selector in `base.css`
(ID specificity beats the ring's class rule), ran the portal-roots test → red:
`tutorial ring stays click-through under the portal root — Expected: "none", Received: "auto"`.
Restored `:where(...)`; re-ran → `1 passed (48.7s)`, and the full-file run above is green.
