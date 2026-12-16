---
id: T-0650
title: PAX 1.1 adds Black Spectrum versions of 4 public objectives (structures) and 3 secret objectives
status: open
owner: builder
scope: backend
created: 2026-12-16
---

## Goal

In a PAX game seven objectives that were official in PAX 1.0 now use their Black Spectrum Beta 0.1 versions:
Build Defenses, Construct Massive Cities, Improve Infrastructure, Protect the Border (public) and Produce en Masse,
Destroy Heretical Works, Form a Spy Network (secret). They appear in the PAX objective decks instead of the
official cards, score by the new conditions and show progress like every other objective.

## Context

- Rules: `docs/rules/R67.md`, `docs/rules_pax/C_objectives.md` after T-0648 (U4, U5, P22, P23, P24).
- New entries (stage and text from the Black Spectrum sheet, tab Objectives); each replaces the official id via
  `homebrewReplacesID`, `source: "black_spectrum"`; copy the shape of an existing entry in the same file:
  - public stage I `bsp_build_defenses` -> `build_defenses`: "Have more structures outside of your home system than each of 2 of your neighbors."
  - public stage I `bsp_infrastructure` -> `infrastructure`: "Have structures in 3 systems other than your home system."
  - public stage II `bsp_massive_cities` -> `massive_cities`: "Have more structures outside of your home system than the combined total of 2 of your neighbors."
  - public stage II `bsp_protect_border` -> `protect_border`: "Have structures in 5 systems other than your home system."
  - secret (status phase) `bsp_pem` -> `pem`: "Have units with a combined PRODUCTION value of at least 9 in a single non-home system."
  - secret (status phase) `bsp_dhw` -> `dhw`: "Purge 2 of your relic fragments of any type and exhaust 1 planet you control that has a trait matching 1 of those relic fragments."
  - secret (status phase) `bsp_fsn` -> `fsn`: "Discard 5 action cards and have 1 or more ships in a system adjacent to Mecatol Rex or another player's home planet."
- Composition: `assets/config/pax.json` `cards.public_objectives` / `cards.secret_objectives` map entry id ->
  `"black_spectrum"`; guard `tests/test_pax_catalogue_guard.py`, `tests/test_pax_content_set.py`.
- Official implementations to reuse (`src/core/objective_progress.py`): THRESHOLDS 63-76, `_p_structures`
  729-730, `_p_structures_outside_home` 553-559, `View.count_units` 436-444, `_p_production` 777-786
  (`production.system_production_value`), `_p_relic_fragments` 967-969, `_p_action_cards` 908-911,
  `SPEND_OBJECTIVES` 85-88; PAX declarations `declare_variant_objective(variants.BLACK_SPECTRUM, ...)` at
  1540-1574 / 1718-1734; neighbour helpers `_beats_n_neighbours` 1135-1145 and Master the Sciences sum logic
  1168-1169. Structures: `src/core/unit_catalog.py:167-213` (`is_structure`, docks incl. Floating Factory).
  Payment of DHW / FSN: `src/core/objective_payment.py:101-104,162-165,278-283,355-358,413-416`,
  `src/core/relic_fragments.py:34,51`.
- Tests to model on: `tests/test_objective_rulings.py:189,203-206,382-388,411-425`, `tests/factions/test_saar.py:329-338`,
  `tests/test_pax_objectives_public.py`, `tests/test_pax_objectives_secret.py`.
- Depends on T-0649 (same module and test files) and T-0648.

## Steps

1. `assets/data/public_objectives/black_spectrum.json`, `assets/data/secret_objectives/black_spectrum.json` - the 7 entries.
2. `assets/config/pax.json` - the 7 ids under `cards.public_objectives` / `cards.secret_objectives`.
3. `src/core/objective_progress.py` - PAX declarations:
   - Build Defenses: per player, structures outside that player's own home system; strictly more than each of 2
     neighbours (`_beats_n_neighbours`, U4).
   - Construct Massive Cities: same count; strictly more than the sum of the 2 neighbours with the lowest counts;
     fewer than 2 neighbours = not scorable (U4).
   - Improve Infrastructure / Protect the Border: number of systems other than your home with at least 1 of your
     structures, threshold from text (3 / 5); Floating Factory counts (U5).
   - Produce en Masse: combined unit PRODUCTION in one system that is no player's home, threshold from text (9).
   - Destroy Heretical Works: payment = purge 2 fragments + exhaust 1 ready planet you control whose trait matches
     one purged fragment (Unknown matches any); progress shows both parts.
   - Form a Spy Network: discard 5 action cards (status phase) AND 1+ ship in a system adjacent to Mecatol Rex or
     to another player's home system.
4. `src/core/objective_payment.py` - DHW payment asks for the planet as well (planet picked on the map, per
   `docs/UI_DECISIONS.md`); illegal choice -> `ValueError`.
5. Tests - `+tests/test_pax_objectives_structures.py` for the four public ones (met / almost / not met, Floating
   Factory counts, other players' home system counts, fewer than 2 neighbours); secret cases added to
   `tests/test_pax_objectives_secret.py`; an API scenario for DHW payment in `tests/factions/test_flows_pax_notes.py`
   or the existing objectives flow file (guard `tests/factions/test_flow_coverage.py`).
6. Activity: DHW scoring entry names the exhausted planet (`src/core/activity.py`,
   `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`, `tests/test_activity.py`).
7. `tests/rulings_status.json`; `uv run python -m src.audit.pax_coverage --write`.

## Done when

- In PAX each of the 7 objectives replaces the official one in its deck and scores only by the new condition
  (tests for met / almost met / not met); official games still use the official cards (official tests green).
- DHW in PAX cannot be scored without a matching ready planet; the planet ends exhausted and the Activity feed says so.
- Guards green: catalogue, content set, flow coverage, ruling coverage, activity.

## QA

```bash
uv run pytest -q tests/test_pax_objectives_structures.py tests/test_pax_objectives_secret.py tests/test_pax_objectives_public.py tests/test_objective_rulings.py tests/factions/test_saar.py tests/test_pax_catalogue_guard.py tests/test_pax_content_set.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_activity.py
uv run ruff check src tests
uv run mypy src/core/objective_progress.py src/core/objective_payment.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- Changing the official versions of these objectives.
- Objective rack visuals.
