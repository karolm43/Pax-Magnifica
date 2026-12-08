---
id: T-0226
title: PAX X-89 Bacterial Weapon saves half of the ground forces on every destruction
status: open
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

The PAX X-89 second clause works whenever the owner's ground forces on a planet would be destroyed, not only in
ground combat: bombardment, Space Cannon Defense, action cards, agendas, relics and faction abilities. The owner may
exhaust the card; half of those ground forces (rounded up) are not destroyed.

## Context

- User decision 2026-12-08 (final): every destruction.
- Card: `assets/data/technologies/black_spectrum.json:32` (clause 2: "When 1 or more of your ground forces on a
  planet would be destroyed, you may exhaust this card; half of those ground forces, rounded up, are not
  destroyed."). No tirules section exists for X-89.
- Rulings: `docs/rules_pax/C_technology.md:255-256` (today: ground-combat Assign Hits only) and gap `:557`;
  `docs/rules/R55.md:55`, `R57.md:36`; ticket T-0205.
- Engine: offer today `battle._offer_ground_force_prevention` (`src/core/battle.py:1598-1627`, resume
  `_RESUME_ASSIGN_X89` `:1123`, `:707-709`); hook `src/core/hooks/technologies_pax.py:1493-1545`.
- Paths with no "would be destroyed" step: bombardment `src/core/invasion_bombard.py:452-512`; Space Cannon Defense
  `src/core/invasion_defense.py:204-265`; action cards `action_cards_units.py:105-125`, `action_cards_economy.py:270,538`,
  `reactions_combat.py:1273,1331`; agendas `agendas_pax.py:235-266`, `agendas_directives.py:517,626,726`,
  `agendas_common.py:273`; relics `relics_actions.py:508`, `relics_pax_b.py:1134`; faction abilities (49
  `UnitCause.DESTROYED` call sites). Single funnel: `unit_ops.remove_units` (`src/core/unit_ops.py:221-284`).
- `UnitCause.REMOVED` paths (capacity, DMZ, exploration) stay out: the card says "destroyed".

## Steps

1. Design first, write it into `## Result` before coding: one central point next to `unit_ops.remove_units`
   (a rules_hooks point consulted before ground forces on a planet are destroyed) and one resumable pause, so every
   destruction site gets X-89 without per-site card code. Sites that are atomic today (bombardment, Space Cannon
   Defense) become resumable through that one mechanism. If the design needs more than this ticket can carry,
   split it: stop, set `blocked`, propose the split.
2. Implement the point; wire the X-89 hook to it; keep the combat behaviour identical (existing tests green).
3. Tests: bombardment, Space Cannon Defense, one action card (e.g. Plague) and one agenda destruction each offer
   X-89 and save half rounded up; declining destroys all; the bot answers (`tests/engine/test_legal_windows.py`);
   API flow in `tests/factions/test_flows_pax_tech.py`; Activity line.
4. Docs: `C_technology.md:255-256` → `[U]` (`user 2026-12-08`), gap removed; `R55.md`, `R57.md`;
   `docs/PAX_COVERAGE.md` via `uv run python -m src.audit.pax_coverage --write` (`bsp_x89c4` → coded).

## Done when

- In every listed destruction the X-89 owner is asked and half of the ground forces survive if they accept.

## QA

```bash
uv run pytest -q tests/test_pax_tech_generic_b.py tests/factions/test_flows_pax_tech.py tests/test_battle.py tests/test_invasion.py tests/test_unit_ops.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/test_tickets.py
uv run pytest -q tests/engine/test_legal_windows.py tests/engine/test_fuzz_games.py
uv run ruff check src/core
uv run mypy src/core
```

## Out of scope

- Other "would be destroyed" cards (they may reuse the point later), `frontend/**` beyond the generic offer window.
- Runs after T-0225 (both touch `technologies_pax.py`).

## Result

### Design (step 1) — the one central point and the one pause

**Central point.** A new pure module `src/core/destruction.py`, next to `unit_ops.remove_units`:

- `destruction.would_destroy(...)` is the only place that asks whether a planned destruction is reduced. It
  fires a new event `GameEvent.UNITS_WOULD_BE_DESTROYED` at `Moment.WHEN` (in `game_events.py` next to
  `UNIT_DESTROYED`) with `ctx = {player, position, planet, zone, losses, cause}`. Every "half are not destroyed"
  card becomes an `on_event(..., kind=REPLACE, optional=True)` hook at that point; X-89 moves here from
  `COMBAT_STEP/assign_hits` (`hooks/technologies_pax.py:1513-1541`) and is the only component-specific code.
- `destruction.destroy(...)` is the wrapper a site calls instead of `unit_ops.remove_units(...,
  UnitCause.DESTROYED)` when it may hit ground forces on a planet. It batches the whole effect's losses (one
  `remove_units` per type in a loop = ONE event, because the card says "1 or more"), asks the point once, and
  only then performs the removals — so `remove_units`' own side effects (capture, `UNIT_DESTROYED`, objectives,
  `settle_planet`) see the real, reduced count.
