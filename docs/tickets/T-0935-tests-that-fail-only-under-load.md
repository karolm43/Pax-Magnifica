---
id: T-0935
title: Four tests that fail only on a loaded computer, and the "max steps" bot game explains itself
status: done
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

A full test run on a loaded computer is green when the game is right, so a red test means a bug again. When the short bot game of the runner test does not finish its round, the test says which moves it kept repeating.

## Context

All four failed in full runs of 2026-12-24 and 2026-12-25 and passed alone (`docs/tickets/QUEUE.md`, `## Backlog`).

1. `frontend/src/domains/battle/manoeuvres.test.ts:162` "nothing is sudden, and no hull leans further": pure computing, every craft is sampled twice in steps of 25 ms over 60 s; it runs into the default 5 s.
2. `tests/test_serve_public.py:284` `test_port_readings_while_the_funnel_is_open[hiccups]`: the real script against a stub that lives 12 s; one reading too few.
3. `tests/test_tables.py:1108` `test_close_timeout_logs_table_and_never_closes_store_under_a_writer`: a limit of 0.05 s has to pass while a reader is held. The cause was not looked for.
4. `tests/engine/test_bot_runner.py:1110-1156` `test_two_greedy_bots_play_a_round_in_worker_processes`: ended three times with "max steps". Any accepted request counts as progress, so two moves that undo each other (open and close a transaction table, ask for a boost and
   withdraw it) can use up all 3000 steps (`docs/audit/hidden_bugs/REPORT.md` S-9; a reading, not proven).

5. Added on 2026-12-25 after the full run of T-0921 (both passed alone afterwards): `tests/test_serve_public.py` `test_funnel_closes_when_the_backend_is_gone` (the script did not end within 120 s) and `tests/test_request_limits.py:122`
   `test_a_refused_client_may_finish_sending_but_not_forever` (0.1 s have to be enough for a second chunk of the body, `after_answer > 1`). The same rule: wait for the event and not for the clock.

6. Added on 2026-12-25 (found in the full run of T-0905): `tests/test_ws_revalidate.py:409` `test_a_second_move_during_a_stuck_send_brings_the_newest_map_last` failed (`assert 0 == 2`, `len([])`). Its slow send slept 0.3 s against the 5 s `SEND_TIMEOUT` limit. The same clock waits are in the neighbouring tests of that file.

## Steps

1. Test 1: sample each craft once and use it for both checks; if that is not enough, a longer limit for this one test. The check itself does not get weaker.
2. Test 2: wait for the readings and not for a fixed time.
3. Test 3: find the cause first. If it is the test, replace the race by an event; if the server can close a store under a writer, that is a bug of the server: fix it here and say so.
4. Test 4: on "max steps" the message has the last 30 moves with seat and kind, the round, the phase and the state number. Then run this test alone at most ten times. If it fails, use the message to name the cause; fix it when it is small,
   otherwise describe it in `## Result` for a ticket of its own.

## Done when

- Tests 1 to 3 and 5 pass with all processor cores busy, three times in a row each; `## Result` says how the load was made.
- A test shows that the message of test 4 names the repeated moves.
- No test was deleted, skipped or given a weaker check.
- `### Anti-vacuity` for tests 1 to 3: each still fails when the thing it guards is broken.

## QA

```bash
uv run pytest -q tests/test_serve_public.py tests/test_tables.py tests/test_request_limits.py
uv run pytest -q tests/engine/test_bot_runner.py
uv run ruff check tests
uv run mypy tests
cd frontend
npx eslint src/domains/battle
npx vitest --run src/domains/battle
```

## Out of scope

- Long bot games, the choices of the `greedy` bot, the flight paths themselves.

## Result

### Changed files

- `frontend/src/domains/battle/manoeuvres.test.ts` — `expectSmooth` takes the sampled
  `way`; "nothing is sudden..." samples each craft once for both smoothness and lean,
  and has a 30 s limit for itself (still >5 s on a loaded machine).
- `tests/test_serve_public.py` — the fake funnel waits on a done file (written when
  all readings are consumed, or when the fake backend dies) instead of a fixed
  `funnel_seconds`; the `real` reading returns the cached listener pid; the two tests
  no longer pass `funnel_seconds=12/100`.
