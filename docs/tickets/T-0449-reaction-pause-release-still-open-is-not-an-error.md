---
id: T-0449
title: Asking to release a still-open reaction pause answers "not yet", not HTTP 422
status: open
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

During a quick reaction window, every client asks once per second whether the window may close (the bluff
probe). The answer "still open" is normal, so it is no longer an error: the console and the playtest harness
stop logging dozens of 422 responses per game.

## Context

- Route: `src/api/routers/reaction_pause.py:50-63` (`post_pause_release`), `ValueError` -> 422 at `:61-62`.
- Core: `src/core/reaction_pause.py:686` `release(state, now)`; `:694` no pause at all (keep as an error);
  `:695-696` `if not expired(pause, now): raise ValueError("The reaction window is still open.")`.
- Why the client asks early: `frontend/src/domains/game-shell/components/BottomHandDock/reactionWindowParts.tsx:20-26`
  `bluffProbe()` (R54.13 private close moment); `useWindowCountdown.ts:13-15,58-61` polls once per second.
  Client: `frontend/src/api/useActionCard.ts:455-461` ignores the response body and status.
- Measured: T-0445 smoke logged 81x 422 on `/bot/reaction-pause/release` (`docs/tickets/T-0445-*.md`).
- Tests asserting today's 422: `tests/test_reaction_pause.py:217-218`, `tests/test_status_api.py:45`,
  `tests/test_queued_plays.py:1078,1118`, `tests/factions/flow_harness.py:352`.
- Guard: `tests/test_actor_guard.py` (the route keeps its `actor`).

## Steps

1. `src/core/reaction_pause.py` - give `release` a non-raising way to report "not expired yet" (e.g. return the
   state unchanged plus a flag, or a small `try_release` wrapper); the no-pause case still raises.
2. `src/api/routers/reaction_pause.py` - a not-yet-expired pause returns 200 with `{"released": false}` and no
   state change / no broadcast; an expired pause returns `{"released": true}` as today's success path does.
3. Update the tests listed above to the new contract; add one in `tests/test_reaction_pause.py`: early release
   -> 200, `released` false, state unchanged; after expiry -> released.

## Done when

- An early release never returns 4xx; the state and the pause deadline are unchanged by it.
- No pause at all still returns 422.
- `### Anti-vacuity`: the new test fails with step 2 reverted.

## QA

```bash
uv run pytest -q tests/test_reaction_pause.py tests/test_status_api.py tests/test_queued_plays.py tests/test_actor_guard.py tests/test_reaction_bluff.py
uv run ruff check src/core/reaction_pause.py src/api/routers/reaction_pause.py tests/test_reaction_pause.py tests/test_status_api.py tests/test_queued_plays.py tests/factions/flow_harness.py
uv run mypy src/core/reaction_pause.py src/api/routers/reaction_pause.py tests/test_reaction_pause.py tests/test_status_api.py tests/test_queued_plays.py tests/factions/flow_harness.py
```

## Out of scope

- The bluff timing itself, the frontend polling, the held-play release route.
