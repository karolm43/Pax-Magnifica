---
id: T-0291
title: Move the oldest PROGRESS blocks to the archive so PROGRESS.md is back under 40 KB
status: open
owner: scribe
scope: docs
created: 2026-12-09
---

## Goal

`docs/PROGRESS.md` is read at the start of every session; at 136 KB (1618 lines) it costs every agent context
for blocks nobody needs. Its own header says: past 40 KB, move the oldest blocks to the archive. After this
ticket the file holds the header, the stage table, the next steps and only the newest blocks, under 40 KB, and
nothing is lost.

## Context

- `docs/PROGRESS.md:1-36` - header, `## Engine Stage Status`, `**Next steps (order):**`: stays as is.
- Blocks are `## ` headings, oldest first, from `:38` (`## Faction sweep ... (2026-12-02)`) to the newest
  `:1571` (`## 2026-12-09, block 40 ...`).
- Archive: `docs/archive/PROGRESS_ARCHIWUM.md` (~756 KB, UTF-8). NEVER read it in full - check only its last
  ~40 lines to see how it ends. Append the moved blocks at its end, verbatim and in their original order, under
  one heading `## Moved from PROGRESS.md on 2026-12-09`.
- Writing through Python: always `encoding="utf-8"` (cp1252 default garbles the text); keep the files' line
  endings.
- Other links: `docs/handoff/ACTIVE.md` cites "the last PROGRESS block" - keep blocks 36-40 (2026-12-09) in
  `PROGRESS.md` no matter what.

## Steps

1. Pick the cut: keep the header (`:1-36`) and the newest blocks that fit with it under 40 KB (blocks 36-40 at
   least); every older block moves.
2. `docs/archive/PROGRESS_ARCHIWUM.md` - append the moved blocks byte-for-byte as described in `## Context`.
3. `docs/PROGRESS.md` - remove exactly those blocks; nothing else changes.
4. Prove nothing was lost (write the numbers in `## Result`): moved lines + kept lines = the 1618 lines of the
   original `PROGRESS.md`, the archive grew by the moved lines plus the one new heading, and every moved `## `
   heading appears exactly once in the archive.

## Done when

- `docs/PROGRESS.md` is under 40 KB and still starts with the stage table.
- Every removed block exists verbatim at the end of the archive; no other line of either file changed.

## QA

```bash
uv run pytest -q tests/test_tickets.py
git diff --stat docs/PROGRESS.md docs/archive/PROGRESS_ARCHIWUM.md
```

## Out of scope

- Rewriting, summarising or translating any block. The stale "Next steps" list (separate decision).
- Any other doc.
