---
id: T-0239
title: PAX X-89 Bacterial Weapon on destruction by agendas
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

In a PAX game, when an agenda outcome would destroy the X-89 owner's ground forces on a planet, the owner may
exhaust X-89 and pick which half (rounded up) survive; the rest of the agenda (control change, trade goods,
redistribution) then follows from the real board. Declining destroys all of them.

## Context

- Part **c** of the split in `docs/tickets/T-0226-pax-x89-every-destruction.md` (`## Result`, "Why this is more than
  one ticket": Disarmament must settle control after the reduced removal). User decision 2026-12-08.
- Requires T-0226 and T-0238 `review` or `done`; otherwise stop.
- Sites: `src/core/agendas_common.py:273` (`destroy_units`) and its callers, `src/core/agendas_directives.py:517,626,726`,
  `src/core/agendas_pax.py:235-266, 487`. Re-grep `UnitCause.DESTROYED`; only sites that can hit ground forces on a planet.
- The PAX agenda audit ticket T-0237 may have changed `agendas_pax.py` (Colonial Redistribution) - build on it.

## Steps

1. Split each site at the destruction into head + continuation (`resume["tag"]`), through `destruction.destroy`.
2. Tests: Disarmament with X-89 accepted keeps control where ground forces survive and pays TG only for what was
   destroyed (per card text); declined path unchanged; one more agenda site; bot answers; API flow.
3. Docs: X-89 lines in `docs/rules_pax/C_technology.md`, `docs/rules/R55.md` / `R57.md`.

## Done when

- Every agenda destruction of ground forces offers X-89 and the agenda tail reads the post-choice board.

## QA

```bash
uv run pytest -q tests/test_pax_tech_generic_b.py tests/factions/test_flows_pax_tech.py tests/test_pax_agendas_0.py tests/test_pax_agendas_4.py tests/test_agenda_phase.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/test_tickets.py
uv run pytest -q tests/engine/test_legal_windows.py
uv run ruff check src/core
uv run mypy src/core
```

If a named test file does not exist, use the one covering that module and say so in `## Result`.

## Out of scope

- Action cards / relics (T-0238), faction abilities (T-0240), `frontend/**`.

## Result

Part **c** of T-0226: every agenda effect that destroys ground forces on a planet now asks the one
destruction point (`core/destruction`, `UNITS_WOULD_BE_DESTROYED`/`WHEN`) before the units leave,
and the agenda's tail reads the post-choice board (control, trade goods per really-destroyed unit,
the units the controller moves). Declining destroys everything, exactly as before.

### How

- Each site is split into a head and a continuation (`resume["tag"]`, registered with
  `destruction.register_continuation`) that re-enters the same head after the owner's answer, so
  a pause never loses the rest of the effect.
