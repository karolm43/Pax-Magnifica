---
id: T-0252
title: Night audit - official fuzz run that also saves one game per decision window
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

The user does not want to play hundreds of games to find broken windows. One long night of random bot games on
the official content set must (a) report every crash, stall, invariant break and illegal-move leak, and (b) leave
behind one saved game for every kind of decision window a player can face, so that T-0256 can open each window
in the real UI and photograph it. This ticket only finds and records; it fixes nothing in `src/`.

## Context

- Fuzzer: `tests/engine/fuzz.py` (CLI at `main`, `fuzz.py:1329`), driver `tests/engine/driver.py` (real API through
  `BotTable`), invariants `fuzz.py:502-767`, stalls `fuzz.py:1082`, illegal mutants `fuzz.py:821-872`,
  coverage gate `--coverage-gate`, unused components `--components`. Reports go to `fuzz_reports/` (git-ignored).
- Save format the app loads: `POST /saves/load` (`src/api/routers/network.py:458`); find the writer it reads
  (`state_service` / saves module) and reuse it, do not invent a second format.
- Decision-window key: the discriminator the frontend dispatches on when it shows a decision to a player
  (read `frontend/src/**/DecisionColumn.tsx` and `frontend/src/domains/offers/`), plus the open `WindowType`
  (`src/core/game_state.py:59-81`) and an active reaction pause kind (`src/core/reaction_pause.py:46-57`).
  Name the key in the web-data terms, because T-0256 reads the snapshot through the UI.
- Machine: 12 logical CPUs. A parallel session may have uncommitted trailer files (`frontend/trailer/**`,
  `docs/trailer/**`, `T-0250`, `T-0251`): never touch or stage them.

## Steps

1. `tests/engine/fuzz.py` - add `--dump-windows DIR`: the first time a decision-window key appears in a game, save
   the full game in the format `/saves/load` accepts as `DIR/<content>/<key>__seed<N>.json`; keep at most 2 per key
   across the whole run (first two seeds). Also write `DIR/<content>/index.json`: key -> files, seat that must
   decide, step number, round, phase. Works with `--jobs` (each worker writes, the parent merges the index).
2. `tests/engine/fuzz.py` - add `--deal-rotation`: a random game draws only a few of the action cards and relics,
   so most of them would never be tried. With this flag, at game start each seat additionally gets a slice of the
   content set's action-card deck and one relic, rotating with the seed, so that over the run every action card
   and every relic sits in some hand at least once. Use the normal draw/gain functions of `core/` (or the existing
   test setup helpers that `tests/engine/test_parity_components.py` uses), never edit state by hand; the deck stays
   consistent so the card-conservation invariant still holds. Test-side only, never in bot logic.
3. `tests/engine/test_fuzz_games.py` - two small tests: (a) a 1-game, 1-round run with `--dump-windows tmp_path`
   writes at least one snapshot that `/saves/load` (or the load function behind it) accepts and an index naming
   it; (b) with `--deal-rotation`, the seeds `1..K` (K = deck size / cards per slice, rounded up) together hand
   out every action card of the content set, and the invariants stay green on seed 1.
4. Time 5 official games with the flags of step 5 and size the run to about 60 minutes of wall time.
5. Run: `uv run python -m tests.engine.fuzz --content official --scenario all --faction all --deal-rotation
   --games <sized> --until-vp 10 --rounds 9 --jobs 10 --web-data-every 5 --illegal 0.1 --components
   --coverage-gate --dump-windows fuzz_reports/windows --out fuzz_reports/official --record`.
6. `+docs/audit/2026-12-09/FUZZ_OFFICIAL.md` - the findings: one row per distinct failure (signature, first seed,
   replay command, the failing invariant or exception with `file:line`, how many games hit it), stalls with the
   pending decision at the stall, illegal-move leaks, components never used, window keys found (count) and the
   keys the frontend knows but no game reached.

## Done when

