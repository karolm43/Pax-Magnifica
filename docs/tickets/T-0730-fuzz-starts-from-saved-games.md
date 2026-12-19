---
id: T-0730
title: Fuzzer starts games from saved mid- and late-game snapshots instead of round 1
status: open
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

The fuzzer can start from a saved game (an arena `--save-games` file, a `--dump-windows` save or any `.db` save)
at a chosen round instead of always playing from round 1. Rounds 1-2 look alike in every game, so this spends the
CPU on the mid and late game (agendas, relics, laws, late techs, Mecatol fights) where rare interactions live.

## Context

- User decision 2026-12-19: full checking, no pointless long passes (they take longer than estimated).
- Saves are SQLite `EventStore` files: arena writes `<out>/games/match_<name>.db` with every snapshot
  (`src/arena/match.py:395`, `:482-483`, `_write_save` `:612-628`, map in `MAP_META_KEY`); fuzz
  `--dump-windows` writes `DIR/<content>/<window_stem>__...db` + `index.json` (`tests/engine/fuzz.py:651-675`,
  `:717-733`, `:764-838`).
- Reading: `EventStore(path).history()` lists `(seq, label, is_current)` (`src/core/event_store.py:284`),
  `goto(seq)` returns that snapshot's `GameState` (`:317`), `current()` the last (`:216`). Old saves migrate
  through `src/core/save_migrations.py:35 load_state`; check whether `EventStore` already applies it.
- `BotTable.inject(state)` replaces the server state (`tests/engine/driver.py:291-293`). The table is first
  created through `/game/new`; the injected state must carry its own factions, map and content set, so check
  what `BotTable` caches at construction (seat order, controls, `pax`) and refresh it after the inject.
  All seats must become `BOT`-controlled for the fuzzer (or follow `--seats` from T-0729).
- RNG: a snapshot carries its own `rng_seed`; each fuzz game from a snapshot must reseed with the fuzz seed so
  several seeds from one snapshot diverge (check how `rng_seed` is stored in `GameState`; God-Mode is not
  allowed, change the state before the inject).
- `_Probe.start(state)` builds `Invariants(state, registry)` from the first state (`fuzz.py:1459-1463`); with a
  snapshot start it must baseline on the injected state.
- Failure bundles must replay: store the save path, the chosen seq and the seed; `--replay-file` uses them
  (`fuzz.py:1860-1871`).

## Steps

1. `tests/engine/fuzz.py` - options `--from-saves PATH` (a `.db` file or a directory searched recursively for
   `*.db`) and `--from-round R` (default: the first snapshot whose round is >= R; absent = the save's current
   snapshot). Each (save, seed) pair is one fuzz game; `--games N` caps the total, saves are visited in a stable
   sorted order and seeds cycle `--seed`, `--seed+1`, ...
2. `tests/engine/fuzz.py` / `tests/engine/driver.py` - load the snapshot, reseed its RNG from the fuzz seed,
   set every seat to bot control, `inject` it, refresh the table's cached seat data, baseline `_Probe` on it.
   `--rounds` / `--until-vp` count from the snapshot (play `--rounds` more rounds).
3. `tests/engine/fuzz.py` - the failure bundle records `from_save`, `from_seq`, and `--replay-file` replays it.
   A save that fails to load is reported as a load failure (its own failure kind) and the run continues.
4. `+tests/engine/test_fuzz_from_saves.py` - build a small save in a temp dir (play a short fuzz game with
   `--dump-windows` or write an `EventStore` directly), then: (a) starting from it plays at least one move with
   all probes on; (b) two seeds from the same snapshot diverge; (c) `--from-round` picks the expected seq;
   (d) a corrupt `.db` is a reported load failure, not a crash; (e) replay of the bundle reproduces the start.

## Done when

- `uv run python -m tests.engine.fuzz --from-saves <dir of arena saves> --from-round 3 --games 2 --rounds 1`
  runs both games through every probe.
- Tests (a)-(e) pass; anti-vacuity recorded.

## QA

```bash
uv run pytest -q tests/engine/test_fuzz_from_saves.py tests/engine/test_fuzz_probes.py
uv run ruff check tests/engine/driver.py tests/engine/fuzz.py tests/engine/test_fuzz_from_saves.py
uv run mypy tests/engine/driver.py tests/engine/fuzz.py tests/engine/test_fuzz_from_saves.py
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Mutating snapshots (no God-Mode edits beyond the reseed and control flags).
- `src/arena/**`, new oracles (T-0731), novelty (T-0732/T-0733).
