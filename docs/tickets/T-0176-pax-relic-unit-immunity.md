---
id: T-0176
title: Per-unit immunity for Tyrant's Lament and Plenary Orbital
status: done
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

In a PAX game Tyrant's Lament ignores every anomaly, every action card and its owner's own faction abilities and
technologies, and Plenary Orbital cannot be touched by any other player's action card — for the player and the
bot. Other units in the same system are unaffected; an official game is unchanged.

## Context

- Card text (source of truth): Tyrant's Lament `assets/data/units/absol.json:33` (also
  `assets/data/relics/absol.json:176`); Plenary Orbital `assets/data/units/absol.json:14`
  (`assets/data/relics/absol.json:59`). Earlier work: T-0128 (units are a ship / a space dock), T-0121.
- Current state: only Direct Hit immunity exists — `src/core/hooks/relics_pax_b.py:1175-1181` →
  `hooks/reactions_combat.py:1005-1021`; both cards `declare_partial` (`relics_pax_b.py:1096-1106`, `:1197-1205`);
  `docs/rules/R67.md:350-352`, `docs/rules/R59.md:60-61` say partial.
- No ruling exists for either card (rulings report 2026-12-07). Official templates used:
  - "cannot" is absolute, `R_abilities.md:16-17` → table-wide `register_cannot` claims (`rules_hooks.py:1881-1927`,
    precedent `hooks/reactions_misc.py:554-565`). Use this for **other players'** cards: a PERMIT/FORBID list on
    the victim is invisible to the card player (`rules_hooks.py:1860-1866`).
  - Per-unit hit immunity precedent: Eidolon Maximum, `battle_units.py:439-446`, `hooks/factions/naaz.py:675-678`
    (`F_naaz_rokha.md:61,73-78`).
  - Anomaly immunity precedent (player-wide): Circlet of the Void, `movement_paths.py:257-264`, `C_relics.md:17-20`;
    "already inside, may remain" `R_supernova.md:14-15`, `C_relics.md:83`.
  - Target legality by unit: `C_action_cards.md:421-423` (Reactor Meltdown), `F_vuilraith.md:42-45` (Vortex).
- **User decisions 2026-12-07** (no ruling; record in R67):
  1. "Not affected by action cards" = the unit cannot be chosen as a card's target **and** hits produced by an
     action card (e.g. Reflective Shielding) cannot be assigned to it; Waylay-style eligibility likewise excludes it.
  2. Plenary Orbital and cards aimed at its planet/system (Uprising, Plague, Reactor Meltdown, Cripple Defenses…):
     the card resolves on the planet normally but can never remove, destroy or otherwise change the Plenary Orbital.
  3. "Opponent" outside combat = any player other than the Plenary's owner (`R_opponent.md:8-10` defines it only in
     combat). The owner's own action cards affect the Plenary normally.
  4. Tyrant's Lament: every anomaly effect, including entropic scars and unit-created anomalies (Cabal rift,
     Prototype War Sun supernova) — movement blockers, rift rolls and bonus, nebula move value and nebula defence
     bonus, "abilities lost" zones. Its **owner's** faction abilities and technologies (incl. unit upgrades,
     movement techs, roll bonuses) do not apply to it; other players' abilities and techs apply normally. Its
     own printed abilities (SPACE CANNON, AFB, SUSTAIN DAMAGE, stats) stay.
- Central points to pass through (rulings report): movement `movement_paths.py:65-128` (`_target_passable` has no
  player/base_type yet), `:267-307`, `:538-599`; `movement.py:245-250`, `:725-756`; `battle_units.py:173-178`,
  `:432-463`; `retreat.py:161-164,404-407,557`; `direct_move.py:130`; `transaction.py:336-360`;
  `unit_abilities.py:17-52`; card target lists `hooks/card_targets_*.py` + validators `hooks/action_cards_*.py`;
  card-made hits `reactions_combat.py:1299-1344` → `battle.py:2059`, `battle.plan_losses` `battle.py:1586-1645`;
  Waylay `reactions_combat.py:1544-1570`; stat resolution `rules_hooks.effective_unit` `:1464`,
  `rules_hooks.roll_vs` `:1958-1965`.
