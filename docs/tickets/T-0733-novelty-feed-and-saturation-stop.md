---
id: T-0733
title: Fuzzer and arena feed greedy novelty, and a run stops when it stops finding anything new
status: done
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

1. `tests/engine/fuzz.py` - `--seen-file PATH` (versioned JSON `{"version": 1, "entries": [...]}`,
   sorted UTF-8 entries, read at start if it exists, union written back atomically at the end; never inside
   `saves/`; a corrupt/old file is reported, not crashing) and per-game `seen` passed to greedy seats in
   `params["seen"]`; the chosen action's signature is added after each accepted step. Signatures, window keys
   and component keys share the file with a prefix (`move:`, `window:`, `component:`).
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

## Result

Changed files:
- `tests/engine/fuzz.py` - added `--seen-file PATH`, `--deterministic-seen`,
  `--stop-when-stale K`. Shared seen entries use the prefixes `move:`,
  `window:`, `component:`; the per-game live set feeds greedy seats through `params["seen"]`
  (only `move:` entries, prefix stripped) and the probe records each accepted action's signature
  and the reached `decision_window` key; `--components` usage keys add `component:` entries.
  `run_game(..., seen=...)` stores the input in `params["seen"]` (failure bundle replay) and
  returns the game's union in `GameResult.seen`; the parent merges completed games, counts new
  entries per game (`GameResult.new_seen`), prints them in the per-game line and a
  `novelty per game:` summary line, and stops scheduling after K zero-novelty games (running
  workers finish). `--jobs N` uses dynamic scheduling so each game gets the merged set at its
  start (or only the file content with `--deterministic-seen`). Default catalog path is
  untouched (`tests/engine/test_fuzz_seats.py` pinned hash passes).
- `src/arena/config.py` - `ArenaConfig.seen_file` and replay-only `seen_input`; shared seen-file
  helpers (`SEEN_FILE_VERSION = 1`): versioned JSON (`{"version": 1, "entries": [...]}`),
  sorted UTF-8 entries, atomic temp-file + `os.replace`, cross-process lock on merge, refusal
  to write anywhere inside `saves/`, corrupt/old/wrong-shape files reported as warnings and
  treated as empty instead of crashing.
- `src/arena/match.py` - match-scoped seen set: reads the seen file (or replay `seen_input`),
  supplies `params["seen"]` only to contestants whose `novelty > 0`, records accepted move
  signatures (`move:` prefix), merges the match set back into the seen file at match end, stores
  the match's seen input under `"seen"` in the failure file and restores it in `replay_document`.
  `MatchResult.seen` exposes the reached entries.
- `src/arena/__main__.py` - `--seen-file FILE` wired into `ArenaConfig`.
- `+tests/engine/test_fuzz_novelty.py` - 11 tests: versioned sorted atomic round-trip, never
  inside `saves/`, corrupt/old/shape warnings, CLI old-file report + rewrite, greedy-only seat
  feed, probe adds chosen signature after an accepted step, constructed-decision greedy
  novelty-first, stale stop after K and not before, stale counter reset, deterministic-seen
  input, failure bundle replay preserving `seen`.
- `tests/engine/test_arena.py` - 3 tests: arena passes `seen` only to novelty contestants and
  merges into the seen file; failure file stores input and replay uses stored input even after
  the file grows; corrupt seen file is reported and replaced without crashing.

QA (run in this session):
- `uv run pytest -q tests/engine/test_fuzz_novelty.py tests/engine/test_fuzz_seats.py tests/engine/test_fuzz_probes.py tests/engine/test_arena.py` - 75 passed in 206.04s.
- `uv run ruff check tests/engine/fuzz.py src/arena tests/engine/test_fuzz_novelty.py tests/engine/test_arena.py` - No issues found.
- `uv run mypy tests/engine/fuzz.py src/arena tests/engine/test_fuzz_novelty.py tests/engine/test_arena.py` - No issues found.
- `uv run pytest -q tests/test_tickets.py` - 6 passed in 0.56s.
- Real run: `uv run python -m tests.engine.fuzz --games 6 --rounds 2 --seats "greedy:novelty=1,random,catalog" --seen-file fuzz_reports/t0733/seen.txt --stop-when-stale 2 --jobs 2` - 6 games, 897 steps, 0 failed; did not stop early because every game added new entries; summary: `novelty per game: seed 2: +43, seed 3: +28, seed 1: +28, seed 4: +25, seed 5: +22, seed 6: +5`.

Skipped checks: full backend suite / `-n auto` (shared CPU per brief); frontend QA (backend-only changes).

### Anti-vacuity

