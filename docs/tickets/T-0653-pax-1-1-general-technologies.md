---
id: T-0653
title: PAX 1.1 general technologies - Integrated Economy, Psychoarchaeology, Dacxive Animators, Antimass Deflectors, new Light/Wave Deflector
status: done
owner: builder
scope: mixed
created: 2026-12-16
---

## Goal

In a PAX game four Black Spectrum technologies work by their Beta 0.1 texts and Light/Wave Deflector is the Black
Spectrum version: you exhaust it to let one movement pass through systems with other players' ships, and you may
pay 1 resource per such system afterwards to ready it again. Every exhaust ability is offered automatically; every
passive clause keeps working while the card is exhausted.

## Context

- Rules: `docs/rules/R55.md:13,35,40,49,51,53`, `docs/rules_pax/C_technology.md` after T-0648 (P5-P9).
- Passive clauses stay active while the card is exhausted: `docs/rules_tirules/R_exhausted.md:14`,
  `R_readied.md:21` - Antimass (asteroid movement, retreat -1), Integrated Economy clause 1, Psychoarchaeology
  clause 1 must not check the exhausted state.
- New texts (`assets/data/technologies/black_spectrum.json`):
  - `bsp_ie`: "During your turn, when you use PRODUCTION abilities in your home system, for every 2 of your structures on the game board, you may place 1 of the produced units in any adjacent systems that contain your units.\n\nACTION: Exhaust this card and spend 2 resources to use the PRODUCTION ability of 1 of your units."
  - `bsp_pa`: "When researching technology, you may use technology specialties without exhausting planets, even if they are exhausted.\n\nDuring your turn, you may exhaust this card and 1 planet to ready 1 of your technologies. Planets you control must have 1 technology specialty of that technology's color for each of its prerequisites, minimum 1. This counts as using those specialties for SYNERGY and other game effects."
  - `bsp_dxa`: "Once per action, after 1 of your infantry on a planet is destroyed, or after you win a ground combat, you may place 1 infantry from your reinforcements on that planet."
  - `bsp_amd`: "Your ships can move into and through asteroid fields.\n\nAfter you announce a retreat, apply -1 to the result of each of your opponent's combat rolls during this combat round.\n\nAfter the attacker makes combat rolls against your ships in an anomaly or a system that contains a wormhole, you may exhaust this card to reroll up to 2 of their dice."
  - new `bsp_lwd` (`homebrewReplacesID: "lwd"`, Propulsion, same prerequisites as the official card): "When your ships move, you may exhaust this card; during that movement, your ships can move through systems that contain other players' ships. After that movement, you may spend 1 resource for each of those systems your ships moved through to ready this card." + `assets/config/pax.json` `cards.technologies`.
- Code:
  - IE `src/core/hooks/technologies_pax.py:1363-1440` (token flow 1426-1437 goes); payment via `core/payment`.
  - PA `technologies_pax.py:1015-1152`.
  - DXA `technologies_pax.py:1175-1266` (per-planet marker 1178-1195 -> per-action marker).
  - AMD `technologies_pax.py:171-238` (official Space Cannon clause reused at 175-181 - drop it in PAX; retreat
    -2 hardcoded at 232 -> -1); reroll: reuse the existing reroll machinery used by other "reroll opponent dice"
    effects (find with `rg -n "reroll" src/core/hooks`), combat rolls only.
  - LWD official `src/core/hooks/technologies.py:79-89` (`POINT_MOVEMENT_PASS_FOREIGN_SHIPS` PERMIT), reader
    `src/core/movement_paths.py:102`; PAX version: the permit holds only for a movement where the card was
    exhausted; the ready-for-resources offer after the movement (Activity + payment window).
- Tests: `tests/test_pax_tech_generic_a.py:103-154,1305-1564`, `tests/test_pax_tech_generic_b.py`,
  `tests/test_production.py:441-510`, `tests/test_technologies_general.py:54`,
  `tests/rulings_general/test_rulings_technology.py:268,291`, `tests/factions/test_flows_generic_tech.py`,
  `tests/factions/test_flows_pax_tech.py`.
