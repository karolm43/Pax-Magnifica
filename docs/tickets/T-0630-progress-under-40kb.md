---
id: T-0630
title: PROGRESS.md back under 40 KB (oldest blocks to the archive)
status: open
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
