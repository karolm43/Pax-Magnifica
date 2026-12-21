---
id: T-0844
title: End-to-end online beta flow - two browsers, invite, login, lobby, table, game start, disconnect cover
status: open
owner: builder
scope: frontend
created: 2026-12-21
---

## Goal

One automated run proves the whole online path a friend takes: the admin makes an invite, a second browser
registers with it, both meet in the lobby, one creates a table, the other joins, the game starts, and a dropped
player's seat is covered by a bot and handed back.

## Context

- Plan: `docs/plans/online-beta.md` (Testing seams "E2E"). Depends on T-0837, T-0839, T-0840 (and everything they
  depend on). Run after T-0838 so selectors are final.
- E2E harness: `npm run e2e` starts its own backend :8100 and frontend :5273 (`scripts/e2e_server.py`,
  `frontend/e2e/fixtures.ts`), leaving :8000 / :5173 and `saves/` alone. This spec needs the backend in `--public`
  mode with a temp accounts DB and a pre-created admin; add an option to the e2e server rather than a second
  harness.
- Existing two-browser network test to copy patterns from: `frontend/e2e/network-game.e2e.ts`.
- The 2-minute cover must not make the test slow: the backend's injected clock (`create_app(now=...)`) - expose a
  test-only clock advance in the e2e server (never in production builds), or set the grace through a test-only env
  value. Pick one, document it in the spec header.
- Never run together with another e2e or a CPU-heavy fuzz / arena run (QUEUE rule).
- Tests query by ARIA roles.

## Steps

1. `scripts/e2e_server.py`, `frontend/e2e/fixtures.ts` - public-mode option, temp accounts DB, admin seed, test clock.
2. `+frontend/e2e/online-beta.e2e.ts` - admin creates invite -> browser B registers -> both in lobby (online list
   shows both) -> A creates a private table and invites B -> B joins -> game starts -> B closes its page -> clock +2
   min -> feed shows the bot cover -> B reopens -> seat back to B.

## Done when

- Observable behaviour: the spec passes headless on a clean checkout with assets synced.
- Test: `frontend/e2e/online-beta.e2e.ts` green twice in a row.
- Guard: `frontend/e2e/network-game.e2e.ts` still green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx playwright test e2e/online-beta.e2e.ts e2e/network-game.e2e.ts
```

## Out of scope

- Visual baselines (T-0748 kind) for the new screens.
