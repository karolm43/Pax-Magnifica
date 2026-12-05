---
id: T-0114
title: Code the 14 PAX faction technologies
status: open
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game the Black Spectrum faction technologies work by their PAX text, offers popping up for the player and
the bot, while an official game is unchanged: Bioplasmosis (Arborec), Production Biomes (Hacan), Yin Spinner and
Impulse Core (Yin), Instinct Training (Xxcha), L4 Disruptors (Letnev), Inheritance Systems (L1Z1X), Spatial
Conduit Cylinders (Jol-Nar), Lazax Gate Folding and Hegemonic Trade Policy (Winnu), Valkyrie Particle Weave
(Sardakk N'orr), Magmus Reactor (Muaat), Dimensional Splicer (Creuss), Aerie Hololattice (Argent).

## Context

- Cards: bsp_bio, bsp_pm, bsp_yso, bsp_ic, bsp_it, bsp_l4, bsp_is, bsp_scc, bsp_lgf, bsp_htp, bsp_vpw, bsp_mr,
  bsp_ds, bsp_ah. Text: `assets/data/technologies/black_spectrum.json` vs the official files.
- Baseline and registration API as in T-0110 `## Context` (`inherit_official` empty; `variant=` registration;
  `tech_effects.register_contexts(..., variant="black_spectrum")` or no window).
- Rulings report (2026-12-05) — work in this order:
  - A, re-registration only: pm (`hacan.py:259-279`; 3 TG, no strategy token), it (`xxcha.py:301-346`; no strategy
    token), htp (`winnu.py:385-416`; text identical ⇒ inherit with empty delta).
  - B, official + one delta on an existing hook: yso (`yin.py:419-478` + commodities as resources when researching,
    `payment.commodities_as_trade_goods` `rules_hooks.py:83`, `economy.py:170-191`); is (`l1z1x.py:286-297`,
    `technology.py:727` `grant_technology`, `PLANET_CONTROL_GAINED`); vpw (`sardakk.py:157-158`,
    `battle_rerolls.py:117`; clause 1 = re-timed G'hom Sek'kus, `F_norr.md:36-52`, `invasion.commit_from_planets`
    `invasion.py:167`); mr (`muaat.py:249-281` + commodity after placing units in/adjacent to a supernova,
    `unit.placed`).
  - C, new mechanics: l4 (new effect, `payment.trade_goods_spent` `rules_hooks.py:487`); ic (`yin.py:378-416`;
    hits into an adjacent system outside combat — no hook today, `battle.py:255` needs `ActiveCombat`); scc
    (`jolnar.py:226-258`; `movement.unit_extra_adjacent` `rules_hooks.py:451`); lgf (`winnu.py:310-350`;
    `movement.extra_adjacent` + ACTION resolving an invasion, custodians token); ah (`argent.py:226-242`,
    `movement.passage_blocked`, `movement.ignore_own_command_token` `rules_hooks.py:191`); ds (`ghost.py:304-409`;
    `ceil(wormholes/2)` hits, `board_graph.wormholes_at`); bio (`arborec.py:248-260`; production cost −1 via
    `production.cost`, ACTION moves ground forces and structures, `movement.structures_transported`).
- Rulings that the PAX text overrides (write a PAX note in R62 for the card, §67.8 point 1): `F_creuss.md:36` (one
  hit) vs PAX ds; `F_jol_nar.md:37-39` vs PAX scc (per-unit adjacency, any activation); `F_winnu.md:35` (no
  Mecatol ⇒ no ACTION) — PAX lgf text is silent ⇒ the official ruling stays unless the PAX text contradicts it;
  `F_arborec.md:30` (Letani Behemoth cannot move) — keep it for bio; the PAX mech is a later batch.
- Class C combos (T-0107) next to this batch: Scepter of Emelpar + PAX Magmus (`planets_legendary.py:427`,
  `F_muaat.md:46`) and Winnu Imperator breakthrough vs `*_sftt` (`winnu.py:646-650`) — test both or record why not.
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official rule / ruling of the official card,
  record in `## Decisions for review` (open from the report: l4 per payment vs per TG pair and opponent-caused
  spends; scc which units; lgf token "not held", where the infantry land; bio per order vs per system; ic who
  assigns the hits and SUSTAIN; ds who picks per hit; ah how "unless you allow it" is asked — use the existing
  allow/deny offer pattern if one exists, otherwise ask per move; is "gain" does not remove the tech from its owner,
  unit upgrades excluded unless the text includes them). A card with no reasonable analogue: leave it `text-only`,
  explain in `## Result`, finish the rest.
- Every player choice is an offer for the player and the bot; Activity entry; API scenario in
  `tests/factions/test_flows_<faction>.py` for each faction touched (guard `test_flow_coverage.py`). Kit
  `tests/pax_kit.py`.

## Steps

1. Group A, then B, then C in `src/core/hooks/factions/*.py` (+ the named core hook points only where missing).
2. `src/core/tech_effects.py` — PAX contexts.
3. `tests/test_pax_tech_faction.py` (new) — one `PaxCardCase` per card; flow scenarios per faction.
4. `docs/rules/R62.md` PAX notes.

## Done when

- The coded cards show `coded`; every coded card has a `PaxCardCase`; official faction tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_tech_faction.py tests/factions -k "arborec or hacan or yin or xxcha or letnev or l1z1x or jolnar or winnu or sardakk or muaat or ghost or argent" tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes as in T-0110: commit only this ticket's files, not `docs/PAX_COVERAGE.md`; never push.

## Out of scope

- Generic techs (T-0110/T-0111), capture (T-0112), docks (T-0113), mechs, leaders, frontend.

## Decisions for review
