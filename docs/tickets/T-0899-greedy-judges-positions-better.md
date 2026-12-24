---
id: T-0899
title: Teach greedy to value fights, home, votes, production and command tokens
status: done
owner: builder
scope: backend
created: 2026-12-23
---

## Goal

The bot of today's live games stops making five mistakes anybody would notice: it no longer throws one Carrier at three Dreadnoughts, leaves the
home system open to an enemy fleet, abstains when one planet would decide the vote, stays in a lost fight it could leave, or skips building with 10 trade
goods in hand. It also buys command tokens when it has influence to spare. What it already does well stays.

## Context

- Source: the result table of T-0896 and `docs/audit/2026-12-23/BOT_PLAN_REVIEW.md` finding 1. Contract: `docs/rules/R65.md` 65.2 to 65.8,
  `src/engine/CLAUDE.md` (no game rule copied into `engine/`; numbers live in `assets/config/engine_config.json`, block `algorithm_params.greedy`).
- All ten positions are in `tests/engine/test_greedy_positions.py`. Right today: scores the winning objective, activates the system of a free planet,
  lands everything on an undefended planet, follows Diplomacy to ready planets, takes a free technology.
- The causes below come from reading the code. Confirm each one on its position before changing anything.
- **1. Attack on a far stronger fleet.** `_lookahead` (`src/engine/algorithms/greedy.py:142-175`) stops when the own seat has no move or six moves are
  used, so the position can be judged with the fight still open and every ship alive. `src/core/combat_odds.py:188` (`system_odds`) already gives
  the chances for fleets that stand in one system, with real units, upgrades and damage; it does not model Space Cannon, retreats or cards.
- **2. Home left open.** `src/engine/evaluate.py` has no term for danger. Enemy ships next to the home system count for nothing.
- **3. Vote.** Outside an own action there is no continuation, so the agenda is never resolved in the simulation, and exhausted planets are charged in
  full. All planets ready in step 3 of the agenda phase (`docs/rules/R51.md`, `docs/rules_tirules/R_agenda_phase.md:16`), but not between the two
  agendas (R51 point 4). A planet spent on the second agenda therefore costs nothing, on the first one only votes on the second.
  **The position itself is wrong**: Minister of Antiquities gives the elected player a relic (`assets/data/agendas/pok.json`), and p1 can elect itself with the same planet. The right
  move is outcome `p1` with exactly the 6, not `p3`.
- **4. Doomed fleet.** The same open fight as in point 1: staying looks free.
- **5. Production.** A trade good is worth 1.0 and a resource on a ready planet 1.0, a ship only 0.3 and a ground force 0.15 per point of cost. Every build
  is a loss on paper.
- **6. Command tokens.** `command_tokens_value` (`evaluate.py:138-145`) adds the reinforcements to the three pools. A gained token moves inside that sum
  and is worth 0; a token placed on the board costs 2. Three influence buy one token (`src/core/strategy_cards/leadership.py:32`).
- The position against the stronger fleet accepts only `turn_pass`. Once building is worth something, activating the home dock may be just as good. The
  mistake to test is the attack.
- The value is own minus the best rival, so every term also judges the rivals. Keep that.
- One simulation takes about 0.5 to 1 s, 82 % of it in applying moves (T-0900). Do not make it longer: a cheap estimate beats more simulated moves.
- `tests/pax_kit.py` and `tests/test_pax_gate_objectives.py` use `evaluate`. The live bot changes with this ticket: say in `## Result` that the backend
  needs a restart.

## Steps

1. `tests/engine/test_greedy_positions.py`: correct the vote (outcome `p1`) and the stronger fleet (any move but activating that system). New positions, each with
   its opposite where one is named:
   - buy at least one token with Leadership when ready planets hold 6 influence to spare; do not buy when the trade goods or planets are needed to score an
     objective now;
   - take a free planet worth 1/0 instead of passing with two or more tactic tokens;
   - attack one Destroyer with three Dreadnoughts when a planet stands behind it;
   - leave the home system when no enemy is near;
   - abstain when no vote the seat can cast changes the result.
2. `src/engine/evaluate.py`: command tokens count in the three pools only; a term for an enemy fleet beside the own home system that is stronger than what
   defends it (adjacency from `core/`, no copy of movement rules).
3. `src/engine/algorithms/greedy.py`, `src/engine/evaluate.py`: a fight still open at the end of a simulation is priced by the odds of `core/`, never as if nobody had lost
   a ship. A side that is likely to lose counts as having lost that share of its fleet.
