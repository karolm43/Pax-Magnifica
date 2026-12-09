---
id: T-0268
title: Mandatory offers are re-checked before they resolve; an impossible one is dropped and logged
status: done
owner: builder
scope: backend
created: 2026-12-09
---

## Goal

A mandatory effect that can no longer be resolved never stalls the game. Example: Rearmament Agreement "For"
asks Naaz-Rokha to place a mech while Eidolon Maximum forbids placing their mechs; today every answer is
rejected and declining is refused. Example 2: two Naalu Iconoclast offers in one window with one mech left in
reinforcements. The engine re-checks every mandatory offer before it resolves it; if it cannot be resolved, the
offer is dropped and the Activity feed says why.

## Context

- User decision 2026-12-09: engine-wide policy "a mandatory offer whose condition no longer holds, or whose
  effect is forbidden by a 'cannot', is dropped with an Activity feed entry" (not per-card special cases).
- Rulings (checked by `rulings` 2026-12-09): `R_abilities.md:16` ("cannot" is absolute), `:17` (persistent
  beats one-time), `:20` (resolve as much as possible); `C_agendas.md:279` (no home planet => no mech, outcome
  still resolves); `assets/data/breakthroughs/te_breakthroughs.json:317` Eidolon Maximum "Game effects cannot
  place or produce your mechs"; `F_naalu.md:104` (Iconoclast only if a mech is in reinforcements);
  `R_component_limitations.md:27` (deploy/placement only from reinforcements, never from the board for it);
  `R_abilities.md:35` (two occurrences => two offers is legal).
- Finding: `docs/audit/2026-12-09/FUZZ_OFFICIAL.md` Findings 3 (seed 65/mixed, replay command there) and
  "Harness corrections" / `SUMMARY.md` finding 8.
- Code: `src/core/triggers.py` `_drop_stale_offers` skips mandatory offers; `accept_offer` re-runs
  `hook.inputs` (`:819-825`) but not `hook.condition`; decline refused `:885-886`.
  `src/core/hooks/agendas_directives.py:963-964` `on_outcome(...)` has no `condition=` although
  `src/core/agendas_common.py:100` supports one; ready predicate `board_reinforcements.can_place`
  (`src/core/board_reinforcements.py:54-62`, checks `place_forbidden` at `:58`).
  `src/core/hooks/factions/naalu.py:431-438` (trigger gate), `:457-465` (placement without supply check).
- Activity feed rule: `core/activity.py` + `frontend/src/.../ActivityPanel/describeActivity.tsx` +
  `tests/test_activity.py`.

## Steps

1. `src/core/triggers.py` - one central re-check: before a mandatory offer is presented/answered (and in
   `_drop_stale_offers`), evaluate its hook `condition`; if false, drop it and record one Activity event
   (new kind, e.g. `offer_lapsed`, with component + player + short reason). Keep this the only place.
2. `src/core/hooks/agendas_directives.py` - give the Rearmament Agreement "For" outcome hook a `condition` using
   `board_reinforcements.can_place` (covers Eidolon Maximum and any other placement ban). Other players still
   place their mech.
3. `src/core/hooks/factions/naalu.py` - Iconoclast condition checks reinforcements at answer time too (via the
   same central re-check); placement never takes a mech from the board.
4. Activity: `core/activity.py`, `describeActivity.tsx` (one plain English line), `tests/test_activity.py`.
5. Tests: `@ruling` tests for Rearmament + Eidolon Maximum (Naaz skipped, others place) and for two Iconoclast
   offers with one mech (first resolves, second lapses). Flow scenario in
   `tests/factions/test_flows_naazrokha.py` / `test_flows_naalu.py` if the flow guard requires it.
6. Re-run the seed 65 replay from `FUZZ_OFFICIAL.md`.

## Done when

- The seed 65 replay passes the Rearmament Agreement round.
- A mandatory offer whose condition became false disappears with one Activity line; no other behaviour changes
  (existing mandatory offers still cannot be declined while resolvable).
- Guards green: `tests/test_activity.py`, `tests/test_ruling_coverage.py`, `tests/factions/test_flow_coverage.py`.

## QA

