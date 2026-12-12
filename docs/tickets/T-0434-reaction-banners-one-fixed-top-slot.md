---
id: T-0434
title: Reaction and held-play banners share one fixed top slot that nothing covers; never two banners stacked
status: done
owner: designer
scope: frontend
created: 2026-12-12
---

## Goal

A reaction window or a held-play ("You play: Maneuvering Jets") banner always appears in the same place: a
fixed slot at the top of the map, under the top bar. No decision window, strategy secondary, Decisions panel or
strategy-card fan is drawn over it, and two banners are never painted on top of each other (the second one waits
in the same slot or both show as two rows of one shell).

## Context

- Layout rule (user decision 2026-12-09): see T-0433 / `docs/tickets/T-0294-window-sweep-rerun-and-visual-review.md:54-56`.
- Findings this closes (`docs/audit/2026-12-09/WINDOWS_REVIEW.md`): item 2 (strategy secondary covers the
  banner, shots 08.2, 08.3, 26.1, 25.4), item 3 (banner on the "Strategy phase" header / over the card fan,
  23.1, 09.3, 28.4), N8 second half (two banners stacked, second timer showing through, 07.4, 08.3),
  N10 (held-play banner floats mid-map, 08.1).
- Shell: `frontend/src/domains/game-shell/components/BottomHandDock/ReactionBannerShell.tsx:21,27,38` - portals
  into an offered slot (`reactionBannerSlot:15`, used by `CouncilStatus`) else renders floating with
  `HeldPlayBanner.module.css:6`.
- Position: `BottomHandDock/HeldPlayBanner.module.css:1-10` (`position:fixed; bottom: calc(--hand-dock-clear + 70px);
  z-index: var(--z-hold-banner, 3070)`); moves to the top only conditionally: `:22-25`
  (`body:has([data-decision-zone])`), `:29-32` (fullscreen overlay), `:80-81` (`[data-in-row]` static).
- Both banners mount unconditionally: `BottomHandDock.tsx:514` (HeldPlayBanner) and `:526` (ReactionPauseBanner);
  each wraps the shell (`HeldPlayBanner.tsx:72`, `ReactionPauseBanner.tsx:72`) - same slot, same z-index, no
  mutual exclusion.
- Layers: `frontend/src/styles/zIndexVariables.css` - `--z-phase-banner:2450` (:40), `--z-hold-banner:3070` (:50),
  `--z-app-modal:3500` (:60). Decisions column and floating AppModals sit at 3500, above the banner.
- T-0423 and T-0424 also edit `ReactionPauseBanner.tsx`, `HeldPlayBanner.tsx`, `BottomHandDock.tsx` - this ticket
  runs after both.

## Steps

1. `HeldPlayBanner.module.css` - one unconditional top placement: `top: calc(var(--map-viewport-top) + 8px)`,
   centred, `bottom:auto`; keep the fullscreen-overlay variant (`:29-32`) and the in-row variant (`:80-81`).
2. `zIndexVariables.css` - raise `--z-hold-banner` above `--z-app-modal` (and below `--z-tooltip`), with a comment
   citing the 2026-12-09 rule.
3. `BottomHandDock.tsx` (+ `ReactionBannerShell.tsx` if needed) - when both a held play and a reaction pause are
   live, render ONE shell with two rows (held play first), not two floating shells.
4. Decision windows that would overlap the slot get their top offset below it: floating `AppModal`
   (`frontend/src/shared/ui/AppModal.tsx:38-39`) reads a CSS var `--banner-slot-h` set by the shell while a banner
   is shown (0 otherwise). Do not move any window horizontally in this ticket.
5. Tests: extend the existing BottomHandDock banner tests (role-based) - both live -> exactly one
   `region`/banner landmark containing both rows.

## Done when

- In the dev UI page and a live game: banner always at the top slot; secondary modal, Decisions panel and the
  card fan never cover it; never two banners overlapping.
- `windows.audit.ts` `not-covered` passes for `[data-reaction-banner]` on the shot keys listed above (checked in
  the T-0294 re-run, not here).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock src/shared/ui src/styles
