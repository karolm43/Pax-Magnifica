---
id: T-0500
title: Window sweep keeps loaded reaction windows open until the screenshot
status: done
owner: builder
scope: mixed
created: 2026-12-13
---

## Goal

In the decision-window screenshot sweep, a save that was dumped with an open reaction pause or held play still shows
that banner when photographed. Today ~25 flows keys show no banner because the window has already expired and been
released by the time of the shot (sweep artifact in `docs/audit/2026-12-13/WINDOWS_VERIFY.md`). Normal games and
normal save loading are unchanged.

## Context

- Artifact: `WINDOWS_VERIFY.md` "Sweep artifact" (Ember E21, E32, E34, E35, E39-E45).
- Dump clock: `tests/factions/flow_harness.py:130,143-144` (`self.clock = [1_000_000.0]`, `now=` injected); fuzz
  `tests/engine/driver.py:145-147`. Dump: `tests/window_dump.py:165,205-208` `write_window_save`.
- Sweep load: `frontend/e2e/audit/windows.audit.ts:1094-1109` `openTable()` -> `POST /bot/saves/load` ->
  `src/api/routers/network.py:911-922` -> `src/api/context.py:227-258` (`load_state_file`, `swap_store` at `:251`,
  no restamp).
- Sweep server: `scripts/e2e_server.py:61-88` `seed_saves`, `:138-144` `create_app(...)` without `now=`
  (real clock => every dumped `opened_at` is long expired); wired by
  `frontend/e2e/audit/playwright.audit.config.ts:49` (`--seed-saves`, the only consumer).
- Fields: `src/core/game_state.py:1530` `HeldPlay.opened_at`, `:1581` `ReactionPause.opened_at`; `auto_pass_at` /
  `closes_after` are offsets from open (`src/core/reaction_window.py:310-331`); precedent for re-opening:
  `src/core/card_hold.py:235-246`. Expiry: `reaction_window.py:108-114`.
- Client release: `BottomHandDock/reactionWindowParts.tsx:24-26` (bluff probe every second),
  `useWindowCountdown.ts:55-60`.
- No time.time() in `core/` (AGENTS.md); the clock is injected via `create_app(now=...)`.

## Steps

1. `scripts/e2e_server.py` - when started with `--seed-saves`, pass a frozen clock to `create_app` (`now` returns
   one constant), so a loaded window never expires during the sweep.
2. `src/api/context.py` - an opt-in `AppContext` flag (default off, set only by `e2e_server.py` with
   `--seed-saves`) that, after `swap_store` in `load_state_file`, re-stamps `reaction_pause.opened_at` and
   `held_play.opened_at` to `now()` (state write without a history step). Production loads unchanged.
3. `+tests/test_e2e_sweep_clock.py` - with the flag on, loading a save whose pause has `opened_at=1_000_000.0`
   yields a pause that is not expired and has `opened_at == now()`; with the flag off nothing changes.
4. Narrowed sweep run over the flows `reactionPause` / `heldPlay` keys only (filter supported by
   `windows.audit.ts`); report how many of the ~25 keys now show the banner. CPU alone.

## Done when

- The step-3 test green; the narrowed run shows the banner for the listed keys (numbers in `## Result`).
- `### Anti-vacuity`: the step-3 test fails with step 2 reverted.

## QA

```bash
uv run pytest -q tests/test_e2e_sweep_clock.py tests/test_flow_window_dump.py tests/test_save_story.py
uv run ruff check scripts/e2e_server.py src/api/context.py tests/test_e2e_sweep_clock.py
uv run mypy scripts/e2e_server.py src/api/context.py tests/test_e2e_sweep_clock.py
```

## Out of scope

- The window UI, quick-window logic, the dump format; the full sweep re-run (next verification block).

## Result

