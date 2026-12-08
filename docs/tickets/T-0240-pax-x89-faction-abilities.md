---
id: T-0240
title: PAX X-89 Bacterial Weapon on destruction by faction abilities, coverage closed
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

In a PAX game, when a faction ability would destroy the X-89 owner's ground forces on a planet (Seethe, Devour,
Alarum, the Saar and Bastion heroes), the owner may exhaust X-89 and pick which half (rounded up) survive. After
this ticket X-89 works on every destruction and is reported as fully coded.

## Context

- Part **d** of the split in `docs/tickets/T-0226-pax-x89-every-destruction.md` (`## Result`, table "Sites").
  User decision 2026-12-08.
- Requires T-0226, T-0238, T-0239 `review` or `done`; otherwise stop.
- Sites: Seethe `src/core/hooks/factions/firmament.py:479, 521` (the `lost` map feeds the effect - continuation),
  Devour `src/core/hooks/factions/nekro.py:882` (TG is the planet value - deferral), Alarum
  `src/core/hooks/factions/ralnel.py:678` (transfer follows - continuation), `src/core/hooks/factions/saar.py:1053`,
  `src/core/hooks/factions/bastion.py:774`; also PAX Direct Hit when it destroys an exact ground force
  (`src/core/reactions_combat.py:1273, 1331`, needs exact-state support in `destruction.destroy`, found in T-0238). Re-grep `UnitCause.DESTROYED`; structure/ship-only sites stay out.
- Close-out: remove `declare_partial` for X-89 (`src/core/hooks/technologies_pax.py`, ~`:1544-1549`), the gap at
  `docs/rules_pax/C_technology.md` (~`:557`), make the X-89 point `[U]` (`user 2026-12-08`), regenerate
  `docs/PAX_COVERAGE.md` with `uv run python -m src.audit.pax_coverage --write` (`bsp_x89c4` → coded).

## Steps

1. Route each site through `destruction.destroy` (deferral or continuation).
2. Tests per site; API flow; bot answers.
3. Close-out as above.

## Done when

- Every listed ability offers X-89; `PAX_COVERAGE.md` shows X-89 coded; no X-89 gap left in the docs.

## QA

```bash
uv run pytest -q tests/test_pax_tech_generic_b.py tests/factions/test_flows_pax_tech.py tests/factions/test_firmament.py tests/factions/test_nekro.py tests/factions/test_ralnel.py tests/factions/test_saar.py tests/factions/test_bastion.py tests/test_activity.py tests/test_pax_ruling_coverage.py tests/test_tickets.py
uv run pytest -q tests/engine/test_legal_windows.py
uv run python -m src.audit
uv run ruff check src/core
uv run mypy src/core
```

If a named test file does not exist, use the one covering that module and say so in `## Result`.

## Out of scope

- Other "would be destroyed" cards, `frontend/**`.

## Result

Part **d** of T-0226: every faction-ability destruction of ground forces on a planet now asks the
one destruction point (`core/destruction`, `UNITS_WOULD_BE_DESTROYED`/`WHEN`), and X-89 is fully
coded. Under PAX the Seethe plot captures and returns units instead of destroying them
(`hooks/firmament_pax.py`), so that official site is routed for completeness and is unreachable in
a PAX game - its tests call the two head functions directly, which is exactly the routing under
test.

### The sites (how each pause finishes)

- **Seethe on reveal** (`firmament.py`, was `:479`): `_seethe_reveal_run` loops the planet's owners
  one at a time; per owner the ground forces (infantry/mechs plus structures that are ground
  forces, the T-0239 split) are ONE `destroy` call and the structures go directly. `done`/`paused`
  re-enter after an answer; the effect's `units` map is measured from the board (before minus now),
  so a unit X-89 saved is not named as destroyed.
- **Seethe status phase** (`firmament.py`, was `:521`): `_seethe_status_run` asks only when the
  chosen infantry stands on a planet (space stays a direct removal); the continuation skips the
  removal (the pause applied it) and writes the note from the truth.
- **Devour World** (`nekro.py`, was `:882`): per other player, one `destroy(..., queue=True)` for
  the ground forces and direct removals for structures; the tail (trade goods = the planet's value,
  the technology) never reads the board, so this is a pure deferral - no continuation.
