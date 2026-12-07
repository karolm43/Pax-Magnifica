---
id: T-0205
title: Prototype War Sun II, X-89 Bacterial Weapon, Dimensional Splicer check
status: open
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

Prototype War Sun II can take a hit without SUSTAIN DAMAGE to make its flagship's system a supernova, and the effect
ends with the action; X-89 lets half of the ground forces (rounded up) survive, chosen by their owner; Dimensional
Splicer's hits stay assigned to named ships.

## Context

- Rulings: `docs/rules_pax/C_units.md#Prototype War Sun II` (card wins over R67 §67.9: "for the duration of that
  action"), `docs/rules_pax/C_technology.md#X-89 Bacterial Weapon` ([C] owner chooses survivors),
  `#Dimensional Splicer` ([A] each hit to a named ship).
- Gaps: `src/core/hooks/factions/muaat.py:377`, `:434-436` (offer only after SUSTAIN DAMAGE), `:457` (`Duration.TURN`);
  `src/core/hooks/technologies_pax.py:1495` (X-89 partial); `src/core/battle.py:375-405` (Splicer - likely fixed by
  T-0129 `per_type`; verify and close the gap if so).
- Lane D.

## Steps

1. PWS2: a hit-assignment choice "assign to the war sun for the supernova" independent of SUSTAIN DAMAGE; the effect
   ends at the end of the action (fix R67 §67.9 text).
2. X-89: a destruction-prevention step where the owner picks the survivors.
3. Splicer: test hits on two ship types stay exact; fix only if it fails.
4. Remove the `declare_partial`s; regenerate `docs/PAX_COVERAGE.md`; tests in `tests/test_pax_unit_upgrades.py`,
   `tests/test_pax_tech_generic_b.py`, `tests/test_pax_tech_faction.py`; flow in `tests/factions/test_flows_muaat.py`.

## Done when

- PWS2 and X-89 `coded`; Splicer verified; tests green.

## QA

```bash
uv run pytest -q tests/test_pax_unit_upgrades.py tests/test_pax_tech_generic_b.py tests/test_pax_tech_faction.py tests/factions/test_flows_muaat.py tests/test_battle.py tests/test_tickets.py
uv run ruff check src/core/hooks/factions/muaat.py src/core/hooks/technologies_pax.py src/core/battle.py
uv run mypy src/core/hooks/factions/muaat.py src/core/hooks/technologies_pax.py src/core/battle.py
```

## Out of scope

- Graviton Laser System and Integrated Economy (T-0206), `frontend/**`.
