---
id: T-0226
title: PAX X-89 Bacterial Weapon saves half of the ground forces on every destruction
status: done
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
- Narrowed 2026-12-08 (split accepted): this ticket delivers part **a** only — the framework from `## Result`
  (`core/destruction.py`, `PendingDestruction`, `UNITS_WOULD_BE_DESTROYED`/`WHEN`, `offers._resume` dispatch,
  Activity fact), combat re-routed with identical behaviour, bombardment and Space Cannon Defense. Parts b/c/d are
  T-0238, T-0239, T-0240. Keep `declare_partial` and the gap until T-0240.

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

Part a implementation (2026-12-08) is under `### Attempt 2` at the end of this file.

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

### Attempt 2 - part a (T-0226a), 2026-12-08

### Implementation

The design above is implemented for part a (framework + combat + the two invasion sites).

**The one point** — `src/core/destruction.py` (new):

- `ask(...)` fires `GameEvent.UNITS_WOULD_BE_DESTROYED` / `Moment.WHEN` with `ctx = {player,
  position, planet, zone, destroyed, survivors (= ceil(destroyed / 2)), site, hits, key, losses}`.
  `game_events.py` holds the event and its `EventInfo` (`emitted_by = "destruction.ask"`).
- `destroy(state, position, zone, player, losses, resume=...)` plans the per-type losses (the exact
  units `unit_ops.remove_units` would take, via `unit_states.pick`), asks once for the whole
  effect, and either performs the removals (identical to the old loop) or pauses. A pause stores
  `GameState.pending_destruction` (`PendingDestruction` in `game_state.py`: player, position,
  planet, `losses`, `survivors`, `resume`, `offer_id`) and returns `True`; the units stay on the
  board ("would be destroyed").
- `resume(...)` (called by `offers._resume` before `battle.resume_after_triggers`) applies the
  removals minus the owner's picks, then dispatches `resume["tag"]` through
  `register_continuation` (for parts b/c/d). A record whose offer is gone when `_resume` next runs
  is applied - the declined path never holds units forever. (An offer that lapses without any
  answer - the owner eliminated mid-pause - would need a release in `step_settle`; none of the
  part-a sites pauses, and parts b/c/d should add it together with their continuations.)
- `prevent(...)` is what the card's hook calls: at `site == "destroy"` it stores the owner's picks
  from `ctx["params"]`; at a hits-based site it cuts the waiting hits by `survivors`.
- `holds(...)` lets a hits-based site refuse its assignment call while the offer waits, and
  `survivors_form(...)` builds the `offer_inputs.multi` form (exactly ceil(losses / 2) units that
  SURVIVE) - only for the deferring path.

**Hits-based sites** keep their own pending state (`combat.pending_hits`, `invasion.bombard_pending`,
`invasion.defense_pending`) and the owner then assigns the rest, i.e. picks the survivors exactly as
in combat today. That is why those offers carry no form (the requirement "the owner picks the
survivors through the offer's form" applies to the deferred `destroy` sites, whose only other
choice would be an assignment step that does not exist).

- Combat: `battle._offer_ground_force_prevention` now calls `destruction.ask(..., site="combat")`
  with the same `hits` / `destroyed` numbers; `_RESUME_ASSIGN_X89` and the `COMBAT_STEP` event are
  untouched elsewhere. Behaviour identical (existing tests green unchanged).
- Bombardment: after `inv.bombard_pending[*]` is filled, `invasion_bombard._ask_prevention` asks
  per key with `required_bombard_hits` and the losses after SUSTAIN DAMAGE; accepting sets the
  waiting hits to `required - ceil(destroyed / 2)`. `assign_bombard_hits` raises while the offer
  waits.
- Space Cannon Defense: the same in `invasion_defense.defense_fire` /
  `assign_defense_hits` (`required_defense_hits`).
- X-89 hook (`hooks/technologies_pax.py`): `x89_pax_prevent` moved from `COMBAT_STEP`/`START` to
  `UNITS_WOULD_BE_DESTROYED`/`WHEN`, `kind=REPLACE`, optional, with `inputs=_x89_survivors`
  (delegates to `destruction.survivors_form`). The hook now only exhausts and calls
  `destruction.prevent(...)`. `declare_partial` stays, with the narrower text (T-0240 removes it).

