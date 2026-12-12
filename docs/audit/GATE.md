# Release gate

Generated on 2026-12-12 by `uv run python -m src.audit.gate --write`.
Regenerate instead of editing: `uv run python -m src.audit.gate --write`.
The gate reads existing artefacts only - it never starts a fuzz, arena or Playwright run. Slow rows (D, E, F) are refreshed by their own runs.
A red row lists its top offenders below the table (capped at 20).

| Row | Official | PAX | Target | Source | Measured | State |
| --- | --- | --- | --- | --- | --- | --- |
| A Content | 0 | 0 | 0 | src/audit/card_sources.find_leaks minus ALLOWED (single whole-tree count) | 2026-12-12 | GREEN |
| B Card does what the text says | broken 0, untested 96 | broken 0, untested 121 | 0 broken, 0 untested | src/audit/compliance_sweep.collect(registry) per content set | 2026-12-12 | RED |
| C Playable before the window closes | slips 0, unreachable 0 | slips 0, unreachable 0 | 0 slips, 0 unreachable | src/audit/action_card_windows.analyse_all + component_windows.analyse_all | 2026-12-12 | GREEN |
| D Game never stalls | 8 undated failure dumps (7 stalls) | 6 undated failure dumps (2 stalls) | 0 failures; at least one full PAX game and one 3-4 player game | fuzz_reports/official, fuzz_reports/pax, fuzz_reports/greedy (existing artefacts only) | 2026-12-09 | RED |
| E Decision windows look right | 22 open findings | 22 open findings | 0 open findings | docs/audit/gate_manual.json (windows) | 2026-12-12 | RED |
| F Human playtest | not run | not run | 0 open findings | docs/audit/gate_manual.json (playtest) | not run | not run |

## B Card does what the text says - top offenders

- official blackmarketdealing - untested
- official blitz - untested
- official counterstroke - untested
- official crashlanding - untested
- official cripple - untested
- official f_prototype - untested
- official fsb - untested
- official insub - untested
- official lieinwait - untested
- official overrule - untested
- official piratecontract1 - untested
- official piratecontract2 - untested
- official piratecontract3 - untested
- official piratecontract4 - untested
- official piratefleet - untested
- official probe - untested
- official rally - untested
- official salvage - untested
- official scuttle - untested
- official seize - untested
- … and 197 more

## D Game never stalls - top offenders

- official seed 53 (fuzz_agenda_seed53.json) - stalled: round 4, phase ACTION, active p3, window window_type=<WindowType.COMBAT_ASSIGN_HITS: 'COMBAT_ASSIGN_HITS'> que…
- official seed 12 (fuzz_cards_seed12.json) - stalled: round 7, phase ACTION, active p4, window window_type=<WindowType.COMBAT_ASSIGN_HITS: 'COMBAT_ASSIGN_HITS'> que…
- official seed 40 (fuzz_cards_seed40.json) - stalled: round 1, phase ACTION, active p6, window window_type=<WindowType.COMBAT_ASSIGN_HITS: 'COMBAT_ASSIGN_HITS'> que…
- official seed 5 (fuzz_cards_seed5.json) - stalled: round 8, phase ACTION, active p1, window window_type=<WindowType.COMBAT_ASSIGN_HITS: 'COMBAT_ASSIGN_HITS'> que…
- official seed 65 (fuzz_mixed_seed65.json) - stalled: round 7, phase AGENDA, active p1, window window_type=<WindowType.REACTION: 'REACTION'> queue=['p1', 'p2', 'p4'…
- official seed 15 (fuzz_random_seed15.json) - AssertionError: active player 'p3' is not a player Traceback (most recent call last): File "C:\Users\Karol\Desktop\Pax …
- official seed 8 (fuzz_random_seed8.json) - stalled: round 5, phase ACTION, active p4, window window_type=<WindowType.COMBAT_ASSIGN_HITS: 'COMBAT_ASSIGN_HITS'> que…
- official seed 13 (fuzz_siege_seed13.json) - stalled: round 1, phase ACTION, active p4, window window_type=<WindowType.SPACE_CANNON: 'SPACE_CANNON'> queue=['p3'] cu…
- PAX seed 32 (fuzz_agenda_seed32.json) - stalled: round 8, phase AGENDA, active p3, window None, strategy None, status None, agenda step=<AgendaStep.COUNTED: 'C…
- PAX seed 4 (fuzz_agenda_seed4.json) - stalled: round 4, phase STRATEGY, active p4, window None, strategy None, status None, agenda None, held None, last reje…
- PAX seed 60 (fuzz_agenda_seed60.json) - AssertionError: p1.commodities 3 > value 2; p2.commodities 3 > value 2 Traceback (most recent call last): File "C:\User…
- PAX seed 45 (fuzz_combat_seed45.json) - AssertionError: p3 command tokens 14 != 16 at start Traceback (most recent call last): File "C:\Users\Karol\Desktop\Pax…
- PAX seed 16 (fuzz_mixed_seed16.json) - AssertionError: p5.commodities 5 > value 3 Traceback (most recent call last): File "C:\Users\Karol\Desktop\Pax Magnific…
- PAX seed 78 (fuzz_random_seed78.json) - AssertionError: p1.commodities 3 > value 2 Traceback (most recent call last): File "C:\Users\Karol\Desktop\Pax Magnific…
- no full PAX game on record
- no 3-4 player game on record

## E Decision windows look right - top offenders

- docs/audit/2026-12-09/WINDOWS_REVIEW.md - 22 open findings

