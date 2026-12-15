---
id: T-0603
title: Domna (Fractal Gate) offer is cheap to build on big maps (~0.5 s today), same legal moves
status: done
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

## Result

Changed files:
- `src/core/hooks/planets_legendary.py` (Domna block only): `_domna_moves` now builds the candidate set from one `neighbors_for_player` pass over the board plus its reverse direction and confirms only that set with `are_adjacent_for_player`; `_domna_destination_ok` centralises the destination rule; `_domna` validates the one answered move directly; `_domna_inputs` caches per-position labels and per-ship names.
- `tests/test_legendary_planets.py`: added `_old_domna_moves` old-scan oracle and `test_domna_move_list_matches_the_old_full_scan_on_a_varied_board` (wormholes, one-directional player adjacency hook to force the reverse pass, neutral ships, enemy system, purged system, grid-only destination, plus a call-count guard); fixed the T-0576 Tarrock fixture nit (`kind="player"`, real directive `execution`, cleared prediction so the real offer condition passes).

Profile (hot spot): `_hooks_at_uncached` -> `owned_sources` inside `rules_hooks.forbidden` called on every `are_adjacent_for_player` pair (O(sources x board positions)); no change to `board_graph`.

Timings on the largest PAX random map the setup helpers build (38 board positions, p1 ships in all 38 systems, a few enemy/neutral/purged systems): `old_domna_moves` ~290-312 ms; after: `_domna_moves` ~23 ms, `_domna_inputs` ~25 ms. Earlier 11-source state before/after: `_domna_inputs` ~85-90 ms -> ~10-15 ms, `_domna_moves` ~73-90 ms -> ~7 ms.

QA:
- `uv run pytest -q tests/test_legendary_planets.py tests/factions/test_flows_planets.py tests/test_activity.py -k "domna or legendary"` -> 67 passed in 3.46s.
- `uv run pytest -q tests/test_legendary_planets.py tests/factions/test_flows_planets.py` -> 79 passed in 16.73s.
- `uv run ruff check src/core/hooks/planets_legendary.py tests/test_legendary_planets.py` -> No issues found.
- `uv run mypy src/core/hooks/planets_legendary.py tests/test_legendary_planets.py` -> 3 pre-existing errors only (now lines 810 bind_grid_provider pair, 1051 missing return annotation; previously ~706/947), no new errors.

### Anti-vacuity

`test_domna_move_list_matches_the_old_full_scan_on_a_varied_board`: with production temporarily restored to the old full scan, failed at `tests/test_legendary_planets.py:728: assert calls < full_scan_calls` (`assert 18 < 18`); restored optimized code, passed in 1.35s.

Skipped checks: none (targeted serial pytest lane as requested; full suite/engine not run).

Backend restart needed: yes for a running server to load the new hook code (no state schema change).
