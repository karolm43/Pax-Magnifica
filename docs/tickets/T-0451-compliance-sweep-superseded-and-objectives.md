---
id: T-0451
title: Compliance sweep drops superseded technologies and credits objective tests
status: open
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
