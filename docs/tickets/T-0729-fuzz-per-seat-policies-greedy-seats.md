---
id: T-0729
title: Fuzzer seats can be played by greedy, random or the catalog order (mixed tables over HTTP)
status: open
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
