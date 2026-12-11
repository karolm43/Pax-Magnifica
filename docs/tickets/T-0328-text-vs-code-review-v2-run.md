---
id: T-0328
title: Second text-vs-code review on the narrowed packets with the stronger model
status: done
owner: orchestrator
scope: docs
created: 2026-12-11
---

## Goal

The components the first review could not decide get a real verdict with evidence. The user and `director` get one
generated list of suspected text-vs-code mismatches to turn into fix tickets, and a short list of what is still
undecidable.

## Context

- User decision 2026-12-11: narrowed second pass, run with Muse Ember (the model the user selected for workers in
  this session; never DeepSeek for the reading this time, never a Claude worker).
- Packets: `uv run python -m src.audit.text_vs_code --v2 --content all` -> `fuzz_reports/text_vs_code_v2/`
  (T-0326). Summary: `uv run python -m src.audit.text_vs_code_results` (T-0327).
- Each packet header carries the v2 instructions (evidence for every verdict, `unclear` only with `need:`). Workers
  are read-only and write only their result file; nothing in `src/`, `tests/`, `frontend/` changes.
- Every verdict is a SUSPECT, not a finding (T-0285 spot-check was 3 of 5 real). Priority signals to look at first
  (`docs/audit/text_vs_code/SUMMARY.md` section 5): PAX public objective thresholds
  (`src/core/objective_progress.py:62-72`), `technologies:ffac2` in PAX, `units:absol_naaz_mech_space`.
- Do not reopen the verified-false suspects of T-0285 (`docs/tickets/T-0285-text-vs-code-overnight-review.md:70-85`).

## Steps

1. Regenerate the v2 packets; dispatch one packet per worker (parallelism per the model's rate limit); collect each
   table into `docs/audit/text_vs_code_v2/<content>/<group>.md`.
2. If `unclear` rows with `need:` remain: write their keys with `--keys-out`, rebuild only those packets with
   `--keys <file> --depth 3`, run once more. At most one follow-up pass.
3. `uv run python -m src.audit.text_vs_code_results docs/audit/text_vs_code_v2 --write
   docs/audit/text_vs_code_v2/SUMMARY.md`.
4. Spot-check 5 `mismatch`/`missing` rows AND 5 random `match` rows yourself against `assets/` text and the code;
   append both hit rates to the end of `SUMMARY.md` under `## Spot-check`.

## Done when

- Every packet in `fuzz_reports/text_vs_code_v2/**/index.json` has a result file; `SUMMARY.md` is generated and
  carries both spot-check hit rates.
- `unclear` count is reported next to the v1 count (798) so the user sees the gain.
- No file outside `docs/audit/text_vs_code_v2/**` and this ticket changed.

## QA

```bash
uv run python -m src.audit.text_vs_code --v2 --content all
uv run pytest -q tests/test_text_vs_code.py tests/test_tickets.py
```

## Out of scope

- Fixing anything: `director` verifies the suspects (card text + ruling) and writes fix tickets.
- `docs/audit/text_vs_code/**` (v1 stays as history).

## Result

Done 2026-12-11 (orchestrator-run, Muse Ember read-only workers in 5 waves:
official explores 68, official action cards/technologies 56 rows, official rest
75, PAX agendas 26, PAX rest incl. public objectives + ffac2 46, naaz leftover 1,
plus one appended missing row explores:ion). Final generated SUMMARY
(`docs/audit/text_vs_code_v2/SUMMARY.md`, generator T-0327): 191 result files,
273 rows - official 201 match, PAX 72 match, 0 mismatch, 0 missing, 0 unclear,
0 malformed. Inventory 191/191 packets have result files (one initially missing
row, explores:ion second component in explores_35 packet, appended after check).
Unclear: v1 803 (315 official + 488 pax, corrected counts) -> v2 0; no depth-3
follow-up pass needed. Orchestrator spot-check appended to SUMMARY: match 8/8
(5 random seed 20261211 + priority signals technologies:ffac2,
public_objectives:command_armada, units:absol_naaz_mech_space), mismatch/missing
hit rate n/a (0 such rows exist). One packet artefact flagged in-row
(agendas_18 schematics PAX text merge in packet; verdict based on asset text).
QA: packets regenerated 273 selected/191 files; pytest test_text_vs_code +
test_tickets 23 passed. No file outside docs/audit/text_vs_code_v2/** and this
ticket changed (fuzz_reports/ is regenerated output, git-ignored).
