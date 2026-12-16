---
id: T-0630
title: PROGRESS.md back under 40 KB (oldest blocks to the archive)
status: done
owner: scribe
scope: docs
created: 2026-12-16
---

## Goal

`docs/PROGRESS.md` is ~51 KB; the rule is under 40 KB so every session can read its tail cheaply.

## Context

- Same job as T-0291 (`docs/tickets/T-0291-*.md` shows how it was done).
- `docs/archive/PROGRESS_ARCHIWUM.md` is append-only and never read in full: append at its end (read only its last
  ~20 lines to match the format).

## Steps

1. `docs/PROGRESS.md` - move the oldest `## Block ...` sections, verbatim and in order, until the file is under
   40 KB; keep the header and every block from Block 80 on.
2. `docs/archive/PROGRESS_ARCHIWUM.md` - append the moved sections at the end, unchanged.

## Done when

- `docs/PROGRESS.md` < 40 960 bytes; no text lost (moved text appears once in the archive).

## QA

```bash
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Rewriting or summarising block text; any other doc.

## Result

Moved `docs/PROGRESS.md` blocks 55-69 (`## 2026-12-11, block 55` through `## 2026-12-11, block 69`) verbatim
and in order to the end of `docs/archive/PROGRESS_ARCHIWUM.md` (20187 bytes, 15 `## ` headings). The archive's
existing end (block 54) already closes with a blank line, so the moved blocks are appended directly with no
new heading, matching how blocks 36-54 were appended there. Kept the header, `## Engine Stage Status` and
blocks 70 onward, including "Block 79 part 2 + block 80", "Block 81", "Block 82" and "Block 84-85".

- `docs/PROGRESS.md`: 51713 B -> 31526 B (652 -> 369 lines).
- `docs/archive/PROGRESS_ARCHIWUM.md`: 900062 B -> 920249 B (20187 moved bytes; byte-verbatim append).
- Cut at the 2026-12-11 / 2026-12-11-12 date boundary (block 69 -> block 70); the minimum cut (blocks 55-64)
  would also fit at 39904 B but leaves only ~1 KB of headroom.
- No bytes lost: 20187 moved + 31526 kept = 51713 original; each of the 15 moved headings appears once in the
  archive and zero times in `PROGRESS.md`.
- QA: `uv run pytest -q tests/test_tickets.py` -> 6 passed.

Not committed.
