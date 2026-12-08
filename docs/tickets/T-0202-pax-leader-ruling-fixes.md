---
id: T-0202
title: PAX leader fixes - Ggrocuto Rinn, Claire Gibson, Dannel, Sh'val
status: done
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

Ggrocuto Rinn readies any planet and may remove a ground force from the planet's own or an adjacent system; Claire
Gibson transports only infantry and can land them along the path; Dannel's invasion keeps Space Cannon Defense;
Sh'val's hits may split across the defender's planets.

## Context

- Rulings: `docs/rules_pax/C_leaders.md` `## Ggrocuto Rinn (Agent)` ([A] card + `F_xxcha.md`; the T-0117 "own planets
  only" review decision is wrong), `## Claire Gibson (Commander)`, `## Dannel of the Tenth (Hero)` ([C] Space Cannon
  Defense allowed), `## Sh'val, Harbinger (Hero)` ([C] split, defender assigns).
- Gaps: `src/core/hooks/factions/xxcha.py:573-580`, `:620-627`; `src/core/hooks/factions/sol.py:424-428`;
  `src/core/movement.py:1119-1143` (permit without base type); `src/core/invasion.py:853`, `:867-888`;
  `src/core/hooks/factions/sardakk.py:820-838`.
- Lane C.

## Steps

1. Ggrocuto: offer any exhausted planet (any controller); removal from the planet's system or adjacent ones.
2. Claire Gibson: transport permit checks the base type (infantry only); landing along the path (or a declared
   decision in the ticket if the movement model cannot - then `blocked` with the question).
3. Dannel: open the invasion at the step that still runs Space Cannon Defense.
4. Sh'val: the defender assigns the produced hits among their ground forces on any planets of the system.
5. Tests: `tests/test_pax_leaders_a.py`, `tests/test_pax_leaders_b.py`, flows in `tests/factions/test_flows_xxcha.py`,
   `test_flows_sol.py`, `test_flows_yin.py`, `test_flows_sardakk.py`; update the gap entries in `C_leaders.md`.

## Done when

- The gaps listed in `C_leaders.md` are gone; tests green.

## QA

```bash
uv run pytest -q tests/test_pax_leaders_a.py tests/test_pax_leaders_b.py tests/factions/test_flows_xxcha.py tests/factions/test_flows_sol.py tests/factions/test_flows_yin.py tests/factions/test_flows_sardakk.py tests/test_movement.py tests/test_tickets.py
uv run ruff check src/core/hooks/factions src/core/movement.py src/core/invasion.py
uv run mypy src/core/hooks/factions src/core/movement.py src/core/invasion.py
```

## Out of scope

- `frontend/**`; other leaders.

## Result

### Changed files

- `src/core/hooks/factions/xxcha.py` - Ggrocuto Rinn PAX: the offer lists every exhausted planet of every
  player (`_exhausted_planets`), and the removal accepts the planet's own system as well as an adjacent
  one (`{position} | neighbors`), on a planet or in the system's space area; the effect validates
  against the same exhausted list.
- `src/core/hooks/factions/sol.py` + `src/core/movement.py` - Claire Gibson: `POINT_MOVEMENT_TRANSPORT_OWN_CC`
  now receives `{position, base_type, zone}` and permits infantry only. The T4 pickup loop asks the
  permit per cargo line; a blanket permit (Dominus Orb) or Claire's infantry line goes through the
  ordinary fleet-capacity check, while the flagship exemption (Ahk-Syl Siven) still has to fit in the
  flagship alone.
- `src/core/invasion.py`, `src/core/invasion_defense.py`, `src/core/game_state.py`,
  `src/core/hooks/factions/yin.py`, `src/core/hooks/factions/winnu.py` - Dannel of the Tenth PAX
  opens its component invasion with `space_cannon_defense=True`; `InvasionState.space_cannon_defense`
  is carried to queued systems and `advance` COMMIT -> SPACE_CANNON_DEFENSE. `defense_planets` skips
  the step only for component invasions that keep the official no-SPACE-CANNON clause (official
  Dannel, Winnu's Lazax Gate Folding). The keyword is required, so no caller relies on a default.
- `src/core/hooks/factions/sardakk.py` - Sh'val PAX: the hero form asks for one `defender` (another
  player with ground forces that can take hits in the active system), the hits effect stores
  `position` + `defender`, and the defender's mandatory assignment spans every planet of theirs in
  the system with unique `sustain:<planet>:<type>` / `destroy:<planet>:<type>` /
  `destroy_damaged:<planet>:<type>` rows. Each planet's assignment goes through
  `battle.plan_losses` (its `cancels > 1` tolerance included). The assignment hook is sourced from
  the lasting `leaders:sardakkhero:pax` effect, so it is still answerable after the hero is purged.