- `unit_ops.remove_units` stays the single low-level removal (RULES 43.1a) and gains no card code.
  `UnitCause.REMOVED` paths never enter the point.

**The one pause.** `GameState.pending_destruction: PendingDestruction | None` (new model: `player`, `position`,
`planet`, `losses: list[{base_type, count, galvanized, damaged}]`, `survivors`, `resume: dict`). When the point
opens an offer, `destroy` stores the plan, removes nothing, and the containing operation returns; the committed
state keeps the units on the board (that is what "would be destroyed" means) with the offer pending.
`offers._resume` (`core/offers.py:101-105`, today only `battle.resume_after_triggers`) calls
`destruction.resume`, which applies the removals with the owner's survivors removed from the plan and then
dispatches `resume["tag"]` to the operation's continuation. The offer carries an `inputs` form
(`core/offer_inputs.multi`) so the owner picks which `ceil(n/2)` units survive — the PAX ruling [C]
(`rules_pax/C_technology.md:255-256`), the same form shape as the "assign exactly N hits" forms from T-0227.

**How atomic bombardment / Space Cannon Defense become resumable.** They need no mid-operation pause, because
the hits are already pending before anything is destroyed; the same `PendingDestruction` record is used with a
`hits_pending` resume tag:

- Bombardment: after the roll fills `inv.bombard_pending[key]` (`invasion_bombard.py:409`), fire the point for
  the defender's ground forces with the losses that `required_bombard_hits` (`:413-431`) would destroy after
  SUSTAIN DAMAGE. Accepting reduces `bombard_pending[key]` by `ceil(destroyed/2)` — the same arithmetic as
  combat (`technologies_pax.py:1536-1541`); the defender then assigns the rest and so picks the survivors.
  `assign_bombard_hits` (`:452`) refuses while that offer is pending, using the `HOLDS_INVASION` pattern
  (`invasion.py:671-677`).
- Space Cannon Defense: identical at `defense_pending[planet]` (`invasion_defense.py:196-201`,
  `assign_defense_hits:204`).
- The "resume" for these two is the player's own assign call: no stored effect plan and no continuation.

**Combat.** Behaviour unchanged: `battle._offer_ground_force_prevention` (`battle.py:1598-1627`) and
`_RESUME_ASSIGN_X89` (`:1123`, `:707-709`) are re-expressed as a call to the point with
`resume = {"tag": "combat_assign"}`; the existing tests (`tests/test_pax_tech_generic_b.py:1225-1300`,
`tests/factions/test_flows_pax_tech.py:102`) stay green.

**Sites.** 49 `UnitCause.DESTROYED` occurrences in `src/core`; about 20 of them can destroy ground forces on a
planet (the rest hit ships, structures or space zones). Grouped by what a pause needs:

