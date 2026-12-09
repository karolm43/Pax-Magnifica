---
id: T-0283
title: A bug report becomes a reproducible case - load it in one call, promote it to a permanent regression test
status: done
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

When the user clicks "Report bug" during a game, whoever fixes it can open the game in exactly that state, see what
the player did just before, and after the fix keep that state as a permanent regression test. A bug found once in a
test game never comes back silently.

## Context

- Capture already exists and works: `src/api/routers/bug_report.py:19,36` (`POST /bug-report`), writer
  `src/api/bug_reports.py:108` `write_bug_report` -> `bug_reports/<YYYY-MM-DD_HH-MM-SS>_<actor>/` with
  `report.md`, `screenshot.png`, `client.json`, `state.json` (full `GameState`, `:146`); markdown `:73`.
  Frontend `frontend/src/domains/bug-report/BugReportButton.tsx:18,49-66`. Real samples in
  `bug_reports/2026-11-11_21-12-40_p1/`.
- Missing: what happened before the report. `src/core/event_store.py:342` `recent_chain_with_author` returns
  `(seq, label, author, state)`; labels are commit reasons. RNG lives in state (`src/core/game_state.py:1895-1899`).
- Loading a state from a file: T-0281 adds `src/api/context.py` `load_state_file(path)` - reuse it (this ticket
  starts after T-0281). Old `state.json` files may need the save migration - use the same path as a save load.
- Guards: `tests/test_actor_guard.py` (new route `HostOnly`). New route = server restart.

## Steps

1. `src/api/bug_reports.py` - add to the report: the last 20 history entries (`seq`, label, author) in
   `report.md` and a `history.json`; game round/phase/active player in the markdown header.
2. `src/api/routers/bug_report.py` - `GET /bug-report` lists report ids (newest first, with description head);
   `POST /bug-report/{report_id}/load` (`dependencies=[HostOnly]`) loads its `state.json` via `load_state_file`.
3. `+scripts/bug_case.py` - `uv run python scripts/bug_case.py <report_dir> <slug>` copies `state.json` (and
   `history.json`, `report.md` text, no screenshot) to `+tests/fixtures/bug_cases/<slug>/`.
