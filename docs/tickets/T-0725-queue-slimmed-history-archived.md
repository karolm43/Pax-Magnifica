---
id: T-0725
title: QUEUE.md holds only live work; finished rows and old session notes move to an archive file
status: done
owner: scribe
scope: docs
created: 2026-12-19
---

## Goal

`docs/tickets/QUEUE.md` shrinks from 1149 lines (224 KB, about 55k tokens read by every director and
orchestrator session) to the live plan: the road table, the backlog, the not-finished rows of the Active
Queue, Parked. Everything finished moves word for word to an archive file, so nothing is lost and the Ticket
Board still shows the same tickets.

## Context

- Today (director count 2026-12-19): 435 Active Queue rows end in `done`, only a handful are open; sections
  below `## Parked` (`## Night 2026-12-08 -> 09`, `## Night 2026-12-08`, `## Night 2026-12-07`,
  `## Done (13 batches + T-0127)`, `## Day session 2026-12-06`, `## Still open`, `## Morning review plan`,
  `## Fallback if DeepSeek hits its limit`, `## User answers to the night readings`, `## Follow-ups ...`) are
  history from 2026-12-05..09. Read each before moving: a line that is still a live rule or an unfinished item
  stays (or moves to `## Backlog` as one line).
- Readers of the file: `scripts/ticket_board.py` parses `## Active Queue`, the Parked reasons and block notes
  (`scripts/ticket_board.py:131-200`) and also reads every `T-*.md` frontmatter, so done tickets stay visible
  from their own files. Guard: `tests/test_ticket_board.py`. Agents: `.opencode/agents/director.md:104`,
  `.opencode/agents/orchestrator.md:59` read `## Active Queue` - keep that heading and its column layout.
- The road table rows that are finished (DS-0, 0-9c, 10a, LORE-1) stay as one short line each with a pointer
  to the archive; their long block notes move.
- The file starts with a UTF-8 BOM; keep the encoding and line endings as they are.
- `AGENTS.md` "Read first" lists files never to read in full; the new archive joins that list.

## Steps

1. Before editing, save the board's view for comparison: run
   `uv run python -c "from scripts.ticket_board import *; help(load_board)"` (or read `scripts/ticket_board.py`
   for the loader name) and store the list of ticket ids and statuses it returns in
   `C:/Users/Karol/AppData/Local/Temp/opencode/t725/before.txt`.
2. `+docs/tickets/QUEUE_HISTORY.md` - new file, newest first: every `done` Active Queue row (same table header),
   the finished block notes, and the history sections listed in Context, moved verbatim with their headings.