- `tests/test_tables.py` — `test_close_timeout_logs_table_and_never_closes_store_under_a_writer`
  waits on events (no `wait_for(..., timeout=...)`, no `release.wait(5)`); the sync
  slow-read route is unchanged. Cause found: it was the test's own wall-clock races
  (`wait_for` on the start, on `closing`, and the 5 s release wait), not a server bug;
  the server's in-flight count plus final re-check cannot claim the store while the
  reader is held.
- `tests/test_request_limits.py` — the second and third chunks are delivered at once
  (no 10 ms sleep per chunk); the third blocks on an `asyncio.Event` so the middleware's
  own timeout ends the drain; `after_answer > 1` no longer races the clock.
- `tests/engine/test_bot_runner.py` — `_max_steps_message` prints the round, phase,
  state number and the last 30 commits with seat and kind; `record_moves` fills it from
  `recent_steps`; test `test_max_steps_message_names_the_repeated_moves` proves repeated
  open/close moves are named; `_human_step` now posts `/reaction-pause/pass` like the UI
  button when the human can pass an open pause, with `test_human_step_passes_an_open_reaction_pause`.

### QA

- `uv run pytest -q tests/test_serve_public.py tests/test_tables.py tests/test_request_limits.py -n 4`
  -> `65 passed in 78.10s`
- `uv run pytest -q tests/engine/test_bot_runner.py -n 4` -> `29 passed in 155.75s`
- `uv run ruff check tests` -> clean
- `uv run mypy tests` -> `Success: no issues found`
- `npx eslint src/domains/battle` -> clean
- `npx vitest --run src/domains/battle --maxWorkers=3` -> `48 files / 523 tests passed`
- `uv run pytest -q tests/test_tickets.py` -> `6 passed`

### Load proof (tests 1 to 3 and 5, three times each)

- Test 1: vitest `node` pinned to CPU 0 with one PowerShell spinner pinned to CPU 0
  (1 worker); `manoeuvres.test.ts -t "nothing is sudden"` passed 3/3, test durations
  18.04 s, 18.03 s, 21.28 s (alone ~2 s, limit 30 s).
