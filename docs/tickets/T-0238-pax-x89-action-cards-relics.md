---
id: T-0238
title: PAX X-89 Bacterial Weapon on destruction by action cards and relics
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

In a PAX game, when an action card or a relic would destroy the X-89 owner's ground forces on a planet (Plague,
Unstable Planet, the destroy-planet relic, Quantumcore), the owner may exhaust X-89 and pick which half of those
ground forces (rounded up) survive. Declining destroys all of them.

## Context

- Part **b** of the split in `docs/tickets/T-0226-pax-x89-every-destruction.md` (`## Result`, table "Sites" and
  "Split proposal"); user decision 2026-12-08: every destruction, the owner picks the survivors through the offer form.
- Requires T-0226 (framework `core/destruction.py`, `destruction.destroy`, `PendingDestruction`, resume dispatch)
  to be `review` or `done`. If it is not: stop.
- Sites: Plague `src/core/action_cards_units.py:105-125`, Unstable Planet `src/core/action_cards_economy.py:270`
  (and `:538` if it destroys ground forces), `src/core/reactions_combat.py:1273,1331` (check whether they hit ground
  forces on a planet), destroy-planet relic `src/core/relics_actions.py:508`, Quantumcore `src/core/relics_pax_b.py:1134`.
  Line numbers are from 2026-12-08 - re-grep `UnitCause.DESTROYED`.
- Card: `assets/data/technologies/black_spectrum.json:32` (clause 2). `UnitCause.REMOVED` paths stay out.

## Steps

1. Route each site through `destruction.destroy`; deferral where nothing after reads the board, otherwise a
   continuation keyed by `resume["tag"]` (no card code in `destruction.py`).
2. Tests per site: offer appears, accept saves ceil(n/2) chosen by the owner, decline destroys all; one API flow in
   `tests/factions/test_flows_pax_tech.py`; the bot answers (`tests/engine/test_legal_windows.py`).
3. Docs: `docs/rules_pax/C_technology.md` X-89 point/gap lines and `docs/rules/R55.md` / `R57.md` mention these sites.

## Done when

