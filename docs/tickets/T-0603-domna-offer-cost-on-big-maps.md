---
id: T-0603
title: Domna (Fractal Gate) offer is cheap to build on big maps (~0.5 s today), same legal moves
status: open
owner: builder
scope: backend
created: 2026-12-15
---

## Goal

Building the Fractal Gate offer (and validating its answer) on a large PAX map takes a few tens of milliseconds, not
~0.5 s, with exactly the same set of legal moves. No rule change.

## Context

- Follow-up from block 81 (`docs/PROGRESS.md:632`): "Domna offer cost on big maps ~0.5 s".
- Code: `src/core/hooks/planets_legendary.py:1050-1157`.
  - `_domna_moves` (`:1061-1107`): for every source system with the player's ships it scans ALL
    `board_graph.board_positions(state)` and calls the symmetric `board_graph.are_adjacent_for_player(state, grid, pid,
    source, destination)` for each pair -> O(sources x board positions) adjacency checks, each of which may run the
    player's adjacency hooks.
  - It is called twice per use: by `_domna_inputs` (`:1110-1127`, also on every rebuild of the offer inputs) and again
    by `_domna` (`:1137`) to validate the answer.
  - `_domna_grid` (`:1055-1058`) may rebuild the grid with `grid_from_state` when no grid is bound.
- Why the full scan exists (T-0551 attempt 2, reviewer NIT): the player's extra / cut adjacency must be read from both
  ends, so the one-directional `board_graph.neighbors_for_player` alone was rejected. Keep that guarantee.
- Behaviour that must not change (R60 60.7, `docs/rules/R60.md`; tests in `tests/test_legendary_planets.py` from T-0551):
  wormhole adjacency counts; destination without another PLAYER's ships (neutral ships allowed); purged systems
  excluded; a destination not in `state.systems` must still be a position of this board; only the one ship moves.
- File ownership: T-0576 (open, Tarrock fix) owns the same `planets_legendary.py` and `tests/test_legendary_planets.py`;
  this ticket runs after it in the backend pytest lane.

## Steps

1. Measure first: build a large PAX state (8-player or the largest map the setup helpers support; the player holds
   Domna and has ships in many systems) and time `_domna_inputs` and `_domna_moves` (`time.perf_counter` in a scratch
   script, not in `core/`). Profile (`cProfile`) and name the hot spot in the Result.
2. Fix at the hot spot, keeping the symmetric adjacency guarantee. Likely options (pick by the profile):
   - compute the candidate destinations once per call: `neighbors_for_player(source)` for every source, plus the
     reverse direction from one pass over the board (`d` where `source in neighbors_for_player(d)`), then confirm with
     `are_adjacent_for_player` only for that small candidate set;
   - resolve `_domna_grid` once and reuse it;
   - in `_domna`, validate the single answered move directly instead of rebuilding the full list.
   If the cost is in `board_graph` itself (shared by all callers), stop and report - that is a separate ticket.
3. Tests in `tests/test_legendary_planets.py`:
   - an equivalence test: on a varied board (wormholes, a player adjacency hook if one is easy to set up, neutral
     ships, a purged system) the new move list equals the old full-scan result (keep the old scan as a test helper);
   - all existing Domna tests unchanged and green.
4. Record before / after timings in the Result.

## Done when

- `_domna_inputs` on the large-map state measures under ~50 ms (before / after numbers in the Result).
- The move set is identical (equivalence test); existing Domna / legendary / flow tests green.

## QA

```bash
uv run pytest -q tests/test_legendary_planets.py tests/factions/test_flows_planets.py tests/test_activity.py -k "domna or legendary"
uv run pytest -q tests/test_legendary_planets.py tests/factions/test_flows_planets.py
uv run ruff check src/core/hooks/planets_legendary.py tests/test_legendary_planets.py
uv run mypy src/core/hooks/planets_legendary.py tests/test_legendary_planets.py
```

## Out of scope

- Changing what counts as adjacent, or the Domna rule reading.
- Optimising `board_graph` for other callers.
- Silence / Echo / Prism / Tarrock.
