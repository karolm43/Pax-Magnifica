---
id: T-0928
title: Ahk Ravin transports units with the swapped ships, in a window that says what to do
status: done
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

After the two ships of Ahk Ravin are chosen, the player sees for each ship with a cargo hold what it can take along and where it goes, chooses fighters, infantry and mechs (also from planets) with a click or on the map, and they arrive with the ship.

## Context

- The user (2026-12-25, own game, calls it serious): "ahk ravin swapuje 2 statki i może transportować przy swapie, ale transport nie działa i jest dziwnie opisany w niezrozumiały sposób".
- That game, read from a copy of the save: Carrier in 302 (2 fighters in space, 1 infantry on each of 2 planets) against a Destroyer in the home system at the position `tr` (off the board). The player answered the transport question three times and took it back twice; at the end the Carrier stood in `tr` alone.
- Rules: `docs/rules/R62.md` (Ahk Ravin), `docs/rules_tirules/F_rebellion.md` (Ahk Ravin): each ship carries up to its own capacity out of its old system, from the space area or planets; everything lands in the space area. They do not change here.
- The engine takes a right answer (`tests/factions/test_crimson.py::test_ahk_ravin_swaps_and_transports`), so the fault is on the way from the player to `cargo`:
  - `src/core/hooks/factions/crimson.py:778` `cargo_inputs` offers ground forces on planets and sends them through `offer_inputs.unit_moves`, whose form was made for ships.
  - `frontend/src/domains/map/components/hooks/useUnitDrag.ts:105` `effectKeyOf` and `:360`, and `frontend/src/domains/map/components/UnitStack/scoop.ts:68` accept only units in space: infantry on a planet can be neither dragged nor picked with Ctrl. With no active system the player then reads the advice to activate a system first.
  - `frontend/src/domains/offers/UnitMovesField.tsx`: units in space and on planets of one system fall into one row; the badge at the pointer counts "Cap 2/0" in red, because the swapped ship is not in the selection.
  - Not proven: why the two fighters in space did not travel either. Look at the target `tr` (off the board: does it glow, does it take a click and a drop?) and at an answer that is sent with units selected but not yet sent to a target.
- The texts: "Units the swapped ships transport", "Click a glowing system, choose units, then click the destination (or drag)", options like "Fighter to tr". Each ship has only one possible destination, so the player should not have to choose one.

## Steps

1. Reproduce it in the browser with the state above and write the cause of every part into `## Result` before fixing.
2. The transport question, one section per swapped ship that has capacity: "Carrier goes to <system name>. Take along (2 of 4):", then rows of units with the place they come from (space area, planet name), with the usual unit chips and + / -. No destination to pick. Full = the + is off with the reason. A ship without a cargo hold gets no section; the swapped fighter itself is not cargo.
3. The button says what happens: "Swap and take 3 units", or "Swap without cargo" when nothing is chosen. Selected units are never dropped silently.
4. On the map, click, Ctrl+click and drag of these units work too, from planets as well, and fill the same rows. No advice to activate a system while the question is open. Systems off the board work like all others.
5. The first two questions in plain words: whose ships, first ship, "swap it with". The system is called by its name, not by its position.
6. The other users of `unit_moves` (`src/core/direct_move.py`, `saar.py:601`, `ralnel.py:180`, `ralnel.py:962`) behave as before; if they share the fault with units on planets, list it.
7. Tests: the state of the user's game through the API in `tests/factions/test_flows_crimson.py` (fighters from space and infantry from two planets arrive in the space area of `tr`), both ships with cargo, capacity upgrades, too many units refused, galvanized units (62.27), save and load with the question open, another player as the target; vitest for the window and for the drag from a planet.

## Done when

- In the state of the user's game the Carrier takes 2 fighters and 2 infantry to the home system, by the window alone and by the map alone.
- The window tells which ship goes where, how much room it has and what will happen, without a position number or a word of advice about activation.
- An answer never loses chosen units without a word.
- The user accepts the window in the running game. `## Result` has the cause and `### Anti-vacuity`.

