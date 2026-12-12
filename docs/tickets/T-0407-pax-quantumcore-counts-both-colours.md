---
id: T-0407
title: PAX Quantumcore counts as one red and one yellow prerequisite
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

A PAX player who owns the Quantumcore relic-technology gets both of its colours when a later research checks
prerequisites: it gives one red (WARFARE) and one yellow (CYBERNETIC) prerequisite, while still counting as a
single technology wherever a technology count matters. Today only the first listed colour counts.

## Context

- Ruling: `docs/rules_pax/C_relics.md:159-160` (`C_relics/quantumcore/2`): "it counts as one technology that is
  both red and yellow (one prerequisite of each, one technology when a count matters)".
- Card data: `assets/data/technologies/absol.json:156-159` (`"types": ["CYBERNETIC", "WARFARE"]`).
- Code: `src/core/technology.py:142-155` `tech_color` returns the first type only; `owned_colors` (`:184-195`)
  counts that one colour. `missing_prerequisites` (`:184-193`) already adds `virtual_prerequisites(state,
  player_id)` (`:211-221`) - the central extension point for extra prerequisite colours.
- Relic hooks: `src/core/hooks/relics_pax_b.py` (Quantumcore lives there; follow how other virtual
  prerequisites are fed into `virtual_prerequisites`).
- Strict xfails to flip: `tests/test_pax_relics_b.py:2273`
  (`test_pax_quantumcore_is_not_a_faction_technology_and_counts_both_colours`) and `tests/test_relics.py:1343`
  (`test_pax_quantumcore_is_no_faction_technology`); history in `docs/tickets/T-0384-pax-todo-re-2-c-relics.md:179-181`.
- Do NOT change generic `tech_color` (every other multi-type tech keeps today's behaviour).

## Steps

1. `src/core/hooks/relics_pax_b.py` (and `src/core/technology.py` only if `virtual_prerequisites` has no hook
   point yet) - while the player owns Quantumcore, supply the colour(s) of its `types` that `tech_color` does not
   already count, as a virtual prerequisite. One technology for counts (do not add a second owned tech).
2. `tests/test_pax_relics_b.py`, `tests/test_relics.py` - remove both `xfail` markers; the tests must pass as
   written. Add one assertion that a technology-count check (e.g. a "N technologies" objective or the count
   used by `owned_colors` totals) still sees ONE technology.
3. Orchestrator at commit: `tests/pax_rulings_status.json` - drop the `todo` for `C_relics/quantumcore/2`.

## Done when

- A PAX player with Quantumcore and one red tech meets a 2-red prerequisite; Quantumcore counts once in counts.
- Both former xfail tests pass without the marker; official game unchanged.

## QA

```bash
uv run pytest -q tests/test_pax_relics_b.py tests/test_relics.py tests/test_technology.py tests/test_ruling_coverage.py
uv run ruff check src/core/hooks/relics_pax_b.py src/core/technology.py
uv run mypy src/core/hooks/relics_pax_b.py src/core/technology.py
```

## Out of scope

- `tech_color` semantics for other multi-type techs; frontend.

## Result

- Changed files:
  - `src/core/hooks/relics_pax_b.py`: registered `quantumcore_virtual_prerequisite` — a MODIFY hook at
    `technology.virtual_prerequisites` on the Quantumcore technology source (`_tech_src()`, variant
    `_QUANTUMCORE_TECH_SOURCE`, covers `technologies:absol_techquantumcore`). While the player owns the
    technology it returns 1 for each printed colour in its `types` that `tech_color` does not already
    count (WARFARE); the first colour (CYBERNETIC) stays counted once via `owned_colors`, so the technology
    counts as ONE in generic counts and gives one prerequisite of each colour. `src/core/technology.py`
    was not touched (the hook point already existed).
  - `tests/test_pax_relics_b.py`, `tests/test_relics.py`: removed both strict `xfail` markers; added to
    both Quantumcore/2 tests: `owned_cards == ["absol_techquantumcore"]` and
    `sum(owned_colors(...).values()) == 1` (one technology when a count matters), plus the Done-when
    assertion (Quantumcore + one red technology meets a 2-WARFARE prerequisite).
  - This ticket file (status + Result). Step 3 done on orchestrator request after review approval:
    the `"C_relics/quantumcore/2"` todo entry was deleted from `tests/pax_rulings_status.json` (only that
    entry; `uv run pytest -q tests/test_pax_ruling_coverage.py tests/test_pax_relics_b.py tests/test_relics.py`
    → `255 passed`).
- QA (exact commands from `## QA`, all green):
  - `uv run pytest -q tests/test_pax_relics_b.py tests/test_relics.py tests/test_technology.py tests/test_ruling_coverage.py`
    → `279 passed in 11.17s`
  - `uv run ruff check src/core/hooks/relics_pax_b.py src/core/technology.py` → `Ruff: No issues found`
  - `uv run mypy src/core/hooks/relics_pax_b.py src/core/technology.py` → `mypy: No issues found`
- Skipped: full suite and frontend (out of scope per ticket).

### Anti-vacuity

Temporarily disabled the production hunk by editing `quantumcore_virtual_prerequisite` to `return 0`
(the TEMP anti-vacuity line), ran the two flipped tests: both FAILED — e.g.
`test_pax_quantumcore_is_no_faction_technology`: `AssertionError: assert Counter({'WARFARE': 1}) == Counter()`
at `tests/test_relics.py:1389` (`2 failed in 1.87s`). Restored `return 1`; the same two tests then passed
(`2 passed`), and the full QA pytest run above is green (279 passed).
