---
id: T-0206
title: Graviton Laser System planetary-shield sustain and Integrated Economy adjacent placement
status: done
owner: builder
scope: mixed
created: 2026-12-07
---

## Goal

With PAX Graviton Laser System, units with PLANETARY SHIELD gain SUSTAIN DAMAGE and may cancel hits against any of
your units in the same system; with PAX Integrated Economy, for every 2 of your structures on the board one produced
unit may be placed in an adjacent system that contains your units.

## Context

- Rulings: `docs/rules_pax/C_technology.md#Graviton Laser System` ([C] any hit against any of your units in that
  system), `#Integrated Economy` ([C] floor(structures/2) units, adjacent to the producing system, systems with your
  units).
- Gaps: `src/core/hooks/technologies_pax.py:239-243` (no structure hit-assignment model),
  `:1332-1337` (no production-window placement field). Central points: `src/core/battle.py` hit assignment,
  `src/core/production.py` placement.
- Lane D, after T-0205 (shares `battle.py`), before T-0207 (shares `production.py`).

## Steps

1. Graviton: a sustain option for planetary-shield units in the hit assignment (central, hook-driven).
2. Integrated Economy: a placement field in the production window plan (`production.produce`), validated by the count.
3. Remove both `declare_partial`; regenerate `docs/PAX_COVERAGE.md`; tests in `tests/test_pax_tech_generic_a.py`,
   `tests/test_pax_tech_generic_b.py`; the window data the UI needs is listed in the Result for phase 5.
4. Frontend helper only: `frontend/src/api/useBoardEditor.ts` gains the optional `adjacent` argument (the
   production-window and hit-assignment UI itself stays phase 5).

## Done when

- Both `coded`; tests green.

## QA

```bash
uv run pytest -q tests/test_pax_tech_generic_a.py tests/test_pax_tech_generic_b.py tests/test_battle.py tests/test_production.py tests/test_tickets.py
uv run ruff check src/core/hooks/technologies_pax.py src/core/battle.py src/core/production.py
uv run mypy src/core/hooks/technologies_pax.py src/core/battle.py src/core/production.py
```

## Out of scope

- the production window and hit-assignment UI (phase 5); only the `useBoardEditor.ts` API helper is in scope.

## Result

### What changed

- **Graviton Laser System** — new hook point `POINT_COMBAT_PLANETARY_SHIELD`
  (`combat.planetary_shield_sustain`, PERMIT) registered for the PAX card in
  `src/core/hooks/technologies_pax.py`. `battle_units.hit_shields` now adds a _shield_ row for the
  player's non-ship units with PLANETARY SHIELD anywhere in the combat's system (space combat and
  ground combat alike); the row has SUSTAIN DAMAGE, never takes/destroys a hit itself, and its
  sustain cancels a hit assigned to ANY of the player's units there (the C_technology ruling). The
  row spans every zone, so used shields are marked damaged where they stand (status phase repairs
  them). A unit that already has SUSTAIN DAMAGE (Hel-Titan) is not doubled. `declare_partial`
  removed; `coded`.
- **Integrated Economy** — `production.produce(adjacent=Sequence[AdjacentPlacement])` places up to
  `production.integrated_economy_allowance` = floor(structures / 2) produced units in systems
  adjacent (player adjacency) to the producing one that contain the player's units; ships go to
  space, ground forces onto a planet the player controls there. **Only when the PRODUCTION use is
  in the player's home system** (the card's own condition), through `board_graph.is_home_for_player`
  — a non-home dock, its own ACTION included, gets no allowance. A ship placement follows the
  production rules of the target system (`production.ship_placement_allowed` → `producible_ships`,
  the Sling Relay call): a blockaded system is refused, a ground force is not (a blockade stops
  ships only). The units still count for the limit, the budget, the reinforcements and for
  "produced in this production": adjacent placements live in the new
  `GameState.production_adjacent` (`{position: {zone: {type: n}}}`), read by `used_by_type` and the
  free-small-unit counters; `production_placed` stays a pure zone-keyed store. Helpers
  `player_structures`, `pax_technology` (shared by `sarween_pax`), `integrated_economy_destinations`,
  `validate_adjacent`, `ship_placement_allowed`, `has_units_at` (also used by Sling Relay's
  `_sr_adjacent` — one "system contains your units" rule). `declare_partial` removed; `coded`.
