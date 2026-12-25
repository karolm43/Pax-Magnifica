---
id: T-0928
title: Ahk Ravin transports units with the swapped ships, in a window that says what to do
status: open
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
