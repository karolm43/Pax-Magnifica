---
id: T-0491
title: Card reveal banner collapses to a chip and never covers a decision window or the reaction banner
status: open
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
