---
id: T-0494
title: Battle window - banners clear the Round header, "More below" cue never covers buttons, unit tags readable
status: done
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

In the combat window the held-play / reaction banner never covers the "Round N" title and step tracker (A); the
"More below" cue never covers headings, rows or the Roll / Announce retreat / Use buttons (B); battle unit tags show
the unit name instead of an ellipsis when there is room (G, battle part).

## Context

- Findings: `docs/audit/2026-12-13/WINDOWS_VERIFY.md` A, B, G (shots listed there); playtest recurrence pax-3p
  seq 432.
- A: `frontend/src/domains/battle/BattleOverlay.module.css:1432-1448` `.center` (Round title
  `BattleCenter.tsx:370-375`); banner `frontend/src/domains/game-shell/components/BottomHandDock/HeldPlayBanner.module.css:4-9`
  and `:28-31` (`body:has([data-fullscreen-overlay]) .banner { top: 10px }` - deliberately on the title bar).
  `--banner-slot-h` from `ReactionBannerShell.tsx:35,42-44`. Fix: `.center` (or the battle header) clears
  `--banner-slot-h`, keep the banner's top slot (AGENTS.md "Window layout": the banner owns the top slot).
- B: `BattleCenter.tsx:357-361,368,702`, `ScrollCue` `:233-234`; CSS `BattleOverlay.module.css:4567-4574`
  (`.cueDock` sticky, height 0), `:4582-4594` (`.scrollCue` 44 px absolute over content), sticky footers
  `:4533-4545`, `:4555-4563`. Fix: reserve the cue's height at the end of the scroll content, or make it a corner
  chip that never overlaps a button.
- G: `BattleOverlay.module.css:886-905` `.unitTag` (nowrap + ellipsis, max-width `max(var(--slot),129px)`); let it
  wrap to two lines or step the font down one role.
- Helpers: `frontend/src/shared/ui/MoreBelow/useMoreBelow.ts:21`, `MoreBelowCue.tsx:11-33`.
- Tests: `frontend/src/domains/battle/battleCenterLayout.test.tsx`, `ReactionBannerShell.test.tsx`,
  `frontend/src/shared/ui/MoreBelow/MoreBelow.test.tsx`.

## Steps

1. `BattleOverlay.module.css` / `BattleCenter.tsx` - header clears the banner slot; cue reserved or moved; unit
   tags wrap.
2. `HeldPlayBanner.module.css` - only if step 1 needs it (keep the top slot).
3. `battleCenterLayout.test.tsx` - the cue's reserved space exists when content overflows (or the cue is a corner
   chip, asserted by role/position class).
4. Visual check with the WINDOWS_VERIFY A and B shots' saves (`fuzz_reports/windows/` save names in the report)
   at 1366 and 1920; shot paths in `## Result`.

## Done when

