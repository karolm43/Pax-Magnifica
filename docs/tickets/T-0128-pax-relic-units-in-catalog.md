---
id: T-0128
title: PAX relic units — Tyrant's Lament is a ship, Plenary Orbital is a space dock
status: review
owner: builder
scope: backend
created: 2026-12-06
---

## Goal

A player who deploys **Tyrant's Lament** has a real ship: it moves (move 2), fights in space combat (3 dice on
5), fires AFB and SPACE CANNON, takes hits and SUSTAIN DAMAGE, counts toward the fleet pool and toward "ships"
objectives, and blocks or contests a system like any other ship. A player who deploys **Plenary Orbital** has a
real space dock on that planet. It takes the planet's one dock slot, counts for every space-dock rule and
objective, and is a structure for coexistence and conquest. Today the engine ignores both units outside the
relic's own hooks.

## Context

- Rulings report (Savant, 2026-12-06, session `ses_db5b1ff97ffePPVd7JlakiRLsz`): **no `docs/rules_tirules/`
  entry exists for either card**. The card text in `assets/` is the only source. The official templates are
  "non-fighter ship" (`R_ships.md:10`, `R_fleet_pool.md:10`) and "space dock / structure" (`R_space_dock.md:8,15,19`,
  `R_structures.md:8,10,14`). `R_units.md:29`: a unit counts as its base unit type for all purposes.
  `docs/rules/R59.md:60-61` and `R67.md:353-355` agree with those rulings.
- Data: `assets/data/units/absol.json:2-33`. `plenaryorbital` has `isStructure`, `productionValue 10`,
  `capacityValue 8`, `fleetSupplyBonus 2`, `planetaryShield`; the relic text calls it "PLENARY ORBITAL (Space Dock)"
  (`assets/data/relics/absol.json:59`). `tyrantslament` has `isShip`, move 2, combat 5x3, AFB 5x3, SC 5x3,
  sustain, and the card says it is not a flagship (`relics/absol.json:176`).
- **User decisions 2026-12-06** (all three were `⚠️ ASSUMPTION` in the report and are now settled):
  1. Plenary Orbital is a space dock **for every rule**: it takes the planet's one dock slot, and it counts for
     "space dock" objectives, Sarween Tools, PRODUCTION, coexistence and every "contains a space dock" check.
  2. Tyrant's Lament is a normal non-fighter ship: it counts toward the fleet pool, fights and can be hit.
  3. "Not affected by anomalies" covers **every** anomaly effect (no asteroid/supernova ban, no gravity-rift roll
     and no rift +1, the nebula neither stops it nor changes its combat). This is **out of scope here** and goes
     to a follow-up ticket, recorded so the decision is not asked again.
- Root cause: `src/core/unit_catalog.py:22-34` `PLACEMENT_BY_BASE_TYPE` lacks both base types, so
  `is_space_unit` (`:117-119`) is False for both. `ASYNC_ID_BY_BASE_TYPE` (`:37-49`) and `UNIT_CAP_BY_ASYNC_ID`
  (`:84-96`) lack them too.
- Readers that mis-handle them (from the report, confirm each one):
  - Tyrant as a ship: `fleet_pool.py:36-38,50-59,155-157`; `combat.py:245-248`; `battle_units.py:226-231`;
    `ship_roles.py:155-158`; `objective_events.py:423-424` (used `:433,:607`); `capture.py:87-96`;
    `floating_structures.py:92-94`; `production.py:105` (`SHIP_TYPES`, used `:424,:543`);
    `src/api/web_data.py:52,392`.
  - Plenary as a space dock: `strategy_cards/common.py:86,99-104` (one dock per planet);
    `objective_progress.py:80,556,728,814,894-895,931-938`; `coexistence.py:40,45,69`;
    `capture.py:26,90,333,369`; `movement.py:76,108`; `capacity.py:170-174`;
    `board_graph.py:249-262,332-334,383`; `production.py:1112,1122,1148`;
    `reactions_invasion.py:415-419,839-844`; `technology.py:935-946`.
  - Already right (do not break): `agenda_phase.py:477-500`, `army_strength.py:56`, `technologies_pax.py:727`,
    `technologies_passive.py:425` read `is_structure`; `invasion.py:712-716`; `production.py:289-294,411-427`.
