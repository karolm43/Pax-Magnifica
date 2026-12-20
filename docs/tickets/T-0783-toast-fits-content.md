---
id: T-0783
title: Notice toast fits its content - no empty field before the close button
status: done
owner: designer
scope: frontend
created: 2026-12-19
---

## Goal

A toast (e.g. Notice "Winnu: captured") is as wide as its content: no empty field between the text and the close (x)
button. User (2026-12-19, Polish): "jest treść a potem jest puste pole do zamknięcia, niech to będzie wyśrodkowane
albo coś, nie lubię pustego miejsca".

## Context

- User screenshot: a wide dark toast with an info icon, title "Notice", body "Winnu: captured" and the x far to the
  right; about half the toast is empty.
- Find the toast/notification component in `frontend/src/ds/` or `frontend/src/shared/` (grep the toast provider)
  and its CSS. Every toast kind uses it - fix it once.

## Steps

1. Size the toast to its content (min/max width tokens, close button next to the content); long texts still wrap at
   a max width.

**User decision 2026-12-20 (Polish): NO screenshots, one pass; the user checks it in the game.**

## Done when

- Short toasts have no empty band before the close button; long toasts wrap at the max width; stacking/position
  unchanged; QA below green.
- No screenshots, no e2e runs.
- No behaviour, request or label change.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint <toast component folder>
npx vitest --run <toast component folder> src/styles
```

## Out of scope

- Backend; game logic.
- `frontend/e2e/visual/**` (T-0748), `frontend/src/domains/exploration/**` (T-0775).

## Result

- `frontend/src/domains/game-shell/components/PhaseNoticePanel/PhaseNoticePanel.module.css`: `.panel` is
  `width: fit-content; max-width: 100%` (was `width: 100%`), so the close (x) sits right after the text and a long
  text wraps at the notification column's 460 px max (`.text` keeps `min-width: 0`). The invasion override's now
  redundant `width`/`max-width` lines were dropped. The column (`NotificationArea.module.css`) still centres the
  panel; position, stacking and z-index untouched. No behaviour, request or label change.
- New `PhaseNoticePanel.layout.test.ts` (2 tests) pins fit-content + max-width + wrapping.
- QA (frontend/): `tsc --noEmit -p tsconfig.app.json` exit 0; `eslint PhaseNoticePanel/` exit 0;
  `vitest --run PhaseNoticePanel Notifications src/styles` 8 files / 56 tests passed.
- Skipped per user decision: screenshots, e2e. User checks it in the game.
