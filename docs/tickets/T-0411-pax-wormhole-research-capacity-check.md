---
id: T-0411
title: PAX Wormhole Research destruction opens the capacity check
status: open
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

When PAX Wormhole Research (Against) makes a player destroy a carrier or other capacity ship, fighters and ground
forces that no longer fit are dealt with by the normal capacity check: excess ground forces in space are removed
(no "destroyed" triggers), excess fighters are destroyed (they do trigger "destroyed" effects).

## Context

- Ruling: `docs/rules_pax/C_agendas.md:624` (`wormhole-research/4`).
- Card: `assets/data/agendas/absol.json:545`.
- Code: `src/core/hooks/agendas_pax_5.py:849-859` `wh_destroy` calls `destroy_units` and ends; central check
  `src/core/capacity.py:282` `open_capacity_check` (reuse it; check how other "ship destroyed outside combat"
  paths call it - grep callers).
- Strict xfail to flip: `tests/test_pax_agendas_4.py:3251`
  (`test_pax_wormhole_research_against_capacity_causes`).

## Steps

1. `src/core/hooks/agendas_pax_5.py` - after the destruction, open the central capacity check for each affected
   system/player (one call path, same as the other non-combat destroy paths).
2. `tests/test_pax_agendas_4.py` - remove the xfail; the test must show the removed-vs-destroyed cause split.
3. Orchestrator at commit: drop the `todo` for `C_agendas/wormhole-research/4`.

## Done when

- Over-capacity units after the destruction are resolved by the capacity check with the ruled causes; Activity
  shows them (`tests/test_activity.py` stays green).

## QA

```bash
uv run pytest -q tests/test_pax_agendas_4.py tests/test_capacity.py tests/test_activity.py
uv run ruff check src/core/hooks/agendas_pax_5.py
uv run mypy src/core/hooks/agendas_pax_5.py
```

## Out of scope

- `src/core/capacity.py` behaviour changes (call it, do not change it).
