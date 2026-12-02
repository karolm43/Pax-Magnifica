---
id: T-0010
title: Bot arena that plays algorithms against each other and reports who is better
status: done
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

One command plays many complete games between chosen bot algorithms, at full speed and without the
server, and prints who wins, by how much and how sure that is. A broken algorithm, an illegal move
or a stalled game is reported with a file that reproduces it. Any arena game can be saved and
opened in the normal app.

## Context

- Plan: `docs/bot/PLAN.md` B4 and §4, rules `docs/rules/R65.md` 65.3-65.5, `src/engine/CLAUDE.md`.
- Game creation: `src/core/new_game.create_game` (T-0006). Table loop, clock and algorithm
  contract: `src/engine/simulate.Table`, `src/engine/compute` (T-0007).
- Random line-ups: see `tests/engine/fuzz.py::run_game` (implemented factions, one variant per
  family) and `src/core/faction_support.py`. Move the shared line-up helper to `src/core/` or
  `src/arena/`, do not import `tests`.
- End of game: `state.winner_id`, `state.end_reason`, `state.vps_to_win`.
- Save format: `src/core/event_store.EventStore`; the map is the meta entry written by
  `src/api/context.py::map_meta` (`MAP_META_KEY`). `src/api/__main__.py --save FILE` opens it.
- The guard forbids `time` and `os` in `src/engine`, so the arena is its own top package
  `src/arena/`. It may import `engine` and `core`, never `api`.

## Steps

1. `src/arena/config.py` - `Contestant` (label, algorithm, params) and `ArenaConfig` (contestants,
   games, seed, seats, factions or random, max rounds, VP target, iteration limit, time limit per
   decision, step limit, jobs, output directory, save games).
   A contestant is written `name`, `label=name` or `label=name:key=value,key=value`, so the same
   algorithm can meet itself with different parameters.
