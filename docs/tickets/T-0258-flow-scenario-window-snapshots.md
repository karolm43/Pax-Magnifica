---
id: T-0258
title: Night audit - save one game per decision window from every flow scenario
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

Random games (T-0252, T-0253) never reach some windows: rare relics, faction abilities that need a precise board,
PAX-only decisions. But every interactive component already has an API scenario that puts the game exactly in
that moment (`tests/factions/test_flows_*.py`, guarded by `test_flow_coverage.py`). This ticket makes those
scenarios leave a saved game behind at each decision window they pass through, so the screenshot sweep (T-0256)
can open every window the game has, not only the ones luck reached.

## Context

- All flow scenarios go through one harness: `tests/factions/flow_harness.py` (`Flow`, `covers`). Find the single
  point where a step's response / new state is available.
- Window key and save format: exactly the ones T-0252 defines for `--dump-windows` in `tests/engine/fuzz.py`
  (web-data decision discriminator + open `WindowType` + reaction pause kind; a save `/saves/load` accepts).
  Import that function from the fuzzer or move it to a shared test helper; never write a second key or format.
  If T-0252 is not `review` or `done`, stop.
- Other crafted-state suites that reach rare windows: `tests/engine/test_parity_components.py`,
  `tests/engine/test_parity_social.py`. Include them if they use the same harness or a client you can wrap the
  same way; otherwise list them in `## Result` as not covered.
- Never touch or stage trailer files of the parallel session (`frontend/trailer/**`, `docs/trailer/**`).

## Steps

1. `tests/factions/flow_harness.py` - when the environment variable `CUSTODIAN_DUMP_WINDOWS=<dir>` is set, after
   every step save the game the first time a window key appears (at most 2 per key) to
   `<dir>/flows/<key>__<test-node-id-slug>.json`, recording the deciding seat and the content set. Off by default:
   no change in speed or behaviour when the variable is unset.
2. The same for the suites of Context that fit; `-n auto` workers must not overwrite each other's files (write
   per worker, then a merge step builds `<dir>/flows/index.json` in the T-0252 index format).
3. `+tests/test_flow_window_dump.py` - one flow scenario run with the variable set writes a loadable save and an
   index entry; with the variable unset nothing is written.
4. Run: `CUSTODIAN_DUMP_WINDOWS=fuzz_reports/windows uv run pytest -q -n auto tests/factions` (plus the suites of
   step 2), then the merge.
5. `+docs/audit/2026-12-09/FLOW_WINDOWS.md` - keys found, how many came only from flows (not in the fuzz indexes),
   and the scenarios that failed during the run (a failure is a finding, not a reason to edit the scenario).

## Done when

- `fuzz_reports/windows/flows/index.json` exists with loadable saves.
- The flow suite with the variable unset is exactly as green as before.
- No change in `src/`.

## QA

