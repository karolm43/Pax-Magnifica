---
id: T-0485
title: Automatic releases of a closed or early window answer 200, not 422
status: done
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

## Result

Stale/early window releases are now harmless no-ops: HTTP 200 `released: false`, no
state change, no commit/broadcast. No-key misuse (nothing to release) keeps its 422.

Changed files:

- `src/core/card_hold.py` - new `try_release(state, registry, actor_id, *, now, key=None)`
  mirroring `reaction_pause.try_release` (early -> `(state, False)`; stale key -> same;
  no held + key -> same; no held + no key / unknown actor -> `ValueError` as before).
  `release()` is now a raising wrapper with the same messages, so the engine path
  (`src/engine/actions.py`, out of scope) is unchanged.
- `src/api/schemas/cards.py` - `HeldReleaseRequest(HeldActionRequest)` with optional
  `key` (exported); pass/wait/freeze keep plain `HeldActionRequest`.
- `src/api/routers/action_cards.py` - held release uses `try_release` + `key`, answers
  `HeldReleaseEnvelope{released}`; `released: false` returns the current envelope with
  no commit.
- `src/api/routers/reaction_pause.py` - `ReactionPauseReleaseRequest` with optional
  `key`; a key with no pause or a different pause key answers 200 `released: false`
  before `try_release` (core `reaction_pause` untouched, per scope). Early still-open
  behaviour from T-0449 unchanged.
- `src/api/web_game.py` (held key only) - `_held_play` payload now carries
  `"key": card_hold.hold_key(held)` (server window identity, string-exact).
- `frontend/src/api/useActionCard.ts` - `postReactionPause`/`postHeld` take an optional
  `key` and send it only when present (pass/wait/freeze/unfreeze unchanged).
- `ReactionPauseBanner.tsx` - release sends the server pause `key` (pass/wait unchanged,
  T-0484 wording kept). `HeldPlayBanner.tsx` - release sends the payload `key`, falling
  back to rebuilding `player|card|openedAt` for older fixtures.
- `frontend/src/entities/data/types.ts` - immediate neighbour: optional `key` on
  `HeldPlayData` so the payload key type-checks (one-field addition).
- Tests: `tests/test_card_hold.py` (pinned early-release 422 -> 200 `released: false`;
  new `test_api_stale_lub_klucz_release_nie_jest_bledem` and
  `test_core_try_release_wczesne_i_stale_klucz`; payload `key` asserted in the web-data
  test), `tests/test_reaction_pause.py` (stale key with no pause, stale key past the
  deadline, correct key releases, stale key after close; no-key gone still 422),
  `tests/test_status_api.py` and `tests/factions/flow_harness.py` (send the window key
  like the UI; held finish now also asserts `released is True`).

`src/api/app.py` needed no change: `_held_allowed` already matches the `action-card`
path and `_game_lock` already leaves both release routes unsettled for the router to
decide, so no `## Question` was required there. Parallel T-0491/T-0492 uncommitted
designer changes (`ActivityPanel/`, `Notifications/`, `TurnControls/`) were not touched.

### Anti-vacuity

Temporarily disabled the stale handling by editing only my own hunks
(`card_hold.try_release` key guards -> `if False`, pause router stale check -> `if False`),
ran the new tests, then restored both edits exactly:

- `tests/test_card_hold.py::test_api_stale_lub_klucz_release_nie_jest_bledem` FAILED at
  `tests/test_card_hold.py:409`: `assert stale.status_code == 200` ->
  `AssertionError: {"detail": "There is no card waiting for a response."} assert 422 == 200`.
- `tests/test_card_hold.py::test_core_try_release_wczesne_i_stale_klucz` FAILED at
  `tests/test_card_hold.py:459`: `assert released is False` -> `assert (True is False)`
  (stale key released the live window once the guard was gone).
- `tests/test_reaction_pause.py::test_api_early_release_answers_released_false_until_expiry`
  FAILED at `tests/test_reaction_pause.py:309`: `assert stale_no_pause.status_code == 200`
  -> `AssertionError: {"detail": "Nobody is waiting for reactions right now."} assert 422 == 200`.

