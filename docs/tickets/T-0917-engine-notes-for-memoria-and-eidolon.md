---
id: T-0917
title: Engine notes for the animations of Memoria I and II and of the Eidolon
status: done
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

## Result

### Changed files

- `src/core/movement_paths.py` — read-only `unit_extra_adjacent_hops`: hops allowed only by
  FORBID `movement.unit_extra_adjacent` (not by map, wormholes, Lost Star Chart, Spatial Conduit
  Cylinder or player adjacency).
- `src/core/movement.py` — `_note_unit_extra_hops` + calls in the two functions that finish a move
  (`move_ships`, `move_fleet`). Adjacency is read from the state BEFORE the move; one note per
  move (`units:nomad_flagship`/`units:nomad_flagship2` through `note_point`, `position` = hop end,
  `source_position` = hop start); hops past a rift that removed the flagship are not counted.
- `src/core/hooks/factions/naaz.py` — Eidolon flip notes get `position` (text unchanged);
  `maximum_repair` writes `breakthroughs:naazbt`, "Eidolon Maximum repaired", `position`, and
  `planet` in ground combat, only when it really was damaged.
- `tests/factions/test_nomad.py` — Memoria note tests (both functions, I/II, exclusions, route).
- `tests/factions/test_naaz.py` — Eidolon flip positions, text; Maximum repair notes.

### Risk cases (Wider checks)

- Neighbouring mechanics / feed: existing `ability_used` fact path is unchanged; `tests/test_activity.py`
  passed in QA; new note uses existing `position`/`source_position` keys.
- Both move functions (`move_ships` legacy stack, `move_fleet` whole fleet):
  `test_memoria_notuje_skok_tylko_po_zdolnosci[ships/fleet]`.
- Memoria I vs II variant (`units:nomad_flagship` / `units:nomad_flagship2`):
  `test_memoria_notuje_skok_tylko_po_zdolnosci`.
- Systems adjacent on the map anyway: `test_memoria_bez_noty_gdy_sasiedzi_na_mapie[ships/fleet]`.
- Another ship moves / cannot use the hop: `test_memoria_bez_noty_gdy_rusza_inny_statek` and
  `test_memoria_bez_noty_gdy_inny_statek_nie_moze_przeskoczyc`.
- Lost Star Chart / Spatial Conduit Cylinder hops:
  `test_memoria_bez_noty_gdy_skok_daje_lost_star_chart`,
  `test_memoria_bez_noty_gdy_skok_daje_spatial_conduit_cylinder`.
- Gravity rift: flagship removed before the hop — no note
  (`test_memoria_bez_noty_gdy_szczelina_usunela_flagowca_przed_skokiem`); removed after the hop —
  note still written (`test_memoria_notuje_skok_gdy_szczelina_usunela_flagowca_po_skoku`).
- Longer route, hop in the middle names its ends:
  `test_memoria_dluzsza_trasa_imie_konce_skoku`.
- Preview / refused move free of side effects: `test_memoria_bez_noty_gdy_podglad_albo_odmowa`.
- One note per move, no duplicates, `last_move` unchanged: asserted in
  `test_memoria_notuje_skok_tylko_po_zdolnosci` and `test_memoria_dluzsza_trasa_imie_konce_skoku`.
- Eidolon flip notes position and keep text: `test_eidolon_flip_obowiazkowy_na_starcie`,
  `test_zgrav_po_walce_wraca_do_pojemnosci`.
- Eidolon Maximum repair: damaged/undamaged, space/ground (`planet`), one per round:
  `test_eidolon_maximum_naprawa_notuje_tylko_uszkodzony`; existing fighting-only guard test
  `test_eidolon_maximum_naprawa_tylko_w_swojej_walce` still green.
- Save/load: no new state fields; `ability_notes` entries and `position`/`source_position` are
  already serialized (`GameState`), covered by existing `tests/test_activity.py` notes tests.
- Bots: `src/engine` does not read `ability_notes`; move results/`last_move` unchanged
  (`tests/test_movement.py`, `tests/test_movement_route.py` passed). Engine tests not named in QA
  and not run (test budget).
- Other players see: only public board facts (system ids); `note_point` fires only for the owner
  of the active unit hook; no faction branches in movement code.

### QA

- `uv run pytest -q -n 4 tests/factions/test_nomad.py tests/factions/test_flows_nomad.py tests/test_movement.py tests/test_activity.py tests/test_tickets.py` — 331 passed.
- `uv run pytest -q -n 4 tests/factions -k naaz` — 54 passed.
- `uv run ruff check src tests` — no issues.
- `uv run mypy src tests` — no issues.
- Extra old tests of the changed mechanics: `uv run pytest -q -n 4 tests/test_animation_notes_a.py tests/test_movement_route.py tests/test_breakthrough_units.py` — 66 passed.

### Skipped checks

- Full pytest suite: forbidden by the test budget (orchestrator runs it).
- `tests/engine/`: not named in `## QA` (test budget).
- Playwright/frontend: out of scope (backend only).

### Open questions

None.

### Anti-vacuity

All temporary edits below were made with the edit tool and restored; production code after
restore is identical (`ruff`/`mypy` re-run green).

1. **Memoria note in `move_ships`**: disabled the `_note_unit_extra_hops` call in `move_ships`.
   `test_memoria_notuje_skok_tylko_po_zdolnosci[ships-*]` (both variants) failed at
   `tests/factions/test_nomad.py:333`: `assert [] == ['units:nomad_flagship2']` (2 failed).
   Restored: 21 passed (`-k memoria`).
