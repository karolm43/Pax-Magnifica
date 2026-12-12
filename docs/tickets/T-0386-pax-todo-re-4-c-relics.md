---
id: T-0386
title: PAX rulings W3-RE-4: C_relics tyrant-s-lament ... the-triad get tests (29 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_relics.md`, headings `tyrant-s-lament` ... `the-triad`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 29 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-RE-4 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `C_relics/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/C_relics.md` and the card text in `assets/data/**`;
  look for a test that already asserts EVERY clause (about 17 % are expected to exist under another name -
  body-check before citing, never cite a near miss); otherwise write the smallest test through the real core
  path on the PAX content set (`variants.PAX`). An official-set proof alone is not enough for a PAX point.
- No engine path to prove: propose `not-engine` with a reason in `## Result`.
- A test that fails because the code is wrong: fix the code only if the fix is local to that component's hook
  and the rule text is unambiguous (name the file in `## Result`); otherwise mark the test
  `xfail(strict=True, reason=...)` and list it under `### Findings` for the director. Never weaken an assertion.
- `tests/pax_rulings_status.json` is shared by 33 tickets: do NOT edit it. List every point you proved
  (id -> test) in `## Result`; the orchestrator deletes those `todo` entries at commit time, then runs the guard.
- Depends on: never parallel with T-0360 (same file).

## Steps

1. `tests/test_relics.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_relics.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_relics.py
uv run mypy tests/test_relics.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount first: 29 `todo` points in the range `tyrant-s-lament` … `the-triad` (17 Tyrant, 1 Book,
1 Circlet, 2 Armaments, 2 Shielding, 2 Neuraloop, 2 Silver Flame, 2 Triad; The Forgotten had none
left). 26 points are now cited by body-checked `@pax_ruling` tests in `tests/test_relics.py`;
the other 3 are proposed `covered-by-flow` below. No production code was changed, so there are no
local fixes and no new xfails (T-0360's Quantumcore ruling-2 `xfail(strict=True)` is untouched).

| point id | test | new/existing | notes |
|---|---|---|---|
| C_relics/tyrant-s-lament/1 | tests.test_relics::test_tyrant_cannot_is_absolute_against_action_cards | new | immunity from both players, Direct Hit, Lucky Shot exclusion, card-hit assignment refused |
| C_relics/tyrant-s-lament/2 | tests.test_relics::test_tyrant_immunity_covers_targets_hits_and_card_eligibility | new | target (Lucky Shot), eligibility (Direct Hit, Waylay), card-made hits (Reflective Shielding) |
| C_relics/tyrant-s-lament/3 | tests.test_relics::test_tyrant_ignores_every_anomaly_including_scars | new | supernova enter/cross/pass-through, asteroid field, nebula move value, gravity rift (no bonus/roll), entropic scar sustain |
| C_relics/tyrant-s-lament/4 | tests.test_relics::test_owner_abilities_and_technologies_skip_the_tyrant | new | OWNER_UNIT_SOURCES = {faction, technology}; Gravity Drive skipped, own roll modifier skipped, lasting effect applies, plots refused from every player |
| C_relics/tyrant-s-lament/5 | tests.test_relics::test_tyrant_is_an_untyped_ship_never_a_flagship | new | own base type + is_ship, Engineer a Marvel 0 (flagship control 1), counts in space_ships |
| C_relics/tyrant-s-lament/6 | (covered-by-flow proposal below) | existing | — |
| C_relics/tyrant-s-lament/7 | (covered-by-flow proposal below) | existing | — |
| C_relics/tyrant-s-lament/8 | tests.test_relics::test_opponent_assault_cannon_may_destroy_the_tyrant | new | opponent's Assault Cannon inputs include the Tyrant; choosing it destroys it and purges the card |
| C_relics/tyrant-s-lament/9 | tests.test_relics::test_ixthian_artifact_destroys_the_tyrant_too | new | agenda disaster path (resume) destroys it in the Mecatol system |
| C_relics/tyrant-s-lament/10 | tests.test_relics::test_wormhole_research_and_nexus_sovereignty_destroy_the_tyrant | new | `_destroy_plan` and `nexus_destroy` both destroy it, card purged |
| C_relics/tyrant-s-lament/11 | tests.test_relics::test_dimensional_anchor_capture_takes_the_tyrant_and_purges_its_card | new | `capture.from_board` (the Anchor's central path): captured on p2's sheet, card purged |
| C_relics/tyrant-s-lament/12 | tests.test_relics::test_devour_captures_a_destroyed_tyrant_and_the_card_is_purged_anyway | new | Cabal Devour in combat captures it; card purged anyway |
| C_relics/tyrant-s-lament/13 | tests.test_relics::test_purging_a_relic_unit_card_removes_the_unit_for_any_effect | new | also cites neuraloop/2 (below) |
| C_relics/tyrant-s-lament/14 | tests.test_relics::test_tyrant_deploy_is_offered_once_only_before_it_is_on_the_board | new | TURN END offer once; no second offer after deployment |
| C_relics/tyrant-s-lament/15 | (covered-by-flow proposal below) | existing | — |
| C_relics/tyrant-s-lament/16 | tests.test_relics::test_tyrant_counts_against_the_fleet_pool_and_blocks_movement | new | `counts_toward_pool`, fleet excess at pool 0, rival route through its system refused |
| C_relics/tyrant-s-lament/17 | tests.test_relics::test_plenary_fleet_exemption_can_cover_the_tyrant | new | fleet report pool +2 in the Orbital's system (Tyrant + destroyer), unchanged elsewhere |
| C_relics/book-of-latvinia/1 | tests.test_relics::test_pax_book_official_rulings_apply_unchanged | new | PAX rerun: no-prereq-only inputs, prereq gain refused, Nekro 6 tokens/0 techs via Propagation offers, both ACTION outcomes purge, mandatory point |
| C_relics/circlet-of-the-void/1 | tests.test_relics::test_pax_circlet_official_rulings_apply_unchanged | new | PAX rerun with the card exhausted: supernova/asteroid/nebula through+into, nebula move value, rift bonus without roll |
| C_relics/metali-void-armaments/1 | tests.test_relics::test_armaments_pax_keeps_the_official_anti_fighter_barrage | existing (decorated) | PAX and official AFB grants both `{"6:3"}` (the official section of tirules C_relics is empty; the AFB clause is the official ruling) |
| C_relics/metali-void-armaments/2 | tests.test_relics::test_pax_armaments_afb_hits_fighters_only_and_waylay_skips_the_tyrant | new | `_afb_hit_split`: fighters-only + surplus lost; Waylay card hits still exclude the Tyrant (`required_hits`) |
| C_relics/metali-void-shielding/1 | tests.test_relics::test_pax_shielding_official_rulings_apply_unchanged | new | PAX rerun: grant counts per assignment (AFB + combat), granted sustain leaves the Direct Hit/Reflective record, Raid Formation ignores the grant |
| C_relics/metali-void-shielding/2 | tests.test_relics::test_pax_shielding_adds_nothing_to_the_tyrant | new | Tyrant sustain True/granted 0, destroyer granted 1, 3 hits need 3 (not 4), double sustain refused |
| C_relics/neuraloop/1 | tests.test_relics::test_pax_neuraloop_official_rulings_apply_unchanged | new | PAX rerun: Dominus purge ability not resolved, Shard −1 VP, attached Nano-Forge purge drops +2/+2 and legend |
| C_relics/neuraloop/2 | tests.test_relics::test_purging_a_relic_unit_card_removes_the_unit_for_any_effect | new | Neuraloop purging the Tyrant card and the central purge of the Plenary card both remove the unit |
| C_relics/the-silver-flame/1 | tests.test_relics::test_pax_silver_flame_official_rulings_apply_unchanged | new | PAX rerun: roll 10 (dice [10]) wins + Fracture; failure still enters Fracture; Saar keeps public scoring, Sol does not |
| C_relics/the-silver-flame/2 | tests.test_relics::test_pax_silver_flame_failure_removes_relic_units_in_the_home_system | new | Tyrant + Plenary in the purged home system: both units gone with the tile, both cards purged |
| C_relics/the-triad/1 | tests.test_relics::test_pax_triad_official_rulings_apply_unchanged | new | PAX rerun: not a planet/not electable, votes at 3, agenda-phase readying, unknown fragment = 4th type (6→7), Maw leaves it ready, Saar Scavenge pays nothing |
| C_relics/the-triad/2 | tests.test_relics::test_pax_triad_and_syncretone_may_both_be_exhausted_to_vote | new | both pseudo-planets in `vote_sources` (5 and 2); both exhausted to vote and both spent |

### Covered-by-flow proposals (orchestrator: replace the `todo` entries)

- `C_relics/tyrant-s-lament/6` → `covered-by-flow`, test
  `tests.factions.test_flows_firmament::test_pax_assail_cannot_name_the_tyrants_lament`,
  reason: "T-0386 body-check: the flow scenario asserts the Tyrant type is never offered by
  Assail (plots count as faction abilities; the untyped ship has no type to choose) and the
  Tyrant survives; the unit-level twin is test_pax_relic_immunity::test_assail_does_not_offer_the_tyrant_type".
- `C_relics/tyrant-s-lament/7` → `covered-by-flow`, test
  `tests.test_pax_relic_immunity::test_siphon_cannot_take_a_relic_unit_card`,
  reason: "T-0386 body-check: Siphon's offered relics exclude the Tyrant's Lament card
  (plots count as faction abilities) and accepting it for that card is refused, while an
  ordinary relic (Quantumcore) is taken".
- `C_relics/tyrant-s-lament/15` → `covered-by-flow`, test
  `tests.test_pax_relic_immunity::test_scuttle_cannot_pick_the_tyrant`,
  reason: "T-0386 body-check: the owner's own Scuttle inputs exclude the Tyrant and playing
  Scuttle on it raises ValueError (the immunity has no owner exception)".

Labelling note (attempt 2): the /7 and /15 refs above are unit tests in
`tests/test_pax_relic_immunity.py`, not flow scenarios in `tests/factions/test_flows_*.py` —
the guard accepts any resolvable test for `covered-by-flow`, so the status value works, but
the label is a misnomer for those two rows (only /6 names a true flow test). Rename the
status or accept as-is at commit time; no test change is needed either way.

### Findings

None. No point failed against the current code, so no local fix and no new `xfail` was needed.
One observation while writing Shielding/1: under PAX the destroyed carrier pauses for the
Shielding purge offer before the sustained record lands (the test declines that offer) - that
is the PAX clause working as written, not a bug.

### Anti-vacuity

No production behaviour was changed (tests only, plus one decoration), so there is no
production hunk to revert; the shared tree's production files were not touched. Instead, three
representative new assertions were inverted in `tests/test_relics.py` (my own file), run red,
and restored green:

- `test_tyrant_cannot_is_absolute_against_action_cards`: `required_hits == 1` flipped to
  `== 2` → FAIL `assert 1 == 2` (line 2710); restored.
- `test_pax_triad_and_syncretone_may_both_be_exhausted_to_vote`: Triad value `5` flipped to
  `6` → FAIL `{'relic:thetriad': 5} != {'relic:thetriad': 6}` (line 3589); restored.
- `test_pax_silver_flame_official_rulings_apply_unchanged`: table-roll dice `[10]` flipped to
  `[4]` → FAIL `10 != 4` (line 3492); restored.

### QA

- `uv run pytest -q tests/test_relics.py tests/test_pax_ruling_coverage.py` →
  **134 passed, 1 xfailed** (the xfail is T-0360's pre-existing Quantumcore ruling-2 test).
  The guard is green already: cited points resolve via `@pax_ruling` and the three
  covered-by-flow candidates still carry their (todo) status entries until the orchestrator
  rewrites them.
- `uv run ruff check tests/test_relics.py` → no issues.
- `uv run mypy tests/test_relics.py` → no issues.
- Skipped: none of the ticket's QA commands. Full-suite runs were not in the ticket QA.

Changed files: `tests/test_relics.py` (new T-0386 section + one `@pax_ruling` decoration +
`HexGrid` import), this ticket. `tests/pax_rulings_status.json` untouched, as instructed.

### Attempt 2

Reviewer SHOULD_FIX addressed by rewriting, not by dropping the citation:
`test_pax_shielding_official_rulings_apply_unchanged` no longer calls pure `plan_losses`
twice with identical args. It now plays one real round on the PAX set: Waylay turns p2's
Destroyer I AFB into card hits (`card_hits == {"p1": 2}`), p1 assigns them with the granted
sustain (sustained record + damaged carrier asserted), then the same round's combat roll is
assigned with the granted sustain a second time (grant present in `side_units`, sustain
accepted, round still 1) — so `metali-void-shielding/1` ("may use for both AFB and combat
rolls", tirules C_relics:70) is asserted through both real paths. Anti-vacuity: the
`card_hits` assertion was temporarily inverted to `{"p1": 99}` -> FAIL
(`assert {'p1': 2} == {'p1': 99}`), then restored green.
Nekro clause (tirules C_relics:72, Alastor ground forces damaged via Shielding):
**explicitly deferred** — the PAX point 1 text names only Direct Hit / Reflective Shielding /
Waylay / Argent, and the Alastor space-area participation choice is F_nekro machinery (a
probe confirmed infantry in space does not enter `side_units` without that choice); it is
not claimed here.
NITs: the Waylay half of `test_pax_armaments_afb_hits_fighters_only_and_waylay_skips_the_tyrant`
now asserts Tyrant ineligibility directly (`unit_immunity.immune_to_action_card` True for the
Tyrant, False for the fighter — the predicate `required_hits` filters on), not only
`required_hits`/`card_hits > 0`; the circlet row ref above is corrected to
`tests.test_relics::test_pax_circlet_official_rulings_apply_unchanged`; and the labelling
note for the tyrant/7 and /15 unit-test refs was added under the covered-by-flow proposals.
QA attempt 2: `uv run pytest -q tests/test_relics.py tests/test_pax_ruling_coverage.py` ->
134 passed, 1 xfailed (T-0360's, untouched); `ruff check` and `mypy` on
`tests/test_relics.py` clean. Scope respected: only `tests/test_relics.py` and this ticket.