After restoring: the same 3 tests pass (`3 passed`), and the full targeted backend set
below is green again.

### QA

- `uv run pytest -q tests/test_card_hold.py tests/test_reaction_pause.py tests/test_status_api.py tests/test_queued_plays.py tests/test_actor_guard.py tests/test_reaction_bluff.py` - 497 passed.
- `uv run ruff check` on the ticket files (+ `src/api/web_game.py`, `tests/test_status_api.py`, `tests/factions/flow_harness.py`) - no issues.
- `uv run mypy` on the ticket files (+ `src/api/web_game.py`) - success, no issues in 7 source files.
- Frontend (in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json` - no errors;
  `npx eslint src/api src/domains/game-shell/components/BottomHandDock` - no issues;
  `npx vitest --run src/domains/game-shell/components/BottomHandDock src/api` - 21 files, 120 tests passed.
- Skipped per ticket QA scope: full suite, `tests/engine/`, faction flow scenarios
  beyond the harness edit (harness change is exercised only by those flows; it sends the
  same keys the UI now sends). No commits made.

### Attempt 2

Reviewer CHANGES_REQUESTED fixes (scope extended to `src/api/app.py` presence
middleware and the frontend key-forwarding tests):

1. SHOULD_FIX (presence/AFK): `src/api/app.py` presence middleware now also excludes
   `/action-card/held/release`, exactly like `/reaction-pause/release` - the
   once-per-second held-release bluff probe (200 `released: false`) is the client's
   clock, not player presence, so it no longer clears AFK strikes via
   `reaction_prefs.with_presence` (R54.12). New test
   `test_api_wczesny_probe_held_release_nie_kasuje_afk` (`tests/test_card_hold.py`):
   plants `afk_strikes=2, responded=False`, probes early with the actor header,
   asserts 200 `released: false` AND `(2, False)` unchanged, then a control
   `/chat/send` by the same player still marks presence `(0, True)`.
   Anti-vacuity (red before the fix, green after): before the `app.py` exclusion the
   test failed at `tests/test_card_hold.py:474` -
   `assert (after.afk_strikes, after.responded) == (2, False)` ->
   `assert (0, True) == (2, False)` (the probe had cleared the strikes).
2. NIT (key format): `HeldPlayBanner.tsx` fallback key dropped - the payload server
   `key` is sent verbatim (`held?.key ?? null`); without it no key is sent. Comment
   now states why a client-rebuilt key cannot match (Python `100.0` vs JS `100`).
   Supersedes the fallback described in the Attempt 1 Result above.
3. NIT (message): `card_hold.release()` now names the stale case - mismatched key ->
   "The window key does not match the open window.", no window with a key ->
   "There is no card waiting for a response."; "still open" remains only for the
   live-but-unexpired window. Asserted in `test_core_try_release_wczesne_i_stale_klucz`.
4. NIT (frontend test): `frontend/src/api/useActionCard.test.ts` new
   "window release forwards the server key (T-0485)" describe - `postHeld` release
   body is `{actor_id, key}` verbatim, pass sends no key; `postReactionPause` release
   sends the key, pass/wait (incl. explicit `null`) send none.

QA (Attempt 2):

- `uv run pytest -q tests/test_card_hold.py tests/test_reaction_pause.py tests/test_status_api.py tests/test_queued_plays.py tests/test_actor_guard.py tests/test_reaction_bluff.py tests/test_reaction_prefs.py` - 521 passed.
- `uv run ruff check` on ticket files (+ `src/api/app.py`, `src/api/web_game.py`,
  `tests/test_status_api.py`, `tests/factions/flow_harness.py`) - no issues;
  `uv run mypy` on the same production/test set (+ `web_game.py`) - success, 8 files.
- Frontend: `npx tsc --noEmit -p tsconfig.app.json` - no errors;
  `npx eslint src/api src/domains/game-shell/components/BottomHandDock` - no issues;
  `npx vitest --run src/domains/game-shell/components/BottomHandDock src/api` -
  22 files / 125 tests passed (folder run; the parallel designer's untracked
  `BottomHandDock.test.tsx` was ignored per instructions and not touched).
- Skipped as before: full suite, `tests/engine/`. No commits made.