4. `src/engine/algorithms/greedy.py`: a vote is judged after the agenda is resolved, the seats still to vote taking their safe default. Exhausted planets cost what
   they really cost at that moment. The relic of Minister of Antiquities then shows up in the `relics` term by itself; no list of card names.
5. `assets/config/engine_config.json`: weights so that a built unit is worth slightly more than what it cost, a token more than the influence it costs, and a
   free planet more than the token used to take it. Every new number is an ASSUMPTION.
6. `docs/rules/R65.md` 65.8: the new terms and weights with the reason in one line each.
7. `tests/engine/test_greedy.py`: the test of each term follows the new meaning; explore and novelty stay as they are.

## Done when

- All positions pass with three seeds each and no `xfail` is left.
- No position was made easier; the two corrected ones are named in `## Result` with the old and the new expectation.
- A token moved from the reinforcements to a pool raises the value; a token spent from a pool lowers it.
- Same seed and iteration limit give the same decision; hidden cards of others still change nothing.
- `## Result` has `### Anti-vacuity`, a table of all positions before and after, every old and new weight, and the time of one simulation before and after on the same position (not more
  than 10 % longer).

## QA

```bash
uv run pytest -q -n auto tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/engine/test_compute.py tests/engine/test_layer_guard.py tests/test_pax_gate_objectives.py
uv run ruff check src/engine tests/engine/test_greedy.py tests/engine/test_greedy_positions.py
uv run mypy src/engine tests/engine/test_greedy.py tests/engine/test_greedy_positions.py
```

## Out of scope

- Keeping a plan between decisions and the order of candidates (T-0897), faster code (T-0900), missing moves in `legal*.py`.
- Chance to win, own secret objectives, the value of single cards and technologies: phases 4 and 5 of `docs/plans/bot-architecture.md`.
- Whole bot games, arena and fuzz runs; tuning for PAX.

## Result

**Backend restart needed**: the live bot (`greedy` in worker processes) reads
`assets/config/engine_config.json` and `src/engine/evaluate.py` at process start, so a
running `--public`/live server keeps the old weights until it is restarted.

Causes confirmed on each position BEFORE changing anything (candidate scores via
`greedy._lookahead`, term breakdowns): (1) stronger fleet - the continuation moves the
carrier into the dreadnought system and stops at the first `battle_roll` with every ship
alive; entering that system also lifted `objective_progress` by +10, dwarfing the token
cost. (2) Home - no term priced the neighbouring enemy fleet at all. (3) Vote - every
candidate scored exactly 0.0 (the agenda never resolved in the simulation) and the
voting state's empty `controlled_planets` hid even the exhausted cost. (4) Retreat -
both announce branches ended in the identical post-lookahead state (the retreat itself
executes after the round), so they tied and the generator's first candidate won.
(5) Production - the auto-payment exhausts Jord (cost 6 in the exhausted term) even for
the 3-cost fighter bundle, worth 0.9 at the old fleet weight. (6) Tokens - a gained
token moved inside pools+reinforcements and was worth 0.

Changed files:

