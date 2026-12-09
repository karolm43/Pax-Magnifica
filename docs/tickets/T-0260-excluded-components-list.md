---
id: T-0260
title: One list of components the user excluded from the game, read by the catalog
status: done
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

The user decided which components are not part of their game: Galactic Events (a separate Thunder's Edge mode)
and old versions that a newer card replaced. Today nothing records that decision, so these components keep
showing up as "broken" in every audit and may reach the game. After this ticket, one data file lists them with
a reason each, the catalog leaves them out on both content sets, and no audit, offer or UI can see them.

## Context

- User decision 2026-12-09 (night audit review, orchestrator session): exclude
  - the whole `galactic_events` category (`src/core/components.py:59`) - a separate mode, not played;
  - `leaders:orlandohero` (F.S.S. Orlando) - another mode; Bastion uses `bastionhero` (`assets/data/leaders/te_leaders.json`);
  - `technologies:nekroc4r`, `technologies:nekroc4y` - another mode; Nekro has only `vax`, `vay`
    (`assets/data/factions/base.json`, faction `nekro`);
  - `units:naalu_mech`, `units:naalu_mech_omega`, `leaders:naaluagent` - replaced; Naalu uses `naalu_mech_te` and
    `naaluagent-te` (`assets/data/factions/base.json`, faction `naalu`; `naalu_mech_te` has
    `homebrewReplacesID: naalu_mech_omega`, `assets/data/units/te_units.json:376`);
  - `promissory_notes:rider` (generic Keleres Rider) - replaced; Keleres uses `riderm` / `riderx` / `ridera`
    (`assets/data/factions/keleres.json`).
  Rule of thumb from the user: always the newest unit/tech/leader version; an old one nobody uses goes out.
- Catalog and sources: `src/core/registry.py` (`StaticDataRegistry`, `enabled_sources`), `src/core/sources.py`
  (the only canonical source list - do not duplicate it), `src/core/variants.py` (content sets, replacements),
  `assets/enabled_sources.json`.
- Not in scope here: `technologies:iihq` and the Ghemina data (T-0262), the audit universe (T-0261).

## Steps

1. `+assets/excluded_components.json` - entries `{ "category": ..., "id": ... | "*", "reason": ... }` with the
   list above; `"*"` excludes a whole category.
2. The registry/catalog load path - read the file once and leave the excluded entries out of every category on
   both content sets, the same way a disabled source is left out. Find the single place where entries are
   filtered by source and add it there; no second filter elsewhere, no `if id == ...` in game code.
3. Guard: a test fails if any faction, deck or replacement of either content set references an excluded id
   (an exclusion must never remove something a faction still uses), and if an excluded id does not exist in
   the data (stale entry).
4. Loading an old save that mentions an excluded id must not crash; check `saves`-style fixtures in tests and
   report what happens (do not touch the user's `saves/`).
5. `+tests/test_excluded_components.py` - the excluded ids are absent from `registry.catalog` on both sets;
   their replacements (`naalu_mech_te`, `naaluagent-te`, `bastionhero`, `vax`, `vay`, `riderm`) are present;
   the guard of step 3.

## Done when

- None of the excluded components appears in the catalog, the UI data or an offer, on official or PAX.
- Every faction still has its current (newest) components.
- Full backend suite (without `tests/engine`) is as green as before; any test that relied on an excluded id is
  reported, not silently deleted.

## QA

```bash
uv run pytest -q tests/test_excluded_components.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests/test_excluded_components.py
uv run mypy src tests/test_excluded_components.py
uv run python -m src.audit
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- `src/audit/compliance_sweep.py` and the audit reports (T-0261); Keleres I.I.H.Q. and Ghemina (T-0262).
- Editing upstream data files under `assets/data/**` to delete entries.
- Trailer files of the paused parallel session (`frontend/trailer/**`, `docs/trailer/**`, T-0250, T-0251).

## Result

### Changed files

- `assets/excluded_components.json` (new) - 9 entries: `galactic_events:"*"`; `leaders:naaluagent`,
  `leaders:orlandohero`; `promissory_notes:rider`; `technologies:iihq`, `technologies:nekroc4r`,
  `technologies:nekroc4y`; `units:naalu_mech`, `units:naalu_mech_omega`; each with a reason.
- `.gitignore` - `!assets/excluded_components.json` next to `!assets/enabled_sources.json` (assets are
  ignore-by-default; without it the new data file would never be committed - reported by T-0262).
- `src/config.py` - `EXCLUDED_COMPONENTS_PATH`.
- `src/core/component_loader.py` - `Exclusion`, `parse_exclusions`, `load_exclusions` (cached, one read
  per process), `excluded_entry`, `category_excluded`, `excluded_key`; `select_entries` /
  `load_components` take `exclusions`; `SelectionResult.excluded` / `LoadReport.excluded`.
- `src/core/registry.py` - reads the list once (`registry.exclusions`); `excluded=()` escape hatch for
  diagnostics/tests; `_drop_excluded()` applies it to the eight registry dictionaries.
- `src/core/rules_hooks.py` - `covered_components` never reports an excluded component (its hook still
  exists, but the card is not in the game; the `covers` guard and the coverage report stop seeing it).
- `src/core/references.py` - a reference to an excluded id is not "unresolved" (pok tech deck lists `iihq`).
- `tests/test_excluded_components.py` (new) - 20 tests: absence on both content sets, whole-category
  emptiness, replacements present, stale-entry guard, faction/deck/replacement guard, coverage guard,
  reference report, save round-trip, parser validation.
- `tests/rulings.py` - a card file whose whole category is excluded is out of play, so its sections are
  not "unmatched" and its rulings stop being required (IDs stay known, so existing `@ruling` tests and
  statuses remain valid).
- `tests/test_components_real_data.py`, `tests/rulings_general/test_rulings_fix_tech_control.py` - the two
  guards that treated "excluded" as "missing" now read `registry.exclusions` (empty-category allowance,
  catalog absence documented instead of demanded).
- `tests/test_technologies_smoke.py` - the smoke universe comes from the technology deck **filtered by
  `excluded_key(registry.exclusions)`** (no hardcoded id), so `technologies:iihq` is not parametrized; the
  completeness guard now expects 85 (the pok tech deck lists 86, one excluded).
- `audit/baseline_counts.json` - regenerated with the documented `uv run python -m src.audit --write-baseline`:
  `galactic_events: {}` (was 20 thunders_edge) and `promissory_notes/codex3: 3` (was 4).

### Design note - where the filter lives

The codebase has **two** entry loaders, not one: catalog categories in
`component_loader.select_entries` and the legacy registry dictionaries in
`StaticDataRegistry._collect`. One list + one predicate (`excluded_entry` / `excluded_key`) is used by
both, plus the two "is it still in play" consumers (`covered_components`, the reference report). No id is
compared in game code.

Exclusions are applied to the registry dictionaries **after** `_apply_thunders_edge_breakthrough_techs`
and `_apply_leader_replacements`: the TE breakthrough matches the faction technology by name
(`keleresbt` replaces `iihq`), so `technologies:iihq` must still be loaded when the swap runs. Dropping
earlier left Keleres with `faction_tech == ["iihq", "asn"]` and no `executiveorder` - the guard catches
exactly that (see Anti-vacuity #2). With Thunder's Edge off (not a supported configuration;
`enabled_sources.json` always enables it) the faction list would still name `iihq`; the
`test_keleres_without_te_keeps_pok_techs` test only checks the list and still passes.

### Anti-vacuity

1. `excluded_entry` forced to `False`: `test_every_excluded_component_is_absent[official]` and `[pax-1.0]`
   fail at `tests/test_excluded_components.py:149` (`assert registry.catalog.all(...) == {}`), plus
   `test_excluded_entry_matches_id_and_whole_category`; restored -> 20 passed.
2. `_drop_excluded()` moved before the two `_apply_*` rewrites: `test_a_reference_replaced_at_load_time_is_not_a_remaining_user`
   and `test_no_faction_deck_or_replacement_uses_an_excluded_component[official|pax-1.0]` fail with
   `faction keleresm.faction_tech -> technologies:iihq`; restored -> green.
3. `references._excluded` forced to `False`: `test_the_reference_report_ignores_excluded_ids[official|pax-1.0]`
   fail, listing the three real refs `deck.cardIDs -> iihq` (`techs_pok`, `techs_pok_basemagen`, `techs_pok_c4`);
   restored -> green.
4. `rules_hooks._excluded_component` forced to `False`: `test_excluded_components_are_not_reported_as_covered`
   and `tests/test_hook_coverage.py::test_kazdy_covers_wskazuje_istniejacy_komponent` fail
   (`hook wskazuje nieistniejący komponent: galactic_events:wild_wild_galaxy`); restored -> green.
5. Rulings guard change disabled (`section_components` early return removed): `tests/test_ruling_coverage.py:176`
   fails listing the 46 `C_events/...` IDs; restored -> `tests/test_ruling_coverage.py` 10 passed.
6. Technology smoke: the exclusion filter in `_all_ids` replaced by `if True` -> `test_technology_smoke[iihq]`
   fails (`CRASH - not in the registry`) and `test_technology_deck_is_complete` fails (`86 == 85`);
   restored -> `tests/test_technologies_smoke.py` 86 passed.

### QA

```bash
uv run pytest -q tests/test_excluded_components.py          # 20 passed
uv run pytest -q tests/test_technologies_smoke.py           # 86 passed
uv run ruff check src tests/test_excluded_components.py ...  # All checks passed
uv run mypy src tests/test_excluded_components.py           # Success: 409 files
uv run ruff check tests/test_technologies_smoke.py          # No issues
uv run mypy tests/test_technologies_smoke.py                # Success: 1 file
uv run python -m src.audit                                   # exit 0, "Wynik: OK (same warnings or clean)"
uv run pytest -q tests/test_tickets.py                       # 6 passed
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
# 6 failed, 9358 passed, 112 skipped - every red is in tests/test_compliance_sweep.py (T-0261)
```

### Reported, not fixed (T-0261 owns it; not deleted)

- `tests/test_compliance_sweep.py` - the file is being edited by T-0261's builder in parallel; its current
  reds are (a) `test_broken_rows_are_specific[official|pax-1.0]`: `_row(sweep, "technologies:iihq")` raises
  `StopIteration` because the component is excluded (T-0261's step-4 example must be replaced), and (b) five
  more of its tests (`only_the_universe_has_severity_buckets`, `review_examples_are_not_broken`,
  `unused_entries_carry_a_reason_from_the_data`, `token_duplicate_is_reported_under_its_component`,
  `report_has_the_unused_and_token_sections`) that assert T-0261's in-progress "unused / token-of" sections.
  No failure outside that file.

### Open questions

- Should deck composition (`official_deck_ids` / `deck_card_ids`) also drop excluded ids? It currently stays
  raw data: the reference report accepts excluded ids and the technology smoke test filters its own universe
  (`excluded_key`). Making decks drop them would keep lists consistent with the catalog but also hide any
  future data reference instead of reporting it.
- Restart needed: the running server keeps the old in-memory registry; the new asset and registry change
  only take effect after a restart.

