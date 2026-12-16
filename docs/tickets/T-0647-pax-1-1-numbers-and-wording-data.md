---
id: T-0647
title: PAX 1.1 data - Black Spectrum Beta 0.1 numbers-only and wording-only card texts
status: done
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
- User decision 2026-12-16 (attempt 2): Raise a Fleet in PAX 1.1 takes the plain reading of the beta 0.1 text -
  all three systems only must not be the scorer's own home system; ships in another player's home system count.
  The official Raise a Fleet is unchanged.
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

## Result

status: done. Data-only change plus test pins; no core code change was required by the wording check
(`docs/PAX_COVERAGE.md` status of every touched card stays `coded`).

### Changed files

- `assets/data/public_objectives/black_spectrum.json`
- `assets/data/action_cards/black_spectrum.json`
- `assets/data/leaders/black_spectrum.json`
- `assets/data/units/black_spectrum.json`
- `assets/data/technologies/black_spectrum.json`
- `docs/PAX_COVERAGE.md` (regenerated by `uv run python -m src.audit.pax_coverage --write`)
- `docs/PAX_LORE_AUDIT.md` (regenerated by `uv run python scripts/gen_lore_template.py --pax --write`; the
  generator reads the card texts, so the audit would otherwise be stale; `frontend/src/entities/lore/paxLore.ts`
  was unchanged)
- `tests/test_objective_progress.py`, `tests/test_pax_objectives_public.py`,
  `tests/test_pax_objectives_secret.py`, `tests/test_pax_gate_objectives.py`, `tests/test_pax_kit.py`
  (plus the comment in `tests/pax_kit.py`)
- `tests/test_pax_agendas_1.py`, `tests/test_pax_agendas_2.py`, `tests/test_pax_relics_b.py` - old
  Amass Wealth / Centralize / Lead amounts pinned there surfaced by the full suite

### Entry-by-entry old -> new

Public objectives (`assets/data/public_objectives/black_spectrum.json`):

- `bsp_amass_wealth`: `Spend 4 influence, 4 resources, and 4 trade goods.` -> `Spend 5 influence, 5 resources, and 5 trade goods.`
- `bsp_vast_reserves`: `Spend 9 influence, 9 resources, and 9 trade goods.` -> `Spend 10 influence, 10 resources, and 10 trade goods.`
- `bsp_monument`: `Spend 10 resources.` -> `Spend 12 resources.`
- `bsp_sway_council`: `Spend 10 influence.` -> `Spend 12 influence.`
- `bsp_golden_age`: `Spend 20 resources.` -> `Spend 24 resources.`
- `bsp_manipulate_law`: `Spend 20 influence.` -> `Spend 24 influence.`
- `bsp_trade_routes`: `Spend 7 trade goods.` -> `Spend 8 trade goods.`
- `bsp_centralize_trade`: `Spend 14 trade goods.` -> `Spend 15 trade goods.`
- `bsp_lead`: `Spend a total of 4 tokens from your tactic and/or strategy pools.` -> `Spend a total of 5 tokens from your tactic and/or strategy pools.`
- `bsp_galvanize`: `Spend a total of 8 tokens from your tactic and/or strategy pools.` -> `Spend a total of 9 tokens from your tactic and/or strategy pools.`
- `bsp_intimidate`: `Have ships in 2 non-Fracture systems that are adjacent to Mecatol Rex.` -> `Have ships in 3 non-Fracture systems that are adjacent to Mecatol Rex.`
- `bsp_revolutionize`: `Have more neighbors than each 2 of your neighbors.` -> `Have more neighbors than each of 2 of your neighbors.`
- `bsp_raise_fleet`: `Have 2 or more non-fighter ships in 2 non-home systems and 5 or more non-fighter ships in 1 other system that is not your home system.` -> `Have non-fighter ships in 3 systems other than your home system, with 5 or more in 1 of them and 2 or more in each of the other 2.`

Action cards (`assets/data/action_cards/black_spectrum.json`):

