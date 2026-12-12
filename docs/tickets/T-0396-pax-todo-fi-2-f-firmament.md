---
id: T-0396
title: PAX rulings W3-FI-2: F_firmament x-neural-parasite ... x-the-reaping get tests (34 todo points)
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every in-force PAX ruling point of `docs/rules_pax/F_firmament.md`, headings `x-neural-parasite` ... `x-the-reaping`, that is still `todo` is proven by a test that asserts the point (or by a flow scenario), so the PAX corpus has no untested rules left in this range. About 34 points.

## Context

- Source: `docs/audit/full_app_review_2026-12-11/wave3_pax_todo.md` (partition of the 1,057 `todo` points; slice W3-FI-2 in the table at `:155-189`;
  caveats `:191-204`); T-0342 report `docs/audit/full_app_review_2026-12-11/REPORT.md` "PAX todo mass".
- Guard and point ids: `tests/test_pax_ruling_coverage.py` (docstring: id = `<file>/<heading-slug>/<index>`,
  cite with `@pax_ruling("<id>")`, `covered-by-flow` needs a resolvable `test`). The `todo` list for this
  slice = entries of `tests/pax_rulings_status.json` whose id starts with `F_firmament/` and whose heading falls
  in the range above. Recount first: points may have moved since the report.
- Method per point: read the point in `docs/rules_pax/F_firmament.md` and the card text in `assets/data/**`;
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

1. `tests/test_pax_capture.py` - tests with `@pax_ruling` for every `todo` point of the range (or `covered-by-flow`
   proposals naming an existing flow test).
2. `## Result` - table: point id | test | new/existing | notes; findings; `not-engine` proposals.

## Done when

- Every `todo` point of the range is cited by a body-checked test, proposed as `covered-by-flow` /
  `not-engine`, or listed as a finding with an `xfail(strict=True)` test.
- After the orchestrator's status-file edit, `tests/test_pax_ruling_coverage.py` is green.

## QA

```bash
uv run pytest -q tests/test_pax_capture.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_capture.py
uv run mypy tests/test_pax_capture.py
```

## Out of scope

- `tests/pax_rulings_status.json` (the orchestrator edits it); other headings; frontend.

## Result

Recount (file order `x-neural-parasite` .. `x-the-reaping`, incl. `o-planesplitter` between them):
35 in-force points, 34 `todo` (`x-the-reaping/3` already cited elsewhere). All 34 are now cited by a
new body-checked `@pax_ruling` test in `tests/test_pax_capture.py`, driven on the PAX registry
(scenarios adapted from `tests/factions/test_firmament.py` / `tests/test_pax_mechs_breakthroughs.py`,
which proved the official-set clauses, then re-driven through the real core path on `variants.PAX`).
`tests/pax_rulings_status.json` was NOT edited; the orchestrator deletes the 34 `todo` entries below.