```bash
uv run pytest -q tests/test_triggers.py tests/test_activity.py tests/rulings_general/test_rulings_agendas_2.py tests/factions/test_naalu.py tests/test_ruling_coverage.py tests/factions/test_flow_coverage.py
uv run pytest -q -n auto tests/factions
uv run ruff check src/core tests
uv run mypy src/core/triggers.py src/core/hooks/agendas_directives.py src/core/hooks/factions/naalu.py src/core/activity.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/ActivityPanel
```

If a named test file does not exist, use the one that covers the module and say so in `## Result`. Adjust the
`ActivityPanel` path to where `describeActivity.tsx` actually lives.

## Out of scope

- Elimination and stale windows (T-0269), engine hit planner (T-0266), expeditions (T-0267).
- Non-mandatory offers (unchanged).
- Trailer files of the parallel session.

## Result

Status: `review`. The policy lives in one function, `triggers._mandatory_lapse_reason` (condition + form),
consumed by `drop_unanswerable_offers` (every settle), `_drop_stale_offers` (same window after an answer)
and the guard in front of `accept_offer`. No per-card special cases.

Changed files:

- `src/core/triggers.py` - `_mandatory_lapse_reason` + `_lapsed_component` + `LAPSE_CONDITION` /
  `LAPSE_NO_ANSWER`; `drop_unanswerable_offers` re-checks `hook.condition` before the form and writes one
  note per dropped offer; `_drop_stale_offers` no longer skips mandatory offers (still advances nothing -
  the answer path does); `accept_offer` lapses an unresolvable mandatory offer instead of letting every
  answer fail (TOLL offers exempt, as before); `_run_visible` ignores a lapse note when deciding whether
  the hook wrote its own note.
- `src/core/ability_notes.py` - `lapsed()` writes the feed note (`lapsed=True`, reason in `detail`); rides
  the existing list/seq, so no `GameState` field change was needed. Module docstring documents it.
- `src/core/activity.py` - a lapsed note becomes the `offer_lapsed` fact (player, component, reason), never
  `ability_used`.
- `src/core/hooks/agendas_directives.py` - Rearmament Agreement "For" gets `condition=_rearm_can_place`:
  a controlled home planet AND `board_reinforcements.can_place(state, pid, "mech")` (covers Eidolon Maximum,
  any other placement ban, and the empty-supply / board-source case).
- `src/core/hooks/factions/naalu.py` - `iconoclast` returns when the mech supply is empty (placement never
  takes a mech off the board); the condition is re-read by the central re-check.
- `frontend/src/.../ActivityPanel/describeActivity.tsx` - one line for `offer_lapsed`.
- Tests: `tests/test_triggers.py` (re-check at resolve time, one note per offer, still not declinable),
  `tests/test_activity.py` (`offer_lapsed` fact, never a use), `tests/rulings_general/test_rulings_agendas_2.py`
  (Rearmament + Eidolon Maximum: Naaz-Rokha never asked, Sol/Xxcha place), `tests/factions/test_naalu.py`
  (two offers / one mech: first places, second lapses with one feed fact, count never 5; empty supply places
  nothing), new `describeActivity.offers.test.tsx`.

Ticket paths vs reality: the agenda modules live in `src/core/hooks/` (`agendas_directives.py`), not
`src/core/`; `agendas_common.py` needed no change. `test_flows_naazrokha.py` does not exist
(`tests/factions/test_flows_naaz.py`); no flow scenario was added - `test_flow_coverage.py` is green
without one and two relic forges in one turn are refused by the action budget, so the two-offer window is
not reachable through that API path (the state itself is covered by the `test_naalu.py` test).

### QA (all run in this session)