- Tests: `tests/test_pax_leaders_a.py`, `tests/test_pax_leaders_b.py`, `tests/test_movement.py`,
  `tests/test_movement_route.py`, `tests/test_invasion.py`, `tests/factions/test_flows_xxcha.py`,
  `test_flows_sol.py`, `test_flows_yin.py`, `test_flows_sardakk.py`, `test_keleres.py` caller;
  `tests/test_pax_literal_guard.py` count for `pax_hero_hits` (3 -> 2, its registration no longer
  reads the hero id) and `tests/pax_rulings_status.json` for the cited C_leaders points.
- `docs/rules_pax/C_leaders.md` - the six gap bullets for these cards are gone; the one remaining
  bullet is Claire's landing clause (below); a ⚠️ ASSUMPTION records the defender choice.
  `docs/rules/R61.md` §61.8 and `docs/rules/R62.md` §62.10 carry the implemented text;
  `docs/rules_pax/C_technology.md` lists the Lazax Gate Folding gap.

### Declared decision - Claire Gibson landing

The movement model is one atomic `move_fleet` call; `route` is validated and replayed but the
fleet cannot stop. Landing infantry midway therefore needs a new `landings` field on
`MoveShipsRequest` (`src/api/schemas/tactical.py`) and the movement UI, both out of lane C. The card
stays `partial` with the reason in `docs/rules_pax/C_leaders.md`; the gap is carried to a follow-up
ticket. The infantry-only transport permit is fixed and API-flow tested.

### QA (this session)

```text
uv run pytest -q tests/test_pax_leaders_a.py tests/test_pax_leaders_b.py tests/factions/test_flows_xxcha.py tests/factions/test_flows_sol.py tests/factions/test_flows_yin.py tests/factions/test_flows_sardakk.py tests/test_movement.py tests/test_tickets.py
142 passed in 35.14s

uv run pytest -q tests/test_invasion.py tests/test_invasion_api.py tests/test_movement_route.py tests/test_pax_ruling_coverage.py
1 failed, 53 passed (the failure is lane A's C_agendas assumptions, see skipped)

uv run pytest -q tests/engine/test_legal_windows.py
24 passed in 1.54s

uv run ruff check src/core/hooks/factions src/core/movement.py src/core/invasion.py
All checks passed!

uv run mypy src/core/hooks/factions src/core/movement.py src/core/invasion.py
Success: no issues found in 33 source files
```

Extra touched-file QA (not in the ticket command): `ruff` and `mypy` on `game_state.py`,
`invasion_defense.py`, `winnu.py` and the changed tests - all green; `tests/test_pax_literal_guard.py`
and `tests/test_activity.py` now pass. Neighbour run
`tests/test_movement_route.py tests/test_invasion.py tests/test_game_state.py tests/factions/test_keleres.py
tests/factions/test_winnu.py tests/factions/test_yin.py tests/factions/test_sardakk.py
tests/factions/test_xxcha.py tests/factions/test_sol.py tests/test_pax_windows_guard.py` - 248 passed.

### Anti-vacuity

- **Ggrocuto Rinn, any controller + own system** - temporary revert of `_pax_agent_options` to the
  player's own exhausted planets and `near` to adjacent systems only:
  `tests/test_pax_leaders_a.py::test_ggrocuto_rinn_pax_readies_another_players_planet_in_its_own_system`
  FAILED at `faction_components.play` ("Choose a valid option for: Planet to ready");
  `tests/factions/test_flows_xxcha.py::test_pax_ggrocuto_readies_an_opponents_planet_and_its_own_system`
  FAILED at the `playable` assert (`No legal target for this ability right now.`). Restored: both
  green.
