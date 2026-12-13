---
id: T-0453
title: Compliance sweep credits PAX ruling tests in the PAX content set
status: done
owner: builder
scope: backend
created: 2026-12-13
---

## Goal

A PAX card whose PAX rulings are tested (`@pax_ruling`) counts as tested in the PAX row of the gate. Today the
sweep ignores those tests, so after per-set coverage (T-0452) PAX cards with good ruling tests would still show
as untested.

## Context

- `@pax_ruling`: `tests/test_pax_ruling_coverage.py:95-103`; marks and statuses `:399-415`; status file
  `tests/pax_rulings_status.json`; corpus `docs/rules_pax/` (`:60`).
- Sweep today: official `@ruling` marks only (`src/audit/compliance_sweep.py:300-304` -> `tests/test_ruling_coverage.py:69-80`),
  mapped through `_ruling_prefixes(registry)` (`:376-397`) and `_named_by` (`:400-413`). PAX marks feed only the
  corpus counts (`pax_corpus()` `:364-373`, report `:1291-1294`).
- A status (`covered-by-flow`, `todo`, `not-engine`) is not a test and gives no credit.
- Precedent for the mapping: `section_components(registry, stem)` for `CARD_FILES` stems
  (`tests/rulings.py:155-164`); the PAX sections live in `docs/rules_pax/C_*.md` / `F_*.md` / `R_*.md`.
- Example to prove: `explores:aw1` has `@pax_ruling` tests (`tests/test_pax_exploration.py:190-247`).

## Steps

1. `src/audit/compliance_sweep.py` - read the `@pax_ruling` marks (reuse the reader in
   `tests/test_pax_ruling_coverage.py`, do not re-parse) and map their section ids to PAX components the same way
   official marks are mapped; credit them in the PAX set only.
2. `tests/test_compliance_sweep.py` - cases: `explores:aw1` is credited in PAX by its `@pax_ruling` test; the same
   mark gives no credit in the official set; a `covered-by-flow` status alone gives no credit.
3. Run both `--write` commands locally; put the PAX row B counts before/after in `## Result`; do not stage the
   generated files.

## Done when

- PAX components named by a `@pax_ruling` test are `ok` in PAX; official counts are unchanged.
- `### Anti-vacuity`: the step-2 cases fail with step 1 reverted.

## QA

```bash
uv run pytest -q tests/test_compliance_sweep.py tests/test_pax_ruling_coverage.py tests/test_gate.py
uv run python -m src.audit.compliance_sweep --write
uv run python -m src.audit.gate --write
uv run ruff check src/audit/compliance_sweep.py tests/test_compliance_sweep.py
uv run mypy src/audit/compliance_sweep.py tests/test_compliance_sweep.py
```

## Out of scope

- Writing PAX tests; `tests/pax_rulings_status.json` edits; the per-set `@covers` rule (T-0452).

## Result

