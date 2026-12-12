---
id: T-0393
title: PAX rulings W3-UN-2: C_units prototype-war-sun-ii ... valkyrie-exoskeleton get tests (40 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_units.md`, headings `prototype-war-sun-ii` ... `valkyrie-exoskeleton`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 40 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-UN-2 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_units/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_units.md` and the card text in `assets/data/**`;
  look for a test that already asserts EVERY clause (about 17 % are expected to exist under another name -
  body-check before citing, never cite a near miss); otherwise write the smallest test through the real core
  path on the PAX content set (`variants.PAX`). An official-set proof alone is not enough for a PAX point.
- No engine path to prove: propose `not-engine` with a reason in `## Result`.
- A test that fails because the code is wrong: fix the code only if the fix is local to that component's hook
  and the rule text is unambiguous (name the file in `## Result`); otherwise mark the test
  `xfail(strict=True, reason=...)` and list it under `### Findings` for the director. Never weaken an assertion.
- `tests/pax_rulings_status.json` is shared by 33 tickets: do NOT edit it. List every point you proved
  (id -> test) in `## Result`; the orchestrator deletes those `todo` entries at commit time, then runs the guard.
- Depends on: -.

## Steps

1. `tests/test_pax_mechs_breakthroughs.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_mechs_breakthroughs.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_mechs_breakthroughs.py
uv run mypy tests/test_pax_mechs_breakthroughs.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Scope kept: only `tests/test_pax_mechs_breakthroughs.py` (+ this ticket). No production code changed,
so no local fix was needed; the one place the code and the ruling text disagree (Direct Hit,
`### Findings`) is an `xfail(strict=True)` test, not a code edit. Recount at start: exactly 40
`todo` points in the range; 39 now carry a body-checked `@pax_ruling` in
`tests/test_pax_mechs_breakthroughs.py`, 1 is proposed `not-engine` below.
`tests/pax_rulings_status.json` was NOT edited (list for the orchestrator: delete the 39 `todo`
entries named by a test in the table; set `C_units/reclaimer/1` to `not-engine` with the proposed
reason). **Reviewer override (attempt 2): the `todo` entries for `C_units/moll-terminus/6` and
`C_units/valkyrie-exoskeleton/3` STAY in the status file** (orchestrator keeps them) — only the
other 37 marked entries are deleted; the two Direct Hit points stay visible as `todo` next to
their `xfail(strict=True)` test until the director decides the finding.

| point id | test | new/existing | notes |
|---|---|---|---|
| C_units/prototype-war-sun-ii/1 | test_pax_muaat_may_produce_war_sun_without_prototype_war_sun_ii | new | variant has no required tech + production validates; Sol contrast refuses |
| C_units/prototype-war-sun-ii/2 | test_pax_prototype_war_sun_strips_shield_but_magen_still_fires | new | shield present-but-dead in PAX, works without the war sun / officially; `md` Magen still fires (see Findings on Ω) |
| C_units/prototype-war-sun-ii/3 | test_pax_supernova_blocks_entry_and_passage_but_not_activation_or_leaving | new | enter/through blocked for Sol, activation and move-out allowed, on the unit-created anomaly |
| C_units/prototype-war-sun-ii/4 | test_pax_supernova_leaves_units_already_there_unharmed | new | ships/ground forces unchanged when the system becomes a supernova |
| C_units/prototype-war-sun-ii/5 | test_pax_supernova_choice_needs_flagship_not_mecatol_not_supernova | new | only the flagship system offered; home/Mecatol picks raise |
| C_units/prototype-war-sun-ii/7 | test_pax_war_sun_sustain_hit_opens_the_supernova_offer + test_pax_war_sun_destroyed_hit_opens_the_supernova_offer | new (pair) | both hit assignments open the offer; sustain keeps the war sun, plain destruction kills it (real assign path) |
| C_units/prototype-war-sun-ii/8 | test_pax_war_sun_destroyed_by_an_effect_opens_no_supernova_offer | new | `remove_units(DESTROYED)` without a hit assignment opens nothing |
| C_units/prototype-war-sun-ii/9 | test_pax_supernova_stays_when_the_flagship_leaves | new | effect data is position-based; survives the flagship leaving |
| C_units/prototype-war-sun-ii/10 | test_pax_supernova_leaves_units_already_there_unharmed | new (shared) | same body as /4 (unharmed = only movement stops) |
| C_units/ember-colossus/1 | test_pax_ember_colossus_each_colossus_in_or_adjacent_places_one | new | one Colossus in-system + one adjacent, one infantry each, both content sets |
| C_units/ember-colossus/2 | test_pax_ember_colossus_nucleus_counts_for_an_adjacent_mech | new | real `planets_legendary.nucleus` path; adjacent mech places |
| C_units/ember-colossus/3 | test_ember_colossus_flagship_ability | existing (+decorator) | body already asserted Inferno ACTION ran and placed the infantry (PAX only) |
| C_units/ember-colossus/4 | test_pax_ember_colossus_two_uses_place_two_infantry | new | two STAR FORGE uses (budget reset between = later turn), 2 infantry |
| C_units/letani-behemoth/1 | test_letani_is_a_structure_and_a_ground_force | existing (extended) | added `ship_roles.ground_types` contains mech |
| C_units/letani-behemoth/2 | test_pax_letani_forbidden_for_every_space_dock_producer | new | `forbidden_types` for `spacedock` + `plenaryorbital`; own `mech` producer still produces; official contrast |
| C_units/letani-behemoth/3 | test_letani_is_a_structure_and_a_ground_force | existing (extended) | added Build Defenses progress == 1 (dock only) beside the structure+ground-force asserts |
| C_units/letani-behemoth/4 | test_letani_is_a_structure_and_a_ground_force | existing (+decorator) | body already asserted not capturable (PAX), other players' mechs still capturable |
| C_units/letani-behemoth/5 | test_letani_cannot_be_transported_off_a_planet | existing (extended) | pickup + route preview already asserted; added retreat-load exclusion |
| C_units/letani-behemoth/6 | test_pax_letani_production_two_follows_the_ordinary_rules | new | lone Letani = PRODUCTION 2 producer; 2 produced, 3 refused |
| C_units/moll-terminus/1 | test_pax_moll_on_the_planet_denies_sustain_against_space_cannon | new | real Space Cannon Defense assignment refuses mech sustain |
| C_units/moll-terminus/2 | test_moll_terminus_denies_sustain_damage_in_the_whole_system + test_moll_terminus_in_space_denies_sustain_damage_in_the_system | existing (pair, +decorators) | first proves every-planet reach, second the space-area Moll; together the whole point |
| C_units/moll-terminus/3 | test_pax_moll_each_qualifying_planet_gains_two_trade_goods | new | two planets, structure each: TG 4 (official 0) |
| C_units/moll-terminus/4 | test_moll_terminus_counts_a_letani_destroyed_in_ground_combat | existing (+decorator) | body already complete |
| C_units/moll-terminus/5 | test_pax_moll_each_qualifying_planet_gains_two_trade_goods | new (shared) | proves the separateness (2 gains/notes); Pillage clause: see Findings |
| C_units/moll-terminus/6 | test_pax_mech_is_not_a_direct_hit_target | new, `xfail(strict=True)` | see Findings (conflicts with the PAX Direct Hit card text) |
| C_units/moyin-s-ashes/1 | test_pax_moyin_deploy_places_only_from_reinforcements | new | 4 on board ⇒ options are infantry-only; destroyed-in-combat piece reappears in a later combat's options |
| C_units/moyin-s-ashes/2 | test_pax_moyin_influence_may_be_paid_by_exhausting_a_planet | new | pays with `planets=["vefutii"]`, TG untouched, planet exhausted, both content sets |
| C_units/moyin-s-ashes/3 | test_moyin_ashes_costs_one_less_on_its_planet + test_moyin_ashes_discount_needs_the_mech_on_the_planet | existing (pair, +decorators) | discount with the mech on the planet, none without it |
| C_units/moyin-s-ashes/4 | test_moyin_ashes_deploy_mech_for_mech | existing (+decorator) | body already complete (opponent with only a mech) |
| C_units/moyin-s-ashes/5 | test_pax_moyin_discount_is_one_in_total_however_many_mechs | new | 2 Ashes on the planet: still cost 1, not 0 |
| C_units/moyin-s-ashes/6 | test_moyin_ashes_deploy_mech_for_infantry + test_moyin_ashes_deploy_mech_for_mech | existing (pair, +decorators) | totals 2 and 3 both include the -1 on base + additional |
| C_units/reclaimer/1 | — (proposed `not-engine`) | proposal | see below |
| C_units/reclaimer/2 | test_pax_reclaimer_several_reclaimers_each_may_place_infantry | new | two choice keys, two infantry (official: two PDS) |
| C_units/reclaimer/3 | test_pax_reclaimer_infantry_is_not_bound_by_the_structure_limits | new | dock present ⇒ no `spacedock` option for structures, infantry still offered and placed |
| C_units/valkyrie-exoskeleton/1 | test_valkyrie_hit_after_sustain_damage | existing (extended) | preset 2 pending roll hits; sustain makes 3 (added to the roll step's hits) |
| C_units/valkyrie-exoskeleton/2 | test_valkyrie_hit_after_sustain_damage | existing (+decorator) | same body: sustain mandatorily produces the hit |
| C_units/valkyrie-exoskeleton/3 | test_pax_mech_is_not_a_direct_hit_target | new, `xfail(strict=True)` | shared with moll-terminus/6; see Findings |
| C_units/valkyrie-exoskeleton/4 | test_valkyrie_does_not_count_against_capacity_after_space_combat | existing (extended) | added the production-step close beside the invasion-step and no-ships closes |
| C_units/valkyrie-exoskeleton/5 | test_valkyrie_hit_when_destroyed (during assignment) + test_pax_valkyrie_destroyed_outside_hit_assignment_produces_no_hit (ROLL step / outside combat) | existing + new | positive and negative halves |
| C_units/valkyrie-exoskeleton/6 | test_pax_valkyrie_bonus_is_one_infantry_for_several_valkyries | new | 2 Valkyries + 2 infantry: bonus sum still 1 (official 0) |

### not-engine proposal

- `C_units/reclaimer/1` ("All official rulings apply unchanged"): a blanket carry-over with no
  single engine path of its own. Its concrete official content (Hope's End timing, after-Production
  placement, per-Reclaimer structure choices within the planet limit, mech-only-at-end) is already
  proven for the official card under `F_winnu/reclaimer/1..4`
  (`tests/factions/test_rulings_winnu.py`, `tests/test_rulings_audit.py`), and the PAX-specific
  deltas are points 2-3 above. Proposed status entry:
  `{"status": "not-engine", "reason": "blanket carry-over of F_winnu/reclaimer/1-4 (proven officially); the PAX deltas are reclaimer/2-3, tested in test_pax_mechs_breakthroughs"}`.

### Findings

- **Direct Hit vs mechs (moll-terminus/6, valkyrie-exoskeleton/3) — ruling text conflicts with the
  PAX card.** Both points say a mech cannot be destroyed by Direct Hit "as it is not a ship"
  (official tirules). In a PAX game the Direct Hit text is "Destroy that unit"
  (`assets/data/action_cards/black_spectrum.json`) and the engine deliberately records a ground
  force's SUSTAIN DAMAGE for it (`battle._pax_direct_hit_ground_forces`, R67 §67.8 point 7);
  existing PAX tests assert a sustained mech IS destroyed by PAX Direct Hit
  (`tests/test_pax_action_cards.py`, `tests/factions/test_flows_absol.py`). Per the C_units
  authority order (PAX card text first) the code follows the card, so I did not "fix" the code:
  `test_pax_mech_is_not_a_direct_hit_target` asserts the points as written and is
  `xfail(strict=True)` (fails today: `sustained_ships == [{'base_type': 'mech', ...}]`).
  Director decision needed: amend/delete these two [A] points for PAX (recommended reading), or
  rule that mechs are exempt from the PAX card too (then it is a core fix in
  `battle.py`/`reactions_combat.py`, outside this ticket's allowed files).
- **moll-terminus/5 Pillage clause cannot literally happen.** "The Mentak player may use Pillage
  for each one" — Pillage targets a *neighbor* who gains trade goods
  (`hooks/factions/mentak.py: pillage_reason` rejects the self target), and the Moll gainer is the
  Mentak player himself. The provable, intended content — each planet's gain is separate, not one
  combined gain — is tested (2 gains, 2 Activity notes). Recommend the director reword the point
  to the separateness claim.
- **prototype-war-sun-ii/2 and the Ω versions.** Magen Defense Grid Ω (`md_c1`) and the base card
  (`md_base`) are superseded (`declare_superseded` in `technologies_combat.py`); only `md` is in
  play (ΩΩ officially, the PAX rewrite in PAX), and it is structure-based, so the test proves the
  shield strip plus `md` still firing. If the director wants Ω literally, it has no engine path.

### Anti-vacuity

No production code was changed (test-only ticket), so the check mutates the test side and the
xfail side, using only the edit tool on this ticket's file, then restores:

- `test_pax_moll_each_qualifying_planet_gains_two_trade_goods`: temporarily changed the PAX
  expectation `trade_goods == 4` to `== 99` → FAILED
  (`AssertionError: 2 trade goods per planet`, `tests/test_pax_mechs_breakthroughs.py:2090` in
  `pax()`); restored to `== 4` → passed (see QA run below). The differential `_case` halves give
  the same signal structurally: every new `_case` PAX branch asserts values the official branch
  contradicts (e.g. TG 4 vs 0, infantry 2 vs PDS), so the assertions bind to the PAX behaviour.
- `test_pax_mech_is_not_a_direct_hit_target` (xfail): with `--runxfail` it fails at
  `assert "mech" not in targets` → `AssertionError: assert 'mech' not in ['mech']`
  (`tests/test_pax_mechs_breakthroughs.py:2119`), i.e. the current code really does make the mech
  a target; under the normal run it reports `xfailed` as intended.

### QA

- `uv run pytest -q tests/test_pax_mechs_breakthroughs.py tests/test_pax_ruling_coverage.py` →
  **75 passed, 1 xfailed** (final run this session; the guard is green already because the marked
  points satisfy it alongside the still-present `todo` entries — the orchestrator's status edit
  only deletes those entries).
- `uv run ruff check tests/test_pax_mechs_breakthroughs.py` → **no issues** (after shortening
  8 over-length lines in the new section).
- `uv run mypy tests/test_pax_mechs_breakthroughs.py` → **no issues**.
- Skipped: full-suite runs (not in the ticket's QA; scope is this one file). One mid-session
  `NameError` in `src/core/hooks/technologies_pax.py` from a parallel builder's in-flight rename
  (`POINT_COMBAT_BONUS_DICE`) resolved itself before the final runs; not this ticket's file.

Changed files: `tests/test_pax_mechs_breakthroughs.py`, this ticket.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed (status stays `review`, no commit, same two files):

1. **prototype-war-sun-ii/7 sustain half now drives the real assignment path.**
   `test_pax_war_sun_sustain_hit_opens_the_supernova_offer` no longer fires
   `UNIT_SUSTAIN_DAMAGE` by hand (which could not fail if assignment broke): it mirrors the
   destroyed half — undamaged war sun, `battle._open_assign`, then
   `battle.assign_combat_hits(..., sustain={"warsun": 1})` — and asserts the war sun survives
   with `damage.damaged_count(...) == 1`, `pending_hits` for p1 cleared to 0 (hit cancelled),
   the offer open, and the supernova placed on accept. Anti-vacuity: temporarily mutated the
   damaged expectation to `== 0` → FAILED (`AssertionError: assert 1 == 0`,
   `tests/test_pax_mechs_breakthroughs.py:1799`); restored to `== 1` → green (QA below).
2. **Status-file instruction overridden** (see the note at the top of `## Result`): the
   `todo` entries for `C_units/moll-terminus/6` and `C_units/valkyrie-exoskeleton/3` STAY;
   the orchestrator deletes only the other 37 marked entries and sets `reclaimer/1`.
3. Cheap nits applied:
   - prototype-war-sun-ii/3: the enter/through halves now assert the full `can_move` reasons
     (`"The active system cannot be entered (R6)."` and
     `"The route passes through system 102, which blocks movement (R4/R6)."`) instead of only
     the boolean; the exact `entry_blocked` reason was already asserted.
   - valkyrie-exoskeleton/1+2: kept the event-firing convention, added a docstring noting it
     proves hit production/addition but not sustain-consumption accounting (battle's own tests).

QA (attempt 2, real runs): `uv run pytest -q tests/test_pax_mechs_breakthroughs.py
tests/test_pax_ruling_coverage.py` → **75 passed, 1 xfailed** (unchanged counts);
`uv run ruff check tests/test_pax_mechs_breakthroughs.py` → no issues;
`uv run mypy tests/test_pax_mechs_breakthroughs.py` → no issues.
