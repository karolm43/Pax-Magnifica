---
id: T-0522
title: Checklist for the user's human playtest (gate row F) including the checks no sweep can reach
status: done
owner: scribe
scope: docs
created: 2026-12-14
---

## Goal

Gate row F ("Human playtest") is the last row nobody can automate. The user will play a real networked game; they need
one page that says what to set up, which moments to try on purpose (the ones the screenshot sweep never reaches), and how
to report what they see so it lands back as findings. This ticket writes that page and wires it to the gate.

## Context

- Manual-only checks (`docs/tickets/QUEUE.md` block 78 notes; `docs/audit/2026-12-13/WINDOWS_VERIFY.md:52,78-79,106`):
  N1 Munitions Reserves offer + reroll; T-0457 two or more minimized window pills at once; T-0458 Trade table inside the
  Trade primary at 1280 px.
- Recent behaviour worth confirming by a human: block 78 changes (`docs/PROGRESS.md` tail): reveal banner chip
  (T-0491), hand dock zone (T-0492), stale release answer (T-0485), strategy windows wait for scenes (T-0490), Raid
  Formation after reroll (T-0506), lobby secret offers (T-0511), spectator (T-0471/T-0475).
- Reporting: in-game bug report -> `bug_reports/` -> `scripts/bug_case.py` (T-0283, `bug_reports/README.md`).
- Gate: `docs/audit/gate_manual.json` key `playtest` (row F reads it, `src/audit/gate.py` `_manual_row`).
- Setup: backend restart before playing (new `GameState` fields T-0484/T-0486), `start.cmd`, `--network`.

## Steps

1. `+docs/audit/PLAYTEST_CHECKLIST.md` - setup (restart, network, 3-4 players incl. bots, one PAX game), a numbered list of
   moments to try with "what you should see", the three manual-only checks with how to reach them (which cards/factions),
   and how to file a bug report.
2. `docs/audit/gate_manual.json` - `playtest` entry points to the checklist (`not run` until the user reports).
3. `docs/tickets/README.md` "Release gate" - one line: row F follows `docs/audit/PLAYTEST_CHECKLIST.md`.

## Done when

- The checklist exists, every item has an expected result; the gate still regenerates.

## QA

```bash
uv run python -m src.audit.gate --write
uv run pytest -q tests/test_tickets.py tests/test_gate.py
```

## Out of scope

- Running the playtest (the user does); any code.

## Result

- `+docs/audit/PLAYTEST_CHECKLIST.md` - setup (backend restart for the T-0484/T-0486 `GameState` fields,
  `start.cmd` with `--network`, 3–4 players incl. bots, one PAX game via the lobby Settings toggle), 8 numbered
  moments with the expected result (T-0491 reveal chip, T-0492 hand dock zone, T-0485 stale/early release as a
  `200 released: false` no-op that is not presence, T-0490 strategy windows waiting for exploration/relic scenes,
  T-0506 Raid Formation counting the final AFB dice after a Scramble reroll, T-0511 secret draw-two offers,
  T-0471/T-0475 spectator watch, old-save load), the three manual-only checks with how to reach them (N1:
  Barony of Letnev, Munitions Reserves accepted then assign-hits with the reroll block open; T-0457: two minimized
  windows plus the "Open production" pill; T-0458: Trade primary trading table at 1280×800), and how to file a
  bug report (in-game Bug button -> `bug_reports/` on the host, never committed; promotion via
  `scripts/bug_case.py`, T-0283). Items whose tickets are still open (T-0506, T-0511) are marked as such, with
  the expected behaviour taken from R62.11/F_argent 2.1 and the 2026-12-14 user decision (R28).
- `docs/audit/gate_manual.json` - `playtest` now points at the checklist
  (`{"report": "docs/audit/PLAYTEST_CHECKLIST.md"}`) with no `open_findings`, so `_manual_row`
  (`src/audit/gate.py`) still reports row F as `not run` until the user reports.
- `docs/tickets/README.md` ("Release gate") - one line: row F follows `docs/audit/PLAYTEST_CHECKLIST.md`.

QA: `uv run pytest -q tests/test_tickets.py tests/test_gate.py` - 19 passed. Per instruction from the
orchestrator, `src.audit.gate --write` was **not** run and `docs/audit/GATE.md` was not touched (another
ticket owns it; the orchestrator regenerates). Row F verified read-only instead:
`_manual_row(..., "playtest")` -> `not run`, `not_run=True`. No code touched; no commits.
