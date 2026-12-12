---
id: T-0360
title: Row B: ruling tests for Blitz, Probe, Quantumcore, Assail and two Absol agendas
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

The last action cards, relic, plot and agendas that have no test get one: Blitz, Probe, Quantumcore,
Assail (both sets) and the PAX Absol Affirmation and Absol Limits agendas.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave1_b_untested.md` (classification of all 332 row-B offenders) and its "Proposed fix slices" `:374-380`.
- Rule: a test may cite a ruling only after its body asserts every clause of that ruling (body-check);
  `(a)` rows are suspects - verify each before marking. Guard `tests/test_ruling_coverage.py`; sweep
  `src/audit/compliance_sweep.py`; gate row B `uv run python -m src.audit.gate --write`.
- `tests/rulings_status.json` edits for points this ticket proves: list the point ids in `## Result`; the
  orchestrator applies the deletions at commit time (shared file, many tickets).
- Rows (`wave1_b_untested.md:378`): `action_cards:blitz` (not the Argent commander's Blitz), `action_cards:probe`,
  `relics:quantumcore`, `genericcards:assail`, PAX `agendas:absol_affirmation`, `agendas:absol_limits`.
  Texts from `assets/data/**`. PAX points use `@pax_ruling` (`tests/test_pax_ruling_coverage.py`).
- Shares `tests/test_pax_agendas_4.py` with T-0371 and `tests/test_relics.py` with T-0386: never in parallel.

## Steps

1. `tests/test_action_cards.py` (blitz, probe), `tests/test_relics.py` (quantumcore),
   `tests/factions/test_firmament.py` (assail), `tests/test_pax_agendas_4.py` (the two Absol agendas).

## Done when

- Each component has a body-checked ruling test; it leaves `untested` in the sweep.

## QA

```bash
uv run pytest -q tests/test_action_cards.py tests/test_relics.py tests/factions/test_firmament.py tests/test_pax_agendas_4.py tests/test_ruling_coverage.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_action_cards.py tests/test_relics.py tests/factions/test_firmament.py tests/test_pax_agendas_4.py
```

## Out of scope

- Code changes beyond a local hook fix.

## Result

Tests only (no `src/` change kept). New/extended tests per component, each asserting every
clause of the cited ruling / card text:

- `tests/test_action_cards.py`: `test_blitz_grants_bombardment_6_until_the_end_of_the_invasion`
  (window at invasion start, attacker only, cruisers gain BOMBARDMENT 6, dreadnought keeps
  its own value, fighters gain nothing, unplayable with fighters only, expires with the
  invasion) and `test_exploration_probe_explores_only_tokens_by_your_ships` (in-system and
  adjacent tokens explorable, distant token refused, shipless player has no targets).
- `tests/test_relics.py`: `test_quantumcore_gain_grants_your_breakthrough` (official
  Quantumcore clause 1; synergy clause was already covered) plus the PAX tests below.
- `tests/factions/test_firmament.py`: three PAX Assail tests below (the official +1 clause
  was already covered by `test_assail_adds_one_to_rolls_against_the_puppet`).
- `tests/test_pax_agendas_4.py`: `@pax_ruling` added to the three existing Affirmation tests
  (extended: token held by the card; never scored twice; every other player gives, if able,
  at EACH strategy-phase end) plus new tests for Affirmation 1 and 4 and Term Limits 1-3.

### Ruling point id -> test (for the orchestrator's status deletions)

`tests/pax_rulings_status.json` (delete these `todo` entries; all now cited by a test):

- `C_relics/quantumcore/1` -> `tests.test_relics::test_pax_quantumcore_siphon_taker_gains_relic_and_technology`
- `C_relics/quantumcore/2` -> `tests.test_relics::test_pax_quantumcore_is_no_faction_technology`
  (**xfail(strict=True)** - see Findings; the mark is registered, the counting clause fails)
- `C_relics/quantumcore/3` -> `tests.test_relics::test_pax_quantumcore_moves_any_structure_including_the_plenary`
- `C_relics/quantumcore/4` -> `tests.test_relics::test_pax_quantumcore_return_sends_the_committed_forces_back_to_space`
- `C_relics/quantumcore/5` -> both tests above (move: PDS/Plenary; return: space dock)
- `F_firmament/assail/1` -> `tests.factions.test_firmament::test_pax_assail_cannot_name_a_relic_unit`
- `F_firmament/assail/2` -> `tests.factions.test_firmament::test_pax_assail_puppet_picks_which_ships_are_destroyed`
- `F_firmament/assail/3` -> `tests.factions.test_firmament::test_pax_assail_copies_a_puppet_flagship_ability`
- `C_agendas/affirmation-of-divine-right/1` -> `tests.test_pax_agendas_4::test_affirmation_against_imperial_primary_still_draws_a_secret`
- `C_agendas/affirmation-of-divine-right/2` -> `tests.test_pax_agendas_4::test_affirmation_against_keeps_the_law_with_the_custodians_token`
- `C_agendas/affirmation-of-divine-right/3` -> `tests.test_pax_agendas_4::test_affirmation_discarded_gives_mecatol_its_token_and_a_point`
- `C_agendas/affirmation-of-divine-right/4` -> `tests.test_pax_agendas_4::test_affirmation_mecatol_is_legendary_while_the_for_law_is_in_play`
- `C_agendas/affirmation-of-divine-right/5` -> `tests.test_pax_agendas_4::test_affirmation_notes_at_the_end_of_the_strategy_phase`
- `C_agendas/term-limits/1` -> `tests.test_pax_agendas_4::test_term_limits_locks_each_speaker_until_everyone_has_been`
- `C_agendas/term-limits/2` -> `tests.test_pax_agendas_4::test_term_limits_locks_each_speaker_until_everyone_has_been`
- `C_agendas/term-limits/3` -> `tests.test_pax_agendas_4::test_term_limits_against_draws_exhausts_politics_and_moves_notes`

`tests/rulings_status.json`: no deletions (no official point exists for these components).

Components with NO ruling/clause contract ID (tirules sections are empty headings, so there
is nothing to cite and `test_id_w_testach_i_statusach_istnieja` would reject a made-up ID;
the tests assert every clause of the card text instead):

- `action_cards:blitz` -> `tests.test_action_cards::test_blitz_grants_bombardment_6_until_the_end_of_the_invasion`
- `action_cards:probe` -> `tests.test_action_cards::test_exploration_probe_explores_only_tokens_by_your_ships`
- `relics:quantumcore` (official) -> `tests.test_relics::test_quantumcore_gain_grants_your_breakthrough`
  (+ pre-existing `test_quantumcore_gives_synergy_for_all_colors`)
- `genericcards:assail` (official) -> pre-existing `tests.factions.test_firmament::test_assail_adds_one_to_rolls_against_the_puppet`

### Findings

1. **Sweep row B still lists all six as `untested`** (verified with `collect()` on both
   content sets). `_ruling_prefixes` (`src/audit/compliance_sweep.py`) builds prefixes only
   from tirules `C_*` sections that have points and from faction clause contracts; Blitz,
   Exploration Probe and the official Quantumcore have empty tirules sections (no prefix
   exists), and the Assail/Affirmation/Term Limits/Absol-Quantumcore points live only in
   the PAX corpus while sweep marks come from official `@ruling` only. Flipping row B needs
   sweep attribution for empty sections / generic clauses / PAX marks - T-0358 territory,
   outside this ticket's files.
2. **Quantumcore 2 counting gap**: owning `absol_techquantumcore` counts only CYBERNETIC
   (`technology.tech_color` returns the first colour type); a WARFARE prerequisite is not
   satisfied (`missing_prerequisites` for a Warfare-only technology stays `{WARFARE: 1}`),
   contra the ruling "one prerequisite of each". Recorded as
   `xfail(strict=True)` on `test_pax_quantumcore_is_no_faction_technology` (its other
   clauses - non-faction, no Valefar copy, not in the Nekro deck - pass). Fix candidate: a
   virtual-prerequisite hook for the second colour in `relics_pax_b` (not attempted: out of
   this ticket's scope files).

### Anti-vacuity

Each disable was made by editing the single hook line, running the new test (failure
captured), then restoring the exact line; `git diff --stat` on every touched `src/` file is
identical before/after (parallel builders' uncommitted changes in `firmament_pax.py` /
`relics_pax_b.py` untouched). Restored runs are green in the QA below.

- Blitz grant disabled (`_blitz_grant` -> `frozenset()`):
  `test_blitz_grants_bombardment_6_until_the_end_of_the_invasion` FAILED -
  `KeyError: 'cruiser'` at `tests/test_action_cards.py:583`.
- Probe targets disabled (`probe_systems` -> `return []`):
  `test_exploration_probe_explores_only_tokens_by_your_ships` FAILED -
  `AssertionError` at `tests/test_action_cards.py:630` (empty target list).
- Official Quantumcore gain disabled (`gain_breakthrough` call removed):
  `test_quantumcore_gain_grants_your_breakthrough` FAILED -
  `assert ... breakthrough_unlocked` at `tests/test_relics.py:1313`.
- PAX Quantumcore move disabled (`place_units` in `quantumcore_move` removed):
  `test_pax_quantumcore_moves_any_structure_including_the_plenary` FAILED -
  `KeyError: 'pds'` at `tests/test_relics.py:1426`.
- Assail flag-copy ability check removed (`_assail_copy_inputs`):
  `test_pax_assail_copies_a_puppet_flagship_ability` FAILED -
  `AssertionError` at `tests/factions/test_firmament.py:615` (ability-less flagship offered).
- Affirmation note hand-over disabled (strategy-end condition -> `False`):
  `test_affirmation_notes_at_the_end_of_the_strategy_phase` FAILED -
  `AssertionError` at `tests/test_pax_agendas_4.py:608`.
- Term Limits speaker lock disabled (`limits_block_speaker` -> never forbids):
  `test_term_limits_locks_each_speaker_until_everyone_has_been` FAILED -
  `AssertionError` at `tests/test_pax_agendas_4.py:750` (forbidden set empty).
- Quantumcore 2 (xfail): fails by design at the WARFARE-prerequisite assert
  (`missing_prerequisites(...) == Counter()`), i.e. red without the fix; strict xfail turns
  the future fix visible as XPASS.

### QA

- `uv run pytest -q tests/test_action_cards.py tests/test_relics.py tests/factions/test_firmament.py tests/test_pax_agendas_4.py tests/test_ruling_coverage.py tests/test_pax_ruling_coverage.py`
  -> `277 passed, 4 skipped, 1 xfailed` (the xfail is the Quantumcore-2 finding above;
  skips are pre-existing).
- `uv run ruff check <the 4 test files>` -> All checks passed.
- `uv run mypy <the 4 test files>` -> Success: no issues found.
- Skipped: full suite / gate regeneration (out of ticket QA; other builders work in the
  same tree). Sweep `collect()` run manually for the Finding above (read-only).
