---
id: T-0242
title: PAX Metali Void Shielding - purge to cancel a non-fighter ship's destruction
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

In a PAX game, when one of the owner's non-fighter ships would be destroyed by any hit or effect (combat hits,
Direct Hit, SPACE CANNON, action cards, abilities), the owner may purge Metali Void Shielding to cancel that ship's
destruction. The ship stays on the board in its current state (damaged if it had used SUSTAIN DAMAGE).

## Context

- User decision (final): `docs/rules_pax/audit_2026-12-08/DECISIONS.md` "New PAX relic texts"; answer 2026-12-08:
  everywhere, including Direct Hit, non-combat effects and after SUSTAIN DAMAGE on the same ship. Gravity-rift and
  other "removed" paths are not destruction (`docs/rules_tirules/R_destroyed.md:15`).
- Rulings: `docs/rules_tirules/C_relics.md:66-72` (official Shielding rulings: Direct Hit, Reflective Shielding,
  Waylay, Raid Formation, Nekro), `R_sustain_damage.md:15, 20-27`, `R_purge.md`.
- Engine: X-89 framework `src/core/destruction.py` (T-0226/T-0238/T-0239/T-0240) is ground-force-on-planet only
  (`ask` takes a planet, `_plan` reads `planet_units`). Space combat assigns a whole plan in one call
  (`battle.assign_combat_hits` `battle.py:1947-2039` → `plan_losses` → `apply_losses`). Extend the one central point
  to ships in space (a zone variant of the same event `UNITS_WOULD_BE_DESTROYED`, one pause), no second framework.
  Official Shielding hook `src/core/hooks/relics_combat.py:69-82` stays (inherit_official).
- Asset entry `bsp_` variant in `assets/data/relics/black_spectrum.json`, mapping in `assets/config/pax.json`
  (same pattern as T-0241). Point `C_relics/metali-void-shielding/3` (`[U]`) in `docs/rules_pax/C_relics.md`.
- Requires T-0240 and T-0241 `review` or `done`; otherwise stop.

## Steps

1. Ship destruction sites through the central point (combat hits, Direct Hit, SPACE CANNON, action cards/abilities
   that destroy ships - grep `UnitCause.DESTROYED` for ship paths).
2. The Shielding PAX hook: optional offer, purge, the ship survives; one ship per purge.
3. Tests: combat hit, Direct Hit after SUSTAIN DAMAGE, SPACE CANNON, one action card; fighters excluded; decline;
   official card unchanged; API flow; bot answers.

## Done when

- Every listed destruction of a non-fighter ship offers the purge and the ship survives on accept.

## QA

```bash
uv run pytest -q tests/test_relics.py tests/rulings_general/test_rulings_relics.py tests/test_battle.py tests/test_pax_tech_generic_b.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/factions/test_flow_coverage.py tests/test_tickets.py
uv run pytest -q tests/engine/test_legal_windows.py tests/engine/test_fuzz_games.py
uv run ruff check src/core
uv run mypy src/core
```

## Out of scope

- The Silver Flame / Armaments (T-0241), `frontend/**` beyond the generic offer window.

## Result

Status: review. Metali Void Shielding PAX is coded on the ONE destruction point; combat hits, Direct Hit,
SPACE CANNON, Lucky Shot and the ship rows of Assault Cannon / Courageous to the End / Apollo ask it. The
official card is unchanged (the SUSTAIN DAMAGE grant stays through `inherit_official`).

### The one point, extended (no second framework)

`src/core/destruction.py`:

- `destroy(..., ships=True)` says the zone is the SPACE AREA and the units are non-fighter ships. It is the
  same `UNITS_WOULD_BE_DESTROYED` event, the same `PendingDestruction` pause and the same continuation
  registry; the event's context now carries `kind` (`"ground"` / `"ship"`).
- `ask(..., kind=)` sets `survivors = 1` for `kind="ship"` (X-89 keeps half for ground). The PAX hook
  filters on `kind`, so a fighters-only plan never opens the offer.
- `survivors_form` for ships: one option per NON-FIGHTER ship in the plan, exactly 1 survivor; the value is
  the same `"<type>#<index>"` shape, so `prevent`/`_kept`/`_remove` work unchanged.
- `resume` now hands the continuation the owner's picks (`_survivors`) and the units that really left
  (`_removed`, four state groups per type). Every site can record the true losses without re-reading the
  board.