```bash
uv run pytest -q tests/test_flow_window_dump.py tests/factions/test_flow_coverage.py
uv run pytest -q -n auto tests/factions
uv run ruff check tests/factions/flow_harness.py tests/test_flow_window_dump.py
uv run mypy tests/factions/flow_harness.py tests/test_flow_window_dump.py
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Editing any scenario's assertions, any `src/` change, the screenshot sweep itself (T-0256).
- Trailer files of the parallel session.

## Result

Status: `review`. Nothing in `src/`, `frontend/`, `saves/` or a scenario changed; `tests/engine/fuzz.py`
was **not** touched (its key/save/index functions imported by name).

### Changed files

- `+tests/window_dump.py` — `FlowWindows` (the sink the harness calls: first save per key, index
  entry, per-sink sidecar + errors) and `merge()` / `python -m tests.window_dump [DIR]` (builds
  `<dir>/flows/index.json`, reports problems to `<dir>/flows/dump_errors.json`). Imports
  `decision_window`, `window_stem`, `write_window_save`, `write_window_index` and `GameResult` from
  `tests/engine/fuzz.py` — no second key, save or index format. A save is
  `<window-stem>__<slug>-<digest>-<worker>-<n>.db`: `.db` is the only format `POST /saves/load`
  reads (T-0252), the digest comes from the FULL node id, `<worker>` is `PYTEST_XDIST_WORKER` and
  `<n>` a per-process sink serial (one test can build several `Flow`s); save and sidecar are written
  to `.tmp` and renamed into place. Entries carry `"content": "flows"` (the folder the fuzzer's
  index groups by) plus `"game_content"`; `merge()` drops any row that is not `flows`, so a flow row
  can never rewrite `official/` or `pax/`.
- `tests/factions/flow_harness.py` — `Flow._snapshot()`, called after every `post()`/`edit()`, before
  each fixed window is released, and twice in `__init__` (setup window right after `/game/new`,
  post-setup). Early return when `CUSTODIAN_DUMP_WINDOWS` is unset: no state read, no behaviour or
  speed change.
- `+tests/test_flow_window_dump.py` — set: a save per key with seat/segments/scenario/game content,
  every saved key reopened through `POST /saves/load` and reproducing its key; two `Flow`s in one
  test keep their own saves; unset: byte-identical directory snapshot.
- `+docs/audit/2026-12-09/FLOW_WINDOWS.md` — run, method, verification, the 57 keys, the
  flows-only note, the windows the flows do not reach.

### Run

```
CUSTODIAN_DUMP_WINDOWS=fuzz_reports/windows uv run pytest -q -n 4 tests/factions
uv run python -m tests.window_dump fuzz_reports/windows
```

1913 passed (192 s). 1744 saves + 416 sidecars written, merged to **57 keys / 100 saves** in
`fuzz_reports/windows/flows/index.json`. Sweep: all 100 saves opened through `POST /saves/load`,
each reproduces its key/seat/round/phase — 0 failures, 0 saves missing from the index. No scenario
failed with dumping on.

### QA

- `uv run pytest -q tests/test_flow_window_dump.py tests/factions/test_flow_coverage.py` → 6 passed.
- `uv run pytest -q -n auto tests/factions` (variable unset) → 1913 passed in 79.1 s (same count as
  the pre-change baseline, 1913 passed / 52.6 s on an idle machine).
- `uv run ruff check tests/factions/flow_harness.py tests/test_flow_window_dump.py tests/window_dump.py`
  → no issues.
- `uv run mypy tests/factions/flow_harness.py tests/test_flow_window_dump.py tests/window_dump.py`
  → no issues.
- `uv run pytest -q tests/test_tickets.py` → 6 passed.
- Not run: `tests/engine/` (untouched; `fuzz.py` unchanged by me). No skipped QA item.

### Anti-vacuity

1. **Dump hook disabled** (`return` added at the top of `Flow._snapshot`): `test_variable_set_writes_a_loadable_save_per_window`
   failed at `assert keys, "the scenario reached no decision window"` (`tests/test_flow_window_dump.py:45`,
   `assert {}`) and `test_variable_unset_writes_nothing` at `assert before, "the variable was set and
   nothing was saved"`. Restored → 3 passed.
2. **Unset ignored** (`root_from_env` returning a cached directory): `assert root_from_env() is None`
   (`:111`) failed; with that line temporarily removed, `assert after == before` (`:120`) failed with
   extra `flows/*.db` and a rewritten sidecar. Restored → green.
3. **Sink tag = node id only** (the collision the serial fixes): `test_two_flows_under_one_test_keep_their_own_saves`
   failed at `assert on_disk == in_index` (`:96`) listing three orphan saves
   (`activeInvasion-GROUND_COMBAT…`, `activeInvasion-COMMIT…`, `pendingWindow-REACTION…`). Restored → green.

### Found while running (fixed in my own code, not in a scenario)

- The fuzzer's `write_window_index` groups rows by `entry["content"]`; my first version put the
  game's content set there and the merge would have overwritten `fuzz_reports/windows/official/index.json`.
  Caught by the unit test before any real merge; flow rows now name the `flows` folder and `merge()`
  filters.
- The first dump run (before the sink serial) left 12 saves without an index entry — all from tests
  that build several `Flow`s under one node id. Fixed and covered by the third test above.

### Not covered (as the ticket allows)

- `tests/engine/test_parity_components.py` / `test_parity_social.py`: they drive `BotTable` directly
  and share neither the flow harness nor a client that can be wrapped without editing
  `tests/engine/driver.py`.
- The flows do not reach `thundersEdge`, `setup=CUSTODIANS|OBJECTIVES`, `agendaPhase=COMPLETE`,
  `pendingWindow=CAPACITY` or the `deal`/`pools`/`hyperlane` offer classes (recorded in the audit doc).

### Open questions

- `fuzz_reports/windows/official/index.json` was absent at the end of the run (T-0252's re-run is
  rebuilding that folder), so "keys only from the flows" is qualitative here (`transactionTables` is
  the one surface the first official run listed as not reached; the flows have it). The exact diff
  belongs to T-0259.

### Attempt 2 (review fix round)

Scope unchanged; `tests/engine/fuzz.py` still untouched (T-0252 was re-running).

What changed:

1. **Cross-worker names.** The tag is now `<slug>-<digest(full node id)>-<PYTEST_XDIST_WORKER>-<n>`.
   The 60-character slug alone collides (32 groups of tests share a cut prefix) and every worker
   starts its serial at 1, so two workers could write the same file; the digest and the worker id
   keep them apart. Covered by `test_node_ids_sharing_a_prefix_get_distinct_files`, which builds two
   sinks as two fresh workers (serial counter reset) and then two real `Flow`s whose node ids share
   the prefix.
2. **Full node id as `scenario`.** The index now stores the real pytest node id, not the slug
   (`test_variable_set_…` asserts it). Consequence for the report: **55** distinct scenarios (not 53
   — the slug had merged two pairs) and **21** PAX scenarios (not 19).