**Activity** — `destruction.prevent` writes an `ActiveEffect` trace (`PREVENTED`), because the board
diff alone shows FEWER removals, not the rescue: `activity._destruction_facts` turns it into the
`destruction_prevented` fact (player, planet, system, count, units) and
`describeActivity.tsx` renders it.

**Docs** — `docs/rules_pax/C_technology.md` (clause-2 point becomes `[U]`, `user 2026-12-08`; the
implementation-gap bullet narrowed to the sites still missing), `docs/rules/R55.md`,
`docs/rules/R57.md`; `tests/pax_rulings_status.json` drops the now-cited `x-89-bacterial-weapon/3`
entry. Regenerated `docs/PAX_COVERAGE.md` (unchanged: the card stays `partial` on purpose) and
`docs/OKNA_CZASOWE.md` (the new event row + counts).

### Files

- `src/core/destruction.py` (new), `src/core/game_state.py`, `src/core/game_events.py`,
  `src/core/offers.py`, `src/core/battle.py`, `src/core/invasion_bombard.py`,
  `src/core/invasion_defense.py`, `src/core/activity.py`, `src/core/hooks/technologies_pax.py`
  (`unit_ops.py` needed no change: it stays the single low-level removal).
- `tests/test_invasion.py`, `tests/test_pax_tech_generic_b.py`, `tests/test_activity.py`,
  `tests/factions/test_flows_pax_tech.py`, `tests/engine/test_legal_windows.py`,
  `tests/pax_rulings_status.json`.
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` +
  `describeActivity.techFacts.test.tsx`; docs as above.

### QA (run in this session)

- `uv run pytest -q tests/test_pax_tech_generic_b.py tests/factions/test_flows_pax_tech.py tests/test_battle.py tests/test_invasion.py tests/test_unit_ops.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/test_tickets.py` — **230 passed**.
- `uv run pytest -q tests/engine/test_legal_windows.py tests/engine/test_fuzz_games.py` — **51 passed** (279 s).
- `uv run ruff check src/core` — no issues; `uv run mypy src/core` — no issues.
- Extra guards: `tests/test_pax_literal_guard.py tests/factions/test_flow_coverage.py
  tests/test_timing_emissions.py tests/test_game_events.py tests/test_technology.py` — 78 passed.
- Frontend: `npx tsc --noEmit -p tsconfig.app.json` — no errors; `npx eslint` on both changed
  files — clean; `npx vitest --run .../ActivityPanel` — 68 passed (6 in the tech-facts file).

### Anti-vacuity

Each production change was disabled in turn, the new tests failed, then the change was restored and
the tests went green.

| disabled | test | failing assertion | after restore |
|---|---|---|---|
| bombardment ask (`invasion_bombard._ask_prevention` not called) | `test_pax_x89_half_the_bombarded_ground_forces_survive`, `test_pax_x89_declined_bombardment_destroys_every_hit` | `_seek` → `AssertionError: no seed produced the expected outcome` (no offer is ever created) | 8 passed (`-k "x89"`, `-k "bombardment"`) |
| bombardment ask, API | `test_pax_x89_prevention_offer_on_bombardment_through_the_api` | `pytest.fail("no seed produced a bombardment hit an X-89 owner can prevent")` | passed |
| Space Cannon Defense ask (`defense_fire`) | `test_pax_x89_half_the_space_cannon_defense_losses_survive` | `_seek` → `AssertionError: no seed produced the expected outcome` | 1 passed |
| combat re-route (`destruction.ask` in `_offer_ground_force_prevention`) | `test_pax_x89_half_of_the_destroyed_ground_forces_survive`, `test_pax_x89_mixed_ground_forces_count_the_real_losses`, `test_pax_x89_keeps_card_hits_within_the_pending_hits` | `next(o for o in state.pending_offers if "X-89" in o.label)` → `StopIteration` | passed |
| combat re-route, API | `test_pax_x89_prevention_offer_through_the_api` | `flow.has_offer("half of the destroyed", ...)` → no offer (FAILED) | passed |
| combat re-route, bot | `test_pax_x89_prevention_offer_has_a_bot_answer` | `assert any("X-89" in offer.label for offer in state.pending_offers)` → `assert False` | passed |
| the pause (`_ask_for_plan` returns None) | `test_pax_x89_deferred_destruction_pauses_and_keeps_the_owners_picks`, `test_pax_x89_deferred_destruction_declined_removes_every_planned_unit` | `assert deferred` → `assert False`; `assert destruction.destroy(...)` → `assert False` | 10 passed (`-k "x89"`) |
| Activity fact (`_destruction_facts` not called from `_facts`) | `test_pax_x89_deferred_destruction_pauses_and_keeps_the_owners_picks` | `assert len(saved) == 1` → `assert 0 == 1` (`len([])`) | 10 passed |

### Skipped checks

- Nothing from the ticket `## QA` was skipped. The whole backend block, the engine block, ruff and
  mypy ran green in this session.
