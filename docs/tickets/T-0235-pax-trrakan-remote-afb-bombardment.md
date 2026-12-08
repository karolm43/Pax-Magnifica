---
id: T-0235
title: PAX Trrakan Aun Zulok - remote ANTI-FIGHTER BARRAGE and BOMBARDMENT
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

In a PAX game, while the Argent player has Trrakan Aun Zulok (PAX commander) unlocked, their units in systems that
contain their command token and are adjacent to the active system may use ANTI-FIGHTER BARRAGE and BOMBARDMENT
against the active system, the same way they already may fire SPACE CANNON from there.

## Context

- User decision K17 (`docs/rules_pax/audit_2026-12-08/DECISIONS.md:27`): the remote clause buffs every unit
  ability, not only SPACE CANNON. Replaces the `[C]` point `docs/rules_pax/C_leaders.md:404-405`
  (`C_leaders/trrakan-aun-zulok/3`). Card: `assets/data/leaders/black_spectrum.json` (`bsp_argentcommander`).
- Rulings: `docs/rules_tirules/F_argent.md:44-48` has nothing against it. Range rules otherwise unchanged
  (PLANETARY SHIELD still blocks BOMBARDMENT, `docs/rules/R15.md`).
- Existing remote SPACE CANNON: `POINT_SPACE_CANNON_REMOTE` (`src/core/rules_hooks.py:387`), read by
  `src/core/space_cannon.py:324-343` (`fires_remotely`) and `:364-369`; permit
  `src/core/hooks/factions/argent.py:633-650`; extra-die hook `argent.py:618-630` already covers AFB/BOMBARDMENT.
- Missing: AFB units are collected only in the combat system (`src/core/battle.py:804-844`, `resolve_afb`,
  `side_units` at `:817-818`); BOMBARDMENT only in the invasion system (`src/core/invasion_bombard.py:130-203`,
  `bombardment_units`, `bombard_groups`).
- Design: one new generic hook point (e.g. `POINT_UNIT_ABILITY_REMOTE` with the ability name in ctx, or reuse/extend
  the existing remote point), no `if faction ==` in `battle.py` / `invasion_bombard.py`. Remote AFB is only for the
  player who is a participant in the space combat. Remote bombardment units appear in the normal bombardment
  choice (owner picks), never auto-used beyond what local units already do. Activity feed must name the remote units'
  system (check `core/activity.py` coverage).
- Point ids are positional (`tests/test_pax_ruling_coverage.py`). T-0234 edits other `C_leaders.md` points and
  `tests/pax_rulings_status.json` in parallel - touch only your own lines.

## Steps

1. `rules_hooks.py` + `argent.py` - remote permit for AFB and BOMBARDMENT (shared predicate with SPACE CANNON).
2. `battle.py` - `resolve_afb` adds the permitted remote units of a combat participant.
3. `invasion_bombard.py` - remote units with BOMBARDMENT join the bombardment groups for planets in the active system.
4. Docs: `C_leaders.md:404-405` â†’ `[U]` in place, wording: "Your units in systems that contain your command tokens
   and are adjacent to the active system may use ANTI-FIGHTER BARRAGE, SPACE CANNON and BOMBARDMENT; the clause buffs
   every unit ability (user 2026-12-08)"; the R section describing PAX Trrakan, if it says SPACE CANNON only.
5. Tests: remote AFB destroys fighters in the active system; remote bombardment hits a planet; no command token in
   the adjacent system â‡’ no remote roll; commander locked â‡’ no remote roll; non-adjacent â‡’ none. API flow in
   `tests/factions/test_flows_argent.py`. `@pax_ruling("C_leaders/trrakan-aun-zulok/3")`, update
   `tests/pax_rulings_status.json`.

## Done when

- The five cases above hold; official Argent and other factions' AFB/bombardment unchanged (existing tests green).

## QA

```bash
uv run pytest -q tests/factions/test_flows_argent.py tests/test_pax_leaders_b.py tests/test_battle.py tests/test_invasion.py tests/test_space_cannon.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/test_pax_literal_guard.py tests/test_tickets.py
uv run ruff check src/core/rules_hooks.py src/core/hooks/factions/argent.py src/core/battle.py src/core/invasion_bombard.py
uv run mypy src/core/rules_hooks.py src/core/hooks/factions/argent.py src/core/battle.py src/core/invasion_bombard.py
```

If a test file named above does not exist, use the existing file that covers that module and say so in `## Result`.

## Out of scope

- Magen / Prototype War Sun II / Darktalon (T-0234), `frontend/**` (the bombardment window lists groups from the
  backend; if remote groups need a visual cue, note it in `## Result` for a later design ticket).


## Result

### Changed files

