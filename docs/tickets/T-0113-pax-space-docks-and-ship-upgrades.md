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
  (`technologies:sd2`, `ffac2`, `dt2`, `helios2`). `dock_home_planets` reads the clause from the
  unit's PAX ability text, so an official dock (no clause) is never home. Space Dock II / Dimensional
  Tear II / Helios V2 treat **the dock and the planet**; Floating Factory II treats **the dock and
  the owner's planets in its system**. Another planet of the same system is not home.
- **Global helpers:** `home_positions_by_player` / `home_positions` append the treated systems
  **after** the true home(s) (`treated=True` default). Callers that take `positions[0]` as "the home
  system" (objectives) keep the real home. The "outside your home system" objective choice is not
  parameterized yet (objective code is out of this ticket); the true home stays the scoring home, so
  the PAX choice cannot prevent that score today. Open: whether the player should be able to opt in
  for an objective that counts home planets.
- **Sarween Tools** counts a treated dock both on a planet and a floating dock in space (R67.7).
- **sdn2 window:** `INVASION/END` of that invasion; gained planets come from
  `state.control_changes` filtered by position/player. Requires at least one gained planet,
  gained >= the owner's dreadnoughts there, one exhausted technology and a spendable strategy token.
  Any exhausted technology can be readied (the card does not restrict the type).
- **sdn2 / pws2 offers** are real reaction offers through `triggers`; both have API scenarios in
  `tests/factions/test_flows_l1z1x.py` / `tests/factions/test_flows_muaat.py`.
- **ac2:** "moves through" = intermediate systems only (`route[1:-1]`, the D.W.S. Luminous reading);
  at least 2 distinct systems with the owner's command tokens give +1.
- **pws2 hit assignment:** implemented at `UNIT_SUSTAIN_DAMAGE/AFTER`, i.e. the normal SUSTAIN
  DAMAGE rules assign the hit. The card text may also allow a lethal hit on an already damaged war
  sun; that window is not opened yet (open question). The system is chosen separately and must
  contain the owner's flagship, must not be the Mecatol Rex system and must not already be a
  supernova. Duration: end of the tactical action; for a component action (no tactical scope) the
  turn.
- **Activity:** technology/unit-upgrade hooks add an `ability_notes` note where a player-visible
  choice happens (sdn2 readied technology, pws2 supernova), but the stage kit runs these cards with
  `visible=False` - same as the T-0110 generic-technology batch, where the technology hooks have no
  commit label of their own. A dedicated Activity feed entry per hook is a possible follow-up.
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
- `uv run python -m src.audit.pax_coverage --write` — wrote the report; all seven cards are
  `coded`.

**Not committed (other lanes' hunks):** `docs/PAX_COVERAGE.md` (regenerated, contains other lanes'
rows), `docs/tickets/T-0110-pax-generic-tech-passives.md`,
`docs/tickets/T-0115-pax-action-and-plot-cards.md`.

**Open questions:** see `## Decisions for review` (objective choice for the treated home; pws2 on a
lethal hit; Activity entry per technology hook).
