# Release gate

Generated on 2026-12-21 by `uv run python -m src.audit.gate --write`.
Regenerate instead of editing: `uv run python -m src.audit.gate --write`.
Only the Official (v1) column decides each row's state; the PAX (v1.1, info) column is informational.
The gate reads existing artefacts only - it never starts a fuzz, arena or Playwright run. Slow rows (D, E, F) are refreshed by their own runs.
A red row lists its top offenders below the table (capped at 20); PAX (v1.1) findings are informational.

| Row | Official (v1) | PAX (v1.1, info) | Target | Source | Measured | State |
| --- | --- | --- | --- | --- | --- | --- |
| A Content | 0 | 0 | 0 | src/audit/card_sources.find_leaks minus ALLOWED (single whole-tree count) | 2026-12-21 | GREEN |
| B Card does what the text says | broken 0, untested 0, unverified 0, text_changed 0, stale_pin 0 | broken 0, untested 0, unverified 33, text_changed 0, stale_pin 0 | 0 broken, 0 untested, 0 unverified, 0 text_changed, 0 stale_pin (catalog text pins only) | src/audit/compliance_sweep.collect(registry) + src/audit/text_pins.check per content set; text pins cover catalog components only (leaders, technologies, units, abilities, breakthroughs, planets, attachments are not pinned - T-0827 follow-up) | 2026-12-21 | GREEN |
| C Playable before the window closes | slips 0, unreachable 0 | slips 0, unreachable 0 | 0 slips, 0 unreachable | src/audit/action_card_windows.analyse_all + component_windows.analyse_all | 2026-12-21 | GREEN |
| D Game never stalls | 10 games, 2 failures; 1 undated failure dumps (1 stalls) | 9 games, 0 failures; 2 undated failure dumps (1 stalls) | 0 failures; at least one full official game and one 3-4 player game | fuzz_reports/official, fuzz_reports/pax, fuzz_reports/greedy (existing artefacts only) | 2026-12-20 | RED |
| E Decision windows look right | slots 0 failures, visual 91/91 passed | slots 0 failures, visual 91/91 passed | 0 slot failures, 0 changed or failed windows | fuzz_reports/window_slots/summary.json (T-0741 geometric slot test) + fuzz_reports/visual/summary.json (T-0748 visual approval); existing artefacts only | 2026-12-20 | GREEN |
| F Human playtest | not run | not run | 0 open findings | docs/audit/gate_manual.json (playtest) | not run | not run |

## B Card does what the text says - PAX (v1.1, informational)

- PAX (v1.1, informational): action_cards:abs - unverified
- PAX (v1.1, informational): action_cards:hack - unverified
- PAX (v1.1, informational): action_cards:lucky - unverified
- PAX (v1.1, informational): action_cards:overrule - unverified
- PAX (v1.1, informational): action_cards:salvage - unverified
- PAX (v1.1, informational): action_cards:tactical - unverified
- PAX (v1.1, informational): agendas:arbiter - unverified
- PAX (v1.1, informational): promissory_notes:malevolency - unverified
- PAX (v1.1, informational): public_objectives:amass_wealth - unverified
- PAX (v1.1, informational): public_objectives:become_legend - unverified
- PAX (v1.1, informational): public_objectives:build_defenses - unverified
- PAX (v1.1, informational): public_objectives:centralize_trade - unverified
- PAX (v1.1, informational): public_objectives:control_borderlands - unverified
- PAX (v1.1, informational): public_objectives:engineer_marvel - unverified
- PAX (v1.1, informational): public_objectives:galvanize - unverified
- PAX (v1.1, informational): public_objectives:golden_age - unverified
- PAX (v1.1, informational): public_objectives:infrastructure - unverified
- PAX (v1.1, informational): public_objectives:intimidate - unverified
- PAX (v1.1, informational): public_objectives:lead - unverified
- PAX (v1.1, informational): public_objectives:make_history - unverified
- … and 13 more

## D Game never stalls - top offenders

- official seed 65 (fuzz_mixed_seed65.json) - stalled: round 7, phase AGENDA, active p1, window window_type=<WindowType.REACTION: 'REACTION'> queue=['p1', 'p2', 'p4'…
- official arena_1g4p_seed201_20261220-220459.json - arena invalid 2
- PAX (v1.1, informational): seed 58 (fuzz_mixed_seed58.json) - stalled: round 5, phase ACTION, active p2, window None, strategy initiative=1 owner_id='p2' step='distribute' draft={'_…
- PAX (v1.1, informational): seed 83 (fuzz_siege_seed83.json) - AssertionError: illegal bad_target (invasion_bombard_assign): core rejected, HTTP 200 {"type":"state","state":{"round_n…

