---
id: T-0304
title: A structure missing from reinforcements can also be taken from a space area
status: open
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
