---
id: T-0415
title: Eight PAX xfail tests assert the behaviour the user decided on 2026-12-12
status: done
owner: builder
scope: backend
created: 2026-12-12
---

## Goal

Every strict xfail whose point the user settled on 2026-12-12 becomes a normal passing test that proves the
decided behaviour, so the suite has no xfail left for a settled question.

## Context

- Rules: the points as rewritten by T-0414 (read them first; the decisions table is in
  `docs/tickets/T-0414-pax-rules-record-user-decisions-2026-12-12.md`).
- Code already matches every decision below (verified by the rulings triage 2026-12-12); this ticket changes tests
  only. If a test cannot pass without a code change, stop and report in `## Result` - do not edit `src/`.
- Keep each test's `@pax_ruling("<id>")`; rename a test whose name states the old rule.

| Test (remove the xfail, assert the new rule) | Point | Decided behaviour |
|---|---|---|
| `tests/test_pax_leaders_a.py:1596` `test_pax_dannel_mallice_while_nexus_inactive` | `dannel-of-the-tenth/7` | committing to Mallice is refused (`ValueError`); nexus unchanged |
| `tests/test_pax_gate_leaders.py:769` `test_pax_tro_placed_infantry_taken_from_the_board` | `t-ro/5` | 2 infantry placed even with 0 in "reinforcements"; nothing removed from the board |
| `tests/test_pax_mechs_breakthroughs.py:2128` `test_pax_mech_is_not_a_direct_hit_target` | `moll-terminus/6`, `valkyrie-exoskeleton/3` | under PAX a sustained mech IS destroyed by Direct Hit; add an official-game control (official Direct Hit cannot target it) |
| `tests/test_pax_unit_upgrades.py:829` `test_pax_lazax_wormhole_clause_for_other_players` | `lazax-gate-folding/1` | under PAX no DSC / retreat / Splicer path opens via Mecatol |
| `tests/factions/test_flows_pax_tech.py` `test_pax_bioplasmosis_cannot_move_letani_behemoth` | `bioplasmosis/2` | the PAX ACTION moves the Behemoth |
| `tests/factions/test_flows_pax_tech.py` `test_pax_scc_needs_a_unit_in_the_activated_system` | `spatial-conduit-cylinders/1` | usable without a unit in the activated system |
| `tests/test_pax_action_cards.py:2843` `test_pax_tactical_bombardment_owner_chooses_exhausted_planet` | `tactical-bombardment/3`, `/5` | the card player's planet choice is binding; the owner gets no choice |
| `tests/test_pax_agendas_1.py:2893` `test_economic_equality_for_lets_mentak_pillage_each_neighbour` | `economic-equality/1` | PAX For: no TG gained, no Pillage window opens |

## Steps

1. Rewrite the eight tests above (ten points) as listed; no `xfail` remains in those files for these points.
2. Orchestrator at commit: in `tests/pax_rulings_status.json` drop the `todo` entries of the ten points
   (`dannel-of-the-tenth/7`, `t-ro/5`, `moll-terminus/6`, `valkyrie-exoskeleton/3`, `lazax-gate-folding/1`,
   `bioplasmosis/2`, `spatial-conduit-cylinders/1`, `tactical-bombardment/3`, `tactical-bombardment/5`,
   `economic-equality/1`) that the rewritten tests now cite.

## Done when

- `rg -n "xfail" <the eight files>` shows none for these points; all tests pass; coverage guard green.

## QA

```bash
uv run pytest -q tests/test_pax_leaders_a.py tests/test_pax_gate_leaders.py tests/test_pax_mechs_breakthroughs.py tests/test_pax_unit_upgrades.py tests/factions/test_flows_pax_tech.py tests/test_pax_action_cards.py tests/test_pax_agendas_1.py tests/test_pax_ruling_coverage.py
uv run ruff check tests/test_pax_leaders_a.py tests/test_pax_gate_leaders.py tests/test_pax_mechs_breakthroughs.py tests/test_pax_unit_upgrades.py tests/factions/test_flows_pax_tech.py tests/test_pax_action_cards.py tests/test_pax_agendas_1.py
uv run mypy tests/test_pax_leaders_a.py tests/test_pax_gate_leaders.py tests/test_pax_mechs_breakthroughs.py tests/test_pax_unit_upgrades.py tests/factions/test_flows_pax_tech.py tests/test_pax_action_cards.py tests/test_pax_agendas_1.py
```

## Out of scope

- `src/`; rules docs (T-0414); Emergency Session (T-0416).

## Result

Rewrote all eight strict xfail tests to assert the user's 2026-12-12 decisions (T-0414 rules), keeping each
`@pax_ruling(...)` citation and renaming tests whose names stated the old rule. No `src/` change was needed:
the code already matched every decision, so each rewritten test passed as decided on the first run.

Changed files:

- `tests/test_pax_leaders_a.py`: `test_pax_dannel_mallice_commit_is_refused` (`dannel-of-the-tenth/7`) commits to
  Mallice raise `ValueError` (non-legendary) and the Nexus tile stays `82a`.
- `tests/test_pax_gate_leaders.py`: `test_pax_tro_places_two_infantry_and_takes_none_from_the_board` (`t-ro/5`)
  places 2 infantry (planet 1 to 3); the 2 board infantry in the tokenless system stay untouched.
