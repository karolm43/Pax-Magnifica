---
id: T-0652
title: PAX 1.1 adds Black Spectrum Lucky Shot (after Space Cannon Defense) and Ancient Burial Sites (trait for everyone)
status: open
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
