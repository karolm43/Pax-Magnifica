---
id: T-0647
title: PAX 1.1 data - Black Spectrum Beta 0.1 numbers-only and wording-only card texts
status: in-progress
owner: builder
scope: backend
created: 2026-12-16
---

## Goal

In a PAX game the cards whose Black Spectrum "Beta 0.1" (10.12.2026) update changes only a number or only
the wording show the new text, and objectives score at the new amounts (for example Erect a Monument now
asks for 12 resources, Intimidate Council for ships in 3 systems). No card gains a new mechanic here.

## Context

- Source: Black Spectrum spreadsheet (Google Sheets `1aHDE-dRPtuc3tgNZ7aDUJLLTwvhKU5SZUIVR5-Z1ZAk`,
  tabs "Objectives", "Action cards", "Leaders", "Unit upgrades and mechs"), compared by the director on
  2026-12-16 against `assets/data/*/black_spectrum.json`. The exact new texts are listed in Steps; copy
  them verbatim (keep `\n\n` paragraph breaks where the old entry had them).
- Decision: user 2026-12-16 - PAX takes the whole Beta 0.1 update (agendas and relics stay out, as before);
  version `pax-1.1` (T-0646).
- Numbers are read from the active card text, not hardcoded: `src/core/card_amounts.py:26-38`
  (`TEXT_AMOUNT_OBJECTIVES`), `:61-90` (`objective_amounts`), `:115-135`; progress
  `src/core/objective_progress.py:149-175,277-282,1632-1639`; payment `src/core/objective_payment.py:39-43,68-107`.
  Intimidate Council uses the text threshold `_TEXT_AMOUNT_THRESHOLD` (`objective_progress.py:1002-1010`,
  bound 1718-1722). So the data change alone moves the thresholds; tests that pin the old numbers must
  follow.
- Tests that pin old amounts (start here): `tests/test_objective_progress.py:45-55,119-126,139,154-155,205,289`,
  `tests/test_pax_objectives_public.py:192,1025,1224`, `tests/test_pax_objectives_secret.py:1040,1066,1084,1106,1139,1166,1488-1518`,
  `tests/test_pax_gate_objectives.py:258-315,551-566,1027-1045`, `tests/test_pax_kit.py:226-243`,
  `tests/test_pax_coverage.py:24-34`. Text pins: `tests/test_component_text.py`, `tests/test_text_vs_code.py`.
- Raise a Fleet: code threshold `_fixed_threshold(3)` (`objective_progress.py:1572-1574`) - meaning is unchanged
  (3 non-home systems: 5+ in one, 2+ in each of the other two); only the text changes.
- Guards: `tests/test_pax_catalogue_guard.py`, `tests/test_pax_literal_guard.py`, `tests/test_pax_coverage.py`.

## Steps

1. `assets/data/public_objectives/black_spectrum.json` - set `text` exactly:
   - `bsp_amass_wealth`: "Spend 5 influence, 5 resources, and 5 trade goods."
   - `bsp_vast_reserves`: "Spend 10 influence, 10 resources, and 10 trade goods."
   - `bsp_monument`: "Spend 12 resources."
   - `bsp_sway_council`: "Spend 12 influence."
   - `bsp_golden_age`: "Spend 24 resources."
   - `bsp_manipulate_law`: "Spend 24 influence."
   - `bsp_trade_routes`: "Spend 8 trade goods."
   - `bsp_centralize_trade`: "Spend 15 trade goods."
   - `bsp_lead`: "Spend a total of 5 tokens from your tactic and/or strategy pools."
   - `bsp_galvanize`: "Spend a total of 9 tokens from your tactic and/or strategy pools."
   - `bsp_intimidate`: "Have ships in 3 non-Fracture systems that are adjacent to Mecatol Rex."
   - `bsp_revolutionize`: "Have more neighbors than each of 2 of your neighbors."
   - `bsp_raise_fleet`: "Have non-fighter ships in 3 systems other than your home system, with 5 or more in 1 of them and 2 or more in each of the other 2."
