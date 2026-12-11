---
id: T-0327
title: Generate the text-vs-code summary from the result tables instead of writing it by hand
status: done
owner: builder
scope: backend
created: 2026-12-11
---

## Goal

After a review run, one command turns the result tables into the summary: counts per verdict and content set,
every `mismatch` / `missing` row ranked by how often the component is played, every `unclear` row with its
`need:` request, and a ready `--keys` file for a follow-up pass. Nobody copies numbers by hand any more (the v1
`SUMMARY.md` was hand-written, T-0285).

## Context

- Result table format (v1 and v2, `docs/tickets/T-0285-text-vs-code-overnight-review.md` Context, and
  T-0326 instructions v2): `| key | verdict | text clause | code (file:line) | note |`, key like
  `` `action_cards:abs` ``, verdict one of `match` / `mismatch` / `missing` / `unclear`; v2 `unclear` notes carry
  `need: <symbol or file:line>`. Example rows: `docs/audit/text_vs_code/official/action_cards.md:3-8`.
- v1 results to test against: `docs/audit/text_vs_code/{official,pax}/*.md` (180 files; the v1 counts in
  `docs/audit/text_vs_code/SUMMARY.md` section 2 must be reproduced: official 721/4/1/315, PAX 705/10/2/488).
- Ranking order (from T-0285 step 2): action cards, generic technologies, promissory notes, agendas first; faction
  components after.
- Same style as other report modules: pure `collect(...)` + `render_markdown(...)` + CLI `--write`
  (e.g. `src/audit/component_windows.py:712,1006-1019`).

## Steps

1. `+src/audit/text_vs_code_results.py` - `parse(dir: Path) -> list[Row]` (tolerates mojibake, extra spaces, a
   missing note column; a malformed line is reported, never dropped silently); `collect(dir) -> Results` (counts per
   content set and verdict, deduped suspects, `need:` list, official-vs-PAX conflicts for identical components);
   `render_markdown(results, title) -> str`; CLI `uv run python -m src.audit.text_vs_code_results <dir>
   [--write <SUMMARY.md>] [--keys-out <file>]` (`--keys-out` writes the keys of `unclear` rows for
   `text_vs_code --v2 --keys`).
2. `+tests/test_text_vs_code_results.py` - parsing the real v1 tree reproduces 721/4/1/315 and 705/10/2/488;
   a fixture with one malformed line reports it; ranking puts an action card before a faction ability;
   `--keys-out` lists exactly the `unclear` keys of a fixture.

## Done when

- The v1 counts are reproduced from the committed v1 files (proves the parser).
- Anti-vacuity: breaking the verdict column parse fails the count test.

## QA

```bash
uv run python -m src.audit.text_vs_code_results docs/audit/text_vs_code
uv run pytest -q tests/test_text_vs_code_results.py
uv run ruff check src/audit/text_vs_code_results.py tests/test_text_vs_code_results.py
uv run mypy src/audit/text_vs_code_results.py tests/test_text_vs_code_results.py
```

## Out of scope

- `src/audit/text_vs_code.py` (T-0326), `docs/audit/text_vs_code/**` (do not rewrite the v1 summary), game code.

## Result

- **Changed files.** `+src/audit/text_vs_code_results.py`, `+tests/test_text_vs_code_results.py`, this ticket.
  Nothing else touched (`docs/audit/text_vs_code/**` unchanged; `--write`/`--keys-out` smoke-tested only to
  temp paths outside the repo).
- **Module.** `parse(root)` reads only tables headed `| key | verdict | ...` (so a summary dropped in the same
  directory is ignored), tolerates mojibake (`utf-8-sig` + replacement), extra spaces, a missing note column,
  escaped pipes and unescaped pipes inside the note (surplus cells merge into the note - the one 6-cell v1
  `match` row still counts). Malformed lines (too few cells, empty key, unknown verdict) come back as rows
  with `error` set and are listed under "Malformed lines" - never dropped silently. `collect(root)` returns
  counts per content set/verdict, deduped suspects ranked action_cards < technologies < promissory_notes <
  agendas < faction, the `need:` list of unclear rows, official-vs-PAX conflicts (same component, different
  verdict sets), and the sorted unique unclear keys. `render_markdown(results, title)` renders counts,
  ranked suspects, needs, conflicts and malformed lines. CLI prints the report as UTF-8 (a cp1250 console
  cannot encode suspect text), `--write` writes it, `--keys-out` writes one unclear key per line for
  `text_vs_code --v2 --keys` (format checked against T-0326's `read_keys_file`).
- **Counts reproduced from the committed v1 files:** official 721/4/1/315 (1041), PAX 705/10/2/488 (1205),
  grand total 2246, 180 result files, 0 malformed. (Amended counts per user decision 2026-12-11 option A:
  the hand-written SUMMARY.md unclear column was off by 3+2.)
- **QA (exact ticket commands, this session).**
  `uv run python -m src.audit.text_vs_code_results docs/audit/text_vs_code` -> exit 0, counts table as above
  (also smoke-run with `--write`/`--keys-out` to temp: 628 unique unclear keys).
  `uv run pytest -q tests/test_text_vs_code_results.py` -> `7 passed`.
  `uv run ruff check src/audit/text_vs_code_results.py tests/test_text_vs_code_results.py` -> no issues.
  `uv run mypy src/audit/text_vs_code_results.py tests/test_text_vs_code_results.py` -> no issues.
  `uv run pytest -q tests/test_tickets.py` -> re-run after this edit (see below).
- **Skipped.** Full backend suite (ticket QA is targeted; module is a standalone audit report with no
  game-code imports). The v1 SUMMARY.md was not rewritten (out of scope).
- **Known nuance.** On the real tree the PAX ruling-display rows keyed "The Tribunii" and the component rows
  keyed `abilities:the_tribuni` dedupe as two suspects (12 ranked entries vs SUMMARY's hand-merged 11):
  the tables alone carry no mapping between a ruling display name and a component key, so the generator
  does not invent one.

### Anti-vacuity

- Broke the verdict parse in `src/audit/text_vs_code_results.py` (removed `unclear` from `_VERDICT_RE`),
  edited back in afterwards with the edit tool only.
- Failing run: `uv run pytest -q tests/test_text_vs_code_results.py::test_v1_counts_reproduced` ->
  `AssertionError: assert {'match': 721... 'unclear': 0} == {'match': 721...unclear': 315}`
  at `tests/test_text_vs_code_results.py:30` (`{'unclear': 0} != {'unclear': 315}`), 1 failed.
- Restored the regex; green run: `uv run pytest -q tests/test_text_vs_code_results.py` -> `7 passed`.
