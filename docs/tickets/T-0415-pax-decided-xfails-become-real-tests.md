---
id: T-0415
title: Eight PAX xfail tests assert the behaviour the user decided on 2026-12-12
status: open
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