- API: `ProduceRequest.adjacent` (`ProduceAdjacentItem`), passed by `/tactical/produce`; the
  production window view serves `integratedEconomy: {allowance, destinations}` (empty/0 outside the
  home system); `useBoardEditor.produce` takes the optional `adjacent` argument.
- Docs: `docs/rules_pax/C_technology.md` — the Integrated Economy summary now keeps the
  "in your home system" condition, plus new points for the blockade rule and the ⚠️ ASSUMPTION on
  the ground-force zone; both `## Implementation gaps` bullets that this ticket fixed are gone.
  `docs/PAX_COVERAGE.md` regenerated, diff reduced to the two rows (`bsp_gls`, `bsp_ie`) and the
  two summary counts (unrelated rows from the parallel lane's uncommitted action-card work
  reverted). `docs/POKRYCIE_HOOKOW.md` + `docs/pokrycie_hookow/hooki.md` regenerated with
  `uv run python -m src.audit.hook_coverage --write` (the committed snapshot was stale, hence the
  large diff; the new `combat.planetary_shield_sustain` row is in it). `OKNA_CZASOWE.md` untouched
  (timing not affected; its pending regeneration belongs to the exhaust lane).
- Encoding: removed the accidental UTF-8 BOM from `tests/test_pax_tech_generic_a.py`,
  `tests/test_pax_tech_generic_b.py` and `docs/rules_pax/C_technology.md`, and repaired the
  double-encoded `Â§` in the two test files.

Changed files: `src/core/rules_hooks.py`, `src/core/battle_units.py`,
`src/core/hooks/technologies_pax.py`, `src/core/production.py`, `src/core/game_state.py`,
`src/core/tactical.py`, `src/core/strategy_cards/common.py`, `src/api/schemas/tactical.py`,
`src/api/routers/tactical.py`, `src/api/routers/production.py`,
`frontend/src/api/useBoardEditor.ts`, `docs/rules_pax/C_technology.md`, `docs/PAX_COVERAGE.md`,
`docs/POKRYCIE_HOOKOW.md`, `docs/pokrycie_hookow/hooki.md`, `tests/test_pax_tech_generic_a.py`,
`tests/test_pax_tech_generic_b.py`, `tests/test_activity.py` (append), `tests/test_pax_coverage.py`,
`tests/test_pax_literal_guard.py`.


### QA