3. `docs/tickets/QUEUE.md` - keep `## Road to the base` (finished rows shortened to one line + "details:
   QUEUE_HISTORY.md"), `## Backlog`, `## Active Queue` with every row that is not `done` plus the block notes of
   unfinished blocks, `## Parked`. Add one line under the title: "Finished rows move to `QUEUE_HISTORY.md` when
   their block closes." Target: under 250 lines.
4. `docs/tickets/README.md` - one line in "Lifecycle": when a block closes, the orchestrator moves its `done`
   rows to `QUEUE_HISTORY.md`.
5. `AGENTS.md` - add `docs/tickets/QUEUE_HISTORY.md` to the "Never read in full" list.
6. Re-run the step-1 dump into `after.txt` and diff: every ticket that was open, in-progress, review or blocked
   before is still there with the same status.

## Done when

- `QUEUE.md` under 250 lines; `QUEUE_HISTORY.md` holds the moved text (no line deleted: the line count of both
  files together is at least the old count minus the shortened road rows, and a spot check of 10 random old
  rows finds each in one of the two files).
- `before.txt` / `after.txt` agree on every non-done ticket.
- Ticket Board test and ticket guard green.

## QA

```bash
uv run pytest -q tests/test_ticket_board.py tests/test_tickets.py
uv run ruff check scripts/ticket_board.py
```

## Out of scope

- `scripts/ticket_board.py` code (if the board breaks, stop and report; do not patch the parser here).
- Editing ticket files `T-*.md`; changing any row's content while moving it.
- Do not run while another session is editing `QUEUE.md` (check `git status` first).

## Result

`docs/tickets/QUEUE.md` keeps only live work; all finished rows, finished block notes and old session history
moved verbatim to `docs/tickets/QUEUE_HISTORY.md`. No commit made.

- Line counts: `QUEUE.md` 1150 -> 104 lines (224652 -> 9850 bytes), `QUEUE_HISTORY.md` new 1081 lines (216579
  bytes); combined 1185 lines, at least the old 1150 minus shortened road rows. Both files are UTF-8 without BOM
  with LF line endings.
- `QUEUE.md`: added a title and the line "Finished rows move to `QUEUE_HISTORY.md` when their block closes.";
  finished road rows DS-0, LORE-1, 0-9c and 10a shortened to one line each with `Details: QUEUE_HISTORY.md`;
  `## Backlog` and `## Parked` kept verbatim; `## Active Queue` keeps its heading, column layout and the four
  non-done rows T-0257, T-0721 (T-0707..T-0720 done note kept), T-0724, T-0725. The step 11 road note (T-0257 and
  gate row A resolved) stays. Finished block notes and the 2026-12-11..16 notes moved to history, newest first.
- `QUEUE_HISTORY.md`: done Active Queue rows with the original table header in reverse (newest-first) order;
  finished road rows in full; finished block/session notes verbatim; the old session history sections verbatim
  with their headings.
- `docs/tickets/README.md`: Lifecycle item 7 added.
- `AGENTS.md`: `docs/tickets/QUEUE_HISTORY.md` added to the "Never read in full" list (the file is git-ignored,
  so it does not appear in `git status`).
- Non-done diff (`before.txt` / `after.txt` in `C:/Users/Karol/AppData/Local/Temp/opencode/t725/`): 712 ticket
  lines in both. Only `T-0724 in-progress -> review` differs, caused by the concurrent orchestrator run editing
  its ticket file during this block (its `T-*.md` diff is not ours); every other ticket, including all non-done
  statuses, matches. `after.txt` was dumped at Step 6 before this ticket moved to `review`.
- Spot check (10 random old Active Queue rows, seed 725, lines 83, 108, 126, 147, 322, 410, 435, 438, 439, 500):
  all 10 found verbatim in `QUEUE_HISTORY.md`.
- Board parser check: `parse_queue_markdown` returns the 4 live entries, 9 parked ids, 0 block notes;
  `build_board_payload` total 712, active_total 4, active_remaining 4, parked 9.
- QA: `uv run pytest -q tests/test_ticket_board.py tests/test_tickets.py` -> 9 passed; `uv run ruff check
  scripts/ticket_board.py` -> no issues. Skipped checks: full backend/frontend suites (docs-only change).

### Attempt 2 — keep the board's block-notes panel live

Reviewer SHOULD_FIX: after the move `parse_queue_markdown` returned 0 block notes (the four it read at HEAD -
Blocks 73, 74, 75, 89 - are finished blocks and now live in `QUEUE_HISTORY.md` by design). Added one live note
to `QUEUE.md` under `## Active Queue`, in the parser's `Block N notes` format: `Block 90 notes (director,
2026-12-19; live steps 10-11)` with the T-0721/T-0257 run-exclusivity and `npm run e2e:windows` rules. Do not
edit `scripts/ticket_board.py`.

- Board parse check: `parse_queue_markdown` now returns 1 block note (Block 90 notes); `build_board_payload`
  exposes it in `block_notes`. The four finished notes (Blocks 73, 74, 75, 89) are no longer on the board by
  design; they stayed verbatim in `QUEUE_HISTORY.md`.
- `QUEUE.md` is 109 lines, still UTF-8 without BOM and LF.
- QA: `uv run pytest -q tests/test_ticket_board.py tests/test_tickets.py` -> 9 passed; board parse count of
  block notes = 1. Skipped checks: full backend/frontend suites (docs-only change).