Temporarily disabled the production hunks with `if False:`/commented assignment: greedy seat
`params["seen"]` feed, probe move-signature add, both stale-stop conditions and
`params["seen"]` storage in `tests/engine/fuzz.py`; novelty seat seen assignment in
`src/arena/match.py`; `inside_saves` checks and old-version check in `src/arena/config.py`.
Ran:
`uv run pytest -q tests/engine/test_fuzz_novelty.py tests/engine/test_arena.py -k "seen or novelty or stale or probe_or or greedy_seat or failure_bundle_replays or corrupt_and_old or never_inside" --tb=short`
- 5 passed, 9 failed:
  - `test_seen_file_never_inside_saves` at `tests/engine/test_fuzz_novelty.py:64`: `DID NOT RAISE ValueError`.
  - `test_corrupt_and_old_seen_files_are_reported_not_crashing` at `:84`: `assert ['move:old'] == []`.
  - `test_cli_reports_old_seen_file_and_continues` at `:116`: `assert 'unsupported version' in ''`.
  - `test_fuzzer_feeds_seen_only_to_greedy_seats` at `:150`: `KeyError: 'seen'`.
  - `test_probe_adds_the_chosen_action_signature_after_an_accepted_step` at `:174`: `assert expected in seen`.
  - `test_greedy_seat_plays_an_unseen_signature_first_at_a_constructed_decision` at `:203`: `assert 'phase:ACTION|tactical_activate' != 'phase:ACTION|tactical_activate'`.
  - `test_stale_stop_triggers_after_k_games_without_novelty_and_not_before` at `:244`: `assert [1, 2, 3, 4, 5, 6] == [1, 2, 3]`.
  - `test_failure_bundle_replays_the_seen_input` at `:318`: `KeyError: 'seen'`.
  - `test_arena_passes_seen_only_to_novelty_contestants` at `tests/engine/test_arena.py:824`: `assert False`.
Restored every hunk (verified no `ANTI-VACUITY` / `if False` remains); reran the same selection - 14 passed in 14.49s; full QA above then passed.

Open questions: none.

### Attempt 2 - reviewer: robust stale seen-file lock and old-bundle replay compatibility

Changed files:
- `src/arena/config.py` - `_seen_lock` now writes `{"pid", "created"}` into the lock file and
  `_break_stale_lock` breaks an orphaned lock (dead pid via safe Windows/POSIX liveness check, or
  older than the timeout, or an unreadable payload older than the 0.25 s grace), then retries;
  acquisition never silently writes unlocked - after the cap it raises `TimeoutError`. Shared
  `move_signatures(entries)` helper (single `move:` prefix implementation) exported and
  `ArenaConfig.disable_seen` for legacy replay.
- `src/arena/match.py` - removed the duplicate `move_signatures` body (uses config helper);
  `play_match` respects `disable_seen` (no `params["seen"]`, no tracking/merge);
  `replay_document` marks a failure file without `"seen"` as `disable_seen=True` so pre-T-0733
  bundles replay with the old greedy behaviour.
- `tests/engine/fuzz.py` - `run_game` has an unset seen sentinel: explicit `seen=None` means old
  behaviour (no greedy `params["seen"]`), while fresh runs / supplied seen auto-track as before;
  `_jobs` adds `seen=None` to replay-file jobs whose bundle lacks the key; uses shared
  `move_signatures`; documented and covered per-game novelty vs merged run under
  `--deterministic-seen` + `--stop-when-stale`.
- `tests/engine/test_fuzz_novelty.py` - 3 new tests: orphaned dead-pid lock broken quickly
  keeping both entries; old live-pid timestamp lock and unreadable orphan broken quickly;
  deterministic-seen duplicate discovery counts stale and stops at K; old bundle without `seen`
  captures `seen=None` and a real `run_game(seen=None)` sends no `params["seen"]` to greedy.
- `tests/engine/test_arena.py` - new test: old failure document without `"seen"` replays with
  `disable_seen=True` and no `params["seen"]` requests.
- Ticket `## Steps` step 1 updated to the shipped versioned-JSON seen-file format.

QA (run in this session, Attempt 2):
- `uv run pytest -q tests/engine/test_fuzz_novelty.py tests/engine/test_fuzz_seats.py tests/engine/test_arena.py` - 55 passed in 64.55s.
- `uv run pytest -q tests/engine/test_fuzz_games.py -k "replay or bundle"` - 1 passed in 29.56s.
- `uv run ruff check tests/engine/fuzz.py src/arena tests/engine/test_fuzz_novelty.py tests/engine/test_arena.py` - No issues found.
- `uv run mypy tests/engine/fuzz.py src/arena tests/engine/test_fuzz_novelty.py tests/engine/test_arena.py` - No issues found.
- `uv run pytest -q tests/test_tickets.py` - 6 passed in 0.44s.

### Anti-vacuity (Attempt 2)

- Temporarily disabled `_break_stale_lock` (early `return False`) and shortened the lock timeout
  only to keep the run short; ran `uv run pytest -q tests/engine/test_fuzz_novelty.py
  tests/engine/test_arena.py -k "orphaned or live_pid or old_bundle or old_failure" --tb=short`:
  0 passed, 4 failed - both lock tests failed with `TimeoutError` at `src/arena/config.py:199`;
  `test_old_bundle_without_seen_replays_with_seen_none` (first assertion) failed at
  `tests/engine/test_fuzz_novelty.py:381`; `test_arena_old_failure_without_seen_replays_without_seen`
  failed at `tests/engine/test_arena.py:908` (`assert False is True`).
- Separately changed `run_game`'s explicit `seen is None` branch to `auto_track_seen = True` and
  ran `test_old_bundle_without_seen_replays_with_seen_none`: failed at
  `tests/engine/test_fuzz_novelty.py:411` (`assert all("seen" not in request.params ...)` false).
- Restored every hunk (no `ANTI-VACUITY` / `if False` remains); reran the new-test selection -
  6 passed in 1.90s; full Attempt 2 QA above passed.
