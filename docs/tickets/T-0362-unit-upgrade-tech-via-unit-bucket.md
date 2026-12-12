---
id: T-0362
title: Row B: unit-upgrade technologies classified through their unit (cr2, cv2, dd2, dn2, pds2)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Unit-upgrade technologies stop showing as untested when the upgraded unit itself is tested, the same way
the sweep already treats the reverse direction.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave1_b_untested.md` (classification of all 332 row-B offenders) and its "Proposed fix slices" `:374-380`.
- Rule: a test may cite a ruling only after its body asserts every clause of that ruling (body-check);
  `(a)` rows are suspects - verify each before marking. Guard `tests/test_ruling_coverage.py`; sweep
  `src/audit/compliance_sweep.py`; gate row B `uv run python -m src.audit.gate --write`.
- `tests/rulings_status.json` edits for points this ticket proves: list the point ids in `## Result`; the
  orchestrator applies the deletions at commit time (shared file, many tickets).
- Rows: `technologies:cr2/cv2/dd2/dn2/pds2` (both sets, class (d)). Choose: teach `_via_unit_reason`
  (`src/audit/compliance_sweep.py:818-839`) the inverse case, or add `@ruling` unit-upgrade tests citing
  `C_units` sections in `tests/rulings_general/test_rulings_units.py`. Prefer the sweep fix only if the unit's
  own tests really assert the upgraded stats; else write the tests. Run after T-0358 (same sweep file).

## Steps

1. `src/audit/compliance_sweep.py` and/or `tests/rulings_general/test_rulings_units.py` as decided; record
   the choice and why in `## Result`.

## Done when

- The five rows leave `untested` with real evidence.

## QA

```bash
uv run pytest -q tests/test_compliance_sweep.py tests/rulings_general/test_rulings_units.py tests/test_ruling_coverage.py
uv run ruff check src/audit/compliance_sweep.py tests/rulings_general/test_rulings_units.py
uv run mypy src/audit/compliance_sweep.py
```

## Out of scope

- Other rows.

## Result