2. **Memoria note in `move_fleet`**: disabled the `_note_unit_extra_hops` call in `move_fleet`.
   `test_memoria_notuje_skok_tylko_po_zdolnosci[fleet-*]` failed at line 333:
   `assert [] == ['units:nomad_flagship2']` (2 failed). Restored: 21 passed.
3. **Only-ability hops (plain-adjacency guard)**: mutated `unit_extra_adjacent_hops` to treat any
   `unit_extra_adjacent` hop as ability-only. Six tests failed at the `_moved_notes(state, moved) == []`
   assertion: `test_memoria_bez_noty_gdy_sasiedzi_na_mapie` (line 350, both via),
   `test_memoria_bez_noty_gdy_skok_daje_lost_star_chart` (line 396, both via),
   `test_memoria_bez_noty_gdy_skok_daje_spatial_conduit_cylinder` (line 413, both via); e.g.
   line 413 `assert {'seq': '1', 'component': 'units:nomad_flagship', ...} == []`. Restored.
4. **Gravity rift before the hop**: disabled the lost-flagship prefix in `_note_unit_extra_hops`.
   `test_memoria_bez_noty_gdy_szczelina_usunela_flagowca_przed_skokiem` failed at line 425:
   `assert [{'seq': '1', ...'jumped from 101 to 103'}] == []`. Restored.
5. **Eidolon flip note position**: removed `position` from the `units:naaz_mech` note.
   `test_eidolon_flip_obowiazkowy_na_starcie` failed at `tests/factions/test_naaz.py:376`
   `KeyError: 'position'`. Restored: 22 passed (`-k "eidolon or zgrav"`).
6. **Z-Grav flip note position**: removed `position` from the `units:naaz_mech_space` note.
   `test_zgrav_po_walce_wraca_do_pojemnosci` failed at `tests/factions/test_naaz.py:427`
   `KeyError: 'position'`. Restored.
7. **Maximum repair only when damaged**: disabled the `damaged_count <= 0` guard.
   `test_eidolon_maximum_naprawa_notuje_tylko_uszkodzony[ground/space]` failed at line 873:
   `assert repairs(state) == []` (note written for an undamaged unit). Restored.
8. **Maximum repair note**: wrapped the `ability_notes.note(...)` call in `if False`.
   `test_eidolon_maximum_naprawa_notuje_tylko_uszkodzony[ground/space]` failed at line 878:
   `assert 0 == 1` (`len(notes)`). Restored.
9. **Ground-combat `planet`**: set `planet = None` in `maximum_repair`.
   `test_eidolon_maximum_naprawa_notuje_tylko_uszkodzony[ground-vefutii-vefutii]` failed at line
   881: `assert None == 'vefutii'`. Restored; final runs: 21 passed (nomad memoria), 22 passed
   (naaz eidolon/zgrav).

### Attempt 2 — reviews

- `src/core/movement.py` `_note_unit_extra_hops`: early return when the player owns no hook at
  `POINT_MOVEMENT_UNIT_EXTRA_ADJACENT` (same `rules_hooks.hooks_at` check as
  `has_extra_adjacency`); detail is now `"jumped"` (the feed prints `used <component>: jumped from
  <source>` itself; `position`/`source_position` unchanged); docstring states the first-hop rule
  and the repeated-rift visit bound (one line, no code).
- `src/core/hooks/factions/naaz.py` `maximum_repair`: `planet = None if zone == _SPACE else zone`
  (one definition of ground combat).
- New tests in `tests/factions/test_nomad.py`:
  `test_memoria_przewozony_mech_liczy_sie_gdzie_stal` (ruling 5, mech picked up on the route),
  `test_memoria_flota_wielu_statkow_jedna_nota` (flagship + 2 fighters as cargo),
  `test_memoria_bez_noty_gdy_sasiad_przez_wormhole` (both `move_ships` and `move_fleet`),
  `test_memoria_dwie_hops_w_trasie_imie_pierwszy`, `test_memoria_batch_jedna_nota`
  (`movement_batch.move_batch`, two legs, one note); main test pins `detail == "jumped"`.
- New test in `tests/factions/test_naaz.py`:
  `test_eidolon_maximum_naprawa_po_stronie_obroncy` (ground and space, attacker p2 / defender p1).
- QA (final, run once):
  - `uv run pytest -q -n 4 tests/factions/test_nomad.py tests/factions/test_flows_nomad.py tests/test_movement.py tests/test_activity.py tests/test_tickets.py` — 337 passed.
  - `uv run pytest -q -n 4 tests/factions -k naaz` — 56 passed.
  - `uv run pytest -q -n 4 tests/engine -k "move or tactical"` — 44 passed.
  - `uv run ruff check src tests` — no issues.
  - `uv run mypy src tests` — no issues.
- Anti-vacuity (new guard): used `after` instead of `pre_move` in `_note_unit_extra_hops` ->
  `test_memoria_przewozony_mech_liczy_sie_gdzie_stal` failed at `tests/factions/test_nomad.py:489`
  `assert [] == ['units:nomad_flagship2']`; restored (pre_move) -> 1 passed. The early return is a
  pure fast path (no behaviour change); `planet` keeps the value `_combat_zone` returned; the
  detail wording is pinned by `test_memoria_notuje_skok_tylko_po_zdolnosci`. Attempt 1
  anti-vacuity for the note writers, positions, repair guard and planet field still applies.

### Closing (orchestrator, 2026-12-25)

- Built by DeepSeek V4.1 Flash, reviews on Muse Ember: round 1 one APPROVE, one CHANGES_REQUESTED (work on every move also without the ability, missing tests), round 2 APPROVE from the reviewer that had asked for changes; the other one was not asked again.
- QA: pytest 337 and 56 passed, ruff and mypy clean. Full pytest runs before the merge into main. Not run: Playwright.
