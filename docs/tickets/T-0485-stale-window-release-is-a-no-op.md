---
id: T-0485
title: Automatic releases of a closed or early window answer 200, not 422
status: open
owner: builder
scope: mixed
created: 2026-12-13
---

## Goal

Every client's banner asks the server to close a reaction pause or a held (Sabotage-style) play when its local
countdown ends. When another client or the server already closed that window, or the server clock says it is still
open, the request is a harmless no-op: HTTP 200 with `released: false`, no state change, no broadcast. The four
playtest games stop logging 422s (PT-21). Real mistakes (no key and nothing to release) keep their 422.

## Context

- Finding: PT-21, all 4 games (`docs/audit/playtest_2026-12-13/REPORT.md`): "Nobody is waiting" on
  `/bot/reaction-pause/release` and "The response window is still open" on `/bot/action-card/held/release`.
- Precedent: T-0449 (`docs/tickets/T-0449-reaction-pause-release-still-open-is-not-an-error.md`) made an EARLY
  pause release answer 200 `released: false` via `reaction_pause.try_release`
  (`src/core/reaction_pause.py:686-708`); the no-pause case still raises (`:696-697`).
- Pause route: `src/api/routers/reaction_pause.py:60-77` `post_pause_release` (`ReactionPauseReleaseEnvelope`).
- Held route: `src/api/routers/action_cards.py:223-237` `post_held_release` -> `card_hold.release`
  (`src/core/card_hold.py:437-452`): not expired -> `ValueError("The response window is still open.")` (`:449`);
  no held play -> `:326-329`. No `try_release` equivalent.
- Request schema: `src/api/schemas/cards.py:160-163` `HeldActionRequest{actor_id}` (no key). Pause release body
  is `{"actor_id"}` too.
- Window identity already exists: `ReactionPause.key` (`src/core/game_state.py:1572`, payload
  `src/api/web_game.py:314`, used as countdown key `ReactionPauseBanner.tsx:44`); held play key
  `card_hold.hold_key` (`src/core/card_hold.py:197-199`, `player|card|opened_at`); frontend builds
  `${cardId}:${openedAt}` (`HeldPlayBanner.tsx:43`).
- Client calls: `frontend/src/api/useActionCard.ts:455-460` (pause) and `:538-547` (held), both from
  `useWindowCountdown` (`BottomHandDock/useWindowCountdown.ts:55-60`) via `ReactionPauseBanner.tsx:44-54` and
  `HeldPlayBanner.tsx:43-54`.
- Tests that pin today's behaviour: `tests/test_reaction_pause.py:236-275` (gone -> 422), `tests/test_card_hold.py:343-362`
  (early held release -> 422), `tests/test_queued_plays.py:1078,1119`, `tests/test_status_api.py:45`,
  `tests/factions/flow_harness.py:365,375`; frontend `useWindowCountdown.test.ts`.
- Guard: `tests/test_actor_guard.py` (both routes keep `actor`).

## Steps

1. `src/api/schemas/cards.py` (and the pause release request model in `src/api/routers/reaction_pause.py`) -
   optional `key: str | None = None`.
2. `src/core/card_hold.py` - `try_release(state, now) -> (state, released)` mirroring `reaction_pause.try_release`;
   `release()` becomes a raising wrapper with the same messages.
3. `src/api/routers/action_cards.py` - held release answers 200 `released: false` while not expired; when a `key`
   is sent and there is no held play or its key differs, also 200 `released: false` (stale). No key + nothing
   held -> 422 as today.
4. `src/api/routers/reaction_pause.py` - same stale rule: `key` sent and no pause / different key -> 200
   `released: false`. No key + no pause -> 422 as today.
5. `frontend/src/api/useActionCard.ts` - both release calls send the window key; `ReactionPauseBanner.tsx` /
   `HeldPlayBanner.tsx` pass it (use the server key, not a client-built one, for the held play if the payload has
   it; otherwise add it to the held-play payload in `src/api/web_game.py`).
6. Tests: `tests/test_card_hold.py` (early -> 200 false, state unchanged; after expiry -> released; stale key ->
   200 false; no key nothing held -> 422), `tests/test_reaction_pause.py` (stale key after the pause closed ->
   200 false). Update the pinned tests listed above.

## Done when

- A release with a stale or early window never returns 4xx and changes nothing; no-key misuse still 422.
- Tests of step 6 green; `### Anti-vacuity`: the stale-key test fails with step 3 reverted.

## QA

```bash
uv run pytest -q tests/test_card_hold.py tests/test_reaction_pause.py tests/test_status_api.py tests/test_queued_plays.py tests/test_actor_guard.py tests/test_reaction_bluff.py
uv run ruff check src/core/card_hold.py src/api/routers/action_cards.py src/api/routers/reaction_pause.py src/api/schemas/cards.py tests/test_card_hold.py tests/test_reaction_pause.py
uv run mypy src/core/card_hold.py src/api/routers/action_cards.py src/api/routers/reaction_pause.py src/api/schemas/cards.py tests/test_card_hold.py tests/test_reaction_pause.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/api src/domains/game-shell/components/BottomHandDock
npx vitest --run src/domains/game-shell/components/BottomHandDock src/api
```

## Out of scope

- Bluff timing and the countdown itself; banner wording (T-0484); the bot's own release path in `src/engine/`.