- `bsp_tactical_bombardment` text: `Choose a system...` -> `Choose 1 system that contains another player's ready planet and is adjacent to or contains 1 or more of your units that have BOMBARDMENT. Roll for each BOMBARDMENT ability of these units. For each hit, exhaust 1 planet controlled by another player in that system.` (window stays `Action`)
- `bsp_salvage` window: `At the start of the "Assign Hits" step of space combat` -> `At the start of the "Assign Hits" step of a space combat`
- `bsp_salvage` text: `Capture each of your opponent's ship destroyed during this step. Then, gain 1 trade good for each non-fighter ships captured in this way.` -> `Capture each of your opponent's ships that is destroyed during this step. Then, gain 1 trade good for each non-fighter ship you captured in this way.`

Leaders (`assets/data/leaders/black_spectrum.json`):

- `bsp_sardakkagent` (T'ro) `abilityText`: `You may exhaust this card. If you do, that player may place 2 infantry on a planet they control in the active system. If they don't, they may instead remove a number of infantry from the active system, equal to the number of tokens in their fleet pool, to remove their command token from that system.` -> `You may exhaust this card to allow that player to place 2 infantry on 1 planet they control in the active system. If they do not, they may remove 1 of their infantry in the active system for each command token in their fleet pool to remove their command token from that system.`

Units / technologies (`assets/data/units/black_spectrum.json`, `assets/data/technologies/black_spectrum.json`):

- `bsp_l1z1x_dreadnought2` name: `Super Dreadnought II` -> `Super-Dreadnought II`
- `bsp_sdn2` name: `Super Dreadnought II` -> `Super-Dreadnought II`

### Wording-vs-code check

| card | new wording clause | code file:line | matches? | test |
|---|---|---|---|---|
| `bsp_amass_wealth` | Spend 5 influence, 5 resources, 5 trade goods | `card_amounts.py:26-41,61-90`; `objective_progress.py:149-161,1639`; `objective_payment.py:43,68-77,105-106` | yes (read from text) | `test_objective_progress.py::test_pax_card_text_carries_the_pax_numbers`; `test_pax_objectives_public.py::test_amass_wealth_is_spent_in_the_status_phase_with_trade_goods` |
| `bsp_vast_reserves` | Spend 10 influence, 10 resources, 10 trade goods | same mixed path; `objective_progress.py:1639` | yes (read from text) | `test_objective_progress.py::test_pax_card_text_carries_the_pax_numbers`; `test_pax_objectives_secret.py::test_hold_vast_reserves_pax_spend_tg_pays_as_both` |
| `bsp_monument` | Spend 12 resources | `card_amounts.py:26-38,61-90`; `objective_progress.py:154-161,1632`; `objective_payment.py:41,68-77` | yes (read from text) | `test_pax_objectives_secret.py::test_erect_a_monument_spends_resources_in_status_tg_may_pay` (11 -> False, 12 -> True) |
| `bsp_sway_council` | Spend 12 influence | `card_amounts.py:26-38,61-90`; `objective_progress.py:1633`; `objective_payment.py:42,68-77` | yes (read from text) | `test_pax_gate_objectives.py::test_sway_the_council_influence_spent_in_status_tg_may_pay` |
| `bsp_golden_age` | Spend 24 resources | `card_amounts.py:26-38,61-90`; `objective_progress.py:1632`; `objective_payment.py:41,68-77` | yes (read from text) | `test_pax_objectives_secret.py::test_found_a_golden_age_spends_resources_in_status_tg_may_pay` |
| `bsp_manipulate_law` | Spend 24 influence | `card_amounts.py:26-38,61-90`; `objective_progress.py:1633`; `objective_payment.py:42,68-77` | yes (read from text) | `test_pax_objectives_secret.py::test_manipulate_galactic_law_spends_influence_in_status_tg_may_pay` |
| `bsp_trade_routes` | Spend 8 trade goods | `card_amounts.py:26-38,61-90`; `objective_progress.py:1638`; `objective_payment.py:39,68-77` | yes (read from text) | `test_pax_gate_objectives.py::test_negotiate_trade_routes_pax_eight_tg_spent_in_status_phase` |
| `bsp_centralize_trade` | Spend 15 trade goods | `card_amounts.py:26-38,61-90`; `objective_progress.py:1638`; `objective_payment.py:39,68-77` | yes (read from text) | `test_pax_gate_objectives.py::test_pax_numbers_only_objective_scores_with_the_pax_number`; `test_pax_kit.py::test_centralize_trade_passes_through_the_kit` |
| `bsp_lead` | Spend a total of 5 tokens | `card_amounts.py:26-38,61-90`; `objective_progress.py:1637`; `objective_payment.py:40,68-77` | yes (read from text) | `test_pax_objectives_secret.py::test_lead_from_the_front_pax_five_tokens_magmus_per_strategy_token` |
| `bsp_galvanize` | Spend a total of 9 tokens | `card_amounts.py:26-38,61-90`; `objective_progress.py:1637`; `objective_payment.py:40,68-77` | yes (read from text) | `test_pax_objectives_secret.py::test_galvanize_pax_nine_tokens_magmus_per_strategy_token` |
| `bsp_intimidate` | Have ships in 3 non-Fracture systems adjacent to Mecatol Rex | `objective_progress.py:1089-1097` (`_pax_intimidate`: ships only, non-Fracture, neighbours of Mecatol), `:1564`, `:1718-1722` (threshold from text) | yes | `test_pax_objectives_secret.py::test_intimidate_council_mecatol_ships_and_ground_do_not_count` (2 -> False, 3 -> True), `::test_intimidate_council_fracture_system_does_not_count`; `test_pax_objectives_public.py::test_thresholds_read_from_the_pax_card_text` |
| `bsp_revolutionize` | more neighbors than each of 2 neighbors | `objective_progress.py:1135-1145,1152-1153,1575-1577` | yes | `test_pax_gate_objectives.py::test_revolutionize_warfare_needs_two_neighbours_beaten_strictly` |
| `bsp_raise_fleet` | 3 systems other than your home system, 5+ in one, 2+ in other two | `objective_progress.py:1406-1426`, `:1572-1574` | fixed in Attempt 2 - see below (user decision 2026-12-16: only the scorer's own home system is excluded) | `test_pax_gate_objectives.py::test_raise_a_fleet_third_system_is_different_and_may_be_another_home`, `::test_raise_a_fleet_other_homes_count_and_own_home_never_does` |
| `bsp_tactical_bombardment` | Choose 1 system with another player's ready planet, adjacent to or containing your BOMBARDMENT units; roll every BOMBARDMENT ability of these units; each hit exhausts 1 planet controlled by another player in that system | `card_targets_economy.py:267-337` (ready planets, 1-of choice, units in or adjacent, every ability); `action_cards_economy.py:318-359,388-427,439-537` | yes | `test_pax_action_cards.py::test_pax_tactical_bombardment_system_and_dice_from_both_places`, `::test_tactical_bombardment_rolls_units_in_an_adjacent_system`, `::test_pax_tactical_bombardment_card_player_choice_is_binding` |
| `bsp_salvage` | capture opponent ships destroyed during THIS Assign Hits step; 1 TG per captured non-fighter | `reactions_combat.py:1721-1797` (`combat.round`, `assigning_losses`, zone space, ships incl. fighters), `:1800-1813` (`base_type != fighter`, `count`) | yes | `test_pax_action_cards.py::test_pax_salvage_captures_only_this_steps_losses`; `test_pax_capture.py::test_pax_salvage_fighters_become_tokens_without_trade_goods`, `::test_pax_salvage_is_playable_with_nothing_to_capture` |
| `bsp_sardakkagent` (T'ro) | place 2 infantry on 1 planet they control in the active system; if not, remove 1 infantry per fleet-pool token, then the command token | `sardakk.py:430-547` (2 on one chosen planet, fleet-pool count, infantry removed before `remove_from_board` at 572) | yes | `test_pax_gate_leaders.py::test_pax_tro_places_two_infantry_for_any_active_player`, `::test_pax_tro_remove_token_only_instead_of_placing`, `::test_pax_tro_remove_token_with_no_fleet_tokens_removes_no_infantry`, `::test_pax_tro_removed_infantry_may_come_from_space_and_planets` |
| `bsp_l1z1x_dreadnought2` | name Super-Dreadnought II | `assets/data/units/black_spectrum.json`; `assets/data/technologies/black_spectrum.json` | yes | `test_gen_lore_template.py::test_generated_files_are_in_sync`; `test_pax_coverage.py::test_report_lists_exactly_the_12_numbers_only_cards` |
| `bsp_sdn2` | name Super-Dreadnought II | same data entries | yes | same |

### Anti-vacuity

- `tests/test_pax_objectives_secret.py::test_erect_a_monument_spends_resources_in_status_tg_may_pay`
  - Reverted `bsp_monument` text `Spend 12 resources.` -> `Spend 10 resources.` with the edit tool.
  - Failure: `tests/test_pax_objectives_secret.py:1054: AssertionError: assert 10 == 12`
    (`objective_progress.threshold("monument", ..., pax_registry) == 12`).
  - Restored -> green in the 1867-passed targeted run and the full-suite run.
- `tests/test_pax_objectives_secret.py::test_intimidate_council_mecatol_ships_and_ground_do_not_count`
  and `tests/test_pax_objectives_public.py::test_thresholds_read_from_the_pax_card_text`
  - Reverted `bsp_intimidate` text `3 non-Fracture` -> `2 non-Fracture` with the edit tool.
  - Failure: `tests/test_pax_objectives_secret.py:1515: AssertionError: assert (2, 2, True) == (2, 3, False)`
    and `tests/test_pax_objectives_public.py:712: AssertionError: assert 2 == 3`.
  - Restored -> green in the 1867-passed targeted run and the full-suite run.
- `tests/test_gen_lore_template.py::test_generated_files_are_in_sync`
  - Reverted `bsp_monument` (12 -> 10), `bsp_intimidate` (3 -> 2) and `bsp_sdn2` name
    (`Super-Dreadnought II` -> `Super Dreadnought II`) with the edit tool.
  - Failure: `tests/test_gen_lore_template.py:57: AssertionError: assert ... PAX_AUDIT_OUT ...` (diff showed
    `Spend 10 resources.` vs `Spend 12 resources.`; the audit pins every PAX card text and name).
  - Restored -> `test_gen_lore_template.py` 10 passed; full suite green.

### QA

- `uv run pytest -q tests/test_objective_progress.py tests/test_pax_objectives_public.py tests/test_pax_objectives_secret.py tests/test_pax_gate_objectives.py tests/test_pax_kit.py tests/test_pax_coverage.py tests/test_pax_catalogue_guard.py tests/test_pax_literal_guard.py tests/test_component_text.py tests/test_text_vs_code.py tests/test_pax_ruling_coverage.py tests/test_pax_capture.py tests/test_pax_action_cards.py tests/test_pax_leaders_b.py`
  -> `1867 passed in 77.45s`
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine`
  -> `11350 passed, 112 skipped in 314.40s`
- `uv run ruff check src tests` -> `All checks passed!`
- `uv run mypy src tests` -> `Success: no issues found in 862 source files`
- `uv run python -m src.audit` -> `Wynik: OK (same ostrzeżenia lub czysto)` (unused graphics / embedded-frontend diffs are the
  existing report output, no rule/component errors; `Komponenty bez noty reguł: 0`, `Osierocone statusy efektów: 0`)

Skipped checks:
- `tests/engine/` (excluded by the QA command above: slow bot/parity/fuzz suite).
- Frontend QA: no hand-edited frontend source; the only frontend generator output (`paxLore.ts`) was unchanged.

Open questions / notes:
- Resolved in Attempt 2 (user decision 2026-12-16): `docs/rules_pax/C_objectives.md` Raise a Fleet rulings were
  rewritten and `_pax_raise_fleet` now excludes only the scorer's own home system.

### Attempt 2

Review fix for the Raise a Fleet blocker and the Super-Dreadnought II label nit.

User decision 2026-12-16 (recorded in `## Context` above): Raise a Fleet in PAX 1.1 takes the plain reading -
all three systems only must not be the scorer's OWN home system; ships in another player's home system count.
Official Raise a Fleet is unchanged.

Changes:
- `src/core/objective_progress.py` `_pax_raise_fleet` (1406-1424): uses `_not_my_home` for all three systems
  (was `_not_any_home` for the two 2+ systems); 5+ in one and 2+ in each of two other systems, one system
  cannot fill two slots. Official `_p_max_fleet` untouched.
- `docs/rules_pax/C_objectives.md` Raise a Fleet: rulings rewritten (both points carry the 2026-12-16 user
  decision; ruling ids `/1` and `/2` kept). `docs/rules/R67.md` does not mention Raise a Fleet (searched), so it
  is unchanged. `tests/pax_rulings_status.json` needed no entry: both points are cited by tests through
  `@pax_ruling`.
- `tests/test_pax_gate_objectives.py`: `test_raise_a_fleet_two_systems_must_be_outside_every_home` replaced by
  `test_raise_a_fleet_other_homes_count_and_own_home_never_does`, proving 2+ in p2's home + 2+ neutral + 5+
  neutral scores 3/3 in PAX, an eliminated player's home counts, the scorer's own home never counts, and
  official Raise a Fleet still scores 5+ ships in 1 system (own home included).
- NIT: `src/core/hooks/factions/l1z1x.py:582` PAX-only hook label -> `Super-Dreadnought II: ready a technology`
  (this hook is registered only for `variant=BLACK_SPECTRUM`, so there is one label literal, no second variant
  literal); `src/core/activity.py:1207` comment likewise. Dependent test labels updated:
  `tests/factions/test_flows_l1z1x.py`, `tests/factions/test_flows_pax_tech.py`,
  `tests/factions/test_flows_unit_upgrades.py`; `tests/test_activity.py` docstring.

Wording-vs-code (corrected row):

| card | new wording clause | code file:line | matches? | test |
|---|---|---|---|---|
| `bsp_raise_fleet` | 3 systems other than your home system, 5+ in one, 2+ in each of the other two; one system counts once | `objective_progress.py:1406-1424` (`_not_my_home` for all three), `:1572-1574` | yes | `test_pax_gate_objectives.py::test_raise_a_fleet_other_homes_count_and_own_home_never_does`, `::test_raise_a_fleet_third_system_is_different_and_may_be_another_home` |

Anti-vacuity:
- Temporarily restored the old `_pax_raise_fleet` logic (`_not_any_home` for the two 2+ systems) with the edit
  tool, ran `test_raise_a_fleet_other_homes_count_and_own_home_never_does`:
  `tests/test_pax_gate_objectives.py:765: AssertionError: assert 2 == 3` (`_ob_progress(board, pax, "raise_fleet") == 3`).
- Restored the new logic -> green (`443 passed` in the QA set below; `58 passed` in the three label flow tests).

QA (Attempt 2):
- `uv run pytest -q tests/test_objective_progress.py tests/test_pax_objectives_public.py tests/test_pax_gate_objectives.py tests/test_pax_ruling_coverage.py tests/test_ruling_coverage.py tests/factions/test_l1z1x.py tests/test_activity.py tests/test_pax_literal_guard.py`
  -> `443 passed in 21.95s`
- `uv run pytest -q tests/factions/test_flows_l1z1x.py tests/factions/test_flows_pax_tech.py tests/factions/test_flows_unit_upgrades.py`
  -> `58 passed in 53.26s`
- `uv run ruff check` on changed py -> `All checks passed!`
- `uv run mypy` on changed py -> `Success: no issues found in 8 source files`

Skipped: `tests/engine/` (slow bot/parity/fuzz suite), full suite re-run not requested for this attempt; no
frontend changes.
