---
id: T-0304
title: A structure missing from reinforcements can also be taken from a space area
status: done
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

When a player must place a PDS or space dock and has none left, they may take one from any system without their
command token - including a structure that sits in a space area (Ral Nel PDS or space dock in space, Saar Floating
Factory), not only from planets. Offer chips and the Construction window name it "<system> (space)".

## Context

- Rules: `docs/rules/R63.md:14-21` (board sources: planets and space areas alike, value `"<position>|<zone>"`);
  ruling `docs/rules_tirules/R_component_limitations.md:18` ("remove a unit from any system that does not contain
  one of their command tokens"); Ral Nel `docs/rules/R62.md:472-473`; Saar floating dock `docs/rules/R62.md:194-201`.
- Decision history: blocked 2026-12-10 because a space value could not be picked in the Construction window
  (`Construction.tsx` used `useMapPick("planet", …)` only). User decision 2026-12-11: frontend pick first (T-0325),
  then this backend block.
- Value format (existing, `src/core/board_reinforcements.py:14,46-50`, label `source_label` `:105-116`): space
  sources are `"<position>|space"`. Planet sources of `board_structure_sources` stay bare planet ids (contract
  `tests/test_strategy_construction_warfare.py:160`). Do not invent `space@…`.
- Code: `src/core/strategy_cards/common.py:115-129` `board_structure_sources` drops `"space"` at `:129`;
  `structure_problem(..., allow_board=True)` `:151-194` (empty-pool branch `:189-193`); `place_structure` `:243-284`
  resolves a source with `planet_position(state, source)` `:274` and removes from that planet `:276-279` - it must
  also accept `"<position>|space"` and remove from the space area. Generic helper:
  `src/core/board_reinforcements.py:26-65` (`board_sources` command-token filter `:44`, `take_from_board` `:65`).
- Labels that would show a raw `"pos|space"`: `src/core/hooks/factions/winnu.py:109-110` `_planet_name`;
  `src/core/hooks/reactions_agenda.py:1345-1356` via `_planet_label`
  (`src/core/hooks/action_card_inputs.py:122-127` -> `card_labels.planet_name` `src/core/hooks/card_labels.py:16-29`).
  Fix both through `board_reinforcements.source_label` for space values (one helper, no copy).
- Tests: `tests/rulings_general/test_rulings_economy.py:923,976` (`rules-reference/4.1`, `notes/7`, `notes/8`),
  `tests/test_strategy_construction_warfare.py:144,168`.

## Steps

1. `src/core/strategy_cards/common.py` - `board_structure_sources` also lists `"<position>|space"` for structures
   in space areas of systems without the player's command token; `place_structure` removes from the right zone.
2. `src/core/hooks/card_labels.py` (or the single label helper the two callers share) and
   `src/core/hooks/factions/winnu.py` - a space value renders as "<system> (space)".
3. `tests/rulings_general/test_rulings_economy.py` - a PDS in a space area (no command token) is a valid source and
   is removed from space; the same with the player's command token there is not offered.
4. `tests/test_strategy_construction_warfare.py` - Construction with an empty pool and only a Saar floating dock in
   space: the source is offered as `"<position>|space"` and placing works.

## Done when

- A structure in a space area is offered as a board source under the same command-token rule as planets, placed
  correctly, and labelled "(space)".
- Existing Construction / Reclamation / production source tests stay green; the frontend from T-0325 submits the
  value unchanged.
- Anti-vacuity: restoring the `"space"` filter at `common.py:129` fails the new tests.

## QA

```bash
uv run pytest -q tests/rulings_general/test_rulings_economy.py tests/factions/test_winnu.py tests/test_strategy_construction_warfare.py tests/factions/test_ralnel.py tests/factions/test_saar.py
uv run ruff check src/core/strategy_cards/common.py src/core/hooks/card_labels.py src/core/hooks/factions/winnu.py
uv run mypy src/core/strategy_cards/common.py src/core/hooks/card_labels.py src/core/hooks/factions/winnu.py
```

## Out of scope

- Frontend (T-0325), `docs/rules/**`, production overlay sources (already handle space).

## Result

- **Offer** (`src/core/strategy_cards/common.py`): `board_structure_sources` no longer drops
  `"space"` - planet sources stay bare planet ids (existing contract), a structure in a space
  area is offered as `"<position>|space"`, under the same `board_sources` command-token rule;
  the target planet is still excluded. `place_structure` (and `_place_mech_instead`) remove the
  structure through the new `_take_board_structure` helper, which routes both bare planet ids
  and `"<position>|space"` through the central `board_reinforcements.take_from_board`, so the
  piece leaves the right zone (planet or space area).
- **Label**: `card_labels.planet_name(registry, planet_id, state=None)` and
  `card_labels.describe_planet` route a `"<position>|<zone>"` board source through the single
  `board_reinforcements.source_label` helper - a space area renders `"<system> (space)"`, never
  the raw value. Winnu `_planet_name(registry, planet, state=None)` delegates to
  `card_labels.planet_name`, and `_variants` passes `state`, so Reclamation/Reclaimer options
  read "moved from <system> (space)". The shared-helper route through `describe_planet` also
  covers the `reactions_agenda` Construction Rider path (`_planet_label` ->
  `describe_planet`), so **no change was needed in `reactions_agenda.py` /
  `action_card_inputs.py`**.
- **Tests**: `tests/rulings_general/test_rulings_economy.py` -
  `test_a_structure_in_a_space_area_is_a_board_source` (PDS in space with an empty pool is
  offered as `"000|space"`, labelled "(space)" via both `describe_planet` and Winnu
  `_variants`, and removed from space on placement; the same structure in a system with the
  player's command token is not offered and is refused by `place_structure`).
  `tests/test_strategy_construction_warfare.py` -
  `test_construction_empty_pool_takes_floating_dock_from_space` (Construction, empty Saar pool,
  only source is the floating dock in space: `board_sources == ["102|space"]`, placing works
  and the dock leaves the 102 space area).
- **QA** (exact commands from `## QA`, run in this session):
  - `uv run pytest -q tests/rulings_general/test_rulings_economy.py tests/factions/test_winnu.py tests/test_strategy_construction_warfare.py tests/factions/test_ralnel.py tests/factions/test_saar.py` -> **197 passed**.
  - `uv run ruff check src/core/strategy_cards/common.py src/core/hooks/card_labels.py src/core/hooks/factions/winnu.py` -> **All checks passed!**
  - `uv run mypy src/core/strategy_cards/common.py src/core/hooks/card_labels.py src/core/hooks/factions/winnu.py` -> **Success: no issues found in 3 source files**.
  - Skipped: none of the ticket QA commands. Broader suites (full backend/frontend) were not run - out of ticket scope.

### Anti-vacuity

Restored the `"space"` filter in `board_structure_sources` (skip space zones) by editing
`src/core/strategy_cards/common.py` only, then ran the two new tests - both failed:

- `test_a_structure_in_a_space_area_is_a_board_source`:
  `tests/rulings_general/test_rulings_economy.py:1026` -
  `assert board_structure_sources(state, "p1", "pds", "target") == ["000|space", "home"]`
  failed with `At index 0 diff: 'home' != '000|space'`.
- `test_construction_empty_pool_takes_floating_dock_from_space`:
  `tests/test_strategy_construction_warfare.py:214` -
  `assert prompt["options"]["board_sources"]["spacedock"] == ["102|space"]`
  failed with `assert [] == ['102|space']`.

Then restored the production change; the full QA pytest command above is green (197 passed).
