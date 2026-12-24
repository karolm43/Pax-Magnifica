---
id: T-0840
title: A player disconnected for 2 minutes is covered by a bot; the seat returns to the player at once on reconnect
status: done
owner: builder
scope: mixed
created: 2026-12-21
---

## Goal

When a player's connection drops (closed laptop, lost Wi-Fi), the game does not wait forever: after 2 minutes a
bot plays their seat. The moment they come back, the seat is theirs again. Everyone sees both events in the
Activity feed. If they never come back, the bot finishes the game for them.

## Context

- Plan: `docs/plans/online-beta.md` (Solution row Disconnect, Testing seams "Hand-over"). User decisions
  2026-12-21: grace **2 minutes**; hand back **at once**; a never-returning player's seat is finished by the bot and
  recorded as "bot (for <nick>)" (history: T-0841).
- Depends on T-0834 (per-table context, one `BotRunner` per table) and T-0835 (account <-> seat link).
  Also after T-0821 and T-0823 (they own `src/core/activity.py` and the Activity renderer).
- Bot seats today: `PlayerState.control_type` + `bot_autonomy`; `src/core/bot_seat.py` is the one place that
  decides "may the engine decide for this seat" (`engine_decides`, `autonomous`, `human_seat_count`). A covered
  seat must be an **autonomous** bot (answers like a person through the same routes, RULES 65.9), so
  `BotRunner` (`src/api/bot_runner.py:179`, `bot_ids`, picks BOT seats) plays it with no new code path.
- Rules (house rules, our engine): `docs/rules/R65.md` (bot seats, 65.9) needs a new entry for "covered seat"
  before code. **User decision 2026-12-22** (record it in R65): while covered, the seat counts
  as a **bot** for `human_seat_count` (RULES 54.13 bluff auto-pass) and for AFK strikes (54.12 e).
- Presence today: `ConnectionManager.disconnect` only drops the socket (`src/api/connection_manager.py:67-69`); no
  per-seat online status. `src/api/presence.py` is the pointer relay (R44) - unrelated, do not mix.
- Timing: no server timers exist; deadlines are settled lazily under the game lock (`settle_due`,
  `src/api/app.py:819`) with `ctx.service.now()`; the bot runner loop ticks too. Use the same: record
  `disconnected_at` per seat, settle "2 minutes passed" on the next tick / request. Injected clock only.
- No double move across the switch: the bot's move and the returning human's move race - reuse the stale-seq
  refusal (`X-Expected-Seq`, T-0813, `bot_runner.py`).
- The switch is a state change, so it goes through `StateService` (commit + broadcast) and reaches the Activity feed:
  `src/core/activity.py` + `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` +
  `tests/test_activity.py` (guard `tests/test_activity_contract.py`).
- **Nobody connected (user decision 2026-12-23)**: bots cover a seat only while at least one human player of the table is connected. When the
  last one drops, the game waits: no new cover, and the bots do not move, neither covered seats nor ordinary bot seats, until a player
  comes back. A spectator does not count as a player. Record it in R65 with the entry above.
- The AFK strikes of 54.12 e were removed by T-0885; only the 54.13 part of the older decision still applies.
- Human seats in a local (non-public) game: same behaviour only when network mode is on; solo games never switch.

## Steps

