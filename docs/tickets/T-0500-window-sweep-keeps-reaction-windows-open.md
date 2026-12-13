---
id: T-0500
title: Window sweep keeps loaded reaction windows open until the screenshot
status: open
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