## QA

```bash
uv run pytest -q tests/factions/test_crimson.py tests/factions/test_flows_crimson.py tests/factions/test_argent.py tests/factions/test_ralnel.py tests/factions/test_saar.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/offers src/domains/map
npx vitest --run src/domains/offers src/domains/map
```

## Out of scope

- The rules of the swap, its animation, asking for the agent of another player (T-0890).
- The look of the Decisions panel (T-0909); transport in the ordinary Move Ships step.

## Result

### Risk cases (Wider checks)

- Other `unit_moves` users (`direct_move.py` / Argent Helix & Wing Transfer, `ralnel.py` Survival Instinct & Watchful Ojz, `saar.py` Rowl Sarrig) keep the old form: `tests/factions/test_argent.py`, `test_ralnel.py`, `test_saar.py` and the old `UnitMovesField.test.tsx` cases (`102|cruiser` stacks, squares, planned lines) pass. **Shared fault with planet units**: `saar.py:601` Rowl Sarrig can offer infantry produced on planets (`_rowl_units` takes `ctx["zones"]` planets); with the untouched old `effectKeyOf`/`UnitMovesField` path they still cannot be clicked/dragged from a planet on the map and same-system zones group into one row. It behaves as before; listing it as required. `direct_move.py` and `ralnel.py` only offer space ships, so they do not share it.
- Old open question in a save and today's `cargo` answer format (bots): `test_ahk_ravin_transport_question_survives_save_and_load` (serialise/load with the offer open, old `<unit>><dest>` `cargo` list accepted), existing `test_ahk_ravin_swaps_and_transports` and `test_ahk_ravin_swap_is_the_chosen_players_decision` (`cargo: []`), and the loaded snapshot 108 preview (backend offers `of3` from the save).
- Both ships with cargo: `test_ahk_ravin_both_ships_carry_with_capacity_upgrade` (unit) and `test_ahk_ravin_transports_for_another_player_as_target` (flow, two Carriers carry from both systems).
- Capacity upgrade: same `test_ahk_ravin_both_ships_carry_with_capacity_upgrade` (`cv2`, Carrier II capacity 6, six units fit on one ship).
- Too many units refused: `test_ahk_ravin_transport_refuses_too_many_units` (HTTP 422, state unchanged) and existing `test_each_swapped_ship_has_its_own_capacity`.
- Galvanized units (62.27): existing `test_ahk_ravin_owner_chooses_which_identical_units_are_galvanized` now reads the new form (same `galvanized:<pos>|<zone>|<type>` keys; mixed-group max adjusted for a swapped fighter); `test_ahk_ravin_swapped_fighter_is_not_cargo` checks the fighter itself is excluded.
- Swapped fighter itself is not cargo and `resolve_swap` stays the judge: `test_ahk_ravin_swapped_fighter_is_not_cargo`, `test_each_swapped_ship_has_its_own_capacity`, `test_a_swap_is_not_a_move`.
- Another player as the target: `test_ahk_ravin_transports_for_another_player_as_target` and existing `test_ahk_ravin_swap_is_the_chosen_players_decision`; offers stay private to that target player (unchanged offer visibility).
- Map picks from planets/space, no activation advice, no wrong `Cap` badge: `useUnitDrag.test.tsx` cargo tests (plain click, Ctrl+click, right-click, drag from a planet stack; no notice, no multiSelect, no HUD) and `UnitMovesField.test.tsx` (no map pick for cargo, effect exposes `onPick`). Browser preview: all four units picked by map clicks alone and confirmed (Carrier took 2 fighters + 2 infantry to `tr`).
- Window wording, section per hold, place rows, engine cost/full reason: `UnitMovesField.test.tsx` cargo cases (capacity 4, mech cost 2 blocked with reason, full hold block). Browser preview and two 2560x1440 shots confirm the same in the running game.
- Button text follows chosen units: `OffersModal.pools.test.tsx` cargo case and `UnitMovesField.test.tsx` `cargoUseLabel` case.
- Old answer with units selected but not assigned cannot silently drop: row clicks and map clicks write directly into the `cargo` value; there is no separate multiSelect state for cargo (`UnitMovesField.test.tsx`, `useUnitDrag.test.tsx`). Verified before the fix by selecting Fighter in the old window and pressing Confirm: POST body was `params: {"cargo":[]}`.