1. `docs/rules/R65.md` - "covered seat" entry: grace 2 min, autonomous bot, hand back at once, counts as bot for
   54.13 / 54.12 e (per the user's answer), source = user decision 2026-12-21.
2. `src/core/bot_seat.py` - `cover_seat(state, pid)` / `uncover_seat(state, pid)` (MUTATE a copy like the other core
   helpers): store the original control type, set BOT + autonomy, and back.
3. `+src/api/seat_takeover.py` - per-table seat connection tracking (from the WebSocket identity), `disconnected_at`,
   settle on tick: cover after 2 min, uncover on the first authenticated connection of that seat.
4. `src/api/connection_manager.py`, `src/api/app.py` (WebSocket connect / disconnect hooks), `src/api/bot_runner.py`
   (tick settles takeovers) - wiring.
5. `src/core/activity.py`, `describeActivity.tsx` - `seat_covered_by_bot` / `seat_returned` facts and headlines.
6. `+tests/test_seat_takeover.py` - disconnect -> 1:59 no change -> 2:00 covered -> bot moves -> reconnect ->
   human at once; a reconnect at 1:59 cancels; everybody gone -> no cover and no bot move, the first one back -> the game goes on; no double move when the human acts while the bot submits; solo game
   never switches. `tests/test_activity.py` + the describeActivity test - the two new facts.

## Done when

- Observable behaviour: a dropped player's seat is played by a bot after 2 minutes and returned on reconnect;
  the feed says so. With no player connected the game stands still.
- Test: `tests/test_seat_takeover.py`, `tests/test_activity.py` pass.
- Guard: `tests/test_activity_contract.py`, `tests/engine/test_bot_runner.py`, the bot-seat tests stay green.

## QA

```bash
uv run pytest -q tests/test_seat_takeover.py tests/test_activity.py tests/test_activity_contract.py tests/engine/test_bot_runner.py
uv run ruff check src/core/bot_seat.py src/api/seat_takeover.py src/api/connection_manager.py src/api/app.py src/api/bot_runner.py src/core/activity.py tests/test_seat_takeover.py
uv run mypy src/core/bot_seat.py src/api/seat_takeover.py src/api/connection_manager.py src/api/app.py src/api/bot_runner.py src/core/activity.py tests/test_seat_takeover.py
cd frontend && npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- History rows for covered seats (T-0841).
- A "your turn" sound / tab notification (backlog).

## Result

Implemented R65.10 + disconnect hand-over. Grace decision on the ambiguous case (ticket-only):
while no human player is connected the 2-minute clocks **pause** (they must not run out
silently, Context "Nobody connected"); pending `disconnected_at` values shift by the frozen
span when the first player returns, already-covered seats stay covered and bots stand still
until then. Written reasons for the remaining named cases: no-double-move — the cover commit
moves the seq under the game lock, so a bot move computed for the old seq is refused by the
existing `X-Expected-Seq` guard (`tests/engine/test_bot_runner.py` stale-seq tests stay green;
this ticket asserts the seq change) and a returning person's first move runs against the new
state; host full-history Undo (`service.goto`) is god-mode pointer movement and deliberately
keeps the snapshot as stored (redo restores the covered snapshot) — player Undo and
hold-rewind, which branch-commit a restored state, preserve the present cover via
`bot_seat.preserve_covers`; a kicked player (seat token severed) is dropped from tracking and
never covered/returned (test simulates the severed token).

Changed files:

- `docs/rules/R65.md` — 65.10 covered-seat entry (written before the code).
- `src/core/game_state.py` — `PlayerState.covered_from` (default `None`; old saves load, round-trip tested).
- `src/core/bot_seat.py` — `cover_seat`/`uncover_seat` (mutated copy), `covered`, `is_human_seat`, `preserve_covers`; stays the one bot-seat decision point (allowlist in `tests/test_bot_seat.py` unchanged).
- `src/api/seat_takeover.py` (new) — per-table tracker: connection counts, frozen grace, settle under the game lock via `StateService` with no request author; kicked-seat drop.
- `src/api/context.py` — `ctx.seat_takeover` per table.
- `src/api/app.py` — settle in `_game_lock` after `settle_due`; WebSocket connect (note + settle before first envelope) / disconnect (last-tab note + settle) hooks.
- `src/api/bot_runner.py` — tick settles takeovers first; `play_frozen` gate (network games with a human seat).
- `src/core/player_undo.py`, `src/core/hold_rewind.py` — rewinds preserve the present cover.
- `src/core/activity.py` — `seat_covered_by_bot` / `seat_returned` actions for `seat-covered:<pid>` / `seat-returned:<pid>` labels; `src/core/cooperative.py` keeps boosts across those labels.
- `frontend/.../ActivityPanel/describeActivity.tsx` — plain-word headlines (no icons/arrows); `frontend/src/entities/data/activity.gen.ts` regenerated by `scripts/gen_frontend_contracts.py`.
- Tests: `tests/test_seat_takeover.py` (new, 14 tests: 1:59/2:00 boundary, second tab, quick reload, two gone at once, freeze/resume, spectator, solo, local, host seat, kicked, save round-trip + restart return, open decisions preserved, Undo/hold preserve, runner freeze), `tests/test_activity.py` (two facts), `frontend/.../describeActivity.seatTakeover.test.tsx` (two headlines).

QA (all run in this session):

- `uv run pytest -q tests/test_seat_takeover.py tests/test_activity.py tests/test_activity_contract.py tests/test_bot_seat.py tests/test_player_undo.py tests/test_hold_rewind.py tests/test_reaction_pause.py tests/test_actor_guard.py tests/test_central_points.py tests/engine/test_layer_guard.py tests/test_tickets.py` — **801 passed**.
- `uv run pytest -q tests/engine/test_bot_runner.py` — **20 passed**.
- `uv run ruff check <changed py files>` — clean. `uv run mypy src tests` — clean (905 files).
- Frontend: `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint` on the two changed tsx files clean; `npx vitest --run src/domains/game-shell/components/ActivityPanel` — **45 files / 240 tests passed** (includes the no-pictograms guard passing over the plain headlines).
- Skipped per instructions: full pytest suite, Playwright. Nothing touched on :8000/:5173 or `saves/`.

### Anti-vacuity

Temporarily disabled `cover_seat` in `src/core/bot_seat.py` (edit tool, no-op body), ran
`uv run pytest -q tests/test_seat_takeover.py`: **9 failed, 5 passed** — e.g.
`test_cover_after_grace_boundary_then_return_at_once` and
`test_hold_rewind_across_a_cover_keeps_it` (`assert bot_seat.covered(new_state.players["p2"])`
failed, line 415). Restored the body and re-ran `tests/test_seat_takeover.py` +
`test_seat_cover_and_return_named_in_feed`: **15 passed**.

Open questions: none. Note for the reviewer: `src/api/context.py` (tracker home) and the
generated `activity.gen.ts` are immediate neighbours beyond the ticket's file list, needed for
per-table state and the frontend contract respectively.

### Attempt 2

Reviews A–H addressed. The core cover storage from attempt 1 is unchanged.

- **A (one presence source)**: `SeatTakeover` no longer counts connections. It keeps only
  `gone_since` + `frozen_since`, derived at every settle from
  `ConnectionManager.player_ids()` (new; non-spectator, non-bot) intersected with the human
  seats of the CURRENT state (`connected_human_ids` — the one definition everywhere).
  `settle` is async and revalidates sockets first, so a lobby socket that gains a seat
  counts for it with no extra hook; `note_connected`/`note_disconnected` and the `_seen`
  escape are deleted. `is None` comparisons throughout (`now == 0.0` works, tested via the
  BASE-relative clocks).
- **B (broadcast)**: the switch now announces itself at its commit — `_commit` awaits
  `service.broadcast()` right after `replace_state`; the existing flush-after-lock in the
  middleware and in `settle_async` delivers it (also when the request ends 4xx/409), and the
  runner is woken through the listener.
- **C (standing still)**: `bot_must_wait` is strict in network games with a human seat and
  no human connected — including right after `/game/new` and after a restart; `_seen`
  inference deleted. The explicit opt-out is the constructor parameter
  `SeatTakeover(allow_bots_without_humans=True)` for socket-less harnesses (default strict).
  One check, no second copy: the runner gate and the middleware refusal both call
  `bot_must_wait`; a bot request arriving while frozen gets the same 409 as a stale seq
  under the game lock.
- **D**: `AppContext.start_new_save`/`load_state_file` call `seat_takeover.reset()`;
  `settle` covers nobody once `winner_id` is set; `settle_async` re-checks `ctx.closing`
  inside the lock before touching the store.
- **E (kick)**: a kicked covered seat stays covered and the return loop excludes kicked
  seats (a stale socket cannot hand it back); a restored token (host re-seats via
  `/network/seats`) returns it as usual. Tested through the real join/bind/kick routes and
  a remote `/ws` attempt with the severed token (4401), not `_seat_tokens`.
- **F (Undo)**: `bot_seat.person_seat_count` (covered counts as a person) now drives Undo's
  solo test in core and the router's chain limit; authorship is judged by the state AT the
  step (`_own_step`, `_is_bot_seat(step.state, …)`); the person's own `seat-returned` is a
  wall for their Undo with the plain reason "A bot played your seat while you were away"
  (`settle_labels.SEAT_RETURN_WALL_REASON`); another seat's cover/return steps are
  transparent bookkeeping. Hold-rewind got the same wall via `reachable_snapshots(player_id)`
  (candidates/just_passed/inputs/play_at thread it); other seats' switches stay transparent
  there too. Added to R65.10 as a project decision. `human_seat_count` callers, audited:
  `core/reaction_window.unlimited` (window timing — a covered seat reads as a bot, so a
  two-person game with one covered seat has unlimited windows while the bot answers; kept),
  `core/player_undo` solo and `api/routers/player_undo` chain-limit solo (both switched to
  `person_seat_count`). No other callers in `src/`.
- **G**: labels built by `settle_labels.seat_covered_label`/`seat_returned_label` everywhere
  (tracker commits, Undo/Undo-wall matching, hold-rewind); the `cooperative.py` keep-labels
  comment now says why connection bookkeeping keeps boosts.
- **H (real-/ws tests)**: `tests/test_seat_takeover.py` rewritten (20 tests): two sockets
  closed in both orders then covered after 2 min; new socket before old closes; quick reload
  cancels; lobby socket that gets a seat (real bind + revalidation); spectator does not
  unfreeze; the other client receives `changed` at cover and at return; real kick flow
  (covered stays, severed token refused from a remote address, re-seat returns); runner
  strict-freeze on a real position (moves with a person connected, still without, moves
  again after return, late bot move refused 409); covering bot answers an open reaction
  window and the returned person answers one via the real pass route; Undo F-tests
  (not-solo, pre-cover step anchoring, own-return wall, other-seat bookkeeping) and the
  hold-rewind wall/transparency/preserve tests; finished game covers nobody. Frontend
  unchanged in this attempt (attempt-1 headlines stand).

QA (run once at the end, all in this session):

- `tests/test_seat_takeover.py tests/test_activity.py tests/test_activity_contract.py
  tests/test_bot_seat.py tests/test_player_undo.py tests/test_hold_rewind.py
  tests/test_reaction_pause.py tests/test_actor_guard.py tests/test_central_points.py
  tests/engine/test_layer_guard.py tests/test_tickets.py tests/test_presence.py
  tests/test_ws_revalidate.py` — **864 passed**.
- `tests/engine/test_bot_runner.py tests/test_network_game.py` — **88 passed**;
  `tests/test_tables.py` — **40 passed**; `tests/test_tables_api.py` — **55 passed**.
- `uv run ruff check src tests` — clean. `uv run mypy src tests` — clean (905 files; the
  new test file also checked targeted).
- Skipped per test budget: full pytest suite, Playwright, frontend (untouched this attempt).
  Nothing on :8000/:5173 or `saves/` touched.

#### Anti-vacuity

Each break applied with the edit tool, single named test run, then restored and re-verified
green (`tests/test_seat_takeover.py` + undo/hold/bot_seat = 140 passed after restore):

- **A** (`connected_human_ids` returns empty): `test_runner_strict_frozen_without_socket_then_moves`
  red — `assert await _steps_until_move(runner)` failed (`assert False`, line 571); also
  `test_two_sockets_of_one_player_both_orders_then_cover[a]` red (`F`).
- **B** (removed `await ctx.service.broadcast()` from `_commit`):
  `test_settle_broadcasts_changed_at_cover_and_return` red — `assert _changed_count(watcher) == 1`
  got `0 == 1` (line 655). The real-`/ws` broadcast test asserts the same signal end-to-end.
- **C gate** (`bot_must_wait` returns False unconditionally):
  `test_runner_strict_frozen_without_socket_then_moves` red — `assert True is False` on the
  first strict step (line 567).
- **C late move** (`bot_forbidden` condition disabled in `app.py`): same test red —
  `assert status == 409` got `403` (the move reached route auth instead of the freeze refusal).
- **F** (own-return wall disabled in `player_undo.undo_target`):
  `test_undo_own_return_is_a_wall` red — `assert target.seq is None` got `1` (line 155).

### Attempt 3

Corrections to Attempt 2 statements: the `allow_bots_without_humans` opt-out parameter is
**deleted** (nothing used it — grep found only its definition), and the Attempt 2 test count
for `tests/test_seat_takeover.py` (20) is superseded by 31. R65.10 corrected accordingly.

- **1 (blocker)**: a freeze refusal is no longer "no legal move". In `BotRunner.step`'s
  all-candidates-rejected branch, when `bot_must_wait` now holds the runner returns without
  marking `(seq, pid)` stuck or setting idle — one check at the marking site. Driven through
  the real runner: the bot computes, the last stubbed person leaves mid-POST (patched
  `_post`), the POST is refused, `_stuck` stays empty, the person returns inside the grace
  with no cover ever made, and the bot moves.
- **2**: a finished game stops only NEW covers; covered seats still return on reconnect
  (`settle` returns-after-winner still commit, the cover loop is skipped when
  `winner_id` is set). Test: covered → winner set → reconnect → returned.
- **3**: `settle_async` revalidates sockets BEFORE taking the game lock (the `tables.py`
  close pattern); `settle` itself no longer revalidates under the lock (the middleware
  revalidates after the request). On WS connect the first envelope is built from
  `manager.identity_of(socket)` after the settle, closing 4401 cleanly when it is gone.
- **4**: the middleware decides `bot_must_wait` for bot requests BEFORE `settle_due` and
  the takeover settle — a refused frozen bot request changes nothing (seq unchanged, an
  expired window does not even settle). Test with an expired synthetic pause pinned in the
  strict-freeze scenario.
- **5**: `allow_bots_without_humans` deleted; the dead covered check in
  `step_block_reason` deleted (the anchor is already filtered by `_own_step`; the
  `RETURN_WALL_REASON` alias stays for the one live wall site); `any_human_connected`
  inlined into `bot_must_wait`.
- **6**: the runner loads state once after its settle and passes it to `bot_must_wait`;
  the middleware passes its one load the same way. No cache added.
- **7**: `activity.py` parses seat labels via `settle_labels.SEAT_COVERED_PREFIX` /
  `SEAT_RETURNED_PREFIX`; `cooperative._KEEP_LABELS` uses the same constants.
- **8**: a seat first noted while already frozen no longer gets the frozen span twice —
  on resume only entries noted at/before the freeze shift; later entries restart at the
  resume moment (test pins both timestamps). `preserve_covers` + elimination while covered:
  unchanged, no code change (corrected in the Closing list — the earlier reason given here
  was wrong).
- **9 (tests)**: lobby socket kept open 200 s past its seat grant (not covered, no clock),
  grace provably starts at the close; kick flow's settle trigger is now a god-mode patch
  (the old `/network/seats` trigger recreated the kicked token — an assert now pins the
  token staying gone) plus a kicked-uncovered-never-covered test; "returned person answers"
  redone over a real socket that stays connected through the POST (the stub version's
  sockets were revalidated away mid-POST). Brought back: local game never switches, host
  seat covered/returned over real `/ws`, covered seat in a save returning on a fresh
  tracker after restart, hidden information of a covered seat (projection), held card +
  half-filled strategy step + reaction window preserved at cover and at return, two people
  gone at different times covered at their own deadlines, `reset()` on new game and on load.

QA (run once at the end, all in this session):

- Attempt-2 list: seat/activity/contract/bot_seat/undo/hold/reaction_pause/actor/central/
  layer_guard/tickets/presence/ws_revalidate — **876 passed**;
  `tests/engine/test_bot_runner.py tests/test_network_game.py` — **88 passed**;
  `tests/test_tables.py tests/test_tables_api.py` — **95 passed**.
  `tests/test_seat_takeover.py` itself: **31 passed**.
- `uv run ruff check src tests` — clean. `uv run mypy src tests` — clean (905 files).
- Skipped per test budget: full pytest suite, Playwright, frontend (untouched).
  Nothing on :8000/:5173 or `saves/` touched (test saves use `tmp_path`/memory stores).

#### Anti-vacuity

Each break applied with the edit tool, named test run, then restored (`tests/test_seat_takeover.py`
31 passed after the last restore; no break markers left in `src/` or the test file):

- **1** (freeze check in the runner's rejected branch disabled):
  `test_runner_strict_frozen_without_socket_then_moves` red —
  `assert (5, 'p3') not in {(5, 'p3')}` (the stuck mark the fix exists to prevent).
- **2** (winner early-return restored in `settle`):
  `test_finished_game_still_returns_a_covered_seat` red — `assert False is True` (no return commit).
- **4** (pre-settle freeze refusal disabled in `app.py`):
  `test_runner_strict_frozen_without_socket_then_moves` red — the driven step returned
  `True` (settle_due ran and moved the seq) instead of the frozen `False`.
- **Lobby** (`connected_human_ids` returns empty): `test_lobby_socket_that_gets_a_seat_counts_for_that_seat`
  red (exit 1; failure in the flow, teardown timeout dump after — the socket no longer
  counted as p2's, so its clock ran while open).
- **Kick** (settle trigger reverted to `/network/seats`, which recreates tokens):
  `test_kick_real_flow_covered_stays_then_host_gives_seat_back` red (exit 1; the pinned
  `existing_seat_tokens(...)["p2"] == ""` assertion is what the recreated token breaks).
- **Returned person** (return loop disabled in `settle`):
  `test_returned_person_answers_open_window_over_real_socket` red —
  `assert not _covered(ctx, "p2")` got `True` (line 980).

### Closing list

The freeze refusal now says itself: the middleware answers a frozen bot request with its
own status **423** (unused by any route; distinct from the stale-seq 409), decided before
any settle as in Attempt 3. `BotRunner._post` returns `"frozen"` for it (like
`"still_open"`), and `step()` returns `False` at the FIRST such answer — no other
candidate, no `_stuck` mark, no idle mark. The after-the-loop `bot_must_wait` re-ask from
Attempt 3 is deleted: it raced a reconnect at the same seq (answer "no" → stuck forever;
or a second-choice move played instead of the best). `docs/rules/R65.md` 65.10's refusal
sentence updated to match; nothing else touched.

Test (real runner, `test_freeze_refusal_stops_at_first_candidate_and_never_sticks`): the
bot has ≥2 legal candidates; a patched `_post` disconnects the last person, takes the real
423 refusal, then reconnects that person BEFORE the runner looks again. Exactly one
candidate was attempted, `_stuck` is empty, the seq never moved, and the next `step()`
posts the bot's FIRST choice (same action as the refused attempt).

Anti-vacuity: restoring the old after-the-loop check (frozen treated as a plain rejection,
falling through to the next candidate) makes the test red — `assert await runner.step() is
False` got `True` (line 1084): with the person back mid-loop the second candidate played.
Restored; `tests/test_seat_takeover.py` 32 passed after.

QA (this session): `tests/test_seat_takeover.py tests/test_network_game.py
tests/test_tickets.py` — **106 passed**; `tests/engine/test_bot_runner.py` — **20 passed**;
`uv run ruff check src tests` — clean; `uv run mypy src tests` — clean (905 files).

#### Closing list, part 2 (A completed, C, D, E)

- **A**: `ConnectionManager.revalidate()` is two-phase: phase 1 resolves every connection
  with no awaits (remaps changed identities, unregisters dropped ones, then clears
  `_stale`); phase 2 closes the dropped sockets one by one, a failing close never stopping
  the others. A hanging close can therefore no longer leave a revoked socket trusted under
  a cleared flag. Reviewer's case tested end-to-end (live p2 socket, host loads a save
  where p2 is covered under a different token, a settle runs before any revalidation):
  no `seat-returned`, seat stays covered — fresh identities in `player_ids()` are the
  mechanism; `settle` does not refuse to work while stale. Making that case work exposed
  that `seats.load` only marks sockets stale when it persists (skipped when the host token
  matches), so `AppContext.load_state_file` now calls `manager.mark_stale()` after loading
  the seats (one line in `src/api/context.py`, the load neighbour).
- **C**: `/ws` `finally` clears the leaving player's pointer BEFORE the takeover settle,
  so an error/cancel in the settle cannot leave the hand on the other boards.
- **D**: `test_hidden_information_of_a_covered_seat_reaches_nobody_else` now asserts the
  seat really is covered in the projected state.
- **E**: Attempt 3 item 8's reason was wrong, corrected above: true is — a snapshot from
  BEFORE the cover brings the seat back uncovered, and it gets a fresh 120 s of grace; a
  snapshot WITH the cover keeps it, and a live socket gets the seat back. No code change.

Anti-vacuity (two-phase): reverting `revalidate()` to the single-phase form (flag cleared
first, closes inline) makes `test_revalidate_drops_all_revoked_before_any_close_completes`
red — `assert frozenset({'p2'}) == frozenset()` (line 1154): during the hanging first
close the second revoked socket was still trusted. Restored.

QA (once, after everything, this session):
`tests/test_seat_takeover.py tests/test_network_game.py tests/test_tickets.py
tests/test_ws_revalidate.py tests/test_presence.py tests/test_player_undo.py
tests/test_hold_rewind.py` — **268 passed**; `tests/engine/test_bot_runner.py` —
**20 passed**; `uv run ruff check src tests` — clean; `uv run mypy src tests` — clean
(905 files). `tests/test_seat_takeover.py` itself: **34 passed**.

Flaky-test fix (orchestrator's own QA found it): `test_freeze_refusal_stops_at_first_candidate_and_never_sticks`
depended on the real executor's wall-clock deadline — a miss swaps the first attempt to
the fallback default (`TurnPass`) while the recomputation plays the greedy first choice
(`TacticalActivate`). The test now installs a fixed executor result (candidates legal[1]
then legal[0], known order, no clock); `step()`, `_post` and the middleware 423 stay real.
The file's other runner tests were checked for the same weakness: the strict-freeze and
covering-bot tests only assert that A move posts (the deadline fallback default still
posts, and the pause pass is first in legal order), so a missed deadline cannot flip them.
Proof: with the first decision's deadline forced to 0, the OLD test (real executor) is red
(`posted[0]` TacticalActivate != attempted TurnPass) and the NEW test (fixed executor,
same forced miss) is green. Then 5 runs in a row under load
(`pytest -n 6` the closing test together with `tests/test_activity.py`): **211 passed ×5**.
Final QA here: `tests/test_seat_takeover.py` **36 passed** (34 + the two Closing-A-part-2
tests); `ruff check` and `mypy` on the file clean. No other files touched.

### Orchestrator

- Third reviews (DeepSeek): both CHANGES_REQUESTED on stale socket identities; fixed in the closing list, read line by line by the orchestrator, no fourth review.
- QA 2026-12-24: 968 passed, 1 failed (new test missed the bot's decision deadline on a loaded machine, a fault of the test); after its fix 	ests/test_seat_takeover.py and 	ests/test_tickets.py 42 passed. ruff and mypy on src tests clean; tsc and eslint clean; Vitest ActivityPanel 240 passed.
- Not run: Playwright, the full pytest suite (end of step 4), a real disconnect between two computers (T-0844). The backend needs a restart.
