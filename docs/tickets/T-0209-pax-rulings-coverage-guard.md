---
id: T-0209
title: PAX rulings coverage guard - every point has a test or an explicit status
status: done
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

Like the tirules guard, every in-force point of `docs/rules_pax/*.md` ([A], [B], [C], [U]) has a test that cites it or
an explicit status, and every `src` token resolves; a new or changed point without coverage fails the suite.

## Context

- Promised in `docs/rules_pax/README.md` "## Coverage" (after the pilot, T-0185). Model: `tests/test_ruling_coverage.py`
  and `tests/rulings_status.json` for `docs/rules_tirules/`; `uv run python -m tests.rulings <area>` previews a contract.
- The corpus: 10 files, ~1150 points (`66e2c416` and the relics pilot). Point ids: derive stable ids from file +
  heading + index (or add explicit ids) - decide and document in the README.
- Lane D, last (after the fix tickets have added their tests, so the initial status file is small).

## Steps

1. A parser for `docs/rules_pax` points (class, text, src tokens) and a resolver for every src token kind (card,
   tirules heading, rules section, ticket, user date, absol-faq heading).
2. `+tests/test_pax_ruling_coverage.py`: every in-force point is cited by a test (`@pax_ruling("<id>")` marker or
   similar) or listed in `tests/pax_rulings_status.json` with a status (`covered-by-flow`, `not-engine`, `todo`).
3. Seed the status file honestly (`todo` where no test exists) and report the counts; README "Coverage" updated.

## Done when

- The guard runs green with an honest status file; a deliberately broken src fails it (shown in the Result).

## QA

```bash
uv run pytest -q tests/test_pax_ruling_coverage.py tests/test_ruling_coverage.py tests/test_tickets.py
uv run ruff check tests/test_pax_ruling_coverage.py
uv run mypy tests/test_pax_ruling_coverage.py
```

## Out of scope

- Writing the missing tests themselves (they stay `todo` for later tickets).

## Result

### Changed files

- `+tests/test_pax_ruling_coverage.py` (new) - the guard. Parses every `C_`/`F_`/`R_` file of
  `docs/rules_pax` (skipping `README.md`, `SOURCE_absol_faq.md`, `## Open questions`,
  `## Implementation gaps` and `⚠️ ASSUMPTION` bullets), derives the point ID
  `<file>/<heading slug>/<index>`, and runs five tests: corpus parses; every in-force point is
  cited by `@pax_ruling("<id>")` or has a status; statuses are valid; every marker/status ID is a
  real in-force point; every `src` token resolves. `@pax_ruling` is exported from this module.
- `+tests/pax_rulings_status.json` (new) - 1107 entries, one per in-force point, all
  `{"status": "todo", "reason": "no test yet"}` (no PAX test uses `@pax_ruling` yet; the fix
  tickets add them). `_doc` describes the three statuses and the ID format.
- `docs/rules_pax/README.md` - "## Coverage" now documents the guard, the point ID, the marker,
  the status file and the `src` kinds (ticket Step 3).
- `tests/test_ruling_coverage.py` and `tests/rulings_status.json` - read, not changed: the tirules
  guard and its status file are untouched.

### Counts

| file | in-force points |
| --- | ---: |
| C_action_cards.md | 48 |
| C_agendas.md | 230 |
| C_exploration_cards.md | 16 |
| C_leaders.md | 107 |
| C_objectives.md | 105 |
| C_promissory_notes.md | 112 |
| C_relics.md | 131 |
| C_technology.md | 184 |
| C_units.md | 80 |
| F_firmament.md | 75 |
| R_absol_rules.md | 19 |
| **total** | **1107** (+1 `[C?]`, not in force) |

`src` tokens resolved: 1072 `card`, 576 `tirules`, 482 `ticket`, 128 `rules`, 62 `absol-faq`,
39 `user` (2279 total). Two corpus spellings needed a documented tolerance: a `tirules` heading
may drop the type parenthesis (`F_lizix.md#Inheritance Systems` for
`Inheritance Systems (Technology)`) or the `o `/`x ` half marker
(`F_firmament.md#The Reaping (Breakthrough)`), and an `absol-faq` heading may carry a finer LRR
reference (`5 Active System 5.2a`).

### QA

All run in this session, from the repo root:

| command | outcome |
| --- | --- |
| `uv run pytest -q tests/test_pax_ruling_coverage.py tests/test_ruling_coverage.py tests/test_tickets.py` | 21 passed |
| `uv run ruff check tests/test_pax_ruling_coverage.py` | no issues |
| `uv run mypy tests/test_pax_ruling_coverage.py` | no issues (strict) |

