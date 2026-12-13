---
id: T-0451
title: Compliance sweep drops superseded technologies and credits objective tests
status: done
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

Gate row B "Card does what the text says" measures real cards only: the two superseded official technologies
(`md_c1`, `x89`) stop counting as untested, and the 80 public/secret objectives enter the ok/untested balance
instead of hiding in the `inline` bucket.

## Context

- Reports: `docs/audit/2026-12-09/COMPLIANCE_OFFICIAL.md` (`## Untested (8)` lists `md_c1`, `x89`; `:321-326` lists
  `md_base`/`x89_base` as replaced), `COMPLIANCE_PAX.md`, `docs/audit/GATE.md` row B.
- Superseded: the engine declares them in `src/core/rules_hooks.py:1248-1255` (`declare_superseded`), called at
  `src/core/hooks/technologies_combat.py:49-50` (`md_base, md_c1` / `x89_base, x89`; winners `md`/`x89c4` at
  `:46-47`). They are reachable only because `variants.official_deck_ids` (`src/core/variants.py:784-818`) picks
  `techs_pok` (`assets/data/decks/pok.json:412-428`, "old default deck with both X-89s and Magen Defense Grids").
  Sweep: universe `src/audit/compliance_sweep.py:535-539`; unused reasons `_unused_reason` `:668-686`
  (`replaced by` at `:676`); classify `:985-993`.
- Objectives: they enter via `_EXTRA_CATALOG` (`compliance_sweep.py:139-146`); `inline` check
  (`:1038`, `_core_literals` `:446-456`) runs in `_classify` `:985-986` BEFORE the tested check (`:991`), and
  `C_objectives` is absent from `CARD_FILES` (`tests/rulings.py:155-164`), so `_ruling_prefixes`
  (`compliance_sweep.py:376-397`) never maps a mark to `public_objectives:*` / `secret_objectives:*`.
  Official objective tests use `@ruling("C_objectives/<slug>/<n>")` (`tests/test_objective_rulings.py:158-169`,
  `:232-242`).
- Do not add `C_objectives` to `tests/rulings.py` `CARD_FILES` unless `tests/test_ruling_coverage.py` stays green
  without new statuses; prefer a sweep-side section map.
- Generated files are regenerated, never hand-edited: `uv run python -m src.audit.compliance_sweep --write`,
  `uv run python -m src.audit.gate --write` (the orchestrator commits them once, see QUEUE notes).

## Steps

1. `src/audit/compliance_sweep.py` - a component declared superseded (`rules_hooks` superseded set) goes to the
   `not-used` bucket with reason `superseded by <winner>`, even when a deck lists it.
2. `src/audit/compliance_sweep.py` - objectives: map `C_objectives` ruling marks to `public_objectives:*` /
   `secret_objectives:*` (by section slug -> component name, the way `section_components` does for card files)
   and classify objectives as `ok` when named by a test, `untested` otherwise (they leave `inline`). Other
   categories keep today's `inline` rule.
3. `tests/test_compliance_sweep.py` - cases: `md_c1` and `x89` are `not-used` with `superseded by`;
   `public_objectives:amass_wealth` is `ok` (named by `tests/test_objective_rulings.py`); an objective with no
   test is `untested`.
4. Run both `--write` commands locally and put the new row B counts (per set, per category) in `## Result`;
   do not stage the generated files.

## Done when

- `md_c1`/`x89` leave `## Untested`; objectives are counted in ok/untested, with the untested ones listed.
- `### Anti-vacuity`: the new sweep tests fail with steps 1-2 reverted.

## QA

```bash
uv run pytest -q tests/test_compliance_sweep.py tests/test_gate.py tests/test_ruling_coverage.py
uv run python -m src.audit.compliance_sweep --write
uv run python -m src.audit.gate --write
uv run ruff check src/audit/compliance_sweep.py tests/test_compliance_sweep.py
uv run mypy src/audit/compliance_sweep.py tests/test_compliance_sweep.py
```

## Out of scope

- Writing objective tests (the director tickets the untested list), the deck data, `rules_hooks.py`.

## Result

Changed files (only these):

- `src/audit/compliance_sweep.py` — Step 1: `_unused_reason` returns `not-used` / `superseded by
  <winner>` for every key in `rules_hooks.superseded_components()` (winner = the used,
  non-superseded entry of the same card family via the existing `_replacement`; fallback reason
  `superseded by errata ...` when no winner exists in the set), and `collect` routes superseded
  keys there even when a deck lists them. Applies to `md_base`/`md_c1` (`superseded by
  technologies:md`), `x89_base`/`x89` (`superseded by technologies:x89c4`) and the declared
  `leaders:redcreuss*` (winner `leaders:crimson*`, unchanged bucket). Step 2: sweep-side
  `_objective_prefixes` maps `C_objectives/<section>` by card name (slug -> `name_key(name)`,
  like `section_components`; `C_objectives` NOT added to `CARD_FILES`, so
  `test_ruling_coverage` is untouched) into `_ruling_prefixes`, and `_classify` counts objective
  categories `ok` when a test names them, `untested` otherwise — after the dead-window check,
  before/instead of the `inline` rule. Other categories keep the inline rule.
