---
id: T-0531
title: Milty slice geometry, slice value and slice generation in core
status: done
owner: builder
scope: backend
created: 2026-12-14
---

## Goal

The engine can lay out Milty slices around the six homes, compute each slice's optimal R / I / F and slice value the
same way TI4 Lab does, and generate (or reroll) a valid set of slices from the active tile pool under the host's slice
settings. Pure `core` code with a seedable RNG, so the lobby (T-0533) only calls it.

## Context

- Rules: `docs/rules/R44.md` §44.5d (written by T-0530) - slice shape and slot order, tile pool and tiers, optimal
  value, slice value, slice settings and defaults, generation and reroll. That text is the source; do not paste TI4
  Lab code (no licence), write it from the rules.
- Map geometry: `src/core/positions.py:56-87` (`load_positions`, `ordered_positions`), `src/core/hex_grid.py:62-75`
  (`Hex.distance`, `Hex.neighbors`), `:78-119` (`position_to_hex`), homes `src/core/home_slots.py:18-25`
  (`HOME_SLOT_COLORS_6P`). Expected slot order for home `301`: `[201, 101, 302, 318, 202]`.
- System data: `src/core/models.py:304-347` (`SystemDef`: `tile_back`, `planets`, `wormholes`, `is_nebula`,
  `is_supernova`, `is_scar`, `anomalies`, `is_fracture`); planets `:84-111` (`resources`, `influence`,
  `planet_types` - trade station = `"SPACESTATION"`, e.g. `assets/planets/oluzstation.json:12-14`;
  `tech_specialties`; legendary = `legendary_ability_name` not null). Legendary bonus planets by id:
  `hopesend`, `emelpar`, `industrex` (`assets/planets/{hopesend,emelpar,industrex}.json`).
- Tile pool filter already used by the random map: `src/core/map_string.py:266-270` (`tile_back in ("blue","red")`,
  not Mecatol, not fracture). Today: blue 51, red 23 with `assets/enabled_sources.json`.
- Tier list (data, cite the source in the file): TI4 Lab `src/data/miltyTileTiers.ts` -
  high `28 29 30 32 33 35 36 38 69 70 71 75 98 108 110`;
  medium `26 27 31 34 37 64 65 66 72 73 74 76 97 99 100 101 103 105 106 107 109 111`;
  low `19 20 21 22 23 24 25 59 60 61 62 63 102 104`;
  red `39 40 41 42 43 44 45 46 47 48 49 50 67 68 77 78 79 80 113 114 115 116 117 118`.
  Discordant Stars map tiles (PAX only after T-0550; TI4 Lab lists them by the `4253-4276` aliases): high
  `d110 d111 d112 d113 d114 d116`; medium `d100 d101 d102 d103 d106 d107 d108 d109 d115`; low `d105` (user decision
  2026-12-14 - TI4 Lab gives it no tier); red `d104 d117 d118 d119 d120 d121 d122 d123`. Store our ids (`d1xx`), not
  the aliases. Ids not in the active registry are ignored. If an active blue/red tile (official **or** PAX registry) has no tier, stop:
  set the ticket `blocked` with the list of tiles - do not guess a tier.
- RNG: no `time`/global random in `core`; take `random.Random` as a parameter (like `random_map_string`,
  `map_string.py:260`).
- Central points: none touched (no state mutation).

## Steps

1. `+assets/data/milty/tile_tiers.json` - `{"source": "...TI4 Lab miltyTileTiers.ts / miltydraft.com...", "high": [...],
   "medium": [...], "low": [...], "red": [...]}` with the ids above as strings.
