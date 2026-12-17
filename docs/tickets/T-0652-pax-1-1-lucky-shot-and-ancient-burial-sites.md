---
id: T-0652
title: PAX 1.1 adds Black Spectrum Lucky Shot (after Space Cannon Defense) and Ancient Burial Sites (trait for everyone)
status: done
owner: builder
scope: mixed
created: 2026-12-16
---

## Goal

In a PAX game the action deck holds the Black Spectrum Lucky Shot and Ancient Burial Sites instead of the official
ones. Lucky Shot is offered right after you roll Space Cannon Defense: each die destroys one other player's unit in
or next to the active system whose cost is lower than the die. Ancient Burial Sites is offered at the start of the
agenda phase: you name a planet trait and every player exhausts their planets of that trait.

## Context

- Rules: `docs/rules_pax/C_action_cards.md` new headings after T-0648 (U6, P3, P4); official rulings
  `C_action_cards/lucky-shot/1,2`, `ancient-burial-sites/1`.
- New entries in `assets/data/action_cards/black_spectrum.json` (copy the shape of `bsp_salvage`):
  - `bsp_lucky` -> `homebrewReplacesID: "lucky"`, window "After you make a space cannon roll during Space Cannon Defense", text "For each die rolled, destroy 1 of any other player's units that is in or adjacent to the active system and has a cost lower than that die's result."
  - `bsp_abs` -> `homebrewReplacesID: "abs"`, window "At the start of the agenda phase", text "Choose a planet trait. Each player exhausts each planet of that trait they control."
  Number of copies follows the official deck (the entry replaces the official card one for one).
- `assets/config/pax.json` `cards.action_cards` - add both ids.
- Official code to reuse: Lucky Shot `src/core/hooks/action_cards_units.py:64-85`, inputs
  `src/core/hooks/action_card_inputs.py:368-390`, destruction `destruction.destroy`, relic immunity check (line 80,
  `tests/test_pax_relic_immunity.py:316`); Ancient Burial Sites `src/core/hooks/reactions_agenda.py:1073-1091`
  and its agenda-start pause (`docs/rules/R54.md:47`, T-0307). Space Cannon Defense roll point: the Space Cannon
  Defense step in `src/core/invasion.py` / `src/core/space_cannon.py` (find where Direct Hit / Reflective
  Shielding hook the SCD step, `docs/rules/R54.md:47`). Unit cost: `StaticDataRegistry` unit stats (fighter and
  infantry cost 1 for 2 = 0.5 each; structures have no cost and are never targets, U6). Final die result = after
  modifiers (U6) - read it from the roll record.
- Planet traits incl. attachments: `docs/rules/R53.md:24-25`, existing trait helper used by exploration.
- Guards: `tests/factions/test_flow_coverage.py`, `tests/test_activity.py`, `tests/test_action_card_windows.py`,
  `tests/test_reaction_pause.py`, `tests/test_pax_catalogue_guard.py`, `tests/test_ruling_coverage.py`.
- Depends on T-0651 (same data file and test file), T-0650 (`pax.json`), T-0648.

## Steps