- **Alarum** (`ralnel.py`, was `:678`): the rift roll happens once per move; a paused move stores
  its roll (`pending`) and `next`; the continuation transfers what really survived and only then
  writes the uses record, the note and the next Alarum offer (the accepted offer's context travels in
  the pause, so the second mech's offer still appears after the answer).
- **Deorbit Barrage - assign hits** (`saar.py`, was `:1029`/`:1053`): `_deorbit_assign_run` asks
  per owner (one plan, one offer, `done` per owner).
- **Deorbit Barrage - SUSTAIN DAMAGE** (`saar.py`, was `:1115`): `_deorbit_sustain_run` validates
  every answer before removing, applies each type's SUSTAIN DAMAGE once (`done` per type) and asks
  the point for the rest. `_destroy_ground` is gone.
- **Lyra Keen - Apollo** (`bastion.py`, was `:774`): `_apollo_run` destroys the doomed entries; a
  ground force on a planet asks the point, and the tail (note + table-roll summary) is written once
  the whole effect is over and reads the board (`before` per group captured before the removals).
- **PAX Direct Hit** (`reactions_combat.py`, was `:1273`/`:1331`): `_destroy_direct_hit` routes a
  ground force on a planet through `destroy(..., exact=...)`, so the plan carries the very unit the
  card named (the one that used SUSTAIN DAMAGE); declining destroys it, a survivor keeps it.
  `destruction.destroy` grew the `exact` knob (also carried through the `queue=True` chain), and a
  one-unit Direct Hit is always ceil(1/2) = 1 survivor.
- Re-grepped `UnitCause.DESTROYED` in `hooks/factions/`: Muaat's Nova Seed removes the planet
  (supernova) and L1Z1X Assimilate/titans/sardakk/yin hit structures or space - out, as the ticket
  says.

### Close-out

- `declare_partial` for `technologies:x89c4` removed (`hooks/technologies_pax.py`).
- `docs/rules_pax/C_technology.md`: the clause-2 `[U]` point names the faction sites and PAX Direct
  Hit; the "Implementation gaps" bullet for X-89 is gone.
- `docs/rules/R55.md` 55.10 and `docs/rules/R57.md` 57.10: the "partial"/"not routed yet" text
  replaced by the routed list.
- `docs/PAX_COVERAGE.md` regenerated: `bsp_x89c4` `partial` -> `coded`, `partial` 1 -> 0
  (the same regeneration also carries the parallel tickets' rows, e.g. Metali Void Armaments and
  The Forgotten, because the file is generated from the whole working tree).
- The `[x89c4]` `PaxCardCase` no longer passes `partial=True`.

### Bot answers

No new bot code: every faction site pauses exactly like the action-card and agenda sites, so the
bot answers the same `multi` survivors form. `tests/engine/test_legal_windows.py` pins both paths
that cover these sites - `test_pax_x89_deferred_offer_has_a_bot_answer` (the plain pause, T-0238)
and `test_pax_x89_agenda_offer_has_a_bot_answer` (a pause that continues and opens the next owner's
offer, T-0239) - and both are green in the run above.

### Changed files

- `src/core/destruction.py` (`exact` states: `destroy(..., exact=)`, `_named_pick`, `_states_from`,
  the queue carries them).
- `src/core/hooks/technologies_pax.py` (declare_partial removed).
- `src/core/hooks/factions/firmament.py`, `nekro.py`, `ralnel.py`, `saar.py`, `bastion.py`.
- `src/core/hooks/reactions_combat.py`.
- Tests: `tests/test_pax_tech_generic_b.py` (Direct Hit on an exact ground force accepted/declined,
  the `[x89c4]` case no longer partial), `tests/factions/test_flows_pax_tech.py` (Deorbit Barrage
  through `/faction-component/play` and `/offers`), `tests/factions/test_firmament.py`,
  `test_nekro.py`, `test_ralnel.py` (two tests: the rift pause and the second Alarum after the
  answer), `test_saar.py`, `test_bastion.py`.
- Guards/generated: `tests/test_pax_literal_guard.py` (the module-level `x89c4` count 3 -> 2, the
  declaration that named it is gone), `tests/pax_rulings_status.json`,
  `docs/PAX_COVERAGE.md`.

### QA (run in this session)

```bash
uv run pytest -q tests/test_pax_tech_generic_b.py tests/factions/test_flows_pax_tech.py \
  tests/factions/test_firmament.py tests/factions/test_nekro.py tests/factions/test_ralnel.py \
  tests/factions/test_saar.py tests/factions/test_bastion.py tests/test_activity.py \
  tests/test_pax_ruling_coverage.py tests/test_tickets.py
# 410 passed (one earlier run of the same command had 408 passed + 1 failed: T-0239's ticket file
#  started with a UTF-8 BOM - "frontmatter must start on line 1"; its owner fixed the file and the
#  guard is green now; the 410 includes the second Alarum test added after that run)
uv run pytest -q tests/engine/test_legal_windows.py
# 42 passed (one earlier run of the same command failed the T-0239 bot test
#  test_pax_x89_agenda_offer_has_a_bot_answer; three reruns and this one are green - transient)
uv run python -m src.audit
# Wynik: OK (same warnings or clean)
uv run ruff check src/core
# All checks passed!
uv run mypy src/core
# Success: no issues found in 280 source files
```

Extra (not in `## QA`):

```bash
uv run pytest -q tests/engine/test_fuzz_games.py                       # 14 passed (363 s)
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine        # 9230 passed, 112 skipped, 3 failed
#   the 3: test_tickets.py (T-0239 BOM), tests/test_card_text_sync.py and
#   tests/test_card_texts_sync.py ("relics.ts: sigma_forgotten.text" - T-0246's relic text)
uv run pytest -q tests/test_pax_literal_guard.py tests/factions/test_flow_coverage.py \
  tests/test_timing_emissions.py tests/test_game_events.py             # 59 passed
uv run pytest -q tests/test_reactions_combat.py tests/test_pax_action_cards.py \
  tests/test_pax_agendas_0.py tests/test_pax_agendas_4.py tests/test_action_cards.py \
  tests/test_relics.py tests/test_unit_ops.py tests/test_battle.py tests/test_invasion.py \
  tests/test_agenda_phase.py                                           # 384 passed, 4 skipped,
#   1 failed: test_relics.py::test_forgotten_numbers_come_from_the_card_text (T-0246)
```

### Anti-vacuity

Every production change was disabled in turn, the new test failed, then the change was restored and
the test went green again.

| disabled | test | failing assertion | after restore |
|---|---|---|---|
| Seethe reveal: ground forces removed directly, no `destroy` | `test_seethe_reveal_asks_x89_before_an_owners_ground_forces_leave` | `tests/factions/test_firmament.py:459` `offer = _offers(work, "p3", "X-89")[0]` -> `IndexError` | passed |
| Seethe status: the infantry removed directly | `test_seethe_status_asks_x89_for_the_one_infantry` | `:484` same `IndexError` | passed |
| Devour: ground forces removed directly | `test_flayesh_asks_x89_before_the_ground_forces_leave` | `tests/factions/test_nekro.py:735` `IndexError` | passed |
| Alarum: the rift loss removed directly | `test_alarum_asks_x89_for_the_gravity_rift_losses` | `tests/factions/test_ralnel.py:579` `AssertionError: no seed produced a gravity rift loss` | passed |
| Deorbit assign: per-type direct removals | `test_deorbit_barrage_asks_x89_for_the_assigned_ground_forces` | `tests/factions/test_saar.py:852` `IndexError` | passed |
| the same, API flow | `test_pax_x89_deorbit_barrage_offer_through_the_api` | `tests/factions/test_flows_pax_tech.py:408` `Failed: no seed produced a Deorbit Barrage volley an X-89 owner can prevent` | passed |
| Deorbit SUSTAIN DAMAGE: direct removal | `test_deorbit_barrage_sustain_step_asks_x89_for_the_damaged_mech` | `tests/factions/test_saar.py:888` `IndexError` | passed |
| Apollo: doomed ground forces removed directly | `test_apollo_asks_x89_for_a_ground_force_its_dice_hit` | `tests/factions/test_bastion.py:706` `AssertionError: no seed made Apollo hit the planet's infantry` | passed |
| Direct Hit: always `unit_ops.remove_units` | `test_pax_x89_direct_hit_keeps_the_exact_ground_force` | `tests/test_pax_tech_generic_b.py:1773` `StopIteration` (no X-89 offer) | passed |
| `destruction._named_pick` ignores the named states | the same | `:1781` `assert False` (`'Factionless Mech'.endswith('(damaged)')`) | passed |
| Alarum: the stored context dropped (`resume["ctx"] = {}`) | `test_alarum_offers_itself_again_after_an_x89_answer` | `tests/factions/test_ralnel.py:624` `assert again` -> `[]` (no second offer) | passed |
| `declare_partial` re-added for X-89 | `test_pax_generic_technology_window[x89c4]` | `tests/pax_kit.py:443` `technologies:x89c4 is 'partial' in PAX, not 'coded'` | passed |

### Skipped checks

- `frontend/**`: untouched, no `tsc`/`eslint`/`vitest`. The X-89 offer is the generic window from
  T-0226; no new frontend code.
- `uv run python -m tests.rulings <faction>`: no faction ruling changed (`F_*` untouched).
- `uv run mypy src tests`: not in `## QA`; `mypy src/core` is green and the new test code has no
  annotations to check (tests are excluded from that run by the ticket).
- `docs/OKNA_CZASOWE.md` / `hook_coverage`: no new event, timing point or hook point - the sites
  all go through the existing `unit.would_be_destroyed`.
- `docs/PROGRESS.md`: left to the orchestrator (one block = commit discipline).

### Open questions

1. **T-0239's ticket file had a UTF-8 BOM** (`EF BB BF`) when I started, so `tests/test_tickets.py`
   failed with "frontmatter must start on line 1". I did not edit another ticket; its owner stripped
   it during the session and the guard now passes (the full-run failure below is from that earlier
   moment).
2. `tests/pax_rulings_status.json`: T-0239's new point `C_agendas/anti-intellectual-revolution/4`
   ("X-89 replaces the destruction it covers ... does not re-pick units to bring the total back to
   6") arrived without a `@pax_ruling` test or a status, so the coverage guard failed. I recorded it
   as `status: todo` with that reason (its `/1`-`/3` neighbours are `todo` too). If T-0239 should
   own the entry, move it there.
3. `tests/test_pax_literal_guard.py`: the module-level expected count for `x89c4` was 3 while the
   file reads 2 (the last module-level declaration was the `declare_partial` this ticket removes,
   and T-0226 had already moved one). Lowered to 2 with a comment; `test_allowlist_has_no_stale_entries`
   passes.
4. PAX Seethe captures instead of destroying, so `firmament.py`'s two official sites are dead code
   in a PAX game. I routed and tested them anyway (the ticket names them); if the orchestrator would
   rather leave them untouched, the routing is harmless either way.
5. `destruction.destroy(..., exact=...)` also survives the `queue=True` chain (the queue stores the
   four state groups). No site uses both today; a future site can.
6. Outside combat, a paused Direct Hit's removal runs in `resume` without `state.destroyed_by`; the
   kill-objective fallback then reads the open Space Cannon window's roller (the same player), so the
   observable result is unchanged. In combat the fallback reads the attacker/defender as before.

### Follow-up - T-0239 review findings 5 and 6

`src/core/destruction.py` only.

- **Finding 5 - one effect per queue.** The pause now records an effect key (`EFFECT_KEY = "_effect"`,
  `wait_effect(paused)`), and `destroy(..., effect=...)` refuses to queue onto a pause of another
  effect: `queue=True` with a different key, or with no key at all, raises the same
  `ValueError("Another destruction is already waiting for its owner's answer.")` as an ordinary
  unrelated pause. Every call of one multi-step effect passes the key, so the first pause is
  joinable too:
  - `agendas_common.destroy_ground(..., effect=)` threads it through,
  - Ixthian Artifact neighbour losses: `"agenda:artifact:losses"`,
  - Absol Anti-Intellectual Revolution: `"agenda:absol:revolution"`,
  - Devour World: `"leader:nekro:devour"` (`hooks/factions/nekro.py`, T-0240's own queue).
- **Finding 6 - the drain chains.** `_drain` calls `destroy(..., queue=True, effect=<the item's>)`,
  so a continuation that opens a new pause of the same effect keeps the rest of the queue behind it
  instead of raising; a foreign pause still raises (finding 5). The queued item stores its effect
  key, so the chain survives a save.
- `tests/pax_rulings_status.json`: `C_agendas/anti-intellectual-revolution/4` no longer `todo` - it
  is `covered-by-flow` on `tests/test_pax_agendas_4.py::test_pax_x89_anti_intellectual_revolution_does_not_repick`,
  which gained `@pax_ruling("C_agendas/anti-intellectual-revolution/4")` (T-0239 wrote the test, not
  the marker).

Changed files (follow-up): `src/core/destruction.py`, `src/core/hooks/agendas_common.py`,
`agendas_directives.py`, `agendas_pax_4.py`, `src/core/hooks/factions/nekro.py`;
`tests/test_pax_tech_generic_b.py`, `tests/test_pax_agendas_4.py`, `tests/pax_rulings_status.json`.

New tests (`tests/test_pax_tech_generic_b.py`, the same file as the X-89 suite):

- `test_pax_x89_queue_needs_a_pause_of_the_same_effect` - another key and a missing key both raise,
  the matching key queues and the record's `wait_effect` is the key.
- `test_pax_x89_two_item_chain_survives_a_save_and_drains` - a pause with a two-item `_chain`, a
  `model_dump_json`/`model_validate_json` round trip, then `settle` (the offers dropped): both items
  are applied and both continuations run in order.
- `test_pax_x89_continuation_that_pauses_keeps_the_rest_of_the_queue` - a test continuation
  (`test_chain`) reopens the point for a fourth owner; the third item waits behind that pause and is
  drained after it (previously `ValueError`).
- `test_pax_x89_two_owners_are_asked_one_after_another` (T-0239's) passes the effect key now.

QA (run in this session):

```bash
uv run pytest -q tests/test_pax_tech_generic_b.py tests/test_pax_agendas_0.py \
  tests/test_pax_agendas_1.py tests/test_pax_agendas_4.py tests/test_pax_ruling_coverage.py \
  tests/engine/test_legal_windows.py
# 262 passed
uv run ruff check src/core      # All checks passed!
uv run mypy src/core            # Success: no issues found in 280 source files
# extra, same session: the T-0240 QA block again -> 413 passed; the collision set
# (reactions_combat, pax action cards, agendas 0/1/4, action cards, relics, unit_ops, battle,
#  invasion, agenda_phase, pax literal guard, flow coverage) -> 446 passed, 4 skipped
```

Anti-vacuity (each revert failed, then restored green):

| disabled | test | failing assertion | after restore |
|---|---|---|---|
| the effect comparison (`if not queue:` only) | `test_pax_x89_queue_needs_a_pause_of_the_same_effect` | `:2180` `with pytest.raises(ValueError, ...)` -> `Failed: DID NOT RAISE` | passed |
| `_drain`'s `queue=True` (back to `queue=False`) | `test_pax_x89_continuation_that_pauses_keeps_the_rest_of_the_queue` | `src/core/destruction.py:226` `ValueError: Another destruction is already waiting for its owner's answer.` | passed |
| the queued item's `"effect"` key | `test_pax_x89_two_item_chain_survives_a_save_and_drains` | `:2219` `KeyError: 'effect'` | passed |


### Reviewer round 2 - T-0240 findings 1, 2, 3, 4, 5, 7, 8, 9

Applied on top of the follow-up above. (Finding 6 - the `destruction.py`/`battle.py` work - belongs
to the T-0242 builder; this diff does not touch those two files.)

- **Finding 1 - Saar Armageddon Relay** (`saar.py`): the hero is now `_armageddon_run` +
  `_armageddon_note` + a continuation. Per owner and zone, the planet infantry is ONE
  `destruction.destroy(..., effect="leader:saar:armageddon")` (`queue` semantics via the one
  classification); fighters and the space area go directly; the note is written once, after the
  whole effect, from a `before` snapshot so a unit X-89 kept is not named. Tests:
  `test_armageddon_relay_asks_x89_for_planet_infantry` (accept and decline).
- **Finding 2 - notes after the answer.** `_seethe_status_run` writes its note ONCE, after the
  removal: the head returns when the point pauses and the continuation writes it, using `before`
  from the resume (stored at the pause). The Seethe reveal note names the real count
  ("destroys N unit(s) on X", `lost=` for the feed). Neural Parasite (the Obsidian's PAX technology,
  which shared the old `_destroy_infantry` helper) got the same treatment: a continuation,
  `_PARASITE_O_TAG`, one note naming the real outcome. Tests:
  `test_seethe_status_declined_x89_destroys_the_infantry_once_with_one_note`,
  `test_seethe_status_asks_x89_for_the_one_infantry` (one-note assertion),
  `test_neural_parasite_asks_x89_and_names_the_real_outcome` (accept + decline).
- **Findings 3 and 8 - ONE ground-force classification.** New `ship_roles.ground_types(state,
  player)` = infantry, mechs and the structures that are ground forces (Hel-Titan PDS); it is
  distinct from the existing 3-arg `ground_force_types` (ships that land in one invasion).
  `ship_roles.movable_ground_force_types` delegates to it. `agendas_common.ground_types` is gone -
  `agendas_directives`, `agendas_pax`, `agendas_pax_4`, `agendas_common.ground_counts`,
  `firmament`, `nekro`, `bastion`, `reactions_combat`, `action_cards_units`, `l1z1x` and
  `technologies_pax` all use it. X-89's condition (`_x89_prevention_ready`), clause 1
  (`_x89_ready`, `x89_pax_destroy`) and the point therefore see a Hel-Titan. Tests:
  `test_pax_x89_counts_a_hel_titan_pds_as_a_ground_force` (`@pax_ruling` for the new `[C]` point),
  `test_pax_x89_clause_one_sees_a_hel_titan_pds`.
- **Finding 4 - Hel-Titan destructions.** `action_cards_units.cripple_defenses` routes a Hel-Titan
  PDS through the point (`test_pax_x89_cripple_defenses_asks_x89_for_a_hel_titan`); the L1Z1X
  Assimilate excess (`n - take`, `UnitCause.DESTROYED`) is deferred to the end of the effect and
  asked (`test_assimilate_excess_asks_x89_for_a_hel_titan`); `coexistence.destroy_exposed_structures`
  never treats a Hel-Titan as an exposed structure - it is a ground force and holds the planet
  (`test_a_hel_titan_pds_is_never_an_exposed_structure`); `titans._settle_planet` destroys only
  non-ground structures by construction (its early return covers every structure-ground-force of
  the other players) - documented in the code, no change. Recorded as `[C] .../4` in
  `C_technology.md` (tirules `C_agendas.md`, Compensated Disarmament).
- **Finding 5 - `unit_ops.destroy_intruders`.** Its callers are `place_units` and `transfer_units`
  (inside `unit_ops`) and `sweep_intruders` (after every step), so routing it would put card rules
  into the low layer and would need every production/deploy/move path to honour a pause, while the
  repeated sweep could queue the same arrival loss again. Documented in the function, the
  `C_technology.md` "Implementation gaps" and `R55`/`R57`: this arrival destruction (Sundered) is
  the one documented X-89 gap.
- **Finding 7 - hook name.** The point now reads `cards.action_played/AFTER` for an action card and
  `component.action/AFTER` for a component action (the old line said `COMPONENT_ACTION/AFTER` for
  both).
- **Finding 9 - API flows** (`tests/factions/test_flows_pax_tech.py`):
  `test_pax_x89_devour_world_offer_through_the_api` (`/faction-component/play` + `/offers`),
  `test_pax_x89_alarum_rift_offer_through_the_api` (a full ground combat next to the map's own
  gravity rift - the engine grid is cached for the map, so the flow never moves a rift; it declines
  the clause-1 offer the fight itself readies, then accepts Alarum and the X-89 offer) and
  `test_pax_x89_apollo_offer_through_the_api` (space combat + the hero). Seethe has no PAX flow: the
  PAX plot captures and returns units instead of destroying them, so no PAX route reaches that
  destruction (documented in `C_technology.md`). PAX Direct Hit stays at the core-level test: its
  route needs a live Space Cannon window plus a SUSTAIN DAMAGE record, i.e. a full invasion fixture;
  the offer/answer path itself is the same one four existing X-89 flows already exercise.

QA (this round, same commands as the ticket plus the files touched):

```bash
uv run pytest -q tests/test_pax_tech_generic_b.py tests/factions/test_flows_pax_tech.py \
  tests/factions/test_firmament.py tests/factions/test_nekro.py tests/factions/test_ralnel.py \
  tests/factions/test_saar.py tests/factions/test_bastion.py tests/test_activity.py \
  tests/test_pax_ruling_coverage.py tests/test_tickets.py
# 422 passed (one earlier run of the same command failed test_apollo_rolls_for_every_rival_unit;
#  it passes alone, with the file and on the next run - transient, not reproducible)
uv run pytest -q tests/engine/test_legal_windows.py       # 43 passed
uv run python -m src.audit                                # Wynik: OK
uv run ruff check src/core                                # All checks passed!
uv run mypy src/core                                      # Success: no issues found (280 files)
# extra: tests/test_coexistence.py tests/factions/test_l1z1x.py tests/factions/test_titans.py
#        -> 109 passed; tests/factions/test_flows_firmament.py/_ralnel/_bastion/_saar/_nekro +
#        test_action_cards + test_pax_action_cards + test_unit_ops + literal guard + flow coverage
#        -> 296 passed, 4 skipped; tests/test_invasion.py test_battle.py test_pax_agendas_0/1/4
#        rulings_general/test_rulings_agendas.py test_reactions_combat.py -> 284 passed
```

Changed files (this round): `src/core/ship_roles.py`, `src/core/coexistence.py`,
`src/core/unit_ops.py` (docstring only), `src/core/hooks/technologies_pax.py`,
`action_cards_units.py`, `firmament.py`, `nekro.py`, `saar.py`, `l1z1x.py`, `agendas_common.py`,
`agendas_directives.py`, `agendas_pax.py`, `agendas_pax_4.py`, `factions/titans.py` (comment),
`reactions_combat.py` (classification only); tests `test_pax_tech_generic_b.py`,
`test_flows_pax_tech.py`, `test_firmament.py`, `test_saar.py`, `test_l1z1x.py`,
`test_coexistence.py`; docs `C_technology.md`, `R55.md`, `R57.md`. Not touched:
`src/core/destruction.py`, `src/core/battle.py` (T-0242).

Anti-vacuity (each revert failed, then restored green):

| disabled | test | failing assertion | after restore |
|---|---|---|---|
| Armageddon: planet infantry removed directly | `test_armageddon_relay_asks_x89_for_planet_infantry` | `tests/factions/test_saar.py:715` `IndexError` (no offer) | passed |
| Seethe status: the note written while the offer waits | `test_seethe_status_declined_x89_destroys_the_infantry_once_with_one_note` | `tests/factions/test_firmament.py:515` `AssertionError: no note before the answer` | passed |
| `_x89_prevention_ready` back to `_GROUND` | `test_pax_x89_counts_a_hel_titan_pds_as_a_ground_force` | `:1813` `assert False` (`destroy` returned False) | passed |
| `_x89_ready` back to `_GROUND` | `test_pax_x89_clause_one_sees_a_hel_titan_pds` | `:1841` `StopIteration` (no clause-1 offer) | passed |
| Cripple Defenses: PDS removed directly | `test_pax_x89_cripple_defenses_asks_x89_for_a_hel_titan` | `:1861` `StopIteration` | passed |
| Neural Parasite: note written at the head | `test_neural_parasite_asks_x89_and_names_the_real_outcome` | `tests/factions/test_firmament.py:669` `assert 2 == 1` (two notes) | passed |
| Assimilate: the excess removed directly | `test_assimilate_excess_asks_x89_for_a_hel_titan` | `tests/factions/test_l1z1x.py:212` `StopIteration` | passed |
| the Hel-Titan filter in `destroy_exposed_structures` | `test_a_hel_titan_pds_is_never_an_exposed_structure` | `tests/test_coexistence.py:239` `assert {'pds': 1} is None` | passed |
| Devour: ground forces removed directly | `test_pax_x89_devour_world_offer_through_the_api` | `tests/factions/test_flows_pax_tech.py:429` `assert flow.has_offer(...)` -> `False` | passed |

The Alarum and Apollo flows depend on the same site code whose reverts are recorded for their
unit-level tests (the Alarum `destroy` call and the Apollo ground branch); this round they were run
green but not re-reverted.