- Tests 2, 3 and 5: each `.venv\Scripts\python.exe -m pytest` process started at
  `BelowNormal` priority and pinned to CPU 0 (no extra worker; the machine already ran
  the other builders, the GPU job and the user's game). Passed 3/3 each:
  - `test_port_readings_while_the_funnel_is_open[hiccups]`: 30.79 s, 56.35 s, 62.38 s
  - `test_funnel_closes_when_the_backend_is_gone`: 43.13 s, 41.53 s, 48.77 s
  - `test_close_timeout_logs_table_and_never_closes_store_under_a_writer`: 3.83 s, 4.41 s, 2.02 s
  - `test_a_refused_client_may_finish_sending_but_not_forever`: 1.35 s, 1.26 s, 1.25 s
- The machine-wide stress was not used (limits: at most 4 workers, at most 2 min); the
  slowdown was the test's own priority/affinity plus one spinner for the vitest run.

### Test 4: ten runs alone

Ten runs after the message change: 9 passed, run 7 failed in 56.85 s with the new message.
It ended at `round 1 phase STATUS state 63`; the last 30 moves showed all three
`status:finish-scoring` and `status:redistribute` commits (`#58`..`#63`), and no moves
after `#63`. Cause: a reaction pause opened on the strategy-cards-returned window at
`StatusStep.COMPLETE`; with one human seat windows are unlimited, and the engine's
`legal_actions` offers a human no action during a protective pause (the UI has a separate
Pass button), so `_human_step` returned false and the loop burned the remaining ~2937
iterations on the clock branch. Small fix in the test harness: `_human_step` posts
`/reaction-pause/pass` when `may_pass` allows it; `test_human_step_passes_an_open_reaction_pause`
covers it. All `tests/engine/test_bot_runner.py` (29 tests, including this one) passed in
the QA run above.

### Anti-vacuity

- Test 1: added an alternating +0.5 rad jump to `th` in `Flight.at`
  (`frontend/src/domains/battle/flightBody.ts`) -> `manoeuvres.test.ts:141` failed
  (`left:fighter-0 at 0: expected 0.5 to be less than or equal to 0.18...`). Restored ->
  passed.
- Test 2: changed `$empty -ge 3` to `$empty -ge 1` in `scripts/serve_public.ps1` ->
  `tests/test_serve_public.py:306` (`assert message in run.output`) failed
  (`'The funnel stopped'` absent). Restored -> passed.
- Test 3: made the timeout branch in `src/api/tables.py` close the store, release
  owners and return `True` -> `tests/test_tables.py:1143` failed
  (`DID NOT RAISE ValueError` for reopen while closing). Restored -> passed.
- Test 5 (funnel): removed `$backend.HasExited -or` from the script loop ->
  `tests/test_serve_public.py:290` failed (`no longer belongs to our backend` absent).
  Restored -> passed.
- Test 5 (request limit): disabled the drain loop in `src/api/app.py` (`while False and rest`)
  -> `tests/test_request_limits.py:148` failed (`assert 0 > 1`). Restored -> passed.
- Max-steps message: dropped `kind` from the message lines -> `tests/engine/test_bot_runner.py:1231`
  failed (`assert '#139 p2 transaction-table:close:p1:p2 ...'`). Restored -> passed.
- Human pause pass: `if False and ...` in `_human_step` -> `tests/engine/test_bot_runner.py:1147`
  failed (`assert (False)`). Restored -> passed.

### Skipped

- Full pytest suite, full vitest, Playwright, `npm run build` (orchestrator / test budget).
- No production code changes remain (`src/` and `frontend/src/domains/battle/flightBody.ts`
  restored; `scripts/serve_public.ps1` restored); `scripts/ui_refactor_dev.mjs` untouched.

### Open questions

None.

### Attempt 2

Fixed the review findings:

- `tests/test_serve_public.py`: dies mode no longer writes a done file (the script's
  `finally` ends the stub); the dead funnel cannot win the race. Deleted the unused
  `funnel_seconds` parameter, `PAX_FUNNEL_SECONDS` and its stub use (the non-event tests
  use a short fixed stub wait). `_run` now checks leftover processes also after a
  `TimeoutExpired` (kills the tree, waits, asserts leftovers, then fails clearly on the
  timeout). Kept the cached listener pid for `real` with a comment naming `foreign` as the
  changed-listener case.
- `tests/test_tables.py`: added `_within` (wide 30 s guard, clear message) and raised
  `_yield_until`'s guard to 30 s with its timeout in the message. Applied `_within` to
  the start/close/release waits in the slow-threadpool, close-timeout and retry tests;
  release is set in every `finally`. Event waits stay event waits; no test relies on the
  short clock.
- `tests/test_request_limits.py`: the 5 s guards became 30 s guards.
- `tests/engine/test_bot_runner.py`: removed the deque/`seen`/`record_moves` recorder;
  `_max_steps_message` formats `service.recent_steps(30)` rows directly and `_max_steps_reason`
  is used by both `_play` and `_play_a_round` (the bare `"max steps"` is gone). The message
  test now commits 40 snapshots through a real `StateService` with alternating authors
  and labels, and checks exact lines, sequence order, and 15/15 open/close counts.
- `frontend/src/domains/battle/manoeuvres.test.ts`: the sibling 60 s sampler at line 147
  gets the same explicit 30 s limit.

### QA (Attempt 2)

- `uv run pytest -q tests/test_serve_public.py tests/test_tables.py tests/test_request_limits.py -n 4`
  -> `65 passed in 210.02s`
- `uv run pytest -q tests/engine/test_bot_runner.py -n 4` -> `29 passed in 151.79s`
- `uv run ruff check tests` -> clean
- `uv run mypy tests` -> `Success: no issues found`
- `npx eslint src/domains/battle` -> clean
- `npx vitest --run src/domains/battle --maxWorkers=3` -> `48 files / 523 tests passed`
- `uv run pytest -q tests/test_tickets.py` -> `6 passed`

### Anti-vacuity (Attempt 2)

- Fix 1 (`test_funnel_closes_when_the_backend_is_gone`): changed the script's backend-gone
  message to `The funnel stopped` -> `tests/test_serve_public.py:301` failed
  (`'no longer belongs to our backend'` absent). Restored -> passed.
- Fix 2 (`test_close_timeout_logs_table_and_never_closes_store_under_a_writer` and
  `test_close_drains_slow_threadpool_get_and_refuses_late_requests`): made the timeout
  branch close the store, release owners and return `True` -> `tests/test_tables.py:1156`
  failed (`DID NOT RAISE ValueError`); disabled the in-flight drain (`if False and ...`)
  -> `tests/test_tables.py:1093` failed (`assert not closing.done()`). Both restored ->
  passed.
- Fix 3 (`test_max_steps_message_names_the_repeated_moves`): swapped author and label in
  `_max_steps_message` -> `tests/engine/test_bot_runner.py:1229` failed (`#14 transaction-table:open:p1:p2 p2`
  instead of `#14 p2 transaction-table:open:p1:p2`). Restored -> passed.

### Skipped (Attempt 2)

Full pytest, full vitest, Playwright, `npm run build`; no machine-wide load was added.

### Attempt 3

- `tests/test_tables.py`: added `_entered(started, what)` which bounds the pool thread's
  `started.wait(20.0)` as well as the await; the three slow-route tests use it and set
  `started.set()` beside `release.set()` in both inner and outer `finally` blocks.
  Wrapped the two login/invite `wait_for` calls (lines 713-729) in `_within` (30 s), and
  widened the sync waits in `test_concurrent_create_of_one_id_builds_one_table`
  (`build_release`, `barrier`, `build_started`, `saw_error`, both `thread.join`) to 30 s.
- `tests/engine/test_bot_runner.py`: dropped the second `[-30:]` in `_max_steps_message`;
  the message test now gives the last five commits another round and `Phase.STATUS` and
  asserts both the different round/phase and the five matching message lines.
- QA:
  - `uv run pytest -q -n 4 tests/test_tables.py` -> `40 passed in 18.54s`
  - `uv run pytest -q tests/engine/test_bot_runner.py -k "max_steps"` -> `1 passed in 2.77s`
  - `uv run ruff check tests/test_tables.py tests/engine/test_bot_runner.py` -> clean
  - `uv run mypy tests/test_tables.py tests/engine/test_bot_runner.py` -> no issues
  - `uv run pytest -q tests/test_tickets.py` -> `6 passed in 1.07s`
- Skipped: full suites, Playwright, build; no commit.

### Attempt 4 (item 6: `tests/test_ws_revalidate.py`)

- Server check (not changed): a send stuck past `SEND_TIMEOUT` is intentionally dropped
  (`src/api/connection_manager.py:30`, `:216-220` -> `_drop` `:135-138`): the socket is
  disconnected and closed with 1013, so the second map is not delivered to that dropped
  client; a reconnected client refetches. Flushes are serialized by
  `src/api/state_service.py:96` (`_flush_lock`) and `:595-626` (`_send_outbox`), so a
  second flush waits and sends the newest map last. No path drops only the second map
  while keeping the socket. The flake is the test: `SlowOnce` slept 0.3 s against the
  5 s limit, and under a stalled loop both timers expired together, the timeout
  cancelled the send and `_send_one` dropped the socket (`len([])`).
- Test fix: `SlowOnce` waits on a `release_slow` event instead of sleeping; the test
  waits for the second `/map/load` to set the map (wrapped `ctx.set_map` event), for the
  game lock to be free and for the second flush to wait on `_flush_lock`, then releases
  the first send; `SEND_TIMEOUT` is set to 60 s (above the 30 s guards) so the test's
  held send is not dropped by the clock while it tests flush order. The second POST is a
  task and `assert not second.done()` catches a server that lets it pass the stuck send.
- Neighbours in the same file: added `_until(predicate, timeout=30)` (condition polling
  without fixed sleeps), replaced the `0.01` sleep waits and `asyncio.timeout(5.0)`
  polling loops with it, and widened all `timeout=5.0` guards to 30 s. No assertion was
  weakened.
- Anti-vacuity:
  - `test_a_second_move_during_a_stuck_send_brings_the_newest_map_last`: replaced the
    flush lock with `asyncio.Semaphore(2)` in `src/api/state_service.py` -> failed at
    `tests/test_ws_revalidate.py:439` (`assert not second.done()`). Restored -> passed.
  - `test_a_cancelled_move_is_still_announced`: disabled the changed-signal branch in
    `_send_outbox` (`if False and box.changed:`) -> failed at
    `tests/test_ws_revalidate.py:533` (`{"type": "changed", ...}` absent). Restored ->
    passed.
- QA:
  - `uv run pytest -q -n 4 tests/test_ws_revalidate.py` -> `26 passed in 6.20s`
  - `uv run ruff check tests/test_ws_revalidate.py` -> clean
  - `uv run mypy tests/test_ws_revalidate.py` -> no issues
  - `uv run pytest -q tests/test_tickets.py` -> `6 passed`
- Skipped: full suites, Playwright, build; no commit; `src/` has no changes.