2. `+src/core/milty_slices.py`:
   - `SLICE_SIZE = 5`; `slice_positions(home: str) -> tuple[str, ...]` in the R44 slot order, computed from hex
     geometry (not a hand table); `slice_adjacency()` pairs of adjacent slots.
   - `SliceSettings` frozen dataclass with every R44.5d setting and its default (`useTiers` true, value range 9-13, min R 3 / I 4,
     alpha 2, beta 2, legendary 1-3, three quality counts 0, modifiers tech 0.5, trade station 1, entropic scar 2,
     equidistant x0.5, Hope's End 2, Emelpar 3, Industrex 2, other legendary 1, supernova on path -2, nebula on path
     -1) + `from_dict` / `to_dict` (camelCase keys, unknown keys refused, ranges validated -> `ValueError`).
   - `tile_tiers(registry) -> dict[str, str]` (loads the JSON, keeps only tiles in the registry pool), `tile_pool`,
     `max_slice_count(registry, settings) -> int` (tiers on: min(high, medium, low, red // 2); tiers off:
     min(blue // 3, red // 2)).
   - With `useTiers` false, generation draws any 3 blue + 2 red tiles per slice; every other limit applies unchanged.
   - `planet_optimal(planet) -> (r, i, f)`, `slice_optimal(tiles, registry)`, `slice_value(tiles, registry,
     settings) -> SliceValue` (total + breakdown rows for the UI: optimal R/I/F, tech skips, legendaries, trade
     stations, scars, path penalties, equidistant reduction), `slice_features(tiles, registry)` (alpha / beta / other
     wormholes, legendary names, tech specialties, anomaly kinds).
   - `generate_slices(registry, rng, count, settings) -> list[tuple[str, ...]]` and `reroll_slice(registry, rng,
     slices, index, settings)` per R44.5d; bounded tries; failure -> `ValueError("No valid slices with these settings
     - loosen the limits.")`; `count > max_slice_count` -> `ValueError`.
3. `+tests/test_milty_slices.py`:
   - geometry: `slice_positions("301") == ("201","101","302","318","202")`; the six homes' slices partition the 30
     non-home ring 1-3 positions; adjacency pairs are real neighbours.
   - optimal / value: a 3/1 planet -> R 3, a 1/2 -> I 2, a 1/1 -> F 1; a slice with a nebula in slot 1 loses 1; the
     same system in slot 4 counts half; tech skip +0.5; Industrex +2; Oluz Station +1 trade station.
   - generation with seeds 1..20 at counts 6, 7, 11: every slice has tiers high/med/low/red/red, <=1 alpha, <=1 beta,
     <=1 legendary, R+F >= 3, I+F >= 4, value in 9..13; whole set has >= 2 alpha, >= 2 beta, 1-3 legendaries; no tile
     twice; same seed -> same slices.
   - tiers off (`useTiers=False`), seeds 1..20: every slice has 3 blue + 2 red and meets the value range and the
     minimum R / I; at least one seed produces a slice that breaks the high/med/low pattern (proves tiers are ignored).
   - quality counts: `safePathToMecatol=6` -> every slice has no anomaly in slots 0-1.
   - reroll keeps the other slices and still meets the whole-draft limits; impossible settings (value 20-20) raise.
   - every active blue/red tile in the official and the PAX registry has a tier.
   - `SliceSettings.from_dict` round-trip and refusal of an unknown key / negative range.

## Done when

- The module generates 6-11 valid slices with today's sources in well under a second per call (assert < 2 s for
  count 11 in a test).
- All tests above green; ruff and mypy clean.
- Anti-vacuity: breaking the equidistant multiplier or the per-slice wormhole check makes a test fail.

## QA

```bash
uv run pytest -q tests/test_milty_slices.py
uv run ruff check src/core/milty_slices.py tests/test_milty_slices.py
uv run mypy src/core/milty_slices.py tests/test_milty_slices.py
uv run python -m src.audit
```

## Out of scope

- Draft order, bans, picks, map assembly (T-0532); API and lobby (T-0533); any frontend.
- `src/core/map_string.py` and `random_map_string` (unchanged).
- Minor factions, Milty EQ, other player counts.

## Result

Changed files:

- `+assets/data/milty/tile_tiers.json` - TI4 Lab / miltydraft.com tiers (source cited in the
  file) plus the Discordant Stars `d100`-`d123` tiers from R44 44.5d / R67 67.15, ids as strings.
- `+src/core/milty_slices.py` - pure core module: `slice_positions` computed from hex geometry
  (slot 4 = nearest ring-2 system equidistant to this home and the next home clockwise, so
  home `301` gives `[201, 101, 302, 318, 202]`), `slice_adjacency`, frozen `SliceSettings`
  with `from_dict`/`to_dict` (camelCase keys, unknown keys refused, invalid ranges refused),
  `tile_pool` / `tile_tiers` / `max_slice_count`, `planet_optimal`, `slice_optimal`,
  `slice_value` (total + breakdown rows: optimal, techSpecialties, legendaries, tradeStations,
  entropicScars, supernovaOnPath, nebulaOnPath, equidistant), `slice_features`,
  `generate_slices` and `reroll_slice` (bounded tries, seedable `random.Random` passed in,
  failure is `ValueError("No valid slices with these settings - loosen the limits.")` with no
  partial result; reroll keeps the other slices untouched). The pool comes from the caller's
  registry (blue/red, not Mecatol, not Fracture, not home systems), so the official game never
  draws `d100`-`d123`; the red tier id `118` is a green tile in our data and is filtered out by
  the pool, giving the documented maximum of 11 slices with today's sources.
- `+tests/test_milty_slices.py` - 34 tests: geometry anchor + the six slices partition the 30
  non-home ring 1-3 positions, real-neighbour adjacency, optimal/value cases (3/1, 1/2, 1/1,
  nebula on path -1, slot 4 half, tech +0.5, Industrex +2, Hope's End +2, Emelpar +3, Oluz
  Station +1), generation for seeds 1..20 at counts 6/7/11, determinism, count-11 timing
  (< 2 s asserted), tiers-off seeds 1..20 with a pattern-breaking slice, quality counts
  (safe path 6, high-quality adjacent 6, safe centre 6), impossible value 20-20 raising,
  count above maximum raising, reroll keeping the other slices within the whole-draft limits,
  settings round-trip/refusals, and tier coverage for the official and PAX (`pax-1.0`)
  registries plus the `d100`-`d123` data files. Verified before coding: every active blue/red
  tile in both registries already has a tier, so nothing had to be blocked.
- This ticket file (status + this section).

CamelCase settings keys (`SliceSettings.to_dict`): `useTiers`, `valueMin`, `valueMax`,
`minOptimalResources`, `minOptimalInfluence`, `minAlphaWormholes`, `minBetaWormholes`,
`minLegendaryPlanets`, `maxLegendaryPlanets`, `safePathToMecatol`, `highQualityAdjacent`,
`safeCentreTile`, `techSpecialtyValue`, `tradeStationValue`, `entropicScarValue`,
`equidistantMultiplier`, `hopesEndBonus`, `emelparBonus`, `industrexBonus`,
`otherLegendaryBonus`, `supernovaOnPath`, `nebulaOnPath` (defaults per R44 44.5d).

QA (all run in this session, targeted only - the full suite was not run, per instructions):

- `uv run pytest -q tests/test_milty_slices.py` -> 34 passed.
- `uv run ruff check src/core/milty_slices.py tests/test_milty_slices.py` -> no issues.
- `uv run mypy src/core/milty_slices.py tests/test_milty_slices.py` -> no issues.
- `uv run python -m src.audit` -> `Wynik: OK` (pre-existing warnings only).

Skipped checks: none of the ticket QA; the full test suite was deliberately not run
(another worker runs pytest in parallel, per the task instructions).

### Anti-vacuity

- Equidistant multiplier: temporarily set the slot-4 adjustment in `slice_value` to `* 0.0`,
  then `uv run pytest -q tests/test_milty_slices.py -k test_equidistant` failed:
  `test_equidistant_system_counts_half` - `assert 0.0 == 2.25` at
  `tests/test_milty_slices.py:212`. Restored; the same run went green (2 passed).
- Per-slice alpha check: temporarily changed the per-slice alpha limit in `_set_ok` from
  `> 1` to `> 0`, then `test_generate_slices_seeds_1_to_20[6]` failed with
  `ValueError: No valid slices with these settings - loosen the limits.` raised from
  `generate_slices` (`src/core/milty_slices.py`). Restored; the same test passed again, and
  the full file is green (34 passed) after restoration.

Open questions: none. No commit made (the orchestrator owns it); other workers' uncommitted
files in the tree were not touched. Backend restart is not needed for this ticket (no API or
state changes), but T-0533+ routes will need one when they land.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed (same four files only):

- `_place_slices` no longer locks placements greedily per quality. Each slice's value-valid
  permutations are grouped by the set of qualities they meet (at most eight patterns), and a
  backtracking search (most-constrained slices first, suffix-potential pruning, bounded node
  budget) picks one pattern per slice so all quality counts are met as a combination;
  anomaly-pair preference is kept inside the chosen pattern. New parametrized test
  `test_generate_combined_quality_counts`: safe-path + high-quality-adjacent (seeds 1..20),
  safe-path + safe-centre and high-quality-adjacent + safe-centre (seeds 1..5), all three
  qualities at 6 (seeds 1..20), and a mixed 3/4/2 case (seeds 1..5). Before the fix the new
  tests failed against the old code (`4 failed, 4 passed` on the targeted run: the untiered
  test plus the safe+high, high+centre and all-three parametrizations raised
  `ValueError: No valid slices...`; a probe showed 0/10 seeds succeeding for safe+high and
  all-three). After the fix the same cases pass for every seed tried (20/20 for safe+high and
  all-three at count 6, also 20/20 at count 11 in a probe).
- DS tiers are pinned exactly in `test_discordant_stars_tiles_are_tiered_in_the_data_file`
  (high `d110 d111 d112 d113 d114 d116`; medium `d100 d101 d102 d103 d106 d107 d108 d109 d115`;
  low `d105`; red `d104` + `d117`-`d123`, read from `tile_tiers.json`), so moving one tile
  between tiers fails the test. `test_generate_draws_ds_tiles_only_when_the_registry_supplies_them`
  injects the DS systems/planets into a fresh registry (normalising their `wormholes: null`),
  asserts their pinned tiers, generates valid drafts that do draw `d*` tiles, and asserts the
  official registry's drafts never draw one.
- Reroll now draws only from tiles unused by ANY slice, the replaced slice's own tiles
  included; the reroll test asserts disjointness over several seed/index pairs. Anti-vacuity:
  temporarily making the replaced slice's tiles eligible again failed
  `test_reroll_slice_keeps_others_and_meets_limits` (`assert False` on
  `set(again[index]).isdisjoint(original[index])` at `tests/test_milty_slices.py:563`, the new
  slice had reused tile `113`); restored and green.
- `tile_tiers()` now raises a clear `ValueError` naming any active blue/red pool tile without
  a tier instead of silently dropping it (test `test_tile_tiers_rejects_pool_tile_without_a_tier`
  with an injected untiered tile `999`; this test also failed before the fix).
- `tile_tiers.json` gained a `notes` field (ignored by the loader) recording that TI4 Lab also
  lists `118` (green in our data) and `112` (Mecatol-type), both filtered from the pool.

QA (targeted only, full suite not run):

- `uv run pytest -q tests/test_milty_slices.py` -> 41 passed.
- `uv run ruff check src/core/milty_slices.py tests/test_milty_slices.py` -> no issues.
- `uv run mypy src/core/milty_slices.py tests/test_milty_slices.py` -> no issues.
- `uv run python -m src.audit` -> `Wynik: OK` (pre-existing warnings only).
- `uv run pytest -q tests/test_tickets.py` -> 6 passed.

No commit made; no other files touched.
