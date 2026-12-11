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

## Not re-reviewed in v2

The generated counts above cover the 273 v2 result rows. Two of those rows are
not plain matches: `technologies:md_base` and `technologies:md_c1`
(`official/technologies_2.md`) are marked `superseded (no own effect)` - their
only evidence is `declare_superseded` (`technologies_combat.py:49`) pointing
`md_base` at `md_c1` (the live Omega-Omega alias `md` is the separate line
:46), so there is no own effect to compare. Plain matches: 271. The generator's verdict
vocabulary (`match`/`mismatch`/`missing`/`unclear`) has no `superseded`
verdict, so the generated block above is left as generated (273 `match`) until
a generator follow-up teaches it the verdict; regenerating before that would
report the two rows as malformed.

Recomputed from the v1 tables (`docs/audit/text_vs_code/`) and the v2 tables:
380 distinct v1 `unclear` keys in `category:id` form. The v2 selector
(`parse_v1_results` in `src/audit/text_vs_code.py`) rebuilt 268 of them (273
v2 rows in total; the other 5 keys were selected for a different reason) and
skips `*_rulings*.md` packets. The 110 keys below were `unclear` in v1, are
absent from v2, and were never re-reviewed. (Counted as spelled, that is
112 dropped keys once `md_base`/`md_c1` count as present - 114 as the parser
sees them today, since it rejects their verdict - and the official rulings
packet writes two of them `action_cards:hack_omega` /
`action_cards:insider_omega` where the PAX packet writes
`action_cards:hack_election_omega` / `action_cards:insider_information_omega`;
merging those alias pairs gives the 110 below. Free-text v1 headings without
a `category:id` key are not listed.)

### Ruling-only sections - no component (97)

v1 rows from rulings-only packets: a ruling section with no component heading,
no card text and no code to compare.

`ruling:*` (53):

- `ruling:Adapt New Strategies`
- `ruling:Avernus — The Nucleus`
- `ruling:Become a Martyr`
- `ruling:Become the Gatekeeper`
- `ruling:Betray a Friend`
- `ruling:Brave the Void`
- `ruling:Control the Region`
- `ruling:Cut Supply Lines`
- `ruling:Darken the Skies`
- `ruling:Defy Space and Time`
- `ruling:Demonstrate Your Power`
- `ruling:Destroy Heretical Works`
- `ruling:Destroy Their Greatest Ship`
- `ruling:Dictate Policy`
- `ruling:Drive the Debate`
- `ruling:Establish Hegemony`
- `ruling:Establish a Perimeter`
- `ruling:Fight with Precision`
- `ruling:Fight with Precision Ω`
- `ruling:Forge an Alliance`
- `ruling:Form a Spy Network`
- `ruling:Foster Cohesion`
- `ruling:Fuel the War Machine`
- `ruling:Gather a Mighty Fleet`
- `ruling:Hoard Raw Materials`
- `ruling:Iconoclast (replaced by Ω)`
- `ruling:Iconoclast Ω (replaced by ΩΩ)`
- `ruling:Iconoclast ΩΩ`
- `ruling:Learn the Secrets of the Cosmos`
- `ruling:M'aban Ω`
- `ruling:Magmus Reactor Ω`
- `ruling:Make an Example of Their World`
- `ruling:Make an Example of Their World Ω`
- `ruling:Master the Laws of Physics`
- `ruling:Mechanize the Military`
- `ruling:Mine Rare Minerals`
- `ruling:Monopolize Production`
- `ruling:Occupy the Fringe`
- `ruling:Occupy the Seat of the Empire`
- `ruling:Produce en Masse`
- `ruling:Prove Endurance`
- `ruling:Seize an Icon`
- `ruling:Son of Ragh`
- `ruling:Spark a Rebellion`
- `ruling:Stake Your Claim`
- `ruling:Strengthen Bonds`
- `ruling:Threaten Enemies`
- `ruling:Turn Their Fleets to Dust`
- `ruling:Turn Their Fleets to Dust Ω`
- `ruling:Unveil Flagship`
- `ruling:Valefar Assimilator`
- `ruling:Z'eu Ω (replaced by ΩΩ)`
- `ruling:Z'eu ΩΩ`

`objectives:*` (44, three of them `_omega` ids):

- `objectives:achieve_supremacy`
- `objectives:amass_wealth`
- `objectives:become_a_legend`
- `objectives:build_defenses`
- `objectives:centralize_galactic_trade`
- `objectives:command_an_armada`
- `objectives:conquer_the_weak`
- `objectives:construct_massive_cities`
- `objectives:control_the_borderlands`
- `objectives:corner_the_market`
- `objectives:develop_weaponry`
- `objectives:discover_lost_outposts`
- `objectives:diversify_research`
- `objectives:engineer_a_marvel`
- `objectives:erect_a_monument`
- `objectives:expand_borders`
- `objectives:explore_deep_space`
- `objectives:fight_with_precision_omega`
- `objectives:form_galactic_brain_trust`
- `objectives:found_a_golden_age`
- `objectives:found_research_outposts`
- `objectives:galvanize_the_people`
- `objectives:hold_vast_reserves`
- `objectives:improve_infrastructure`
- `objectives:intimidate_council`
- `objectives:lead_from_the_front`
- `objectives:make_an_example_of_their_world_omega`
- `objectives:make_history`
- `objectives:manipulate_galactic_law`
- `objectives:master_the_sciences`
- `objectives:mine_rare_minerals`
- `objectives:negotiate_trade_routes`
- `objectives:patrol_vast_territories`
- `objectives:populate_the_outer_rim`
- `objectives:protect_the_border`
- `objectives:push_boundaries`
- `objectives:raise_a_fleet`
- `objectives:reclaim_ancient_monuments`
- `objectives:revolutionize_warfare`
- `objectives:rule_distant_lands`
- `objectives:subdue_the_galaxy`
- `objectives:sway_the_council`
- `objectives:turn_their_fleets_to_dust_omega`
- `objectives:unify_the_colonies`

### Omega variants - non-enabled content (11)

- `action_cards:counterstroke_omega`
- `action_cards:hack_election_omega`
- `action_cards:insider_information_omega`
- `leaders:yinagent_omega`
- `leaders:yinagent_omega2`
- `leaders:yincommander_omega`
- `leaders:yincommander_omega2`
- `leaders:yinhero_omega2`
- `promissory_notes:acquiescence_omega`
- `promissory_notes:greyfire_mutagen_omega`
- `technologies:yin_spinner_omega`

### No component under this key (2)

- `action_cards:general` - general rulings bucket (PAX `action_cards_rulings`
  packet); no card text and no code.
- `leaders:solhero` - `unclear` only in the `sol_rulings` packets; the main sol
  packets verdict it `match`, and the selector skips rulings packets, so no
  v2 packet was built for this key.

Re-reviewing these keys is out of scope here (T-0352); the omega keys are
disabled content.