- Do **not** add an `if base_type == "tyrantslament"` in core: one per-unit immunity query (e.g.
  `unit_immunity.is_immune(state, unit, kind=..., source_player=...)`) fed by hooks registered in
  `relics_pax_b.py`, read at the central points above.
- Data bug: `assets/data/units/absol.json:31` `"canBeDirectHit": true` contradicts `:33`; nothing reads it — set it
  to `false`.

## Steps

1. New central helper (e.g. `src/core/unit_immunity.py`) + hook points in `rules_hooks.py`; registrations for both
   units in `src/core/hooks/relics_pax_b.py` (replace the Direct Hit-only PERMIT with the general one, keep Direct
   Hit working).
2. Anomalies: thread the unit through the movement / rift / nebula / retreat / ability-zone points so Tyrant's
   Lament skips every anomaly effect while ships moving with it do not.
3. Action cards: exclude the immune unit from target lists and validators, from card-made hit assignment and
   card-driven destruction/removal; the owner-only exception for Plenary.
4. Owner's abilities/techs for Tyrant: stat/roll/movement modifiers from the owner's sources skip it.
5. Asset fix `canBeDirectHit`; `docs/rules/R67.md` + `docs/rules/R59.md` lines updated with the four decisions;
   drop both `declare_partial` reasons when coded.
6. `tests/test_pax_relic_immunity.py` (new): real-path tests — Tyrant through supernova/asteroid/nebula/rift with a
   normal ship as control; Direct Hit / Lucky Shot / Reflective Shielding cannot pick it; owner's movement tech
   and a roll bonus skip it, an opponent's apply; Plenary vs Reactor Meltdown on its planet (opponent rejected,
   owner allowed), Uprising on its planet leaves it; official game unchanged.

## Done when

- Both relics show `coded` in `docs/PAX_COVERAGE.md`; the immunity tests and the existing relic, movement and
  action-card suites are green.

## QA

During the work:

```bash
uv run pytest -q tests/test_pax_relic_immunity.py tests/test_pax_relics_b.py tests/rulings_general/test_rulings_relics.py tests/rulings_general/test_rulings_map.py tests/test_movement.py tests/test_movement_route.py
uv run ruff check <changed>
```

Once at the end (orchestrator):

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

## Out of scope

- Frontend; other PAX relics; promissory notes (T-0119) and Absol agendas (T-0126) — run after both.

## Result

Status: implemented, targeted QA green. No commit.

### Changed files

- **New central point:** `src/core/unit_immunity.py` (`is_immune`, `immune_to_action_card`,
  `immune_to_anomaly`, `ignores_owner_abilities`, `card_targets`) and
  `rules_hooks.POINT_UNIT_IMMUNITY` + `rules_hooks.OWNER_UNIT_SOURCES` +
  `modify(..., without_owner_unit_sources=)` / `roll_vs(..., without_owner_unit_sources=)`.
- **Card registrations:** `src/core/hooks/relics_pax_b.py` (Plenary/ Tyrant `unit.immunity` hooks;
  the Direct Hit-only PERMIT and both `declare_partial` calls removed; docstring/headers updated).
- **Anomalies:** `src/core/movement_paths.py` (`_ignores_anomalies`, `_can_enter_asteroids`,
  `can_enter_supernova`, `can_pass_supernova`, `rift_nodes`, `rift_bonus`, `range_bonus`,
  `route_through`, `route_error`, `legal_routes` take the unit type), `src/core/movement.py`
  (nebula move value, owner-source movement modifiers, `roll_rift_exit`, `_resolve_rift_losses`),
  `src/core/retreat.py` (all-immune fleet may retreat into a supernova/asteroid field, mixed fleet
  may not), `src/core/unit_abilities.py` (`blocked_for`: an anomaly-immune unit keeps its abilities
  in an Entropic Scar).