Choice: both halves. The sweep fix alone would have credited the tests in
`tests/rulings_general/test_rulings_tech.py`, which assert the upgraded stats only for Cruiser II
(combat/move) and the Destroyer II id - not enough evidence for all five rows. The new ruling
tests assert the printed attributes/abilities of cr2, cv2, dd2, dn2 and pds2 on the resolved II
units (including Dreadnought II's Direct Hit immunity through `_direct_hit_immune`), and the
sweep then lists each technology through its unit. `C_units` has no ruling points for
cruiser/carrier/destroyer/dreadnought/pds (empty sections), so the tests cite
`R_unit_upgrades/rules-reference/1` and `/4` instead; both points already had tests elsewhere and
have no entry in `tests/rulings_status.json`, so there is nothing for the orchestrator to delete.

Changed files:

- `src/audit/compliance_sweep.py` — `_via_unit_reason` gains the inverse technology branch
  (`_via_unit_technology_reason`, `_UNIT_UPGRADE_RULING`): a technology is via-unit only when it
  is untested, reaches the player solely through the `rule` channel, is in the engine keys, is a
  `UNITUPGRADE` technology, a ruling test cites `R_unit_upgrades/rules-reference/4`, and a generic
  (faction-less) II unit with a real I->II link requires it. This keeps War Sun (no I unit),
  Infantry II / Space Dock II (auto/offer/mod mechanics), Fighter II (inline) and already-tested
  faction upgrades in their own buckets. The module docstring's via-unit bullet documents the
  inverse case.
- `tests/rulings_general/test_rulings_units.py` — `test_generic_ii_upgrades_replace_the_i_unit_attributes`
  (cites `R_unit_upgrades/rules-reference/1` + `/4`; asserts numeral/name pairing, printed card
  text, and the resolved II unit's cost/combat/move/capacity/AFB/sustain/bombardment/Direct Hit
  immunity/space-cannon attributes against the I unit) and
  `test_unit_upgrade_technology_is_classified_through_its_unit` (the sweep bucket plus the
  ws/inf2/tested/mark-less boundaries; housed here because the ticket owns only this test file).

Effect (verified by a before/after `collect()` diff over both content sets): exactly
`technologies:cr2/cv2/dd2/dn2/pds2` move `untested -> via-unit` in official and pax-1.0; no other
row changes severity.

### QA

- `uv run pytest -q tests/test_compliance_sweep.py tests/rulings_general/test_rulings_units.py tests/test_ruling_coverage.py`
  — first combined run: 31 passed, 32 ERRORs in the sweep module fixture; rerun (and the final
  run after the ruff fixes): **63 passed**. The single previously-erroring test passes alone.
- `uv run ruff check src/audit/compliance_sweep.py tests/rulings_general/test_rulings_units.py`
  — clean (after wrapping six E501 lines in the new tests).
- `uv run mypy src/audit/compliance_sweep.py` — clean.

Skipped: gate `--write` (explicitly out of scope for this ticket), full suite, frontend QA
(backend-only change). No `tests/rulings_status.json` deletions to apply (see above).

### Anti-vacuity

Temporarily reverted the production change only (early `return None` inserted at the top of
`_via_unit_technology_reason` in `src/audit/compliance_sweep.py`, via edit; no git commands),
then ran `uv run pytest -q tests/rulings_general/test_rulings_units.py -k "generic_ii or classified_through"`:

- `test_unit_upgrade_technology_is_classified_through_its_unit` FAILED:
  `AssertionError: assert None == 'unit upgrade implemented through its unit (\`cruiser2\`)'`
  at `tests/rulings_general/test_rulings_units.py:426`.
- `test_generic_ii_upgrades_replace_the_i_unit_attributes` still passed, as expected: it asserts
  the unit data itself, which the revert does not touch - it is the evidence, the sweep test is
  the bucket proof.

Restored the hunk (removed the temporary line) and reran: both tests pass, and the full ticket
QA above is green (63 passed).

### Attempt 2

Reviewer SHOULD_FIX accepted: the attempt-1 branch keyed only on the shared mark
`R_unit_upgrades/rules-reference/4`, which pre-exists in
`tests/rulings_general/test_rulings_tech.py::test_a_unit_upgrade_covers_the_unit_on_the_faction_sheet`
(asserts only Cruiser II combat/move + Destroyer II id), so deleting the new evidence test would
have left all five rows via-unit. Fixed with option (b) - per-unit naming:

- Evidence split into five per-unit tests, each citing `R_unit_upgrades/rules-reference/1` + `/4`
  and asserting its own unit's printed attributes via a shared `_ii_upgrade_pair` helper:
  `test_cruiser_ii_upgrade_replaces_i_attributes`, `test_carrier_ii_...`, `test_destroyer_ii_...`,
  `test_dreadnought_ii_...`, `test_pds_ii_...` (the combined `test_generic_ii_...` test is gone).
- `src/audit/compliance_sweep.py`: new cached `ruling_mark_tests()` (the guard's
  `marked_ids()` with test names); `collect()` passes the test names citing
  `_UNIT_UPGRADE_RULING` as `evidence_tests`; `_via_unit_technology_reason` credits a row only
  when a citing test's name contains the upgraded unit's stem as a `_`-separated word
  (e.g. `cruiser` in `test_cruiser_ii_...`). The sweep bucket test now also asserts the
  discriminating controls: the old `test_rulings_tech` test name credits none of the five rows,
  and a cruiser-only evidence test does not credit Carrier II.
- NIT done: the `test_rulings_units.py` module docstring now mentions the `R_unit_upgrades`
  cites alongside `C_units.md`.

Proof (both runs via `collect()` on both content sets, quote-verbatim severities):

- Evidence names removed (the five tests temporarily renamed to
  `test_ii_upgrade_attributes_a`..`_e`, still citing `/4`): all five rows fall back to
  `untested` in official and pax-1.0 -
  `{'technologies:cr2': 'untested', 'technologies:cv2': 'untested', 'technologies:dd2': 'untested', 'technologies:dn2': 'untested', 'technologies:pds2': 'untested'}`.
- Names restored: all five rows are `via-unit` again in both sets, and the diff against the
  pre-T-0362 snapshot is exactly those five keys per set — no other row changes severity.

QA (attempt 2): `uv run pytest -q tests/rulings_general/test_rulings_units.py tests/test_compliance_sweep.py tests/test_ruling_coverage.py`
— **67 passed**; `uv run ruff check src/audit/compliance_sweep.py tests/rulings_general/test_rulings_units.py`
— clean; `uv run mypy src/audit/compliance_sweep.py tests/rulings_general/test_rulings_units.py`
— clean ("Success: no issues found in 2 source files").
