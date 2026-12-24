# Hidden bugs hunt (T-0912) - report

2026-12-24, attempt 4. Four kinds, each bug shown by a strict-xfail test or
listed as a suspicion. No fixes in this ticket. Official content decides (v1);
PAX finds are in their own table. Ruling lines are `docs/rules_tirules/` or the
named card-data file unless stated. Every number of hooks, forms and cards is a
snapshot of 2026-12-24: the tests compare names, not numbers, so a new card
does not have to change them.

## New finds (official)

| # | Kind | Component | What the player sees | Ruling | Code | Test | Likelihood |
|---|---|---|---|---|---|---|---|
| C-1 | C | Mentak Corsair (breakthrough cruiser) | A Corsair carrying 2 infantry fails the capacity check (the move reports 1 capacity instead of 2) | Corsair card `assets/data/breakthroughs/te_breakthroughs.json:196` ("Corsair [Cost 2, Combat 6, Move 3, Capacity 2]") and unit data `assets/data/units/te_units.json:345` (`capacityValue: 2`, upgrades Cruiser II) | flag-dropping sites below, beside the central `src/core/combat.py:154-162` `player_variant` | `tests/test_hidden_bugs_found.py::test_corsair_capacity_ignores_breakthrough` (through `capacity.capacity_report` with state + player) | Low: needs Mentak breakthrough unlocked + Cruiser II + a full Corsair; then such a move is refused |

### C-1 sites: every `resolve_unit_variant` call that drops the breakthrough flags

`resolve_unit_variant` defaults `breakthrough_unlocked/flipped` to False
(`src/core/combat.py:63-70`); only the breakthrough units (`mentak_cruiser3`,
`naaz_voltron`) care. 69 call sites in `src/`; 40 pass the flags, 29 drop them
(counted by AST scan, then read). "Noticeable" = the site reads a stat that
differs between the breakthrough variant and the unit under it for a real
player (Corsair: capacity 2 vs 1, move 3 vs 2, name; Eidolon Maximum: cost
none vs mech 2, name).

| Site | Player available at the site | Noticeable? |
|---|---|---|
| `src/core/capacity.py:104` `_variant_value` (used by `capacity_report`/`ship_capacity`, whose callers have state + player) | via caller | **Yes - capacity (the C-1 test path)** |
| `src/core/movement.py:484` `_capacity_provided`, `:507` `_capacity_used` (`_capacity_provided` already takes optional state/player_id) | optional params | **Yes - movement capacity** |
| `src/core/fleet_pool.py:181` `unit_cost`, `:192` `unit_name` | yes (state + player_id parameters) | **Yes - cost/name (Scuttle gain reads `unit_cost`); Corsair cost is 2 either way, Eidolon Maximum differs** |
| `src/core/production.py:316` `_unit_production_value`, `:758` `_order_cost`, `:1033` `validate_production` | state (and player_id at :1033) | **Yes for cost/production reads of mech/cruiser variants** |
| `src/core/production.py:946` `_validate_war_sun_owned` | yes | No - war sun is not a breakthrough variant |
| `src/core/capture.py:171` `unit_label` | yes (state + owner) | Name only (display) |
| `src/core/elimination.py:77` `_has_production_unit` | yes | Internal check; only if it reads cost/capacity of a breakthrough unit |
| `src/core/tactical.py:785` `production_help` | yes | Help text path; not verified beyond the call |
| `src/core/retreat.py:325` `retreat_load` | yes | **Yes if it reads move/capacity for retreat loads** (not traced further) |
| `src/core/faction_components.py:405,416` `action_units` | yes | Unit lists for faction actions; name/cost reads possible |
| `src/core/hooks/action_cards_units.py:114` `_pax_lucky_cost` (PAX) | yes | PAX table material; cost read |
| `src/core/hooks/card_targets_economy.py:230`, `src/core/hooks/factions/argent.py:587`, `cabal.py:323`, `ghost.py:395`, `ghost.py:1008` | yes | Target/option lists; noticeable only where the read stat differs |
| `src/core/hooks/factions/l1z1x.py:1005` (PAX), `nekro.py:387` `_z_flagships` (deliberate flagship fallback with no techs), `nomad.py:622` `flagship_values`, `saar.py:402` `_move_value`, `saar.py:1219` `_healthy_sustainers` | yes | Move-value reads (`saar.py:402`) noticeable for a Corsair-class variant; the rest not traced to a differing stat |
| `src/engine/evaluate.py:121`, `src/engine/legal_tactical.py:102`, `src/engine/prescore.py:149` (`_unit_cost`/`_production_score`) | player object / none | Bot scoring only - no direct player-visible error |