Changed files (only the ticket's scope):

- `src/api/context.py` - `AppContext` gains `restamp_windows_on_load` (init param, default
  `False`). When on, `load_state_file` re-stamps the loaded `reaction_pause.opened_at` and
  `held_play.opened_at` to `service.now()` right after `swap_store`, rewriting the current
  snapshot row in place (same `seq`/label - no history step; `EventStore` has no
  amend-current API). `auto_pass_at`/`closes_after` are offsets from open, so they re-base
  with it. Flag off: nothing changes.
- `scripts/e2e_server.py` - with `--seed-saves`, `create_app` gets a frozen clock
  (`SWEEP_NOW = 1_000_000.0`, the dump clock) and the server flips
  `app.state.ctx.restamp_windows_on_load = True` on its AppContext (create_app has no such
  parameter). Without `--seed-saves`: `now=None` (real clock) and the flag stays off -
  normal server behaviour unchanged.
- `tests/test_e2e_sweep_clock.py` - new: flag on, a save dumped at `opened_at=1_000_000.0`
  loads with both windows `opened_at == now()` (2_000_000.0), neither expired
  (`reaction_pause.expired` / `card_hold.expired`), history still `[(1, "dump", True)]`;
  flag off, `opened_at` stays 1_000_000.0 and both windows read expired at `now()`.

QA (run this session):

- `uv run pytest -q tests/test_e2e_sweep_clock.py tests/test_flow_window_dump.py tests/test_save_story.py`
  -> `19 passed` (also re-run green after the anti-vacuity restore).
- `uv run ruff check scripts/e2e_server.py src/api/context.py tests/test_e2e_sweep_clock.py`
  -> `Ruff: No issues found`.
- `uv run mypy scripts/e2e_server.py src/api/context.py tests/test_e2e_sweep_clock.py`
  -> `Success: no issues found in 3 source files`.
- Skipped per orchestrator instruction: the narrowed Playwright sweep (step 4) - command
  under "Orchestrator run" below; not run here (shared CPU). Its banner count for the ~25
  keys is therefore still open until that run.

### Anti-vacuity

- Disabled step 2 only (`if self.restamp_windows_on_load:` -> `if False:` in
  `AppContext.load_state_file`, edited in place, no git commands), then
  `uv run pytest -q tests/test_e2e_sweep_clock.py` ->
  `1 failed, 1 passed`;
  failing assertion:
  `assert state.reaction_pause.opened_at == NOW` ->
  `AssertionError: assert 1000000.0 == 2000000.0` (tests/test_e2e_sweep_clock.py:77).
  The flag-off test still passed, as expected.
- Restored the condition; the full ticket QA command above went green again
  (`19 passed`, ruff/mypy clean).

### Orchestrator run

Run with the CPU alone (per instruction, not run by this builder):

```powershell
cd frontend
$env:AUDIT_ONLY="reactionPause,heldPlay"; npm run e2e:windows
```

This uses `e2e/audit/playwright.audit.config.ts` (backend
`scripts/e2e_server.py --seed-saves fuzz_reports/windows`, so the frozen clock + re-stamp
flag are active) and narrows to flows keys containing `reactionPause` / `heldPlay`; then
report how many of the ~25 artifact keys now show the banner (compare
`docs/audit/2026-12-13/WINDOWS_VERIFY.md` here-doc "Sweep artifact").

Open questions: none blocking. Note: a held play frozen at dump time (`frozen_at` set) is
not re-stamped (ticket step 2 literal: `opened_at` only); under the frozen sweep clock its
`frozen_at` age is `SWEEP_NOW - frozen_at` - the dump clock only advances from
1_000_000.0, so the age is <= 0, far below `FREEZE_MAX_SECONDS`, and it does not expire
either. (Attempt 1 wording "age stays 0" was wrong for dumps taken after the clock had
advanced; corrected in attempt 2.)

### Attempt 2

Reviewer CHANGES_REQUESTED addressed:

- SHOULD_FIX: new public `EventStore.amend_current(state)` in `src/core/event_store.py` -
  rewrites the current snapshot's `state_json`/`schema_version` in place under the store's
  own lock, same `seq`/label/`created_at`, `try`/`except BaseException` with rollback;
  returns `False` when there is no current snapshot. `AppContext._restamp_loaded_windows`
  now calls it - the raw-SQL `EventStore._conn`/`_lock` access (and the `save_migrations`
  import in context.py) is gone.
- NIT: dropped the unused `restamp_windows_on_load` ctor parameter; the attribute defaults
  to `False` in `AppContext.__init__` and only `scripts/e2e_server.py --seed-saves` flips
  it - one way to turn it on.
- NIT: removed the dead `self._grid_cache = None` from `_restamp_loaded_windows` (the
  restore-grid step right after it in `load_state_file` already clears the cache).
- NIT: `scripts/e2e_server.py` comment now states `SWEEP_NOW` mirrors
  `tests/factions/flow_harness.py:130` and that the re-stamp is defensive for saves dumped
  under another clock; the `frozen_at` age wording above is corrected (age <= 0, not 0).

Tests: three new `amend_current` tests in `tests/test_game_state.py` (the EventStore test
file): in-place rewrite (same history/`activity_rows`, earlier snapshot untouched, undo
still lands on it), empty store returns `False`, and a broken state rolls back leaving the
snapshot unchanged. The sweep test passes unchanged through the new method.

QA (run this session):

- `uv run pytest -q tests/test_e2e_sweep_clock.py tests/test_flow_window_dump.py tests/test_save_story.py tests/test_lab.py tests/test_game_state.py`
  -> `45 passed` (also re-run green after the anti-vacuity restore).
- `uv run ruff check scripts/e2e_server.py src/api/context.py src/core/event_store.py tests/test_e2e_sweep_clock.py tests/test_game_state.py`
  -> `Ruff: No issues found`.
- `uv run mypy scripts/e2e_server.py src/api/context.py src/core/event_store.py tests/test_e2e_sweep_clock.py tests/test_game_state.py`
  -> `Success: no issues found in 5 source files`.
- No Playwright run (per instruction); the "Orchestrator run" command above still stands.

#### Anti-vacuity (attempt 2)

- Disabled `amend_current` only (early `return True` before the UPDATE, edited in place, no
  git commands), then:
  `uv run pytest -q tests/test_game_state.py -k amend_current tests/test_e2e_sweep_clock.py`
  -> `2 failed, 1 passed, 13 deselected`, failing assertions:
  `assert current.players["p1"].victory_points == 7` -> `AssertionError: assert 5 == 7`
  (tests/test_game_state.py:85) and `with pytest.raises(AttributeError)` ->
  `Failed: DID NOT RAISE AttributeError` (tests/test_game_state.py:103;
  the empty-store test passed, as expected).
  The sweep integration test, run explicitly while disabled, also failed:
  `assert state.reaction_pause.opened_at == NOW` -> `assert 1000000.0 == 2000000.0`
  (tests/test_e2e_sweep_clock.py:77).
- Restored the UPDATE; the full QA command above went green again
  (`45 passed`, ruff/mypy clean).