- A, B and the battle part of G are gone in the step-4 shots; tests green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/battle src/domains/game-shell/components/BottomHandDock
npx vitest --run src/domains/battle src/shared/ui/MoreBelow src/domains/game-shell/components/BottomHandDock
```

## Out of scope

- `BottomHandDock.module.css` / `.tsx` (T-0492), `ReactionPauseBanner.tsx` (T-0484/T-0485), invasion window (T-0498).

## Progress

- Done: `BattleCenter.tsx` `useBannerClearance` writes `--banner-clear`; `.center` margin-top/max-height use it;
  `.cueDock`/`.scrollCue` are an in-flow opaque strip; `.unitTag` wraps. Tests in `battleCenterLayout.test.tsx`.
- tsc: only errors in `src/domains/offers/AbilityPrompts.test.ts` (another agent's file). eslint clean.
- vitest green; Playwright shots taken at 1366/1920; audit shots/catalogue restored from backup. Done.

## Result

Files (only the Owns list; `HeldPlayBanner.module.css` not needed, the banner keeps its top slot):
- `frontend/src/domains/battle/BattleCenter.tsx` - `useBannerClearance` reads `--banner-slot-h` (the
  banner's bottom edge, `ReactionBannerShell.tsx:35`) and writes `--banner-clear` = how far the banner reaches
  into the field (+8 px, 0 without a banner) on `.center`; refreshed by a MutationObserver on `<html>` style,
  a ResizeObserver on the field and window resize. Cue doc comment updated.
- `frontend/src/domains/battle/BattleOverlay.module.css` - A: `.center` `margin-top: var(--banner-clear)` and
  `max-height: calc(100% - var(--banner-clear))`. B: `.scrollCue` is an in-flow opaque strip (no fade, no
  `position: absolute`); first row of the assign-hits / Close-battle footer with a hairline, or its own sticky
  `.cueDock` with real height at the column's end. G: `.unitTag` wraps (`white-space: normal`, `text-wrap:
  balance`, `width: max-content` up to the old 129 px cap), so "Crimson Legionnaire I" reads on two lines.
- `frontend/src/domains/battle/battleCenterLayout.test.tsx` - 7 new tests: strip in flow and opaque, dock
  reserves height, cue is the first row of the assign box ahead of Auto/Clear/Confirm (by role), banner
  clearance 0 -> 108 px -> 0 as the var changes, no push when the banner ends above the field, unit tag wraps.

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json`: no errors in owned files; the only errors are TS6133 unused imports
  in `src/domains/offers/AbilityPrompts.test.ts` (another agent's work in progress, untouched).
- `npx eslint src/domains/battle src/domains/game-shell/components/BottomHandDock`: no issues.
- `npx vitest --run src/domains/battle src/shared/ui/MoreBelow src/domains/game-shell/components/BottomHandDock`:
  60 files, 523 tests passed.
- `npm run build` skipped (no import/asset/Vite change beyond one in-repo import).

Visual check (`AUDIT_ONLY=<3 saves> npx playwright test -c e2e/audit/playwright.audit.config.ts`; the audit
shots and `catalogue.json` were backed up first and restored after, so the WINDOWS_VERIFY evidence is unchanged).
After-shots in `fuzz_reports/windows/t0494/`:
- A `42b9e06b_1366.png`, `42b9e06b_1920.png`: Round title and step track start below the two-row banner.
- B `28cf224b_1366.png`, `28cf224b_1920.png`, `42b9e06b_1366.png`: the cue sits in its own strip (dock or top
  row of the assign box); no button, heading or row shows through it. At 1920 the column fits and has no cue.
- G `053ee3ca_1366.png`: tag reads "Crimson / Legionnaire I" (was "Crimson Legionn...").

For the orchestrator:
- `053ee3ca_1920.png`: the Mahact attacker's unit is not on the field (it was in the 2026-12-13 shot). It is
  not from this ticket: it stays missing with each of my changes switched off in turn (`_nohook`, `_nowidth`,
  `_nowrap` shots). Ten frontend commits and other agents' uncommitted edits landed since that shot. A clean
  HEAD run could not be done here (the temporary `git checkout` was denied). Worth a quick look; it may be
  entry-animation timing in the sweep.
- While it sticks, the assign-hits box (T-0436 design) still covers the column content scrolling behind it.
  That is ordinary sticky-footer scrolling, but at 1366 it hides most of the status line until you scroll.

### Attempt 2

Reviewer items (same files only):
- NIT reduced motion: `BattleOverlay.module.css` reduced-motion block (`.center { transition: none; }`, ~:3597)
  turns off the new margin-top/max-height slide; asserted in the banner test.
- NIT stale comment: `.scrollCueBtn` (~:4619) comment now says only the icon gap is set; the redundant
  `pointer-events: auto` is gone (the strip has no fade to click through).
- NIT test count: attempt 1 added **6** tests, not 7. Attempt 2 adds a 7th: "stops watching the banner and
  the window when the column unmounts" (`MutationObserver.disconnect` and a `resize` listener removal on
  unmount; a later `--banner-slot-h` change writes nothing). The file now has 17 tests (10 old + 7 new).

### Anti-vacuity

Each fix was reverted in the working tree by hand (back to HEAD's lines), then
`npx vitest --run src/domains/battle/battleCenterLayout.test.tsx` was run and the fix restored:
- A (hook call disabled + `.center` back to `max-height: 100%`, no margin-top): **3 failed** / 14 passed -
  "drops the column below the banner's bottom edge…", "never pushes the column when the banner ends above the
  field", "stops watching the banner and the window when the column unmounts".
- B (`.cueDock` back to `height: 0; margin-top: -12px`, `.scrollCue` back to the absolute gradient fade):
  **2 failed** / 15 passed - "is an in-flow opaque strip…", "reserves its height in the dock…". The third B
  test ("first row of the assign-hits footer") passes on HEAD too: the cue was already the box's first DOM
  child; it guards the order, not the fix.
- G (`.unitTag` back to `nowrap` + `ellipsis`, no `width: max-content`): **1 failed** / 16 passed - "wraps a
  long name instead of cutting it with an ellipsis".
- After restoring all three: 17/17 pass; `git diff` shows the final versions (margin-top, strip, wrap lines
  checked by grep).

QA (frontend/):
- `npx tsc --noEmit -p tsconfig.app.json`: no errors outside `src/domains/offers/AbilityPrompts.test.ts`
  (TS6133 unused imports, another agent's file, untouched).
- `npx eslint src/domains/battle src/domains/game-shell/components/BottomHandDock`: no issues.
- `npx vitest --run src/domains/battle src/shared/ui/MoreBelow src/domains/game-shell/components/BottomHandDock`:
  60 files, 524 tests passed.
- No new screenshots (not requested); `npm run build` skipped.