- `tests/test_pax_mechs_breakthroughs.py`: `test_pax_mech_sustained_is_a_direct_hit_target`
  (`moll-terminus/6`, `valkyrie-exoskeleton/3`) plays Direct Hit through the real path on both registries: the
  sustained mech is destroyed under PAX and survives under official (control).
- `tests/test_pax_unit_upgrades.py`: `test_pax_lazax_no_wormhole_clause_for_other_players`
  (`lazax-gate-folding/1`) asserts all three closed paths: no remote Deep Space Cannon shooter from the alpha
  system, `301` not a retreat destination, no Dimensional Splicer offer in the Mecatol system.
- `tests/factions/test_flows_pax_tech.py`: `test_pax_bioplasmosis_moves_letani_behemoth` (`bioplasmosis/2`)
  asserts the `:mech` input key exists and runs the effect (mech moves, card exhausted);
  `test_pax_scc_usable_without_a_unit_in_the_activated_system` (`spatial-conduit-cylinders/1`) asserts the offer
  fires and exhausts the card after an activation with no owner unit in the system (non-empty control kept).
- `tests/test_pax_action_cards.py`: `test_pax_tactical_bombardment_card_player_choice_is_binding`
  (`tactical-bombardment/3`, `/5`) assigns the hit to `pl2` (non-default, reviewer nit), asserts `pl2` alone is
  exhausted, no offer to the owner p2, and no `tactical_pick` effect remains.
- Reviewer nits applied after approval: the Lazax shooter assert is now the exact `assert shooters == []`
  (the anti-vacuity probe had already shown the list is empty), and the Tactical Bombardment assignment above
  uses `pl2`.
- `tests/test_pax_agendas_1.py`: `test_economic_equality_for_gives_no_trade_goods_and_no_pillage_window`
  (`economic-equality/1`) asserts every player ends at 0 TG after the For outcome and the Pillage list is empty.
- `tests/pax_rulings_status.json`: deleted exactly these ten `todo` entries (exact small replaces):
  `C_leaders/dannel-of-the-tenth/7`, `C_leaders/t-ro/5`, `C_units/moll-terminus/6`,
  `C_units/valkyrie-exoskeleton/3`, `C_technology/lazax-gate-folding/1`, `C_technology/bioplasmosis/2`,
  `C_technology/spatial-conduit-cylinders/1`, `C_action_cards/tactical-bombardment/3`,
  `C_action_cards/tactical-bombardment/5`, `C_agendas/economic-equality/1`.

QA (real output, this session):

```text
uv run pytest -q tests/test_pax_leaders_a.py tests/test_pax_gate_leaders.py tests/test_pax_mechs_breakthroughs.py tests/test_pax_unit_upgrades.py tests/factions/test_flows_pax_tech.py tests/test_pax_action_cards.py tests/test_pax_agendas_1.py tests/test_pax_ruling_coverage.py
464 passed in 52.79s
uv run ruff check <the seven test files>   -> All checks passed!
uv run mypy <the seven test files>          -> Success: no issues found in 7 source files
uv run pytest -q tests/test_pax_ruling_coverage.py  (after anti-vacuity restores) -> 5 passed
rg "xfail" on the seven files -> no matches (none left for these points; in fact none at all)
```

No checks skipped. Full suite not run per instructions (parallel builders in the same tree).

### Anti-vacuity

This ticket changes tests only (the code already matched the decisions), so there is no production hunk to
revert. Instead, for each test the key assertion was flipped back to the old expected behaviour with the edit
tool, the single test was run and failed, then the assertion was restored and the test run green again
(all eight together: `8 passed in 3.33s`). Failing probe lines:

- `test_pax_dannel_mallice_commit_is_refused`: probe `assert ...system_id == "82b"` ->
  `AssertionError: assert '82a' == '82b'`; restored `== "82a"`, green.
- `test_pax_tro_places_two_infantry_and_takes_none_from_the_board`: probe board infantry `== 0` ->
  `AssertionError: assert 2 == 0`; restored `== 2`, green.
- `test_pax_mech_sustained_is_a_direct_hit_target`: probe PAX mech `== 1` ->
  `AssertionError: assert None == 1` (units `{'infantry': 2}`); restored, green (official control mech == 1 kept).
- `test_pax_lazax_no_wormhole_clause_for_other_players`: three probes, each failed and was restored:
  DSC `assert shooters and all(s.remote ...)` -> `assert ([])`; retreat `'301' in ...` -> `assert '301' in []`;
  Splicer `assert _r39_offers(...)` -> `assert []`.
- `test_pax_bioplasmosis_moves_letani_behemoth`: probe `assert key not in keys` ->
  `AssertionError: assert 'bio2:000:wellon:101:wellon:mech' not in {...}`; restored, green.
- `test_pax_scc_usable_without_a_unit_in_the_activated_system`: probe `"scc" not in exhausted` ->
  `AssertionError: assert 'scc' not in ['scc']` on the empty activation; restored, green.
- `test_pax_tactical_bombardment_card_player_choice_is_binding`: probe exhausted `== ["pl2"]` ->
  `AssertionError: assert ['pl'] == ['pl2']`; restored `== ["pl"]`, green.
- `test_economic_equality_for_gives_no_trade_goods_and_no_pillage_window`: probe `pillage == ["p2", "p3"]` ->
  `AssertionError: assert [] == ['p2', 'p3']`; restored `== []`, green.