| point id | test | new/existing | notes |
|---|---|---|---|
| F_firmament/x-neural-parasite/1 | test_pax_obsidian_technologies_cannot_be_researched_but_can_be_gained | new | research raises for both Obsidian techs; `gain_technology` gives parasite-obs (and splitter-obs) |
| F_firmament/o-planesplitter/1 | test_pax_planesplitter_firmament_puts_the_fracture_in_play_once | new | gain puts Fracture in play; already in play -> fracture log unchanged |
| F_firmament/o-planesplitter/2 | test_pax_flip_to_obsidian_flips_planesplitter_and_transfers_sowing_tg | new | flip: splitter-firm -> splitter-obs in technologies |
| F_firmament/x-planesplitter/1 | test_pax_planesplitter_obsidian_ingress_rules | new | Planesplitter offer exists at strategy-card declaration (primary start) |
| F_firmament/x-planesplitter/2 | test_pax_planesplitter_obsidian_ingress_rules | new | token system not a target; `move_ingress` into it raises |
| F_firmament/x-planesplitter/3 | test_pax_planesplitter_obsidian_ingress_rules | new | Fracture position not a target |
| F_firmament/x-planesplitter/4 | test_pax_planesplitter_obsidian_ingress_rules | new | offer offered at declaration, before secondaries/Coup resolve (same body-check as the official test) |
| F_firmament/x-planesplitter/5 | test_pax_obsidian_technologies_cannot_be_researched_but_can_be_gained | new | splitter-obs not researchable, gainable |
| F_firmament/x-planesplitter/6 | test_pax_planesplitter_obsidian_ingress_rules | new | structure-only (spacedock) system is an ingress target |
| F_firmament/o-heavens-eye/1 | test_pax_heavens_eye_moves_repairs_and_can_sustain_again | new | printed effect on PAX: +1 move vs token holder, repair at combat-round end (tirules heading carries no extra ruling) |
| F_firmament/o-heavens-eye/2 | test_pax_heavens_eye_moves_repairs_and_can_sustain_again | new | damage removed by repair; flagship def has SUSTAIN DAMAGE -> usable again |
| F_firmament/x-heavens-hollow/1 | test_pax_heavens_hollow_is_the_plain_official_flagship | new | PAX unit dict == official unit dict, no ability text, resolves for Obsidian |
| F_firmament/o-myru-vos/1 | test_pax_myru_vos_protects_only_the_moving_ship_types | new | space-cannon immunity for moved type; pass-foreign only when not transporting |
| F_firmament/o-myru-vos/2 | test_pax_myru_vos_protects_only_the_moving_ship_types | new | non-moving destroyer already in active system still shootable (`offense_ships`/`combat_view`) |
| F_firmament/o-myru-vos/3 | test_pax_myru_vos_protects_only_the_moving_ship_types | new | 1 of 2 cruisers moved -> cruiser type immune, other types not; no-type call protects nothing |
| F_firmament/x-vos-hollow/1 | test_pax_vos_hollow_is_the_official_agent | new | printed effect on PAX: opponent loses same-type ship, agent exhausted |
| F_firmament/o-captain-aroz/1 | test_pax_captain_aroz_counts_planets_with_ships_for_secrets_only | new | mtm/otf progress unchanged vs no-Aroz baseline |
| F_firmament/o-captain-aroz/2 | test_pax_captain_aroz_counts_planets_with_ships_for_secrets_only | new | syc (Stake Your Claim) progress 0 -> 1 with Aroz in single-planet Jord |
| F_firmament/o-captain-aroz/3 | test_pax_captain_aroz_counts_planets_with_ships_for_secrets_only | new | secret view owned, public not, never `controlled`; real controller counts it in both views |
| F_firmament/x-aroz-hollow/1 | test_pax_aroz_hollow_is_the_official_commander | new | +1 combat rolls in Fracture only; unlock predicate on units in Fracture |
| F_firmament/o-sharsiss-the-blade-beckons/1 | test_pax_sharsiss_beckons_places_plots_without_own_or_duplicate_tokens | new | printed effect on PAX: places plot + extra token |
| F_firmament/o-sharsiss-the-blade-beckons/2 | test_pax_sharsiss_beckons_places_plots_without_own_or_duplicate_tokens | new | own-token and duplicate-token placements raise ValueError |
| F_firmament/x-sharsiss-hollow-the-blade-revealed/1 | test_pax_sharsiss_hollow_is_the_official_hero | new | Eternity's End readies all controlled planets on PAX; purge cost |
| F_firmament/o-viper-ex23/1 | test_pax_viper_ex23_usable_by_the_active_player | new | active-player commit with mech offers coexist; without mech no offer |
| F_firmament/o-viper-ex23/2 | test_pax_viper_deploys_at_end_of_status_once_from_reinforcements_and_stays | new | end-of-status DEPLOY via `turn_flow.next_round`: 1 mech, reinforcements 4 -> 3, coexists at once, controller keeps planet |
| F_firmament/o-viper-ex23/3 | test_pax_viper_deploy_targets_exclude_homes_and_secret_scorers | new | targets == lodor only; Jord/Wellon/Cronos and an eliminated player's home (Vefut) excluded |
| F_firmament/o-viper-ex23/4 | test_pax_viper_deploy_targets_exclude_homes_and_secret_scorers; test_pax_viper_deploys_at_end_of_status_once_from_reinforcements_and_stays | new | scored-secret controller's planet not a target; mech stays after controller later scores a secret |
| F_firmament/x-viper-hollow/1 | test_pax_viper_hollow_takes_control_readied_when_flipped | new | flip gains control of coexisting mech's planet (both registries) |
| F_firmament/x-viper-hollow/2 | test_pax_viper_hollow_takes_control_readied_when_flipped | new | planet ends readied, former controller coexists - no second step |
| F_firmament/o-the-sowing/1 | test_pax_sowing_supply_tg_is_mandatory_own_placement_optional | new | supply TG lands during end-of-status fire; own-placement offer is not mandatory and declining keeps the supply TG |
| F_firmament/o-the-sowing/2 | test_pax_sowing_counts_a_shared_secret_once | new | same secret scored by two other players counts once (1 TG) |
| F_firmament/o-the-sowing/3 | test_pax_sowing_counts_a_secret_scored_through_plots_within_plots | new | `objectives.plot_scored` secret counts (2 TG: plot-scored + own shared) |
| F_firmament/x-the-reaping/1 | test_pax_flip_to_obsidian_flips_planesplitter_and_transfers_sowing_tg | new | `breakthrough_tg == 2` retained across the flip to The Reaping |
| F_firmament/x-the-reaping/2 | test_pax_reaping_harvest_is_two_separate_gains | new | central `economy.gain_trade_goods` counted: gains == [3, 3] for 3 TG on the card |

