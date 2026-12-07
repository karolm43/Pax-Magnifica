---
id: T-0205
title: Prototype War Sun II, X-89 Bacterial Weapon, Dimensional Splicer check
status: done
owner: builder
scope: backend
created: 2026-12-07
---

## Goal

Prototype War Sun II can take a hit without SUSTAIN DAMAGE to make its flagship's system a supernova, and the effect
ends with the action; X-89 lets half of the ground forces (rounded up) survive, chosen by their owner; Dimensional
Splicer's hits stay assigned to named ships.

## Context

- Rulings: `docs/rules_pax/C_units.md#Prototype War Sun II` (card wins over R67 §67.9: "for the duration of that
  action"), `docs/rules_pax/C_technology.md#X-89 Bacterial Weapon` ([C] owner chooses survivors),
  `#Dimensional Splicer` ([A] each hit to a named ship).
- Gaps: `src/core/hooks/factions/muaat.py:377`, `:434-436` (offer only after SUSTAIN DAMAGE), `:457` (`Duration.TURN`);
  `src/core/hooks/technologies_pax.py:1495` (X-89 partial); `src/core/battle.py:375-405` (Splicer - likely fixed by
  T-0129 `per_type`; verify and close the gap if so).
- Lane D.

## Steps

1. PWS2: a hit-assignment choice "assign to the war sun for the supernova" independent of SUSTAIN DAMAGE; the effect
   ends at the end of the action (fix R67 §67.9 text).
2. X-89: a destruction-prevention step where the owner picks the survivors.
3. Splicer: test hits on two ship types stay exact; fix only if it fails.
4. Remove the `declare_partial`s; regenerate `docs/PAX_COVERAGE.md`; tests in `tests/test_pax_unit_upgrades.py`,
   `tests/test_pax_tech_generic_b.py`, `tests/test_pax_tech_faction.py`; flow in `tests/factions/test_flows_muaat.py`.

## Done when

- PWS2 and X-89 `coded`; Splicer verified; tests green.

## QA

```bash
uv run pytest -q tests/test_pax_unit_upgrades.py tests/test_pax_tech_generic_b.py tests/test_pax_tech_faction.py tests/factions/test_flows_muaat.py tests/test_battle.py tests/test_tickets.py
uv run ruff check src/core/hooks/factions/muaat.py src/core/hooks/technologies_pax.py src/core/battle.py
uv run mypy src/core/hooks/factions/muaat.py src/core/hooks/technologies_pax.py src/core/battle.py
```

## Out of scope

- Graviton Laser System and Integrated Economy (T-0206), `frontend/**`.

## Result

Status: implemented and reviewed (round 1 fixes applied), targeted QA green.

### Changed files

- `src/core/hooks/factions/muaat.py` - added a `UNIT_DESTROYED/AFTER` trigger for a Prototype War Sun II
  destroyed by an assigned hit that had no SUSTAIN DAMAGE to cancel it (`ctx["assigned"]`, space zone); both
  triggers share `prototype_war_sun_supernova`. The effect scope is `Duration.TACTICAL_ACTION` inside a
  tactical action and `Duration.COMBAT` otherwise, never `Duration.TURN`. Removed
  `declare_partial("technologies:pws2")`.
- `src/core/hooks/technologies_pax.py` - `x89_pax_prevent`: an optional PAX `COMBAT_STEP`/`assign_hits` offer at
  the start of a ground combat's Assign Hits step. `battle._offer_ground_force_prevention` passes `hits` and
  `destroyed` (the losses after every SUSTAIN DAMAGE the owner could use); the hook warns only when `destroyed >
  0`, cancels `ceil(destroyed / 2)` hits, and clamps `card_hits` to the new `pending_hits` exactly as
  `battle.py`'s cancellation path does. The card stays `partial` with an exact `declare_partial` note (bombardment,
  Space Cannon, AFB, the other Assign Hits windows and action-card destruction do not offer it). The step constant
  is read as `battle.ASSIGN_HITS_STEP` (local import; no duplicated literal).
- `src/core/battle.py` - `ASSIGN_HITS_STEP`; `_open_assign` offers the "would be destroyed" window before
  assigning (`_offer_ground_force_prevention`, ground combat only), parks the combat in `TRIGGERS` while offers
  are open and resumes through `_RESUME_ASSIGN_X89` without asking twice after a decline. No behaviour change when
  no hook offers.
- `tests/test_pax_unit_upgrades.py` - pws2 case no longer `partial`; four new tests: hit without SUSTAIN DAMAGE
  still offers (real `_open_assign` + `assign_combat_hits` path), a war sun destroyed by another effect does not
  offer, the component-action effect expires at the combat end, and the tactical-action branch uses
  `Duration.TACTICAL_ACTION` and expires at Tactical Action End.
- `tests/test_pax_tech_generic_b.py` - x89 case `partial` again (kit status assertion); tests: half (rounded up)
  of the real losses is cancelled (3 hits, 1 assigned, 2 infantry survive) and the card is exhausted; the
  official X-89 has no prevention offer; 1 mech + 1 hit opens no offer (SUSTAIN DAMAGE cancels it); the mixed
  1 mech + 2 infantry + 3 hits case counts the real 2 losses (1 survives); pending card hits are clamped.
- `tests/test_pax_tech_faction.py` - two Splicer hits on a cruiser and a destroyer stay `per_type` exact
  (`plain_count == 0`); verified, no production change needed (T-0129 already fixed the merge).