- Ticket command: `uv run pytest -q tests/test_pax_tech_generic_a.py tests/test_pax_tech_generic_b.py
  tests/test_battle.py tests/test_production.py tests/test_tickets.py` → **134 passed** (one earlier
  run flagged `T-0214`, another lane's blocked ticket without a `## Question`; fixed by that lane).
- Review set: `uv run pytest -q tests/test_activity.py tests/test_pax_literal_guard.py
  tests/test_production.py tests/test_pax_tech_generic_b.py` → 170 passed; with
  `tests/test_pax_tech_generic_a.py` → 183 passed; the whole reviewed batch (incl.
  `tests/test_tickets.py` before T-0214 appeared) → **243 passed**.
- `uv run ruff check` on every touched Python file (core, API, tests) → clean;
  `uv run mypy` on the 10 touched source modules (`production`, `battle_units`,
  `hooks/technologies_pax`, `rules_hooks`, `game_state`, `tactical`, `strategy_cards/common`, the
  three API files) → clean.
- Full backend suite without the bot simulations: `uv run pytest -q -n auto --dist worksteal
  --ignore=tests/engine` → **8990 passed, 112 skipped** (the parallel lane was writing tests during
  one earlier run: a collection mismatch and two of its brand-new `test_activity` cases flapped;
  re-runs green).
- Frontend: `npx tsc --noEmit -p tsconfig.app.json` → clean; `npx eslint
  src/api/useBoardEditor.ts` → clean.
- Guards re-run green: `tests/test_pax_coverage.py` (gls assertions flipped to `coded`) and the
  six `test_pax_gate_*` files + `test_pax_catalogue_guard.py` + `test_pax_content_set.py`
  (1347 passed before the review round; the review did not touch those gates).
- `uv run python -m src.audit.hook_coverage --write` → regenerated; `timing_catalog` not run for
  a T-0206 change (no timing point added; its pending diff belongs to the exhaust lane and was
  left untouched).
- Not run: `tests/engine/` (slow bot simulations, untouched by this ticket).

### Anti-vacuity

1. **Graviton** — commented the `_planetary_shield_shields(...)` line out of
   `battle_units.hit_shields`:
   - `test_pax_graviton_planetary_shield_cancels_a_hit_on_another_unit` failed at
     `assert units["pds"].shield and units["pds"].sustainable == 1` → `KeyError: 'pds'`.
   - `test_pax_graviton_shield_cancels_a_ground_combat_hit` failed in `battle.plan_losses`
     (`battle.py:1748`) → `ValueError: You have no pds in this combat.`
   - **battle view**: `test_pax_graviton_pds_shows_in_the_battle_view` failed at
     `assert len(rows) == 1` → `assert 0 == 1` (no PDS row from `/tactical/battle`).
   - Restored → `4 passed` (graviton core) + battle-view test green.
2. **Integrated Economy placement** — temporarily set `adjacent_items = []` in
   `production.produce`:
   - `test_pax_integrated_economy_places_a_produced_unit_in_an_adjacent_system` failed:
     `assert {'fighter': 1} == {'fighter': 1, 'destroyer': 1}` (and the `production_adjacent`
     assertion would fail on the store).
   - `test_pax_integrated_economy_ground_force_needs_a_planet_you_control_there` failed (no
     infantry at the destination).
   - `test_pax_integrated_economy_adjacent_ship_respects_the_blockade`,
     `test_pax_integrated_economy_view_offers_adjacent_systems` and the new
     `test_pax_integrated_economy_adjacent_placement_reaches_the_feed` failed (the last one:
     `KeyError: 'destroyer'` after `production.produce`).
   - Restored → `10 passed`.
3. **Home-system gate** — temporarily dropped the `board_graph.is_home_for_player` condition:
   `test_pax_integrated_economy_needs_a_home_system_production` failed at
   `assert production.integrated_economy_allowance(away, …) == 0` → `assert 2 == 0`. Restored →
   green.
4. **Blockade** — temporarily skipped `ship_placement_allowed` in `validate_adjacent`:
   `test_pax_integrated_economy_adjacent_ship_respects_the_blockade` failed with
   `Failed: DID NOT RAISE ValueError`. Restored → green.

### UI for the designer

- **Production window (`ProductionOverlay`)** — the view now carries
  `integratedEconomy: { allowance: number, destinations: { position: string, planets: string[] }[] }`.
  It is 0/empty unless the PRODUCTION use is in the home system (the card's condition) and the
  player owns the card. A plain field on the order rows: per produced unit choose one of
  `destinations` (for a ground force also a planet from its `planets`), never more than `allowance`
  in total; `useBoardEditor.produce(faction, orders, spend, …, adjacent)` already sends
  `adjacent: [{ position, baseType, count, zone }]` to `POST /tactical/produce`.
- **Combat Assign Hits window** — no new window. A PDS with PAX Graviton now shows up in
  `BattleSideView.units` as `shield: true, sustain: true, sustainable: 1` (the Quantum Manipulator
  shape); the existing assign form can spend it. A distinct PDS caption/icon would be a
  designer-only nicety.

### Open questions / assumptions

- ⚠️ ASSUMPTION (also in `docs/rules_pax/C_technology.md`): the card names only the _system_ for
  the fresh placement, so a produced ground force goes onto a planet the player controls in the
  destination system; a destination with no controlled planet accepts ships only. User decision
  pending.
- The home-system condition is the TRUE home system (`board_graph.is_home_for_player(position=…)`);
  a PAX Space Dock II / Floating Factory II treated home does not qualify (that treatment is the
  Sarween/Dock text). Say so if the user wants the treated home to count.
- `uv run mypy tests/test_activity.py` still reports one error at line 1482
  (`state.decks.content_set = variants.PAX`) from another lane's uncommitted tests in the same
  file; the T-0206 test appended by this lane is clean (the file is append-only for this lane).