- `destroy(..., destroyed_by=)` keeps `GameState.destroyed_by` set around the removals only (PAX Direct Hit
  outside combat: kill objectives still name the card's player when the removal is deferred).
- `_named_pick` is capped by the requested count (T-0240 review item): an `exact` state with more units
  than `losses` can no longer destroy extra units.

`src/core/hooks/relics_pax_b.py`: `metali_void_shielding_pax`, an optional `REPLACE` hook at
`UNITS_WOULD_BE_DESTROYED`/`WHEN` (variant `black_spectrum`, `inherit_official`). It purges the card
(`relics.purge_relic`, which withdraws the card's remaining offers) and calls `destruction.prevent`; the
form delegates to `destruction.survivors_form`.

`assets/data/relics/black_spectrum.json`: `bsp_metalivoidshielding` (official text + user clause,
`homebrewReplacesID`). `assets/config/pax.json`: `cards.relics` + `inherit_official.relics` (the official
SUSTAIN DAMAGE grant stays). `docs/rules_pax/C_relics.md`: `[U]` point 3 (user 2026-12-08).

### Wired ship-destruction sites

- **Combat hits** (`battle.assign_combat_hits`): SUSTAIN DAMAGE is applied first (`battle.apply_sustain`),
  then the whole destroyed-ship plan is ONE `destruction.destroy(..., ships=True)`. The continuation
  (`combat:assign`) records the real losses, the SUSTAIN DAMAGE records (Direct Hit), the log and the rest
  of the combat step. A second assignment while the pause waits is rejected.
- **Direct Hit** (`hooks/reactions_combat._destroy_direct_hit`): a non-fighter ship goes through the same
  point with its exact state; the continuation finishes the effect's own tail (repaired-after-sustain record,
  SPACE CANNON capacity). Works in combat and outside it (non-combat effect).
- **SPACE CANNON Offense** (`space_cannon.assign_hits`): same split; the continuation (`space_cannon:assign`)
  fires the SUSTAIN DAMAGE records, rebuilds `sustain_trace`, writes the log and advances the shooter.
- **Action cards**: Lucky Shot and Courageous to the End (one plan with the picked exact states).
- **Abilities**: Assault Cannon (ship rows) and Apollo's ship rows (the hero's dice), each using its existing
  continuation when the pause waits.
- Fighters are excluded by the hook condition and the form; a fighters-only plan removes at once.

### Every other `UnitCause.DESTROYED` ship path (the user's "everywhere" sweep)

Each site was re-grepped and decided. Sites that destroy NON-FIGHTER SHIPS go through the point with their
own continuation, exactly like the five above:

| site | decision |
|---|---|
| `wormhole_research.settle` | Ships are planned per type/owner; `_destroy_plan` pauses and its continuation finishes the remaining ships and then the agenda (`agenda_phase.continue_after_wormhole`, extracted from `continue_agenda`). |
| `agendas_directives._artifact_disaster_run` / `_artifact_losses_run` | Space groups join the existing per-owner queue with `ships=True`; the existing `_ARTIFACT*_TAG` continuation re-enters and skips the paused entry. Planet units keep the X-89 path. |
| `agendas_pax_4._worth_six_run` | Same queue treatment (`"ships": true` groups); the real value/loss note reads the board after the answer. |
| `factions/sardakk.py` Exotrireme II | `_exotrireme_run`: the own dreadnought and then up to 2 enemy ships are separate plans with a `phase` continuation (note + `repeat_offer` run after the answer). The original offer `ctx` is carried so the repeat works. |
| `factions/yin.py` Devotion / Impulse Core / PAX Impulse ACTION / Van Hauge | One tag per ability. Devotion and Impulse destroy the sacrifice, then the continuation produces the hit/effect; Van Hauge walks owners in a loop, counts the real removals and notes them. PAX Impulse caps the hits/infantry to the ships that really left. |
| `factions/firmament.py` Vos Hollow | Pauses on the victim's ship; the continuation applies the damaged-copy adjustment and the note only when the unit really left. |
| `factions/firmament_pax.py` Assail | One plan per system; the continuation walks the remaining systems and then removes the effect + writes the note. The no-choice path uses the same plan. |
| `factions/ralnel.py` Last Dispatch | Pauses on the 1 ship; the continuation writes the effect/note only when it really left. |
| `factions/muaat.py` Nova Seed | Space ships per owner pause and continue, then the planet units, tile swap, cost and note. Planet units stay direct (T-0240 excluded Nova Seed from X-89). |
| `hooks/relics_pax_b.py` Lightrail Ordnance purge | One owner at a time through a `RESUMED_KEY` loop; a kept ship does not re-queue the owner. |
| `battle_rerolls.py` Crown of Thalnos reroll penalty | The units without a hit are one plan; the continuation writes `note_destroyed` and refreshes the dice. Note: the PAX Thalnos (Absol) has no reroll clause, so this path is unreachable in a PAX game; it is routed for a legacy/mixed state. |
| `battle._stalemate_forced` | The attacker's ships go through the point; the continuation calls `_finish_round` after the answer. |
| `factions/bastion.py` Apollo | Ship rows routed with the existing `_APOLLO_TAG` continuation (added with the first delivery). |