| site | pause kind |
|---|---|
| ground-combat assign hits (`battle`) | exists today; re-route through the point |
| `invasion_bombard`, `invasion_defense` | `hits_pending` window, no continuation |
| Plague `action_cards_units.py:124`, Unstable Planet `action_cards_economy.py:270` | defer the removal; nothing after reads the board |
| `relics_actions.py:508` (destroy planet), `relics_pax_b.py:1134` (Quantumcore) | continuation: control/tile/tech tail |
| `agendas_common.destroy_units:273` and its agenda callers | continuation per caller |
| `agendas_directives:517,626,726`, `agendas_pax:236,267,487` | continuation: control/TG/redistribution tails |
| Seethe `factions/firmament.py:479`, `:521` | continuation: the `lost` map feeds the effect |
| Devour `factions/nekro.py:882` | defer the removal; TG is the planet value |
| Alarum `factions/ralnel.py:678` | continuation: the transfer follows |
| `factions/saar.py:1053`, `factions/bastion.py:774` | continuation: the notes/targets tail |
| `factions/muaat.py:835`, `titans.py:379`, `l1z1x.py:221`, `invasion.py:760`, `coexistence.py:100` | structures/ships only — out |

### Why this is more than one ticket

A deferred removal is correct only where nothing after the `remove_units` call reads the post-removal board.
That is false for the control/tile/TG sites: Disarmament (`agendas_pax.py:235-239`) settles control right after
the removals and then pays TG — with X-89 declined control must pass, but a deferred removal leaves the units in
place and control never passes. So each of those sites needs its effect split at the destruction into a head and
a continuation keyed by `resume["tag"]`: per-site work (not per-site card code, but per-site pause code).

Estimate: framework (`core/destruction.py`, `PendingDestruction`, the new event/point, `offers._resume`
dispatch, the activity fact) ~300 lines; combat + bombardment + Space Cannon Defense ~150; the deferrable sites
~200; the continuation sites ~400; tests (4 unit files + bot + API flow) ~600; docs ~60. About 1,700 lines over
~30 files — roughly four normal tickets in this repo.

### Anti-vacuity

Not applicable: no production change was made (stopped at step 1).

### Skipped checks

The whole `## QA` block: nothing was implemented, no file under `src/` was touched.

### Open questions

1. Approve the split below?
2. For the immediate effects, the owner picks the survivors through the offer's `inputs` form (generic offer
   window only; `frontend/**` stays out of scope). Is that the intended UX, or should the engine keep a fixed
   half with no form?

## Split proposal (accepted for the next session)

The design needs four tickets; the framework alone is one. Proposed split:

- **T-0226a (this ticket, narrowed)** — the central point and the one pause (`core/destruction.py`,
  `PendingDestruction`, `UNITS_WOULD_BE_DESTROYED`/`WHEN`, `offers._resume` dispatch, the Activity fact), combat
  re-routed with identical behaviour, and the two invasion sites (bombardment, Space Cannon Defense) with the
  `hits_pending` window. Tests: `tests/test_battle.py`, `tests/test_invasion.py`,
  `tests/test_pax_tech_generic_b.py`, `tests/factions/test_flows_pax_tech.py`,
  `tests/engine/test_legal_windows.py`, `tests/test_activity.py`; docs for the invasion sites.
- **T-0226b** — action cards + relics (Plague, Unstable Planet, `relics_actions` destroy-planet, Quantumcore):
  deferral or continuation per site.
- **T-0226c** — agendas (`agendas_common.destroy_units` callers, `agendas_directives`, `agendas_pax`): each needs
  its control/TG tail as a continuation.
- **T-0226d** — faction abilities (Seethe, Devour, Alarum, Saar/Bastion heroes) + `docs/PAX_COVERAGE.md`
  (`bsp_x89c4` → coded) + removing the `declare_partial` (`technologies_pax.py:1544-1549`) and the gap at
  `rules_pax/C_technology.md:557`.

Alternative if one ticket is required: narrow `## Done when` to T-0226a and keep the remaining sites as declared
gaps in `C_technology.md`/`R55`/`R57` — but that contradicts the user decision "every destruction".

## Decision (user 2026-12-08)

- The whole X-89 work moves to the next session, as the four tickets above (T-0226 narrowed to part a, then b, c, d
  as new tickets). Builder-only, fit for a night queue.
- The owner of X-89 picks the surviving units through the offer's form (as in combat today).
