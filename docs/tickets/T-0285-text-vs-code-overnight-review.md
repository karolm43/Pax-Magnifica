---
id: T-0285
title: Overnight text-vs-code review - DeepSeek reads every packet and lists suspected mismatches
status: open
owner: orchestrator
scope: docs
created: 2026-12-09
---

## Goal

One night, cheap models read every packet from T-0284 and list, card by card, where the code may not do what the
card text says. The user and `director` get one ranked list of suspects to verify, instead of checking 1800 cards
by hand or playing hundreds of games.

## Context

- Packets: `fuzz_reports/text_vs_code/<content>/<group>.md` + `index.json` (T-0284). Regenerate first:
  `uv run python -m src.audit.text_vs_code --content all`.
- Workers: DeepSeek `builder`-class or `reviewer`, one packet per worker, at most 4 at once (rate limit), queue
  the rest. Never Claude for the reading. Read-only: workers write only their result file.
- Known weakness: `rulings` was wrong twice on 2026-12-09 (handoff). Every verdict here is a SUSPECT, not a
  finding; nothing is fixed from this ticket without `director` checking the card text and the ruling.
- Review instructions (T-0284 copies this block verbatim into every packet header):

  > For each component: read the card text, the rulings section, then the code. Answer ONLY from what is in this
  > packet. Verdict per component: `match` (code does what the text says), `mismatch` (name the exact text clause
  > and the code line that disagrees, quote both), `missing` (a clause of the text has no code at all - quote it),
  > `unclear` (cannot decide from the packet - say what is missing). Do not suggest fixes. Do not judge style.
  > Numbers (costs, dice, ranges) must match the text exactly. Output one Markdown table:
  > `| key | verdict | text clause | code (file:line) | note |`, then nothing else.

- Output: `docs/audit/text_vs_code/<content>/<group>.md` (committed, one per packet) and
  `+docs/audit/text_vs_code/SUMMARY.md`.

## Steps

1. Regenerate packets; dispatch workers per the rules above; collect each table into its result file.
2. `scribe`: `+docs/audit/text_vs_code/SUMMARY.md` - counts per verdict per content set, then every `mismatch`
   and `missing` row, ranked: action cards / generic techs / promissory notes / agendas first (played most),
   faction components after.
3. Spot-check 5 random `mismatch` rows yourself against `assets/` text and the code; write the hit rate in the
   summary ("4 of 5 real") so the user knows how much to trust it.

## Done when

- Every packet in `index.json` has a result file; `SUMMARY.md` lists all suspects with the spot-check hit rate.
- No file in `src/` or `tests/` changed.

## QA

```bash
uv run python -m src.audit.text_vs_code --content all
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Fixing anything: `director` turns confirmed suspects into tickets.
