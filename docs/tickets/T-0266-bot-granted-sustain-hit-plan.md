---
id: T-0266
title: Bot hit planner uses granted Sustain Damage (Metali Void Shielding stall)
status: done
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

A bot whose ship has Sustain Damage granted by a component (Metali Void Shielding) can assign hits: one ship
taking 2 hits sustains one and is destroyed by the second, instead of the game stalling in
`COMBAT_ASSIGN_HITS` / the Space Cannon hit window. 6 of 80 official fuzz games stalled here.

## Context

- Finding: `docs/audit/2026-12-09/FUZZ_OFFICIAL.md` "Findings" 1 (seeds 5, 8, 12, 13, 40, 53; 13 is Space
  Cannon). Each has a `--replay-file` command in that report.
- Rulings (checked by `rulings` 2026-12-09): `C_relics.md:68,70` (Metali Void Shielding /1, /3),
  `R_sustain_damage.md:10-14,24` (rules-reference /1, /2, /4, notes /5), `R_space_cannon.md:47` (notes /7).
  A granted sustain cancels one hit, the ship becomes damaged, and the same ship may then be destroyed by
  another hit of the same event. Optional, once per hit-production event.
- Core is already right: `src/core/battle.py:1839-1857` counts `granted` and accepts
  `sustain={ship:1}` + `destroy_damaged={ship:1}` for one ship; `required_hits` in
  `src/core/battle_units.py:628-632` is right.
- The bug is the engine: `src/engine/legal_tactical.py:179` `can = unit.sustain or unit.champion_sustain`
  ignores `unit.granted` (no `granted` anywhere in `src/engine/`), so it only emits `destroy` plans and
  `battle.py:1863` rejects them ("Cover exactly N hit(s)"). Check the Space Cannon hit planner in
  `src/engine/` for the same predicate.
- Human UI already builds the "sustain then destroy" plan (`frontend/src/domains/battle/battleAssign.ts:185-187`,
  `SpaceCannonParts.tsx:124-127`); not in scope.

## Steps

1. `src/engine/legal_tactical.py` (and any other engine hit planner with the same predicate) - treat a unit
   as sustain-capable when it has granted sustain (prefer the existing `sustainable` value over a new
   predicate), so the planner emits sustain + `destroy_damaged` on the same ship when hits exceed ships.
2. `docs/rules/R39.md` §W7/W8 - one sentence: component-granted Sustain Damage counts like printed Sustain
   Damage, and a ship that used it may be destroyed by another hit of the same event (cite `C_relics.md:68`).
   `docs/rules/R40.md:46` - drop the stale "Sustain Damage in Space Cannon ⚠ TODO" (implemented,
   `space_cannon.py:1062-1064`).
3. Tests (engine): one ship with granted sustain + 2 hits -> the planner produces a legal plan accepted by
   core (combat and Space Cannon). Cite the ruling IDs above with `@ruling(...)` where the repo convention
   does so for engine tests; otherwise in the docstring.
4. Re-run the 6 replay commands from `FUZZ_OFFICIAL.md` Findings 1; all must finish without the stall.

## Done when

- The six replays no longer stall in hit assignment.
- New engine test covers one ship / granted sustain / 2 hits in combat and in Space Cannon.
- `uv run python -m tests.engine.fuzz --corpus` passes (or any remaining failure is a different, listed finding).

## QA

```bash
uv run pytest -q tests/engine/test_legal_choices.py tests/engine/test_legal_windows.py tests/test_relics.py tests/rulings_general/test_rulings_relics.py
uv run python -m tests.engine.fuzz --corpus
uv run ruff check src/engine tests/engine
uv run mypy src/engine tests/engine
```

Put the new cases in `tests/engine/test_legal_choices.py` (it already covers `legal_tactical.py`).

## Out of scope

- `src/core/` (core already validates correctly) and the frontend.
- Other fuzz findings (Rearmament Agreement, elimination, PAX stalls) - own tickets.
- Trailer files of the parallel session.

## Result

