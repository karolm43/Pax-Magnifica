---
id: T-0223
title: PAX Seethe follows the official structure and control rule (user decision)
status: open
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

After Seethe captures a puppet's ground forces, the official rules decide the planet: with no Obsidian unit there
the puppet keeps the planet and its structures; with an Obsidian unit there the puppet's PDS / space dock is
destroyed and control passes. This is today's behaviour; the ticket records it as the user's decision and proves it.

## Context

- User decision 2026-12-08 (final): official rule.
- Card: `assets/data/genericcards/black_spectrum_firmament_plots.json:5`.
- Rulings: `docs/rules_tirules/R_pds.md:13`, `R_space_dock.md:13`, `R_control.md:17-18`, `R_coexistence.md:18,21`.
- Engine path: `firmament_pax.py:832-834` → `capture.from_board` (`capture.py:261-277`) → `unit_ops.remove_units`
  → `control.settle_planet` (`control.py:335-375`). Tests today never assert control or structures
  (`tests/test_pax_capture.py:665-742`; open question in T-0200).

## Steps

1. `docs/rules_pax/F_firmament.md` `## Seethe` — append a `[U]` point (`src: card ...; tirules R_pds.md#...;
   user 2026-12-08`) at the end of the section (no renumbering). Same sentence in `docs/rules/R62.md` §62.30.
2. `tests/test_pax_capture.py` — two cases: (a) no Obsidian unit: puppet keeps control + PDS/dock;
   (b) Obsidian infantry on the planet: PDS/dock destroyed, Obsidian controls. Cite `@pax_ruling`.
3. `tests/pax_rulings_status.json` — status for the new point.

## Done when

- Both cases pass without production changes (if one fails, report it — do not patch `control.py` silently).

## QA

```bash
uv run pytest -q tests/test_pax_capture.py tests/test_pax_ruling_coverage.py tests/test_tickets.py
uv run ruff check tests/test_pax_capture.py
uv run mypy tests/test_pax_capture.py
```

## Out of scope

- `src/core/control.py`, `capture.py`, other plots.