- **Combat:** `src/core/battle_units.py` (nebula defence bonus, owner-source roll/dice modifiers and
  `roll_vs`, per-unit scar; `assign_units` drops card-immune units when card hits are pending),
  `src/core/battle.py` (`by_action_card` hits + `card_hits` tracking, Waylay hits marked, AFB gate
  follows the per-unit scar), `src/core/game_state.py` (`ActiveCombat.card_hits`),
  `src/core/space_cannon.py` (per-unit scar gate + owner-source shooter/roll modifiers).
- **Action cards:** `src/core/hooks/reactions_combat.py` (`_card_ships`, Direct Hit immunity through
  the general point, Reflective Shielding honest target and card-hit flag, Courageous target list and
  validation), `src/core/hooks/action_cards_units.py` (Lucky Shot, Cripple Defenses, Plague),
  `src/core/hooks/action_cards_economy.py` (Unstable Planet, Reactor Meltdown),
  `src/core/hooks/action_card_inputs.py` (Lucky Shot target list).
- **Data/docs:** `assets/data/units/absol.json` (`canBeDirectHit: false`), `docs/rules/R67.md`
  (new §67.11a with the four decisions; both relics `coded`), `docs/rules/R59.md` (both relic
  lines rewritten, no `Partial`).
- **Tests:** new `tests/test_pax_relic_immunity.py`; `tests/test_pax_relics_b.py` (both cases no
  longer `partial`; the Direct Hit test now checks the general immunity).

### QA (this session)

- `uv run pytest -q tests/test_pax_relic_immunity.py tests/test_pax_relics_b.py
  tests/rulings_general/test_rulings_relics.py tests/rulings_general/test_rulings_map.py
  tests/test_movement.py tests/test_movement_route.py` → **239 passed**.
- Extra touched-module suites (`test_retreat.py`, `test_battle.py`, `test_battle_sounds.py`,
  `test_action_cards*.py`, `test_space_cannon.py`, `test_rules_hooks*.py`,
  `test_combat_auto_assign.py`, `test_combat_odds.py`, `test_transaction.py`,
  `test_game_state.py`) → **488 passed, 112 skipped**.
- `tests/test_pax_tech_generic_a.py`, `tests/test_thunders_edge.py`,
  `tests/factions/test_l1z1x.py`, `tests/test_retreat.py`, `tests/test_battle*.py` → **155 passed**.
- Coverage/ruling guards (`test_ruling_coverage.py`, `test_pax_coverage.py`,
  `test_pax_catalogue_guard.py`, `test_pax_gate_notes_relics_agendas.py`) → **1272 passed**.
- `test_pax_action_cards.py`, `test_pax_capture.py`,
  `test_pax_gate_notes_relics_agendas.py` → **98 passed**.
- `test_hook_coverage.py`, `test_rules_hooks_points.py`, `test_audit_baseline.py` → **22 passed**.
- `test_save_migrations.py`, `test_save_resume.py`, `test_game_state.py` → **20 passed**.
- `test_tickets.py` → **3 passed**.
- `uv run ruff check <all changed files>` → clean.
- `uv run mypy <all changed src files>` → clean (14 files).

### Skipped / not green

- `tests/test_pax_literal_guard.py`: `test_every_occurrence_is_classified_with_its_count` fails on
  **foreign uncommitted work** (`src/core/hooks/agendas_pax_4.py`, `src/core/hooks/factions/mentak.py`
  from T-0126/T-0130), not on this ticket's files. The other 44 tests pass. Not fixed here (out of
  scope, other session owns those hunks).
- Full suite, full `ruff`/`mypy` over `src tests`, `src.audit.pax_coverage --write` and
  `tests/engine/` are the orchestrator's end-of-block commands (not run here).