The engine's one hit-assignment planner now treats component-granted Sustain Damage like printed
Sustain Damage, so a bot with one ship and two hits gets a legal "sustain + destroy the damaged
ship" candidate instead of an illegal one-hit plan.

### Changed files

- `src/engine/legal_tactical.py` - `_loss_plan` takes Sustain capability from
  `CombatUnit.sustainable` (printed, champion and granted; no second predicate), caps granted uses
  at one per assignment (same rule as `battle.plan_losses`), and returns `None` when the pool
  cannot cover the required hits so `loss_plans` no longer emits an incomplete (always rejected)
  plan. `loss_plans` skips the `None` plan. All combat / Space Cannon / bombardment / planet-defense
  hit assignment goes through this planner (`legal._assign_hits`, `legal_tactical.space_cannon_window`,
  `_planet_losses`).
- `tests/engine/test_legal_choices.py` - two new cases: one ship with granted sustain + 2 hits in
  combat (`COMBAT_ASSIGN_HITS`) and in Space Cannon; the expected plan is present and every emitted
  candidate is accepted by core.
- `docs/rules/R39.md` - W8: component-granted Sustain Damage counts like printed Sustain Damage and
  the ship it damaged can be destroyed by another hit of the same event (cited `C_relics.md:68`).
- `docs/rules/R40.md` - dropped the stale "Sustain Damage in Space Cannon" TODO (implemented in
  `space_cannon.py:1062-1064`).

### QA

- `uv run pytest -q tests/engine/test_legal_choices.py tests/engine/test_legal_windows.py tests/test_relics.py tests/rulings_general/test_rulings_relics.py`
  -> `246 passed in 339.68s`.
- `uv run ruff check src/engine tests/engine` -> `All checks passed!`.
- `uv run mypy src/engine tests/engine` -> `Success: no issues found in 43 source files`.
- `uv run python -m tests.engine.fuzz --corpus` -> **not run by builder** (orchestrator runs the
  corpus once per batch; user decision after three parallel runs starved each other).
- `--replay-file` for all six Finding 1 bundles (sequential, `--out fuzz_reports/t0266_replay`,
  0 failure bundles written):
  - `fuzz_cards_seed5` -> `1 games, 1331 steps, 0 failed` (old stall at step 1133)
  - `fuzz_random_seed8` -> `1 games, 1246 steps, 0 failed` (old stall at 681)
  - `fuzz_cards_seed12` -> `1 games, 1750 steps, 0 failed` (old stall at 1367)
  - `fuzz_siege_seed13` -> `1 games, 1725 steps, 0 failed` (old stall at 16)
  - `fuzz_cards_seed40` -> `1 games, 1404 steps, 0 failed` (old stall at 32)
  - `fuzz_agenda_seed53` -> `1 games, 1755 steps, 0 failed` (old stall at 627)
  - Each game now runs to its natural end (VP/round limit) instead of stalling in hit assignment.

### Anti-vacuity

Both new tests were run with the granted path disabled again
(`room = unit.sustainable if unit.sustain or unit.champion_sustain else 0`), then restored:

- `test_granted_sustain_plan_covers_two_hits_in_combat` - failed at
  `tests/engine/test_legal_choices.py:1307`, `assert any(...)`, `AssertionError: []` (no
  `BattleAssign` candidate at all).
- `test_granted_sustain_plan_covers_two_space_cannon_hits` - failed at
  `tests/engine/test_legal_choices.py:1345`, `assert any(...)`, `AssertionError: []` (no
  `SpaceCannonAssign` candidate at all).
- With the change restored: `uv run pytest -q tests/engine/test_legal_choices.py -k
  "granted_sustain or loss_plans"` -> `3 passed`.

### Skipped checks

- `--corpus`: not run by builder (see QA) - orchestrator runs it per batch.
- Full `tests/engine` suite and a full fuzz audit: out of this ticket's QA list; the targeted
  engine files and the six official replays are green.

### Open questions

- None functional. Note the corpus was also attempted once serially before the decision; the first
  6 seeds passed (`seed=4,7,3,11,16,33`) before the run was stopped, so no corpus evidence is
  claimed here.
