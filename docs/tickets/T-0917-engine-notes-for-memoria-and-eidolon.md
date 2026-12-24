---
id: T-0917
title: Engine notes for the animations of Memoria I and II and of the Eidolon
status: open
owner: builder
scope: backend
created: 2026-12-25
---

## Goal

When the Nomad's flagship jumps to or from a system with one of the Nomad's mechs, the engine says so, for Memoria I and for Memoria II. The notes of the Naaz-Rokha mech name their system, and the repair of the Eidolon Maximum is reported. T-0148 draws animations from these notes.

## Context

- The user put Memoria I and II, Starlancer and the Naaz-Rokha mech on the list of T-0148 on 2026-12-25. Starlancer already has a full note (`src/core/hooks/factions/mahact.py:1127`).
- An animation starts from an `ability_used` note: `src/core/ability_notes.py:58` `note` (`position` = where it happens, `source_position` = where the ship came from). Only public facts.
- **Memoria writes no note.** Its ability is adjacency only: `src/core/hooks/factions/nomad.py:192` `_memoria_adjacent`, registered for `nomad_flagship` and `nomad_flagship2` at `POINT_MOVEMENT_UNIT_EXTRA_ADJACENT`
  and read by `_neighbors_for_move` (`src/core/movement_paths.py:212`). A query must stay free of side effects, so the note is written when the move is done.
- The two places that finish a move: `src/core/movement.py:461` (`move_ships`) and `:1304` (whole fleet, `plan_route`). `build_move_record` (`movement_paths.py:780`) already marks a hop that is not on the map as `jump`,
  but Lost Star Chart and Spatial Conduit Cylinder make such hops too.
- Rules: `docs/rules_tirules/F_nomad.md` "Memoria (Flagship)", `docs/rules/R62.md` 62.21. The mechs count where they stood before the move (ruling 5).
- **Eidolon**: `src/core/hooks/factions/naaz.py:427` and `:436` write the notes `units:naaz_mech` and `units:naaz_mech_space` with the system only inside the text. The animation in the battle window works today and must keep working.
- **Eidolon Maximum**: `naaz.py:701` `maximum_repair` repairs it at the start of every combat round and tells nobody.
- Line numbers are from 2026-12-25.

## Steps

1. A move in which the flagship used a hop that only Memoria's ability allows writes one note: `units:nomad_flagship` or `units:nomad_flagship2`, whichever the player has, with `position` = the end of that hop and `source_position` = its start.
   Adjacency is asked on the state before the move.
2. `naaz.py`: both notes get `position`; the text stays. `maximum_repair` writes a note (`breakthroughs:naazbt`, "Eidolon Maximum repaired", `position`, `planet` in ground combat) only when it really was damaged.
3. Tests in `tests/factions/test_nomad.py` and `tests/factions/test_naaz*.py`.

## Done when

- Memoria I and Memoria II each write exactly one note for a move that needed the ability, through both functions that finish a move.
- No note when: the systems are neighbours on the map anyway, another ship moves, the hop came from Lost Star Chart or Spatial Conduit Cylinder, the flagship was removed by a gravity rift before the hop, the move was only previewed or refused.
- A longer route with one such hop in the middle names the two ends of that hop, not of the whole route.
- A damaged Eidolon Maximum gives one repair note per round, an undamaged one gives none; in space and on a planet.
- Legality of moves, their results and `last_move` are unchanged.
- `## Result` has `### Anti-vacuity`: which test fails without each change.

## QA

```bash
uv run pytest -q -n 4 tests/factions/test_nomad.py tests/factions/test_flows_nomad.py tests/test_movement.py tests/test_activity.py tests/test_tickets.py
uv run pytest -q -n 4 tests/factions -k naaz
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- The animations (T-0148), the wording of the Activity feed (T-0907).
- Other effects that make systems adjacent.
