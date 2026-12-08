---
id: T-0226
title: PAX X-89 Bacterial Weapon saves half of the ground forces on every destruction
status: open
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

The PAX X-89 second clause works whenever the owner's ground forces on a planet would be destroyed, not only in
ground combat: bombardment, Space Cannon Defense, action cards, agendas, relics and faction abilities. The owner may
exhaust the card; half of those ground forces (rounded up) are not destroyed.

## Context

- User decision 2026-12-08 (final): every destruction.
- Card: `assets/data/technologies/black_spectrum.json:32` (clause 2: "When 1 or more of your ground forces on a
  planet would be destroyed, you may exhaust this card; half of those ground forces, rounded up, are not
  destroyed."). No tirules section exists for X-89.
- Rulings: `docs/rules_pax/C_technology.md:255-256` (today: ground-combat Assign Hits only) and gap `:557`;
  `docs/rules/R55.md:55`, `R57.md:36`; ticket T-0205.
- Engine: offer today `battle._offer_ground_force_prevention` (`src/core/battle.py:1598-1627`, resume
  `_RESUME_ASSIGN_X89` `:1123`, `:707-709`); hook `src/core/hooks/technologies_pax.py:1493-1545`.
- Paths with no "would be destroyed" step: bombardment `src/core/invasion_bombard.py:452-512`; Space Cannon Defense
  `src/core/invasion_defense.py:204-265`; action cards `action_cards_units.py:105-125`, `action_cards_economy.py:270,538`,
  `reactions_combat.py:1273,1331`; agendas `agendas_pax.py:235-266`, `agendas_directives.py:517,626,726`,
  `agendas_common.py:273`; relics `relics_actions.py:508`, `relics_pax_b.py:1134`; faction abilities (49
  `UnitCause.DESTROYED` call sites). Single funnel: `unit_ops.remove_units` (`src/core/unit_ops.py:221-284`).
- `UnitCause.REMOVED` paths (capacity, DMZ, exploration) stay out: the card says "destroyed".

## Steps

1. Design first, write it into `## Result` before coding: one central point next to `unit_ops.remove_units`
   (a rules_hooks point consulted before ground forces on a planet are destroyed) and one resumable pause, so every
   destruction site gets X-89 without per-site card code. Sites that are atomic today (bombardment, Space Cannon
   Defense) become resumable through that one mechanism. If the design needs more than this ticket can carry,
   split it: stop, set `blocked`, propose the split.
2. Implement the point; wire the X-89 hook to it; keep the combat behaviour identical (existing tests green).
3. Tests: bombardment, Space Cannon Defense, one action card (e.g. Plague) and one agenda destruction each offer
   X-89 and save half rounded up; declining destroys all; the bot answers (`tests/engine/test_legal_windows.py`);
   API flow in `tests/factions/test_flows_pax_tech.py`; Activity line.
4. Docs: `C_technology.md:255-256` → `[U]` (`user 2026-12-08`), gap removed; `R55.md`, `R57.md`;
   `docs/PAX_COVERAGE.md` via `uv run python -m src.audit.pax_coverage --write` (`bsp_x89c4` → coded).

## Done when

- In every listed destruction the X-89 owner is asked and half of the ground forces survive if they accept.

## QA

```bash
uv run pytest -q tests/test_pax_tech_generic_b.py tests/factions/test_flows_pax_tech.py tests/test_battle.py tests/test_invasion.py tests/test_unit_ops.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/test_tickets.py
uv run pytest -q tests/engine/test_legal_windows.py tests/engine/test_fuzz_games.py
uv run ruff check src/core
uv run mypy src/core
```

## Out of scope

- Other "would be destroyed" cards (they may reuse the point later), `frontend/**` beyond the generic offer window.
- Runs after T-0225 (both touch `technologies_pax.py`).