4. `+tests/bug_cases/harness.py` - `load_case(slug) -> (TestClient, GameState)` that boots `create_app` with the
   fixture state, for tests written by the fixer. `+tests/bug_cases/test_bug_cases.py` - for EVERY fixture folder:
   the state loads, passes the fuzz invariants (`tests/engine/fuzz.py` `check_invariants`) and the legal-move
   generator (`src/engine/legal.py`) yields at least one action for the seat that must act (no stall). Plus a
   guard: every fixture folder is named in at least one test file under `tests/` besides this generic one
   (the fixer's specific assertion), else the test fails with the folder name.
5. `+bug_reports/README.md` - how to report, where it lands, how to promote (`scripts/bug_case.py`).
6. `+tests/test_bug_report_cases.py` - API tests for list/load (host ok, non-host 403, unknown 404) and the new
   report fields.

## Done when

- A new report contains the last 20 actions; `POST /bug-report/{id}/load` reproduces the game state.
- `scripts/bug_case.py` turns a report into a fixture; `tests/bug_cases/test_bug_cases.py` runs the generic
  checks for every fixture and enforces a specific test per fixture.
- In `## Result`: where `BugReportButton` is mounted in the game screen and whether the user can see it during a
  game (if not, say so - a designer ticket follows).

## QA

```bash
uv run pytest -q tests/test_bug_report_cases.py tests/bug_cases/test_bug_cases.py tests/test_actor_guard.py
uv run ruff check src/api scripts/bug_case.py tests/bug_cases/harness.py tests/bug_cases/test_bug_cases.py tests/test_bug_report_cases.py
uv run mypy src/api scripts/bug_case.py tests/bug_cases/harness.py tests/bug_cases/test_bug_cases.py tests/test_bug_report_cases.py
```

## Out of scope

- Re-simulating a human game action by action (we restore state snapshots, not action logs).
- Frontend changes to the report button. Card lab (T-0281/T-0282).

## Result

### Files

- `src/api/bug_reports.py` (modified) — the report now also records the last 20 history steps
  (`history_rows`, `HISTORY_LIMIT`) in `report.md` (a `## Recent history (last 20)` list of
  `seq: label — author`) and `history.json` (a list of `{seq, label, author}`, oldest first); the
  markdown header gains the active player (`Round / phase / active player`). New helpers for the
  read side: `find_report` (path containment + 404/422 semantics), `read_report` / `list_reports`
  (newest first, reporter + first 160 chars of the description), `state_save` (builds
  `state.db` — one `EventStore` snapshot — from `state.json` on the first load, so the load goes
  through `load_state_file` exactly like “Load game”). `write_bug_report` takes
  `history=Sequence[tuple[int, str, str | None]] = ()` and always writes `history.json`.
- `src/api/routers/bug_report.py` (modified) — `GET /bug-report` lists reports (`503` when the
  folder is disabled); `POST /bug-report/{report_id}/load` (`dependencies=[HostOnly]`) restores
  the report's state via `AppContext.load_state_file`, then broadcasts state + map and returns
  `{report_id, round_number, phase, active_player_id}`. Unknown report / no `state.json` → 404,
  unreadable state → 422, no reports folder → 503. As in the card lab, a network game is refused
  with 409 (loading swaps the whole game file and its seats, which would wipe every guest seat);
  load it on the host's local server.
- `scripts/bug_case.py` (new) — `promote(report_dir, slug, *, root=..., force=False)` and the CLI
  `uv run python scripts/bug_case.py <report_dir> <slug> [--root DIR] [--force]`: validates the
  slug and that `state.json` parses as a `GameState`, refuses an existing folder without
  `--force`, copies `state.json`, `history.json`, `report.md` (never `screenshot.png`).
- `scripts/__init__.py` (new, one line) — makes `scripts.bug_case` one module name for the test
  import and `mypy scripts/bug_case.py` (without it mypy sees the same file as both `bug_case`
  and `scripts.bug_case` and aborts).
- `tests/bug_cases/harness.py` (new) — `case_slugs()`, `load_case(slug) -> (TestClient, GameState)`
  (boots `create_app` on the fixture state with an in-memory store and fixed clock `NOW`),
  `app_of(client)` (typed `app.state.ctx`) and `legal_moves(client, state, player_id)` (the bot's
  map/registry, `legal_actions(observe(...))`).
- `tests/bug_cases/test_bug_cases.py` (new) — per fixture folder: the state loads, the server
  serves exactly that state, `tests.engine.fuzz.check_invariants` is empty, and at least one seat
  has a legal action (no stall). Last test: every fixture folder must be named in a test module
  under `tests/` other than this one, else it fails listing the folder(s).
- `tests/bug_cases/test_example_action_phase.py` (new) — the template specific assertion for the
  committed example case (p1's only legal ACTION move is `turn_pass`, p2 has none).
- `tests/fixtures/bug_cases/example-action-phase/` (new) — a synthetic, non-user case
  (`state.json`, `history.json`, `report.md`) showing the promoted layout; no screenshot, no real
  report data.
- `tests/test_bug_report_cases.py` (new) — list order/description head, last-20 history in
  `report.md` + `history.json`, load reproduces the reported state and builds `state.db` once,
  404/422/503 paths, host-only (403) and network 409, promotion copies the three files without the
  screenshot, refuses an existing folder/invalid slug/missing state.
- `bug_reports/README.md` (new) — what a report contains, `GET /bug-report`, `POST .../load`, and
  the promote-to-fixture workflow.
- `docs/tickets/T-0283-bug-report-to-regression-case.md` (this Result).

Note for the commit: `bug_reports/` is git-ignored (`.gitignore:107`), so `bug_reports/README.md`
must be staged with `git add -f bug_reports/README.md`, otherwise the README silently stays out.
The ticket's `recent_chain_with_author` is now `EventStore.recent_steps` (`:341`); the route uses
it. New routes (`GET /bug-report`, `POST /bug-report/{id}/load`) need a backend restart.

### QA

| Command | Outcome |
| --- | --- |
| `uv run pytest -q tests/test_bug_report_cases.py tests/bug_cases/test_bug_cases.py tests/test_actor_guard.py` | 344 passed (5.62 s) |
| `uv run ruff check src/api scripts/bug_case.py tests/bug_cases/harness.py tests/bug_cases/test_bug_cases.py tests/test_bug_report_cases.py` | All checks passed |
| `uv run mypy src/api scripts/bug_case.py tests/bug_cases/harness.py tests/bug_cases/test_bug_cases.py tests/test_bug_report_cases.py` | Success: no issues |

Extra neighbour checks (not in the ticket's QA list): `uv run pytest -q tests/test_bug_report.py
tests/test_bug_report_cases.py tests/bug_cases/test_bug_cases.py tests/test_actor_guard.py` → 348
passed; `uv run pytest -q tests/test_http_audit.py tests/test_docs_numbering.py
tests/test_tickets.py` → 28 passed; `uv run ruff check scripts/__init__.py` → clean.

Skipped: no full-suite run (other builders hold uncommitted work in `src/core`, `tests/factions`,
frontend). No frontend QA: this block does not touch the frontend.

### Anti-vacuity

Each production hunk was temporarily undone by editing my own file, the named test was run alone,
then the hunk was restored. The final restored state is the 344-passed run above.

1. `history=steps` removed from `post_bug_report` → `test_new_report_records_the_last_twenty_steps`
   failed at `assert "- 23: test:step-21 — p2" in report` (line 126). Restored → green.
2. Markdown header reverted to `Round / phase` only → same test failed at
   `assert "- **Round / phase / active player:** 23 / ACTION / p1" in report` (line 125).
   Restored → green.
3. `GET /bug-report` path changed to `/_off` → `test_list_puts_newest_reports_first_with_the_description_head`
   failed at line 102 (`TypeError: string indices must be integers, not 'str'` — the 404 detail
   string is not a list). Restored → green.
4. `ctx.load_state_file(state_save(folder))` commented out in the load route →
   `test_load_reproduces_the_reported_state` failed at line 157
   (`{'active_player_id': 'p1'} != {'active_player_id': 'p2'}` — the game stayed on the later
   state). Restored → green.
5. Network 409 guard disabled (`if False and ctx.seats.network`) →
   `test_load_is_host_only_and_off_in_a_network_game` failed at line 215 (`assert 200 == 409`).
   Restored → green.
6. `screenshot.png` added to `COPIES` in `scripts/bug_case.py` →
   `test_promote_copies_the_case_without_the_screenshot` failed at line 232
   (`Extra items in the left set: 'screenshot.png'`). Restored → green.
7. Guard proof: the specific example test stopped naming the folder (slug split into two strings
   and the docstring changed) → `test_every_case_is_named_in_a_specific_test` failed with
   `bug-case fixtures with no specific test naming them: example-action-phase` (line 76). Restored
   → green.
8. Pure refactor covered: `write_bug_report`'s new `history=()` default keeps
   `tests/test_bug_report.py` green (it never passes history); the extra `history.json` is the only
   visible change for old callers.

### Where “Report bug” lives in the game screen

`frontend/src/pages/GameMapPage.tsx:196` renders `HeaderGameControls` inside `SiteHeader` (always
mounted; the header is only collapsed in “clean view”). `HeaderGameControls.tsx:59` mounts
`<BugReportButton />` next to the Rules button in the header group, which is
`Group ... visibleFrom="sm"` (`:40`). On a normal game screen the button is visible from the 768 px
breakpoint up (label text shrinks to an icon with tooltip below 1440 px, `hudChrome.module.css`
`.hudLabel` rule). It is **not** visible on phones (< 768 px) and not in clean view (header
collapsed); the report modal itself is unchanged. That gap is the only designer-facing item — no
blocker for this ticket.

### Open questions

None blocking. Known limitation, documented in the README: a report captures `GameState` only, not
the map, so a loaded report/fixture stands on the demo map (the state itself is exact). If the map
must be reproduced too, that is a separate capture change (out of this ticket's scope).

### Review (orchestrator)

reviewer: VERDICT APPROVE, NITs only (not fixed): Polish docstrings in `scripts/bug_case.py` and new `bug_report.py` docstrings; `GET /bug-report` is not host-only (guests can list reports); the cached `state.db` becomes the live store, so a second load of one report returns the advanced state (promotion reads `state.json`, so fixtures stay right); `--force` leaves stale files in the fixture folder. Orchestrator QA: 345 passed, ruff and mypy clean.
