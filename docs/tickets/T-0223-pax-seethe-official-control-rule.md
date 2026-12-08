---
id: T-0223
title: PAX Seethe follows the official structure and control rule (user decision)
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

After Seethe captures a puppet's ground forces, the official rules decide the planet: with no Obsidian unit there
the puppet keeps the planet and its structures; with an Obsidian unit there the puppet's exposed PDS / space dock
is destroyed and the puppet keeps the planet (Thunder's Edge: a structure-only controller keeps control while
another player's ground forces coexist there). This is today's behaviour; the ticket records it as the user's
decision and proves it.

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
   (b) Obsidian infantry on the planet: the exposed PDS/dock is destroyed, the puppet keeps control.
   Cite `@pax_ruling`.
3. `tests/pax_rulings_status.json` — status for the new point.

## Done when

- Both cases pass without production changes (the structure-only puppet keeps control in both; only the exposed
  structures differ). If a case fails, report it — do not patch `control.py` silently.

## QA

```bash
uv run pytest -q tests/test_pax_capture.py tests/test_pax_ruling_coverage.py tests/test_tickets.py
uv run ruff check tests/test_pax_capture.py
uv run mypy tests/test_pax_capture.py
```

## Out of scope

- `src/core/control.py`, `capture.py`, other plots.

## Result

Answer: option A - the user chose "the official rule", and the official rule is the Thunder's Edge
clarification right under the cited lines (a structure-only controller keeps the planet while another
player's ground forces coexist there); only the exposed PDS/space dock is destroyed. The ticket's
"control passes" wording was the core `R_control.md:17` reading without that clarification, so the goal
now says the puppet keeps the planet in both cases.

### Changed files

- `docs/rules_pax/F_firmament.md` - `## Seethe`: new `[U]` point appended at the end (index 7, no
  renumbering), `src: card genericcards/bsp_seethe; tirules R_pds.md#Rules Reference; tirules
  R_space_dock.md#Rules Reference; tirules R_control.md#Rules Reference; tirules R_coexistence.md#Notes;
  user 2026-12-08`.
- `docs/rules/R62.md` §62.30 - the same sentence as a PAX Seethe sub-bullet under "PAX versions" (the
  official Seethe bullet above destroys every unit and is unchanged).
- `tests/test_pax_capture.py` - `_reveal_seethe` helper plus two tests, both `@pax_ruling("F_firmament/seethe/7")`:
  - `test_pax_seethe_keeps_the_puppets_planet_and_structure_without_an_obsidian_unit` (a);
  - `test_pax_seethe_destroys_the_exposed_structures_and_keeps_the_puppets_planet` (b).
- `tests/pax_rulings_status.json` - status for `F_firmament/seethe/7`.

No production change: `control.settle_planet` / `capture.from_board` were only read.

### QA

- `uv run pytest -q tests/test_pax_capture.py tests/test_pax_ruling_coverage.py tests/test_tickets.py`
  → 49 passed.
- `uv run ruff check tests/test_pax_capture.py` → clean.
- `uv run mypy tests/test_pax_capture.py` → clean.

### Anti-vacuity

Test-only ticket: each new assertion was flipped in place, the two tests were run alone (`--tb=line`),
then the file was restored. Every flip failed on the changed line:

- (a) `test_pax_seethe_keeps_the_puppets_planet_and_structure_without_an_obsidian_unit`
  - line 740 captured tokens flipped to `{}`: `assert {'infantry': 1} == {}` — FAILED.
  - line 741 owner flipped to `"p1"`: `assert 'p2' == 'p1'` — FAILED.
  - line 742 PDS count flipped to `0`: `assert 1 == 0` — FAILED.
  - line 745 puppet infantry flipped to `1`: `assert 0 == 1` — FAILED.
- (b) `test_pax_seethe_destroys_the_exposed_structures_and_keeps_the_puppets_planet`
  - line 763 captured tokens flipped to `{}`: `assert {'infantry': 1} == {}` — FAILED.
  - line 764 owner flipped to `"p1"`: `assert 'p2' == 'p1'` — FAILED.
  - line 765 PDS count flipped to `1`: `assert 0 == 1` — FAILED.
  - line 768 space dock count flipped to `1`: `assert 0 == 1` — FAILED.
  - line 771 Obsidian infantry flipped to `0`: `assert 1 == 0` — FAILED.

Restored run (identical file): 49 passed, ruff and mypy clean.

### Skipped

- Full suite and `tests/engine/` - not in this ticket's QA block; nothing outside the named files changed.

### Open questions

- None. The docs sentence lives under §62.30 "PAX versions" because the official Seethe bullet describes
  destruction, not capture.


