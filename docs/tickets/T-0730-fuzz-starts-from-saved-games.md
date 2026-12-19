---
id: T-0730
title: Fuzzer starts games from saved mid- and late-game snapshots instead of round 1
status: done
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

## Result

### Changed files

- `tests/engine/fuzz.py` - `--from-saves PATH` (file or recursive `*.db` directory, sorted),
  `--from-round R`, `load_snapshot` (read-only `EventStore.load`, first snapshot with round >= R,
  fallback to the last snapshot when the save never reached R, current snapshot when absent),
  `prepare_snapshot_state` (RNG reseed to the fuzz seed, every seat passive `BOT`),
  `GameResult.from_save/from_seq`, load failures as `load failure: ...` results with a bundle,
  snapshot `inject` + `_Probe.start` baseline on the injected state, relative `--rounds`
  (`start_round + rounds`), bundle `from_save`/`from_seq` and `--replay-file` wiring.
- `tests/engine/driver.py` - `BotTable.inject(state, *, grid=None)` sets the live map and refreshes
  the cached registry from the injected state's content set.
- `tests/engine/test_fuzz_from_saves.py` - new tests (a)-(e) plus recursive/sorted directory and
  seed ordering, and corrupt-run continuation.
- `docs/tickets/T-0730-fuzz-starts-from-saved-games.md` - status + result.

### QA

- `uv run pytest -q tests/engine/test_fuzz_from_saves.py tests/engine/test_fuzz_seats.py tests/engine/test_fuzz_probes.py` - 39 passed (104.45s). Includes the pinned default-path hash test.
- `uv run pytest -q tests/engine/test_fuzz_games.py -k "replay or bundle"` - 1 passed (25.68s).
- `uv run ruff check tests/engine/driver.py tests/engine/fuzz.py tests/engine/test_fuzz_from_saves.py` - clean.
- `uv run mypy tests/engine/driver.py tests/engine/fuzz.py tests/engine/test_fuzz_from_saves.py` - clean.
- `uv run pytest -q tests/test_tickets.py` - 6 passed.
- Real run (short, `--jobs 2`, capped by timeout): copied two round >= 3 saves from `fuzz_reports/windows/official` (read-only source) into a temp dir and ran `uv run python -m tests.engine.fuzz --from-saves <tmp> --from-round 3 --games 2 --rounds 1 --jobs 2 --out <tmp>/out` -> two OK games (seed 1: 4p round 6, 14 steps, 26.7s; seed 2: 5p round 4, 4 steps, 9.6s), 0 failed, every probe on.
- Skipped: frontend QA (backend-only change); no `-n auto` on `tests/engine` (shared CPU, per harness rule).

### Anti-vacuity

All production edits were reverted via the edit tool only (never git), the affected test run
red, then restored and the file run green again (`7 passed in 11.10s`).

- `test_from_save_plays_moves_with_all_probes_on` (a): disabled `table.inject(...)` in
  `run_game`; `assert starts[0].round_number == 2` failed (`AssertionError: assert 1 == 2`,
  line 142). Restored.
- `test_from_save_plays_moves_with_all_probes_on` (a, map): disabled
  `ctx.current_grid = grid` in `BotTable.inject`; `assert injected_positions == saved_positions`
  failed (line 156). Restored.
- `test_two_seeds_from_same_snapshot_diverge` (b): made `prepare_snapshot_state` return before
  reseed/controls; `assert start_one.rng_seed == 1 and start_one.rng_counter == 0` failed
  (`AssertionError: assert (3 == 1)`, line 200). Restored.
- `test_from_round_picks_first_snapshot_at_or_after_round` (c): disabled the `round_number`
  filter in `load_snapshot`; `assert seq_one == 1 and state_one.round_number == 1` failed
  (`assert (3 == 1)`, line 217). Restored.
- `test_corrupt_save_is_reported_load_failure` (d): narrowed the load `except Exception` to
  `ValueError`; the test failed with `sqlite3.DatabaseError: file is not a database` from
  `src/core/event_store.py:63` instead of a reported load failure. Restored.
- `test_failure_bundle_replays_from_save` (e): removed the `from_save`/`from_seq` bundle fields;
  failed `KeyError: 'from_save'` at the doc assertion. Restored; then disabled `from_seq`
  replay injection; failed `KeyError: 'from_seq'` at the captured-kwargs assertion. Restored.