| Command | Outcome |
|---|---|
| `uv run pytest -q tests/test_triggers.py tests/test_activity.py tests/rulings_general/test_rulings_agendas_2.py tests/factions/test_naalu.py tests/test_ruling_coverage.py tests/factions/test_flow_coverage.py` | 264 passed |
| `uv run pytest -q -n auto tests/factions` | 1916 passed (96 s) |
| `uv run ruff check src tests` | All checks passed |
| `uv run mypy src/core/triggers.py src/core/hooks/agendas_directives.py src/core/hooks/factions/naalu.py src/core/activity.py src/core/ability_notes.py` | Success, 5 files (the ticket's `src/core/agendas_directives.py` path does not exist) |
| `cd frontend; npx tsc --noEmit -p tsconfig.app.json` | clean |
| `cd frontend; npx eslint <describeActivity.tsx + new test>` | clean |
| `cd frontend; npx vitest --run src/domains/game-shell/components/ActivityPanel` | 75 tests in 26 files passed (73 old + 2 new) |
| `uv run python -m tests.engine.fuzz --replay-file fuzz_reports/official/fuzz_mixed_seed65.json --out fuzz_reports/replay_t0268` | `OK seed=65 mixed players=6 round=8 steps=2122 1003.5s`, 0 failed (the old stall was round 7; the game now plays through it) |
| extra regression runs: `tests/test_agenda_effects.py tests/test_agenda_phase.py tests/test_pax_agendas_0..4.py tests/test_agendas_smoke.py tests/test_rulings_audit.py tests/test_offer_inputs_structure.py tests/rulings_general` | 1831 passed |
| extra regression run: `tests/test_offers.py tests/test_battle.py tests/test_combat_auto_assign.py` | 47 passed, 3 failed - `test_offers.py::test_infantry_ii_*` fail identically on a clean `HEAD` worktree (verified), so the failure predates this ticket |

### Anti-vacuity

- `test_warunek_obowiazkowej_oferty_czytany_przy_rozstrzygnieciu` - with the condition check disabled in
  `_mandatory_lapse_reason`: `tests/test_triggers.py:415 assert state.pending_offers == []` → `assert [PendingOffer...] == []`. Restored: 4 passed together with the tests below.
- `test_iconoclast_druga_oferta_gasnie_gdy_zabraknie_mecha` - same revert:
  `tests/factions/test_naalu.py:681 assert not _offers(after, "p1", "Iconoclast")` (the second still pending).
- `test_iconoclast_pusty_stan_nie_bierze_mecha_z_planety` - with the supply guard removed:
  `tests/factions/test_naalu.py:699 assert {'mech': 5} == {'mech': 4}` (a mech minted).
- `test_rearmament_nie_pyta_gracza_ktoremu_eidolon_maximum_zakazuje_mecha` - with `condition=` removed:
  `tests/rulings_general/test_rulings_agendas_2.py:676 assert not any(...)` (Naaz-Rokha asked).
- `test_a_lapsed_mandatory_offer_is_one_line` - with the `lapsed` branch disabled in `activity.py`:
  `tests/test_activity.py:89` diff `('ability_us...') != ('offer_laps...')`.
- `describeActivity.offers.test.tsx` - with the case text changed to a placeholder:
  `Unable to find an element with the text: /lapsed/` (2 failed). Restored: 2 passed.
- Restored and re-run green after each revert (backend 251 passed, frontend 2 passed).

### Skipped / not run

- Full backend suite and `tests/engine` (T-0266 is editing `src/engine/legal_tactical.py` in parallel; the
  seed 65 replay of this ticket passes, and the two targeted engine-adjacent suites above are green).
- `tests/engine/fuzz` full 80-game run (sizing ~60 min, out of scope).

### Observed but untouched (parallel sessions in the same working tree)

`docs/rules/R39.md`, `R40`, `R50`, `docs/audit/2026-12-09/FUZZ_PAX.md`, `src/core/command_tokens.py`,
`src/core/expeditions.py`, `src/core/hooks/agendas_pax.py`, `src/core/strategy_phase.py`,
`src/engine/legal.py`, `src/engine/legal_tactical.py`, `frontend/.../TurnControls.tsx`,
`frontend/trailer/**` and their tests were already modified when this block ran.

### Open questions

- `docs/PROGRESS.md` section not written (outside the ticket's file scope) - the orchestrator should add it
  with the commit.
- The lapsed note reuses `ability_notes` (same `seq`, `lapsed=True` flag) instead of a new state field, to
  stay inside the declared scope; if a dedicated list is preferred later, the feed needs no change.

### Attempt 2 — review fixes

1. `docs/rules/R53.md:342` - rewritten: the engine-wide policy (user decision 2026-12-09) is that a mandatory
   offer whose condition is false, whose source left play, or whose form has no legal answer lapses with one
   `offer_lapsed` Activity fact; the one re-check is `triggers._mandatory_lapse_reason`
   (`drop_unanswerable_offers` in `step_settle`, `_drop_stale_offers`, the `accept_offer` guard); TOLL offers
   never lapse. Support cited as `R_abilities.md:16` ("cannot" is absolute) and `:20` (resolve as much as
   possible).
2. `src/core/triggers.py` `_drop_stale_offers` - a TOLL now has its own explicit keep branch before the
   mandatory re-check, exactly like `drop_unanswerable_offers` and the `accept_offer` guard, so "TOLL is never
   dropped" holds on every path. Test: `tests/test_triggers.py::test_clo_nie_gasnie_po_rozstrzygnieciu_zdolnosci`
   (TOLL with a false condition survives the sweep; the other stale offer still lapses).
3. `src/core/hooks/factions/naalu.py` - `iconoclast` places through
   `card_helpers.place_from_reinforcements` (the one card placement path, which already enforces the supply);
   the hand-written `reinforcements_left` guard and the direct `unit_ops.place_units` call are gone. The test
   `test_iconoclast_pusty_stan_nie_bierze_mecha_z_planety` now asserts the helper's refusal
   (`ValueError: Not enough mech in reinforcements`) and that no mech leaves a system. No helper was missing in
   `card_helpers.py` (actual path `src/core/hooks/card_helpers.py`), so it stays read-only.
4. `src/core/triggers.py` - `_mandatory_lapse_reason` now also returns `LAPSE_NO_SOURCE` ("its source has left
   play") when a bound registry shows the hook's source is not owned, so a mandatory offer whose component left
   play lapses through the same predicate instead of making `accept_offer` raise on every answer. Ownership is
   asked only with a bound registry (``owned_sources`` needs it for leaders/breakthroughs). Test:
   `tests/test_triggers.py::test_oferta_obowiazkowa_bez_zrodla_w_grze_gasnie` (no raise, offer gone, one
   `offer_lapsed` fact with that reason).

QA after the fixes (ticket `## QA`):

| Command | Outcome |
|---|---|
| `uv run pytest -q tests/test_triggers.py tests/test_activity.py tests/rulings_general/test_rulings_agendas_2.py tests/factions/test_naalu.py tests/test_ruling_coverage.py tests/factions/test_flow_coverage.py` | 272 passed |
| `uv run pytest -q -n auto tests/factions` | 1916 passed (140 s) |
| `uv run ruff check src tests` | All checks passed |
| `uv run mypy src/core/triggers.py src/core/hooks/agendas_directives.py src/core/hooks/factions/naalu.py src/core/activity.py src/core/ability_notes.py` | Success, 5 files (no errors at `activity.py`, so the T-0274 hunks are clean now) |
| `cd frontend; npx tsc --noEmit -p tsconfig.app.json` | clean |
| `cd frontend; npx eslint describeActivity.tsx describeActivity.offers.test.tsx` | clean |
| `cd frontend; npx vitest --run src/domains/game-shell/components/ActivityPanel` | 85 tests / 27 files passed |
| extra: agenda/rulings suites (`test_agenda_effect(s)`, `test_agenda_phase`, `test_pax_agendas_0..4`, `test_agendas_smoke`, `test_rulings_audit`, `test_offer_inputs_structure`, `tests/rulings_general`, `test_ruling_coverage`) | 1841 passed |
| seed 65 replay (`--replay-file fuzz_reports/official/fuzz_mixed_seed65.json`) | `OK seed=65 mixed players=6 round=8 steps=2122 2624.6s`, 1 game / 2122 steps / 0 failed (same play-through as attempt 1; a first re-run was killed by its 45-min timeout under CPU contention - machine load, not a stall, and the free run passed) |

Anti-vacuity (review fixes, each change disabled then restored):

- TOLL branch removed: `tests/test_triggers.py:457 assert [o.id for o in state.pending_offers] == [toll.id]`
  → `assert [] == ['of-p1']` (the toll was swept).
- Ownership reason removed: `ValueError: The source of this ability is no longer in play.` at
  `src/core/triggers.py:901` (what the fix replaces).
- `place_from_reinforcements` swapped back to `unit_ops.place_units`:
  `tests/factions/test_naalu.py:702 Failed: DID NOT RAISE ValueError` (a fifth mech was placed).
- Restored: 272 passed, tests/factions 1916 passed, ruff/mypy/frontend green.
