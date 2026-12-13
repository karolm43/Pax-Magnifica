---
id: T-0455
title: Window sweep photographs a player board with a high command token count
status: done
owner: builder
scope: mixed
created: 2026-12-13
---

## Goal

The decision-window screenshot sweep includes one game state where the viewer's command pools hold many tokens
(e.g. 16 in the fleet pool, 8 in tactics, 6 in strategy) while a decision window is open, so the next sweep shows
whether the token piles stay inside their pools (the fix of T-0444) at 1280x800 and 1920x1080.

## Context

- T-0444 fixed the piles and left the visual check for the sweep, which has no such state
  (`docs/tickets/T-0444-command-token-piles-stay-inside-player-area.md`). Unit coverage exists:
  `frontend/src/domains/player/components/PlayerTab/board/commandSheetGeometry.test.ts:122-138`,
  `PlayerBoard.test.tsx:133-175`.
- Sweep input: `frontend/e2e/audit/windows.audit.ts:4-8` loads every save in
  `fuzz_reports/windows/{official,flows,pax}/index.json`.
- Flow saves: `tests/window_dump.py:41` (`CUSTODIAN_DUMP_WINDOWS`), `FlowWindows.snapshot` `:131-173` (writes
  `flows/<stem>__<tag>.db`), returns early when there is no decision window or the key was already saved by that
  Flow (`:138-140`); `merge()` `:254-284` keeps 2 saves per key (`WINDOW_COPIES`, `tests/engine/fuzz.py:467-468`).
  Harness hooks: `tests/factions/flow_harness.py:119-121,185-200,270`.
- Risk: a heavy-token save under an existing window key can be pruned by `merge()`. The state must survive the
  merge with its own key (e.g. a key suffix such as `|board=heavy-tokens`, kept by `merge`).
- Token counts come from God-Mode edits in the test (`flow.edit(...)`), which is allowed in tests, not in bots.

## Steps

1. `+tests/factions/test_flows_board_states.py` - one scenario: a normal game, the viewer's pools edited to high
   counts, then a decision window opened (any ordinary one, e.g. a strategy card secondary), snapshot taken.
   No `@covers` key needed (not a component).
2. `tests/window_dump.py` - let a snapshot carry an explicit key suffix so this save is never pruned by `merge`;
   default behaviour unchanged for every other caller.
3. Check that the sweep screenshot actually shows the viewer's player board; if the board is collapsed in sweep
   shots, open it for this key in `frontend/e2e/audit/windows.audit.ts` (key-scoped, no other shot changes).
4. Prove it with a narrowed run: rebuild the flows index, then `AUDIT_ONLY=heavy-tokens npm run e2e:windows`
   (filter documented at `windows.audit.ts:32`, `:872-877`); attach the shot path in `## Result`.

## Done when

- `fuzz_reports/windows/flows/index.json` contains the heavy-token key after a rebuild; the narrowed sweep shoots
  it with the player board and pools visible.
- Every other key and its save count are unchanged.

## QA

```bash
uv run pytest -q tests/factions/test_flows_board_states.py tests/factions/test_flow_coverage.py
uv run ruff check tests/factions/test_flows_board_states.py tests/window_dump.py
uv run mypy tests/factions/test_flows_board_states.py tests/window_dump.py
cd frontend
npx eslint e2e/audit/windows.audit.ts
```

## Out of scope

