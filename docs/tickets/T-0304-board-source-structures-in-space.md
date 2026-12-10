---
id: T-0304
title: A structure missing from reinforcements can also be taken from a space area
status: blocked
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

When a player must place a PDS or space dock and has none left, they may take one from any system without their
command token - including a structure that sits in a space area (Ral Nel PDS in space, a space dock in space),
not only from planets.

## Context

- Rules: `docs/rules/R63.md:20` (after T-0300); ruling `docs/rules_tirules/R_component_limitations.md:18`
  ("remove a unit from any system that does not contain one of their command tokens"); our own Ral Nel summary
  already relies on a board PDS in a space area (`docs/rules/R62.md:473`).
- Code: generic helper `src/core/board_reinforcements.py:26-65` (`needs_board_source`, `board_sources` with the
  command-token filter `:44`, `take_from_board` `:65`); structures wrapper
  `src/core/strategy_cards/common.py:115-129` (`board_structure_sources`) drops the `"space"` zone at `:129`;
  `structure_problem(..., allow_board=True)` `:151-194` (empty-pool branch `:189-193`); `place_structure`
  `:243-284`.
- Users of the wrapper: Construction (`docs/rules/R30.md:204-208`), Reclamation/Reclaimer
  (`src/core/hooks/factions/winnu.py:163-185`), production sources. Value format for a source today:
  `<structure><<planet>`; a space-area source needs an unambiguous value (e.g. `<structure><space@<position>`) -
  check how the frontend map click resolves a source (`ProductionOrder.sources`, Construction form) before
  choosing it, and keep planet values unchanged.
- Tests: `tests/rulings_general/test_rulings_economy.py:923,976` (`rules-reference/4.1`, `notes/7`, `notes/8`).

## Steps

1. `src/core/strategy_cards/common.py` - `board_structure_sources` also lists structures in space areas of systems
   without the player's command token; the value format distinguishes space from planets; `place_structure`
   removes from the right zone.
2. `tests/rulings_general/test_rulings_economy.py` - a PDS in a space area (no command token) is a valid source; the
   same with the player's command token in that system is not.

## Done when

- A structure in a space area is offered as a board source under the same command-token rule as planets.
- Existing Construction / Reclamation / production source tests stay green.

## QA

```bash
uv run pytest -q tests/rulings_general/test_rulings_economy.py tests/factions/test_winnu.py tests/test_strategy_construction_warfare.py
uv run ruff check src/core/strategy_cards/common.py
uv run mypy src/core/strategy_cards/common.py
```

## Out of scope

- `src/core/hooks/factions/winnu.py` (T-0303); frontend (if a space-area source cannot be clicked on the map, list
  it in `## Result` for a follow-up); `docs/rules/**` (T-0300).

## Question

The backend change cannot land on its own: the Construction prompt's `board_sources` values are picked by
clicking a planet on the map, so a space-area source would be listed but never selectable - and listing it
turns the prompt into a dead end.

- `frontend/src/domains/strategy/cards/Construction.tsx:83-97` calls `useMapPick("planet", sources)`; the map
  routes a hex click only to `"system"` targets (`frontend/src/domains/map/components/MapTile.tsx:172`) and a
  planet click only to `"planet"` targets (`.../PlanetCirclesLayer.tsx:166`), so a value that is not a planet id
  never comes back to `StructurePicker`.
- `Construction.tsx:54-56` (`pickReady`) demands a non-null `source` whenever `board_sources[<structure>]` is
  non-empty, and `:134` labels it through `getPlanetData(value.source)` (undefined for a space value). With the
  only legal source in a space area (Titans/Ral Nel PDS in space - `docs/rules/R62.md:473`; a Saar floating dock),
  the placeable planet makes the secondary mandatory (`strategy_cards/construction.py:129-131`) while "Follow"
  stays disabled for ever.
- Contract today: `board_sources` values are planet ids (`tests/test_strategy_construction_warfare.py:160`).
- Also outside this ticket: `src/core/hooks/factions/winnu.py:183` (`_planet_name`) and
  `src/core/hooks/reactions_agenda.py:1354` (`_planet_label`) would render a space value as a raw id (the offer
  chips themselves stay pickable - the value is passed through to `place_structure`).

Hiding the space source from the UI dict instead does not work either: `board_sources` would be empty, `pickReady`
would pass, and `place_structure` would then reject the submission ("No ... in your reinforcements").

Which way should T-0304 go?

1. (recommended) `frontend/src/domains/strategy/cards/Construction.tsx` gains the space-area source: a hex click
   (`useMapTargets` with `systems`) for values that are a space area, the `(space)` label in the hint, and a
   frontend test; `winnu.py:183` / `reactions_agenda.py:1354` label the space source (`(space)` like
   `board_reinforcements.source_label`). Then this ticket's backend + test land in the same block.
2. Backend + test only, `board_structure_sources` returns space sources (planet values unchanged, space value e.g.
   `space@<position>`), with the Construction dead end and the raw labels accepted until a follow-up designer
   ticket. Say so explicitly if this is the wanted trade-off.

User decision 2026-12-10: deferred. The ticket stays blocked and does not block the rest of the queue.