- `fuzz_reports/windows/official/index.json` exists and lists every key reached, each with a loadable save.
- `docs/audit/2026-12-09/FUZZ_OFFICIAL.md` exists, every failure in it has a working `--replay` command, and the
  new seeds are in the corpus (`--record`).
- No change in `src/`. A failure is reported, never fixed here; the orchestrator writes the fix tickets.

## QA

```bash
uv run pytest -q tests/engine/test_fuzz_games.py
uv run ruff check tests/engine/fuzz.py tests/engine/test_fuzz_games.py
uv run mypy tests/engine/fuzz.py tests/engine/test_fuzz_games.py
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Any change in `src/`, `frontend/`, rules docs, `docs/rules_tirules/`.
- The PAX run (T-0253), screenshots (T-0256).
- Trailer files of the parallel session.

## Result

### Changed files

- `tests/engine/fuzz.py` - `--dump-windows DIR` (`WindowDump`, `decision_window`,
  `write_window_save`, `write_window_index`) and `--deal-rotation` (`rotate_deals`,
  `DEAL_SLICE`); `GameResult.windows/dealt_cards/dealt_relics`; `_Probe` dumps the first
  appearance of a key (and the setup window at step 0); `main` merges the worker indexes and
  keeps the first two seeds per key; `deal_rotation` is stored in a failure bundle's params, so
  `--replay-file` repeats the same hands.
- `tests/engine/test_fuzz_games.py` - two tests (loadable snapshot + index; deal rotation covers
  every action card and relic, invariants green on seed 1).
- `+docs/audit/2026-12-09/FUZZ_OFFICIAL.md` - the findings (6 failures, window coverage,
  components, illegal probes, sizing).
- `tests/engine/fuzz_seeds.json` - `--record` added the 6 failure seeds (the writer reformats the
  whole file with `indent=1`; content of the old entries unchanged).
- Artefacts (git-ignored): `fuzz_reports/official/**` (run log, 6 bundles,
  `components_never.txt`), `fuzz_reports/windows/official/**` (92 keys, 180 `.db` games,
  `index.json`), `fuzz_reports/replay/**` (the verified replays).

### Decisions and deviations

- Snapshot files are `<slug>-<key-digest>__seed<N>.db`, not `.json` as the ticket wrote: the
  format `POST /saves/load` reads is an `EventStore` SQLite file and `SaveManager.path` accepts
  only `*.db`. `index.json` maps every key to its files, so consumers never build a file name.
- The key is the PRIMARY web-data surface plus the open `WindowType` and the reaction-pause kind,
  not the union of every surface: the union gave a new key for the same window on a different
  background (e.g. an offer while production was open). The surface list is `WINDOW_SURFACES`.
- A snapshot is one state snapshot + map/seat meta, not the whole Undo history (the history is
  not needed to show a window and would make 180 saves hundreds of MB).
- Sizing: the 5-game sample (281 s/game, sequential) predicted ~50 min for 110 games; the first
  parallel run of 110 games took 84 min, so the final run is 80 games / 49.4 min. That first run
  was discarded: the relic rotation was edited mid-run, so some of its seeds no longer replayed.
  The final 80-game run's six failures all replay with the same step count (`### QA` below).
- Coverage gate still red: `agenda_rider`, `law_token_spend` are not in `FUZZ_NOT_YET_COVERED`
  (see the report; left as a finding, the gate is part of the result).

### QA

```
uv run pytest -q tests/engine/test_fuzz_games.py          # 16 passed in 296.3 s
uv run ruff check tests/engine/fuzz.py tests/engine/test_fuzz_games.py   # clean
uv run mypy tests/engine/fuzz.py tests/engine/test_fuzz_games.py         # clean
uv run pytest -q tests/test_tickets.py                    # 6 passed in 0.33 s
```

Replay check of the final run (all six, `--replay-file` with `--out fuzz_reports/replay`):
seeds 11, 80, 35, 63, 58, 79 all failed again with the same step counts (612, 46, 607, 7, 947,
47). The snapshot path was checked against the real route: `POST /saves/load` 200, players,
42-45 map tiles and `/api/public/game/fuzz/web-data` for the deciding seat.

### Anti-vacuity

- `test_dump_windows_writes_a_loadable_snapshot`: with `WindowDump.maybe` disabled (early
  `return`) the test failed at `assert index["keys"], "no decision window was reached (setup
  must be one)"` (`AssertionError: no decision window was reached ... assert {}`); restored, the
  two new tests passed (2 passed in 58.66 s).
- `test_deal_rotation_hands_out_every_action_card`: with `rotate_deals` returning `({}, {})` the
  test failed at `assert dealt == all_cards` (`AssertionError: ['abs', 'arch_expedition',
  'assassin', 'blackmarketdealing', ...]` - all 140 cards missing); restored, green.

### Open questions

1. Finding 1 (granted Sustain Damage deadlocks the assignment window): fix the planner
   (`src/engine/legal_tactical.py:179` add `or unit.granted > 0`) or stop counting granted
   sustain in `absorbable_hits` (`src/core/battle_units.py:632`,
   `src/core/space_cannon.py:1064`)? The orchestrator decides; nothing changed in `src/`.
2. Finding 2 (Iconoclast deployment places a 5th mech): cap the deployment by the plastic
   supply, or create the offer only while a mech is left?
3. Coverage gate: list `agenda_rider` and `law_token_spend` in `FUZZ_NOT_YET_COVERED` with a
   reason, or build a scenario that reaches them?

### Attempt 2 — review defects

The attempt-1 numbers below are superseded by this run; the report is regenerated from it.

#### Changed files

- `tests/engine/fuzz.py`
  - `--deal-rotation`: relics are gained one at a time with `core.relics.draw_relic` and each
    gain's offers/windows are resolved through the driver (`rotate_deals`,
    `_resolve_dealt_windows`) before the next gain; the rotation no longer injects batched gains
    (`_pending_decision`, `_ROTATION_*`). The `--components` baseline (`used_before`) is taken
    after the rotation.
  - `_rotate_relic_deck` rotates `decks.relic_copy_queue` together with the deck (PAX Shard
    numbering, `relics.py:211-219`).
  - `_offer_kinds` lets an `offer_view` exception fail the game (the API would 500) instead of
    swallowing it.
  - `WINDOW_SURFACES`/`_primary_surface`: `strategyPick` -> `phase` (web-data
    `gameState.phase`); order now matches `core.actor.describe_wait_reasons` (production grant
    before the window/offers/combat chain, exploration before invasion).
  - `WindowDump.maybe`: atomic slot claim (`_claim_slot`), temp file + `os.replace`, file name
    `<stem>__<content>-<scenario>-seed<N>.db`; every entry carries its `content`.
  - `write_window_index`/`_write_one_index`/`save_opens`: merge per content folder actually
    written, keep only saves `EventStore.current()` reads, delete broken/extra files and claims.
  - `--dump-windows` refuses a non-empty `DIR/<content>` unless `--clear-windows` (new flag);
    `main` reports only the indexes this merge wrote.
- `tests/engine/test_fuzz_games.py` - 9 tests (was 2):
  web-data field tie-in, actor urgency order, real-window load test, deal rotation resolves each
  gain, relic copy numbers, claim cap, content grouping + broken-save drop, stale folder
  guard/clear, plus the existing deal-coverage test.
- `docs/audit/2026-12-09/FUZZ_OFFICIAL.md` - regenerated from the new run (8 failures).
- `tests/engine/fuzz_seeds.json` - `--record` added the 8 new seeds (the writer reformats the
  file; attempt 1's seeds stay).
- Artefacts (git-ignored): `fuzz_reports/official/**` (log, 8 bundles), `fuzz_reports/windows/official/**`
  (96 keys, 187 `.db`), `fuzz_reports/replay2/**` (verified replays).

#### Compatibility with T-0258

`tests/window_dump.py` imports `decision_window`, `window_stem`, `write_window_save`,
`write_window_index`, `GameResult`, `WINDOW_SURFACES` by name; all names and signatures are
unchanged, and its rows still group by `entry["content"]` (`"flows"` + `game_content`).
`uv run pytest -q tests/test_flow_window_dump.py` -> **2 passed in 3.48 s**.

#### QA

```
uv run pytest -q tests/engine/test_fuzz_games.py          # 23 passed in 682.9 s (final code)
uv run ruff check tests/engine/fuzz.py tests/engine/test_fuzz_games.py   # clean
uv run mypy tests/engine/fuzz.py tests/engine/test_fuzz_games.py         # clean
uv run pytest -q tests/test_tickets.py                    # 6 passed (after this edit)
uv run pytest -q tests/test_flow_window_dump.py           # 2 passed (T-0258 compatibility)
```

Run: 80 games, 106 935 steps, **8 failed, 63.1 min**. All 8 replay with `--replay-file` and the
same step counts (5: 1133, 8: 681, 12: 1367, 13: 16, 15: 290, 40: 32, 53: 627, 65: 1315).

#### New findings (full text in the report)

1. Hit-assignment deadlock with a **granted** Sustain Damage (one ship, `granted=1`,
   `required_hits=2`, planner ignores `unit.granted`) - 6 games: seeds 5, 8, 12, 40, 53 (combat)
   and 13 (Space Cannon). Same root cause as attempt 1; still real.
2. `active player 'p3' is not a player` after an elimination (seed 15): `elimination.eliminate`
   (`src/core/elimination.py:245-284`) leaves `active_player_id` (and the running combat/window)
   on the removed player; invariant `tests/engine/fuzz.py:1080`.
3. Mandatory Rearmament Agreement offer deadlocks on Naaz-Rokha (seed 65): the Eidolon Maximum
   forbids placing their mechs (`naaz.py:688-691`, `unit_ops.py:86-87`) while the agenda's offer
   is mandatory (`agendas_directives.py:963-979`, decline refused at `triggers.py:886`).
4. Coverage gate still red: `law_token_spend` only (`agenda_rider` was reached this run).

Attempt 1's "p5 has 5 mech in play" failure was a **harness artefact** (batched relic gains) and
is gone; the residual engine question (mandatory offers are neither re-conditioned by
`accept_offer` nor dropped by `_drop_stale_offers`, `triggers.py:787`/`:819-829`, and
`naalu.py:457-465` does not check the supply) is in the report as an open question.

#### Anti-vacuity

- `test_deal_rotation_resolves_each_gain` with `_resolve_dealt_windows` disabled (early return):
  `AssertionError: p5 has 5 mech in play, limit 4` - the exact attempt-1 failure; restored, green.
- `test_relic_rotation_keeps_copy_numbers_with_their_slots` with a plain deck rotation (queue
  untouched): `assert after == moved` fails at index 12, `('shard', 1) != ('shard', 3)`; restored,
  green.
- `test_window_surfaces_are_web_data_fields` with `strategyPick` back in `WINDOW_SURFACES`:
  `AssertionError: ['strategyPick']` (not a emitted web-data field); restored, green.
- `test_window_key_follows_the_actor_urgency_order` with the old order (combat before production
  grant): key `activeCombat=space.ROLL`, `'productionGrant' not in {'activeCombat': ...}`;
  restored, green.

#### New open questions

- Finding 2: should `elimination.eliminate` clear/replace the active player and close the
  combat/window the removed player owned?
- Finding 3: gate the mandatory Rearmament offer on "can place" (check the forbid point in the
  condition) or make it optional when the mech cannot be placed?
- Iconoclast residual: are two mandatory offers of the same WHEN window reachable in a real game?
  If yes, `triggers.py:787`/`:819-829` + `naalu.py:457-465` need the supply/condition re-check.