- `tests/factions/test_flows_muaat.py` - API flow: a damaged war sun is destroyed by the assigned hit, the offer
  still appears, and the supernova effect is created.
- `tests/factions/test_flows_pax_tech.py` (new) - API flow for X-89: ground combat, the prevention offer on the
  real `/offers` route, accept, pending hits reduced and the card exhausted.
- `tests/test_pax_literal_guard.py` - the new functions' reads classified, module counts updated.
- `docs/rules_pax/C_units.md`, `docs/rules_pax/C_technology.md` - the PWS2 points now say any assigned hit (with
  or without SUSTAIN DAMAGE) opens the offer and an effect destruction does not; the "component action ends with
  its combat" sentence is marked `⚠️ ASSUMPTION`; the X-89 point and a "## Implementation gaps" bullet state the
  ground-combat-only limitation.
- `docs/rules/R67.md` §67.9, `docs/rules/R55.md` 55.6 - same, with the PWS2 assumption marked.
- `docs/PAX_COVERAGE.md` - regenerated, then only this ticket's row/counts kept (X-89 stays `partial`, PWS2
  `coded`): 13 partial / 218 coded. The other lane's `bsp_solagent` reclassification and `bsp_confusing_legal`
  status change were reverted out of this diff.

### QA

- Ticket command: `uv run pytest -q tests/test_pax_unit_upgrades.py tests/test_pax_tech_generic_b.py tests/test_pax_tech_faction.py tests/factions/test_flows_muaat.py tests/test_battle.py tests/test_tickets.py` - 134 passed.
- With `tests/factions/test_flows_pax_tech.py`, `tests/test_activity.py`, `tests/test_pax_literal_guard.py`,
  `tests/factions/test_flow_coverage.py` - 244 passed.
- `uv run ruff check` on the three source files and the six test files - all checks passed.
- `uv run mypy` on the three source files and the five typed test files - success, no issues.
- Full backend suite (no engine), previous round: 8901 passed, 112 skipped, 2 failed; both failures pass in
  isolation (the tree was being edited by other lanes: firmament/promissory files).
- Extra, previous round: combat/invasion modules 131 passed; ghost/nekro/letnev/muaat factions 204 passed.

Skipped: the engine suite (AGENTS.md guidance; untouched); `frontend/**` out of scope.

### Anti-vacuity

- `test_pax_war_sun_hit_without_sustain_still_offers_the_supernova`: `_pws_supernova_destroyed` forced to
  `return False` -> `tests/test_pax_unit_upgrades.py:634` `AssertionError: [] assert None is not None`.
  Restored -> passed.
- `test_pax_war_sun_supernova_ends_with_the_component_action_combat`: scope reverted to `Duration.TURN` ->
  `tests/test_pax_unit_upgrades.py` `AssertionError: assert 'turn' == 'combat'`. Restored -> passed.
- `test_pax_war_sun_supernova_ends_with_the_tactical_action`: scope forced to `Duration.TURN` ->
  `tests/test_pax_unit_upgrades.py:681` `AssertionError: assert 'turn' == 'tactical_action'`. Restored -> passed.
- `test_pax_x89_half_of_the_destroyed_ground_forces_survive`: `_x89_prevention_ready` forced to
  `return False` -> `tests/test_pax_tech_generic_b.py:901` `StopIteration` (no offer). Restored -> passed.
- `test_pax_x89_does_not_offer_when_sustain_can_cancel_every_hit`: `destroyed` computed as `hits` (sustain
  capacity ignored) -> `tests/test_pax_tech_generic_b.py:932` `AssertionError: assert not [PendingOffer(... 'X-89
  Bacterial Weapon: half ...')]`. Restored -> passed.
- `test_pax_x89_mixed_ground_forces_count_the_real_losses`: same revert -> `ValueError: Cover exactly 1 hit(s).`
  (`src/core/battle.py:1773`). Restored -> passed.
- `test_pax_x89_keeps_card_hits_within_the_pending_hits`: `card_hits` clamp removed ->
  `tests/test_pax_tech_generic_b.py:970` `assert 2 <= 1`. Restored -> passed.
- `test_pax_x89_prevention_offer_through_the_api`: `_x89_prevention_ready` forced to `return False` ->
  `tests/factions/test_flows_pax_tech.py:64` `assert False` (`has_offer('half of the destroyed', 'p2')`).
  Restored -> passed.
- `test_pax_dimensional_splicer_keeps_each_hit_on_its_named_ship`: per-type merge disabled in
  `battle._add_hit_target` -> `tests/test_pax_tech_faction.py:709` `AssertionError: assert None ==
  {'cruiser': 1, 'destroyer': 1}`. Restored -> passed. (Splicer code unchanged: T-0129's `per_type` machinery
  already keeps the two hits apart; the test pins it.)

### Open questions

- ⚠️ ASSUMPTION (needs a user ruling): "a combat that a component action started ends that action" is not in the
  card or in `docs/rules_tirules`; it is the reason the component-action PWS2 effect uses `Duration.COMBAT`.
  If a component action's combat is not the end of the action, the effect needs a longer scope.
- X-89 clause 2 is `partial`: offered only in a ground combat's Assign Hits step. Bombardment, Space Cannon, AFB,
  the other Assign Hits windows and action-card destruction have no resumable "would be destroyed" step; adding
  one needs a central point in `unit_ops` and a ticket for the bombardment path (`invasion_bombard.py`, another
  lane).