- Current relic code: `src/core/hooks/relics_pax_b.py:986-1202` (ad-hoc dock check `:986-990`, capacity bonus
  `:1044-1053`, fleet bonus `:1056-1069` built on `fleet_pool.non_fighter_ships`).

## Steps

1. **One data-driven "counts as" for Plenary Orbital.** Add a data field to the `plenaryorbital` entry in
   `assets/data/units/absol.json` (for example `"countsAs": "spacedock"`; follow the T-0113 `treatedHomeScope`
   precedent), read it into the unit definition, and add **one** central predicate in `unit_catalog.py` (for
   example `is_space_dock(base_type, registry)` or `counts_as(base_type)`). Never list `"plenaryorbital"` in the
   readers.
2. `unit_catalog.py`: add both base types to `PLACEMENT_BY_BASE_TYPE` (Tyrant → SPACE, Plenary → PLANET), plus
   `ASYNC_ID_BY_BASE_TYPE`. Add `UNIT_CAP_BY_ASYNC_ID` = 1 each if the cap table needs an entry (one physical
   copy of each relic).
3. Route every Plenary reader listed above that compares with the literal `"spacedock"` through the new
   predicate. Keep the official behaviour byte-identical when no Plenary is on the board.
4. Check every Tyrant reader listed above now treats it as a non-fighter ship. Fix the ones that use their own
   list instead of `is_space_unit` / `PLACEMENT_BY_BASE_TYPE`. `production.SHIP_TYPES` must **not** make Tyrant's
   Lament producible: it only enters play by DEPLOY.
5. `relics_pax_b.py`: drop the ad-hoc dock check (`:986-990`) in favour of the predicate. The Plenary fleet
   bonus must now also cover Tyrant's Lament as a non-fighter ship.
6. `web_data.py:52,392`: both units get a correct zone (space / planet) in the document the frontend renders.
   Sprites are out of scope.
7. Tests in `tests/test_pax_relics_b.py` (plus `tests/test_fleet_pool.py` where it fits). Each must drive the
   real path:
   - Tyrant's Lament alone in a system vs an enemy ship → space combat starts, rolls 3 dice, and can take and
     sustain a hit.
   - It counts toward the fleet pool (over the limit → the normal fleet-pool removal).
   - It counts for a "ships in N systems" objective.
   - It cannot be produced.
   - Plenary Orbital: a second space dock cannot be placed on that planet; it counts for a space-dock objective;
     the planet keeps its structure for coexistence; Sarween Tools counts it.
   - Plenary purge when destroyed (currently untested); Tyrant purge when captured (currently untested).
   - An official game with neither unit behaves exactly as before (the existing suites stay green).

## Done when

- Tyrant's Lament fights, takes hits, counts toward the fleet pool and ships objectives, and is not producible.
- Plenary Orbital is a space dock in every rule listed in user decision 1.
- No reader names either base type literally; the "counts as space dock" fact comes from data.
- Both `partial` declarations stay (action-card / faction-ability / anomaly immunity are still not automated);
  the `declare_partial` reasons mention that the catalog part is now done.

## QA