- `agendas_common.destroy_ground` is the shared call into `destruction.destroy`. The framework
  grew two knobs (follow-up below): `settle=False` for the sites that settle control once, after
  their whole effect (`C_agendas/compensated-disarmament/3`: no coexisting player's structure is
  exposed mid-way, on the no-card path and on the pause's resume path alike), and `queue=True` for
  a second X-89 owner in the same effect.
- `agendas_common.controller_last` destroys the planet's controller last, so per-removal settling
  cannot hand the planet away while the effect runs; `destroyed_group`/`paused_group` measure the
  real losses as "before minus the board" (the pause keeps the owner's picks), and the tails pay
  trade goods / move only those units.
- Sites wired: both Compensated Disarmaments, both Swords to Plowshares (the official one is now
  `once=True` and loops all players in speaker order, so it has one pause slot), both Colonial
  Redistributions, the Ixthian Artifact disaster and its neighbour losses, and the Absol
  Anti-Intellectual Revolution (`agendas_pax_4._worth_six_run`). The PAX Colonial Redistribution
  moves only the destroyed units (`planned - board`), so a unit X-89 saved is not moved.

### Framework follow-up (user decision 2026-12-08, scope expanded)

`src/core/destruction.py` was freed for this ticket, closing the two framework gaps the first
round left open:

- `destruction.destroy(..., settle=False)` (and `_remove(settle=)`) - the caller settles planet
  control itself, once, after its whole effect. The pause stores the flag in the record's resume
  (`_settle`) so `destruction.resume` removes the same way after a decline/lapse. The two
  Compensated Disarmaments and the PAX Colonial Redistribution pass it; the path with no card and
  the path after a declined X-89 answer are now identical, and a coexisting player's PDS is never
  exposed between two removals of one effect (`R_pds/4`, `C_agendas/compensated-disarmament/3`).
- `destruction.destroy(..., queue=True)` - a pause already waits for another owner of the same
  effect: the destruction is queued behind that record (`resume["_chain"]`) and asked after it is
  answered, one owner after another. `destruction.resume` drains the chain after the current
  record's continuation; an item that opens its own pause keeps the rest of the queue behind it,
  and an item whose removal runs at once still runs its continuation. Without `queue=True` a
  second, unrelated pause still raises `ValueError`. The per-player decide sites (Ixthian
  Artifact neighbour losses, Absol Anti-Intellectual Revolution) pass `queue=True`; the
  `once=True` sites keep the plain call because their continuation already asks the next owner.

Tests added for both: `tests/test_pax_tech_generic_b.py::test_pax_x89_two_owners_are_asked_one_after_another`
(p1 and p2 both own X-89 on one planet: p1's offer, then p2's after p1 answers, both answers
applied), `test_pax_x89_unrelated_second_pause_still_raises` (the `ValueError` stays for a
concurrent unrelated pause), and
`tests/test_pax_agendas_0.py::test_pax_x89_declined_disarmament_keeps_a_coexisting_structure`
(decline at a settle-once site keeps the coexisting PDS).

### Review round 2 (2026-12-08): every wired site tested, real value, Hel-Titans, queue finding

1. **X-89 tests for every wired site** (all through the site's own entry, agenda path where the
   card lives there):
   - `tests/test_pax_agendas_1.py::test_pax_x89_ixthian_artifact_disaster_saves_half` - the Absol
     1-6 disaster (roll 6, seed 2026) on the demo map: the ships of the Mecatol system leave at
     once, p2's 4 infantry pause, ceil(4/2) survive through the offer, and the neighbour losses are
     only scheduled after the answer.
   - `test_pax_x89_ixthian_artifact_neighbour_losses_ask_two_owners` - the real agenda path with
     p1 (4 units in "101") and p2 (4 units in "102") both owning X-89: each answers their loss
     decision, each is asked their X-89 card, both answers are applied (3 units left for each).
   - `tests/test_pax_agendas_0.py::test_pax_x89_official_colonial_redistribution_saves_the_chosen_half`
     and `test_pax_x89_pax_colonial_redistribution_asks_for_a_hel_titan` - the two Colonial
     Redistributions; the official tail schedules its controller choice, the Absol one moves only
     the destroyed unit. The official handler is called directly (a PAX game replaces that card,
     so X-89 can never coexist with it through the API); the PAX one runs through its own hook.
   - `tests/test_pax_agendas_4.py::test_pax_x89_anti_intellectual_revolution_does_not_repick` -
     the Absol Anti-Intellectual Revolution.
2. **Absol Anti-Intellectual Revolution (orchestrator ruling, `[C]`)** - X-89 replaces the
   destruction; the player never re-picks to reach the 6-resource value. Recorded in
   `docs/rules_pax/C_agendas.md` (new `[C]` point, `user 2026-12-08`) and `docs/rules/R51.md`
   (card entry). `_worth_six_run` now measures the destroyed units on the board (`before` minus
   `after` per group) and the Activity note says `destroys N unit(s) worth V resources` with the
   `lost` base types, instead of the unconditional "at least 6".
3. **Hel-Titans at every wired site** - `agendas_common.ground_types` (infantry, mechs, plus
   `ship_roles.structure_ground_forces`) is the one predicate; the artifact disaster, the neighbour
   losses, both Colonial Redistributions and the Absol revolution use it instead of the bare
   `GROUND_FORCES` tuple (the two Compensated Disarmaments already went through `ground_counts`).
   `test_pax_x89_pax_colonial_redistribution_asks_for_a_hel_titan` is the non-disarmament test: the
   PDS of a Titans player appears in the offer, survives when kept, and is not moved.
4. **Queue finding (4-6)** - the loop sites (Ixthian disaster, both Colonial Redistributions, both
   Swords to Plowshares) chain through their own continuation: the first owner pauses, the
   continuation asks the next one after the answer; they never call `destroy(queue=True)`.
   The per-player decision sites DO need the queue in a real path: the two loss decisions are
   published in one window, so the second owner's decision is answerable while the first owner's
   X-89 offer waits; with `queue=False` the two-owner test above fails with
   `ValueError: Another destruction is already waiting for its owner's answer.` (measured by
   temporarily switching the site to `queue=False`). So `_queue_behind` is exercised by the real
   Ixthian neighbour-loss path - harden it, do not drop it (T-0240's Q).

### Changed files

- `src/core/destruction.py` (the `settle` and `queue` knobs, the `_chain` drain, `_remove(settle=)`; a
  framework follow-up, see above).
- `src/core/hooks/agendas_common.py` (helpers: `ground_counts`, `controller_last`,
  `destroy_ground`, `destroyed_group`, `add_counts`, `int_map`, `paused_group`).
- `src/core/hooks/agendas_directives.py` (artifact disaster + neighbour losses, Compensated
  Disarmament, Swords to Plowshares, Colonial Redistribution).
- `src/core/hooks/agendas_pax.py` (PAX Compensated Disarmament, Swords to Plowshares, Colonial
  Redistribution).
- `src/core/hooks/agendas_pax_4.py` (Absol Anti-Intellectual Revolution losses).
- `src/core/hooks/technologies_pax.py` - only the `declare_partial` text (agendas now routed;
  faction abilities remain, T-0240).
- Tests: `tests/test_pax_agendas_0.py` (X-89 on the PAX disarmament accepted/declined, the
  coexisting-structure settle case, both Colonial Redistributions incl. the Hel-Titan, and the PAX
  plowshares), `tests/test_pax_agendas_1.py` (the Ixthian disaster and its neighbour losses with
  two owners through the real agenda path), `tests/test_pax_agendas_4.py` (the Absol
  Anti-Intellectual Revolution: no re-pick, real value in the note),
  `tests/test_pax_tech_generic_b.py` (two owners queued one after another, unchanged
  `ValueError` for a concurrent pause), `tests/engine/test_legal_windows.py` (the bot answers the
  agenda offer), `tests/factions/test_flows_pax_tech.py` (the whole agenda -> offer -> accept
  path over the real API routes), `tests/test_pax_literal_guard.py` (the moved replaced-id reads,
  a guard).
- Docs: `docs/rules_pax/C_technology.md` (clause-2 point and the implementation gap),
  `docs/rules/R55.md` 55.10, `docs/rules/R57.md`; `docs/rules_pax/C_agendas.md` (the new `[C]`
  Anti-Intellectual Revolution point) and `docs/rules/R51.md` (the card entry).

### QA (run in this session)

```bash
uv run pytest -q tests/test_pax_tech_generic_b.py tests/factions/test_flows_pax_tech.py \
  tests/test_pax_agendas_0.py tests/test_pax_agendas_4.py tests/test_agenda_phase.py \
  tests/test_activity.py tests/test_pax_ruling_coverage.py tests/test_tickets.py
# 310 passed
uv run pytest -q tests/engine/test_legal_windows.py
# 42 passed
uv run ruff check src/core
# All checks passed! (an earlier run hit E501 in the parallel builder's src/core/activity.py;
# the final run is clean)
uv run mypy src/core
# Success: no issues found in 280 source files
```

Extra guards (not in `## QA`): `tests/test_pax_literal_guard.py
tests/factions/test_flow_coverage.py tests/test_timing_emissions.py
tests/test_game_events.py tests/test_agenda_tally.py tests/test_reactions_agenda.py
tests/test_pax_gate_notes_relics_agendas.py tests/test_agendas_smoke.py
tests/rulings_general/test_rulings_agendas.py tests/test_flows_agenda.py
tests/test_battle.py tests/test_invasion.py tests/test_unit_ops.py
tests/test_pax_agendas_1.py tests/test_pax_agendas_2.py tests/test_pax_agendas_3.py` ->
**445 passed** (Agendas smoke OK=75 / OK_PASSIVE=63); `tests/engine/test_fuzz_games.py` ->
**14 passed** (308 s).

Full backend (not in `## QA`): `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` ->
**9231 passed, 112 skipped, 2 failed**. The only failures are the generated frontend card-text
sync checks (`tests/test_card_text_sync.py`, `tests/test_card_texts_sync.py`,
`relics.ts: sigma_forgotten.text`) from the parallel builder's in-progress PAX relic/asset work;
they fail identically on a rerun and my diff touches no asset, frontend or generated file.
Transient failures seen while they were writing (T-0240's new firmament/deorbit tests, the
production discount view, a new ticket's frontmatter, E501 in `src/core/activity.py`) all passed
on rerun or were fixed before this final run. The earlier `test_flows_yin` failure is gone.

### Anti-vacuity

The production change was disabled in turn, the new tests failed, then the change was restored.

| disabled | test | failing assertion | after restore |
|---|---|---|---|
| the pause at the agenda sites (`destroy_ground` bypasses `destruction.destroy` and removes directly) | `test_pax_x89_compensated_disarmament_saves_the_owners_chosen_half` | `tests/test_pax_agendas_0.py:1680` `assert state.pending_destruction is not None` -> `assert None is not None` | passed |
| the same | `test_pax_x89_compensated_disarmament_declined_destroys_every_ground_force` | `:1649` `next(o for o in state.pending_offers ...)` -> `StopIteration` | passed |
| the same | `test_pax_x89_swords_to_plowshares_saves_half_of_the_killed_infantry` | `:1726` `assert state.pending_destruction is not None` -> `assert None is not None` | passed |
| the same | `test_pax_x89_declined_disarmament_keeps_a_coexisting_structure` | `:1649` `next(o for o in state.pending_offers ...)` -> `StopIteration` | passed |
| the same | `test_pax_x89_official_colonial_redistribution_saves_the_chosen_half` | `tests/test_pax_agendas_0.py:1651` `_x89_offer` -> `StopIteration` | passed |
| the same | `test_pax_x89_pax_colonial_redistribution_asks_for_a_hel_titan` | `tests/test_pax_agendas_0.py:1651` `_x89_offer` -> `StopIteration` | passed |
| the same | `test_pax_x89_ixthian_artifact_disaster_saves_half` | `tests/test_pax_agendas_1.py:1890` `assert state.pending_destruction is not None` -> `assert None is not None` | passed |
| the same | `test_pax_x89_ixthian_artifact_neighbour_losses_ask_two_owners` | `tests/test_pax_agendas_1.py:1953` `assert after.systems["101"]...` -> `AssertionError` (p1's losses went through with no card) | passed |
| the same | `test_pax_x89_anti_intellectual_revolution_does_not_repick` | `tests/test_pax_agendas_4.py:530` `assert state.pending_destruction is not None` -> `assert None is not None` | passed |
| the same, bot | `test_pax_x89_agenda_offer_has_a_bot_answer` | `tests/engine/test_legal_windows.py:1346` `assert any("X-89" in offer.label ...)` -> `assert False` | passed |
| the same, API | `test_pax_x89_compensated_disarmament_offer_through_the_api` | `tests/factions/test_flows_pax_tech.py:350` `assert flow.has_offer("half of the destroyed", flow.other)` -> `assert False` | passed |
| the queue (`queue=True` raises instead of queueing) | `test_pax_x89_two_owners_are_asked_one_after_another` | `src/core/destruction.py:198` `ValueError: Another, unrelated destruction is already waiting...` on the second `destroy` | passed |
| the queue at the neighbour-loss site (`queue=False` there) | `test_pax_x89_ixthian_artifact_neighbour_losses_ask_two_owners` | `ValueError: Another destruction is already waiting for its owner's answer.` while answering the second owner's loss decision | passed |
| Hel-Titans (`ground_types` back to infantry/mech in the PAX redistribution) | `test_pax_x89_pax_colonial_redistribution_asks_for_a_hel_titan` | `tests/test_pax_agendas_0.py:1809` `assert (form["min"], form["max"]) == (2, 2)` -> `assert (1, 1) == (2, 2)` | passed |
| the real-value note (old "at least 6" text) | `test_pax_x89_anti_intellectual_revolution_does_not_repick` | `tests/test_pax_agendas_4.py:540` `assert note["detail"] == "destroys 1 unit(s) worth 2 resources"` -> the old text | passed |
| the pause's `settle=False` (`_record_resume` stops storing `_settle`) | `test_pax_x89_declined_disarmament_keeps_a_coexisting_structure` | `tests/test_pax_agendas_0.py:1761` `assert units.get("p2", {}).get("pds") == 1` -> `assert None == 1` (the PDS was exposed mid-effect) | passed |
| `settle=False` on the official Compensated Disarmament (behaviour preservation) | `tests/rulings_general/test_rulings_agendas.py::test_disarmament_coexisting_units_pay_the_planets_controller` | `:547` `assert ... == {"pds": 1}` -> `KeyError: 'p3'` (the coexisting PDS is destroyed mid-effect) | passed |

Restored run: the X-89 tests of `tests/test_pax_agendas_0.py`, `tests/test_pax_agendas_1.py`,
`tests/test_pax_agendas_4.py` and `tests/test_pax_tech_generic_b.py` -> **32 passed**;
the bot/API tests -> **2 passed**; the ruling test -> **1 passed**.

### Skipped checks

- `frontend/**` untouched (out of scope): no `tsc`/`eslint`/`vitest`.
- `docs/PAX_COVERAGE.md` not regenerated: T-0240 keeps `bsp_x89c4` `partial` until the faction
  abilities land.
- `uv run python -m tests.rulings <faction>` not needed (no faction ruling changed);
  `docs/OKNA_CZASOWE.md` not regenerated (no new event/timing point).
- `docs/PROGRESS.md` section left to the orchestrator (commit discipline).

### Open questions / findings

1. ~~`destruction.destroy` has no `settle` flag~~ - **resolved in the follow-up above**
   (`settle=False`, stored in the pause's `resume["_settle"]`; declined and no-card paths now
   remove identically). `tests/test_pax_x89_declined_disarmament_keeps_a_coexisting_structure`
   and the `C_agendas/compensated-disarmament/3` ruling test pin it.
2. Hel-Titans (structures that are also ground forces) are part of the X-89 plan at every wired
   site now (`agendas_common.ground_types`, tested on the PAX Colonial Redistribution). A stack of
   only structure-ground-forces does not open the offer (the card's hook requires infantry/mech on
   the planet) - correct per the user (2026-12-08).
3. ~~One pause record~~ - **resolved in the follow-up above**: `destroy(queue=True)` chains the
   next owner behind the waiting pause (`resume["_chain"]`), and `destruction.resume` drains the
   chain one owner at a time; a truly concurrent unrelated pause still raises `ValueError`.
   The real Ixthian neighbour-loss path exercises the queue (the two loss decisions share one
   window, so the second owner answers while the first card waits); the loop sites chain through
   their continuation instead. Hardening the queue (T-0240's Q) is safe for the agenda sites.
   `tests/test_pax_x89_two_owners_are_asked_one_after_another` covers two owners in one effect and
   `test_pax_x89_unrelated_second_pause_still_raises` the error.
4. The queue is stored in the pause's `resume` rather than as a new `PendingDestruction` field, so
   `game_state.py` (not freed for this ticket) stayed untouched. If a future site needs queued
   destructions to survive a *save mid-queue*, the JSON round-trip already carries the dict; a
   dedicated model field would only make it explicit.