- `src/engine/evaluate.py` - `command_tokens_value` counts the three pools only;
  `exhausted_planets_value` iterates the exhausted list itself (a voted planet costs
  even when `controlled_planets` is not populated); new `home_threat` term (minus the
  largest excess of a neighbouring enemy fleet's cost over the home defence, adjacency
  from `core`'s grid); new `open_combat_losses` pricing still-open fights via
  `core.combat_odds.system_odds` for every player (draw counts half; a side that
  announced a retreat is not priced - the odds assume a fight to the death and do not
  model retreats).
- `src/engine/algorithms/greedy.py` - `_lookahead` resolves an open agenda before
  evaluating (seats still to vote, the speaker tiebreak and the count take their safe
  default = first legal candidate; planets spent on the second agenda are un-exhausted
  for the evaluation, first-agenda spends keep their charge) and prices open fights via
  `_adjusted_evaluate` (own minus best rival, per-player losses subtracted; the common
  no-fight case still calls `evaluate.evaluate` exactly once).
- `assets/config/engine_config.json` - weights below, each new/changed number marked
  ASSUMPTION in the block comment.
- `docs/rules/R65.md` 65.8 - exhausted-planet bullet updated (three quarters now) and
  two bullets added: greedy weights/open fights, home threat/agenda votes.
- `tests/engine/test_greedy_positions.py` - the five xfails removed; the two corrected
  positions (below); six new positions with their opposites. `_GreedyMissedError` is
  still raised only by the final `_check`; `_require_legal` unchanged.
- `tests/engine/test_greedy.py` - term-direction test follows the new `home_threat`
  meaning (raw penalty moves down); the explore/novelty pinned order updated
  `(4, 5, 0, 1, 3, 2)` -> `(4, 0, 5, 1, 3, 2)` (new weights legitimately reorder;
  explore/novelty mechanics and the 385 RNG draws unchanged).
- `tests/test_engine_evaluate.py` - pools-only token semantics (reinforcement->pool
  raises the value by the token weight, spending a pool token lowers it) and the
  shipped-weight inequalities.

Weights (old -> new): `victory_points` 100 -> 100 (unchanged), `objective_progress`
20 -> 20, `planets` 2.0 -> **4.0**, `exhausted_planets` -1.0 -> -1.0 (now 3/4 of ready
instead of 1/2), `fleet` 0.3 -> **2.2**, `ground_forces` 0.15 -> **2.2**,
`technologies` 3 -> 3, `command_tokens` 2.0 -> **3.5** (meaning changed: pools only),
`home_threat` - -> **15.0** (new), `trade_goods` 1 -> 1, `commodities` 0.5 -> 0.5,
`action_cards` 1 -> 1, `relics` 8 -> 8, `relic_fragments` 1 -> 1; `samples`,
`continuation`, `explore`, `novelty` unchanged.

Corrected positions (no position was made easier):

- Vote: old expectation outcome `p3` with exactly the 6 -> **new expectation outcome
  `p1` with exactly the 6** (Minister of Antiquities: the elected player gains the
  relic, and p1 can elect itself with the same planet).
- Stronger fleet: old expectation only `turn_pass` -> **new expectation any move but
  activating that system** (building at the home dock may be just as good; the mistake
  under test is the attack).

Positions before -> after (live parameters, 200 iterations, seeds 0/1/2):

| Position | Before | After |
|---|---|---|
| Score the winning objective | 3/3 | 3/3 |
| Activate the free planet's system | 3/3 | 3/3 |
| Land all troops on the undefended planet | 3/3 | 3/3 |
| Do not attack a far stronger fleet | 0/3 (activated it) | 3/3 |
| Do not strip the home system | 0/3 (moved the fleet) | 3/3 |
| Vote with exactly the deciding planet | 0/3 (abstained) | 3/3 |
| Follow Diplomacy before passing | 3/3 | 3/3 |
| Research when research is free | 3/3 | 3/3 |
| Announce retreat with a doomed cruiser | 0/3 (stayed) | 3/3 |
| Use the space dock (10 TG) | 0/3 (skipped) | 3/3 |
| Buy a token with 6 influence to spare (new) | - | 3/3 |
| Do not buy a token needed for sway_council (new, opposite) | - | 3/3 |
| Take a free planet worth 1/0 with 2 tactic tokens (new) | - | 3/3 |
| Attack one destroyer with three dreadnoughts (new, opposite) | - | 3/3 |
| Leave home when no enemy is near (new, opposite) | - | 3/3 |
| Abstain when no vote changes the result (new, opposite) | - | 3/3 |

Simulation time on the same position (stronger-fleet `_top`, seeds 0-2, one decision
each): before 4.978 s in 1 run; after 5.536 / 5.117 / 5.215 s in 3 runs (median
5.215 s, **+4.8 %**, within the 10 % bound; the first after-run includes warm-up).

### Anti-vacuity

Each production change was reverted by editing only that hunk, the named test run red,
then the hunk restored (all green again in the QA run below):

1. Open-fight pricing disabled (`losses = {}` in `_adjusted_evaluate`):
   `test_greedy_retreats_a_doomed_fleet` failed with `_GreedyMissedError: greedy stayed
   to fight a doomed cruiser instead of retreating: seed 0: battle_announce_retreat
   {'announce': False}` (test_greedy_positions.py:119), all three seeds. Restored.
2. Agenda resolution disabled (skip `_resolve_agendas`):
   `test_greedy_votes_with_only_the_deciding_planet` failed with abstain first on all
   three seeds ("greedy did not spend exactly the deciding planet"). Restored.
3. `home_threat` weight 0.0 in `engine_config.json`:
   `test_greedy_does_not_strip_the_home_system` failed with the home carrier move first
   on all three seeds. Restored (15.0).
4. `fleet`/`ground_forces` back to 0.3/0.15:
   `test_greedy_uses_its_space_dock` failed with `tactical_next` first on all three
   seeds. Restored (2.2/2.2).
5. `command_tokens_value` counting `cc_reinf` again:
   `test_command_tokens_count_the_pools_only` failed with `assert 5.0 == 2.0`
   (tests/test_engine_evaluate.py:129). Restored.
6. `command_tokens` weight 2.0:
   `test_greedy_buys_a_command_token_with_spare_influence` failed with the empty
   payload first on all three seeds. Restored (3.5).

QA (all run in this session, no code edits during the runs):

- `uv run pytest -q -n auto tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/engine/test_compute.py tests/engine/test_layer_guard.py tests/test_pax_gate_objectives.py tests/test_engine_evaluate.py`
  -> **114 passed** in 107 s, no `xfail` left in the positions file.
- `uv run ruff check src/engine tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/test_engine_evaluate.py`
  -> all checks passed.
- `uv run mypy src/engine tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/test_engine_evaluate.py`
  -> success, no issues (23 source files).

Skipped: none of the ticket's `## QA`. No arena, fuzz, whole bot games or full suite
(out of scope). No files outside the ticket's scope were touched; the blocked T-0886
files in this checkout were not edited.

### Attempt 2

Rework of Attempt 1 after review: the weight scale was unbounded and created new
mistakes (parking beside a rival's home paid more than a victory point). Corrections
to the Attempt 1 text above, which no longer hold: `planets` 4.0 -> 1.9 with a flat 1
per planet in the term; `fleet`/`ground_forces` 2.2 -> 1.4; `exhausted_planets` -1.0
"counts three quarters" -> -0.9 charging the planet's BETTER value (a planet is
exhausted once, for resources OR influence); `home_threat` 15.0 per excess cost point
-> bounded share of the home's worth at 8.0; agenda spends are no longer read from
exhaustion changes and are no longer only about the second agenda (last agenda of the
phase free, earlier agendas keep a configured 0.25 share); a draw counts the
configured `combat_draw_share`, not a fixed half; the retreat skip applies only in
the space zone of the combat being left; coexistence is not priced as a fight.

Scale now stated in R65 65.8 and the config comment: victory point 100 > completed
objective (`objective_progress` 25) > relic (20) or technology (17) > an ordinary
planet, token or ship. Weights (Attempt 1 -> Attempt 2): `victory_points` 100 -> 100,
`objective_progress` 20 -> **25**, `planets` 4.0 -> **1.9** (+flat 1/planet in the
term), `exhausted_planets` -1.0 -> **-0.9** (meaning: better value, controlled
planets only, ocean cards never charged), `fleet` 2.2 -> **1.4**, `ground_forces`
2.2 -> **1.4**, `technologies` 3 -> **17**, `command_tokens` 3.5 -> 3.5 (pools only),
`home_threat` 15.0 -> **8.0** (meaning: share of home worth, caps in
`evaluate.py`), `combat_draw_share` fixed 0.5 -> **0.5 in config**,
`agenda_earlier_spend_share` - -> **0.25 in config**, `trade_goods` 1 -> 1,
`commodities` 0.5 -> 0.5, `action_cards` 1 -> 1, `relics` 8 -> **20**,
`relic_fragments` 1 -> 1; `samples`/`continuation`/`explore`/`novelty` unchanged.
Backend restart still needed for the live bot.

Agenda resolution now uses `agenda_phase.current_voter` / `agenda_phase.agenda_speaker`
(Executive Order resolves through its own speaker), answers an offer opened by the
count (the speaker's "most votes" question, detected via
`agenda_tally.top_voter_pending` - its event is a faction ability, not `agenda.*`)
with that seat's safe default, takes spends from the applied votes bucketed by
`agenda_phase.agendas_this_phase` (last agenda free), credits earlier-agenda spends
at the configured share, and scores a candidate -inf when the resolution cannot
complete (visible in tests, no crash in a live game). Zone odds are cached within
one decision keyed by exact combat-group content; votes/count are applied directly
without listing candidates.

Positions after (live parameters, seeds 0/1/2, all 3/3 unless noted):

| Position | Attempt 1 | Attempt 2 |
|---|---|---|
| Score the winning objective | 3/3 | 3/3 |
| Activate the free planet's system | 3/3 | 3/3 |
| Land all troops on the undefended planet | 3/3 | 3/3 |
| Do not attack a far stronger fleet | 3/3 | 3/3 |
| Do not strip the home system | 3/3 | 3/3 |
| Vote with exactly the deciding planet (outcome p1) | 3/3 | 3/3 |
| Follow Diplomacy before passing | 3/3 | 3/3 |
| Research when research is free | 3/3 | 3/3 |
| Announce retreat with a doomed cruiser | 3/3 | 3/3 |
| Use the space dock (10 TG) | 3/3 | 3/3 |
| Buy a token with 6 influence to spare | 3/3 | 3/3 |
| Do not buy a token needed for sway_council | 3/3 | 3/3 |
| Take a free planet worth 1/0 with 2 tactic tokens | 3/3 | 3/3 |
| Attack one destroyer with three dreadnoughts | 3/3 | 3/3 |
| Leave home when no enemy is near | 3/3 | 3/3 |
| Abstain when no vote changes the result | 3/3 | 3/3 |
| Do not park beside a rival's home, p2 +1 VP (new) | - | 3/3 |
| Do not park beside a rival's home, p2 +3 VP (new) | - | 3/3 |
| Vote decidingly under Executive Order (new) | - | 3/3 |
| Skip production that breaks a scoreable objective (new) | - | 3/3 |

Timings, one decision (seed 0, 200 iterations, 2 runs each; before = `git show HEAD:`
`evaluate.py`/`greedy.py` loaded in place of the working-tree modules, after =
current code): ordinary free-planet activation 2.02 s median -> 1.96 s (**-3 %**,
within the 10 % bound); stronger fleet 1.82 s -> 1.91 s (+5 %); multi-zone open
fight 9.53 s -> 10.26 s (+8 %, both dominated by simulated combat itself, zone-odds
cache reuses the unchanged zones); agenda vote with 5 voters left 0.10 s -> 0.37 s
(**+0.27 s absolute** - the play-out applies abstain/count/settle per remaining
seat; reported honestly, no percentage bound claimed for this position).

New tests: probe positions beside strip-home; Executive Order position; producing-
is-wrong position; `_resolve_agendas` tie (speaker first tied outcome + vote-based
adjustments) and top-voter offer (arms_reduction, PAX) unit tests in
`test_greedy.py`; hidden-cards-of-others order test; real `value()` change tests
(build/buy/take) replacing the JSON-number comparison; `home_threat` share unit
tests (undefended/ship-defended/ground-only/matched/neutral/in-home/lost home) and
`open_combat_losses` unit tests (likely loser, retreat scope, coexistence vs
invasion, configured draw share) in `tests/test_engine_evaluate.py`. The vote
fixtures in the positions file now carry `controlled_planets` (the shared
`_voting_state` helper in `test_legal_choices.py` is untouched). The relic-forge
test asserts the relic/fragment term moves exactly and the total gain is at least
the configured identity (a spendable pseudo-planet may add on top; the old exact
identity was worker-order fragile).

### Anti-vacuity (Attempt 2)

1. Home share caps removed (`_DEFENDED_SHARE_CAP`/`_GROUND_ONLY_SHARE_CAP` = 1.0):
   `test_greedy_does_not_park_beside_a_rivals_home[3]` FAILED (greedy activated the
   empty system beside p2's home) and
   `test_home_threat_is_a_bounded_share_of_the_homes_worth` failed with
   `assert -4.5 == -1.5` (tests/test_engine_evaluate.py:264). Restored (0.25/0.75).
3. Agenda speaker replaced by the round speaker (`state.speaker_id` in the tiebreak
   and count branches): `test_greedy_votes_decidingly_under_executive_order` FAILED
   with abstain first on all three seeds (the Executive Order outcome never landed).
   Restored (`agenda_phase.agenda_speaker`).
4. Applied-vote recording disabled (`record_votes` returns immediately):
   `test_resolve_agendas_breaks_a_tie_with_the_speaker_first_outcome` FAILED with
   `assert {} == approx({'p3': 3.375, 'p1': 4.725})` (test_greedy.py:685).
   Restored.
6. Retreat skip widened to every zone/system (`if side in retreating: continue`):
   `test_open_combat_losses_skip_a_retreating_side_only_in_its_combat` FAILED with
   `KeyError: 'p1'` at tests/test_engine_evaluate.py:344 (the other system's fight
   was wrongly exempted). Restored (space zone of the combat's position only).

Attempt-2 QA (all run in this session, no code edits during the runs):

- `uv run pytest -q -n auto tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/engine/test_compute.py tests/engine/test_layer_guard.py tests/test_pax_gate_objectives.py tests/test_engine_evaluate.py`
  -> **129 passed** in 91 s.
- `uv run ruff check src/engine tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/test_engine_evaluate.py`
  -> all checks passed.
- `uv run mypy src/engine tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/test_engine_evaluate.py`
  -> success, no issues (23 source files).

Skipped: none of the ticket's `## QA` plus `tests/test_engine_evaluate.py`. No
arena, fuzz, whole bot games or full suite. Backend restart still needed.

### Attempt 3

Rework 2 corrections to the Attempt 2 text above: the home-threat term no longer
judges rivals (decider only, caps now in `engine_config.json`); an unresolved
agenda no longer scores -inf; Executive Order spends are charged in full (no
readying follows an Executive Order); the draw-share test now reads the config
through `greedy()` params; the hidden-cards test is deleted (it compared two
identical observations and proved nothing - the play-out reads only the
determinized state by construction, and pause/required coverage now pins the
play-out behaviour directly).

Changes: `evaluate.value` gained `count_home_threat` (rivals are valued with it
off, in both `evaluate` and greedy's adjusted evaluation); the share caps moved
to `home_defended_share_cap`/`home_ground_only_share_cap` in the configuration
(same values 0.25/0.75, no weight changed this round); structures (dock, PDS)
no longer count as home defence (`ship_roles.ground_types` decides, and
`ground_forces_value` now reuses `_ground_cost`); `_is_ground_fight` passes
`invasion.declared` and prices a planet only when the invader is one of its two
sides. In the play-out: `simulate.pass_open_pauses` (new helper in
`src/engine/simulate.py`, jumps only the table's own clock past the window end so
the normal core release path runs on the next apply - real state, clock and live
windows untouched) runs before every default step; a forced voter
(`agenda_phase.required_outcomes`) gets its cheapest legal required vote; an
agenda opened by the candidate itself (Executive Order as an action) is
snapshotted after the candidate and resolved; vote planets are attributed to
their owner at the moment of the vote and only vote planets are ever
un-exhausted; Executive Order spends keep the full exhausted charge. The
attack-one-destroyer position's setup change from Attempt 1 is named here as
required: it sets `strategic_cc = 0` (no Orbital Drop available), so the
position tests the attack itself. One shared `_fill_controlled` helper now
serves both test files; "producing is wrong" also requires producing to be legal.

Positions after (live parameters, seeds 0/1/2): all 21 pass 3/3 - the 20 of
Attempt 2 (probe positions rebuilt on p2's real three-planet home, destroyer-
defended at lead 1 and undefended at lead 3, both now demanding the free
planet's system activation, so a pass fails too) plus the new forced-vote
position. New unit tests: reaction pause with two human seats, required
remaining voter, stuck-agenda finiteness, candidate-opened Executive Order
pricing, Executive Order full charge, draw share through `greedy()` params,
declared/other-planet ground fights, structures-are-not-defence.

Timings (one decision, seed 0, 2 runs, medians; before = `git show HEAD:`
modules as in Attempt 2): ordinary free-planet 1.69 s -> 1.83 s (+9 %, within
the 10 % bound); stronger fleet 1.72 s -> 1.65 s (-4 %); multi-zone fight
8.84 s -> 9.44 s (+7 %); agenda vote with 5 voters left 0.07 s -> 0.38 s
(+0.31 s absolute); agenda-pause lookahead (one candidate, real protective
pause) 0.12 s -> 0.32 s (+0.20 s absolute).

### Anti-vacuity (Attempt 3)

1. Rivals counted for home threat again (`count_home_threat=True` in `evaluate`
   and greedy's adjusted evaluation): the defended probe position FAILED with
   `tactical_activate {'position': '303'}` first on all three seeds (parking
   beside p2's real home won). Restored (decider only).
2. `pass_open_pauses` call removed from the play-out:
   `test_resolve_agendas_lets_a_reaction_pause_pass` FAILED with
   `assert resolved` (False, tests/engine/test_greedy.py:753). Restored.
3. Required-outcome branch disabled (forced voter abstains anyway):
   `test_resolve_agendas_gives_a_forced_voter_its_required_vote` FAILED with
   `assert resolved` (False, tests/engine/test_greedy.py:792). Restored.
4. `-inf` restored for unresolved agendas in `_lookahead`:
   `test_lookahead_values_an_agenda_it_cannot_finish` FAILED with
   `assert (-inf == -inf and inf != inf)` (tests/engine/test_greedy.py:828).
   Restored (valued as it stands, reported via the play-out's return).
5. Candidate-opened agenda snapshot disabled:
   `test_lookahead_prices_an_agenda_the_candidate_opens` FAILED with
   `assert 1.8222 > (1.8222 + 10.0)` (tests/engine/test_greedy.py:851).
   Restored.
6. Executive Order spends un-exhausted again (`not executive` guard removed):
   `test_resolve_agendas_charges_executive_order_spends_in_full` FAILED with
   `assert 'mr' in []` (tests/engine/test_greedy.py:894). Restored.

Attempt-3 QA (all run in this session, no code edits during the runs):

- `uv run pytest -q -n auto tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/engine/test_compute.py tests/engine/test_layer_guard.py tests/test_pax_gate_objectives.py tests/test_engine_evaluate.py tests/engine/test_simulate.py`
  -> **151 passed** in 367 s.
- `uv run ruff check src/engine tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/test_engine_evaluate.py`
  -> all checks passed.
- `uv run mypy src/engine tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/test_engine_evaluate.py`
  -> success, no issues (23 source files).

Skipped: none of the ticket's `## QA` plus `tests/test_engine_evaluate.py` and
`tests/engine/test_simulate.py` (touched `simulate.py`). No arena, fuzz, whole
bot games or full suite. Backend restart still needed.

### Attempt 4

Rework 3, eight findings. No weight, position or core file changed. This replaces what
Attempt 3 says about `pass_open_pauses`, structures, the caps and the two parking cases.

1. Windows: `simulate.pass_open_windows` (exported, replaces `pass_open_pauses`) closes every
   open pause and Sabotage hold through `Table.apply`, so core passes, releases, resolves the
   held card and settles. A window with an end closes by the table's clock; one without (one
   human seat) by that person's pass. It runs before a step picks its move or lists candidates.
2. Unresolved play-out: `_lookahead` reports it, `greedy()` puts it in `DecisionResult.error`
   and logs a warning. `fallback` stays `False` and the computed order stands. The arena already
   counts `error` (in its fallback column). The shared test runners fail on any `error`. An
   agenda in REVEAL or COMPLETE has no vote left and is not an error; one without a valid
   outcome is discarded by the speaker.
3. Vote owner: votes are recorded before each step, so the candidate's own vote is attributed
   before the outcome can move the planet.
4. Forced voter: the duplicated spend rules are gone; `_cheapest_required_vote` reads the
   seat's legal candidates. They list only the three largest single values, so the smallest
   planet is read from all of them together (tested with four values).
5. Executive Order: new check through `_lookahead`.
6. Caps: the numbers live only in `engine_config.json`; `weights_from` carries them to every
   caller of `evaluate`. The one default, for a configuration without them, is "no cap" (1.0).
7. Dock: the `ground_only` filter is dropped. No `spacedock`/`pds` in the data has a cost, so
   it changed nothing for them; `test_structures_have_no_printed_cost` guards that.
8. One parking case is left (defended home, the one that failed in Attempt 3's anti-vacuity).
   The offer filter is one condition. R65 65.8 and the docstrings are corrected.

Files: `src/engine/algorithms/greedy.py`, `src/engine/evaluate.py`, `src/engine/simulate.py`,
`src/engine/compute.py` (only the docstring of `DecisionResult.error`; not on the ticket's
list), `docs/rules/R65.md`, `tests/engine/test_greedy.py`,
`tests/engine/test_greedy_positions.py`, `tests/engine/test_simulate.py`,
`tests/test_engine_evaluate.py`.

Timings (seed 0, median of 5 runs; Attempt 3 measured once before the edits, Attempt 4 three
times after them):

| Decision | Attempt 3 | Attempt 4 |
| --- | --- | --- |
| ordinary (6 candidates) | 1.72 s | 1.88 / 2.03 / 1.97 s |
| three open fights (31 candidates) | 14.49 s | 15.43 / 15.49 / 15.16 s |
| vote, one human seat (13 candidates) | 0.22 s | 0.19 / 0.19 / 0.22 s |
| vote, two human seats (13 candidates) | 0.22 s | 0.19 / 0.24 / 0.18 s |
| one lookahead with a real solo pause | 7-10 ms, stuck 9/9 | 18-22 ms, stuck 0/9 |

The ordinary row reads 9-18 % slower, over the 10 % bound in two of three runs. An interleaved
comparison (8 runs each, Attempt 3's home-threat code rebuilt) gave medians 1.90 s and 1.98 s,
minimums 1.75 s and 1.71 s. The home-threat term, the changed code on that path, takes 0.65 ms
per decision (1.02 ms before), so I read the difference as machine noise. The last row's
"Attempt 3" is its helper swapped into today's code: faster only because it stopped early.

### Anti-vacuity (Attempt 4)

Each fix was undone by editing the file, the tests run, the file restored, the tests run again.

1. Fix 1, no person passes (clock only): 5 FAILED, all "one human" cases, e.g.
   `test_pass_open_windows_closes_a_pause[one human]` with the `ReactionPause` still open and
   `test_resolve_agendas_lets_a_sabotage_window_pass[one human]` with `assert False` (resolved).
   Restored: 13 passed. Call removed from the play-out: 6 FAILED (every pause and Sabotage
   case of `test_greedy.py`). Restored: 6 passed.
2. Fix 2, `error` not passed on:
   `test_an_agenda_that_cannot_finish_is_reported_not_swallowed` FAILED with
   `assert None is not None`. Restored: 1 passed.
3. Fix 3, votes recorded after the step:
   `test_resolve_agendas_charges_the_owner_at_the_moment_of_the_last_vote` FAILED with
   `assert {'p1', 'p3'} == {'p2', 'p3'}`. Restored: 1 passed.
4. Fix 5, `executive` not passed by `_lookahead`:
   `test_lookahead_keeps_an_executive_order_spend_exhausted` FAILED with `assert 0.0 == -6`.
   Restored: 1 passed.
5. Fix 6, caps not carried by `weights_from`: 3 FAILED, e.g. `assert -4.5 == -1.5`.
   Restored: 3 passed.

Not mutated: fix 4 (the forced-voter test now demands the smallest of four planets), fix 7 (a
removed filter) and fix 8.

Attempt-4 QA (no edits during the runs):

- `uv run pytest -q -n auto tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/engine/test_compute.py tests/engine/test_layer_guard.py tests/engine/test_simulate.py tests/test_pax_gate_objectives.py tests/test_engine_evaluate.py`
  -> **166 passed** in 368 s.
- `uv run ruff check` and `uv run mypy` on `src/engine` and the four changed test files -> clean
  (24 source files).

Skipped: arena, fuzz, whole bot games, full suite. Backend restart still needed.

### Attempt 5 - brief, user's yes of 2026-12-24

One small round by Opus (`claude-agent/opus#high`) on the uncommitted code of Attempt 4; the user allowed it beyond the night limit.

- `simulate.pass_open_windows` reads `state.players[pid]` for every id in `window.eligible`. An eliminated player leaves `state.players` but not a window
  that is already open. Skip such ids, as `reaction_window._people` does, plus one test with such an id.
- `docs/rules/R65.md` 65.8, home threat: the user confirmed on 2026-12-24 that the term counts only for the deciding seat, never for rivals. Replace
  "ASSUMPTION (orchestrator decision, T-0899 rework 2)" there with "user decision 2026-12-24"; the reason stays.
- Then only the ponytail review, the ticket's `## QA` once by the orchestrator, commit. Never stage T-0886 files with it.

### Attempt 5 - result

- `src/engine/simulate.py`: the scan for the waiting person in `pass_open_windows` skips ids that
  are no longer in `state.players`.
- The Sabotage hold can carry the same id: `elimination.eliminate` clears neither
  `reaction_pause` nor `held_play`. Both windows go through that one scan, so the one guard
  covers both.
- The skipped player never passes, so core's `all_passed` stays false. Once the last person has
  passed, the window therefore gets an end and closes by the table's clock.
- `tests/engine/test_simulate.py`: `test_pass_open_windows_skips_an_eliminated_player`, cases
  `pause` and `sabotage hold`. Two human seats have not answered, core's `eliminate` removes the
  first one listed, and the window then waits for the other.
- `docs/rules/R65.md` 65.8, home threat: now "User decision 2026-12-24"; the warning sign went
  with the word ASSUMPTION. The reason is unchanged.

QA: `uv run pytest -q tests/engine/test_simulate.py` -> **25 passed** in 351 s; `uv run ruff check`
and `uv run mypy` on `simulate.py` and `test_simulate.py` -> clean.

Skipped: the ticket's full `## QA` (the orchestrator runs it). Open questions: none. Backend
restart still needed.

### Anti-vacuity (attempt 5)

Guard line edited out of `simulate.py`, `-k pass_open_windows` run: 2 FAILED (`[pause]` and
`[sabotage hold]`), both at `state.players[pid].control_type` with `KeyError: 'p2'`; the other 7
passed. Guard restored by editing: all 25 tests of the file passed.

### Orchestrator close (2026-12-24)

- Review of attempt 5 (Opus, user decision 2026-12-24): `ponytail-reviewer` APPROVE. Its small leftovers are step 10 of T-0897.
- QA, once: the ticket's pytest files plus `test_simulate.py` and `test_engine_evaluate.py` -> 168 passed in 229 s; `ruff` and `mypy` clean.
- Not done: full pytest suite (once per step of the queue), whole bot games.
