---
id: T-0285
title: Overnight text-vs-code review - DeepSeek reads every packet and lists suspected mismatches
status: done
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

## Result

- **Files written.** 180 result tables: 81 under `docs/audit/text_vs_code/official/`, 99 under
  `docs/audit/text_vs_code/pax/`. `docs/audit/text_vs_code/SUMMARY.md` written in step 2 (English, deduped,
  spot-check and hit rate included). No file in `src/` or `tests/` changed.
- **Counts.** 2241 rows: official 721 match / 4 mismatch / 1 missing / 312 unclear; pax 705 / 10 / 2 / 486.
  798 `unclear` rows are explained by the packet gaps in SUMMARY section 6. The pax set is the PAX content set:
  576 components are identical to official, 259 changed, 368 only.
- **Suspects.** 17 `mismatch`/`missing` rows dedupe to 11 distinct components: `action_cards:scramble`,
  `action_cards:fire_team`, `action_cards:f_researched`, `agendas:arbiter` (PAX-changed), `abilities:the_tribuni`
  (5 rows, 3 of them ruling-section duplicates), `abilities:incursion`, `units:deepwrought_mech`,
  `leaders:nekrohero`, `leaders:nomadhero`, `abilities:reclamation`, `units:absol_naaz_mech_space`. No generic
  technology, promissory note or PAX-only component produced a suspect.
- **Spot-check hit rate: 3 of 5 real (2 of them already marked ⚠ in code), 2 false.** Real: `scramble` (AFB has
  no pause), `nomadhero` (`⚠ ASSUMPTION`, RULES.md 62.21), `reclamation` (user decision, below). False:
  `nekrohero` (`optional=True` only for the no-tech case, `nekro.py:904-905` raises otherwise), `fire_team` (the
  form needs at least 1 die; zero dice would be a no-op). Seven identical components had conflicting reads
  between the official and pax packets; they are listed separately in the summary as a low-confidence signal.
- **User decision 2026-12-09 (for `director` to turn into a fix ticket).** `abilities:reclamation` (Winnu) places
  **both** structures - 1 PDS and 1 space dock - not one alone. `src/core/hooks/factions/winnu.py:219` also offers
  each single-structure option when both are placeable, so the code is wrong there. Undecided sub-case: only one
  structure placeable (for example no PDS left in reinforcements) does not follow from the decision and still
  needs an answer.
- **QA.**
  `uv run python -m src.audit.text_vs_code --content all` was run by the orchestrator before dispatch and produced
  the 180 packets (not re-run by this docs pass).
  `uv run pytest -q tests/test_tickets.py` -> `6 passed in 0.40s`.
- **Skipped.** Full backend QA (docs-only change); the generator was not re-run (no `src/` change); no
  `docs/PROGRESS.md` entry (orchestrator/`scribe` owns the block).

### Anti-vacuity

Not applicable: documentation only, no test or production change to revert.
