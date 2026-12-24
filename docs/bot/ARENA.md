# Bot arena and your own algorithm

How to write a bot algorithm, test it in the arena and play against it. Design rules:
`docs/rules/R65.md`. Plan and results: `docs/bot/PLAN.md`. Hunting rule bugs: `docs/bot/FUZZER.md`.

## 1. Quick start

```powershell
# which algorithms exist
uv run python -m src.arena --list

# a short tournament: 4 maps, 3 players, every core but one
uv run python -m src.arena --bots greedy,random,first --games 4 --players 3

# play a normal game against an algorithm
start.cmd --bot greedy
```

`arena.cmd` does the same as `uv run python -m src.arena`; a double click runs a small demo.

## 2. Write an algorithm

One file in `src/engine/algorithms/`. Nothing else has to be registered: the arena, the live game and
the tests find it by name.

```python
"""My first bot."""

from src.engine.compute import (
    DecisionContext, DecisionRequest, DecisionResult, register_algorithm,
)


@register_algorithm("mybot")
def mybot(request: DecisionRequest, context: DecisionContext) -> DecisionResult:
    """Scores whenever it can, otherwise prefers activating systems over passing."""
    rank = {"objective_claim": 0, "status_score": 0, "tactical_activate": 1, "turn_pass": 9}
    order = sorted(range(len(request.legal)), key=lambda i: (rank.get(request.legal[i].kind, 5), i))
    return DecisionResult(order=tuple(order), algorithm="mybot", state_seq=request.state_seq)
```

What the algorithm gets:

| Input | Meaning |
|---|---|
| `request.observation.view` | the game as this seat sees it: no foreign hands, no deck order, no dice seed |
| `request.observation.offers`, `.strategy_prompt` | the questions the game asks this seat now |
| `request.legal` | ready candidates; index 0 is always the safe default (pass, decline, end step) |
| `request.params` | parameters from `--bots` / `engine_config.json` |
| `context.engine` | static data (`registry`), the map (`grid`) and the game clock (`now`) |
| `context.budget` | call `spend()` after each iteration and stop when it returns `False` |
| `context.rng` | the only allowed source of randomness |

What it returns: `order`, indices into `request.legal` from best to worst, and optionally `actions`,
moves it composed itself (an exact fleet, cargo, payment or trade). Composed moves are tried first;
the rules check each one, and a rejected move falls through to the next. The models are in
`src/engine/actions*.py`.

To look ahead, play on a private copy: `simulate.determinize(request.observation, context.engine,
context.rng)` deals plausible hidden cards, `simulate.Table` applies moves with the real rules and
`simulate.playout` plays on. `evaluate.py` holds reusable terms for judging a position.
**`src/engine/algorithms/greedy.py` is the template to copy.**

Not allowed in `src/engine` (a test guards it): the clock, unseeded randomness, imports from `src/api`
and God-Mode.

## 3. Compare algorithms

```powershell
# the same algorithm with two settings (quote the value because of ; and =)
uv run python -m src.arena --bots "wide=greedy:samples=2;deep=greedy:continuation=10" --games 6 --players 4
```

| Flag | Meaning |
|---|---|
| `--games N` | number of maps; every map is played with each seat rotation, so matches = N x rotations |
| `--players 3..6`, `--factions a,b,c` | table size; fixed factions instead of random ones |
| `--seed S` | first seed; the same command with the same seed gives the same games |
| `--iterations N` | thinking budget per decision (default 200), reproducible |
| `--time-limit S` | seconds per decision instead; close to the live game, not reproducible |
| `--max-rounds N`, `--vp N` | shorter games for a quick check |
| `--jobs N` | worker processes (default: cores - 1) |
| `--save-games` | keep every game as a save file |
| `--replay FILE` | repeat one match from a report or a failure file |
| `--no-autonomy` | passive seats: the engine decides reactions and trades for the bots |

Reading the report: compare `win%` with `fair%` (what pure luck would give). "The sample is too small"
means the 95% ranges overlap: play more maps before you believe the order. `err` and `fall` must be
0, otherwise your algorithm crashed and the default move was played. `rej` counts composed moves the
rules refused.

Reports and failures are in `arena_reports/` (not in git). An invalid match counts for nobody; its file
in `arena_reports/failures/` holds the last moves and the full state.

Watch a saved game, step by step with Undo / Redo:

```powershell
uv run python -m src.api --save arena_reports/games/<file>.db --no-bots
```

## 4. Play against it

`start.cmd --bot mybot` (or `uv run python -m src.api --bot mybot:key=value` for the backend only) lets
every bot seat play your algorithm for this session. The live budget is 2 s for a decision and 10 s for
an important one; after that the default move is played, so respect `context.budget`.

- `--bot-autonomy`: the bots also answer reactions, trades and the starting secret objective
  themselves (the arena does this by default; the live game does not).
- Permanent choice per difficulty: `algorithm_by_difficulty` in `assets/config/engine_config.json`
  (shipped: `greedy` for EASY, NORMAL and HARD) with `"executor": "process"`, so the server does not
  freeze while a bot thinks. Edit the file, not the code; `--bot` overrides it for one session.

Restart the server after changing an algorithm file.

## 5. Speed

`uv run python -m src.arena.bench` prints the cost of the basic operations, including the
`greedy cpu` column (T-0900): the mean CPU time of ONE simulated move of `greedy` (one
`_lookahead`: apply the candidate on a copy, play the short continuation, evaluate), averaged
over every candidate of the position (with the same shared odds cache a real decision uses;
the setup of the pass - determinize and settings - is included in the timed time).
Measured old/new on the same machine (`src.arena.bench`, official content): one simulated
move took 337-1445 ms before T-0900 (per position: 542.46, 511.10, 337.40 ms at 3 players
rounds 1/3/6; 716.80, 508.68, 1444.60 ms at 6 players) and 76-144 ms after (99.52, 111.84,
81.54, 143.55, 75.95, 132.81 ms) - 4.1 to 10.9 times faster per position, median 526.78 ->
105.68 ms (5.0x), with identical simulation results (parity tests; interleaved old/new turns
at machine load 4-49% confirm ratios of 3.6-7.8x on every measured position). In the same
final bench run: listing moves 32-67 ms warm, playing the default move on a copy 16-23 ms,
dealing hidden cards about 2 ms.

What that means for the thinking budgets: at ~110 ms per simulated move the 2 s budget
(1.7 s soft) tries about 15 moves instead of about 3, and the 10 s budget (8.5 s soft) about
75 instead of about 16 - most of a typical ~20-candidate list now gets looked at in 2 s. The
absolute numbers move with machine load; only old/new ratios in turns are meaningful, and
the bench says so itself.
