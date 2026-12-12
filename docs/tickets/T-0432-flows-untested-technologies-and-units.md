---
id: T-0432
title: API flow scenarios for untested technologies and unit upgrades
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every technology (7) and unit upgrade (8) the gate lists as "untested" is shown working in a real flow: an
offered ability is offered and used at its moment; a passive one changes the outcome it should (cost, capacity,
combat, production, move) in a scenario driven through the API.

## Context

- List: `uv run python -m src.audit.compliance_sweep` -> `## Untested` -> `### technologies`, `### units`, both
  content sets. Official today - technologies: bs (Bio-Stims), dxa (Dacxive Animators), inf2 (Infantry II),
  md_c1 (Magen Defense Grid Ω), sd2 (Space Dock II), ws (War Sun), x89 (X-89 Bacterial Weapon Ω); units:
  argent_destroyer2, crimson_destroyer2, l1z1x_dreadnought2, mahact_infantry2, muaat_warsun2, naalu_fighter2,
  nomad_flagship2, sardakk_dreadnought2.
- Patterns: `tests/factions/test_flows_generic_tech.py` (T-0308) for technologies; faction unit upgrades can live
  in the faction's own `tests/factions/test_flows_<faction>.py` or one new file. Keys:
  `@covers("technologies:<id>")`, `@covers("units:<id>")` - confirm the prefixes in `src/audit/compliance_sweep.py`.
- Known open item: Space Dock II text vs corpus (`space-dock-ii/1` strict xfail, "eight" per T-0417) - assert the
  card text from `assets/`, keep that xfail as is.
- Numbers from `assets/` via the registry; rules `docs/rules/R<NN>.md` for the matching section.
- Failures: strict xfail with reason, no `src/` change, list in `## Result`.

## Steps

1. `tests/factions/test_flows_generic_tech.py` - the 7 technologies.
2. `+tests/factions/test_flows_unit_upgrades.py` - the 8 unit upgrades (official + PAX ids).
3. Re-run sweep and gate with `--write`; counts in `## Result`.

## Done when

- Both categories leave `## Untested` in both sets, or each leftover has a strict xfail in `## Result`.

## QA

```bash
uv run pytest -q tests/factions/test_flows_generic_tech.py tests/factions/test_flows_unit_upgrades.py tests/factions/test_flow_coverage.py tests/test_activity.py
uv run python -m src.audit.compliance_sweep --write
uv run python -m src.audit.gate --write
uv run ruff check tests/factions
uv run mypy tests/factions/test_flows_generic_tech.py tests/factions/test_flows_unit_upgrades.py
```

## Out of scope

- `src/` changes; T-0429..T-0431 categories.

## Result

Changed files (mine only; no `src/` change):
- `tests/factions/test_flows_generic_tech.py` - scenarios for bs, dxa, inf2, sd2, ws,
  md (official ΩΩ and PAX), x89c4 (PAX prevention and official ΩΩ doubling/exhaust), plus
  the two strict xfails below.
- `tests/factions/test_flows_unit_upgrades.py` (new) - scenarios for all 8 unit upgrades,
  with PAX variants where the texts differ.
- `docs/tickets/T-0432-...md` - this Result.

Per-set coverage after the reviewer's content-set note (ids existing in both sets with
different asset texts get a scenario in each set, same `@covers` key):
- Technologies: dxa, inf2, sd2, md, x89c4 have one scenario per set asserting that set's
  text (dxa PAX replaces destroyed infantry; inf2 PAX captured placement `infantry_1`
  fields; sd2 PAX limit res+5 vs official res+4; md official ΩΩ structure hit vs PAX
  shield-unit hits; x89c4 PAX prevention offer vs official ΩΩ doubled hits + planet
  exhausted). bs and ws have identical texts in both sets - one scenario each.
- Units: l1z1x_dreadnought2 (official Direct Hit immunity + PAX invasion ready clause),
  mahact_infantry2 (official destroyed pick + PAX captured return), muaat_warsun2
  (official shield-strip bombardment + PAX supernova offer) have one scenario per set.
  argent_destroyer2, crimson_destroyer2, naalu_fighter2, nomad_flagship2 and
  sardakk_dreadnought2 have identical texts in both sets - one scenario each.

Findings for the director (strict xfails, no `src/` change made):
- `test_magen_omega_literal_card_offers_a_hit` - `technologies:md_c1` (Ω) is superseded by
  `md` (ΩΩ) in the research pool (`generic_pool` picks codex4); owning the literal `md_c1`
  id offers no hit (verified: no hook covers `technologies:md_c1`). The sweep still lists
  it untested (official), which is the correct leftover for the xfail.
- `test_x89_omega_literal_card_destroys_infantry_after_bombardment` - `technologies:x89`
  (Ω) likewise superseded by `x89c4` (ΩΩ); the literal id has no bombardment clause
  (verified against the live flow: bombardment hits assign, no offer, infantry remains).
  Sweep leftover (official), correct per the xfail.
- Note from debugging the ΩΩ exhaust scenario: God-Mode `ground(owner=True)` sets
  `planet_owners` but not the stale `controlled_planets` list the exhaust hook reads, so
  the test appends the planet explicitly (commented in the test). Real gameplay gains
  update the list, so this is a setup artifact, not an engine bug.

