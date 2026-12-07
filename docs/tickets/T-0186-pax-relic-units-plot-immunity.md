---
id: T-0186
title: Relic units - plots and opponents' faction abilities, card purge removes the unit
status: open
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

In a PAX game the Firmament/Obsidian plots can no longer touch Tyrant's Lament or Plenary Orbital, no opponent's
faction ability can affect the Plenary Orbital, and purging either relic card (Neuraloop or any other effect)
also removes the unit from the board.

## Context

- Rulings (in force): `docs/rules_pax/C_relics.md` — Plenary Orbital first `[U]` (opponents' action cards and
  faction abilities, plots included; owner's own apply), Tyrant's Lament `[U]` Assail and Siphon points,
  `[U]` purge points under Plenary Orbital, Tyrant's Lament and Neuraloop. User decisions 2026-12-07 (T-0185
  "### User answers").
- Contradicting code (T-0185 report):
  1. Assail offers the Tyrant type — `src/core/hooks/firmament_pax.py:117-124`.
  2. Siphon offers/takes the Plenary and Tyrant cards — `src/core/hooks/firmament_pax.py:435-444`, `:452-458`.
  3. Purging the card leaves the unit — `src/core/hooks/relics_events.py:230-231`, `src/core/relics.py:246-259`
     (one-way link in `src/core/hooks/relics_pax_b.py:1088-1098`).
  6. Plenary immunity covers action cards only — `src/core/hooks/relics_pax_b.py:1101-1118`,
     `src/core/unit_immunity.py:29-31` (no faction-ability kind).
- T-0176 built `unit_immunity.py`; extend it, do not add a second filter. Faction abilities include plots
  (user: plots are printed on the faction sheet).
- **Precondition:** T-0116/T-0119/T-0126/T-0130/T-0176 are committed first (these files carry their uncommitted
  hunks). Do not start while `git status` shows them modified.

## Steps

1. `src/core/unit_immunity.py` — an `OPPONENT_FACTION_ABILITY` kind (plots included); the Plenary hook refuses it
   for opponents, allows the owner; the Tyrant keeps "owner's faction abilities/technologies" and gains "plots"
   from any player (Assail/Siphon).
2. `firmament_pax.py` — Assail and Siphon candidates go through the immunity check (no per-card `if`).
3. Central relic purge (`src/core/relics.py`) — purging a relic-unit card removes its unit (activity event);
   Neuraloop and any other purge path use it.
4. Tests in `tests/test_pax_relics_b.py` (or the T-0176 test file) + an API scenario in
   `tests/factions/test_flows_firmament.py`: Assail does not offer the Tyrant type; Siphon does not offer either
   card; an opponent faction ability cannot target the Plenary while the owner's can; Neuraloop purging the
   Tyrant card removes the ship. Activity feed line for the removal (`tests/test_activity.py`).

## Done when

- The four behaviours above hold through the API; `tests/test_ruling_coverage.py`, `test_flow_coverage.py`,
  `test_activity.py` green.

## QA

```bash
uv run pytest -q tests/test_pax_relics_b.py tests/factions/test_flows_firmament.py tests/test_activity.py tests/test_ruling_coverage.py tests/test_flow_coverage.py
uv run ruff check src/core/unit_immunity.py src/core/relics.py src/core/hooks/firmament_pax.py src/core/hooks/relics_pax_b.py src/core/hooks/relics_events.py
uv run mypy src/core/unit_immunity.py src/core/relics.py src/core/hooks/firmament_pax.py src/core/hooks/relics_pax_b.py src/core/hooks/relics_events.py
```

## Out of scope

- Other relic fixes (T-0187), `frontend/**`, `docs/rules_pax/**` (a mismatch with a ruling ⇒ `blocked`).
