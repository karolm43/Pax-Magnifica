---
id: T-0434
title: Reaction and held-play banners share one fixed top slot that nothing covers; never two banners stacked
status: open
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
