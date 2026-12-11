# Text vs code audit - summary (generated)

Built from 191 result file(s): 273 rows (0 malformed). These are generated counts over the result tables - suspects, not findings.

## Counts

| content set | match | mismatch | missing | unclear | total |
| --- | --- | --- | --- | --- | --- |
| official | 201 | 0 | 0 | 0 | 201 |
| pax | 72 | 0 | 0 | 0 | 72 |
| total | 273 | 0 | 0 | 0 | 273 |

## Ranked suspects

_None._

## Unclear rows with a need:

_None._

## Conflicting reads

_None._

## Malformed lines

_None._

## Spot-check

Orchestrator-verified against asset texts and cited code lines (2026-12-11):

- mismatch/missing rows: none exist in the v2 results (0 rows), so no sample is
  possible - hit rate n/a (0/0).
- match rows: 8/8 verified. Random sample (seed 20261211):
  `technologies:swa2` (assets/data/units/pok.json:98-110 numbers and AFB 9/10
  text; src/core/hooks/factions/argent.py:90,411), `agendas:regulations`
  (assets/data/agendas/absol.json:204 caps 5/4; src/core/hooks/agendas_pax_3.py:581-622),
  `action_cards:war_machine2` (assets/data/action_cards/action_cards.json:1283
  +4/-1; src/core/hooks/reactions_tactical.py:142-143,870-883),
  `explores:lf1` and `explores:lf2` (src/core/exploration.py:704,711,767,779-782).
  Deliberate priority signals: `technologies:ffac2`
  (assets/data/technologies/black_spectrum.json:501 PRODUCTION 8 + home clause;
  src/core/hooks/factions/saar.py:173-186; src/core/board_graph.py:314-315),
  `public_objectives:command_armada` (assets/data/public_objectives/black_spectrum.json:24
  "9 or more"; src/core/objective_progress.py:1543-1545 threshold 9),
  `units:absol_naaz_mech_space` (ability text identical in
  assets/data/units/absol.json:160-172 and assets/data/units/pok.json:778-789;
  src/core/combat.py:36 flip set, src/core/hooks/factions/naaz.py:410-415,437-443).
- Inventory: 191/191 packet files have a result file; 273 result rows = 273
  selected keys, 0 malformed. One initially missing row (`explores:ion`, second
  component in explores_35 packet) was appended after the inventory check.
- Unclear: v1 803 (315 official + 488 pax, corrected counts) -> v2 0. No
  follow-up depth-3 pass needed: no unclear rows with a `need:` remain.
