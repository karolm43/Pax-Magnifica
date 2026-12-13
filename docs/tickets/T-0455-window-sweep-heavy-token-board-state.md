---
id: T-0455
title: Window sweep photographs a player board with a high command token count
status: open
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