3. **Content guard tested.** `test_merge_leaves_another_content_index_alone` feeds the merge a
   sidecar row *and* an existing index row with `content: official` and asserts
   `official/index.json` is neither rewritten nor pruned and the stray row never reaches
   `flows/index.json`.
4. **Atomic writes, tolerant merge.** Save and sidecar go through `.tmp` + `os.replace` (retried:
   the first attempt-2 run had 5 red tests from a Windows sharing violation, `WinError 5`, which
   would otherwise land on a scanner timing); the merge turns a truncated sidecar into a recorded
   error instead of an exception (`test_merge_reports_a_truncated_sidecar`).
5. **Snapshot failures never redden a scenario.** `Flow._snapshot` catches, appends to the sink and
   the merge writes `flows/dump_errors.json`; `record_error` itself cannot raise. Dumping is enabled
   only for a non-empty value that is not `0` (tested for unset, blank and `0`).
6. **Docs corrected**: 15 of the 16 `WINDOW_SURFACES` (not "16 of 16 except"), exact import list,
   the real cost (a ~49 KB SQLite write per save plus one `/state` read per step), and a "before
   opening a flow save" section for T-0256: re-key with the save's own `game_content` registry (a
   PAX `pendingOffers=research` save raises `ValueError` in `agendas_pax_5._wh_research_inputs` under
   the official one — reproduced) and the fixed-length windows carry the harness clock
   (`opened_at = 1_000_000`), so a wall-clock countdown shows them expired.
7. **Entry parity.** `test_flow_row_has_the_fuzzer_entry_fields` builds a real `WindowDump` entry and
   asserts `fuzz_fields ⊆ flow_fields` with exactly `{game_content}` extra, so a new fuzzer field
   breaks the test instead of drifting.
8. **Step numbering.** The setup and post-setup snapshots count as steps 1 and 2 (`0` no longer
   appears), and `set_deck` snapshots too (`test_init_snapshots_count_their_setup_steps`).
9. **Both flows in one test contribute** — `test_two_flows_…` now asserts each sink has entries and
   that every key either reached is in the index.
10. **Commit order.** T-0258 imports the T-0252 window functions at runtime: it must be committed
    **together with or after T-0252**, never before it.

Run (rebased on the fixed fuzz.py):

```
CUSTODIAN_DUMP_WINDOWS=fuzz_reports/windows uv run pytest -q -n 4 tests/factions
uv run python -m tests.window_dump fuzz_reports/windows
```

1913 passed in 175 s. 1744 saves + 416 sidecars merged to **57 keys / 100 saves**; sweep of all 100:
0 failures, 0 orphans, `dump_errors.json` absent. Index steps run 1..20; 15 of 16 surfaces
(`transactionTables` present, `thundersEdge` absent).

QA (all re-run after the changes):

- `uv run pytest -q tests/test_flow_window_dump.py tests/factions/test_flow_coverage.py` → 12 passed.
- `uv run pytest -q -n auto tests/factions` (variable unset) → 1913 passed in 81.2 s.
- `uv run ruff check tests/factions/flow_harness.py tests/test_flow_window_dump.py tests/window_dump.py`
  → no issues.
- `uv run mypy` on the same three files → no issues.
- `uv run pytest -q tests/test_tickets.py` → 6 passed.
- Nothing skipped; `tests/engine/` untouched.

Anti-vacuity (each: change reverted, test fails, change restored, green):

| Reverted | Failing assertion |
|---|---|
| digest dropped from the tag | `test_node_ids_sharing_a_prefix_get_distinct_files`: `assert first.tag != second.tag` — "two workers' first sink got the same file name" |
| `scenario` = slug | `test_variable_set_…`: `assert {v["scenario"] for v in variants} == {node}` |
| content filter removed | `test_merge_leaves_another_content_index_alone`: `assert (official/"index.json").read_text() == original` (rewritten with `"keys": {}`) |
| sidecar `except` narrowed to `OSError` | `test_merge_reports_a_truncated_sidecar`: `json.decoder.JSONDecodeError` out of `merge` |
| snapshot error re-raised | `test_a_snapshot_failure_is_recorded_not_raised`: `RuntimeError: snapshot exploded` inside `Flow(...)` |
| setup step bumps removed | `test_init_snapshots_count_their_setup_steps`: `assert len(steps) >= 2` with `{0}` |
| `game_content` dropped from the row | `test_flow_row_has_the_fuzzer_entry_fields`: `assert set(entry) - fuzz_fields == {"game_content"}` got `set()` |
| `"0"` accepted as a directory | `test_variable_unset_writes_nothing`: `assert root_from_env() is None` got `…/Pax Magnifica/0` |

The three attempt-1 anti-vacuity runs (dump hook disabled, cached root, node-only tag) still hold:
the first two are unaffected by this round, and the third is superseded by the digest case above.


