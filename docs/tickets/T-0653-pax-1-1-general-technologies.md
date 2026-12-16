---
id: T-0653
title: PAX 1.1 general technologies - Integrated Economy, Psychoarchaeology, Dacxive Animators, Antimass Deflectors, new Light/Wave Deflector
status: open
owner: builder
scope: mixed
created: 2026-12-16
---

## Goal

In a PAX game four Black Spectrum technologies work by their Beta 0.1 texts and Light/Wave Deflector is the Black
Spectrum version: you exhaust it to let one movement pass through systems with other players' ships, and you may
pay 1 resource per such system afterwards to ready it again. Every exhaust ability is offered automatically; every
passive clause keeps working while the card is exhausted.

## Context

- Rules: `docs/rules/R55.md:13,35,40,49,51,53`, `docs/rules_pax/C_technology.md` after T-0648 (P5-P9).
- Passive clauses stay active while the card is exhausted: `docs/rules_tirules/R_exhausted.md:14`,
  `R_readied.md:21` - Antimass (asteroid movement, retreat -1), Integrated Economy clause 1, Psychoarchaeology
  clause 1 must not check the exhausted state.
- New texts (`assets/data/technologies/black_spectrum.json`):
  - `bsp_ie`: "During your turn, when you use PRODUCTION abilities in your home system, for every 2 of your structures on the game board, you may place 1 of the produced units in any adjacent systems that contain your units.\n\nACTION: Exhaust this card and spend 2 resources to use the PRODUCTION ability of 1 of your units."
  - `bsp_pa`: "When researching technology, you may use technology specialties without exhausting planets, even if they are exhausted.\n\nDuring your turn, you may exhaust this card and 1 planet to ready 1 of your technologies. Planets you control must have 1 technology specialty of that technology's color for each of its prerequisites, minimum 1. This counts as using those specialties for SYNERGY and other game effects."
  - `bsp_dxa`: "Once per action, after 1 of your infantry on a planet is destroyed, or after you win a ground combat, you may place 1 infantry from your reinforcements on that planet."
  - `bsp_amd`: "Your ships can move into and through asteroid fields.\n\nAfter you announce a retreat, apply -1 to the result of each of your opponent's combat rolls during this combat round.\n\nAfter the attacker makes combat rolls against your ships in an anomaly or a system that contains a wormhole, you may exhaust this card to reroll up to 2 of their dice."
  - new `bsp_lwd` (`homebrewReplacesID: "lwd"`, Propulsion, same prerequisites as the official card): "When your ships move, you may exhaust this card; during that movement, your ships can move through systems that contain other players' ships. After that movement, you may spend 1 resource for each of those systems your ships moved through to ready this card." + `assets/config/pax.json` `cards.technologies`.
- Code:
  - IE `src/core/hooks/technologies_pax.py:1363-1440` (token flow 1426-1437 goes); payment via `core/payment`.
  - PA `technologies_pax.py:1015-1152`.
  - DXA `technologies_pax.py:1175-1266` (per-planet marker 1178-1195 -> per-action marker).
  - AMD `technologies_pax.py:171-238` (official Space Cannon clause reused at 175-181 - drop it in PAX; retreat
    -2 hardcoded at 232 -> -1); reroll: reuse the existing reroll machinery used by other "reroll opponent dice"
    effects (find with `rg -n "reroll" src/core/hooks`), combat rolls only.
  - LWD official `src/core/hooks/technologies.py:79-89` (`POINT_MOVEMENT_PASS_FOREIGN_SHIPS` PERMIT), reader
    `src/core/movement_paths.py:102`; PAX version: the permit holds only for a movement where the card was
    exhausted; the ready-for-resources offer after the movement (Activity + payment window).
- Tests: `tests/test_pax_tech_generic_a.py:103-154,1305-1564`, `tests/test_pax_tech_generic_b.py`,
  `tests/test_production.py:441-510`, `tests/test_technologies_general.py:54`,
  `tests/rulings_general/test_rulings_technology.py:268,291`, `tests/factions/test_flows_generic_tech.py`,
  `tests/factions/test_flows_pax_tech.py`.
- Guards: flow coverage, activity, ruling coverage, `tests/test_pax_catalogue_guard.py`, `tests/test_actor_guard.py`.
- Depends on T-0648, T-0652 (`pax.json`).
- T-0648 dropped `C_technology/antimass-deflectors/1`, `C_technology/psychoarchaeology/5` and `C_technology/integrated-economy/4` in PAX 1.1; remove or rewrite their citations at `tests/test_pax_tech_generic_a.py:1467` and `tests/test_pax_tech_generic_b.py:2921,3201`.

## Steps

1. Data + `pax.json` as above.
2. `src/core/hooks/technologies_pax.py` - IE (P6), PA (P7), DXA (P8), AMD (P9) to the new texts.
3. PAX Light/Wave Deflector (P5): exhaust offer when your ships move (movement panel offer, no auto), permit
   scoped to that movement, ready offer after it with cost = number of distinct passed systems with other
   players' ships; official LWD unchanged.
4. Activity entries (AMD reroll, LWD exhaust/ready, IE action, DXA placement).
5. Tests per card (legal / illegal / effect, passive clause works while exhausted for AMD/IE/PA, Aerie
   Hololattice still blocks a PAX LWD movement) + API flows in `tests/factions/test_flows_pax_tech.py`.
6. `tests/rulings_status.json`; `uv run python -m src.audit.pax_coverage --write`.

## Done when

- Each card behaves per its new text in PAX and per the official text in official games.
- AMD: asteroid movement and the -1 retreat penalty work with the card exhausted (test).
- LWD (PAX): without exhausting, a fleet cannot pass enemy ships; with it, it can, and the ready offer charges
  1 resource per passed system.
- Guards green.

## QA

```bash
uv run pytest -q tests/test_pax_tech_generic_a.py tests/test_pax_tech_generic_b.py tests/test_production.py tests/test_technologies_general.py tests/rulings_general/test_rulings_technology.py tests/factions/test_flows_pax_tech.py tests/factions/test_flows_generic_tech.py tests/test_movement.py tests/test_activity.py tests/factions/test_flow_coverage.py tests/test_ruling_coverage.py tests/test_pax_catalogue_guard.py tests/test_actor_guard.py
uv run ruff check src tests
uv run mypy src/core
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- Faction technologies (T-0654). New dice animation (reroll uses the existing reroll flow).