Exceptions, with the reason:

- `unit_ops.destroy_intruders` (Sundered): a state-based arrival rule executed from the central
  `place_units`/`transfer_units` and re-run by `sweep_intruders` after every step. A pause there would have
  to be honoured by every production/deploy/move path and would re-queue the same arrival loss on each sweep
  (T-0240 review finding 5). This is a genuine destruction and the ONE remaining exception - flagged in
  `## Open questions`.
- Structures only (never a non-fighter ship): L1Z1X Assimilate, Titans Awaken, coexistence, blockaded
  floating structures, Stellar Converter, Quantumcore return, Cripple Defenses, destroy-space-dock,
  Redistribution, Seethe/Devour planet units, Armageddon (infantry + fighters only).
- `UnitCause.REMOVED` paths (capacity, gravity rift, returned, DMZ): not "destroyed"
  (`docs/rules_tirules/R_destroyed.md:15`).

### Extra item from the T-0240 review

`_named_pick` (`destruction.py`) now caps the named states to `min(count, available.total)` before filling
the rest. Test: `tests/test_relics.py::test_destruction_named_pick_is_capped_by_the_requested_count`
(`exact` names 4, `losses` asks 1, 1 must leave).

### Review fixes (2026-12-08)

1. **Test isolation.** The app bound its grid provider globally and `close_client` used to leave the
   app's own grid (a lambda over the app context) bound after shutdown. The app's lifespan now unbinds the
   provider it set (`board_graph.bind_grid_provider(None)`), `close_client` no longer re-binds the closed
   app's grid, a `tests/conftest.py` autouse fixture restores the provider each test started with, and the
   Armaments bot test binds its own `_armaments_grid`. Reviewer order
   `tests/factions/test_flows_pax_tech.py tests/engine/test_legal_windows.py` — **55 passed** (before the
   fix the Armaments test saw the flow's 13-system demo grid and failed at `:1335`).
2. **Direct Hit SUSTAIN record.** `_direct_hit_continuation` forgets the "already sustained" record only
   when `_removed` has the unit; the ground sibling now passes the same continuation and returns
   `deferred`, so the caller does not forget while X-89 waits. Tests:
   `test_shielding_pax_direct_hit_forgets_the_sustain_only_when_removed` (ship, saved/declined) and
   `test_pax_x89_direct_hit_does_not_forget_the_sustain_while_it_waits` (ground, waiting/saved/declined).
3. **Activity fact.** `destruction.prevent` writes `planet=""` for `kind="ship"` (the zone is not a
   planet), so `_destruction_facts` carries `value=None` + the system in `position`; the frontend already
   renders "in <system>". Backend test `test_shielding_ship_rescue_fact_names_the_system` in
   `tests/test_activity.py`; the frontend test now uses the real shape (`value: null`, `detail: null`,
   `units`).
4. **API flow.** `tests/factions/test_flows_pax_tech.py::test_pax_shielding_relic_offer_through_the_api`
   (Lightrail `/relic/use`, then `/offers/accept`), and `C_relics/metali-void-shielding/3` now points at
   it.
5. **Purge order.** The hook calls `destruction.prevent` first and purges only after it succeeds; a
   malformed answer raises and the card stays. Test
   `test_shielding_pax_bad_answer_does_not_purge_the_card`.
6. Sundered (`unit_ops.destroy_intruders`) stays the documented gap (see `## Open questions`).

### Tests

- `tests/test_relics.py`: combat hit accept/decline, fighters excluded, official card unchanged, Direct Hit
  after SUSTAIN DAMAGE (kept damaged), SPACE CANNON, Lucky Shot, Lightrail purge, Exotrireme II, Yin
  Devotion, Van Hauge, Nova Seed, Last Dispatch, Assail, Worth Six, Wormhole Research (`_destroy_plan`), the
  combat API flow, the Lightrail `/relic/use` API flow, the `_named_pick` cap.
- `tests/engine/test_legal_windows.py`: the bot answers the combat offer and the non-combat Lightrail offer.
- `tests/pax_rulings_status.json`: `C_relics/metali-void-shielding/3` → covered-by-flow.
- Guards updated for the new errata: `test_pax_coverage.py` (official relic rows 5 → 4),
  `test_pax_errata_inherit.py` (the inherit list), `test_pax_literal_guard.py` (the relic id reads).
- `tests/rulings_general/test_rulings_agendas_2.py`: the Wormhole removal spy accepts the central
  `picked` kwarg (the point now names the exact units).
- `docs/PAX_COVERAGE.md` and `docs/PAX_LORE_AUDIT.md` / `frontend/src/entities/lore/paxLore.ts`
  regenerated (they also carry parallel tickets' rows, as generated files do).

### Anti-vacuity

| change | test | failing run | green run |
|---|---|---|---|
| `_named_pick` cap | `test_destruction_named_pick_is_capped_by_the_requested_count` | `tests/test_relics.py:1794 assert 1 == 4` | 10 passed |
| Shielding hook condition disabled (`return False`) | all `-k shielding` tests | 6 failed: `StopIteration` in `_shielding_offer` at `tests/test_relics.py:1762`, API at `:1964` | 10 passed |
| combat routing disabled (`if False and ...`) | `test_shielding_pax_combat_hit_cancels_the_chosen_ship` | `tests/test_relics.py:1807 assert None is not None` (`pending_destruction`) | 10 passed |
| Lightrail loop re-processed the paused owner (found by the new test) | `test_shielding_pax_lightrail_keeps_a_ship` | the kept destroyer was removed on the continuation (`space {}`) | with `RESUMED_KEY`: 1 ship kept |
| Direct Hit `_removed` guard removed | `test_shielding_pax_direct_hit_forgets_the_sustain_only_when_removed` | `tests/test_relics.py:1954 assert None == 1` | 3 passed |
| Ground sibling returned `False` (caller forgot while waiting) | `test_pax_x89_direct_hit_does_not_forget_the_sustain_while_it_waits` | `tests/test_relics.py:1995 assert 0 == 1` | 3 passed |
| purge before `prevent` | `test_shielding_pax_bad_answer_does_not_purge_the_card` | `tests/test_relics.py:1907 assert 'metalivoidshielding' in []` | 3 passed |
| Activity `planet` = the zone | `test_shielding_ship_rescue_fact_names_the_system` | `tests/test_activity.py:1459 assert ('space', '101', 1) == (None, '101', 1)` | 1 passed |
| stale app grid after `close_client` | reviewer order `test_flows_pax_tech.py test_legal_windows.py` | Armaments test saw 13 dice, `tests/engine/test_legal_windows.py:1335` | 55 passed |

### QA (run in this session, final)

- `uv run pytest -q tests/test_relics.py tests/rulings_general/test_rulings_relics.py tests/test_battle.py tests/test_pax_tech_generic_b.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/factions/test_flow_coverage.py tests/test_tickets.py` — **372 passed**.
- Reviewer command in the requested order: `uv run pytest -q tests/test_battle.py tests/test_relics.py tests/rulings_general/test_rulings_relics.py tests/test_pax_tech_generic_b.py tests/factions/test_flows_pax_tech.py tests/engine/test_legal_windows.py` — **301 passed**.
- `uv run pytest -q tests/engine/test_legal_windows.py` — **44 passed**.
- `uv run pytest -q tests/engine/test_fuzz_games.py` — **14 passed** (390 s).
- `uv run ruff check src/core` — clean.
- `uv run mypy src/core` — clean.
- Broad run `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` — **9281 passed, 112 skipped**
  (198 s), i.e. the whole non-engine suite after the review fixes.
- Frontend: `npx tsc --noEmit -p tsconfig.app.json` clean, eslint on the changed files clean,
  `npx vitest --run describeActivity.techFacts.test.tsx` — 7 passed.
- Extra targeted: `tests/factions/test_sardakk.py tests/factions/test_yin.py tests/factions/test_firmament.py
  tests/factions/test_bastion.py tests/factions/test_saar.py tests/factions/test_ralnel.py
  tests/factions/test_muaat.py` — 265 passed; `tests/test_relics.py tests/test_pax_agendas_0/1/3/4`,
  `tests/test_flows_agenda.py`, `tests/rulings_general/test_rulings_agendas_2.py` — 257 passed;
  `tests/factions tests/test_relics.py tests/test_activity.py tests/test_battle.py tests/test_battle_sounds.py
  tests/test_pax_tech_generic_b.py tests/test_pax_ruling_coverage.py tests/test_space_cannon.py
  tests/test_reactions_combat.py tests/test_technologies_combat.py tests/test_invasion.py` — 2329 passed.
- Skipped: the full `tests/engine` suite (the ticket names only the two files above; the broad run above is
  the non-engine suite).

### Open questions

- `unit_ops.destroy_intruders` (Sundered) is the one routed-out destruction path: it is a state-based
  arrival rule inside central placement and after-step sweeps, so a pause would need every
  production/deploy/move caller to stop and would re-queue on each sweep (same reason as T-0240 review
  finding 5). Say the word if it should be attempted; it is not a "not destroyed" exclusion.
- The PAX Crown of Thalnos (Absol) has no reroll clause, so the routed `battle_rerolls` penalty is
  unreachable in a PAX game; it is kept for a legacy/mixed state.
- The Activity label for a ship rescue uses the new `kind`-less branch: `destruction_prevented` with an empty
  planet now says "N ship(s) not destroyed in <system>". That one frontend line is outside "generic offer
  windows" but is the mandatory Activity entry for the visible effect.
