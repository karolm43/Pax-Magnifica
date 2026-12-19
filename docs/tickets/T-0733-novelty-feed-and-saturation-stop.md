---
id: T-0733
title: Fuzzer and arena feed greedy novelty, and a run stops when it stops finding anything new
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

Long bot runs stop wasting CPU. The fuzzer and the arena keep the set of move signatures, decision windows and
components already reached, pass it to greedy seats (T-0732 novelty), carry it from one run to the next through a
file, and stop starting new games once several finished games in a row reached nothing new.

## Context

- User decision 2026-12-19: no pointless long passes; real runs take longer than estimated.
- T-0732: `params["seen"]` in, `src/engine/signature.py` `action_signature(...)` for the chosen action.
- Fuzz seats: T-0729 (`--seats`), decision call recipe from `src/arena/match.py:421-445`.
- Coverage signals that exist today: window keys of `--dump-windows` (`WindowDump`, `tests/engine/fuzz.py:696-749`),
  `--components` (executed effects / fired hooks; `components_never.txt`, `fuzz.py:2056-2074`), action kinds
  (`--require-kinds`, `--coverage-gate`).
- `--jobs N` runs games in worker processes; the "seen" set is per game inside a worker and merged in the parent
  when a game finishes. Determinism: a game's `seen` input is fixed when the game starts (the merged set at that
  moment, or only the `--seen-file` content when `--deterministic-seen` is given); store it in the failure bundle
  so `--replay-file` reproduces the game.
- Arena: `src/arena/match.py` (`play_match`, request at `:421-430`), config `src/arena/config.py`, CLI
  `src/arena/__main__.py`, tests `tests/engine/test_arena.py`. Arena results compare contestants: novelty is
  opt-in per contestant via its params (`greedy:novelty=1`), the arena only supplies `seen` when that param is > 0.

## Steps

1. `tests/engine/fuzz.py` - `--seen-file PATH` (read at start if it exists, union written back at the end; one
   signature per line, sorted, UTF-8) and per-game `seen` passed to greedy seats in `params["seen"]`; the chosen
   action's signature is added after each accepted step. Signatures, window keys and component keys share the
   file with a prefix (`move:`, `window:`, `component:`).
2. `tests/engine/fuzz.py` - `--stop-when-stale K`: after each finished game, if it added no new `move:`,
   `window:` or `component:` entry, increment a counter, else reset it; at K stop scheduling new games (running
   ones finish). The summary prints how many new entries each game added.
3. `src/arena/match.py`, `src/arena/config.py`, `src/arena/__main__.py` - same `--seen-file` for contestants
   with `novelty > 0` (per match set, merged at match end; stored in the match failure file).
4. `+tests/engine/test_fuzz_novelty.py`, `tests/engine/test_arena.py` - cases: seen file round-trip; a greedy
   seat with `novelty=1` reaches a kind earlier than without it on a fixed seed (or at least plays an unseen
   signature first at a constructed decision); stale stop triggers after K games without novelty and not before;
   replay of a bundle reproduces `seen`; arena passes `seen` only to novelty contestants.

## Done when

- `uv run python -m tests.engine.fuzz --games 6 --rounds 2 --seats "greedy:novelty=1,random,catalog" --seen-file fuzz_reports/t0733/seen.txt --stop-when-stale 2`
  stops early or finishes, and the summary shows the per-game novelty counts.
- Tests pass; anti-vacuity recorded.

## QA

```bash
uv run pytest -q tests/engine/test_fuzz_novelty.py tests/engine/test_arena.py
uv run ruff check tests/engine/fuzz.py src/arena tests/engine/test_fuzz_novelty.py tests/engine/test_arena.py
uv run mypy tests/engine/fuzz.py src/arena tests/engine/test_fuzz_novelty.py tests/engine/test_arena.py
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- How greedy uses `seen` (T-0732). The runner script (T-0737).