2. `assets/data/action_cards/black_spectrum.json`:
   - `bsp_tactical_bombardment` `text`: "Choose 1 system that contains another player's ready planet and is adjacent to or contains 1 or more of your units that have BOMBARDMENT. Roll for each BOMBARDMENT ability of these units. For each hit, exhaust 1 planet controlled by another player in that system." (window stays `Action`).
   - `bsp_salvage` `window`: `At the start of the "Assign Hits" step of a space combat`; `text`: "Capture each of your opponent's ships that is destroyed during this step. Then, gain 1 trade good for each non-fighter ship you captured in this way."
3. `assets/data/leaders/black_spectrum.json` - `bsp_sardakkagent` (T'ro) `abilityText`: "You may exhaust this card to allow that player to place 2 infantry on 1 planet they control in the active system. If they do not, they may remove 1 of their infantry in the active system for each command token in their fleet pool to remove their command token from that system." (window unchanged).
4. `assets/data/units/black_spectrum.json` and `assets/data/technologies/black_spectrum.json` - the L1Z1X
   upgrade name `Super Dreadnought II` -> `Super-Dreadnought II` (entries `bsp_l1z1x_dreadnought2`, `bsp_sdn2`);
   check `rg -n "Super Dreadnought II" src frontend/src tests` and follow any name pin.
5. Wording-vs-code check (user request 2026-12-16: a wording fix is verified in code too). For every
   entry in Steps 1-4 read its implementation and confirm the code does exactly what the NEW wording says;
   where it does not, fix the code in this ticket and add a test. Points to check explicitly:
   - Salvage (`src/core/hooks/reactions_combat.py:1705-1813`): only ships destroyed during THIS "Assign Hits"
     step are captured; 1 trade good per captured NON-FIGHTER ship (`ctx["count"]` at 1813 must not count fighters).
   - Tactical Bombardment (`src/core/hooks/action_cards_economy.py:294-538`, targets
     `src/core/hooks/card_targets_economy.py:279-302`): exactly 1 system chosen; it holds another player's
     ready planet; rolls come from every BOMBARDMENT ability of your units in or adjacent to it.
   - T'ro (`src/core/hooks/factions/sardakk.py:427-547`): place 2 infantry on ONE planet; otherwise remove
     1 infantry per command token in the fleet pool, and only then the token is removed.
   - Raise a Fleet (`src/core/objective_progress.py:1406-1426`): 3 different non-home systems, one with 5+
     and each of the other two with 2+ non-fighter ships; one system cannot count twice.
   - Revolutionize Warfare (`objective_progress.py:1135-1153`): more neighbours than EACH of 2 neighbours.
   - Intimidate Council (`objective_progress.py:1089-1097`): ships, non-Fracture systems, adjacent to Mecatol.
   Record the result as a table `card | new wording clause | code file:line | matches? | test` in `## Result`.
6. Tests listed in Context - move every pinned old amount/text to the new one. Do not weaken an assertion:
   a "not yet scored at N-1, scored at N" pair keeps both sides with the new N.
7. `uv run python -m src.audit.pax_coverage --write` - regenerate `docs/PAX_COVERAGE.md`.

## Done when

- In a PAX game Erect a Monument is not scorable with 11 resources and is scorable with 12; Intimidate Council
  is not met with ships in 2 eligible systems and is met with 3 (tests in `tests/test_pax_objectives_public.py`
  / `tests/test_pax_objectives_secret.py` assert both sides).
- Every entry in Steps 1-4 carries the exact new text (a test or `tests/test_component_text.py` reads it).
- `## Result` holds the wording-vs-code table for every entry in Steps 1-4; each "no" row was fixed with a test.
- Official game unchanged: official objective tests green.
- `docs/PAX_COVERAGE.md` regenerated; status of the touched cards unchanged (`coded`).

## QA

```bash
uv run pytest -q tests/test_objective_progress.py tests/test_pax_objectives_public.py tests/test_pax_objectives_secret.py tests/test_pax_gate_objectives.py tests/test_pax_kit.py tests/test_pax_coverage.py tests/test_component_text.py tests/test_text_vs_code.py tests/test_pax_catalogue_guard.py tests/test_pax_capture.py tests/test_pax_action_cards.py tests/test_pax_leaders_b.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Cards whose mechanic changes (T-0649..T-0655), new cards (T-0650, T-0652, T-0653), the version id (T-0646).
- Agendas and relics (not taken from Black Spectrum in PAX).
- Confusing Legal Text: keeps our D7 text (user decision 2026-12-16).
- Docs prose (T-0656).