## Known-family extensions (not counted as new)

The 2026-12-24 backlog (`docs/tickets/QUEUE.md` ## Backlog) already lists the
Mirror Computing family: `payment.can_pay` (`src/core/payment.py:260`) and the
forms of Impersonation, Plagiarize, Pirate Fleet, Titan Prototype, Yin,
Empyrean (also `_funds`) and Saar count a Mirror trade good as 1. Two further
gates of the same family were not in that list; they carry tests here but are
**not** counted as new finds:

| # | Kind | Component | What the player sees | Ruling | Code | Test |
|---|---|---|---|---|---|---|
| C-2 | C | Enigmatic Device (exploration card) | Card looks unplayable with 3 ready resources + 2 TG under Mirror Computing (reads 5 < 6; the research payment accepts 7) | Mirror Computing text (`assets/` technologies `mc`): "each trade good is worth 2 resources or influence"; central value `src/core/payment.py:81-89`; exception for TG-spend effects `docs/rules_tirules/F_mentak.md:41` (does not apply here - this is a resource cost) | `src/core/hooks/frontier_cards.py:52` | `test_enigmatic_device_gate_counts_mirror_trade_goods_at_two` |
| C-3 | C | Reveal Prototype (action card) | Reaction is never offered with 2 ready resources + 1 TG under Mirror Computing (reads 3 < 4; payment accepts 4) | same as C-2 | `src/core/hooks/reactions_combat.py:713` | `test_reveal_prototype_gate_counts_mirror_trade_goods_at_two` |

## Known, not counted (2026-12-24 backlog + T-0911)

From `docs/tickets/QUEUE.md` ## Backlog, entries dated 2026-12-24:

1. Mirror Computing counted as 1 in `payment.can_pay` (`src/core/payment.py:260`)
   and the forms named under C-2/C-3 above.
2. Default payment answer ignores commodities used as trade goods
   (`src/core/offer_inputs.py` `_number_max`, `src/core/spend_forms.py:50`).
3. Prediction list shows "1" instead of the strategy card
   (`src/api/web_agenda.py:56`); rider prediction form raw outcomes
   (`src/core/hooks/reactions_agenda.py:245` `_outcome_label`, see T-0910 entry).
4. `HeldPlay.params` not redacted in the projected state
   (`src/core/visibility.py:179`).
5. "Units committed" window never names the units (`src/core/invasion.py:915`).
6. Technology window data the backend does not send: Jol-Nar Analytical
   prerequisite name; PAX Quantumcore synergy names only one pair (designer,
   T-0878 Round 2).
7. Rare "max steps" failure of
   `tests/engine/test_bot_runner.py::test_two_greedy_bots_play_a_round_in_worker_processes`
   - covered as suspicion S-9 below (reading only, as asked).

Plus T-0911 (second research in one window shows what the engine really
accepts) - kind C/D, already ticketed, not counted here.

## Kind A (wrong moment) - walk result: no new find

Walk: `tests/test_event_moment_walk.py` (shared table/grant helpers in
`tests/hidden_walk_kit.py`). Candidates (snapshot): **11 official
hooks** whose clause text names a phase but whose `where` filter does not
confine them to a named phase - the phrase match now covers "in the X phase",
"each X phase", "after the agenda phase" and multi-word forms like "at the
start of the next strategy phase", and the clause is taken from the hook's own
outcome (where/source suffix, or a `_law_for`/`_law_against` condition - the
latter keeps `agendas_laws._revolution` on its For clause, so it is correctly
not a candidate). Six official candidates are exempt in code with their card
text and sole caller (`agenda_phase._resolve`, `agenda_phase.py:1326`):
Checks and Balances Against, Arms Reduction Against, New Constitution For,
Representative Government Against, Anti-Intellectual Revolution Against
(all only schedule a next-strategy effect) and Crown of Emphidia clause 1
(status phrase is clause 2's hook). **Fired at every wrong phase** (source
granted and asserted in `owned_sources` first; leader sources unlocked, event
sources set; no agenda state outside the agenda phase), the other **5**:
`agendas_directives._execution`, `agendas_laws._arbiter`,
`agendas_laws._checks_ready`, `factions.firmament.seethe_destroy`,
`factions.firmament.seethe_reveal`. None answered at a wrong phase; none
failed to grant/parse/fire (asserted with fix-it messages). The Checks and
Balances ready hook passes because of its T-0910 condition.

Variant (PAX) candidates: **17 hooks, reported as a count only** (snapshot),
not walked under the official registry - clause extraction reads the
official text, so walking them officially would test the wrong clause.

**Not done (plainly):** clauses naming a step or a player instead of a phase
are not fired at a wrong player/step in this walk. There are 8 such hooks (two
PAX ones without a condition, the rest conditioned) - **counted by hand** with
a one-off regex scan, no test keeps that number; that arm of step 2 is **not
done**.

## Kind B (hidden information too early) - walk result: no new find

Walk: `tests/test_hidden_information_walk.py`. Arms: base/combat/invasion tables
x viewers (effect forms: 4 arms; event-offer forms: 7 arms - the 5 table arms
plus an agenda arm (agenda id from the hook's `where`, step RESOLVED) and a
granted arm (p1 really owns the source: unit or planet on the table, leader or
breakthrough unlocked; real active-effect id in ctx)), generic rich
context per hook (`hidden_walk_kit.generic_ctx`, incl. event/moment keys).
Mutation (`hidden_walk_kit.mutate_hidden`): the field list is taken from
`src/core/visibility.py` itself (`_PRIVATE_LIST_FIELDS`) - every private field
is seeded non-empty for the other players (agenda peeks really seeded) and
changed at equal public counts, claimable objectives and revealed secrets
included (`project_counts` does not count claimable objectives, and revealed
secrets keep their length, so no public count depends on their contents);
hidden decks (action/secret/agenda/relic replaced, stage I/II and exploration
piles incl. frontier reversed). A dedicated test asserts every private field
was non-empty and differs after the change, and the walks assert the public
hidden-card counts are identical before/after in every arm. No silent skips:
empty/raising/differing hooks are compared **by key set** against the expected
lists in `tests/hidden_walk_kit.py`, with fix-it messages.

Numbers (snapshot of 2026-12-24, attempt 4):

- Effect forms: **166** (`rh.all_input_keys()` 164 + the 2
  `register_ability_inputs` forms `technologies:htp`/`technologies:pa` via
  `rh.all_abilities()`): 158 checked, 8 empty (named in
  `EXPECTED_EMPTY_EFFECT_FORMS`, incl. Lie in Wait's no-choice play form,
  R53 53.6), 0 raising, 0 differing.
- Event-offer forms: **710 hooks** with inputs. Of these, **343 are
  condition-toggle-only wrappers with no real inputs function** - left out by
  structure (`kit.has_real_inputs_fn`, pinned by its own test), not by list.
  Of the remaining **367 with a real inputs function**: 263 checked, **88
  empty**, **11 raising**, 5 legitimately differing (named in
  `EXPECTED_DIFF_EVENT_HOOKS` with their texts: Minister of Policy deck pool,
  Lie in Wait pick R53 53.6, Mageon Implants, Spy Net, So Ata's look
  `docs/rules/R62.md:331`).
- Granted arm: **362 of the 367** hooks. The other **5 are not checked by that
  arm**: the Uncharted Space planets Silence, Echo, Domna, Prism and Tarrock,
  which are not in the official registry. An official hook that cannot be
  granted fails the walk with the reason.
- The reasons "observed: ..." in the expected lists say what a form did on the
  generic tables. They are not statements about the card: with its real context
  such a form may have choices, and those were not checked.
- Forms that read hidden cards and are now reached: The Obsidian (viewer at the
  limit of 3 secret objectives, filled deck) and the agenda note queue (active
  effect with a queue); neither depends on what the viewer may not see.
- Playability: **142 official action cards** (sources from the registry's
  active source list `enabled_sources`, no tuple in the test), 0 differing,
  0 raising. Reaction cards with their window open: the 4 Sabotage cards during
  a held window. The other **96 reaction cards** are not walked with their
  windows open.

Not checked within B: variant (PAX) effect inputs; offer forms that only build
under their real event context beyond the generic/agenda/granted arms (the
88 empty + 11 raising hooks are named, not fired with their real contexts);
frontend rendering of forms; `visibility.py` projection fields beyond the
known `HeldPlay.params` item.

## Kind C (same rule twice) - how much was checked

Direct-write scan of `src/` (by script): trade-good/commodity writes only in
`src/core/economy.py`, command-token writes only in
`src/core/command_tokens.py`, planet-owner writes only in `src/core/control.py`
(+ God-Mode `board_edit.py`), victory-point writes only in the central
`src/core/objectives.py:443` `award_points`. Kind C here is duplicated
*calculation*, hunted by reading the centrals of R43.1a against their neighbours
in `src/core/`, `src/api/`, `src/engine/` and the frontend offer deciders.

Found: C-1 above (unit-variant resolution without breakthrough flags - 29
flag-dropping sites beside the central `player_variant`, table above). The
Mirror gates C-2/C-3 are the same shape (raw TG count beside
`payment.trade_good_value`).

Checked **by reading only** (no test run for these; marked as such): frontend
`pickPlanets.ts` vs `payment.pick_planets` (same DP and tie-breaks);
frontend `orderCost` vs core `order_cost` (only divergence needs a positive
cost grant, which no in-tree grant produces); `capacityMath.excessFor` vs
`CapacityReport.excess_for` (identical, Fighter II branch included); agenda
`ballotVotes` vs `votes_cast` (different shape, equivalent - the
conditional-extra gate reduces to the same condition). These four are
reading verdicts, not executed comparisons.

Not checked within C: every numeric hook point (production value/cost, roll
modifiers) compared pairwise - only the variant-resolution and payment-value
families were compared on concrete inputs; frontend display-only calculations
(see suspicions S-1/S-2).

## Kind D (twice in a row) - PAX table

| # | Component | What the player sees | Ruling | Code | Test | Likelihood |
|---|---|---|---|---|---|---|
| D-1 | Seed of an Empire / Committee Formation (PAX agendas using `queue_notes`) | A receiver who should get a promissory note never gets one: the schedule reserves the first giveable note for each earlier receiver before any answer, so if the giver then legally gives a different note to the first receiver, the second receiver - whose only giveable note was the reserved one - is dropped from the queue for good | queue contract `src/core/agenda_tally.py:439-445` ("give one note to each receiver, in vote order, if able"); the restriction used in the test is Hubris, `docs/rules_tirules/F_mahact.md:18-20` ("if the only promissory note that player has is their Alliance promissory note, that player does not give anything"); PAX card texts in the PAX content set (`src/core/hooks/agendas_pax.py:949`, `src/core/hooks/agendas_pax_3.py:438`) | `src/core/agenda_tally.py:450-457` (schedule built once); handler re-check `src/core/hooks/agendas_common.py:551-552` only heals over-scheduling | `tests/test_hidden_bugs_found.py::test_second_receiver_not_dropped_by_first_receivers_reserved_note` | Low: PAX agenda + a Hubris (Mahact) receiver + giver hand order |

Mechanism that makes most of kind D safe here (verified while hunting):
`PendingOffer` stores only `ctx`, no form - `src/core/offers.py:43-46`
recomputes the form on every view and `src/core/triggers.py:1228-1234`
re-validates the answer against fresh inputs. A stale fact must therefore live
in `ctx`, in `ActiveEffect.data`, or in a precomputed queue/schedule - D-1 is
the schedule shape. Checked **by reading** and not found in that shape: two
productions in one step (limit, producers and budget re-read per `produce()`),
two agendas in one phase (outcomes and riders re-validated per card), repeated
Scuttle (effect re-counts holdings incl. duplicates), second ability use in a
combat round (`repeat_offer` callers re-check condition, inputs and counters),
repeated command-token placements (central functions re-check pool/presence),
several planets invaded (shooters, hits and control re-read per planet).

## Suspicions (no test - not finds)

- **S-1 (C, frontend - real error, no test).** The generic frontend payment
  widget counts 1 TG as 1: gate `frontend/src/api/useActionCard.ts:322`,
  display/Auto `frontend/src/domains/offers/DecisionFields.tsx:447,455`; the
  backend sends `tradeGoodValue` (`src/core/offer_inputs.py:950-953`) but the
  widget type has no such field. This is a real frontend error of the Mirror
  family (known backlog item 1, different lines). It has **no test because
  this ticket may not touch `frontend/`** (new files only in `tests/*.py` and
  the report) - a vitest would be a frontend file.
- **S-2 (C, frontend - real error, no test).** Agenda voter seats
  (`frontend/src/domains/agenda/agendaView.ts:53-56`) show planets + extra
  votes only, while the backend maximum includes Executive Order trade-good
  votes (`src/core/agenda_phase.py:942-948`, payload `tradeGoodsVotes`).
  Ballot numbers themselves are correct; seat/chamber displays undercount.
  Real frontend error, likewise **without a test because this ticket may not
  touch `frontend/`**.
- **S-3 (C, units, with question Q-1).** Naaz Eidolon Maximum (`naaz_voltron`,
  `assets/data/units/te_units.json:325`) has no printed cost. The flag-aware
  resolver (`src/core/hooks/technologies_combat.py:75-83`) yields cost 0/none;
  `src/core/fleet_pool.py:181` (no flags) yields the Eidolon mech's 2. Which
  value any cost-reading effect (e.g. Scuttle) should use is undecided - see
  Q-1. The Corsair half of the same mechanism is find C-1.
- **S-4 (D, Argent agent Trilossa Aun Mirik).** Placement form is built from the
  first matching effect's snapshot (`src/core/hooks/factions/argent.py:489-500`)
  and the answer is capped against that snapshot (`:548-560`). A second
  production landing while the first placement offer is still open would be
  shadowed - but whether a grant production can fire while that offer is open
  was not verified (`src/core/production.py:1748-1750` gates only non-grant
  production).
- **S-5 (D, PAX Preservation of Historical Sites).** Paid-exploration resume
  re-queues the snapshot `remaining` list without re-filtering
  (`src/core/exploration.py` `resume_exploration` vs `start_exploration`'s
  `explorable` filter; consumed at `src/core/hooks/agendas_pax_4.py:1862-1875`).
  The asymmetry is code-verified (against the committed file; the T-0906 diff
  in that file does not touch these functions), but no concrete intervening
  effect that changes a queued planet's facts was found. Ruling direction:
  `docs/rules_tirules/R_exploration.md:15,33` (resolve each planet fully, in
  order, legality judged per planet).
- **S-6 (D, Ixthian Artifact).** Per-zone unit counts frozen in the pause queue
  at disaster start (`src/core/hooks/agendas_directives.py:301-332`). Surplus
  counts are safe (removals cap at what is present); a unit entering a queued
  zone later would be under-destroyed. No concrete intervening effect found.
- **S-7 (D, component invasion).** Committed units per system snapshotted into
  the queue before the first system resolves (`src/core/invasion.py:939-946`).
  Same shape as S-5, no concrete cross-system changer found.
- **S-8 (D, battle).** AFB and after-roll loops fire per-player events with
  `hits` precomputed for all players (`src/core/battle.py:1050-1054` and the
  combat-roll loop). No consequential `ctx["hits"]` consumer was found in the
  time available.
- **S-9 (max-steps suspicion, reading only).** The failing test's loop
  (`tests/engine/test_bot_runner.py:1117-1129`) counts any successful POST
  (bot `step()` true, or the human seat's first accepted legal action,
  `:1091-1107`) as progress without checking that the state actually advanced
  toward the next round; the clock only advances when both fail and a timed
  window is open. A reversible two-move cycle between equivalent states -
  e.g. transaction-table open/close or boost request/withdraw
  (`src/engine/actions_social.py:86-165`) - therefore burns all 3000 iterations
  and reports only "max steps". Dice randomness is not the variable: the test
  fixes `rng_seed=7` (`:205`). What varies per run is worker-process
  hash/order behaviour (fresh processes under xdist) and decision timing
  (10s deadline, `:620`), which fits "once, then passed 21 times". Fix
  direction (not done here): print the last moves and the state seq/hash when
  the cap is hit, as the backlog entry already suggests.

## Questions

- **Q-1 (from S-3).** What should the Eidolon Maximum (Naaz breakthrough mech)
  cost where a cost is read (Scuttle gain, fleet-pool hints)? The data prints
  no cost for `naaz_voltron`; the mech under it costs 2. No tirules line found
  stating the intended value - left undecided, not guessed.

## What was not looked at

- Whole bot games, fuzz, arena (out of scope by the 2026-12-23 rule).
- Frontend behaviour beyond the offer-deciding calculations named above
  (look-only defects are out of scope; S-1/S-2 are calculation defects noted
  while reading, with no frontend test written - this ticket may not touch
  `frontend/`).
- Kind A player/step-scope restrictions (the 8 hooks counted by hand are not
  fired); kind B variant inputs and context-bound offer forms (the 88 empty + 11
  raising hooks are named, not fired with their real contexts); kind C numeric
  hook points beyond the two families compared; kind D shapes listed as
  suspicions S-4..S-8.
- Files under active parallel edit (T-0906: `queued_plays`, `reaction_window`,
  `reaction_pause`, `game_state`, `exploration`) were read at their committed
  version where a finding depended on them (S-5); no finding rests on the
  uncommitted diff.