- Fixing anything the shot reveals (that is T-0459's finding list), the full sweep, other window keys.

## Result

Changed files (only the in-scope ones; `fuzz_reports/` is git-ignored and not committed):

- `tests/factions/test_flows_board_states.py` (new) - one scenario, no `@covers` key:
  Sol (the acting player, so the sweep's desk player) has pools God-Mode edited to
  tactical 8 / fleet 16 / strategic 6 / reinforcements 16 / trade goods 20, plays the
  Trade primary, and the ordinary `STRATEGY_SECONDARY` window opens. The test asserts the
  pools and the window, then snapshots explicitly under
  `pendingWindow=STRATEGY_SECONDARY|board=heavy-tokens`. With no dump env it uses a
  scratch sink in `tmp_path` and merges it, so the suffix behaviour is exercised on a
  plain run too; with `CUSTODIAN_DUMP_WINDOWS` set (a rebuild) it snapshots into the
  harness sink instead.
- `tests/window_dump.py` - `FlowWindows.snapshot(..., key_suffix="")`: a non-empty suffix
  appends one `field=value` segment to the fuzzer key (and to `segments`), so `merge()`
  keeps this save under its own key instead of pruning it against two ordinary saves of
  the same window. Default (empty) is byte-for-byte the old behaviour; `flow_harness.py`
  is untouched.
- `frontend/e2e/audit/windows.audit.ts` - key-scoped: only a key carrying
  `board=heavy-tokens` clicks the Player tab (role `tab`, name `Player`) and scrolls the
  `Command sheet` into view, because the map tab the sweep photographs never shows the
  player board. Decision overlays mount outside the tabs, so the window stays up. No
  other shot changes.

Index rebuild (filtered, so no other save was displaced): ran the new test once with
`CUSTODIAN_DUMP_WINDOWS` pointing at a scratch dir, copied only the heavy-tokens save +
its sidecar row into `fuzz_reports/windows/flows/`, then
`uv run python -m tests.window_dump fuzz_reports/windows`. Verified against a
before-snapshot of the index: **86 -> 87 keys, and the only count diff is the new key
(1 save)** - every other key and save count is unchanged:

- `pendingWindow=STRATEGY_SECONDARY|board=heavy-tokens` ->
  `pendingWindow-STRATEGY_SECONDARY-board-heavy-tokens-3543bc50__tests-factions-test_flows_board_states.py-test_heavy_token_b-bd45361f-local-1.db`

Narrowed sweep (`AUDIT_ONLY=heavy-tokens npm run e2e:windows` in `frontend/`, tail run):
**1 passed (45.2s)**, 2 shots (+ 2 sidecar JSONs), all checks green
(`window-present`, `expected-surface`, the window check itself) at both sweep sizes.
Shots (git-ignored):

- `fuzz_reports/windows/shots/flows/pendingWindow-STRATEGY_SECONDARY-board-heavy-tokens-3543bc50__tests-factions-test_flows_board_states.py-test_heavy_token_b-bd45361f-local-1__1920.png`
  - Player board open, strategy-secondary window centred, and the whole command sheet
    readable in its sectors: TACTIC 8 (`+1`), FLEET 16 (`+10`, "Largest 3/16"),
    STRATEGY 6, REINFORCEMENTS 16 (`+9`), TRADE GOODS 20 (`+12`) - every pile stays
    inside its sector (T-0444 holds visually).
- `fuzz_reports/windows/shots/flows/pendingWindow-STRATEGY_SECONDARY-board-heavy-tokens-3543bc50__tests-factions-test_flows_board_states.py-test_heavy_token_b-bd45361f-local-1__1366.png`
  - Same state scrolled so the sheet is in frame; FLEET 16 / STRATEGY 6 are fully
    visible beside the modal and the TACTIC sector is partly under it (the modal owns
    the centre at this size). Not a pile overflow - recorded here for T-0459 if wanted.

QA (the ticket's commands, this session):

- `uv run pytest -q tests/factions/test_flows_board_states.py tests/factions/test_flow_coverage.py` -> 5 passed.
- `uv run ruff check tests/factions/test_flows_board_states.py tests/window_dump.py` -> no issues.
- `uv run mypy tests/factions/test_flows_board_states.py tests/window_dump.py` -> no issues.
- `npx eslint e2e/audit/windows.audit.ts` (in `frontend/`) -> no issues.
- `AUDIT_ONLY=heavy-tokens npm run e2e:windows` -> 1 passed, 2 shots (above).
- Extra, not in the ticket QA: `uv run pytest -q tests/test_flow_window_dump.py` -> 9 passed
  (default suffix behaviour unchanged).

### Anti-vacuity

- Disabled the suffix in `tests/window_dump.py` only (`key = window.key`, suffix ignored),
  edited back in afterwards - no git commands used. The new test failed as it should:
  `tests/factions/test_flows_board_states.py:78: AssertionError` -
  `assert 'pendingWindow=STRATEGY_SECONDARY|board=heavy-tokens' in {'pendingWindow=STRATEGY_SECONDARY': ...}`
  (the suffixed key never appeared; only the ordinary key was recorded).
- Restored the suffix line and re-ran: 5 passed (board-states + flow-coverage above).

Skipped: the full sweep (out of scope; the `AUDIT_ONLY` run is the ticket's proof). The
`__1366` shot's modal-over-sheet overlap is noted above for T-0459, not fixed here
(out of scope). Nothing the shots revealed needs fixing in these files.

### Attempt 2

Answers the reviewer's CHANGES_REQUESTED (1 SHOULD_FIX, 2 NITs). Status stays `review`.

1. **SHOULD_FIX - this scenario dumps ONLY the suffixed key.**
   `tests/factions/test_flows_board_states.py` is restructured around
   `_run_heavy_token_scenario(registry, monkeypatch, *, automatic_root, sink_root)`:
   the harness env is pointed at a never-merged scratch `automatic_root` BEFORE the
   `Flow` is built (so the two automatic snapshots `Flow.__init__` takes write
   there), `flow._windows = None` then suppresses every later automatic dump, and
   the single real snapshot goes through a dedicated `FlowWindows(sink_root)` -
   the dump dir a full flows rebuild merges (`root_from_env()` when
   `CUSTODIAN_DUMP_WINDOWS` is set, else a scratch dir). So under a full rebuild
   (T-0459) this test can no longer displace cabal's/hacan's saves of
   `pendingWindow=STRATEGY_SECONDARY`, `phase=strategy`, the reaction-pause key or
   `setup=SECRETS`. New proving test
   `test_full_dump_run_writes_only_the_heavy_token_key`: after merging the dump
   root, its index holds exactly `{pendingWindow=STRATEGY_SECONDARY|board=heavy-tokens}`
   and exactly one `.db` on disk.
2. **NIT (a) - suffix parsing + unit tests.** `tests/window_dump.py`: new
   `_parse_key_suffix()` parses every `field=value` segment of a multi-segment
   suffix fully into the key and `segments`, and rejects malformed input with
   `ValueError` before anything is written (no `=`, empty field/value, second `=`,
   whitespace, empty segment, repeated field); a suffix field colliding with the
   window's own segment is rejected too. New tests in
   `tests/test_flow_window_dump.py`:
   `test_key_suffix_segments_all_land_in_key_and_segments` (two-segment suffix
   lands in key, `segments` and the merged index, next to the plain key) and
   `test_malformed_key_suffix_is_rejected_before_writing` (7 malformed shapes +
   the collision case raise, entries unchanged). Default empty suffix unchanged
   (the 9 pre-existing tests still pass).
3. **NIT (b) - non-vacuous wait.** `frontend/e2e/audit/windows.audit.ts`
   `openPlayerBoard` no longer waits for a `Command sheet` element to merely exist
   (tabs are keepMounted, so it can exist hidden). It now waits until the Player
   tab is the `aria-selected=true` tab AND the sheet has a real laid-out box with
   shown display/visibility, before the scroll-into-view and the shot.

Files changed in Attempt 2: `tests/factions/test_flows_board_states.py`,
`tests/window_dump.py`, `tests/test_flow_window_dump.py`,
`frontend/e2e/audit/windows.audit.ts`, this ticket. (`flow_harness.py` and
everything under `src/` / `frontend/src/` untouched; the already-indexed
heavy-token save in `fuzz_reports/windows/flows/index.json` is unchanged - same
state, re-shot below.)

QA (this session):

- `uv run pytest -q tests/factions/test_flows_board_states.py tests/factions/test_flow_coverage.py tests/test_flow_window_dump.py` -> 17 passed.
- `uv run ruff check tests/factions/test_flows_board_states.py tests/window_dump.py tests/test_flow_window_dump.py` -> no issues.
- `uv run mypy tests/factions/test_flows_board_states.py tests/window_dump.py tests/test_flow_window_dump.py` -> no issues.
- `npx eslint e2e/audit/windows.audit.ts` (in `frontend/`) -> clean; `npx tsc --noEmit -p tsconfig.node.json` -> 0 errors.
- `AUDIT_ONLY=heavy-tokens npm run e2e:windows` (in `frontend/`, re-run once) -> 1 passed (49.8s), 2 shots; all checks green at both sizes. The 1920 shot again shows the
  whole command sheet inside its sectors (TACTIC 8, FLEET 16, STRATEGY 6,
  REINFORCEMENTS 16, TRADE GOODS 20) beside the secondary window; paths as in
  Attempt 1 (`fuzz_reports/windows/shots/flows/...heavy-tokens...__1920.png` /
  `__1366.png`, git-ignored).

#### Anti-vacuity (Attempt 2)

Each revert was made by editing only my own file (no git commands), run, then restored:

- SHOULD_FIX revert: pointed the harness env at `sink_root` instead of the scratch
  `automatic_root` in `_run_heavy_token_scenario`. `test_full_dump_run_writes_only_the_heavy_token_key`
  failed at its merge assertion with the ordinary keys leaking in:
  `AssertionError: ['pendingWindow=STRATEGY_SECONDARY|board=heavy-tokens', 'phase=strategy', 'setup=SECRETS']` (`test_flows_board_states.py:143`).
- Suffix revert: replaced `suffix_parts = _parse_key_suffix(key_suffix)` with
  `suffix_parts = []` in `tests/window_dump.py`. All 4 new/affected tests failed:
  both board-states tests (suffixed key never recorded), the multi-segment unit
  test, and the malformed test (`tests/test_flow_window_dump.py:234: Failed: DID NOT RAISE ValueError`).
- Restored both edits -> the full QA command above is green (17 passed), and the
  narrowed sweep re-run passes with the board visible.
