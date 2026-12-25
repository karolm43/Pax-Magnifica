---
id: T-0935
title: Four tests that fail only on a loaded computer, and the "max steps" bot game explains itself
status: open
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
