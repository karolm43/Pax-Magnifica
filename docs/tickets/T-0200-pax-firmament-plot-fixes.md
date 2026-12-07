---
id: T-0200
title: Firmament/Obsidian ruling fixes - Seethe, Extract, The Sowing, Malevolency, Myru Vos
status: open
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

The Firmament/Obsidian components follow our rulings: Seethe never captures the Obsidian's own units, its return is
optional and may put ground forces in space; Extract never offers unit upgrades; The Sowing counts secrets scored
through Plots Within Plots; Malevolency's mandatory reveal always happens and is public; Myru Vos protects only the
ships that moved.

## Context

- Rulings: `docs/rules_pax/F_firmament.md` (`## Seethe` incl. [U] user 2026-12-07 points, `## Extract`,
  `## o The Sowing (Breakthrough)`, `## x Malevolency (Promissory Note)`, `## o Myru Vos (Agent)`) and
  `docs/rules_pax/C_promissory_notes.md#Malevolency`.
- Engine gaps: Seethe own units `src/core/hooks/firmament_pax.py:663-678`, `src/core/capture.py:137-139`; forced return
  `firmament_pax.py:852-862`, `seethe_status_pax` ~`:904`; space return `firmament_pax.py:804-809`, `:928`,
  `capture.py:361`; Extract `firmament_pax.py:528-544` vs `src/core/technology.py:46`; Sowing
  `src/core/hooks/factions/firmament.py:1446-1452` misses `objectives.plot_scored` (`src/core/objectives.py:533-546`);
  Malevolency `factions/firmament.py:1340-1353`; Myru Vos `factions/firmament.py:845-848`, `src/core/space_cannon.py:726-729`.
- Lane B (owns `firmament_pax.py`, `factions/firmament.py`, `capture.py` tonight).

## Steps

1. Seethe: capture skips the capturer's own units; the status return is an optional offer; a returned ground force may
   go to a planet the Obsidian controls in that system or its space area (capacity rules as for placement).
2. Extract: exclude unit upgrades (central `technology` type check).
3. The Sowing: read the Firmament's scored secrets including plot-scored ones (read-only helper in `objectives`).
4. Malevolency: the reveal happens with an empty fleet pool (removes nothing) and publishes a feed note.
5. Myru Vos: immunity only for the ships that moved in that movement.
6. Tests: `tests/test_pax_gate_plots.py`, `tests/test_pax_capture.py`, `tests/test_pax_mechs_breakthroughs.py`,
   API flows in `tests/factions/test_flows_firmament.py`; Activity lines; remove the stale `⚠️ ASSUMPTION 62.30`
   comment at `factions/firmament.py:261` (now [U]).

## Done when

- Every listed gap is gone from `F_firmament.md` / `C_promissory_notes.md` (edit the gap entries when fixed).

## QA

```bash
uv run pytest -q tests/test_pax_gate_plots.py tests/test_pax_capture.py tests/test_pax_mechs_breakthroughs.py tests/factions/test_flows_firmament.py tests/test_activity.py tests/test_tickets.py
uv run ruff check src/core/hooks/firmament_pax.py src/core/hooks/factions/firmament.py src/core/capture.py src/core/space_cannon.py
uv run mypy src/core/hooks/firmament_pax.py src/core/hooks/factions/firmament.py src/core/capture.py src/core/space_cannon.py
```

## Out of scope

- Assail flagship copy and Enervate per puppet (T-0201); `frontend/**`.