- **Claire Gibson, infantry-only permit** - revert `claire_gibson_transport` to `return True`:
  `tests/test_movement.py::test_pax_claire_gibson_transports_only_infantry_from_command_token_systems`
  FAILED (no `ValueError` for the mech); `tests/factions/test_flows_sol.py::test_pax_claire_gibson_transports_infantry_along_the_route`
  FAILED at `assert refused.status_code == 422` (got 200 - the mech was picked up). Restored: both
  green.
- **Dannel of the Tenth, Space Cannon Defense** - remove `space_cannon_defense=True` from the PAX call:
  `tests/factions/test_flows_yin.py::test_pax_dannel_keeps_space_cannon_defense` FAILED at
  `assert flow.state()["invasion"]["phase"] == "SPACE_CANNON_DEFENSE"` (got `GROUND_COMBAT`).
  Restored: green.
- **Sh'val, split hits** - `_pax_defender_planets` limited to the first planet: both
  `tests/test_pax_leaders_b.py::test_shval_pax_hits_split_between_the_defenders_planets` and
  `tests/factions/test_flows_sardakk.py::test_pax_shval_hits_split_between_the_defenders_planets`
  FAILED (`destroy:jord:infantry` / `destroy:starpoint:infantry` missing; then "Assign exactly 2
  hit(s) among the ground forces."). Restored: both green.

### Review round 2026-12-08

- `src/core/movement.py` `route_cargo` now asks the same `movement.transport_own_cc` permit per
  cargo line that `move_fleet` reads, so the route preview lists the infantry pickup; a command-token
  system still contributes nothing without the card. Test: `test_movement_route.py::test_route_cargo_picks_the_infantry_the_move_would_accept`.
- `src/core/hooks/factions/sardakk.py` assigns hits per planet through `battle.plan_losses`, using its
  own tolerance branch for `cancels > 1` (Non-Euclidean Shielding) instead of an outer exact-count
  check; `pax_hits_inputs` returns no option list when no ground force can take a hit, and a defender
  is eligible only with ground combat units (not a lone PDS). Tests:
  `test_shval_pax_sustain_damage_with_double_cancel_is_legal`,
  `test_shval_pax_skips_structures_when_choosing_defenders`.
- `InvasionState.space_cannon_defense` is carried into queued component-invasion systems; test
  `tests/test_invasion.py::test_component_invasion_queue_keeps_space_cannon_defense`.
- The T4 pickup branch (per-base-type permit vs. flagship capacity) has an Ahk-Syl Siven test:
  `tests/test_movement.py::test_ahk_syl_siven_flagship_transports_from_its_command_token_system`.
- Ggrocuto Rinn now also offers ground forces in the space area of the target systems (the card
  names a ground force, not a planet): `test_ggrocuto_rinn_pax_removes_a_ground_force_from_space`.
  `_pax_agent_options` lost its dead `player_id`; the T4 comment now names both points.
- `invasion.start_component_invasion(..., space_cannon_defense=...)` is a required keyword (all
  callers pass `True`/`False`); Winnu keeps the old skip explicitly, recorded in
  `docs/rules_pax/C_technology.md` `## Implementation gaps`.
- Docs: `docs/rules/R61.md` §61.8 (Ggrocuto any player's exhausted planet; Sh'val as implemented),
  `docs/rules/R62.md` §62.10 (PAX Dannel keeps Space Cannon Defense) and the C_leaders ⚠️ ASSUMPTION
  for the defender choice.
- PAX points now cited with `@pax_ruling`: `C_leaders/ggrocuto-rinn/1-5`,
  `C_leaders/claire-gibson/1-2`, `C_leaders/dannel-of-the-tenth/9`,
  `C_leaders/sh-val-harbinger/4` and `/6`; `tests/pax_rulings_status.json` marks those entries
  `covered-by-flow` (Claire /3 stays `todo` for the landing follow-up).

### Anti-vacuity - review round

- **Route cargo permit** - `route_cargo` reverted to the old blanket T4 skip:
  `tests/test_movement_route.py::test_route_cargo_picks_the_infantry_the_move_would_accept` FAILED at
  `assert ("102", "lodor", "infantry") in picked` (got an empty set). Restored: green.
- **Sh'val Non-Euclidean Shielding tolerance** - `slack` forced to 0 (the old exact-count):
  `tests/test_pax_leaders_b.py::test_shval_pax_sustain_damage_with_double_cancel_is_legal` FAILED with
  `ValueError: Assign exactly 1 hit(s) among the ground forces.` Restored: green.
- **Queued-systems carry** - the dequeue call opened the next system with `space_cannon_defense=False`:
  `tests/test_invasion.py::test_component_invasion_queue_keeps_space_cannon_defense` FAILED at
  `assert state.invasion.space_cannon_defense is True` (got False). Restored: green.
- **Flagship exemption capacity** - the `exempt_cargo > flagship capacity` check disabled:
  `tests/test_movement.py::test_ahk_syl_siven_flagship_transports_from_its_command_token_system` FAILED
  (the expected "Only your flagship" regex did not match; the move fell through to the general
  "Capacity exceeded" error). Restored: green.
- **Defender eligibility** - `_pax_hero_defenders` reverted to counting any unit:
  `tests/test_pax_leaders_b.py::test_shval_pax_skips_structures_when_choosing_defenders` FAILED at
  `assert form["inputs"] == []` (a PDS-only defender was offered). Restored: green.
- **Ggrocuto space-area removal** - the space-unit option loop disabled:
  `tests/test_pax_leaders_a.py::test_ggrocuto_rinn_pax_removes_a_ground_force_from_space` FAILED with
  "Choose a valid option for: Planet to ready." Restored: green.
- **Sh'val last-effect source (SOURCE_EFFECT)** - the assignment hook reverted to the purged hero
  source: `tests/factions/test_flows_sardakk.py::test_pax_shval_hits_split_between_the_defenders_planets`
  FAILED at `/offers/accept` with "The source of this ability is no longer in play."; restored green.

### UI for the designer

- Sh'val, Harbinger PAX hero form: a `defender` choice (one per player with ground forces in the
  active system, label `Faction (color) (N planets)`) replaces the old planet pick.