- `uv run python -m tests.rulings <faction>` (faction-work preview) not needed: no faction ruling
  changed.
- `docs/PROGRESS.md` section left to the orchestrator (one block = commit discipline).

### Open questions

1. Clause 1 (`hooks/technologies_pax.x89_pax_destroy`) still destroys the victim's remaining ground
   forces with `unit_ops.remove_units` directly, so a victim's own X-89 cannot ask at that
   destruction. Part b/c/d material or a separate ticket? Left untouched on purpose (part a scope).
2. The hits-based offers carry no form (the owner picks survivors in the follow-up assignment, as
   combat today), while the deferred sites use the `multi` form. Confirm this reading of "the owner
   picks the surviving units through the offer's form" (user decision 2026-12-08) - it is the only
   way the existing combat/flow answers (`accept` with no params) stay unchanged.
3. `PendingDestruction` is the single pause record and is used by the deferred `destroy` sites;
   the hits-based sites keep their pending-hit fields and are guarded by the pending offer. A
   two-sided ground combat can hold two X-89 offers at once, which one record could not.

### Attempt 3 - reviewer findings (T-0226a), 2026-12-08

Reviewer findings against part a, all addressed. T-0238's `destruction.settle` + `step_settle`
release was already in the tree, so finding 3 only needed the save/reload test.

1. **HIGH - emptied pending keys.** `destruction._reduce_hits` now drops `bombard_pending[key]`
   when no hit is left and drops `defense_pending[planet]` while appending the planet to
   `defense_resolved` (the same shape as `invasion.cancel_defense_hits`). Without it a saved hit
   held the step (`invasion.advance` raised "Assign the ... hits first.") and, for Space Cannon,
   `_defense_open` would offer the same planet again. Tests:
   `test_pax_x89_keeping_the_only_bombardment_hit_resolves_the_step`,
   `test_pax_x89_keeping_the_only_space_cannon_hit_resolves_the_planet` (1 hit on 1 infantry,
   accept, `advance` moves on), plus the SCD API flow (below).
2. **MEDIUM - exact unit states.** `PendingDestructionUnit` now stores the four
   `unit_states.States` groups (`plain`, `damaged`, `galvanized`, `both`, plus a `count` property);
   `_plan` fills them from `unit_states.pick`, `_split` reads them and never reconstructs the
   overlap. The survivors form names the state ("Infantry I (galvanized, damaged)") and the removal
   subtracts the owner's exact picks. Test:
   `test_pax_x89_survivor_form_names_each_units_state` (plain + damaged + galvanized + both, keep
   plain and both, the board ends with exactly `States(plain=1, both=1)`).
3. **Save/reload of a pause with a continuation.** `test_pax_x89_pending_destruction_survives_a_save_and_the_continuation_runs`:
   start a paused `destroy(resume={"tag": ...})`, round-trip `GameState.model_dump_json()` /
   `model_validate_json`, drop the offer without an answer (the elimination/phase-skip path), and
   `destruction.settle` applies the plan and runs the registered continuation by tag.
