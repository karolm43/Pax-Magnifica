---
id: T-0202
title: PAX leader fixes - Ggrocuto Rinn, Claire Gibson, Dannel, Sh'val
status: open
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

Ggrocuto Rinn readies any planet and may remove a ground force from the planet's own or an adjacent system; Claire
Gibson transports only infantry and can land them along the path; Dannel's invasion keeps Space Cannon Defense;
Sh'val's hits may split across the defender's planets.

## Context

- Rulings: `docs/rules_pax/C_leaders.md` `## Ggrocuto Rinn (Agent)` ([A] card + `F_xxcha.md`; the T-0117 "own planets
  only" review decision is wrong), `## Claire Gibson (Commander)`, `## Dannel of the Tenth (Hero)` ([C] Space Cannon
  Defense allowed), `## Sh'val, Harbinger (Hero)` ([C] split, defender assigns).
- Gaps: `src/core/hooks/factions/xxcha.py:573-580`, `:620-627`; `src/core/hooks/factions/sol.py:424-428`;
  `src/core/movement.py:1119-1143` (permit without base type); `src/core/invasion.py:853`, `:867-888`;
  `src/core/hooks/factions/sardakk.py:820-838`.
- Lane C.

## Steps

1. Ggrocuto: offer any exhausted planet (any controller); removal from the planet's system or adjacent ones.
2. Claire Gibson: transport permit checks the base type (infantry only); landing along the path (or a declared
   decision in the ticket if the movement model cannot - then `blocked` with the question).
3. Dannel: open the invasion at the step that still runs Space Cannon Defense.
4. Sh'val: the defender assigns the produced hits among their ground forces on any planets of the system.
5. Tests: `tests/test_pax_leaders_a.py`, `tests/test_pax_leaders_b.py`, flows in `tests/factions/test_flows_xxcha.py`,
   `test_flows_sol.py`, `test_flows_yin.py`, `test_flows_sardakk.py`; update the gap entries in `C_leaders.md`.

## Done when

- The gaps listed in `C_leaders.md` are gone; tests green.

## QA

```bash
uv run pytest -q tests/test_pax_leaders_a.py tests/test_pax_leaders_b.py tests/factions/test_flows_xxcha.py tests/factions/test_flows_sol.py tests/factions/test_flows_yin.py tests/factions/test_flows_sardakk.py tests/test_movement.py tests/test_tickets.py
uv run ruff check src/core/hooks/factions src/core/movement.py src/core/invasion.py
uv run mypy src/core/hooks/factions src/core/movement.py src/core/invasion.py
```

## Out of scope

- `frontend/**`; other leaders.