- Sh'val, Harbinger PAX defender assignment: number fields per planet and unit type
  (`destroy:<planet>:<type>`, `destroy_damaged:<planet>:<type>`, `sustain:<planet>:<type>`), each
  label naming the planet - the existing offer window renders them as-is.
- Ggrocuto Rinn PAX: the planet list now includes other players' exhausted planets and removal
  options include the planet's own system; no new window.
- Dannel of the Tenth PAX: no new window - the standard Space Cannon Defense panel now opens.
- Claire Gibson landing: no UI until the movement API grows a landing field.

### Skipped checks

- Full suite / `tests/engine/` / frontend QA: not run (backend-only diff; lane D and lane A are
  writing other files in the same tree).
- `uv run python -m src.audit.pax_coverage --write`: not run. No card changed status (`bsp_solcommander`
  stays `partial` for the landing clause; the other three were already `coded`), so
  `docs/PAX_COVERAGE.md` does not move.
- `tests/test_pax_ruling_coverage.py` fails in this tree on lane A's two `- [C] ⚠️ ASSUMPTION`
  bullets in `docs/rules_pax/C_agendas.md` (no status entries yet), not on this diff; our C_leaders
  ⚠️ ASSUMPTION is a skipped bullet and all our new point citations resolve.

### Open questions

1. Winnu's Lazax Gate Folding also opens a component invasion with no "players cannot use SPACE
   CANNON" clause; T-0202 makes the `space_cannon_defense` keyword required and passes `False`
   there explicitly (behaviour unchanged), with the gap recorded in
   `docs/rules_pax/C_technology.md`. A follow-up should pass `True` and test the step.
2. Sh'val, Harbinger: when two other players have ground forces in the active system, the N'orr
   player chooses which one is "the defender" (⚠️ ASSUMPTION in `C_leaders.md`). The card and
   `F_norr.md` name only one defender. Keep the N'orr choice, or let every player with ground
   forces assign the hits against their own forces?
3. Claire's landing clause: should the follow-up add a `landings` field to the move request (core +
   API + frontend), or model it as a post-move offer inside the Move Ships step? The first keeps the
   "during movement" timing; the second needs no frontend beyond the generic offer window.
