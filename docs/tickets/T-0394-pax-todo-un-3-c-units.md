---
id: T-0394
title: PAX rulings W3-UN-3: C_units viper-ex-23 ... viper-hollow get tests (4 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_units.md`, headings `viper-ex-23` ... `viper-hollow`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 4 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-UN-3 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_units/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_units.md` and the card text in `assets/data/**`;
  look for a test that already asserts EVERY clause (about 17 % are expected to exist under another name -
  body-check before citing, never cite a near miss); otherwise write the smallest test through the real core
  path on the PAX content set (`variants.PAX`). An official-set proof alone is not enough for a PAX point.
- No engine path to prove: propose `not-engine` with a reason in `## Result`.
- A test that fails because the code is wrong: fix the code only if the fix is local to that component's hook
  and the rule text is unambiguous (name the file in `## Result`); otherwise mark the test
  `xfail(strict=True, reason=...)` and list it under `### Findings` for the director. Never weaken an assertion.
- `tests/pax_rulings_status.json` is shared by 33 tickets: do NOT edit it. List every point you proved
  (id -> test) in `## Result`; the orchestrator deletes those `todo` entries at commit time, then runs the guard.
- Depends on: T-0392 (same file).

## Steps

1. `tests/test_pax_unit_upgrades.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_unit_upgrades.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_unit_upgrades.py
uv run mypy tests/test_pax_unit_upgrades.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount before work: 4 `todo` points in the range `C_units/viper-ex-23` ... `C_units/viper-hollow`
(`viper-ex-23/1`, `viper-ex-23/2`, `viper-hollow/1`, `viper-hollow/2`; none moved since the report).
All 4 are now cited by a new body-checked `@pax_ruling` test in `tests/test_pax_unit_upgrades.py` on
the PAX registry (`variants.PAX`), through the real core path. No production code change, no
`covered-by-flow` / `not-engine` proposals, no findings / xfails - every point already holds in the
engine. The status file was NOT edited (orchestrator deletes these 4 `todo` entries at commit);
id -> test below.

Body-check note: the pre-existing Viper tests in `tests/test_pax_capture.py` (F_firmament points)
prove the DEPLOY accept path and the coexisting-mech flip gain, but none asserts the DEPLOY offer's
optionality / empty-reserve gate (point 1 here), the post-flip absence of DEPLOY (point 2), or the
non-coexisting mech at the flip (point 4) - so all four points got new tests rather than proposals.

| Point id | Test (all in `tests/test_pax_unit_upgrades.py`) | New/existing | Notes |
|---|---|---|---|
| `C_units/viper-ex-23/1` | `test_pax_viper_deploy_is_optional_and_from_reinforcements` | new | End-of-status DEPLOY via `turn_flow.next_round`: offer is non-mandatory, declining places nothing; accepting places 1 mech (reinforcements 3 -> 2) while a pre-existing board mech stays at home; with all 4 mechs deployed (reserve 0) no offer opens. |
| `C_units/viper-ex-23/2` | `test_pax_after_flip_viper_hollow_has_no_deploy` | new | PAX Firmament mech ability contains `DEPLOY:` and a clone probe gets the offer; after the real Puppets flip the faction is Obsidian, the resolved mech is Viper Hollow with no `DEPLOY` in its text, and end-of-status opens no Viper offer and places nothing. |
| `C_units/viper-hollow/1` | `test_pax_viper_hollow_mech_is_a_ground_force` | new | Obsidian mech resolves as base type `mech`; `ship_roles.ground_types` counts it, `_ground_in_zone` returns it alone, and it defends a PDS (`exposed_structures == {}`) as a coexisting ground force on p2's planet. |
| `C_units/viper-hollow/2` | `test_pax_viper_hollow_non_coexisting_mech_does_nothing_at_flip` | new | One real flip with three mechs (asserted via `coexistence.is_coexisting` beforehand): the coexisting mech's planet is gained/readied with the former controller coexisting; the mech on the player's own planet and the mech on an unowned planet are untouched (control, exhaustion, no new coexistence), and exactly one Viper Hollow gain is noted. |

### Anti-vacuity

Test-only change (no production hunk to revert), so the production paths were disabled temporarily
with the edit tool, the named tests run, and the hunks restored exactly (`git diff` on both files
empty afterwards, verified):

- `_viper_deploy_ready` early `return False` in `src/core/hooks/factions/firmament.py` ->
  `test_pax_viper_deploy_is_optional_and_from_reinforcements` and
  `test_pax_after_flip_viper_hollow_has_no_deploy` FAILED (the latter at its positive-control
  `assert _fm_offers(probe, "p1", "Viper EX-23: DEPLOY")`, got `[]`); restored, green again.
- `_hollow_take` early `return []` in `src/core/hooks/factions/firmament.py` ->
  `test_pax_viper_hollow_non_coexisting_mech_does_nothing_at_flip` FAILED at
  `assert done.systems[FM_LODOR].planet_owners["lodor"] == "p1"` (got `'p2'`); restored, green again.
- `_has_ground_forces` in `src/core/coexistence.py` temporarily excluding `mech` ->
  `test_pax_viper_hollow_mech_is_a_ground_force` FAILED at
  `assert coexistence.exposed_structures(system, JORD, "p1") == {}` (got `{'pds': 1}`); restored,
  green again (4 viper tests passed).

### Findings

None. No code was wrong on the PAX set for any of the 4 points; no `xfail(strict=True)` tests, no
`not-engine` or `covered-by-flow` proposals.

### QA

- `uv run pytest -q tests/test_pax_unit_upgrades.py tests/test_pax_ruling_coverage.py` ->
  **83 passed, 1 xfailed** (the pre-existing T-0391 Lazax xfail). The coverage guard is already
  green with the new citations in place; after the orchestrator deletes the 4 `todo` entries from
  `tests/pax_rulings_status.json` it must be re-run (citations alone satisfy it).
- `uv run ruff check tests/test_pax_unit_upgrades.py` -> no issues.
- `uv run mypy tests/test_pax_unit_upgrades.py` -> no issues.

Changed files: `tests/test_pax_unit_upgrades.py` (new T-0394 section, tests only), this ticket.
Skipped: none of the ticket QA commands. `tests/pax_rulings_status.json` untouched per instructions.
