---
id: T-0116
title: Code the 8 PAX mechs and 3 PAX breakthroughs
status: open
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game the Black Spectrum mechs and breakthroughs work by their PAX text, offers popping up for the player
and the bot, while an official game is unchanged: Ember Colossus (Muaat), Letani Behemoth (Arborec), Moll Terminus
(Mentak), Moyin's Ashes (Yin), Reclaimer (Winnu), Valkyrie Exoskeleton (Sardakk N'orr), Viper EX-23 (Firmament),
Viper Hollow (Obsidian); breakthroughs Archon's Gift (Xxcha), The Reaping (Obsidian), The Sowing (Firmament).

## Context

- Cards: bsp_muaat_mech, bsp_arborec_mech, bsp_mentak_mech, bsp_yin_mech, bsp_winnu_mech, bsp_sardakk_mech,
  bsp_firmament_mech, bsp_obsidian_mech; bsp_xxchabt, bsp_obsidianbt, bsp_firmamentbt. Mapping
  `assets/config/pax.json:289-306` (units), `:103-105` (breakthroughs); text in `assets/data/units/black_spectrum.json`
  and the PAX breakthroughs file vs `pok.json`, `te_units.json`, `te_breakthroughs.json`.
- Baseline: PAX hooks off until re-registered with `variant=` (`R67.md:197-204`, `pax.json:390`). Reuse official
  code through the variant registration.
- Rules `docs/rules/R67.md` §67.8 (write each card's PAX rule entry, point 1), `R62.md`. Rulings `C_units.md`,
  `R_mechs.md`, `R_breakthroughs.md`, `R_coexistence.md`, `F_muaat.md`, `F_arborec.md`, `F_mentak.md`, `F_yin.md`,
  `F_winnu.md`, `F_norr.md`/sardakk, `F_firmament.md`, `F_xxcha.md`, `F_ul.md:42-46` (template for a ground force
  that is also a structure).
- Rulings report (2026-12-05), reuse per card: Ember `muaat.py:381-400` (only on `STAR_FORGE_KEY`), `:343-378`
  (+ "or your flagship's ability"); Letani `arborec.py:170-201` (DEPLOY already PAX-gated `:114-131`), dock FORBID
  `:101` — PAX drops DEPLOY/Mitosis, unit is a structure + ground force, no dock, no transport (new gates;
  `units.structure_ground_forces` `ship_roles.py:182` runs the opposite direction); Moll `mentak.py:796-808`
  (planet → system scope, + "destroy structures → 2 TG"; `INVASION/END` ctx carries no destroyed structures,
  `invasion.py:202-205,700-746`); Moyin `yin.py:148-158,200-236`; Reclaimer `winnu.py:264-300`; Valkyrie
  `sardakk.py:144-153` (+ capacity exemption after space combat, + hit when destroyed, +1 infantry roll; no
  capacity hook point in `capacity.py`); Viper EX-23 `firmament.py:1009-1045` (+ DEPLOY at status end, player with
  no scored secrets, `game_state.py:804`); Viper Hollow `firmament.py:1052-1069` (text identical ⇒ inherit, empty
  delta); Archon's Gift `xxcha.py:636-639` (PAX: swap resource/influence of a planet when exhausting + free
  secondary while coexisting, `firmament.py:406`); The Reaping `firmament.py:1128-1148` (TG per control token on a
  plot); The Sowing `firmament.py:1106-1112` (timing start → end of status phase, new first sentence).
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review`. Report's fallbacks: Ember "flagship's ability" read with `F_muaat.md:84`, each mech places one
  (`F_muaat.md:67`); Moll "in this system" = space + every planet, one Pillage-style gain of 2 (`F_mentak.md:26,85`);
  Moyin "1 less influence" once per use (`F_yin.md:127-128`); Reclaimer infantry per Reclaimer (`F_winnu.md:59`);
  Viper DEPLOY coexistence (`R_coexistence.md:14,17`); The Reaping / The Sowing — no ruling: code the literal text
  and record the reading. A card with no reasonable analogue stays `text-only` (explain in `## Result`).
- Kit `tests/pax_kit.py`; Activity entries; flow scenarios per faction (`tests/factions/test_flows_<faction>.py`,
  guard `test_flow_coverage.py`).

## Steps

1. Faction hooks above — PAX registrations; new gates (Letani structure/ground force, Valkyrie capacity, Moll
   destroyed structures in the invasion ctx) as central points, not `if faction ==`.
2. `tests/test_pax_mechs_breakthroughs.py` (new) — one `PaxCardCase` per card; flow scenarios.
3. R62 / R67 PAX entries.

## Done when

- Coded cards show `coded`; official faction tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_mechs_breakthroughs.py tests/factions -k "muaat or arborec or mentak or yin or winnu or sardakk or firmament or obsidian or xxcha" tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes: commit only this ticket's files, not `docs/PAX_COVERAGE.md`; never push.

## Out of scope

- Unit upgrades (T-0112/T-0113), faction techs (T-0114), leaders, frontend.

## Decisions for review