- Guards: flow coverage, activity, ruling coverage, `tests/test_pax_catalogue_guard.py`, `tests/test_actor_guard.py`.
- Depends on T-0648, T-0652 (`pax.json`).
- T-0648 dropped `C_technology/antimass-deflectors/1`, `C_technology/psychoarchaeology/5` and `C_technology/integrated-economy/4` in PAX 1.1; remove or rewrite their citations at `tests/test_pax_tech_generic_a.py:1467` and `tests/test_pax_tech_generic_b.py:2921,3201`.

## Steps

1. Data + `pax.json` as above.
2. `src/core/hooks/technologies_pax.py` - IE (P6), PA (P7), DXA (P8), AMD (P9) to the new texts.
3. PAX Light/Wave Deflector (P5): exhaust offer when your ships move (movement panel offer, no auto), permit
   scoped to that movement, ready offer after it with cost = number of distinct passed systems with other
   players' ships; official LWD unchanged.
4. Activity entries (AMD reroll, LWD exhaust/ready, IE action, DXA placement).
5. Tests per card (legal / illegal / effect, passive clause works while exhausted for AMD/IE/PA, Aerie
   Hololattice still blocks a PAX LWD movement) + API flows in `tests/factions/test_flows_pax_tech.py`.
6. `tests/rulings_status.json`; `uv run python -m src.audit.pax_coverage --write`.

## Done when

- Each card behaves per its new text in PAX and per the official text in official games.
- AMD: asteroid movement and the -1 retreat penalty work with the card exhausted (test).
- LWD (PAX): without exhausting, a fleet cannot pass enemy ships; with it, it can, and the ready offer charges
  1 resource per passed system.
- Guards green.

## QA

```bash
uv run pytest -q tests/test_pax_tech_generic_a.py tests/test_pax_tech_generic_b.py tests/test_production.py tests/test_technologies_general.py tests/rulings_general/test_rulings_technology.py tests/factions/test_flows_pax_tech.py tests/factions/test_flows_generic_tech.py tests/test_movement.py tests/test_activity.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_pax_catalogue_guard.py tests/test_actor_guard.py
uv run ruff check src tests
uv run mypy src/core
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- Faction technologies (T-0654). New dice animation (reroll uses the existing reroll flow).

## Result

### Changed files

- `assets/data/technologies/black_spectrum.json`, `assets/config/pax.json` - PAX 1.1 texts for
  `bsp_ie`/`bsp_pa`/`bsp_dxa`/`bsp_amd` and new `bsp_lwd` (`homebrewReplacesID: "lwd"`).
- `src/core/hooks/technologies_pax.py` - IE 2-resource ACTION, PA target rules, DXA per-action
  marker/placement note, AMD -1 retreat reroll and anomaly/wormhole reroll, PAX Light/Wave
  Deflector exhaust/permit/ready/one-movement cleanup.
- `src/core/production.py` - `integrated_economy_allowance` honours "During your turn".
- `docs/PAX_COVERAGE.md` - regenerated with `uv run python -m src.audit.pax_coverage --write`
  (252 unique cards, 248 coded).
- `tests/test_pax_tech_generic_a.py`, `tests/test_pax_tech_generic_b.py`,
  `tests/factions/test_flows_pax_tech.py`, `tests/factions/test_flows_generic_tech.py`,
  `tests/test_production.py`, `tests/test_activity.py` - new behavior, API flow and Activity tests.
- `tests/pax_rulings_status.json` - removed the T-0653 todo entries now cited by `@pax_ruling`.
- `tests/test_pax_literal_guard.py` - allowlist entries for the new `lwd` replacement reads and
  updated `technologies_pax.py` counts.
- `tests/test_pax_unit_upgrades.py`, `tests/test_pax_leaders_b.py` - existing PAX LWD tests
  adapted to the new exhausted-movement permit (and the PAX DXA text assertion updated).

### Decisions / open questions

- No open questions. Scope note: `production.py` (outside the listed Owns) was changed for
  IE clause 1 "During your turn"; the existing PAX LWD tests and literal allowlist were updated
  because PAX `lwd` is now a new replacement with exhaust-scoped semantics.
- PAX LWD's exhaust offer is the activation-time movement-step offer (`SYSTEM_ACTIVATED/AFTER`
  during `TacticalStep.MOVEMENT`); the permit is scoped by an active effect removed right after
  the first `SHIPS_MOVED/AFTER` (so a second movement in the same action cannot pass foreign
  ships), and the ready offer is optional with cost = distinct intermediate systems holding other
  players' ships.
- Existing Activity facts (`tech_exhausted`, `tech_readied`, `ability_used`, `units`,
  `tactical.component`) and `describeActivity.tsx` are reused; no frontend source change needed.

### Anti-vacuity

All toggles were made with the edit tool and restored by edit; no git state commands were used.

- AMD (`_amd_reroll_ready` false + `antimass_retreat_roll` 0):
  - `uv run pytest -q tests/test_pax_tech_generic_a.py -k "antimass_reroll or antimass_passive"` ->
    `3 failed` (`tests/test_pax_tech_generic_a.py:2337 assert None is not None`,
    `:2384 assert None is not None`, `:2414 assert 0 == -1`).
  - `tests/test_activity.py::test_pax_antimass_reroll_reaches_the_feed` ->
    failed `tests/test_activity.py:3867 assert None is not None`.
  - Restored -> combined targeted run `4 passed`; final QA `2191 passed`.
- Psychoarchaeology (`_pa_targets` returning `[]`):
  - `uv run pytest -q tests/test_pax_tech_generic_b.py -k "psychoarchaeology_exhausts_any or
    psychoarchaeology_minimum or psychoarchaeology_offers_only"` -> `3 failed`
    (`tests/test_pax_tech_generic_b.py:2945 assert 'wellon|sdn' in []`, `:3261
    assert {'accoen|sdn', 'wellon|sdn'} <= set()`, `:3284 assert 'wellon|st' in []`).
  - `tests/factions/test_flows_pax_tech.py::test_pax_psychoarchaeology_free_ability_through_the_api`
    -> failed `tests/factions/test_flows_pax_tech.py:1921 assert 'wellon|sdn' in []`.
  - Restored -> combined targeted run `12 passed`; final QA `2191 passed`.
