---
id: T-0121
title: Code the 12 heavy PAX relics, including Shard copies, Plenary Orbital and Tyrant's Lament
status: open
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

In a PAX game the remaining PAX relics work by their PAX text, while an official game is unchanged: Shard of the
Throne (3 copies, each moving on its own), Maw of Worlds, Nanoforge, Quantumcore, Scepter of Emelpar, Stellar
Converter, The Crown of Thalnos, Lightrail Ordnance, and the new relics Luxarch Treatise, The Syncretone, Plenary
Orbital and Tyrant's Lament.

## Context

- Depends on T-0120 (variant relic path proven). Cards: absol_shardofthethrone1-3, absol_mawofworlds,
  absol_nanoforge, absol_quantumcore, absol_emelpar, absol_stellarconverter, absol_thalnos, bsp_lightrailordnance,
  absol_luxarchtreatise, absol_syncretone, absol_plenaryorbital (unit `assets/data/units/absol.json:3`),
  absol_tyrantslament (unit `units/absol.json:17`). Text `assets/data/relics/absol.json`, `relics/black_spectrum.json`.
- **Shard identity first:** three errata target `relics:shard` (`pax.json:209-211`); the overlay keeps one by rank
  (`variants.py:420-422`); `relics.py:194-195` `_remove` drops every copy, `relics.py:98-99` filters all copies.
  `R67.md:113-116`: exactly one Shard moves, the loser keeps the rest, 1 VP per copy. Orchestrator decision: give each
  copy its own identity (the asset ids `absol_shardofthethrone1..3` are already distinct — keep them distinct in
  state instead of collapsing to `shard`), and make `_remove` / `transfer` take one copy. `repeat_relic`
  (`variants.py:783`) already puts duplicates in the deck. Official games keep the single `shard`.
- Rulings report (2026-12-05), reuse: maw `relics_passive.py:333-351` + an INSTEAD window on
  `exhaust.exhaust_technology/legendary` (`exhaust.py:160,195`); nanoforge `relics_actions.py:271,292`,
  `relics_events.py:186` (+ legendary ability card, + RECONSTRUCTION MATRIX); quantumcore — whole text new; emelpar
  `relics_combat.py:149-151`, `exhaust.ready_strategy_card` (`exhaust.py:76`), `relic_actions.py:196`; stellar
  converter `relics_actions.py:356,376`, `POINT_MOVEMENT_THROUGH_SUPERNOVA` (`rules_hooks.py:353`); thalnos — whole
  text new (dice pool on the card; physical d10 via `dice.record_table_roll`); lightrail `relics_combat.py:57-58` +
  "purge at any time" (`Moment.ANY` not wired for relics); luxarch `POINT_TACTICAL_ACTIVATE_OWN_TOKEN`,
  `POINT_FLEET_POOL_UNLIMITED`, `POINT_COMBAT_ROLL_MODIFIER` (`rules_hooks.py:371,60,41`); syncretone
  `core/relic_planets.py` (like The Triad, `R59.md:31`), `POINT_MOVEMENT_PASS_FOREIGN_SHIPS` (`rules_hooks.py:40`);
  plenary orbital — structure attach `exploration.py:1209-1227`; tyrant's lament — Silver Flame pattern
  `relics_actions.py:413-446`. Class C combo: Scepter of Emelpar + PAX Magmus (`planets_legendary.py:427`).
- Rules: the four new relics need an `R59` subsection each with the card text as source (§67.8 point 1); fix
  `R59.md:14` (Nanoforge legendary card is official-only), `R59.md:15` (PAX Stellar Converter: "contains or is
  adjacent"). Plenary Orbital and Tyrant's Lament last (`R67.md:219`).
- **Gap policy (user decision 2026-12-05):** text silent ⇒ closest official ruling, record in `## Decisions for
  review`. A card with no reasonable analogue stays `text-only` (explain in `## Result`); the batch goes on.
- Kit `tests/pax_kit.py`; Activity; every ACTION pops up for the player and the bot.

## Steps

1. Shard per-copy identity in `src/core/relics.py` (+ `variants.py` overlay) with tests (official single Shard
  unchanged).
2. PAX registrations for the other 11 relics; the two units' deploy flows.
3. `tests/test_pax_relics_b.py` (new) — one `PaxCardCase` per card.
4. `docs/rules/R59.md` / `R67.md` entries.

## Done when

- Coded relics show `coded`; Shard copies move one at a time; official relic tests green.

## QA

During the batch:

```bash
uv run pytest -q tests/test_pax_relics_b.py tests/test_relics.py tests/test_pax_literal_guard.py
```

Once at the end:

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
uv run python -m src.audit.pax_coverage --write
```

Night lanes as in T-0117. Never push.

## Out of scope

- T-0120 cards, agendas (Covert stays inert), frontend.

## Decisions for review
