---
id: T-0494
title: Battle window - banners clear the Round header, "More below" cue never covers buttons, unit tags readable
status: open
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
