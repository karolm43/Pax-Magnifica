---
id: T-0729
title: Fuzzer seats can be played by greedy, random or the catalog order (mixed tables over HTTP)
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

The fuzzer (`tests/engine/fuzz.py`), which already sends every move through the real HTTP API and checks
invariants, web-data, projections and illegal probes, can seat a mix of players at one table: some seats play
greedy (optionally with `explore`), some play random, some keep today's catalog order. A greedy game then gets
every oracle of the fuzzer for free, and a weak or chaotic seat next to strong ones creates edge states that
strong players alone never create.

## Context

- User decision 2026-12-19 (director session, Polish): the full bot test must have every mechanism so the app is
  really checked; no pointless long passes. Overrides the `QUEUE.md` freeze for T-0729..T-0737.
- `tests/engine/driver.py`: `Policy = Callable[[list[Action]], list[Action]]` (`:39`), one `self.policy` for the
  whole table (`:140`, applied at `:232` inside `step` `:211-273`). Candidates per seat:
  `legal_actions(observe(state, ctx, pid), ctx, reactions=self.reactions)` (`:220`), filtered by
  `without_repeated_asks` (`:226`). Per-seat `controls` already exist (`:153-161`). The table owns a FastAPI
  `TestClient` (`:146-149`).
- How the arena asks an algorithm for an order (copy this recipe, do not import `src/arena`):
  `src/arena/match.py:421-445` builds `compute.DecisionRequest(observation=observe(...), legal=tuple(legal),
  algorithm=..., params=..., seed=_decision_seed(...), max_iterations=..., placements=...)` and calls
  `compute.decide(request, compute.DecisionContext(engine=..., budget=compute.Budget(...),
  rng=random.Random(request.seed)))`, with `default_result` fallback (`:455`). `_decision_seed` is a CRC32 of
  (match seed, step, player) (`:246-248`). Test helper with the same recipe: `tests/engine/test_greedy.py:134-161`.
- Algorithms registered today: `first`, `random` (`src/engine/algorithms/baseline.py:13`, `:24`), `greedy`
  (`src/engine/algorithms/greedy.py:65`). Contestant grammar `label=name:key=value,...` is parsed by
  `src/engine/contestants.py` (`parse_contestants`); reuse it, do not write a second parser.
- The bot's view is `observe(...)` (strict projection, `src/engine/observation.py:38-46`); `src/engine/CLAUDE.md`
  fairness rules apply to greedy seats. Decisions must be reproducible: seed from (game seed, step, seat), an
  iteration budget, never wall-clock.
- `fuzz.run_game(...)` signature `fuzz.py:1514-1532`; `BotTable(...)` built at `fuzz.py:1634-1646`; CLI
  `fuzz.py:1922-1993`; `--replay-file` stores the arguments of a failing game (`fuzz.py:1860-1871`), so the new
  argument must be stored and replayed too.
- Greedy is expensive (T-0257: a 6p greedy game ~48 min wall on 6 workers, user: real runs are longer). Keep the
  default unchanged (every seat = catalog order) so existing fuzz runs and `tests/engine/test_fuzz_games.py` keep
  their speed and results.

## Steps

1. `tests/engine/driver.py` - per-seat policy: a seat policy receives `(state, pid, candidates)` (or the
   observation; pick one and document it) and returns the reordered candidates. Keep the old table-wide `policy`
   argument working (it becomes the default for seats without their own).
2. `tests/engine/fuzz.py` - new option `--seats SPEC` (comma list, one contestant per seat in seat order, cycled
   when shorter than the table; grammar of `parse_contestants`, e.g.
   `--seats "greedy:explore=0.3,greedy,random,catalog"`). `catalog` = today's behaviour; any registered
   algorithm name goes through `compute.decide` with the arena recipe above; `--iterations N` (default: the
   arena default `src/arena/config.py:31`) is the greedy budget. Store `seats` and `iterations` in the failure
   bundle so `--replay-file` replays the same table, and print the seat line-up in the game summary.
3. `tests/engine/fuzz.py` - a rejected greedy/random first choice is not a failure by itself (the driver already
   tries the next candidate); keep the `--max-first-rejected` counter meaningful only for `catalog` seats and say
   so in its help text.
4. `+tests/engine/test_fuzz_seats.py` - cases: (a) `--seats` absent gives the same moves as today for one short
   fixed seed (compare the step log or final state hash of a 1-round game); (b) a `random` seat and a
   `catalog` seat at the same table take different moves at the same decision; (c) a `greedy` seat with
   `iterations` small plays at least one move through HTTP and the game passes the `_Probe` checks; (d) the
   failure bundle round-trips `seats`.

## Done when