- Dacxive (`_dxa_place` early return):
  - `uv run pytest -q tests/test_pax_tech_generic_b.py -k "dacxive_one_trigger or
    dacxive_places_from_reinforcements or dacxive_limit_is_once_per_action_total"` -> `3 failed`
    (`tests/test_pax_tech_generic_b.py:3038 assert not [PendingOffer(...)]`, `:3362 KeyError: 'p1'`,
    `:3382 KeyError: 'p1'`).
  - `tests/test_activity.py::test_pax_dacxive_placement_reaches_the_feed` ->
    failed `tests/test_activity.py:3987 assert None is not None`.
  - Restored -> targeted `9 passed`; final QA `2191 passed`.
- Integrated Economy (active-turn guard disabled in `production.py`; `_pay`/note removed in
  `integrated_economy_pax`):
  - `uv run pytest -q tests/test_pax_tech_generic_b.py -k "integrated_economy"` -> `4 failed`
    (`:722 assert 8 == (8 - 2)`, `:3217 assert 1 == 0`, `:3409 assert 1 == 0`, `:3464 assert 2 == 0`).
  - `tests/test_production.py::test_integrated_economy_clause1_works_only_during_the_owners_turn`
    -> failed `:504 assert 1 == 0`; activity -> failed `:3953` (missing `ability_used` note);
    flow -> failed `tests/factions/test_flows_pax_tech.py:138 assert 6 == (6 - 2)`.
  - Restored -> targeted `24 passed`; final QA `2191 passed`.
- Light/Wave Deflector:
  - Cleanup hook disabled alone: `tests/test_pax_tech_generic_a.py::test_pax_light_wave_exhaust_scopes_permit_to_one_movement`
    -> failed `:2561 assert True is False` (permit survived the movement).
  - Combined disable of `_lwd_exhaust_ready`, `_lwd_passed_systems`, `light_wave_pax_pass`,
    `_lwd_ready_condition`: `tests/test_pax_tech_generic_a.py -k light_wave` -> `5 failed`
    (`:2531 StopIteration`, `:2585 assert None is not None`, `:2605 assert None is not None`,
    pickup `ValueError: route passes through system 101 blocks movement`, `:2770` clear-route
    assertion); activity -> failed `:3896 StopIteration`; flow -> failed
    `tests/factions/test_flows_pax_tech.py:2001 assert False` (no exhaust offer).
  - Restored -> targeted `7 passed`; final QA `2191 passed`.

### QA

