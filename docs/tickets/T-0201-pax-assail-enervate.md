---
id: T-0201
title: Assail flagship copy and Enervate for every puppeted player
status: open
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

Assail's third clause works: at the start of their turn the Obsidian may treat their flagship as having the text
ability of one puppeted player's flagship until the end of that turn. Enervate's reveal resolves one borrowed
strategic action per puppeted player.

## Context

- Rulings: `docs/rules_pax/F_firmament.md` `## Assail` ([C] "you" = the Obsidian, until the end of that turn; a
  flagship without an ability gives nothing), `## Enervate`, `## Plot cards (general)` ([C] reveal resolves once per
  puppeted player, Marionettes).
- Gaps: `src/core/hooks/firmament_pax.py:354-359` (Assail partial), `:425-441` (Enervate returns after the first
  puppet).
- Copying another faction's flagship ability: find the existing pattern for borrowed abilities (e.g. Yssaril agent
  copies, Mahact commander/edicts) and reuse it - abilities are hooks, never `if faction ==`.
- Lane B, after T-0200 (same file).

## Steps

1. Assail: start-of-turn offer listing the puppeted players' flagships with a text ability; the chosen flagship's
   hooks act for the Obsidian's flagship until end of turn (variant-aware, central hook registry).
2. Enervate: the reveal loops over every puppeted player of that plot.
3. Remove both `declare_partial`; regenerate `docs/PAX_COVERAGE.md`.
4. Tests in `tests/test_pax_gate_plots.py`; API flows in `tests/factions/test_flows_firmament.py`; Activity lines.

## Done when

- Assail and Enervate `coded`; flows green.

## QA

```bash
uv run pytest -q tests/test_pax_gate_plots.py tests/factions/test_flows_firmament.py tests/test_activity.py tests/test_tickets.py
uv run ruff check src/core/hooks/firmament_pax.py
uv run mypy src/core/hooks/firmament_pax.py
```

## Out of scope

- `frontend/**`; other plots.