- `uv run python -m tests.engine.fuzz --games 1 --rounds 2 --seats "greedy:explore=0.3,random,catalog" --seed 5`
  finishes with every `_Probe` check active and the summary shows the line-up.
- Without `--seats`, fuzz output for a fixed seed is unchanged (test (a)).
- The four tests above pass; anti-vacuity recorded.

## QA

```bash
uv run pytest -q tests/engine/test_fuzz_seats.py tests/engine/test_fuzz_probes.py
uv run ruff check tests/engine/driver.py tests/engine/fuzz.py tests/engine/test_fuzz_seats.py
uv run mypy tests/engine/driver.py tests/engine/fuzz.py tests/engine/test_fuzz_seats.py
uv run python -m tests.engine.fuzz --games 1 --rounds 2 --seats "greedy:explore=0.3,random,catalog" --seed 5 --out fuzz_reports/t0729
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Starting from saved games (T-0730), new oracles (T-0731), novelty (T-0732, T-0733).
- `src/arena/**` and `src/engine/algorithms/**` (no change to how greedy decides).
- Long runs: the smoke command above only.

## Result

### Attempt 1

Changed files:
- `tests/engine/driver.py` — `SeatPolicy = Callable[[GameState, str, list[Action]], list[Action]]`
  and `policies: dict[str, SeatPolicy] | None` on `BotTable` (keyed by `p1`.., unknown seat ids
  rejected). `step` calls the per-seat policy with `(state, pid, candidates)`, falling back to the
  existing table-wide `policy` for seats without an entry. `first_rejected` counts generator-default
  rejections only for catalog seats (no per-seat policy); algorithm-seat rejections still count in
  `rejections` and are retried normally.
- `tests/engine/fuzz.py` — `parse_seats`/`seat_lineup`/`seat_policies`/`_contestant_text`/
  `_decision_seed`. `--seats SPEC` (one contestant per seat, cycled; `catalog` = existing scenario
  policy; registered algorithms via `compute.decide` with the arena `DecisionRequest` recipe,
  `observe(state, ctx, pid)`, CRC32 seed from `(seed, decision step, seat)`, `Budget` from
  `--iterations`, `default_result` fallback) and `--iterations N` (default arena
  `DEFAULT_ITERATIONS`). `seats`/`iterations` stored in `params`/`resolved` (failure bundle and
  corpus replay keys) and passed through `_jobs`; line-up printed per game and in the summary only
  when `--seats` is given. `--max-first-rejected` help text says it counts catalog seats only.
- `tests/engine/test_fuzz_seats.py` — four cases (a)-(d) from the ticket.

QA run this session:
- `uv run ruff check tests/engine/driver.py tests/engine/fuzz.py tests/engine/test_fuzz_seats.py`
  — No issues found.
- `uv run mypy tests/engine/driver.py tests/engine/fuzz.py tests/engine/test_fuzz_seats.py`
  — No issues found.
- `uv run pytest -q tests/engine/test_fuzz_seats.py tests/engine/test_fuzz_probes.py`
  — 24 passed in 81.20s.
- `uv run pytest -q tests/test_tickets.py` — 6 passed in 0.42s (re-run after this Result edit).
- `uv run python -m tests.engine.fuzz --games 1 --rounds 2 --seats "greedy:explore=0.3,random,catalog" --seed 5 --out fuzz_reports/t0729`
  — OK `seed=5 mixed players=5 round=2 steps=197 213.8s seats=greedy:explore=0.3/random/catalog/greedy:explore=0.3/random`;
  0 failed, `rejected candidates: 1 (default candidate rejected: {})`, summary printed
  `seat line-up: p1=greedy:explore=0.3, p2=random, p3=catalog, p4=greedy:explore=0.3, p5=random`.

Skipped checks: full `tests/engine` suite and `pytest -n auto` on `tests/engine` (forbidden by
orchestrator due to cost; not touched). No frontend changes.

Anti-vacuity:
- Driver wiring reverted (`seat_policy = None` in `tests/engine/driver.py` step) and re-run:
  `tests/engine/test_fuzz_seats.py -k "random_and_catalog or greedy_seat"` → 0 passed, 2 failed:
  `test_random_and_catalog_seat_take_different_moves_at_same_decision`
  (`AssertionError: the random seat policy was never asked by the driver` at
  `test_fuzz_seats.py:99`) and
  `test_greedy_seat_small_budget_plays_through_http_and_passes_probe`
  (`assert calls["greedy"] >= 1`, `assert 0 >= 1` at `test_fuzz_seats.py:132`).
  Restored → full file 4 passed.
- Failure-bundle params reverted (removed `seats`/`iterations` keys from `run_game` params) and
  re-run `test_failure_bundle_round_trips_seats` → failed `KeyError: 'seats'` at
  `test_fuzz_seats.py:164`; restored → passed.
- Default-path mutation (made absent `--seats` build a `random` lineup) and re-run
  `test_without_seats_keeps_todays_moves` → failed `assert 94 == 95` at
  `test_fuzz_seats.py:57` (game step log changed); restored → passed (digest
  `32a2de8b…` matches the pre-change step log).
- All temporary edits fully restored; `ANTI-VACUITY` grep is empty. The full QA test runs above
  were executed after restoration.

### Attempt 2

Review fixes:

1. `first_rejected` (driver + fuzz help): `default` is recorded for every seat again, so a
   generator candidate core refuses is counted and exampled even when an algorithm seat reorders
   it; `--max-first-rejected` is meaningful for the whole table and the help text says so.
   Catalog/default path is unchanged (test (a) digest stays green). New test:
   `test_algorithm_seat_generator_default_rejection_is_counted`.
2. Algorithm fallbacks/errors: `SeatStats` (`fallbacks` counter per contestant label + first 10
   examples) is filled by every algorithm seat on an exception or `decision.fallback/error`
   (the arena pattern), copied to `GameResult.algorithm_fallbacks` /
   `algorithm_fallback_examples`, written into the failure bundle, and shown in the summary
   (`algorithm fallbacks: {...}` + seed examples). New tests:
   `test_raising_algorithm_is_reported` and
   `test_algorithm_fallback_is_shown_in_summary`.
3. Decision seed: each seat owns its `itertools.count()` ordinal, so the seed is
   `CRC32(f"{gameSeed}:{seatOrdinal}:{player_id}")` per seat; `_decision_seed`/`seat_policies`
   docstrings say so. No `--seats` path is untouched (test (a) byte-identical step log). New test:
   `test_decision_seed_is_per_seat_not_shared_across_seats`.
4. `parse_seats(text, *, registry=None)` validates algorithm parameters against the algorithm's
   `engine_config.algorithm_params` keys (underscore comment keys ignored); `catalog` accepts no
   parameters, `random,x=bogus` / `catalog:foo=1` / `greedy:bogus=1` / unknown algorithms raise
   `ValueError`. CLI validation passes the content registry. New parametrized test:
   `test_parse_seats_rejects_unknown_algorithms_and_parameters`.
5. Test (c) now uses `web_data_every=20`, with `result.steps >= 20`, so the heavy round-trip +
   web-data probe fires at least once.

QA (Attempt 2):
- `uv run ruff check tests/engine/driver.py tests/engine/fuzz.py tests/engine/test_fuzz_seats.py`
  — No issues found.
- `uv run mypy tests/engine/driver.py tests/engine/fuzz.py tests/engine/test_fuzz_seats.py`
  — No issues found.
- `uv run pytest -q tests/engine/test_fuzz_seats.py tests/engine/test_fuzz_probes.py`
  — 32 passed in 94.55s.
- `uv run pytest -q tests/engine/test_fuzz_games.py -k "replay or bundle or old"`
  — 2 passed in 115.22s; selected ids:
  `tests/engine/test_fuzz_games.py::test_replay_file_reruns_a_bundle`,
  `tests/engine/test_fuzz_games.py::test_stale_window_folder_is_refused_or_cleared`.
- `uv run pytest -q tests/test_tickets.py` — 6 passed in 0.93s (re-run after the Attempt 2 edits).
- `uv run python -m tests.engine.fuzz --games 1 --rounds 2 --seats "greedy:explore=0.3,random,catalog" --seed 5 --out fuzz_reports/t0729`
  — OK `seed=5 mixed players=5 round=2 steps=204 298.0s seats=greedy:explore=0.3/random/catalog/greedy:explore=0.3/random`;
  0 failed, `rejected candidates: 1 (default candidate rejected: {})`, no algorithm fallbacks,
  summary printed `seat line-up: p1=greedy:explore=0.3, p2=random, p3=catalog, p4=greedy:explore=0.3, p5=random`.

Anti-vacuity (Attempt 2):
- `driver.py` default scoped to catalog seats again → `test_algorithm_seat_generator_default_rejection_is_counted`
  failed at `test_fuzz_seats.py:217` (`assert report.first_rejected[bad_ref[0].kind] == 1`, `assert 0 == 1`); restored.
- `fuzz.py` exception `record(...)` removed → `test_raising_algorithm_is_reported` failed at
  `test_fuzz_seats.py:245` (`assert result.algorithm_fallbacks["random"] == 1`, `assert 0 == 1`); restored.
- `fuzz.py` shared step counter across seats → `test_decision_seed_is_per_seat_not_shared_across_seats`
  failed at `test_fuzz_seats.py:295` (index 1 `('p2', 3316638053) != ('p2', 2098431488)`); restored.
- All temporary edits restored; full QA test runs above were executed after restoration.
