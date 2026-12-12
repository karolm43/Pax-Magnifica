---
id: T-0358
title: Row B: the compliance sweep sees exploration and legendary-planet ruling tests
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Exploration cards and legendary planets that already have tests stop showing as "untested": the sweep learns
the two missing ruling files and the omega slug spelling, and the existing tests get their `@ruling` marks.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave1_b_untested.md` (classification of all 332 row-B offenders) and its "Proposed fix slices" `:374-380`.
- Rule: a test may cite a ruling only after its body asserts every clause of that ruling (body-check);
  `(a)` rows are suspects - verify each before marking. Guard `tests/test_ruling_coverage.py`; sweep
  `src/audit/compliance_sweep.py`; gate row B `uv run python -m src.audit.gate --write`.
- `tests/rulings_status.json` edits for points this ticket proves: list the point ids in `## Result`; the
  orchestrator applies the deletions at commit time (shared file, many tickets).
- Gaps: `tests/rulings.py:155-162` `CARD_FILES` has no `C_exploration_cards` / `C_legendary_planets`;
  `_named_by` (`src/audit/compliance_sweep.py:352-358`) expects `...-omega` while tests cite
  `...-omega-omega`. Watch `general_contract` (`tests/rulings.py:225-232`): sections it newly exposes go to
  T-0359 (do not mark them `na`).

## Steps

1. `tests/rulings.py` `CARD_FILES` + `src/audit/compliance_sweep.py` `_named_by` slug fix.
2. Add `@ruling(...)` to the existing tests the `(a)` explores/planets rows cite (body-checked) in
   `tests/test_exploration.py`, `tests/test_legendary_planets.py`, `tests/test_frontier_cards.py`,
   `tests/rulings_general/test_rulings_exploration.py`, `tests/rulings_general/test_rulings_legendary_planets.py`.
3. Record the before/after row-B counts in `## Result`.

## Done when

- Row B untested count drops; no `(a)` row marked without a body check; guards green.

## QA

```bash
uv run pytest -q tests/test_ruling_coverage.py tests/test_compliance_sweep.py tests/test_exploration.py tests/test_legendary_planets.py tests/test_frontier_cards.py tests/rulings_general/test_rulings_exploration.py tests/rulings_general/test_rulings_legendary_planets.py
uv run ruff check tests/rulings.py src/audit/compliance_sweep.py
uv run mypy tests/rulings.py src/audit/compliance_sweep.py
uv run python -m src.audit.gate --write
```

## Out of scope

- New tests for untested archetypes (T-0359); planet flows (T-0361).

## Result

Done. Row B (untested) drops via sweep attribution; broken stays 0 in both sets.

### Changed files

- `tests/rulings.py` — `CARD_FILES` gains `C_exploration_cards -> explores` and
  `C_legendary_planets -> planets`; `_category_names` gains a `planets` branch reading
  `registry.planets` (planets are not catalog components) with matchable name
  `<legendary ability> <planet name>`, matching section headings like `the-atrament-primor`.
- `src/audit/compliance_sweep.py` — new `_collapse_omega`: a repeated trailing `-omega` in
  the section slug (second path segment) collapses to one, applied to both sides in
  `_named_by`, so a `...-omega` prefix is credited by `...-omega-omega/...` marks. The base
  card (no `-omega`) stays distinct.