4. **Space Cannon Defense API flow.** `test_pax_x89_prevention_offer_on_space_cannon_defense_through_the_api`
   in `tests/factions/test_flows_pax_tech.py`: activation (declining the movement-step Space Cannon
   Offense window), begin/commit through the real routes, `/tactical/invasion/defense/fire`, the
   blocked assign (422), `/offers/accept`, the shrunken hits, the assign of the rest and
   `/tactical/invasion/next`.
5. **One SUSTAIN DAMAGE helper.** `destruction.destroyed_after_sustain(hits, units, cancels)` is
   the only arithmetic for "would be destroyed after SUSTAIN DAMAGE"; battle, invasion_bombard and
   invasion_defense all call it (pure refactor, the combat tests pin it - see anti-vacuity).
6. **Dead constant.** `battle.ASSIGN_HITS_STEP` removed (no reader in `src/` or `tests/`; the
   ticket prose keeps its history).
7. **Timing view.** `UNITS_WOULD_BE_DESTROYED` added to `timing_view._CLAUSE` ("ground forces
   would be destroyed") and `_NOUN` ("the destruction of ground forces"); `tests/test_timing_view.py`
   pins both labels. `uv run python -m src.audit.timing_catalog --write` regenerated
   `docs/OKNA_CZASOWE.md` (the new event row, 71/66 -> 72/67).

**Files (this round):** `src/core/destruction.py`, `src/core/game_state.py`,
`src/core/battle.py`, `src/core/invasion_bombard.py`, `src/core/invasion_defense.py`,
`src/core/timing_view.py`; `tests/test_invasion.py`, `tests/test_pax_tech_generic_b.py`,
`tests/test_timing_view.py`, `tests/factions/test_flows_pax_tech.py`; `docs/OKNA_CZASOWE.md`.

**QA (this round):**

- `uv run pytest -q tests/test_pax_tech_generic_b.py tests/factions/test_flows_pax_tech.py tests/test_battle.py tests/test_invasion.py tests/test_unit_ops.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/test_tickets.py tests/test_timing_view.py tests/test_relics.py` - **289 passed**.
- `uv run pytest -q tests/engine/test_legal_windows.py tests/engine/test_fuzz_games.py` - **53 passed** (265 s).
- `uv run ruff check src/core` - no issues; `uv run mypy src/core` - no issues.
- Frontend untouched this round.

**Anti-vacuity (this round):**

| disabled | test | failing assertion | after restore |
|---|---|---|---|
| key deletion in `_reduce_hits` (value set to 0) | `test_pax_x89_keeping_the_only_bombardment_hit_resolves_the_step` | `assert 'maaluuk' not in {'maaluuk': 0}` | passed |
| key deletion, Space Cannon | `test_pax_x89_keeping_the_only_space_cannon_hit_resolves_the_planet` | `assert 'maaluuk' not in {'maaluuk': 0}` | passed |
| key deletion, API | `test_pax_x89_prevention_offer_on_space_cannon_defense_through_the_api` | `/tactical/invasion/next: "Assign the Space Cannon hits first."` | passed |
| exact four-count plan (`both` folded into `plain`) | `test_pax_x89_survivor_form_names_each_units_state` | `{'plain': 2} != {'plain': 1}`, `{'both': 0} != {'both': 1}` | passed |
| continuation dispatch in `resume` | `test_pax_x89_pending_destruction_survives_a_save_and_the_continuation_runs` | `[] == ['after-reload']` | passed |
| SUSTAIN DAMAGE in `destroyed_after_sustain` (returns `hits`) | `test_pax_x89_does_not_offer_when_sustain_can_cancel_every_hit`, `test_pax_x89_mixed_ground_forces_count_the_real_losses` | `assert not [PendingOffer(... 'unit.would_be_destroyed' ...)]`; `ValueError: Cover exactly 1 hit(s).` | passed |
| `_CLAUSE` label | `test_labels_read_like_card_windows` | `'When unit.would_be_destroyed' == 'When ground forces would be destroyed'` | passed |

**Open question (new):** the four-count model replaced part a's `count/galvanized/damaged` shape, so
a save snapshot written by the earlier, unreleased part-a build would not load. No such save can
exist outside this working tree; if the orchestrator wants it, a `save_migrations` step (v1 -> v2)
is cheap - say the word.
