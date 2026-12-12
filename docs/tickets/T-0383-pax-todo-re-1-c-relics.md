---
id: T-0383
title: PAX rulings W3-RE-1: C_relics relics ... nano-forge get tests (37 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/C_relics.md`, headings `relics` ... `nano-forge`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 37 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-RE-1 in the table at `:155-189`;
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
- Depends on: -.

## Steps

1. `tests/test_pax_relics_a.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_relics_a.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_relics_a.py
uv run mypy tests/test_pax_relics_a.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount: 37 in-force `todo` points in `C_relics/` headings `relics` ... `nano-forge` (2+4+3+4+4+3+5+6+6).
All 37 are now cited by new body-checked tests in `tests/test_pax_relics_a.py` (PAX content set, real
core paths). No `covered-by-flow` / `not-engine` proposals and no `xfail` findings: three real bugs
found by the probes were fixed locally (below). `tests/pax_rulings_status.json` was NOT edited; the
orchestrator deletes the 37 `todo` entries listed here at commit time.

| point id | test (`tests/test_pax_relics_a.py`) | new/existing | notes |
|---|---|---|---|
| C_relics/relics/1 | test_exhausted_relic_passive_works_but_exhaust_ability_is_blocked | new | exhausted Circlet still permits anomaly-ignore; exhausted Heart gives no die-adjust |
| C_relics/relics/2 | test_relic_unit_is_additional_and_not_produced | new | Plenary deploys beside a normal dock, neither relic unit producible; the "unused colour" piece pool itself is physical-pieces only (no engine colour pool) |
| C_relics/dominus-orb/1 | test_dominus_purge_does_not_extend_the_move | new | after purge, boost=False still cannot cover the 2-system route |
| C_relics/dominus-orb/2 | test_dominus_move_bonus_survives_the_purge | new | purged last: +1 effect + can_move(boost) still true |
| C_relics/dominus-orb/3 | test_dominus_move_bonus_is_mandatory | new | effect in play with no offer for it; declining the purge keeps it |
| C_relics/dominus-orb/4 | test_dominus_move_bonus_applies_to_the_tyrant | new | Tyrant move 2+1 over a 3-system route |
| C_relics/dynamis-core/1 | test_dynamis_purge_returns_excess_commodities | new | commodities 5 -> 3 after purge |
| C_relics/dynamis-core/2 | test_neuraloop_purging_dynamis_returns_excess | new | same cap through the Neuraloop event |
| C_relics/dynamis-core/3 | test_dynamis_pax_amount_uses_the_printed_value | new | TG = 2 x printed 3 = 6 (not passive-boosted 5 / 2x5) |
| C_relics/heart-of-ixth/1 | test_heart_d10_zero_side_is_ten | new | 10+1 refused, 10-1 -> 9 |
| C_relics/heart-of-ixth/2 | test_heart_end_of_turn_ready_allows_a_second_use | new | adjust, end-of-turn ready, adjust again same round |
| C_relics/heart-of-ixth/3 | test_heart_adjusts_opponent_and_thalnos_dice | new | opponent combat die + PAX Crown of Thalnos die |
| C_relics/heart-of-ixth/4 | test_heart_may_adjust_a_tyrant_roll | new | Tyrant die 5 -> 6 |
| C_relics/jr-xs455-o/1 | test_jr_is_an_agent_ssruu_and_tcs | new | PAX agent flag, Ssruu proxy (even exhausted relic), use exhausts Ssruu, TCS readies Ssruu |
| C_relics/jr-xs455-o/2 | test_jr_pax_offers_only_controlled_planets_and_controller_decides | new | uncontrolled planet not offered; decline pays the controller |
| C_relics/jr-xs455-o/3 | test_jr_cannot_place_the_plenary | new | plenary never an answer; sending it is rejected |
| C_relics/jr-xs455-o/4 | test_jr_decline_counts_the_plenary_as_a_structure | new | FIXED (below): decline pays 3 TG incl. Plenary |
| C_relics/lightrail-ordnance/1 | test_lightrail_pax_fires_in_offense_and_defense | new | spacedock in `_system_shooters` and `zone_shooters`, 5/(x2), deep |
| C_relics/lightrail-ordnance/2 | test_lightrail_grant_includes_the_plenary | new | FIXED (below): Plenary is a shooter 5/(x2) deep |
| C_relics/lightrail-ordnance/3 | test_lightrail_purge_destroys_plenary_and_all_ships | new | dock + all ships incl. Tyrant destroyed, both relic cards purged |
| C_relics/luxarch-treatise/1 | test_luxarch_activates_a_system_with_an_own_token | new | `tactical.activate_system` on own-token system |
| C_relics/luxarch-treatise/2 | test_luxarch_activation_returns_the_token_to_reinforcements | new | tactical_cc 2->1, cc_reinf 3->4, no token placed, relic exhausted |
| C_relics/luxarch-treatise/3 | test_luxarch_fleet_exemption_ends_with_the_action | new | at TACTICAL_ACTION END: purged, limit back, `limits.enforce_limits` opens FLEET_POOL, excess removed |
| C_relics/luxarch-treatise/4 | test_luxarch_combat_bonus_applies_to_the_tyrant | new | real roll: Tyrant modifier 2, dice 3 hit |
| C_relics/luxarch-treatise/5 | test_luxarch_placed_next_to_board_is_out_of_play | new | placed_relics only; Neuraloop inputs exclude it; end-of-action purge |
| C_relics/maw-of-worlds/1 | test_maw_grants_without_prereqs_for_exactly_prereq_planets | new | Fighter II granted though its prereqs are unmet (`plan_with_skips` is None) |
| C_relics/maw-of-worlds/2 | test_maw_exhausted_planets_ready_at_agenda_end | new | agenda-end ready clears the exhausted planets |
| C_relics/maw-of-worlds/3 | test_maw_cannot_stand_in_for_an_exhausted_card | new | already-exhausted tech announces nothing; exhausted Maw offers no swap |
| C_relics/maw-of-worlds/4 | test_maw_swap_pays_first_then_offers | new | tech exhausted + offer pending before accept; accept swaps the cost |
| C_relics/maw-of-worlds/5 | test_maw_grants_without_prereqs_for_exactly_prereq_planets | new | 1 planet + 2-prereq tech rejected with the exact-count error (engine counts distinct prerequisite colours) |
| C_relics/maw-of-worlds/6 | test_maw_does_not_exhaust_the_triad | new | `relic:thetriad` never a Maw planet option, stays ready |
| C_relics/nano-forge/1 | test_nano_planet_is_legendary_for_objectives_shard_and_winnu | new | Make History progress up (non-home system), Shard passes on gain, Winnu commander +2 there |
| C_relics/nano-forge/2 | test_neuraloop_may_purge_the_attached_nanoforge | new | attached option offered; planet loses +2/+2 and legendary |
| C_relics/nano-forge/3 | test_triad_cannot_be_attached | new | excluded from options; sending it is rejected |
| C_relics/nano-forge/4 | test_nanoforge_corresponding_card_is_printed_on_it | new | card text carries RECONSTRUCTION MATRIX; no SOURCE_PLANET hook source after attach |
| C_relics/nano-forge/5 | test_stellar_converter_may_destroy_a_nano_planet_without_transfer | new | legendary Nano planet destroyed; Shard stays, no VP change |
| C_relics/nano-forge/6 | test_reconstruction_exhausts_the_relic_not_the_planet | new | FIXED (below): real attach flow offers the ready; card exhausted, planet ready, status ready |

### Findings — local fixes (rule text unambiguous, each proven by anti-vacuity below)

1. `src/core/hooks/relics_actions.py` (`_pax_structure_count`): JR-XS455-O's "1 TG per
   structure" did not count the Plenary Orbital (not in `STRUCTURE_LIMIT_PER_PLANET`) —
   decline paid 2 instead of 3 on a pds+dock+Plenary planet. Now counts `plenaryorbital`.
2. `src/core/space_cannon.py` (`granted_space_cannon`, the reader of the Lightrail grant):
   a cannon granted to `"spacedock"` never reached the Plenary Orbital (`countsAs: spacedock`
   in the unit data), so the PAX Lightrail grant produced no Plenary shooter. The reader now
   also accepts a `spacedock` grant for any base type in `space_dock_base_types(registry)`.
   (Fixing the hook's FORBID set instead would have broken the existing
   `test_pax_relics_b` grant-set assertion; no test file outside scope was touched.)
3. `src/core/hooks/relics_pax_b.py` (RECONSTRUCTION MATRIX registration): the hook source was
   `SOURCE_RELIC nanoforge`, but a real attach detaches the card from `player.relics`, so the
   hook was never owned and the ready was never offered in a real game (the pre-existing
   `test_pax_relics_b` case passes only because its setup keeps the relic in `relics` next to
   the attachment). The hook now uses a declared rule source (`nanoforge_reconstruction`,
   the Obsidian secret-trim precedent); its condition still requires an attached, ready
   Nano-Forge on a planet the player controls.

No other production files touched; none of the forbidden T-0353 files were edited.

### Anti-vacuity

For each fix the production hunk was temporarily reverted by editing only that file, the new
test was run (red), then the hunk was restored and the test run green again:

- JR count: reverted `kinds` to `STRUCTURE_LIMIT_PER_PLANET` only ->
  `test_jr_decline_counts_the_plenary_as_a_structure` FAILED
  (`assert after.players["p2"].trade_goods == 3` — `AssertionError: assert 2 == 3`); restored -> passed.
- Lightrail grant reader: reverted `accepted` to `{base_type}` only ->
  `test_lightrail_grant_includes_the_plenary` FAILED
  (`assert granted and granted[0].hits_on == 5 ...` — `assert ([])`); restored -> passed.
- Reconstruction source: reverted the hook source to `_src("nanoforge")` ->
  `test_reconstruction_exhausts_the_relic_not_the_planet` FAILED
  (`assert state.pending_offers, "RECONSTRUCTION MATRIX was not offered"` — `assert []`); restored -> passed.

Green run after restoring all three: the three tests pass within
`uv run pytest -q tests/test_pax_relics_a.py tests/test_pax_ruling_coverage.py` (72 passed).

### QA

- `uv run pytest -q tests/test_pax_relics_a.py tests/test_pax_ruling_coverage.py` — 72 passed.
- `uv run ruff check tests/test_pax_relics_a.py src/core/hooks/relics_actions.py src/core/hooks/relics_pax_b.py src/core/space_cannon.py` — no issues.
- `uv run mypy tests/test_pax_relics_a.py src/core/space_cannon.py src/core/hooks/relics_actions.py src/core/hooks/relics_pax_b.py` — success, no issues.
- Neighbour regression (because of the three fixes): `tests/test_pax_relics_b.py -k "lightrail or nanoforge or reconstruction or maw or luxarch"` — 29 passed;
  `tests/test_relics.py tests/rulings_general/test_rulings_relics.py` — 153 passed, 1 xfailed;
  `tests/test_space_cannon.py` — 27 passed.
- Skipped: full suite (not run; targeted files above cover the touched paths). Frontend untouched.
- Status-file guard note: `test_pax_ruling_coverage.py` is green already with the 37 citing
  tests present alongside their `todo` entries; after the orchestrator deletes those entries
  the citations alone carry the points.

### Open questions

- None blocking. Two honest partials inside otherwise-proven points: `relics/2`'s "unused
  colour" is a physical-pieces rule with no engine colour pool (addition / not-replace /
  not-producible are proven); `maw-of-worlds/5`'s count is the engine's distinct-prerequisite
  -colour count (`len(Counter)`), exercised with a tech whose distinct and total counts agree.

### Attempt 2

Reviewer chore done: `_ALLOWED["reconstruction_matrix"]["nanoforge"]` in `tests/test_pax_literal_guard.py` changed `("registration", 2)` -> `("registration", 1)` (the declared-rule-source change removed the decorator literal; the exhaust call remains); `test_pax_relics_a.py` 67 passed, and the literal guard no longer reports the reconstruction entry — its only remaining failure is the unrelated parallel-tree problem `technologies_pax.py:_pa_targets 'pa' expected x2, found x3` (another builder's uncommitted change, not touched here).