- Plague and Unstable Planet offer X-89 and save the chosen half (the owner picks it through the offer's form).
- The destroy-planet relic (Stellar Converter) does NOT offer X-89: the same effect removes the planet, so no survivor could stay (user decision 2026-12-08, T-0238 review).
- Quantumcore is not a site: it destroys structures (`pds`/`spacedock`), never ground forces.
- A paused destruction whose offer disappears without an answer is released; a second `destroy` while a pause waits raises instead of overwriting the record.

## QA

```bash
uv run pytest -q tests/test_pax_tech_generic_b.py tests/factions/test_flows_pax_tech.py tests/test_action_cards.py tests/test_relics.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/test_tickets.py
uv run pytest -q tests/engine/test_legal_windows.py
uv run ruff check src/core
uv run mypy src/core
```

If a named test file does not exist, use the one covering that module and say so in `## Result`.

## Out of scope

- Agendas (T-0239), faction abilities and `PAX_COVERAGE` (T-0240), `frontend/**`.

## Result

Part **b** of T-0226: the action cards that destroy ground forces now ask
`destruction.destroy`, the destroy-planet relic deliberately does not (the same effect removes the
planet), and a pause whose offer disappears without an answer is released once in
`core/destruction.settle` (wired from `core/step_settle`). Updated after the reviewer round
(2026-12-08): Stellar Converter no longer offers X-89, a second `destroy` cannot overwrite a pause,
Plague's dice summary reflects the answer, and `_remove` keeps the planned count when states moved.

### Changed files

- `src/core/hooks/action_cards_units.py` — Plague: one `destruction.destroy` for the whole roll,
  with a `plague_summary` continuation that rewrites the table-roll summary after the X-89 answer
  (`"{really destroyed} of N infantry destroyed."`; the roll itself is recorded before the offer).
- `src/core/hooks/action_cards_economy.py` — Unstable Planet: the same for the chosen 0-3 infantry
  (the planet is exhausted before the point, as before).
- `src/core/hooks/relics_actions.py` — `destroy_planet` routes each owner's ground forces through
  `destruction.destroy(..., planet_removed=True)` (structures stay direct `remove_units`), so the
  point is never asked: no survivor could stay on a planet that leaves the game. Every unit goes
  through `remove_units` before `clear_planet` cleans the empty entries. The pause/continuation
  machinery of the first attempt is gone; `stellar_converter` purges the relic unconditionally.
- `src/core/hooks/relics_pax_b.py` — the PAX Stellar Converter caller is back to the plain
  `destroy_planet` + purge (no pause).
- `src/core/destruction.py` —
  - `destroy(..., planet_removed=True)` — site metadata: skip the point, remove at once.
  - `destroy` raises `ValueError` when `state.pending_destruction` is already set (one pause
    record; never overwrite).
  - `_remove` now removes the planned count even if the state groups moved while the offer waited:
    the planned removal's exact groups first, then the same number from the closest remaining
    states.
  - new `settle(state, registry)`: applies a pause whose offer is gone without an answer
    (eliminated owner / phase skip), using `state_grid.grid_from_state` for the continuation.
- `src/core/step_settle.py` — calls `destruction.settle` after `elimination.settle`, then re-runs
  limits / leader unlocks / the reaction-pause sync.
- `src/core/hooks/technologies_pax.py` — the `declare_partial` text names action cards as routed;
  relics no longer need a mention (Stellar Converter never asks); agendas/faction abilities remain
  (T-0240 removes it).
- Tests: `tests/test_pax_tech_generic_b.py` (Plague and Unstable Planet accept/decline and the
  summary, Stellar Converter no-offer, owner-eliminated release, second-destroy guard,
  closest-state removal, `COMPONENT_ACTION/AFTER` tail timing), `tests/factions/test_flows_pax_tech.py`
  (Plague through the real API routes), `tests/engine/test_legal_windows.py` (the bot fills the
  survivors form).
- Docs: `docs/rules_pax/C_technology.md` (the `[U]` point, the tail timing, the Stellar Converter
  `planet_removed` decision), `docs/rules/R55.md`, `docs/rules/R57.md`.

### What the sites do

- Plague and Unstable Planet pause with `GameState.pending_destruction`; the offer carries the
  `multi` survivors form, the owner picks exactly `ceil(n / 2)` and those stay, declining destroys
  every planned unit. The action card's own tail (`COMPONENT_ACTION/AFTER`) fires while the offer
  waits, so a trigger there still sees the ground forces on the board - the intended "would be
  destroyed" timing.
- Stellar Converter does NOT pause: `planet_removed=True` keeps the point silent and everything is
  destroyed. There is no `destruction_prevented` fact and the relic purges normally.
- `destruction.settle` is the one release: after elimination dropped an owner's offers, the pending
  plan is applied and the continuation runs. While the point's own offer still waits, nothing
  happens. A second `destroy` while a pause waits raises instead of overwriting the record.

### QA (run in this session)

- `uv run pytest -q tests/test_pax_tech_generic_b.py tests/factions/test_flows_pax_tech.py tests/test_action_cards.py tests/test_relics.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/test_tickets.py` — **283 passed, 4 skipped**.
- `uv run pytest -q tests/engine/test_legal_windows.py` — **41 passed**.
- `uv run ruff check src/core` — no issues; `uv run mypy src/core` — no issues.
- Extra: `tests/test_pax_literal_guard.py` currently fails on `agendas_*` literals from T-0239's
  in-progress work (7 unclassified + 1 stale in `agendas_directives.py` / `agendas_pax_4.py`);
  `relics_actions.py` is clean. Not fixed here (T-0239's files).

### Anti-vacuity

Every changed behaviour was disabled in turn, the new test failed, then the change was restored and
the tests went green again.

| disabled | test | failing assertion | after restore |
|---|---|---|---|
| Stellar Converter `planet_removed=True` → `False` | `test_pax_x89_stellar_converter_removing_the_planet_does_not_offer` | `:1638` `assert not [o for o in state.pending_offers if "X-89" in o.label]` → the offer exists | passed |
| the pending guard in `destroy` | `test_pax_x89_second_destroy_while_a_pause_waits_fails_loudly` | `:1658` `with pytest.raises(ValueError, match="already waiting")` → `DID NOT RAISE` | passed |
| the closest-state fallback in `_remove` | `test_pax_x89_paused_plan_removes_the_same_count_from_the_closest_states` | `:1677` `assert ... == 0` → `assert 2 == 0` (2 damaged left) | passed |
| Plague's `resume` (summary continuation) | `test_pax_x89_plague_offer_saves_the_owners_chosen_half` | `:1553` `accepted.table_roll["summary"]` → `'8 of 12...' == '4 of 12...'` | passed |
| Plague `destruction.destroy` (back to `unit_ops.remove_units`) | `test_pax_x89_action_card_tail_sees_the_units_while_the_offer_waits` | `:1725` `assert seen == [_X89_PLAGUE_INFANTRY]` → `[4] == [12]` | passed |
| the same | `test_pax_x89_plague_offer_saves_the_owners_chosen_half` | `:1535` `assert state.pending_destruction is not None` → `None` | passed |
| the same | `test_pax_x89_plague_declined_destroys_every_hit` | `:1571` `next(... pending_offers ...)` → `StopIteration` | passed |
| the same, API | `test_pax_x89_plague_offer_through_the_api` | `tests/factions/test_flows_pax_tech.py:219` `pytest.fail("no seed ...")` | passed |
| the same, bot | `test_pax_x89_deferred_offer_has_a_bot_answer` | `tests/engine/test_legal_windows.py:1154` `assert any("X-89" ...)` → `False` | passed |
| Unstable Planet `destruction.destroy` | `test_pax_x89_unstable_planet_offer_saves_the_owners_chosen_half` | `:1596` `assert state.pending_destruction is not None` → `None` | passed |
| the same | `test_pax_x89_unstable_planet_declined_destroys_every_infantry` | `:1616` `next(...)` → `StopIteration` | passed |
| `destruction.settle` not called from `step_settle` | `test_pax_x89_paused_destruction_is_released_when_the_offer_disappears` | `:1745` `assert after.pending_destruction is None` → `PendingDestruction(...)` | passed |

### Skipped checks

- Nothing from the ticket `## QA` was skipped. `uv run python -m tests.rulings <faction>` is not
  needed (no faction ruling changed).
- `frontend/**` untouched (out of scope); `docs/PAX_COVERAGE.md` not regenerated (T-0240 keeps the
  card `partial`).
- `docs/PROGRESS.md` section left to the orchestrator (commit discipline).
- `tests/test_pax_literal_guard.py` fails only on T-0239's in-progress `agendas_*` literals; not
  fixed (parallel work).

### Findings and open questions

1. **Quantumcore is not a ground-force site.** `relics_pax_b.quantumcore_return` destroys one of
   `_movable_structures()` = `STRUCTURE_LIMIT_PER_PLANET` (`spacedock`, `pds`) plus every space-dock
   base type — never infantry or mechs, so X-89 clause 2 ("ground forces") never applies. The
   ticket's `## Done when` is corrected accordingly; no code there.
2. **Stellar Converter no longer offers (user decision 2026-12-08, this round).** `destroy_planet`
   passes `planet_removed=True`, so the point is silent, every unit is destroyed through
   `unit_ops.remove_units` (ground forces through the point) and `clear_planet` only cleans the
   empty entries. No `destruction_prevented` fact.
3. **`reactions_combat` Direct Hit (checked, not wired).** `action_cards:dh1..dh4` (PAX text "ship
   or ground force") can destroy a ground force on a planet (`reactions_combat.py:1273` in combat
   and `:1331` outside combat). It targets ONE EXACT unit (the one that used SUSTAIN DAMAGE), so
   routing it needs `destruction.destroy` to carry exact `unit_states.States` (otherwise declining
   could kill an undamaged unit of the same type instead of the damaged one), plus tails
   (`forget_sustain_spent`, `destroyed_by`, capacity). X-89 would always cancel a one-unit Direct
   Hit (`ceil(1 / 2) = 1`). Left out of the ticket's named sites — propose a follow-up or add it to
   T-0240.
4. Both the official and the PAX Stellar Converter variants call the same `destroy_planet`, so both
   are covered by the no-offer decision.
