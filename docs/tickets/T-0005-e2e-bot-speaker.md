---
id: T-0005
title: Make the solo setup E2E scenario independent of who is the speaker
status: open
owner: builder
scope: mixed
created: 2026-12-02
---

## Goal

`npm run e2e` is green whoever gets the speaker token. Today the manual solo setup scenario
passes only when the human is drawn.

## Context

- The first speaker is random since commit `38ca9420` (`strategy_phase.draw_speaker` in
  `src/api/routers/game.py`).
- `scripts/e2e_server.py` builds the app without bots (`create_app(bots=False)` is the default),
  so a bot speaker never places the Custodians token and the test waits 60 s.
- Files to read: `frontend/e2e/solo-game.e2e.ts`, `frontend/e2e/fixtures.ts`.

## Steps

1. `scripts/e2e_server.py` or `frontend/e2e/solo-game.e2e.ts` - either run the bots in the E2E
   server, or let the scenario handle both speakers. Prefer the variant that keeps the other
   scenarios deterministic.

## Done when

- Ten repeats of the scenario pass, including runs with a bot speaker.

## QA

```bash
cd frontend
npx playwright test solo-game --repeat-each=10
npm run e2e
```

## Out of scope

- The speaker draw itself and any rule in `src/core/**`.
