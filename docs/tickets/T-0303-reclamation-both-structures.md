---
id: T-0303
title: Reclamation places both the PDS and the space dock, never one by choice
status: open
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

After the Winnu gain Mecatol Rex in a tactical action, Reclamation offers one thing: place 1 PDS and 1 space dock
there (or decline). A structure missing from reinforcements comes from the board as for every placement; if it
cannot, only the other one is placed. "PDS only" / "dock only" options disappear.

## Context

- Rules: `docs/rules/R62.md:90` (after T-0300), `docs/rules/R63.md:20`. User decision 2026-12-09 (final): both;
  missing one -> taken from a system without the Winnu command token; no source -> not placed, the other still is.
- Card text `assets/data/abilities/base.json:235`. Rulings `docs/rules_tirules/F_winnu.md:10` (after Production;
  a placed dock cannot produce this action), `docs/rules_tirules/R_component_limitations.md:18`.
- Code `src/core/hooks/factions/winnu.py`:
  - `_structure_options` `:163-167` (`structure_problem(allow_board=True)`), `_variants` `:173-185`
    (`pds<<planet>` / `spacedock<<planet>` board-source values), `_place_parts` `:188`;
  - `_gained_mecatol` `:197-203` (offer appears when at least one is placeable - keep);
  - `reclamation_inputs` `:206-220`: `:213-218` build `pds+spacedock` only when both are placeable, then `:219`
    appends the single-structure options - the bug; `always=True` `:220` keeps the decline;
  - effect `TACTICAL_ACTION/END` `:223-231`, docstring `:228-231`.
- Board-source helper (do not change here): `src/core/board_reinforcements.py:26-65`,
  `src/core/strategy_cards/common.py:115-194` (T-0304 widens it to space areas).
- Tests: `tests/factions/test_winnu.py:104-135` (`:125` asserts a single-dock option - will change; `:131-135`
  already expect `["pds"]` when the dock has no source), `tests/factions/test_rulings_winnu.py:105-123`,
  `tests/factions/test_flows_winnu.py:43-56`.
- Do NOT touch Reclaimer (Winnu mech, `assets/data/units/pok.json:1310`, "PDS **or** space dock").

## Steps

1. `src/core/hooks/factions/winnu.py` `reclamation_inputs` - options are only the combinations of both structures
   (each with its source variants); when exactly one is placeable, that one alone (no choice); remove `:219`.
   Docstring states both-or-what-is-placeable.
2. `tests/factions/test_winnu.py` - no single-structure option when both are placeable; dock missing from
   reinforcements with a board source -> combined option with `spacedock<<planet>`; dock with no source -> only
   the PDS option; neither -> no offer.

## Done when

- The Reclamation offer never lists "PDS only" / "dock only" while both can be placed.
- `tests/factions/test_winnu.py`, `test_rulings_winnu.py`, `test_flows_winnu.py` green.

## QA

```bash
uv run pytest -q tests/factions/test_winnu.py tests/factions/test_rulings_winnu.py tests/factions/test_flows_winnu.py
uv run ruff check src/core/hooks/factions/winnu.py
uv run mypy src/core/hooks/factions/winnu.py
```

## Out of scope

- Reclaimer; `src/core/strategy_cards/common.py` (T-0304); `docs/rules/**` (T-0300).