- `src/core/rules_hooks.py` - new PERMIT point `unit_ability.remote` (ctx `ability` = "afb" / "bombardment"); `space_cannon.remote` unchanged.
- `src/core/hooks/factions/argent.py` - `trrakan_remote_ability` is the shared predicate; registered on the new point as well as `space_cannon.remote` (PAX variant only).
- `src/core/battle.py` - `remote_afb_units` (ONE reader for the step and the "has AFB" check); `resolve_afb` rolls the remote groups, logs `remote: <position>` and writes the activity note; `_after_start` opens the AFB step when only remote units have AFB. A remote group gets the Trrakan extra die and its galvanized dice like a local one (the die is picked among all rolling groups and never granted twice to one base type); `set_afb_picks` accepts a remote-only group.
- `src/core/invasion_bombard.py` - `local_bombard_groups` (former `bombard_groups` body), `remote_bombard_units` (the APPLICATION grid: the caller's `grid`, else `board_graph.bound_grid()` - hyperlanes included; no map = no remote groups), `bombard_groups` merges remote counts into the same base type; `bombard` keeps all-or-nothing for LOCAL units only (remote ones are optional), rejects over-assignment, and notes the remote system(s) that took part.
- `src/core/invasion.py`, `src/engine/legal_tactical.py` - pass the grid they have to `bombard_groups`.
- `src/core/ability_notes.py`, `src/core/activity.py` - `source_position`: the ability fact's `position` is where the effect happens (the active system), the units' system goes in its own field.
- `frontend/src/api/boardQueries.ts`, `.../ActivityPanel/describeActivity.tsx` - the ability line names the remote source system ("... from <system>").
- `docs/rules_pax/C_leaders.md` - `C_leaders/trrakan-aun-zulok/3` `[C]` -> `[U]` in place, K17 wording + remote AFB is automatic (orchestrator decision: no owner downside).
- `docs/rules/R61.md` - argentcommander paragraph names the AFB/BOMBARDMENT readers, the extra/galvanized dice and the automatic AFB.
- `tests/pax_rulings_status.json` - removed the `C_leaders/trrakan-aun-zulok/3` "todo" entry (now cited by tests); `/4` untouched.
- `tests/test_pax_literal_guard.py` - `argent.py:<module> "argentcommander"` count 5 -> 7 (the second registration loads the constant twice).
- `tests/test_pax_leaders_b.py` - ten `@pax_ruling("C_leaders/trrakan-aun-zulok/3")` tests: remote AFB destroys fighters; extra + galvanized dice on a remote group (and the pick names the remote type); no token / locked commander / non-adjacent => no remote AFB; remote bombardment hits a planet; PLANETARY SHIELD blocks it; local mandatory / remote optional plus over-assignment rejection; two source systems of one type give one merged group; the map fallback (bound application grid, and no map = nothing).
- `tests/factions/test_flows_argent.py` - `test_pax_trrakan_remote_afb`, `test_pax_trrakan_remote_bombardment` through the real API (AFB step, fighters lost, activity fact has `position` = active system + `source_position` = remote; bombardment panel lists the remote group and the hits land).
- `tests/test_activity.py` - `test_ability_note_carries_the_remote_source_system`.
- `frontend/src/.../describeActivity.trrakan.test.tsx` (new) - the source system is rendered; a local use keeps the old wording.

### QA

- `uv run pytest -q tests/factions/test_flows_argent.py tests/test_pax_leaders_b.py tests/test_battle.py tests/test_invasion.py tests/test_space_cannon.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/test_pax_literal_guard.py tests/test_tickets.py tests/engine/test_legal_windows.py`
  -> **292 passed** on the run captured here. A later re-run (after the concurrent T-0238 session touched
  `src/core/hooks/relics_actions.py`) reports 291 passed + the literal guard's
  `_continue_destroy_planet 'stellarconverter'` unclassified entry - that file is not in this ticket's scope.
- `uv run pytest -q tests/test_invasion_bombard.py` - the file does not exist; `tests/test_invasion.py` covers
  `invasion_bombard` and is green (used above).
- `uv run ruff check` on the six core files + `src/engine/legal_tactical.py` + the three test files - clean.
- `uv run mypy` on the same core/engine files - clean.
- `npx tsc --noEmit -p tsconfig.app.json` - no errors.
- `npx eslint` on `describeActivity.tsx`, `describeActivity.trrakan.test.tsx`, `boardQueries.ts` - clean.
- `npx vitest --run src/domains/game-shell/components/ActivityPanel` -> **71 passed**.
- Skipped: `uv run python -m src.audit.hook_coverage --write` (regenerates `docs/pokrycie_hookow/**` and would
  pick up the concurrent sessions' half-done hooks). The new point is therefore missing from that generated report.

### Anti-vacuity

1. Disabled the new registration (`register(POINT_UNIT_ABILITY_REMOTE, ...)`) in `argent.py`:
   `test_trrakan_pax_remote_afb_destroys_fighters_in_the_active_system` -> `ANNOUNCE is not AFB`;
   `test_trrakan_pax_remote_bombardment_hits_a_planet` -> `COMMIT is not BOMBARDMENT`; both API flows failed.
   Restored: green.
2. Disabled both readers (`return []`): the same two failures; restored: green.
3. Reviewer fix 1 (remote bonus dice): `extra = 0` -> `test_trrakan_pax_remote_afb_gets_the_extra_and_galvanized_dice`
   failed with `KeyError: 'extraDice'` at the first assertion; restored: green.
4. Reviewer fix 2 (activity field): dropped `source_position` from the fact -> `test_ability_note_carries_the_remote_source_system`
   failed (`{'leaders:argentcommander': ('102', None)} != {..., ('102', '103')}`); restored: green.
   The vitest: removed the render line -> `describeActivity.trrakan.test.tsx` failed
   ("used Trrakan Aun Zulok: ANTI-FIGHTER BARRAGE" vs expected "... from System 103"); restored: 71 passed.
5. Reviewer fix 3 (application grid): `map_grid = grid` (no fallback) ->
   `test_trrakan_pax_remote_bombardment_merges_two_source_systems` failed (`[] != [dreadnought x2]`);
   restored: green.

### Notes / open questions

- Frontend: the battle side panel and the bombardment rows are counts per base type, so a remote unit shows as
  extra count/dice; the roll log carries `remote` and the Activity line now names the source system. A system
  badge on the battle window / bombard rows is still a later design item (the API `BattleRollView` drops `remote`).
- Remote groups merge with local ones of the same base type (identical units); the player chooses how many of the
  pool bombard, and the engine requires every LOCAL unit to be used while remote units stay optional.
- The extra die is picked per base type among local AND remote groups; when a type stands in both systems the
  die goes to the local group (one die, never two).
- Remote AFB stays automatic with the combat (orchestrator decision: no owner downside).