Changed files (only the ticket's scope):

- `src/audit/compliance_sweep.py` — `pax_ruling_marks()` reuses the PAX guard's own
  `marked_ids()` reader (no re-parse of test files); `_pax_ruling_prefixes()` maps a cited
  in-force PAX point to the components its guard-validated `card <category>/<id>` `src`
  tokens name, resolved through the PAX registry's own `variant_plan.id_map`
  (`bsp_abandoned_warehouses1` -> `explores:aw1`), credited only for keys the sweep lists
  (template ids such as `<color>_ps` credit nothing). `collect()` applies that map in the
  PAX content set only, folded into the existing `rulings_tested` flag; official marks,
  gaps/requires and the official set are untouched. Module docstring and the Untested
  section note updated.
- `tests/test_compliance_sweep.py` — new cases below; two pre-existing cases updated for
  the integrated reality: `dh1` is now `ok` in PAX through its `@pax_ruling` tests (flow
  credit still absent, T-0452 rule kept), and `aw1`/`frln1` plus the T-0454 explores are
  no longer untested (PAX ruling credit here; flow scenarios from the parallel T-0454).
- This ticket. Nothing committed.

Interpretation note (for the reviewer): "the component(s) a ruling id belongs to" is read
from the point's `card` src tokens, not from section-name matching. The corpus guard
requires every src token to resolve, and verified in this session every cited point's card
tokens resolve (265 distinct component keys, 0 unresolved), while exact section-name
matching mismatches 81/286 PAX sections (copy suffixes `Abandoned Warehouses (1)`, the
`Affimation` asset spelling, leader names living in the leaders table, Firmament `o`/`x`
halves). No name-substring guessing anywhere: ids only, through the registry's variant map.
A point credits only its own src-named components — `abandoned-warehouses/1` credits
`explores:aw1`, not `aw2`-`aw4`. PAX ids reuse the tirules `<stem>/<section>/<index>`
shape (311 strings collide with official marks), so PAX marks are kept in their own set
and applied only when `content_set == PAX`.

### Anti-vacuity

Temporarily disabled the production credit by editing only my own file
(`rulings_tested = _named_by(named, marks)  # ANTI-VACUITY TEMP`), ran the new/updated
cases (`-k "pax_ruling or pax_status_alone or archetype_mapping or
official_scenario_has_no_pax_flow"`): **4 failed, 2 passed**. Failures include
`test_pax_ruling_point_credits_only_its_own_component`,
`test_pax_ruling_mark_gives_no_credit_in_the_official_set`, the `dh1` flow-credit case and
`test_archetype_mapping_names_real_tests_and_existing_ids` at
`assert row.rulings_tested, cid  # AssertionError: aw1`. The 2 passing are by nature
negative/reader checks (marks equality; covered-by-flow gives no credit). Change restored;
the same selection then passed (10 passed).

### Before / after (gate row B)

Session-start baseline (before T-0454's flow file landed, before this change): official
broken 0, untested 26, ok 773; PAX broken 0, untested 36, ok 774.

Isolated for this ticket (T-0454 flow file present in the tree, credit disabled vs enabled,
via `collect()` and `compliance_sweep --write` + `gate --write`):

- Official: broken 0, untested 20 -> broken 0, untested 20 (**unchanged by T-0453**).
- PAX: broken 0, untested 23, ok 787 -> broken 0, untested 10, ok 800.
  Flipped by `@pax_ruling` credit (13): `action_cards:dh1`, `action_cards:overrule`,
  `action_cards:salvage`, `public_objectives:command_armada`, `public_objectives:diversify`,
  `public_objectives:engineer_marvel`, `public_objectives:master_science`,
  `public_objectives:raise_fleet`, `secret_objectives:fwm`, `secret_objectives:gamf`,
  `secret_objectives:mlp`, `secret_objectives:mtm`, `secret_objectives:sai`.

Gate row B after: `broken 0, untested 20 | broken 0, untested 10`.

`docs/audit` was regenerated locally for these counts, then restored from a pre-run file
backup (not `git checkout`, which would have wiped the parallel T-0454 builder's generated
compliance files in the same tree); its two modified compliance files remain theirs.
Nothing generated is staged by this ticket.

### QA

- `uv run pytest -q tests/test_compliance_sweep.py tests/test_pax_ruling_coverage.py
  tests/test_gate.py` — **78 passed** (first run: 3 failed on the pre-T-0453 `dh1`
  premise and on explores T-0454 had just flow-credited; both cases updated above, then green).
- `uv run python -m src.audit.compliance_sweep --write` — wrote both reports (row B above);
  restored afterwards as described.
- `uv run python -m src.audit.gate --write` — wrote `GATE.md`, row B
  `broken 0, untested 20 | broken 0, untested 10`; restored afterwards.
- `uv run ruff check src/audit/compliance_sweep.py tests/test_compliance_sweep.py` — no issues.
- `uv run mypy src/audit/compliance_sweep.py tests/test_compliance_sweep.py` — no issues.

Skipped: none of the ticket's QA. Open questions: none.