### Causes found in the browser (reproduced on snapshot 108 before coding)

- **Infantry on a planet could not be picked on the map**: `effectKeyOf` in `useUnitDrag.ts` returned `null` whenever `fromZone !== "space"` and `scoopStack` rejected non-space zones; `UnitMovesField` always selected rows with `fromZone: "space"` and grouped by `from|baseType` only. Ctrl+click fell through to the no-active-system branch and showed `ACTIVATE_FIRST_NOTICE`; plain click on a unit with the map pick active bubbled to `MapTile`'s `mapPick.onPick(system)`, toggling/deselecting the source system.
- **Why the two fighters in space stayed behind too**: the old window required clicking source system `302`, picking units, then clicking destination tile `tr`. `tr` is the off-board corner tile at the top right and sat under the Decisions panel; it only became a pick target after the source click. Units selected in the window/map lived in `multiSelect`, not in the `cargo` form value; confirming without assigning a destination sent `cargo: []` (reproduced: fighter selected -> Confirm -> `/bot/offers/accept` `{"params":{"cargo":[]}}`) and silently dropped them. The pointer badge showed `Cap 1/0` in red because `summarizeSelection` counted the selected unit without the swapped Carrier.
- **Window texts/rows**: `oi.unit_moves` (made for ships moving to chosen systems) produced one field with labels `Fighter I to tr`, a `Click a glowing system…` hint/advice, and `UnitMovesField` merged space and planet infantry of one system into one `Infantry I` row; `cargo_inputs` sent no ship/destination/capacity/cost sections; first/second ship option labels had no system name; the question label was `Units the swapped ships transport`.
- **Fixes**: `crimson.py` sends `cargo.ships` (ship name, destination system name, `_capacity`, groups with place, count and `cargo_capacity_used`) through new `offer_inputs.unit_cargo`, keeps option values `<unit>><dest>` and `galvanized:` keys unchanged; `cargo_groups` leaves out the swapped fighter; first/second questions use system names; `UnitMovesField` renders one section per hold with names, capacity and full reason, no destination pick; `RouteUnitChip` can block `+` with a reason while keeping right-click remove; `OffersModal` button reads `Swap and take N unit(s)` / `Swap without cargo`; `useUnitDrag` supports zoned keys (`position|zone|baseType`) and direct cargo `onPick` from planets and space, drag-drop still supported, no hand/HUD/activation notice.

### Changed files

- `src/core/hooks/factions/crimson.py` — cargo sections, names/capacity/cost, swapped fighter exclusion, plain labels.
- `src/core/offer_inputs.py` — `unit_cargo` (same answer values, extra `cargo` sections).
- `frontend/src/domains/offers/UnitMovesField.tsx`, `OffersModal.tsx` (button label), `UnitMovesField.test.tsx`, `OffersModal.pools.test.tsx`.
- `frontend/src/domains/map/components/hooks/useUnitDrag.ts`, `useUnitDrag.test.tsx`.
- `frontend/src/domains/movement/RouteUnitChip.tsx`, `frontend/src/state/appStore.ts` (optional `EffectMove.onPick`; immediate neighbours of the field/hook).
- `tests/factions/test_crimson.py`, `tests/factions/test_flows_crimson.py`.
- Shots: `frontend/test-results/T-0928/question-empty.png`, `question-filled.png` (2560x1440). Preview left running on http://127.0.0.1:5333/game (backend 8160) from `saves/t0867/ravin.seed.db` = snapshot 108.