2. `src/arena/match.py` - `play_match(config, match) -> MatchResult`: one game, deterministic for
   (seed, iteration limit). The seat of each contestant is known by player id.
   - Fair seating: every base seed fixes the map, factions and decks, and is played once per
     ROTATION of the contestants over the seats, so luck of the map or faction cancels out.
   - Each decision gets only an `Observation`. Its seed derives from (match seed, step, player).
   - Try `result.moves(legal)` in order. Count rejected composed actions, rejected generated
     candidates, fallbacks and algorithm errors per contestant.
   - Ends: winner; `max_rounds` (rank by VP, then the engine's tie-break); `stalled` / `error` /
     `step_limit` = the match is INVALID: it does not count as a win for anybody and is reported.
   - Decision time is measured with an injected clock.
3. `src/arena/tournament.py` - builds the match list, runs it in `jobs` worker processes (registry
   once per worker), gives results in a stable order independent of `jobs`. `Ctrl+C` prints the
   report for finished games.
4. `src/arena/report.py` - per contestant: games, wins, win rate with a 95% Wilson interval, average
   VP, average rank, decisions, average / p95 / maximum decision time, fallbacks, errors, rejected
   composed moves. Per pair of contestants: how often A finished above B. Per faction: games, wins,
   average VP. Plus the list of invalid matches. Text table and JSON. Say explicitly when the
   sample is too small to separate the top two (intervals overlap).
5. `src/arena/__main__.py` - CLI:
   `uv run python -m src.arena --bots random,first --games 12 --seed 1 --players 3 --jobs 4`.
   Flags: `--bots`, `--games` (base seeds; print the real match count = games x rotations),
   `--seed`, `--players 3..6`, `--factions a,b,c`, `--max-rounds`, `--vp`, `--iterations`,
   `--time-limit`, `--jobs`, `--out`, `--save-games`, `--list` (algorithms with the first line of
   their docstring), `--replay FILE` (repeat one match from a report or a failure file),
   `--quiet`. Defaults: 3 players, random factions, `--jobs` = cores - 1, output `arena_reports/`.
   With fewer contestants than seats the contestants repeat round-robin. Live progress: one line
   per finished match with an ETA. Exit code 1 when a match is invalid, 2 for a bad argument with
   a clear message.
   `--iterations` (default) is reproducible; print a note that `--time-limit` is not.
6. Failure file per invalid match: match parameters, contestants, last 30 actions, the state before
   the failing step, the traceback or wait reasons (`core/actor.format_wait_reasons`).
7. `--save-games`: writes the game as a normal save with each step as a history entry, so
   `uv run python -m src.api --save FILE --no-bots` opens it. Check the real flag names.
   Reuse core code for the map meta: move the constant to core if that needs no edit of the dirty
   `src/api/context.py`; otherwise define it once in `core` and add a test that both are equal.
8. `arena.cmd` in the repo root: forwards its arguments; without arguments it runs a short demo
   (`--bots random,first --games 2`) and pauses, so a double click works.
9. `.gitignore` - `arena_reports/`.
10. Tests `tests/engine/test_arena.py`: contestant parsing; rotation gives each contestant each
    seat equally; the same config twice = the same results and final VP (a short game, 2 rounds);
    `jobs=1` and `jobs=2` equal; an algorithm that raises is counted as an error and the game goes
    on; an algorithm that only proposes illegal moves ends with counted rejections; a forced stall
    gives an invalid match with a failure file, and `--replay` accepts it; Wilson interval against
    known values; a saved game opens through `EventStore` with the map; `src/arena` does not import
    `src.api` (AST guard like `test_layer_guard.py`). Keep the file below about 2 minutes.

## Done when

- `uv run python -m src.arena --bots random,first --games 2 --players 3` plays full games to a
  winner and prints the report, with 0 invalid matches.
- The same command gives the same winners and VP on a second run.

## QA

```bash
uv run pytest -q -n 4 tests/engine/test_arena.py tests/engine/test_layer_guard.py
uv run python -m src.arena --list
uv run python -m src.arena --bots random,first --games 2 --players 3 --seed 1
uv run ruff check src/arena tests/engine/test_arena.py
uv run mypy src/arena tests/engine/test_arena.py
```

## Out of scope

- A graphical arena in the app, rating systems over time, new algorithms.
- Changing rules or the generator to make a stalled game pass: report the repro instead.

## Result

### Changed files

- `src/arena/__init__.py`, `src/arena/config.py`, `src/arena/lineup.py`,
  `src/arena/match.py`, `src/arena/tournament.py`, `src/arena/report.py`,
  `src/arena/__main__.py` (new) — the CLI, deterministic matches, the worker pool, the
  per-seat report, failure files and saves.
- `arena.cmd` (new) — forwards arguments; without arguments runs the short demo and pauses.
- `.gitignore` — `arena_reports/`.
- `src/core/event_store.py` — `MAP_META_KEY` (the arena writes a save's map without importing
  `src/api`; `tests/engine/test_arena.py` asserts it equals `src/api/context.MAP_META_KEY`).
- `tests/engine/test_arena.py` (new).

### The six review fixes

1. **Fair seats.** `ArenaConfig.lineup_starts()`: when `players % contestants != 0` every
   starting line-up is played (`A,B,A` and `B,A,B` for 2 bots over 3 seats), each with all
   rotations; 2 seeds x 2 line-ups x 3 rotations = 12 matches, and the real match count is
   printed. All statistics are per **seat**: `seats` played, `wins` (fractional), win rate with
   the fair share `1/players` printed next to it, VP and rank over all the contestant's seats,
   pairwise over every (A seat, B seat) pair. Match names, failure files, saves and `--replay`
   use `seedX-sY-rZ`.
2. **Round-cap ties.** `rank_seats` gives seats tied on VP the average rank; `shared_wins`
   splits the top tie 1/k and keeps 1.0 for a real engine winner. Wilson accepts fractional
   wins. The report prints `Ended by victory: X, at the round cap: Y`.
3. **`--vp` is the real target.** `play_match` sets `state.vps_to_win = config.vp` on the
   created game, so the engine ends it and the algorithm sees the right threshold; the separate
   `vp` end reason is gone (`VALID_REASONS = {"winner", "max_rounds"}`).
4. **Default `--iterations` is 200** (was 1); `first`/`random` ignore it. Tests pass 1 for
   speed.
5. **Loop guard.** `LoopGuard`: one seat repeating the same action (same kind and parameters)
   with an unchanged state 20 times ends the match as `stalled` with a
   "repeated ... without changing the state; the rules are looping" detail instead of burning
   5000 steps. Unit-tested.
6. **Determinism, proven on a frozen tree.** See below.

### Determinism

Root cause of the first cross-run differences: `core/dice.py` and `core/reaction_window.py`
replace a zero `state.rng_seed` with a fresh `secrets` seed. `create_game` leaves it 0, so a
dice roll or a bluff auto-pass differed in every process. The arena now sets
`state.rng_seed = match_rng_seed(base seed)` (and `rng_counter = 0`) on the created game.
`PYTHONHASHSEED=0` is pinned by re-executing the CLI (workers inherit it; `--list` is exempt).

The repo was being edited concurrently, so the proof uses a frozen copy outside the repo:

```powershell
$dst = "$env:TEMP\arena_frozen_final"
# copied: src/, pyproject.toml, uv.lock,
#         assets/enabled_sources.json and assets/{config,data,systems,planets,alias,extra}
Set-Location $dst
$py = "C:\Users\Karol\Desktop\Pax Magnifica\.venv\Scripts\python.exe"
& $py -m src.arena --bots random,first --games 1 --players 3 --max-rounds 4 --seed 1 --jobs 4 --out reports_jobs4 --quiet
& $py -m src.arena --bots random,first --games 1 --players 3 --max-rounds 4 --seed 1 --jobs 1 --out reports_jobs1 --quiet
# compare (only timings excluded; the report's "matches" section is deterministic):
#   matches equal (jobs 4 vs 1): True
#   6 matches, 6 at the round cap, 0 invalid, 9 seats per contestant (fair share 33.3% each)
& $py -m src.arena --bots random,first --games 2 --players 3 --seed 1 --jobs 4 --out reports_full
```

The full 12-match frozen report:

```text
Playing 12 match(es): 2 base seed(s) x 2 line-up(s) x 3 seat rotations, 3 players, seed 1, jobs 4
[  1/12] seed 1 line-up 0 rotation 0: random            9 rounds  807 steps  ok
[  2/12] seed 1 line-up 0 rotation 2: random            9 rounds  799 steps  ok
[  3/12] seed 1 line-up 0 rotation 1: random            9 rounds  913 steps  ok
[  4/12] seed 1 line-up 1 rotation 0: first             9 rounds  708 steps  ok
[  5/12] seed 1 line-up 1 rotation 2: -                 9 rounds  740 steps  stalled
[  6/12] seed 1 line-up 1 rotation 1: first             9 rounds  682 steps  ok
[  7/12] seed 2 line-up 0 rotation 1: random            9 rounds  794 steps  ok
[  8/12] seed 2 line-up 1 rotation 1: -                 4 rounds  318 steps  stalled
[  9/12] seed 2 line-up 0 rotation 0: random            9 rounds  965 steps  ok
[ 10/12] seed 2 line-up 0 rotation 2: random            9 rounds  887 steps  ok
[ 11/12] seed 2 line-up 1 rotation 2: first             9 rounds  690 steps  ok
[ 12/12] seed 2 line-up 1 rotation 0: first             9 rounds  733 steps  ok

Arena: 2 base seed(s) x 2 line-up(s) x 3 rotations = 12 match(es), 3 players, seed 1, jobs 4
Budget: 200 iteration(s) per decision (reproducible); max rounds 10, VP target 10 (the game's vps_to_win), step limit 5000
Factions: random per base seed (implemented, one per family)
Fair share per seat: 33.3% (a tie at the round cap splits the win 1/k).

contestant       algorithm  seats  wins   win%  fair% 95% CI           avgVP  rank   dec.   avg ms   p95 ms   max ms  fall  err  rej
random           random        16   6.0  37.5%  33.3% 0.18..0.61        1.06  1.81   5511      0.0      0.0      1.8     0    0    0
first            first         14   4.0  28.6%  33.3% 0.12..0.55        0.57  2.21   3528      0.0      0.0      0.2     0    0    0

Ended by victory: 10, at the round cap: 0, invalid: 2 (invalid matches count for nobody)
Top two: random vs first - the sample is too small to separate them (their 95% intervals overlap).
Pairwise (every seat of the first above every seat of the second):
  random over first: 10/20 seat pairs (50.0%)
Factions:
  argent: seats 5, wins 1.0, avg VP 1.40
  bastion: seats 5, wins 2.0, avg VP 0.60
  deepwrought: seats 5, wins 1.0, avg VP 0.20
  nomad: seats 5, wins 1.0, avg VP 0.80
  xxcha: seats 10, wins 5.0, avg VP 1.00
Invalid matches: 2
  seed 1 line-up 1 rotation 2: stalled - round 9, phase ACTION, active p3; phase ACTION, round 9; p3 (xxcha) turn: taking a turn
  seed 2 line-up 1 rotation 1: stalled - round 4, phase ACTION, active p1; phase ACTION, round 4; p1 (xxcha) turn: taking a turn
```

Time per game (measurements on the loaded machine, wall clock): a 4-round match is ~93 s on
one worker (`--jobs 1`, 6 matches in 9.3 min) and ~1.5 min with `--jobs 4`; a full game
(~700-965 steps, 9 rounds) is ~5.8 min of worker time (12 full matches in 17.5 min with
`--jobs 4`; the earlier repo run of the same set took ~7 min with `--jobs 11`). The legal-move
generator is the bottleneck (B5): ~0.4 s per accepted move.

### The two invalid matches (copied to `arena_reports/frozen_failures/`)

Both are the same engine defect: the ACTION phase has **all three seats `passed=True`**, the
active seat is one of them, and the game never advances to the STATUS phase. There is **no
pending window, production grant, offer, combat or agenda**; `legal_actions` is empty for every
seat and the wait reason is the generic active-player `turn`.

- `match_seed1-s1-r2.json` — seed 1, line-up 1, rotation 2; seats p1 `first`/deepwrought,
  p2 `first`/nomad, p3 `random`/xxcha. Round 9. All passed (p1 cards 2,6; p2 1,3; p3 4,5);
  active p3/xxcha (VP 2, tactical tokens 0, fleet 13, strategic 1). Last actions:
  `strategy_primary_step, strategy_secondary, strategy_secondary, turn_end, offer_accept,
  turn_pass`. `waits`: p3 `turn` "taking a turn". No card or window is pending; the round
  transition is what hangs.
- `match_seed2-s1-r1.json` — seed 2, line-up 1, rotation 1; seats p1 `random`/xxcha,
  p2 `first`/argent, p3 `first`/bastion. Round 4. All passed (p1 cards 2,5; p2 1,4; p3 3,6);
  active p1/xxcha (VP 0, tactical tokens 0, fleet 4, strategic 0, reinforcements 9). Last
  actions: `expedition_perform, turn_end, thunders_edge_place, turn_pass, turn_end,
  offer_accept, station_convert`; then every seat has passed and p1 is still asked for a turn.
  No card or window is pending; the round transition is what hangs.

The pass-loop guard (fix 5) covers the variant where the same no-op `turn_pass` is repeatedly
accepted; these two are dead ends where no candidate exists at all.

### QA

```text
uv run pytest -q -n 4 tests/engine/test_arena.py tests/engine/test_layer_guard.py
  20 passed in 73.01s

uv run python -m src.arena --list
  Registered algorithms (use a name in --bots; parameters go after a colon):
    first      Passive bot (B1): the generator's safe default move, in generator order.
    random     A random legal candidate (seed from the request) - the arena's reference point.

uv run ruff check src/arena tests/engine/test_arena.py
  All checks passed!

uv run mypy src/arena tests/engine/test_arena.py
  Success: no issues found in 8 source files
```

The ticket's full command `uv run python -m src.arena --bots random,first --games 2
--players 3 --seed 1` is the frozen run above (12 matches; the two engine dead ends are
reported with failure files). A rerun on the merged tree is the orchestrator's final check;
the frozen copy proves the arena itself is deterministic.

Skipped: launching `uv run python -m src.api --save FILE --no-bots` (needs the server/port).
The save is verified through `EventStore` (history = steps + 1, `MAP_META_KEY` present,
`HexGrid.from_placements` works), which is the same path `api.app._restore_grid` uses.
`Ctrl+C` partial reporting is implemented but not exercised automatically. `--time-limit` is a
soft `Budget` deadline: results are not reproducible and the report says so.

### Open questions

- The two ACTION-phase dead ends belong to the engine/generator (routed to T-0014 / T-0009);
  the arena reports them correctly and does not work around them.
- `tests/engine/fuzz.py` still carries its own copy of the line-up helper; switching it to
  `src/arena/lineup.py` is a follow-up (that file was outside this ticket's file set).

