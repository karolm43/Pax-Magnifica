---
id: T-0113
title: PAX space docks count as home, plus 7 PAX dock and ship upgrades
status: review
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game the Black Spectrum space dock upgrades let their planet be treated as part of the home system by
their text, and the PAX ship upgrades work by their PAX text: Space Dock II, Floating Factory II (Saar),
Dimensional Tear II (Cabal), 4X41C "Helios" V2 (Bastion), Super Dreadnought II (L1Z1X), Advanced Carrier II (Sol),
Prototype War Sun II (Muaat). An official game is unchanged.

## Context

- Cards: bsp_sd2 (unit bsp_spacedock2), bsp_ffac2 (bsp_saar_spacedock2), bsp_dt2 (bsp_cabal_spacedock2),
  bsp_helios2 (bsp_bastion_spacedock2), bsp_sdn2 (bsp_l1z1x_dreadnought2), bsp_ac2 (bsp_sol_carrier2), bsp_pws2
  (bsp_muaat_warsun2). Text: `assets/data/units/black_spectrum.json` (~75, 91, 110, 125, 148, 170, 299) and
  `assets/data/technologies/black_spectrum.json` (~482-565).
- **Shared mechanic first (plan P2, "space dock counts as a home system"):** no central point exists today; 14
  call sites use `src/core/board_graph.py:149-235` (`home_positions_by_player` ~189 per player,
  `home_system_ids` ~149 global). Add ONE central function (player-aware "is home for this player / these
  planets") and route the home-dependent rules through it; T-0108/T-0109/T-0110 already call
  `home_positions_by_player`, so extending that point lights them up. Source: R67.md:158-180 (our summary) +
  the card texts. Docs: no ruling in `docs/rules_tirules/` covers "treat as home" — write the rule into R67 with the
  card text as source (§67.8 point 1).
- Card text wins over copied data fields (gap policy): `units/black_spectrum.json:82` `"+4"` and `:84`
  `capacityValue 3` are copies of the official values; the PAX text says "5 more" and "up to 4" (same for helios
  ~306/308 vs techs ~565). Fix the PAX data entries (they are ours — check `src/audit` sync scripts so the fix is
  not overwritten; if the file is generated from an upstream source, override through `assets/config/pax.json`).
- `docs/rules/R67.md:162` ("only the planet, never the whole system") contradicts the card texts ("this space dock
  **and** this planet", FF II "your **planets** in this system") and `:164` — fix R67 to the card text.
- Silently dead in PAX today (gated off, ids fine): Cabal rift `hooks/factions/cabal.py:149-153`, helios +2
  `bastion.py:498-504`, Saar floating/blockade `saar.py:159-162,203-211` — re-register them for PAX
  (Class C combos T-0107: Cabal spacedock2, Bastion helios2; `tests/test_pax_literal_guard.py:774-797` lists them
  as `combo-stage`).
- New abilities: sdn2 after-invasion "spend a strategy token → ready 1 technology" (`exhaust.py:168`,
  `command_tokens.strategy_token_input`, precedent `muaat.py:320`; invasion ctx has no "gained" list,
  `invasion.py:202-205`, `tactical.py:605` `control_changes`); ac2 +1 move through ≥2 systems with your command
  tokens (`POINT_MOVEMENT_ROUTE_BONUS` `movement_paths.py:562-570`, precedent `deepwrought.py:933-939`,
  intermediate systems only per `F_deepwrought.md:35`); pws2 "assign a hit … the system with your flagship is a
  supernova for that action" (`map_anomalies.py:17-25` only handles gravity rifts — add supernova).
- Stats from data already work: `combat.py:63` `resolve_unit_variant`, `production.py:272`, `capacity.py:99`;
  Direct Hit immunity `reactions_combat.py:999-1012`; shield loss `invasion_common.py:188`.
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official rule / ruling, record in
  `## Decisions for review`. Decided: "this space dock" itself counts as being in the home system together with its
  planet (card text "this space dock and this planet"); pws2 "assign a hit to this unit" does not need SUSTAIN
  DAMAGE to be legal only if the card says so — otherwise follow the official SUSTAIN rules; the "that action" ends
  with the current tactical/component action; sdn2 window = after the Invasion step of that tactical action.
  A card with no reasonable analogue: leave it `text-only`, explain in `## Result`, finish the rest.
- Rules `docs/rules/R67.md` §67.8; rulings `C_units.md` (53-54 dock fighters; add `tests/rulings_status.json`
  entries if you cover them), `C_technology.md`, `F_saar.md`, `F_bastion.md:34-35`, `F_lizix.md`, `F_sol.md`,
  `F_muaat.md`, `R_anomalies.md`, `R_production*.md`. Kit `tests/pax_kit.py`.

## Steps

1. `src/core/board_graph.py` (+ callers) — the central home-for-player point with the PAX dock choice.
2. PAX data fixes for the dock numbers.
3. `hooks/factions/cabal.py`, `bastion.py`, `saar.py` — PAX re-registration; sdn2 / ac2 / pws2 abilities in the
   matching faction hooks or `movement_paths.py` / `map_anomalies.py`.
4. `tests/test_pax_unit_upgrades.py` (new) — one `PaxCardCase` per card + tests for the home mechanic
   (official game: dock planet is never home).
5. `docs/rules/R67.md` fixes.

## Done when

- The 7 cards `coded`; the home mechanic has its own tests; official production/capacity/Cabal/Bastion/Saar tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_unit_upgrades.py tests/test_board_graph.py tests/test_production.py tests/test_capacity.py tests/factions/test_cabal.py tests/factions/test_bastion.py tests/factions/test_saar.py tests/test_pax_literal_guard.py
```

(Skip any of these files that does not exist; name the replacement you used in `## Result`.)

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes as in T-0110: commit only this ticket's files, not `docs/PAX_COVERAGE.md`; never push.

## Out of scope

- Infantry upgrades and capture (T-0112), faction techs (T-0114), objectives, frontend.

## Decisions for review

- **Home mechanic shape:** one predicate, `board_graph.is_home_for_player` (planet / position /
  dock), fed by the hook `home.treated_planets`; the Space Dock II family registers it per card
  (`technologies:sd2`, `ffac2`, `dt2`, `helios2`). The scope is a DATA flag on the PAX unit entry
  (`treatedHomeScope`: `"planet"` or `"system"`) - not a text search. Space Dock II / Dimensional
  Tear II / Helios V2 treat **the dock and the planet**; Floating Factory II treats **the dock and
  the owner's planets in its system**. Another planet of the same system is not home. The treated
  part is active **only while the dock's owner is the active player** ("During your turn").
- **Global helpers:** `home_positions_by_player` / `home_positions` default to `treated=False`
  (true home only), so board edges, audio, objectives and faction hooks are unchanged. The only
  opt-ins are the two Sarween functions (see below); a future call site must ask
  `board_graph.is_home_for_player` (or pass `treated=True`, which applies only to the active
  player). The "outside your home system" objective choice stays settled: the true home is the
  scoring home, the PAX treatment is a player benefit.
- **Sarween Tools** counts a treated dock both on a planet and a floating dock in space (R67.7),
  only in PAX and only during the owner's turn. An OFFICIAL game keeps exactly the old count
  (planet docks in the true home systems).
- **sdn2 window:** `INVASION/END` of that invasion; the planets gained come from **that invasion's
  own results** (`state.invasion.results`, `outcome == "captured"`, previous owner not the
  attacker), not the whole tactical action. Requires at least one gained planet, gained >= the
  owner's dreadnoughts there, one exhausted technology and a spendable strategy token. Any
  exhausted technology can be readied (the card does not restrict the type).
- **sdn2 / pws2 offers** are real reaction offers through `triggers`; both have API scenarios in
  `tests/factions/test_flows_l1z1x.py` / `tests/factions/test_flows_muaat.py`.
- **ac2:** "moves through" = intermediate systems only (`route[1:-1]`, the D.W.S. Luminous reading);
  at least 2 distinct systems with the owner's command tokens give +1.
- **pws2 hit assignment:** implemented at `UNIT_SUSTAIN_DAMAGE/AFTER`, i.e. the normal SUSTAIN
  DAMAGE rules assign the hit. Assigning a hit to an undamaged war sun that does not use SUSTAIN
  DAMAGE is not a separate input yet, so the card is **partial** (not coded). The system is chosen
  separately and must contain the owner's flagship, must not be the Mecatol Rex system and must not
  already be a supernova. Duration: end of the tactical action; for a component action (no tactical
  scope) the turn.
- **Activity:** the engine derives specific facts for these two cards - `tech_readied` (sdn2, and
  any single in-play readying) and `supernova` (pws2, with the system position) - rendered in
  `describeActivity.tsx` and pinned in `tests/test_activity.py`; the two `PaxCardCase`s are
  `visible=True` with the real commit labels (`invasion:next`, `battle:assign:p1`).
- **Class C combos** (T-0107): the Cabal rift, Saar floating/blockade and Bastion +2 resource hooks
  are re-registered with `variant="black_spectrum"`; the official versions stay untouched.

## Result

**Changed files**

- `src/core/board_graph.py` — the central home predicate (`is_home_for_player`,
  `dock_home_planets`, `treated_home_planets/positions`, `is_treated_home_dock`); treated systems
  appended after the true home.
- `src/core/rules_hooks.py` — new point `home.treated_planets`.
- `src/core/hooks/technologies_pax.py` — Space Dock II home hook + data-driven unit declaration.
- `src/core/hooks/factions/saar.py` — PAX Floating Factory II floating/blockade re-registration,
  home hook, unit declaration.
- `src/core/hooks/factions/cabal.py` — PAX Dimensional Tear II rift re-registration, home hook.
- `src/core/hooks/factions/bastion.py` — PAX Helios V2 resource hook, home hook, data-driven unit.
- `src/core/hooks/factions/l1z1x.py` — PAX Super Dreadnought II after-invasion ability.
- `src/core/hooks/factions/sol.py` — PAX Advanced Carrier II route bonus.
- `src/core/hooks/factions/muaat.py` — PAX Prototype War Sun II PLANETARY SHIELD strip and the
  supernova effect.
- `src/core/map_anomalies.py` — the supernova effect (a chosen system is a supernova).
- `src/core/production.py` — Sarween home docks/production use the central predicate (floating dock
  included).
- `assets/data/units/black_spectrum.json` — Space Dock II / Helios V2: PRODUCTION `+5`, capacity 4
  (the PAX card text; the official entries are unchanged).
- `docs/rules/R67.md` — §67.7 corrected to the card text; new §67.9 with all seven cards.
- `tests/test_pax_unit_upgrades.py` — new: one `PaxCardCase` per card + home-mechanic tests.
- `tests/test_pax_literal_guard.py` — _ALLOWED entries for the new registrations.
- `tests/factions/test_flows_l1z1x.py`, `tests/factions/test_flows_muaat.py` — API scenarios for
  the two offers (`@covers("technologies:sdn2")`, `@covers("technologies:pws2")`).

**QA (run in this session)**

- Batch:
  `uv run pytest -q tests/test_pax_unit_upgrades.py tests/test_production.py tests/test_capacity.py tests/factions/test_cabal.py tests/factions/test_bastion.py tests/factions/test_saar.py tests/test_pax_literal_guard.py`
  — **193 passed**. `tests/test_board_graph.py` does not exist; the home mechanic is covered by
  `tests/test_pax_unit_upgrades.py` (plus `tests/test_audio.py`,
  `tests/rulings_general/test_rulings_map_2.py`, `tests/factions/test_crimson.py`, all green).
- `uv run pytest -q tests/factions/test_flow_coverage.py tests/factions/test_flows_l1z1x.py tests/factions/test_flows_muaat.py`
  — **20 passed**.
- Full: `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` — **8098 passed,
  112 skipped, 1 failed**: `tests/test_settle_label_classification.py` (`reaction_settings.py:54`,
  T-0115's lane, not this ticket's files).
- `uv run ruff check <changed files>` — **all checks passed**.
- `uv run mypy <changed files>` — **no issues in 14 source files**.
- `uv run python -m src.audit.pax_coverage --write` — wrote the report; six cards `coded`,
  Prototype War Sun II `partial`.

**Not committed (other lanes' hunks):** `docs/PAX_COVERAGE.md` (regenerated, contains other lanes'
rows), `docs/tickets/T-0110-pax-generic-tech-passives.md`,
`docs/tickets/T-0115-pax-action-and-plot-cards.md`.

**Open questions:** see `## Decisions for review` (objective choice for the treated home; pws2 on a
lethal hit; Activity entry per technology hook).

### Review fixes (after b4e8c8a7, T-0110 second fixes on HEAD)

- **Items 1-2 (active turn / global sets):** `board_graph.is_home_for_player` is the only route to
  the treated home; its treated branches require `state.active_player_id == player_id`.
  `home_positions` and `home_positions_by_player` default to `treated=False` (true home only);
  `treated=True` applies only to the active player. Board edges, audio, objectives and faction
  hooks are back to the true homes.
- **Item 3 (position-only):** a position-only query returns the true home only; the treated branch
  needs `planet=` or `base_type="spacedock"`. The dead fallback (`treated_home_positions` OR dock)
  is gone; `test_pax_dock_does_not_make_the_whole_system_home` now pins the position-only path.
- **Item 4 (official Sarween):** `sarween_home_docks` keeps the exact old official count (planet
  docks in true home systems). The treated/floating docks count only when `sarween_pax(registry)`
  and the owner is active. `test_official_sarween_counts_planet_docks_only` pins it.
- **Item 5 (no text matching):** the mechanic is declared per PAX unit by the data flag
  `treatedHomeScope` (`"planet"` / `"system"`) on the four PAX dock entries; `_dock_home` resolves
  the unit variant once and returns both planets and positions. `HOME_TREATED_CLAUSE` /
  `FLOATING_CLAUSE` are gone.
- **Item 6 (pws2):** declared `partial` (variant-scoped) with the reason "assigning a hit to an
  undamaged war sun without SUSTAIN DAMAGE is not a separate input"; the `PaxCardCase` runs
  `partial=True`.
- **Item 7 (Activity):** new facts `tech_readied` (sdn2 and any single in-play readying; status
  phase bulk readying excluded) and `supernova` (position = the system; the generic effect fact is
  suppressed). `describeActivity.tsx` renders both; `tests/test_activity.py` and
  `describeActivity.techFacts.test.tsx` pin them; both `PaxCardCase`s are `visible=True` with the
  real labels `invasion:next` / `battle:assign:p1`.
- **Item 8 (sdn2):** gained planets are read from `state.invasion.results` (this invasion only:
  `outcome == "captured"`, previous owner not the attacker).
- **Item 9 (`_position_of_planet`):** uses the bound placed grid (`grid.positions` +
  `grid.system_id_at`), never the first tile that lists the planet; state units/owners first, then
  the placed map.
- **Item 10 (real consumer paths):** sd2 and helios2 drive `production.produce` (9 / 11 fighters -
  the PAX limit accepts, the official rejects); dt2 drives `capacity.players_with_excess` (13 vs 12
  slots); ac2 drives `movement.can_move` + `move_fleet` on a 3-hop route (official out of range,
  PAX reaches).
- **Opted-in call sites:** `src/core/production.py::sarween_home_production` and
  `src/core/production.py::sarween_home_docks` (both via `board_graph.is_home_for_player`; PAX +
  active owner). No other call site uses `treated=True`.

**Review-fix QA:** batch 267 passed (same files + `test_activity.py`); `tests/factions -k
"saar or cabal or bastion or l1z1x or sol or muaat"` 344 passed; 25 home-system files 949 passed;
`test_flows_l1z1x` / `test_flows_muaat` / flow coverage 20 passed; full non-engine **8132 passed,
112 skipped, 1 failed** (the same T-0115 `test_settle_label_classification` failure, not this
ticket's files); ruff/mypy clean; frontend `tsc` clean, ActivityPanel vitest **56 passed**, eslint
clean; PAX coverage shows six `coded` + pws2 `partial`.

## Review findings on b4e8c8a7 (reviewer 2026-12-05) — fix after the T-0110 second fixes land (production.py shared)

Orchestrator decision on the card text ("During your turn, you may treat this space dock and this planet as if they
were in your home system"): the treated planets count as home **only while their owner is the active player** and
**only through the player-aware central point** `board_graph.is_home_for_player`. The global home sets
(`home_positions` / `home_positions_by_player` / `home_system_ids`) default to `treated=False` — the true
home only — so board edges, Become a Martyr, faction hooks and audio are unchanged. Opt in, call site by call site,
only for rules the owner benefits from during their own turn (production, Sarween Tools, …); list each opted-in call
site in `## Result`. The "may" is satisfied because a treated planet never counts against the owner (objective
"outside your home system" keeps the true home, R67 §67.7).

1. HIGH: enforce "During your turn" (`board_graph.py:233-255,334-374,172-195,377-410`).
2. HIGH: global home sets default to `treated=False`; opt in through `is_home_for_player` only (see above).
3. MEDIUM: a `position`-only query must not make the whole system home (`board_graph.py:372-374`); remove the
   dead code at `:370-371`; test the position-only path.
4. MEDIUM: official `sarween_home_docks` (`production.py:1102-1106`) must count exactly what it did before
   (planet docks only) in an official game.
5. MEDIUM: do not key the mechanic on literal English clauses (`HOME_TREATED_CLAUSE`, `FLOATING_CLAUSE`,
   `board_graph.py:200-202`) — declare it per unit with a PAX registration (or a data flag on the PAX entries);
   resolve the unit variant once.
6. MEDIUM: pws2 cannot assign a hit to an undamaged war sun → `declare_partial` unless fixed; objective opt-in is
   settled by the decision above (not a gap).
7. MEDIUM: Activity entries for the supernova effect and the sdn2 technology readied (`core/activity.py` +
   `describeActivity.tsx` + `tests/test_activity.py`); flip those cases to visible.
8. LOW: sdn2 counts planets gained in THIS invasion only, not the whole tactical action (`l1z1x.py:320-330`).
9. LOW: `_position_of_planet` (`board_graph.py:205-215`) must use the placed map, not the first tile listing the
   planet.
10. LOW: the four consumer-value cases (`tests/test_pax_unit_upgrades.py:185-392`) drive a real production / move.