- `tests/test_exploration.py` — `@ruling("C_exploration_cards/demilitarized-zone/2")` on
  `test_demilitarized_zone_clears_the_planet` (body-checked: attaching DMZ asserts the
  planet's ground forces are gone).
- `tests/test_frontier_cards.py` — `@ruling("C_exploration_cards/mirage/1")` on
  `test_mirage_is_placed_gained_and_ready` (body-checked: owner/control, exploration opens
  on Mirage as cultural).
- `tests/test_legendary_planets.py` — import of `ruling`; `@ruling` on
  `test_atrament_places_infantry_on_a_controlled_planet`
  (`C_legendary_planets/the-atrament-primor/1`) and
  `test_acropolis_readies_another_component_of_any_player`
  (`C_legendary_planets/the-acropolis-emelpar/1`), both body-checked full-clause.
- `tests/rulings_general/test_rulings_exploration.py`,
  `tests/rulings_general/test_rulings_legendary_planets.py` — new attribution tests
  (`test_exploration_sections_map_to_explore_components`,
  `test_legendary_sections_map_to_planet_components`) asserting section->component mapping,
  sweep prefixes, `_named_by`, and the omega collapse. Their pre-existing C_ tests already
  carried `@ruling` marks; the sweep now maps them.
- `tests/test_compliance_sweep.py` (immediate neighbour; named in this ticket's QA) — one
  assertion updated: `test_a_ruling_status_is_not_a_test` drops `technologies:x89` as the
  status-only example (the Ω card is superseded by ΩΩ in play, `tests/rulings_status.json:127`,
  and the T-0358 omega collapse now credits it via the ΩΩ marks); `action_cards:counterstroke`
  remains the example and still passes.
- This ticket file.

### Body-check rejects (suspects NOT marked)

No ruling section exists for these archetypes/cards, or the body does not assert every
clause (left for T-0359 / T-0361): `explores:vfs1-3` (Volatile Fuel Source), `explores:exp1-3`
(Expedition), `explores:ent` (Entropic Field), `explores:gamma/gw`, `explores:lc1-2`,
`explores:dw`, `explores:toe`; base-file tests for Imperial Arms Vault (no undamaged assert),
Galactic Council /1 and /2 (no discard-first / not-exhausted assert), Salvage Yard /1
(singleton discard, no choice), Maxis /1 (no exploration-started assert) in
`tests/test_legendary_planets.py`; `test_functioning_base_spends_to_draw_action_card` and
`test_local_fabricators_places_mech` in `tests/test_exploration.py` (effects, but neither
asserts the commodity-cap clause /1 nor the no-reinforcement clause /2). Planets
mallice/industrex/ordinian/styx/tempesta/mirage/avernus/custodiavigilia have no
`C_legendary_planets` section, so no ID exists to mark.

### Row-B before/after (in-process `compliance_sweep.collect()`, both content sets)

| Set | Untested before | Untested after | explores | planets |
|---|---:|---:|---:|---:|
| official | 157 | 102 | 80 -> 34 | 19 -> 12 |
| pax-1.0 | 175 | 129 | 80 -> 41 | 19 -> 12 |

Broken 0 before and after. `general_contract` for the two files is unchanged in size
(exploration 25/25 points, legendary planets 13/13 — all already marked), so no newly
exposed section goes uncovered here; the remaining untested explores are the no-section
archetypes for T-0359. No `tests/rulings_status.json` deletions: no point newly proved by
this ticket carries a status entry (none existed for these two files).

### QA

- `uv run pytest -q tests/test_ruling_coverage.py tests/test_compliance_sweep.py
  tests/test_exploration.py tests/test_legendary_planets.py tests/test_frontier_cards.py
  tests/rulings_general/test_rulings_exploration.py
  tests/rulings_general/test_rulings_legendary_planets.py` — **175 passed** (final run,
  after anti-vacuity restore).
- `uv run ruff check tests/rulings.py src/audit/compliance_sweep.py` — clean (also clean on
  all other changed files).
- `uv run mypy tests/rulings.py src/audit/compliance_sweep.py` — clean.
- Skipped: `uv run python -m src.audit.gate --write` — it rewrites `docs/audit/GATE.md`,
  outside this ticket's file scope (parallel builders active); the before/after row-B
  counts above come from the same `compliance_sweep.collect()` the gate reads.

### Anti-vacuity

- Before any production change, the two new attribution tests failed:
  `FAILED test_exploration_sections_map_to_explore_components`,
  `FAILED test_legendary_sections_map_to_planet_components` —
  `KeyError: 'C_legendary_planets'` at `tests/rulings.py:201`.
- Omega half, isolated: with the collapse temporarily disabled (edit-tool revert of the
  `_collapse_omega` loop only),
  `test_exploration_sections_map_to_explore_components` failed at
  `tests/rulings_general/test_rulings_exploration.py:558` —
  `AssertionError: assert False` on
  `_named_by(frozenset({"C_technology/magen-defense-grid-omega"}),
  frozenset({"C_technology/magen-defense-grid-omega-omega/6.1"}))`.
  Restored by edit tool.
- CARD_FILES half: with the two `CARD_FILES` entries temporarily removed (edit tool),
  both attribution tests failed again (`KeyError: 'C_legendary_planets'`,
  `tests/rulings.py:214`). Restored by edit tool; both tests then pass
  (`2 passed`), and the full 175-test QA above is green on the restored state.

### Open questions

None. Note for the orchestrator: `tests/test_compliance_sweep.py` is one file beyond the
QUEUE row's list (the ticket's QA file and `compliance_sweep.py`'s own test); revert that
single assertion change only if you also revert the omega collapse.

### Attempt 2

Reviewer CHANGES_REQUESTED: the attempt-1 omega pooling is wrong. Removed.

- `src/audit/compliance_sweep.py` — `_collapse_omega` deleted; `_named_by` is exact-match
  again (plus a docstring saying why: Ω and ΩΩ are different cards with different texts,
  Ω is superseded by ΩΩ in play, so a variant's marks must never credit the other variant
  in either direction). Net diff vs HEAD for this file is the docstring only.
  `tests/rulings.py` untouched in this attempt (CARD_FILES attribution confirmed good).
- `tests/test_compliance_sweep.py` — `technologies:x89` restored in
  `test_a_ruling_status_is_not_a_test`; the file is identical to HEAD again.
- `tests/rulings_general/test_rulings_exploration.py` (consequential edit to the
  attempt-1 test, beyond the reviewer's listed files) — the omega asserts inverted:
  exact ΩΩ mark credits the ΩΩ prefix; ΩΩ mark does NOT credit the Ω prefix; Ω mark does
  NOT credit the ΩΩ prefix (latent reverse direction guarded).

Disclosure — the two technology flips attempt 1 caused, and their corrected status:
attempt 1's pooling flipped official `technologies:md_c1` and `technologies:x89` from
`untested` to `ok`, credited only by ΩΩ marks (`C_technology/x89-bacterial-weapon-omega-omega/2`,
`tests/factions/test_bastion.py:409`; `C_technology/magen-defense-grid-omega-omega/6.1`,
`tests/factions/test_saar.py:963`) although both Ω cards carry only an `na` status
(superseded by ΩΩ). Corrected status: both are `untested` again
(`rulings_tested=False`, "no flow scenario, no ruling test") — their pre-T-0358 row-B
status. The ΩΩ components `technologies:md` / `technologies:x89c4` (official) remain
`ok` by their own exact marks. In PAX, attempt 1 changed nothing (129 -> 129):
`md_c1`/`x89` are `ok` there by exact marks under the PAX section mapping, as before
attempt 1.

Row B recount (`compliance_sweep.collect()` in-process, attempt 2):

| Set | Untested before T-0358 | After attempt 1 | After attempt 2 | explores (a2) | planets (a2) |
|---|---:|---:|---:|---:|---:|
| official | 157 | 102 | 104 | 34 | 12 |
| pax-1.0 | 175 | 129 | 129 | 41 | 12 |

Broken 0 in both sets. The +2 official vs attempt 1 is exactly `md_c1` + `x89` above;
explores/planets attribution is unchanged from attempt 1.

Anti-vacuity (attempt 2): with tests edited first and pooling still in place,
`test_a_ruling_status_is_not_a_test` FAILED (`technologies:x89` rulings_tested) and
`test_exploration_sections_map_to_explore_components` FAILED at
`tests/rulings_general/test_rulings_exploration.py:562` —
`AssertionError: assert not True` on the ΩΩ-credits-Ω assert. After removing the
collapse: both pass (3 passed with the legendary attribution test), full QA below green.

QA (attempt 2): targeted set (`tests/test_ruling_coverage.py
tests/test_compliance_sweep.py tests/test_exploration.py tests/test_legendary_planets.py
tests/test_frontier_cards.py tests/rulings_general/test_rulings_exploration.py
tests/rulings_general/test_rulings_legendary_planets.py`) — **175 passed**;
`uv run ruff check tests/rulings.py src/audit/compliance_sweep.py
tests/test_compliance_sweep.py tests/rulings_general/test_rulings_exploration.py` — clean;
`uv run mypy tests/rulings.py src/audit/compliance_sweep.py` — clean.
Gate `--write` still skipped (out-of-scope `docs/audit/GATE.md` rewrite); row-B counts
above are from the same `collect()` the gate reads.