npx vitest --run src/domains/game-shell/components/BottomHandDock src/shared/ui src/styles
```

## Out of scope

- Banner content (Play buttons = T-0423, recent moves = T-0424). Decisions column collapse (T-0435).
- Backend.

## Progress

- Design: `ReactionBannerStack` (in `ReactionBannerShell.tsx`) renders one frame `<aside data-reaction-banner>`
  while a held play or a reaction pause is live; each banner's `ReactionBannerShell` portals its row
  (`role=status`, own label) into that frame, so banner hooks never remount. Standalone shell (tests, Council
  harness) unchanged. New `--z-reaction-banner` instead of raising `--z-hold-banner` (shared with HoldControls
  and ClaimableObjectivesBanner, out of scope).
- Done: shell/stack, BottomHandDock wiring, CSS top slot, z var, AppModal `--banner-slot-h`, new
  `ReactionBannerShell.test.tsx` (7 green). QA green, anti-vacuity done, Result written.

## Result

Files (all under `frontend/src/`):
- `domains/game-shell/components/BottomHandDock/ReactionBannerShell.tsx` - new `ReactionBannerStack`: while a
  held play or reaction pause is live it draws ONE frame (`<aside data-reaction-banner role=region>`, Council
  portal and `data-in-row` kept); each `ReactionBannerShell` portals its row (`role=status`, own label,
  `order` 0 = held play, 1 = pause) into it. Banner components stay put in the tree, so timers/effects never
  remount when a second window joins. Outside a stack (Council harness, unit tests) the shell is its own
  frame as before. A floating frame writes `--banner-slot-h` (its bottom edge, px) on `<html>` via
  ResizeObserver and clears it on close.
- `.../BottomHandDock/BottomHandDock.tsx` - both banners wrapped in the stack; frame label = "Sabotage
  window" / "Reaction window" / "Sabotage and reaction windows". ClaimableObjectivesBanner moved after it
  (unchanged).
- `.../BottomHandDock/HeldPlayBanner.module.css` - one unconditional top placement
  `top: calc(var(--map-viewport-top) + 8px)`, `bottom:auto`, capped `max-height` + scroll; the
  `body:has([data-decision-zone])` rule is gone (now the default); fullscreen-overlay and in-row variants
  kept. Stack/row layout + divider; RecentActivity list capped (`.text ul` 96 px floating / 64 px in-row,
  scroll); `.text span` -> `.text > span` (T-0424 review).
- `.../BottomHandDock/HeldPlayBanner.tsx`, `ReactionPauseBanner.tsx` - `order` prop only.
- `styles/zIndexVariables.css` - new `--z-reaction-banner: 3550` (above `--z-app-modal` 3500, below
  `--z-tooltip` 4500), comment cites the 2026-12-09 rule.
- `shared/ui/AppModal.tsx` - non-fullscreen windows get `paddingTop: max(<own gap>, --banner-slot-h + 8px)`
  on the frame (`centered` -> `--ds-space-md`, else `yOffset`); caller `styles.inner` still wins. No
  horizontal move.
- `.../BottomHandDock/ReactionBannerShell.test.tsx` (new, 7 tests, role-based): both live -> exactly one
  region with two status rows, held play `order` 0; single live -> frame named after the window; none ->
  no frame; second window joining keeps the first row node (no remount); `--banner-slot-h` set/cleared;
  AppModal centred frame reads `--banner-slot-h`, fullscreen does not.

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json` -> exit 0.
- `npx eslint` on the 6 changed ts/tsx files -> exit 0.
- `npx vitest --run src/domains/game-shell/components/BottomHandDock src/shared/ui src/styles
  src/domains/offers src/domains/agenda` -> 61 files, 414 tests passed (agenda added for the Council
  in-row banner suite `CouncilMessages.test.tsx`).

### Anti-vacuity run

- Broke the stack (`ReactionBannerShell`: `if (frame === undefined || true)` -> always its own frame) and the
  AppModal offset (`inner` -> `slotStyles.inner`): `ReactionBannerShell.test.tsx` -> 4 failed / 3 passed
  (both-live one region, single-live frame name, no-remount, AppModal centred offset). Restored -> 7 passed.

Skipped: `npm run build` (no asset/Vite change); Playwright single-window check (ticket defers
`not-covered` / `banner-top-slot` to the T-0294 re-run); backend QA (frontend-only).

For the orchestrator:
- Deviation from step 2: `--z-hold-banner` is NOT raised - it is shared by `HoldControls.module.css:71` and
  `ClaimableObjectivesBanner.module.css:7` (out of scope), which must not sit above modals. The banner
  uses the new `--z-reaction-banner` instead.
- `e2e/audit/windows.audit.ts:691-693` `markerFor`: when BOTH a held play and a reaction pause are live the
  frame is named "Sabotage and reaction windows", so `[data-reaction-banner][aria-label='Sabotage window']`
  no longer matches on combined keys (07.4, 08.3, 09.3...). The T-0294 re-run should match the row
  instead: `[data-reaction-banner] [data-reaction-row][aria-label='Sabotage window']` (or accept either).
  Single-window keys are unaffected.
- Risk to verify live: the banner now sits above NON-floating (modal) AppModals. Base UI may treat a click
  on the banner as an outside press (closing a `closeOnClickOutside` modal) or keep it inert. Floating
  decision windows ignore outside presses, so the common in-game case is fine; not checked in a browser.

### Attempt 2 (sweep selector, builder)

Closes the reviewer SHOULD_FIX on `windows.audit.ts:691-693`: on combined keys (07.4, 08.3, 09.3, 26.1)
`PRIORITY` picks `heldPlay`, but the merged frame is named "Sabotage and reaction windows", so the old
frame-label selector reported `expectedSeen=false`.

Files:
- `frontend/e2e/audit/windowChecks.ts` - new pure `reactionBannerMarker(label)`:
  `[data-reaction-banner][aria-label='X'], [data-reaction-banner] [data-reaction-row][aria-label='X']`.
  Matches the frame when a single window is live and its row when both share the slot (verified against
  the real attributes: `ReactionBannerShell.tsx:91-99` puts `data-reaction-banner` + label on the frame,
  `:153-160` puts `data-reaction-row` + the window's own label on the row; `HeldPlayBanner.tsx:83` =
  "Sabotage window", `ReactionPauseBanner.tsx:85` = "Reaction window").
- `frontend/e2e/audit/windows.audit.ts` - `markerFor` uses it for both `heldPlay` and `reactionPause`
  (the pause marker had the same problem when the pause is primary while both banners are live).
- `frontend/e2e/audit/windowChecks.test.ts` - 4 jsdom tests against real DOM: lone frame (single case),
  combined frame with two rows (both markers), no cross-match / row without frame, nothing mounted.

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.node.json` -> exit 0.
- `npx eslint e2e/audit/windows.audit.ts e2e/audit/windowChecks.ts e2e/audit/windowChecks.test.ts` -> exit 0.
- `npx vitest --run e2e/audit/windowChecks.test.ts` -> 30 passed.

Anti-vacuity: reverted `reactionBannerMarker` to the old frame-only selector -> 1 failed / 29 passed
("matches each row when both windows share one frame named after both",
`expected false to be true` at `windowChecks.test.ts:147`); restored -> 30 passed.

Skipped: the sweep itself (not run, per the ticket); no `frontend/src` change.