- `test_from_saves_directory_visits_sorted_saves_and_seeds`: changed `rglob` to `glob`;
  `assert jobs == [...]` failed (line 285). Restored.

### Open questions / notes

- A save that never reaches `--from-round R` falls back to its last snapshot (documented) rather
  than being a load failure.
- `--games N` walks sorted saves round-robin and increments the seed per game
  (`--seed`, `--seed+1`, ...), so every game in a run has a distinct seed.
- Autonomous arena seats are converted to passive fuzzer bots (`bot_autonomy=False`) along with
  `control_type=BOT`; no other snapshot state is edited.

### Attempt 2

Review fixes:

- `tests/engine/fuzz.py` - `load_snapshot` now refuses a missing/non-file path with
  `FileNotFoundError` before opening anything, copies the source save into a cleaned-up
  `tempfile.TemporaryDirectory`, and opens `EventStore` only on that copy, so old-save schema
  migration (`ALTER TABLE`) never rewrites the source and a missing path never creates a `.db`.
- `tests/engine/fuzz.py` - `_snapshot_grid` now requires usable `MAP_META_KEY` metadata: absent,
  broken or empty map metadata raises and becomes a `load failure:` result.
- `tests/engine/fuzz.py` - `params` records the chosen `from_seq` (also when `--from-round`/current
  selected it) and `_REPLAY_KEYS` includes `from_seq`, so `record_failures` corpus entries replay the
  exact snapshot seq rather than re-selecting by round.
- `tests/engine/driver.py` - `BotTable.inject` docstring corrected: the registry is the caller's
  (resolved from the save's content set before constructing the table), not derived by `inject`;
  removed the redundant registry reassignment.
- `tests/engine/test_fuzz_from_saves.py` - added an old-schema save fixture proving source
  bytes/mtime stay unchanged, missing-path load failure with no file created, missing/broken map
  metadata load failures, `--from-round` fallback to the last snapshot, same-seed determinism,
  `--seats` + `--from-saves` smoke, and corpus `from_seq` replay.

QA (Attempt 2):

- `uv run pytest -q tests/engine/test_fuzz_from_saves.py tests/engine/test_fuzz_seats.py tests/engine/test_fuzz_probes.py` - 47 passed (123.17s).
- `uv run pytest -q tests/engine/test_fuzz_games.py -k "replay or bundle"` - 1 passed (29.94s).
- `uv run ruff check tests/engine/driver.py tests/engine/fuzz.py tests/engine/test_fuzz_from_saves.py` - clean.
- `uv run mypy tests/engine/driver.py tests/engine/fuzz.py tests/engine/test_fuzz_from_saves.py` - clean.
- `uv run pytest -q tests/test_tickets.py` - 6 passed.

Anti-vacuity (Attempt 2, all reverts via edit tool only, restored after):

- Source copy / missing path: disabled the copy and existence check (opened the source in place);
  `test_load_snapshot_never_modifies_source` failed on
  `assert path.read_bytes() == before_bytes` (line 415, SQLite header diff), and
  `test_missing_save_path_is_load_failure_without_creating_file` failed with
  `ValueError: save has no snapshots` from `fuzz.py:1774` instead of `FileNotFoundError`.
  Restored.
- Map metadata: made `_snapshot_grid` return an empty `HexGrid` instead of raising; both
  `test_save_without_or_broken_map_meta_is_load_failure[missing/broken]` failed with
  `Failed: DID NOT RAISE ValueError` (line 457). Restored.
- Corpus seq: removed `from_seq` from `_REPLAY_KEYS`; `test_corpus_entry_replays_the_exact_snapshot_seq`
  failed with `KeyError: 'from_seq'` (line 563). Restored; then disabled
  `params["from_seq"] = snapshot_seq`; the same test failed `assert None == 2` (line 556).
  Restored.
- From-round fallback: removed the last-snapshot fallback; `test_from_round_beyond_last_snapshot_uses_last`
  failed with `KeyError: 'no snapshot at round >= 99'` from `fuzz.py:1790`. Restored.
- Green re-run after restoring everything: 47 passed (123.17s).