Changed files: `tests/test_pax_capture.py` (+579 lines: imports, `_fm_*` helpers, 16 new tests),
this ticket. No production code changed; no `xfail`, `not-engine` or `covered-by-flow` proposals.

### Findings

None. No point needed a code fix, an xfail, or a `not-engine` ruling; every clause already holds on
the PAX content set through the real paths above.

### Anti-vacuity

Test-only ticket: there is no production hunk to revert, so the probe falsified expected values in
my own test file only (edit tool), ran the tests, then restored them. Failing run (3 failed):

- `test_pax_sowing_supply_tg_is_mandatory_own_placement_optional` with expected `breakthrough_tg == 99`
- `test_pax_reaping_harvest_is_two_separate_gains`: `assert [3, 3] == [3]` (tests/test_pax_capture.py:1698)
- `test_pax_viper_deploys_at_end_of_status_once_from_reinforcements_and_stays`: `assert 1 == 0` on mech count

After restoring the expectations the same 3 tests pass (`3 passed`), and the full file is green below.

### QA

- `uv run pytest -q tests/test_pax_capture.py tests/test_pax_ruling_coverage.py` -> **63 passed**
  (the guard is green now with the `todo` entries still present plus the new marks; a `marked_ids()`
  recount confirms all 34 ids are cited, so it stays green after the orchestrator deletes them).
- `uv run ruff check tests/test_pax_capture.py` -> no issues.
- `uv run mypy tests/test_pax_capture.py` -> success, no issues.
- Skipped: full suite / frontend (out of scope; test-only change to one file).

### Attempt 2

Reviewer SHOULD_FIX (x-planesplitter/3 vacuity) and NIT (viper/4 direct assignment), both fixed in
`tests/test_pax_capture.py` only:

1. **Fracture exclusion is now exercised for real.** The Planesplitter-Obsidian test puts a p1 destroyer
   IN `frac1` itself, so `frac1` is a genuine candidate (own system with p1 units, no token): it is
   excluded from `ingress_targets` only by the `is_fracture_position` filter (`fm.ingress_targets`),
   and the test asserts `fracture.is_fracture_position("frac1")` as the precondition. It also asserts
   the central point refuses the move: `fracture.move_ingress(done, FM_MECATOL, "frac1")` raises
   `ValueError` matching "Fracture" (`src/core/fracture.py:195-196`).
   Anti-vacuity probe (shell, monkeypatching `fracture.is_fracture_position` to `False` on the same
   board): `with check: frac1 in targets -> False`; `without check: frac1 in targets -> True` - the
   assertion fails without the Fracture check, so it is no longer vacuous.
2. **Viper/4 second clause now drives a real scoring call.** The DEPLOY test no longer assigns
   `scored_secrets` directly: p2 is given Threaten Enemies (`te`) in hand plus 3 cruisers in Mecatol
   (a system adjacent to rival home systems, progress 3/3), then `objectives.score_secret(...)` scores
   it through the real path; the test asserts `"te" in scored_secrets` and that the deployed mech is
   still on Tar'mann. (Reachable, so no softened claim needed.)

QA re-run: `uv run pytest -q tests/test_pax_capture.py tests/test_pax_ruling_coverage.py` -> 63 passed;
`uv run ruff check tests/test_pax_capture.py` -> no issues (import order auto-fixed);
`uv run mypy tests/test_pax_capture.py` -> success.