- `uv run pytest -q tests/test_pax_tech_generic_a.py tests/test_pax_tech_generic_b.py tests/test_production.py tests/test_technologies_general.py tests/rulings_general/test_rulings_technology.py tests/factions/test_flows_pax_tech.py tests/factions/test_flows_generic_tech.py tests/test_movement.py tests/test_activity.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_pax_catalogue_guard.py tests/test_actor_guard.py` -> `2191 passed in 82.52s`.
- `uv run pytest -q tests/test_pax_literal_guard.py tests/test_pax_ruling_coverage.py` -> `18 passed`.
- `uv run ruff check src tests` -> `All checks passed!`
- `uv run mypy src/core` -> `Success: no issues found in 287 source files`
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` -> exit 0 (no output).
- `cd frontend && npx vitest --run src/domains/game-shell/components/ActivityPanel` -> 40 test files, `201 passed` (only existing React `act(...)` stderr warnings in `CardRevealBanner.test.tsx`).
- `uv run python -m src.audit.pax_coverage --write` -> wrote `docs/PAX_COVERAGE.md`.

No QA command was skipped.

### Attempt 2

- `docs/plans/pax-dodatek-plan.md` counts **224 + relikty** and lists `Light/Wave Deflector` as a
  new T-0653 card (`(nie ma w 1.0)`); `docs/PAX_COVERAGE.md` therefore correctly has 224
  non-relic rows, 28 relic rows and 252 unique cards (new `bsp_lwd` replaces official `lwd`).
- Updated `tests/test_pax_coverage.py::test_report_has_the_plan_card_counts`: expected non-relic
  count `223 -> 224`, unique rows `251 -> 252`, with the T-0653 comment.
- QA: ticket pytest list plus `tests/test_pax_coverage.py tests/test_pax_literal_guard.py` ->
  `2220 passed in 100.81s`; `uv run ruff check src tests` -> `All checks passed!`;
  `uv run mypy src/core` -> `Success: no issues found in 287 source files`.
- Status remains `review`; not committed.

### Attempt 3

- B1 (Integrated Economy one-unit PRODUCTION): `integrated_economy_pax_inputs` now offers one
  option per producing unit (`"position|zone|base type"`, map-clickable metadata, planet PRODUCTION
  support); `integrated_economy_pax` accepts only that chosen unit and creates the standalone grant
  with `zone=producer.zone`, `producer_types=[producer.base_type]`, `single_unit=True` (Keleres ASN
  pattern), so `remaining_production` is the chosen unit's value, not the system total. Updated all
  IE unit params in `tests/test_pax_tech_generic_b.py`, `tests/factions/test_flows_pax_tech.py`,
  `tests/test_activity.py` and the existing `tests/test_pax_unit_upgrades.py` IE test.
- Added `test_pax_integrated_economy_action_uses_only_chosen_unit_production` (two docks: cealdri
  PRODUCTION 2, wellon PRODUCTION 3, system total 5; each choice leaves 2/3, PDS not offered and
  rejected) plus unit choice + illegal-unit 422 assertions in the API flow
  `test_pax_integrated_economy_from_a_treated_space_dock_two`.
- B2: added API flow `test_pax_light_wave_deflector_foreign_ship_pass_without_exhaust_is_422`
  (declines the exhaust offer, movement through the foreign-ship system returns 422 and the cruiser
  stays at the source).
- Anti-vacuity: reverting only the IE grant narrowing (`zone`/`producer_types`/`single_unit`) made
  `test_pax_integrated_economy_action_uses_only_chosen_unit_production` fail at
  `tests/test_pax_tech_generic_b.py:3507 assert 5 == 2` and the IE flow fail at
  `tests/factions/test_flows_pax_tech.py:151 assert None == 'wellon'`; restoring them -> both pass.
  Temporarily forcing `light_wave_pax_pass` to `True` made the new LWD flow fail at
  `tests/factions/test_flows_pax_tech.py:2092 assert 200 == 422`; restored -> green. Both toggles
  were edit-only and restored (no `ANTI-VACUITY TEMP` remains).
- QA: full ticket pytest list + `tests/test_pax_coverage.py tests/test_pax_literal_guard.py` ->
  `2222 passed in 95.87s`; `uv run ruff check src tests` -> `All checks passed!`;
  `uv run mypy src/core` -> `Success: no issues found in 287 source files`.
- Status remains `review`; not committed.