### QA

- `uv run pytest -q tests/factions/test_crimson.py tests/factions/test_flows_crimson.py tests/factions/test_argent.py tests/factions/test_ralnel.py tests/factions/test_saar.py` — 207 passed.
- `uv run ruff check src tests` — No issues.
- `uv run mypy src tests` — No issues.
- `npx tsc --noEmit -p tsconfig.app.json` — No errors.
- `npx eslint src/domains/offers src/domains/map` — No issues.
- `npx vitest --run src/domains/offers src/domains/map` — 455 passed.
- No Playwright suite (ticket's QA); browser verification done once against the preview (empty window, window fill, map-click fill, confirm/arrival, reload).
- Skipped: full pytest suite / full e2e per test budget (orchestrator).

### Anti-vacuity

- Backend `cargo` sections: temporarily commented out `item["cargo"] = {"ships": list(ships)}` in `offer_inputs.unit_cargo`; `test_ahk_ravin_cargo_question_uses_names_and_engine_capacity` failed `KeyError: 'cargo'` at test_crimson.py:963, `test_ahk_ravin_transport_question_survives_save_and_load` at :1017, `test_ahk_ravin_user_game_transport_by_api` at test_flows_crimson.py:184, `test_ahk_ravin_transports_for_another_player_as_target` at :221 (1 passed/4 failed); restored -> 6/6 and 4/4 green.
- Backend system names in ship options: temporarily reverted `_ship_options` label to `unit_name(...)`; failed `AssertionError: assert 'Carrier I in Corneeq/Resculon' in ['Do not swap', 'Carrier I', ...]` at test_crimson.py:951 and test_flows_crimson.py:175 (0 passed/2 failed); restored -> green.
- Frontend cargo branch: temporarily disabled `if (cargo) return <CargoMovesField ...>` in `UnitMovesField.tsx`; `OfferCard` cargo test failed (`Unable to find role button name "Fighter I (Space area): 0 of 2 selected"` at OffersModal.pools.test.tsx:142), both new `UnitMovesField.test.tsx` cargo cases failed at :199 and :224 (8 passed/3 failed); restored -> 25/25 targeted green (455/455 folder).
- Frontend map planet/zoned keys: temporarily restored old space-only `effectKeyOf` in `useUnitDrag.ts`; both new cargo tests failed — `expected last "spy" call to have been called with [ '201|jord|infantry', 1 ]` at useUnitDrag.test.tsx:338 and `expected "onDrop" spy to be called ... Number of calls: 0` at :372; restored -> 12/12 green.
- Frontend button label: temporarily returned `null` from `cargoUseLabel`; `OfferCard` cargo test failed (`Unable to find role button /Swap without cargo/` at OffersModal.pools.test.tsx:141) and helper test failed (`expected null to be 'Swap without cargo'` at UnitMovesField.test.tsx:253); restored -> green.

### Open questions

- None. Saar Rowl Sarrig shares the old planet-unit map picking limitation (listed above, outside this ticket's code).

### Attempt 2 - review fixes

- **1. Pre-question Ctrl selection**: the shared `useEffectMove` hook clears `multiSelect` when the cargo field registers (`clearSelection: true`); `useUnitDrag` no longer carries an old group into the cargo drag. Test: `useUnitDrag.test.tsx` "Ahk Ravin cargo: a Ctrl selection made before the question opens does not break the drag" (prefilled `multiSelect`, drag `landed` from planet `jord` to `tile-102`, `cargo` value gets both infantry options; selection ends null).
- **2. Chosen units that disappeared**: `CargoMovesField` keeps only ids still in `input.options` (filters `raw` by `byId` and calls `onChange(chosen)` when something was dropped); `cargoUseLabel` counts only ids present in `cargoInput.options`. Test: `UnitMovesField.test.tsx` "keeps only chosen units still offered, in the field and in the button label" (initial stale id pruned, shrinking options rerender prunes and remaining unit can still be right-click removed, stale-only label reads `Swap without cargo`); `OffersModal.pools.test.tsx` cargo OfferCard rerenders with reduced options and the button reads `Swap and take 1 unit` enabled.
- **3. Field test exercises the registered callbacks**: `UnitMovesField.test.tsx` first cargo case calls the registered `effectMove.onPick` and `effectMove.onDrop` and checks `values().cargo`; new case "carries units for two ships with holds, in both directions" checks sections for two ships, `onPick`/`onDrop` in both directions and rejects a wrong-direction drop.
- **4. One `unit_moves`**: `offer_inputs.unit_cargo` removed; `unit_moves` takes optional `destination_names` and `cargo_ships`; with defaults its JSON output is byte-for-byte identical (checked against the old implementation for plain calls). `crimson.cargo_inputs` calls `oi.unit_moves(... destination_names=..., cargo_ships=...)`.
- **5. One effect-move hook**: `useEffectMove` in `UnitMovesField.tsx` owns registration, cleanup (`effectMove` null + `clearMultiSelect`), destination glow and the new selection clear for both the move-plan and cargo fields.
- **6. Dead bits removed**: `data-add-blocked` from `RouteUnitChip.tsx`; `CargoShip.ship`, `CargoGroup.zone` from `crimson.py` payload, frontend types and test fixtures. Loop matches in tests updated.
- **7. Safe fallback + notice**: `crimson._system_name` fallback is `"Unknown system"`, never the bare board position. `useUnitDrag.pickUp` again suppresses `ACTIVATE_FIRST_NOTICE` only when `effectKeyOf(effectMove, info)` is non-null; `onClickCapture`/`onContextMenuCapture` only swallow a non-cargo click when the zoned cargo key actually matches. Test: `useUnitDrag.test.tsx` "Ahk Ravin cargo: activation advice still shows for a unit the effect cannot take" (drag and Ctrl+click on `carriers` show `ACTIVATE_FIRST_NOTICE`, no `onPick`).

#### QA

- `uv run pytest -q tests/factions/test_crimson.py tests/factions/test_flows_crimson.py tests/factions/test_argent.py tests/factions/test_ralnel.py tests/factions/test_saar.py` — 207 passed.
- `uv run ruff check src tests` — No issues.
- `uv run mypy src tests` — No issues.
- `npx tsc --noEmit -p tsconfig.app.json` — No errors.
- `npx eslint src/domains/offers src/domains/map` — No issues.
- `npx vitest --run src/domains/offers src/domains/map --maxWorkers=3` — 459 passed.
- No Playwright, no build. Preview on 5333/8160 stopped (ports free).

#### Anti-vacuity (1 to 3)

- **1 (clear selection on cargo register)**: temporarily set `clearSelection: false`; novel test failed `AssertionError: expected [] to deeply equal [ '201|jord|infantry|0>102', …(1) ]` at `useUnitDrag.test.tsx:458`; restored `true` -> test passed (and full QA green).
- **2a (field pruning)**: temporarily used `const chosen = raw` and dropped the `onChange` prune effect; stale test failed `expected [ '302|space|fighter|0>tr', …(1) ] to deeply equal [ '302|space|fighter|0>tr' ]` at `UnitMovesField.test.tsx:335`; restored filter/effect.
- **2b (label filtering)**: temporarily removed `offered.has(id)` from `cargoUseLabel`; same test failed `expected 'Swap and take 1 unit' to be 'Swap without cargo'` at `UnitMovesField.test.tsx:337`; restored -> green.
- **3 (registered `onPick`/`onDrop` and two ships)**: temporarily made `pick` a no-op after its disabled guard; first cargo test failed `expected undefined to deeply equal [ '302|space|fighter|0>tr' ]` at `UnitMovesField.test.tsx:254`, two-ship test failed `expected undefined to deeply equal [ '302|space|fighter|0>tr', …(2) ]` at `:311`; restored -> 29/29 targeted and 459/459 folder green.
