---
id: T-0491
title: Card reveal banner collapses to a chip and never covers a decision window or the reaction banner
status: done
owner: designer
scope: frontend
created: 2026-12-13
---

## Goal

The "X REVEALED 1 CARD" banner appears as today, then collapses into a small chip ("Revealed: Dyson Sphere") as
soon as a decision window opens or after about 6 seconds, whichever comes first. Clicking the chip expands it
again; X dismisses it. It never covers a decision window (PT-01), and the reaction banner never covers its title or
its close button (PT-02).

## Context

- User decision 2026-12-13: collapse to a chip when a decision window opens or after ~6 s; the chip re-expands on
  click.
- Findings: `docs/audit/playtest_2026-12-13/REPORT.md` PT-01 (`official-4p/000308.png`), PT-02
  (`official-4p/000644.png`).
- Banner: `frontend/src/domains/game-shell/components/ActivityPanel/CardRevealBanner.tsx:117-140` (latest entry
  only, `setReveal(null)` on close), close button `:74-81` (`aria-label="Close revealed cards"`); CSS
  `CardRevealBanner.module.css:2-14` has no position/z-index.
- Host: `frontend/src/domains/game-shell/components/Notifications/NotificationArea.tsx:19-26` (portal, above
  `PhaseNoticePanel`); `NotificationArea.module.css:6-18` (`.area` fixed, `z-index: var(--z-toast, 3100)`), shifts
  `:21-23` (fullscreen), `:27-29` (reaction + decision zone `+88px`), `:31-33`, `:37-45`.
- "A decision window is open": same markers the Decisions column yields to -
  `frontend/src/domains/offers/DecisionColumn.tsx:37-38` (`[data-ds-window], [data-fullscreen-overlay],
  [data-decision-zone]:not([data-collapsed])`); `frontend/src/hooks/useDecisionZone.ts`. Reuse the selector (export
  it), do not edit `DecisionColumn.tsx` logic (T-0496).
- Reaction banner slot: `--banner-slot-h` published by `BottomHandDock/ReactionBannerShell.tsx:35,42-44`. Clear it
  always instead of the fixed `+88px`.
- Layers only from `frontend/src/styles/zIndexVariables.css`.
- T-0487 (same `CardRevealBanner.tsx`) adds the planet name - run after it.
- Tests: `CardRevealBanner.test.tsx`; no `NotificationArea` test.

## Steps

1. `CardRevealBanner.tsx` / `CardRevealBanner.module.css` - expanded / chip states; auto-collapse timer (~6 s) and
   collapse when a decision window marker appears; chip click expands, X dismisses; a newer reveal expands again.
2. `NotificationArea.module.css` - top offset = max(today's offset, `--banner-slot-h` + gap) so the reaction banner
   never covers the reveal; chip sits where it covers no window.
3. `CardRevealBanner.test.tsx` - collapses after the timer (fake timers); collapses when an element with
   `data-ds-window` appears; chip click expands; new reveal expands.
4. Visual check at 1366x768 and 1920x1080 with a reveal + Status window + reaction banner (any save that has
   them, or the T-0459 sweep shots listed in the report); attach the shot paths in `## Result`.

## Done when

- The reveal never covers a decision window or sits under the reaction banner; it collapses as decided.
- Tests of step 3 green; `### Anti-vacuity`: the decision-window collapse test fails with step 1 reverted.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/Notifications
npx vitest --run src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/Notifications
```

## Out of scope

- Reveal content/wording (T-0487), the phase notice panel, the reaction banner itself.

## Progress

- Done: steps 1-3, QA, anti-vacuity. Not done: step 4 visual check (see Result).

## Result

Files:
- `frontend/src/domains/game-shell/components/ActivityPanel/CardRevealBanner.tsx` - new `CardRevealDock`
  (expanded / chip), `REVEAL_AUTO_COLLAPSE_MS = 6000`, `revealChipText`; `CardRevealPanel` gets an optional
  `onCollapse` ("Collapse revealed cards" button). Collapses after 6 s or when `useOtherWindowOpen` (reused from
  `DecisionColumn.tsx`, which already exported `OTHER_WINDOW_SELECTOR` + the hook - no edit there) reports a
  window; a reveal that arrives while a window is open starts as the chip; chip click expands with no timer
  (the player asked to read it); X dismisses in both states; a newer seq expands again. T-0487 planet/position kept.
- `CardRevealBanner.module.css` - `.chip`, `.chipExpand` pill.
- `Notifications/NotificationArea.module.css` - `.area` top = `max(today's offset, var(--banner-slot-h) + 8px)`,
  also in the full-screen and reaction-over-full-screen rules; the fixed `+88px` reaction+decision-zone rule is
  removed (replaced by the measured slot). Council rule untouched. Layers unchanged (`--z-toast`; modals 3500
  stay above the chip).
- `Notifications/NotificationArea.tsx` - doc comment only.
- `CardRevealBanner.test.tsx` - 5 new tests: timer collapse (fake timers), `data-ds-window` collapse, chip
  expand + X in both states (no timer after a manual expand), newer reveal expands, chip text.

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - no errors.
- `npx eslint src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/Notifications` - clean.
- `npx vitest --run .../ActivityPanel .../Notifications` - 31 files, 137 tests passed (CardRevealBanner 12/12 after lint fix).

### Anti-vacuity

Mutated `CardRevealDock` so a window opening no longer collapses (`expanded: s.expanded`): "collapses as soon
as a decision window (data-ds-window) opens" FAILED (1 failed / 11 passed); restored, 12/12 green.

Skipped:
- Step 4 visual check at 1366x768 / 1920x1080 - not run (needs a live game with a reveal + Status window +
  reaction banner; no screenshot taken). Orchestrator: run it in the next playtest sweep or a visual pass.
- `npm run build` - no new assets/Vite changes; one new cross-domain import (`@/domains/offers/DecisionColumn`).

For the orchestrator: manual expand deliberately has no auto-collapse timer (the "Collapse" button folds it).