1. Data + `pax.json` as above.
2. PAX Lucky Shot: reaction after the holder's Space Cannon Defense roll (pause like Direct Hit); inputs = one target
   per die (map/unit chips, only units with cost < that die's final result, other players only, not neutral);
   effect destroys them (Sustain Damage cannot prevent, P3); register with `variant=black_spectrum`.
3. PAX Ancient Burial Sites: same agenda-start window; input = trait (3 large chips); effect exhausts every
   controlled planet with that trait for every player.
4. Activity entries for both.
5. Tests - `+tests/test_pax_lucky_shot_burial_sites.py` (target rules, cost vs modified die, structures and own
   units excluded, adjacent system allowed; trait exhausts all players, attachment trait counts, no-owner trait
   no effect); API flows in `tests/factions/test_flows_action_cards.py`; official versions unchanged.
6. `tests/rulings_status.json`; `uv run python -m src.audit.pax_coverage --write`.

## Done when

- PAX: the defender who rolled Space Cannon Defense and holds Lucky Shot gets the banner; each die destroys at most
  one legal target; official Lucky Shot unchanged in official games.
- PAX: at the start of the agenda phase Ancient Burial Sites can be played; all planets of the chosen trait of all
  players are exhausted; the speaker's first reveal waits for the pause.
- Guards green.

## QA

```bash
uv run pytest -q tests/test_pax_lucky_shot_burial_sites.py tests/factions/test_flows_action_cards.py tests/test_action_cards.py tests/test_reactions_agenda.py tests/test_reaction_pause.py tests/test_action_card_windows.py tests/test_activity.py tests/test_pax_catalogue_guard.py tests/test_pax_relic_immunity.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py
uv run ruff check src tests
uv run mypy src/core
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- Special Session (D6, Discordant Stars only).
- New dice animation: the roll is the existing Space Cannon Defense roll.

## Result

### Changed files

- `assets/data/action_cards/black_spectrum.json` - added `bsp_lucky` and `bsp_abs` (with `homebrewReplacesID` `lucky` / `abs`).
- `assets/config/pax.json` - added both ids under `cards.action_cards`.
- `src/core/hooks/action_cards_units.py` - PAX Lucky Shot effect, target helper, SCD roll reaction window condition (variant `black_spectrum`), roll claim marker.
- `src/core/hooks/action_card_inputs.py` - PAX Lucky Shot per-die target inputs (legal cost < final die result, unit chips, no structures/own/neutral).
- `src/core/hooks/reactions_agenda.py` - PAX Ancient Burial Sites inputs (3 traits) and effect (every player's controlled planets of the trait, attachments included).
- `src/core/hooks/reactions_invasion.py` - SCD after-roll window for PAX (latest `DEFENSE` log entry, even with no hits, per roll) and `LUCKY_ROLL` marker.
- `src/core/reaction_pause.py` - allows the PAX SCD after-roll window to pause; banner label "After the Space Cannon Defense roll".
- `src/core/activity.py` - `planet_exhausted` facts for PAX Ancient Burial Sites; Lucky Shot destruction uses existing `units` facts.
- `tests/test_pax_lucky_shot_burial_sites.py` - new unit/rule tests (+ `@pax_ruling` citations for all 8 new points).
- `tests/factions/test_flows_action_cards.py` - API flow scenarios for PAX Lucky Shot and Ancient Burial Sites (`@covers`).
- `tests/test_activity.py` - Activity facts tests for both cards.
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.paxActionCards.test.tsx` - Activity line tests for both cards.
- `tests/pax_rulings_status.json` - removed the 8 now-cited `todo` entries.
- `tests/test_pax_coverage.py` + `docs/PAX_COVERAGE.md` - regenerated coverage report with the two new PAX action cards (223 non-relic + 28 relics = 251 rows).

### QA

- `uv run pytest -q tests/test_pax_lucky_shot_burial_sites.py tests/factions/test_flows_action_cards.py tests/test_action_cards.py tests/test_reactions_agenda.py tests/test_reaction_pause.py tests/test_action_card_windows.py tests/test_activity.py tests/test_pax_catalogue_guard.py tests/test_pax_relic_immunity.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py` -> `1774 passed, 0 failed, 4 skipped`.
- `uv run ruff check src tests` -> no issues.
- `uv run mypy src/core` -> no issues.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` -> no errors.
- `cd frontend && npx vitest --run src/domains/game-shell/components/ActivityPanel` -> `201 passed`.
- Extra guards: `tests/test_pax_literal_guard.py`, `tests/test_pax_coverage.py`, `tests/test_pax_content_set.py`, `tests/test_pax_action_cards.py`, `tests/test_pax_windows_guard.py`, `tests/test_variants.py` -> `415 passed` (with the action-card/activity files).

### Skipped checks

- Frontend e2e not run (ticket instruction: ports busy).

### Anti-vacuity

- Disabled production changes temporarily: `lucky_shot_pax` early return, `ancient_burial_sites_pax` early return, and the PAX SCD window emit in `reactions_invasion.py`.
  - `uv run pytest -q tests/test_pax_lucky_shot_burial_sites.py tests/factions/test_flows_action_cards.py -k "lucky or burial"` -> `2 passed, 11 failed` (e.g. `tests/test_pax_lucky_shot_burial_sites.py:138 assert (False)` for the SCD window/playability; `tests/factions/test_flows_action_cards.py:1566` for Ancient Burial Sites exhausted planets).
  - Restored the three edits -> `13 passed`.
- Disabled `_card_was_played` in `src/core/activity.py` temporarily:
  - `uv run pytest -q tests/test_activity.py -k "lucky or burial"` -> `1 passed, 1 failed` (`tests/test_activity.py:3851 assert [] == [('p1', ...)]`).
  - Restored -> `2 passed`.

### Open questions

None.