```bash
uv run pytest -q tests/test_pax_relics_b.py tests/test_fleet_pool.py tests/test_unit_catalog*.py
uv run pytest -q tests/test_pax_literal_guard.py tests/test_no_hardcoded_data_guard.py tests/factions/test_flow_coverage.py tests/test_activity.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

The full suite has 5 **known** failures from the uncommitted T-0125 work in the shared tree:
`test_pax_literal_guard.py`, `test_no_hardcoded_data_guard.py`, `test_settle_label_classification.py`,
`test_pax_agendas_1.py::test_judicial_abolishment_against` and
`test_agenda_deck_variants.py::test_absol_laws_reach_laws_in_play_and_player_area`. Those are not yours. Every
other failure is. Run the guards on a clean checkout of your commit as well
(`git worktree add --detach`).

## Out of scope

- "Not affected by anomalies / action cards / faction abilities / technologies" (Tyrant's Lament) and "cannot be
  affected by opponent's action cards" (Plenary Orbital). These need per-unit immunity points; a follow-up
  ticket will carry user decision 3.
- Frontend sprites and any `frontend/` change.
- **Every T-0125 hunk in the working tree** (agenda / law / api / engine files, `law_tokens.py`,
  `agendas_pax_3.py`, the law part of `card_amounts.py`). Never stage them. Also leave `docs/PAX_COVERAGE.md`,
  `docs/tickets/QUEUE.md`, `docs/handoff/*`, `tmp_*`, `paxdump*`, `own.patch` alone.

## Result

Changed files:
- `src/core/unit_catalog.py` — added `tyrantslament` (SPACE) and `plenaryorbital` (PLANET) to
  `PLACEMENT_BY_BASE_TYPE` / `ASYNC_ID_BY_BASE_TYPE` / `UNIT_CAP_BY_ASYNC_ID`; added
  `is_space_dock`, `space_dock_base_types`, `is_structure_unit` predicates (data-driven via `countsAs`).
- `src/core/models.py` — added `counts_as` (`countsAs`) field to `UnitDef`.
- `assets/data/units/absol.json` — added `"countsAs": "spacedock"` to the `plenaryorbital` entry only.
- Readers routed through the predicate / space-dock base types: `capture.py`, `coexistence.py`,
  `movement.py`, `capacity.py`, `board_graph.py`, `objective_progress.py`, `technology.py`,
  `production.py` (`SHIP_TYPES` excludes relic ships; produce rejects relic units), `strategy_cards/common.py`,
  `hooks/reactions_invasion.py`.
- `src/core/hooks/relics_pax_b.py` — ad-hoc dock check replaced by `is_space_dock`; removed redundant
  capacity hook (now handled by the spacedock mechanism); fleet bonus unchanged (Tyrant now counts as
  a non-fighter ship via placement). Updated both `declare_partial` reasons.
- `tests/rulings_general/test_rulings_tech.py` — classification sets updated for the two new base types.

QA:
- `uv run pytest -q tests/test_pax_relics_b.py tests/test_fleet_pool.py` — 59 passed.
- `uv run pytest -q tests/test_pax_literal_guard.py tests/test_no_hardcoded_data_guard.py tests/factions/test_flow_coverage.py tests/test_activity.py` — 101 passed, 2 failed
  (known T-0125: literal guard, no_hardcoded guard).
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` — 8461 passed, 5 failed
  (all known T-0125: card_amounts laws, settle label, pax literal guard, judicial abolishment, agenda deck variants).
- `uv run ruff check` on changed src files — no issues.
- `uv run mypy` on changed src files — no issues.

Follow-up commit `1a2260b`: added real-path tests (Tyrant combat/fleet-pool/objective/produce/purge;
Plenary dock-block/objective/coexistence/purge), moved unit_catalog imports to module level,
simplified produce() rejection. Guards green on clean checkout.

Per-reader handling:
- fleet_pool.py: Tyrant counts (PLACEMENT SPACE) in counts_toward_pool/non_fighter_ships; Plenary fleet bonus via hook uses non_fighter_ships which now includes Tyrant.
- combat.py / battle_units.py / ship_roles.py: Tyrant is a space unit (is_space_unit) -> fights, rolls 3 dice, takes/sustains hits; Plenary planet placement -> not a ship.
- objective_events.py: Tyrant counts as ship (_is_ship uses PLACEMENT); Plenary counts as space dock via objective_progress.
- web_data.py: no unit-type classification change needed; space_units/planet_units serialize by zone automatically.
- strategy_cards/common.py: Plenary counts toward the one-dock-per-planet limit.
- objective_progress.py: Plenary counts for space-dock objectives and coexistence/ground-stack checks.
- coexistence.py: Plenary is a structure (exposed/destroyed rules).
- capture.py: Plenary is a structure (not capturable); docks include Plenary.
- movement.py: Plenary is a structure for transported-structure rule.
- capacity.py: Plenary's dock capacity counted via space-dock base types.
- board_graph.py: Plenary treated as dock for home/treated checks.
- production.py: Tyrant excluded from SHIP_TYPES and produce(); Plenary excluded (space dock) from production.
- technology.py: Plenary blocks dock placement on its planet.
- reactions_invasion.py: Plenary enumerated as a dock.
- relics_pax_b.py: ad-hoc dock check replaced by predicate; capacity hook removed (catalog handles it).

Latest commit: `ce5eadb`.
Skipped: frontend QA (out of scope, no frontend changes). Engine tests ignored per QA contract.

Open questions: none.