- Frontend not touched; no frontend QA.

### Open points / limitations

- `POINT_SPACE_CANNON_ROLL_MODIFIER` is asked of the TARGET player and its ctx has the SHOOTER's
  base type, so one owner technology that lowers dice against the whole fleet (Antimass Deflectors:
  -1) cannot be split per target unit without restructuring Space Cannon resolution. It still
  applies to the Tyrant; the tested roll-bonus paths (combat rolls, dice, `roll_vs`, shooter
  modifiers, movement techs) are filtered. No card in this ticket's scope depends on it.
- `docs/PAX_COVERAGE.md` already shows both relics `coded` in the working copy; it was not
  regenerated by this worker (orchestrator runs `--write`).


### Attempt 2 — fix round

Status: all 18 review points addressed, targeted QA green. No commit.

### Fixes

1. `battle_units.sustain_denied` takes `base_type` and uses `unit_abilities.blocked_for`, so the
   Tyrant keeps SUSTAIN DAMAGE in an Entropic Scar (destroyer loses it). Tested.
2. `retreat.movable_ships` is the ONE list of retreating ships; it is threaded through
   `battle._retreat_due`, `_finish_round`, `_stalemate_forced`, `_open_round`,
   `announce_retreat(..., registry=)`, `api/routers/battle.py` and `engine/legal_tactical.py`.
   `announce_retreat` tests: an all-Tyrant fleet may retreat into a supernova, a mixed fleet may not.
3. `movement_route.first_route` accepts a route only when `route_error` is empty for EVERY moving
   ship type; tests show the mixed-fleet preview returns no route while the Tyrant-only preview
   returns it, and `move_fleet` rejects the mixed fleet (a destroyer moving with the Tyrant still
   suffers the anomaly).
4. Card hits are no longer a filter on the rows. `required_hits` caps only the card part by the
   non-immune capacity; `battle._check_card_hits` rejects a plan that puts more than the dice part
   on immune units; `sustain_one` rejects cancelling a card hit with the Tyrant. Tests: 1 dice hit
   + 1 card hit (Tyrant sustains the dice hit, destroyer takes the card hit), card-only plan on the
   Tyrant rejected.
5. `ActiveCombat.card_hits` is cleared next to every `pending_hits = {}` reset (rewind, start/round
   assignment, AFB, finish round, draw, begin round); `Shields Holding`, `sustain_one` and
   `assign_combat_hits` clamp it when hits leave the pool.
6. `space_cannon.plasma_extra_dice` and `cannon_extra` skip owner faction/tech sources for the
   Tyrant (`extra_dice.ExtraDie.owner_unit` + `assign_for_units`); `roll_cannon` drops the target's
   Antimass-style modifier when the target fleet is all owner-immune.
7. `resolve_afb` asks `roll_vs` and the AFB extra-dice split per unit type; the champion branch too.
8. Scuttle excludes the Tyrant in `scuttle_inputs` and in the effect validation.
9. `OWNER_UNIT_SOURCES` is now `{SOURCE_FACTION, SOURCE_TECHNOLOGY}` only (generic and faction
   techs, unit upgrades). Leaders/breakthroughs/relics/laws/effects apply; R67 §67.11a and R59
   updated. Test asserts the set and that a lasting effect still applies; the PAX kit's leader
   registrations are variant-gated so the old test could not register a live leader hook.
10. `_champion` is unaffected: both champion hooks are `SOURCE_EFFECT`, so they apply (leaders/
    breakthroughs are no longer in the skip set).
11. The granted-AFB branch uses `_granted_afb_allowed` (per-unit Entropic Scar/Quietus check) both
    for `has_afb` and for the roll.
12. `card_targets_economy.meltdown_targets` uses `unit_catalog.is_space_dock`, so the Plenary is a
    real candidate; `reactor_meltdown` picks a non-immune dock and rejects when only the Plenary is
    there. Tests: opponent's card rejected on the Plenary's planet; a plain dock beside it dies and
    the Plenary stays; the owner's Cripple Defenses on that planet resolves.
