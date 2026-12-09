---
id: T-0291
title: Move the oldest PROGRESS blocks to the archive so PROGRESS.md is back under 40 KB
status: done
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

## Result

Moved `docs/PROGRESS.md` lines 38-1470 (blocks 2026-12-02 up to `## 2026-12-08, block 35`, 87 `## ` headings,
1433 lines, 124510 bytes) to the end of `docs/archive/PROGRESS_ARCHIWUM.md` under `## Moved from PROGRESS.md on
2026-12-09` (archive line 8662), verbatim and in the original order. Cut: the header (1-36, plus its blank line
37) and the 2026-12-09 blocks 36-40 (lines 1471-1618, 148 lines) stay. A larger cut also fits (keeping from
`## 2026-12-08, night block 10` would give 40541 B), but that leaves 419 B of headroom and the next block would
push the file past 40 KB again; the date boundary does not.

| Measure | Before | After |
|---|---|---|
| `docs/PROGRESS.md` | 141633 B, 1618 lines, sha256 `4636da77…a472ff` | 17123 B (16.7 KB), 185 lines, sha256 `d07ca39d…a32e8d9a` |
| `docs/archive/PROGRESS_ARCHIWUM.md` | 756356 B, 8660 lines | 880911 B, 10096 lines |

Proof that nothing was lost:

- Lines: 1433 moved + 185 kept = 1618, the original line count of `PROGRESS.md`.
- Bytes: 124510 moved + 17123 kept = 141633, the original byte size (the kept bytes are the original file with
  the moved slice removed once; the script also checked `kept + moved` as bytes).
- Archive growth: +1436 lines = 1433 moved + 1 heading + 2 blank lines (one separates the previous last block
  from the new heading, one sits between the heading and the first moved block); +124555 B = 124510 moved +
  41 for the heading line + 4 for the two blank lines. The moved block is now the literal tail of the file and
  still ends with its own trailing blank line (line 10096).
- Each of the 87 moved `## ` headings appears exactly once in the archive and zero times in `PROGRESS.md`;
  `## Moved from PROGRESS.md on 2026-12-09` appears once.
- `PROGRESS.md` still opens with the stage table (`## Engine Stage Status`, line 10) and blocks 36-40
  (`docs/handoff/ACTIVE.md` cites the last block).

Line endings: the move ran through a throwaway script outside the repo, `encoding="utf-8"`, files opened with
`newline=""`, `write_bytes` from the joined original lines; the moved bytes were appended untouched (868 CRLF and
565 LF lines, as they were in `PROGRESS.md`), while the three new archive lines use CRLF like the rest of the
checked-out archive.

Orchestrator addendum (commit): the archive was then normalized to LF (its HEAD blob is pure LF; the moved
blocks carried mixed endings, incl. one lone-CR line, `PROGRESS.md` line 1217), so the committed archive is
871380 B on disk and the commit diff is `+1435` lines; `PROGRESS.md` is 16993 B in the index. The CRLF/byte
figures above describe the pre-normalization working copy. Reviewer verified the content ignoring CR: APPROVE.

QA:

- `uv run pytest -q tests/test_tickets.py` -> 6 passed.
- `git diff --stat docs/PROGRESS.md docs/archive/PROGRESS_ARCHIWUM.md` -> 10225 insertions, 10222 deletions. That
  whole-file number is line-ending churn outside this move: the archive blob is stored LF while its checked-out
  copy is CRLF, and `PROGRESS.md` commits 998 CRLF lines (130 of them in the kept part) that git re-reads as LF
  once the file is touched. With
  `git diff --ignore-cr-at-eol --stat …` the real change is `docs/PROGRESS.md -1432`,
  `docs/archive/PROGRESS_ARCHIWUM.md +1435` (diff pairs one moved blank line with a kept one as context, hence
  1432 hunk lines for the 1433 moved ones; the byte sums above are the exact count).

Touch points: `docs/PROGRESS.md`, `docs/archive/PROGRESS_ARCHIWUM.md`, this ticket. Not committed.