Skipped: the full backend suite (`-n auto`), because this block touches tests and docs only; no
`src/` file changed. The new guard reads `assets/data/**` and `docs/**` directly, so it needs no
registry fixture and no PAX registry binding.

### Anti-vacuity

1. Removed the status entry `C_relics/dominus-orb/1` from `tests/pax_rulings_status.json`, ran
   `test_every_in_force_point_has_a_test_or_status`:
   `E AssertionError: PAX points without a test ... C_relics/dominus-orb/1 - The purge clause
   does not increase the distance a ship may move` (`tests/test_pax_ruling_coverage.py:451`).
   Restored the file, the same test passed.
2. Broke a `src` token in `docs/rules_pax/C_leaders.md` (`card leaders/bsp_l1z1xcommander` ->
   `...commanderZ`), ran `test_every_src_token_resolves`:
   `E AssertionError: Unresolved src tokens: C_leaders/leaders/1: 'card leaders/bsp_l1z1xcommanderZ'
   does not resolve` (`:503`). Restored the byte-identical file (checked), the test passed.
3. Added a point under `## Leaders (general)` in `C_leaders.md`, ran the coverage + ID tests: the
   insertion renumbered the last point to `C_leaders/leaders/4`, so the coverage test failed with
   `C_leaders/leaders/4 - The leader types keep their ordinary rules` (`:451`); the ID test stayed
   green because every status key still existed. Restored the byte-identical file.
4. Added a bogus status key `C_relics/dominus-orb/99` and set `C_relics/dominus-orb/2` to
   `"nonsense"`: `test_marked_and_status_ids_exist` failed with `status C_relics/dominus-orb/99 is
   not an in-force point` (`:494`) and `test_statuses_are_valid` with
   `C_relics/dominus-orb/2: status 'nonsense' not in ['covered-by-flow', 'not-engine', 'todo']`
   (`:475`). Restored the file, both passed.

### Open questions / notes

- The status file was seeded against the current working tree, which includes the other PAX lanes'
  uncommitted `docs/rules_pax` edits (`C_relics.md` grew from 130 to 131 points while this ticket
  was being built, before the seed). Any lane that adds a point after this commit must add its
  status (or a marker), otherwise the guard goes red; the orchestrator should re-run it on the final
  tree. No `src/` file was touched.

### Attempt 2 - follow-up: C_agendas points added by T-0198, T-0202 citations

Why re-run: T-0198 appended two `[C]` points whose text starts with `⚠️ ASSUMPTION`
(`C_agendas/minister-of-policy/2`, `C_agendas/search-warrant/5`), and T-0202 set ten `C_leaders`
points in `tests/pax_rulings_status.json` to `covered-by-flow` and added `@pax_ruling` markers in
the leader and flow tests. The guard failed on exactly the two new points.

Change: added exactly those two entries with `status: "todo"` and an assumption-specific reason
("no test yet; ⚠️ ASSUMPTION ..., pending the user's decision (T-0198)"). The previous 1107
entries are byte-identical in value (asserted in the script), including T-0202's ten
`covered-by-flow` entries and their resolving `test` refs. No test cites the two new points yet, so
`todo` is honest; no `docs/rules_pax` content was touched.

Renumbering check (README "Coverage"): feeding a synthetic file to the parser gives
`sec-a/1, sec-a/2`; insert a point after the heading and it gives `sec-a/1 (new), sec-a/2
(former 1), sec-a/3 (former 2)` - an insertion renumbers the points after it, so the tail loses its
status and the guard goes red. The two T-0198 points are appended at the end of their sections
(Minister of Policy had 1 point, Search Warrant 4), so no earlier ID moved: the current tree has
1109 in-force points, 1109 statuses, and exactly the two new IDs were uncovered. A mid-section
insertion would show the tail shift, as demonstrated in the first round (Anti-vacuity 3).

QA in this round, all green on the current (other lanes' uncommitted) tree:

| command | outcome |
| --- | --- |
| `uv run pytest -q tests/test_pax_ruling_coverage.py` | 5 passed |
| `uv run pytest -q tests/test_pax_ruling_coverage.py tests/test_ruling_coverage.py tests/test_tickets.py` | 21 passed |
| `uv run ruff check tests/test_pax_ruling_coverage.py` | no issues |
| `uv run mypy tests/test_pax_ruling_coverage.py` | no issues (strict) |

Still open: T-0196 (lane A) is editing `C_agendas.md` right now. If its in-flight edits add points
after this status file, those points need a `todo` entry (or a marker) before the guard is green;
the orchestrator should re-run the guard on the final tree.