`test_flow_coverage.py`: not edited by me. T-0430 (committed `e8eae121`) already carries
the literal ids for this ticket's scenarios (bs, dxa, inf2, md, sd2, ws, x89c4 and the
8 unit upgrades, lines 163-177) - verified against every `@covers` in my two files, so no
further hunk is needed; final QA re-run below includes the guard outright.

Sweep/gate counts (`--write` run locally, then `git checkout -- docs/audit` per Block 73):
- Official: technologies untested 7 -> 2 (only md_c1, x89 - the xfails above), units 8 -> 0.
- PAX: technologies 7 -> 0, units 8 -> 0.
- Gate row B remaining untested are other tickets' categories (explores, planets, relics,
  generic cards, action cards, agendas).

### Anti-vacuity

Test-only ticket (no production change to revert); proven by sabotaging my own setups,
running, restoring, re-running green:
- `test_war_sun_technology_unlocks_war_sun_production` without `ws` in technologies:
  FAILED - `/tactical/produce: {"detail": "You cannot produce a war sun without owning the
  war sun unit upgrade."}`. Restored: passed.
- `test_space_dock_two_production_is_resources_plus_four` without `sd2`:
  FAILED - `/tactical/produce: {"detail": "Production limit exceeded: 5 units > PRODUCTION
  3 left."}`. Restored: passed.
- `test_hybrid_crystal_fighter_two_moves_without_transport` without `hcf2`:
  FAILED - `/tactical/move: {"detail": "Unit fighter has no move value ..."}`. Restored:
  passed.

QA (real runs this session):
- `uv run pytest -q tests/factions/test_flows_generic_tech.py tests/factions/test_flows_unit_upgrades.py tests/factions/test_flow_coverage.py tests/test_activity.py`
  -> 167 passed, 2 xfailed.
- After T-0430 committed (`e8eae121`): `uv run pytest -q tests/factions/test_flow_coverage.py tests/factions/test_flows_generic_tech.py tests/factions/test_flows_unit_upgrades.py`
  -> 27 passed, 2 xfailed.
- `uv run python -m src.audit.compliance_sweep --write` and `uv run python -m src.audit.gate --write`
  -> counts above; generated `docs/audit/**` then restored with `git checkout`.
- `uv run ruff check tests/factions/test_flows_generic_tech.py tests/factions/test_flows_unit_upgrades.py`
  -> no issues.
- `uv run mypy tests/factions/test_flows_generic_tech.py tests/factions/test_flows_unit_upgrades.py`
  -> success.

Skipped: full suite (ticket QA is the targeted batch above; counts verified via sweep/gate).
Open questions: none.

### Attempt 2

Reviewer CHANGES_REQUESTED rework (split verified correct; findings below supersede the
Attempt 1 wording on the xfails):
- SHOULD_FIX Magen: the PAX and official scenarios now distinguish the two wordings with
  the same defender count. Official ΩΩ uses a space dock (a structure; registry
  `planetary_shield=False` for spacedock) and asserts the single `target` field - exactly
  one hit from structure presence. PAX uses two PDS (shield units) and asserts
  `target_1` + `target_2`, both hits landing (3 -> 1 defenders before any roll).
- NIT Bio-Stims: `targets == ["tech:pi"]` exact (was `in`), plus Activity assertions
  (`tech_exhausted` bs / `tech_readied` pi facts for `me` from `/history/activity`).
- NIT PAX Dacxive: at offer time asserts combat not DONE, defender infantry still > 0, and
  my landed infantry < 3 (destruction trigger mid-combat, not the win).
- NIT PAX X-89: exact reduction - `after == before - ceil(before/2)` (was `<`).
- NIT Direct Hit immunity: control half added - same setup without `sdn2` asserts dh1 IS
  playable; with `sdn2` it is not.
- xfails reworded: md_c1/x89 are superseded by codex4 md/x89c4 and excluded from
  `technology.generic_pool`; reason now reads "sweep should exclude superseded ids
  (src/audit, out of scope)" - an accounting artifact for the director, not an engine bug.
  The strict-xfail tests stay (they document the sweep leftover).

Anti-vacuity (Attempt 2 assertions, sabotage in my own files only):
- PAX Magen with `{"pds": 1}` instead of 2: FAILED - `assert ['target_1'] ==
  ['target_1', 'target_2']`. Restored: passed.
- Bio-Stims with a second exhausted technology (`gd`): FAILED - `assert ['tech:pi',
  'tech:gd'] == ['tech:pi']`. Restored: passed.

QA (real runs):
- `uv run pytest -q tests/factions/test_flows_generic_tech.py tests/factions/test_flows_unit_upgrades.py tests/factions/test_flow_coverage.py tests/test_compliance_sweep.py`
  -> 72 passed, 2 xfailed.
- `uv run ruff check tests/factions/test_flows_generic_tech.py tests/factions/test_flows_unit_upgrades.py`
  -> no issues.
- `uv run mypy tests/factions/test_flows_generic_tech.py tests/factions/test_flows_unit_upgrades.py`
  -> success.

Skipped: sweep/gate regeneration (counts unchanged by these assertion-only edits; the two
superseded ids remain the official tech leftovers, now filed as the sweep-exclusion
finding above). No `src/` change, no commit.