13. Reflective Shielding and Waylay are driven through their real effects (`reflective_shielding`,
    `waylay` + `resolve_afb`); no hand-set `card_hits` in those tests.
15. `unit_immunity.card_targets`/`_board_units` deleted (dead helpers).
17. Redundant immunity check removed from `movement._effective_move_value` (`_ignores_anomalies`
    already answers per unit type).
18. Plague writes its summary after the immunity check (blocked infantry: "0 of N destroyed").
16. `tests/factions/test_flows_absol.py`: Tyrant's Lament DEPLOY through `/offers/accept`; an
    opponent's Reactor Meltdown on the Plenary's planet through `/action-card/play` → 422; the
    owner's Cripple Defenses on that planet → 200 and the PDS dies. Activity: the original review's
    "dropped row" no longer exists (immune rows stay; only the required hit count shrinks), and the
    Activity feed derives the smaller loss count from the state diff - no card named in core.

### QA (fix round)

- `uv run pytest -q` on: `test_pax_relic_immunity.py`, `test_pax_relics_b.py`,
  `factions/test_flows_absol.py`, `factions/test_flow_coverage.py`,
  `rulings_general/test_rulings_{relics,map,entropic_scar}.py`, `test_movement*.py`,
  `test_retreat.py`, `test_battle*.py`, `test_combat_auto_assign.py`, `test_combat_odds.py`,
  `test_space_cannon.py`, `test_rules_hooks*.py`, `test_action_cards*.py`, `test_transaction.py`,
  `test_game_state.py`, `test_pax_coverage.py`, `test_ruling_coverage.py`
  → **552 passed, 4 skipped**.
- `uv run pytest -q tests/engine/test_legal_choices.py` → **53 passed**.
- `uv run ruff check src tests/...` → clean; `uv run mypy <changed src + tests>` → clean (21 files).
- `tests/test_pax_literal_guard.py` still has the pre-existing failure from foreign hunks
  (`agendas_pax_4.py`, `mentak.py`); this ticket's files are not in the failure list.

### Remaining limitation (documented, not hidden)

- Antimass-style target technology (`space_cannon.roll_modifier`, asked of the TARGET with only the
  shooter's base type in ctx) is skipped only when the whole target fleet is owner-immune. For a
  mixed fleet the single roll keeps the -1; splitting it per target unit needs a per-target dice
  model, which is outside this ticket. The pure-Tyrant case is fixed.

### Follow-up after the full-suite failures

- **Corsair preview (`test_mentak.py::test_corsair_podglad_...`)**: the "legal for every moving
  ship type" rule now applies only to a route that CROSSES AN ANOMALY (a map effect). A per-unit
  hull ability (Corsair through other players' ships) keeps the old preview contract: its route is
  offered and `report.ships[].reachable` marks the other hulls false. The mixed Tyrant + destroyer
  supernova route is still rejected (`test_mixed_fleet...route_preview...`).
- **Thalnos xdist flake**: root cause was the case setup, not a leaked registry/hook:
  `_thalnos_setup` replaced the kit's seeded state with an unseeded one (`rng_seed == 0`), so each
  half seeded itself from `secrets` and the official/PAX pending-hit totals coincided by chance
  (two thalnos dice below the hit value). The setup now keeps the kit's `rng_seed`/`rng_counter`;
  30 consecutive `run_pax_case` calls and 4 xdist runs of the reproducer are deterministic/green.

QA: `pytest` on the two failing tests + `tests/test_movement_route.py`,
`tests/test_pax_relic_immunity.py` → 57 passed; `tests/factions/test_mentak.py`,
`tests/test_movement_route.py`, `tests/test_pax_relic_immunity.py`, `tests/test_pax_relics_b.py`
→ 136 passed; xdist reproducer 4×128 passed; ruff/mypy clean on the four touched files.