- `tests/test_compliance_sweep.py` — new cases `test_superseded_technologies_are_not_used`,
  `test_objective_named_by_a_ruling_test_is_ok` (`public_objectives:amass_wealth`),
  `test_objective_without_a_test_is_untested` (`public_objectives:build_defenses` + no objective
  stays `inline`), parametrized over both content sets. Adjusted invariants that the new spec
  supersedes: `test_a_ruling_status_is_not_a_test` (x89/md_c1 now `not-used` superseded, still
  never `rulings_tested`), `test_review_buckets_are_listed` (expand_borders now `ok`, ff2 still
  `inline`), `test_only_the_universe_has_severity_buckets` (superseded-in-universe rows are
  `not-used`), and the ok/untested invariants exempt objective categories from the
  effect/channel requirements (inline-implemented, evaluated automatically at scoring) while
  keeping the tested-ness assertions for them.

Counts (live `collect()` before -> after; gate row B reads the same numbers):

| set | broken | untested | ok | inline | not-used | objectives |
|---|---|---|---|---|---|---|
| official before | 0 | 8 | 713 | 81 | 25 | inline 80 (40 public + 40 secret) |
| official after | 0 | 26 | 773 | 1 | 27 | public ok 31 / untested 9, secret ok 29 / untested 11 |
| pax-1.0 before | 0 | 13 | 719 | 85 | 25 | inline 80 |
| pax-1.0 after | 0 | 33 | 777 | 5 | 27 | public ok 31 / untested 9, secret ok 29 / untested 11 |

`md_c1` and `x89` left `untested` in both sets (`not-used`, `superseded by technologies:md` /
`technologies:x89c4`). Gate row B after `--write`: official `broken 0, untested 26`, PAX
`broken 0, untested 33` (before: 0/8 and 0/13). The 20 untested objectives (both sets):
`public_objectives:build_defenses, command_armada, corner, diversify, engineer_marvel,
massive_cities, master_science, raise_fleet, unify_colonies`, `secret_objectives:csl, eap, faa,
fwm, gamf, mlp, mp, mrm, mtm, ose, sai`; the other 60 objectives are `ok`.

QA (exactly the ticket's `## QA`, all run this session):

- `uv run pytest -q tests/test_compliance_sweep.py tests/test_gate.py tests/test_ruling_coverage.py`
  -> `74 passed in 55.43s`
- `uv run python -m src.audit.compliance_sweep --write` -> wrote both COMPLIANCE reports
  (official untested 26 / ok 773 / inline 1 / not-used 27; PAX 33 / 777 / 5 / 27)
- `uv run python -m src.audit.gate --write` -> wrote `docs/audit/GATE.md`, row B:
  official `broken 0, untested 26`, PAX `broken 0, untested 33`, RED
- `uv run ruff check src/audit/compliance_sweep.py tests/test_compliance_sweep.py` -> no issues
- `uv run mypy src/audit/compliance_sweep.py tests/test_compliance_sweep.py` -> success, no issues

Generated reports were restored afterwards (`git checkout -- docs/audit`, only the three files
the two `--write` runs touched) per the orchestrator note: `docs/audit/` is clean in
`git status`; the orchestrator regenerates and commits them once. Skipped checks: none.

### Anti-vacuity

Temporarily disabled Steps 1-2 in `src/audit/compliance_sweep.py` by editing only that file
(superseded branch in `_unused_reason`, superseded routing in `collect`, the `_objective_prefixes`
merge in `_ruling_prefixes`, and the objective branch in `_classify`), then ran the new tests:

```
uv run pytest -q tests/test_compliance_sweep.py::test_superseded_technologies_are_not_used \
  tests/test_compliance_sweep.py::test_objective_named_by_a_ruling_test_is_ok \
  tests/test_compliance_sweep.py::test_objective_without_a_test_is_untested
-> 6 failed
   test_superseded_technologies_are_not_used[official/pax-1.0] FAILED
   test_objective_named_by_a_ruling_test_is_ok[official/pax-1.0] FAILED
   test_objective_without_a_test_is_untested:
     AssertionError: ('public_objectives:build_defenses', 'inline',
       'implemented inline in src/core, no coverage key (HOOK-CANDIDATE)')
     assert 'inline' == 'untested'   (tests/test_compliance_sweep.py:564)
```

Restored all four hunks by editing the same file and re-ran the same three tests:
`6 passed in 10.83s`. The same reverted state also reproduced the "before" counts above
(official untested 8 / inline 81; PAX untested 13 / inline 85), confirming the after-counts are
the effect of Steps 1-2, not of the regenerated reports.

Open questions: none.
