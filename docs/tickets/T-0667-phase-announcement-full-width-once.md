---
id: T-0667
title: Phase change is announced once, edge to edge, with its text centred
status: done
owner: designer
scope: frontend
created: 2026-12-16
---

## Goal

When a phase starts ("Action Phase begins"), I see one announcement that spans the whole width of the map area,
with title and subtitle centred on the same axis - no box covering half the screen with a gap beside it, and not
two announcements at once.

## Context

- User report 2026-12-16: "powiadomienie action phase begins jest tylko na połowę, jest luka; teksty
  niesymetrycznie w boxach, jedno niżej".
- Two things fire on the same phase change (explore 2026-12-16), both from
  `frontend/src/domains/game-shell/components/KeyMoments/PhaseSweep.tsx:72-73`:
  - the cinematic band `PhaseSweep` (`PhaseSweep.module.css:6-14` layer, `.band` `:16-33` gradient fading to
    transparent at both ends, `.line` `:42-50` `width: min(760px, 86vw)`, `.title` `:62-72` no line-height,
    `.band` padding `18px 0 20px`), mounted in `layouts/PannableMapView.tsx:202`;
  - the notice box `PhaseNoticePanel` (`PhaseNoticePanel/PhaseNoticePanel.tsx:24-118`, CSS `:10-25,55-84`,
    asymmetric padding `15px 18px 15px 20px` + 4 px left border) inside `Notifications/NotificationArea.module.css:6-23`
    (fixed `width: min(460px, calc(100vw - 32px))`, centred), text from `KeyMoments/keyMoments.ts:804-815`.
- Decision for this ticket (director, from the user's complaint): one phase announcement only - the band; the phase
  text does not also go to the notice box. Other notices keep using `PhaseNoticePanel`.
- Hard constraints: band spans the map viewport (left to right edge, under the top bar, never over the reaction
  banner slot); `docs/UI_DECISIONS.md` (e), (f); `frontend/src/ds/STYLE.md`; 12 px floor; `zIndexVariables.css`
  (`--z-phase-banner`); `prefers-reduced-motion`; does not block clicks.
- Tests: `KeyMoments/*.test.tsx`, `PhaseNoticePanel/*.test.tsx`, `Notifications/*.test.tsx` (grep), T-0276 behaviour
  (phase auto-advance notice) stays.

## Steps

1. Baseline shots of a phase change (strategy -> action, action -> status) at 1280, 1366, 1920.
2. `PhaseSweep.tsx` / `keyMoments.ts` - the phase change no longer also posts the notice box; band carries it.
3. `PhaseSweep.module.css` - edge-to-edge band, symmetric vertical padding, title/subtitle on one centre axis with
   explicit line-heights.
4. `PhaseNoticePanel.module.css` - symmetric inner spacing (content box equal left/right, icon/text/close on one
   centre line).
5. Tests updated (one announcement per phase change, by role); after shots.

## Done when

- One phase announcement, full width of the map area at all three widths; title and subtitle centred; no gap.
- Notice box for other notices has equal left/right content inset and vertically centred icon, text and close.
- Tests green; Opus shot check.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/KeyMoments src/domains/game-shell/components/PhaseNoticePanel src/domains/game-shell/components/Notifications
npx vitest --run src/domains/game-shell/components/KeyMoments src/domains/game-shell/components/PhaseNoticePanel src/domains/game-shell/components/Notifications
```

## Out of scope

- Phase flow logic (`src/core`), other key moments, the top bar.

## Result

Not executed. Superseded by T-0673 (director 2026-12-17, user: one large designer ticket per surface instead of
small ones); its problem list and the one-announcement decision are part of the T-0673 brief. No code changed.
