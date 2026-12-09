# Official fuzz audit: 80 random games, 2026-12-09 (attempt 2)

Ticket: T-0252. Finds and records only; nothing in `src/` was changed. Attempt 2 fixes the
harness defects found in review (deal rotation, usage counters, relic copy numbers, index
grouping, stale/racing snapshots, key names and urgency order) and re-runs the same sized audit.

## Run

```
uv run python -m tests.engine.fuzz --content official --scenario all --faction all \
  --deal-rotation --games 80 --until-vp 10 --rounds 9 --jobs 10 --web-data-every 5 \
  --illegal 0.1 --components --coverage-gate \
  --dump-windows fuzz_reports/windows --out fuzz_reports/official --record
```

- 80 games, 106 935 steps, **8 failed**, **63.1 min** wall time (12 logical CPUs, 10 workers).
- Every game used all seven scenarios (`--scenario all`) and rotated every implemented faction
  (`--faction all`), 3-6 players, `--until-vp 10 --rounds 9`, invariants after every step,
  web-data for every seat every 5 steps, illegal-mutation probe on 10 % of the steps.
- Artefacts: `fuzz_reports/official/run.log`, one bundle per failure
  (`fuzz_reports/official/fuzz_<scenario>_seed<N>.json`), `components_never.txt`, and the window
  snapshots below. `--record` added the 8 new seeds to `tests/engine/fuzz_seeds.json`.

### Sizing (step 4)

Five games with the same flags, run one at a time: 316.8 / 118.0 / 228.9 / 362.1 / 377.2 s
(1403 s for 5 games, 281 s per game). In parallel the long games slow down (15-25 min), so the
measured throughput is ~1.3 games/min on 10 workers: 110 games took 84 min in attempt 1, and
80 games took 49.4 min (attempt 1) / **63.1 min (attempt 2, the deal rotation now resolves each
gain through the API, which adds steps)** - "about 60 minutes" as the ticket asks.

### Replay

Every failure below is reproduced by its bundle with the exact command (same seed, same step
count, same failure), verified after the run:

```
uv run python -m tests.engine.fuzz --replay-file fuzz_reports/official/<bundle> --out fuzz_reports/replay2
```

`--replay-file` re-runs the seed with the stored `params` (scenario, rounds, VP target, faction,
`deal_rotation`, `illegal`, `web-data-every`, `components`). Result of the check: all 8 bundles
failed again with the same step counts (5: 1133, 8: 681, 12: 1367, 13: 16, 15: 290, 40: 32,
53: 627, 65: 1315).

## Findings

### 1. Hit-assignment window deadlocks when a relic grants Sustain Damage (6 games)

| | |
|---|---|
| Signature | `stalled: round N, phase ACTION, ... window_type=<WindowType.COMBAT_ASSIGN_HITS ...>` (seed 13: `SPACE_CANNON`) |
| Last rejected action | `battle_assign: Cover exactly 2 hit(s).` / the equivalent Space Cannon assignment |
| Seeds | 5/cards, 8/random, 12/cards, 40/cards, 53/agenda (combat), 13/siege (Space Cannon) |
| Games | 6 of 80 |
| Replay | `--replay-file fuzz_reports/official/fuzz_cards_seed5.json` (and the other five bundles) |
| Pending decision | `assign_hits: assigning 2 combat hits` (3 in seeds 12 and 53, `2 Space Cannon hits` in 13) |

In every state the responder has **exactly one ship left** and that ship has a **granted**
Sustain Damage (a relic the `--deal-rotation` flag deals), e.g. seed 5
`carrier count=1, sustainable=1, granted=1`:

- `src/core/battle_units.py:622-632` (`absorbable_hits`) counts a granted Sustain Damage as one
  extra absorbable hit, so `required_hits` (`src/core/battle_units.py:596-619`) demands **2** hits
  for one ship; `src/core/space_cannon.py:1062-1064` counts it the same way;
- the loss planner `src/engine/legal_tactical.py:174-202` never uses it: line 179
  `can = unit.sustain or unit.champion_sustain` ignores `unit.granted`, and no plan
  "sustain + destroy the same (now damaged) unit" is generated - the only plan is
  `destroy: {<ship>: 1}` and covers 1 hit;
- `src/core/battle.py:1859-1863` (`plan_losses`) rejects it with `Cover exactly 2 hit(s).`, and no
  other legal candidate exists, so `BotTable.step` finds nothing and the game stalls.

Secondary diagnostic: `core/actor._timing_window_waits` (`src/core/actor.py:364-373`) reports the
**raw** pending hits, so a state that can cover 2 shows "assigning 3 combat hits" (seeds 12, 53).

### 2. Elimination leaves the turn and the windows on the removed player (1 game)

| | |
|---|---|
| Signature | `AssertionError: active player 'p3' is not a player` |
| Seed | 15/random, step 290, round 2 |
| Games | 1 of 80 |
| Replay | `--replay-file fuzz_reports/official/fuzz_random_seed15.json` |
| Invariant | `tests/engine/fuzz.py:1080` (`check_invariants`) |
| Pending decision | `p2 (arborec) react: may react: After a space combat is won` |

p3 (Naaz) was eliminated by its own `battle_assign` (it destroyed its last carrier in a space
combat); `eliminated_players` records it and `state.players` no longer holds p3, but
`active_player_id` is still `'p3'` and the winning-combat reaction window still names it.
`src/core/elimination.py:245-284` returns tokens, captured units, notes, agendas, relics and
offers (271) and re-seats the speaker, but never clears/replaces `active_player_id` (nor the
running combat/window that the removed player owned). Any rule that asks "whose turn" now sees a
player that does not exist.

### 3. A mandatory Rearmament Agreement offer deadlocks on Eidolon Maximum (1 game)

| | |
|---|---|
| Signature | `stalled: round 7, phase AGENDA, ... window_type=<WindowType.REACTION ...>` |
| Last rejected action | `offer_accept of129 {planet: naazir}` |
| Seed | 65/mixed, round 7 |
| Games | 1 of 80 |
| Replay | `--replay-file fuzz_reports/official/fuzz_mixed_seed65.json` |
| Pending decision | `p4 (naaz) decide: making a required choice; p5 (hacan) decide: making a required choice` |

The Rearmament Agreement agenda resolved FOR and opened a mandatory offer for each player
("Place 1 mech on a planet you control", `src/core/hooks/agendas_directives.py:963-979`). For
Naaz-Rokha every answer is rejected:

- `_rearm_inputs` (`agendas_directives.py:940-960`) offers only the planet (their mech reserve is
  not empty, so the "take one from the board" source is not shown);
- `_rearm_for` (`:965-979`) calls `board_reinforcements.place_unit`, which raises
  `Game effects cannot place these units of that player.` at `src/core/unit_ops.py:86-87` - the
  Eidolon Maximum forbids placing Naaz mechs with game effects (`src/core/hooks/factions/naaz.py:688-691`);
- the offer is mandatory, so declining is refused (`src/core/triggers.py:886`: "This decision is
  mandatory - choose one of the options.") and the game stalls.

The offer must not be created for a player who cannot place the unit (check the forbid point in
the outcome's condition) or must be optional.

### 4. Coverage gate: one action kind never reached

```
COVERAGE GATE FAILED - never seen and not listed: ['law_token_spend']
```

Not listed in `FUZZ_NOT_YET_COVERED`, so the gate (and the run) exits 1. `agenda_rider` was
reached this time (3 times in attempt 1, at least once now); `law_token_spend` was not.

### 5. Generator quality: the default candidate is often illegal (1217 rejected candidates)

```
rejected candidates: 1217 (default candidate rejected: technology_ability 96, tactical_end 8,
battle_assign 7, exploration_resolve 1, space_cannon_assign 1, offer_accept 1, action_card_play 1)
```

The generator's FIRST candidate (the bot's "safe move") is refused most often for
`technology_ability` with `Finish resolving the current ability first.` - the generator offers the
same free ability again while its own resolution is still pending (96 times in 80 games). Not a
crash: the driver tries other candidates and the game continues. (`--max-first-rejected` was not
part of this run; it would fail.)

### Illegal moves

**No leak.** 10 % of the steps tried a mutated action: 8340 wrong-actor, 864 bad targets, 283
negative numbers, 132 over-counts, 115 over-productions, 51 under-payments. 6420 were rejected
with 422, 3365 with 403, **0 were accepted and 0 changed the state**. 280 mutations were legal
moves by the rules and were skipped as such.

## Harness corrections (attempt 2)

- `--deal-rotation` now gains the relics **one at a time and resolves each gain's offers/windows
  through the normal API** (`_resolve_dealt_windows`) before the next gain, instead of injecting
  every relic in one batch. Batching created five Iconoclast: DEPLOY offers while the mech supply
  was still full: the "p5 has 5 mech in play" failure of attempt 1 (seed 63) was a **harness
  artefact**. With the fix, seed 63 plays 1903 steps clean; a regression test
  (`test_deal_rotation_resolves_each_gain`) fails with the same 5-mech message if the resolution
  is disabled.
  - **Residual engine question** (separate from the artefact): `triggers._drop_stale_offers`
    deliberately skips mandatory offers (`src/core/triggers.py:787`) and `triggers.accept_offer`
    re-validates the form inputs but not the hook condition (`src/core/triggers.py:819-829`),
    while `naalu.iconoclast` places the mech without a supply check
    (`src/core/hooks/factions/naalu.py:457-465`). Is a state with two mandatory offers of the same
    WHEN window reachable in a real game (two relic gains resolved by one action)? If yes, the
    same 5-mech state is reachable without the harness and needs a fix (drop the offer when its
    condition no longer holds, or cap by the supply).
- The `--components` baseline (`used_before`) is taken **after** the rotation, so a relic that was
  only dealt no longer counts as a component that fired; the never-fired list is regenerated from
  this run.
- `_rotate_relic_deck` rotates `decks.relic_copy_queue` together with the deck, so a PAX Shard
  slot keeps its physical copy number (`relics.py:211-219` numbers them in deck order); no core
  function rotates a deck, so the pairing is maintained here and guarded by a test.
- The index merge groups entries by the **content folder actually written** (an entry carries its
  own `content`), not by the command line's `--content`; a `--replay-file` game of another content
  set now lands in its own folder and index.
- `--dump-windows` refuses a non-empty `DIR/<content>` from an earlier run unless
  `--clear-windows` is passed; a worker claims one of the two slots atomically
  (`O_CREAT|O_EXCL`), writes to a temp name and renames it into place, and the merge keeps only
  saves whose `EventStore.current()` reads (a broken file is dropped and deleted).
- `_offer_kinds` no longer swallows `offer_view` exceptions: `GET /offers` would 500, so the
  fuzzer now fails the game and records the finding instead of mis-keying the window.
- The "pick a strategy card" surface is keyed as `phase=strategy` (the web-data field
  `gameState.phase` + `strategyPickCount`, `frontend/src/domains/tutorial/gameNeed.ts:130-137`),
  and a test ties every `WINDOW_SURFACES` name to a field of the emitted web-data document.
- `_primary_surface` follows the `core.actor.describe_wait_reasons` order: production grant before
  the window/offers/combat chain, exploration before invasion; a test proves a two-surface state
  is keyed on the surface `actor` waits on first.
- Snapshot file names include content and scenario
  (`<stem>__<content>-<scenario>-seed<N>.db`): the corpus holds the same seed number twice
  (11 mixed + 11 agenda, a PAX seed 11) and the old name would collide.

## Window snapshots

`--dump-windows fuzz_reports/windows` wrote **96 decision-window keys, 187 saved games** to
`fuzz_reports/windows/official/`: **91 keys with 2 saves, 5 keys with 1** (a key the second seed
never reached).

- `index.json`: key -> `files` (`.db`), the `seat` that must decide (plus all blocking `seats`),
  `step`, `round`, `phase`, the key's `segments`, and a `variants` list with every kept save's own
  seed/scenario/faction/content.
- File name: `<slug>-<key-digest>__<content>-<scenario>-seed<N>.db`. The `.db` extension is the
  format `POST /saves/load` reads (`SaveManager` accepts only `*.db`); the ticket's `.json` suffix
  would not load.
- Each file is one `EventStore` snapshot of the game at the moment the key first appeared, plus
  the game's map and seat metadata (`AppContext.map_meta`), so `/saves/load` restores the board.
  The merge verifies every listed file by opening it. The Undo history is not stored (not needed
  to show a window).

Decision-window key = the **sorted join** of the primary web-data surface (the window the player
faces first, in `core.actor.describe_wait_reasons` order) plus the open `WindowType` and the kind
of an active reaction pause. Values are the web-data names (`pendingWindow`,
`reactionPause`, `heldPlay`, `activeCombat=<kind>.<step>`, `activeInvasion=<phase>`,
`activeExploration`, `productionGrant`, `tacticalStep=PRODUCTION`,
`pendingOffers=<research|deal|pools|hyperlane|generic>`, `pendingStrategy=<step>`,
`setup=<stage>`, `status=<step>`, `agendaPhase=<step>`, `thundersEdge=<ingress|placement>`,
`transactionTables`, `phase=strategy`).

### Reached

The "keys" column counts how many of the 96 keys **contain** that surface (a key can contain two:
its primary plus an open window/pause), not how many distinct windows of that surface exist.

| Surface | Keys | Notes |
|---|---|---|
| `pendingWindow` | 34 | all 7 `WindowType` values reached (incl. CAPACITY and FLEET_POOL) |
| `reactionPause` | 25 | all 6 pause kinds reached (`strategy.action.when`, `agenda.revealed.after`, `combat.won.after`, `unit.sustain_damage.after`, `phase.end`, `economy.commodities_replenished.when`) |
| `pendingStrategy` | 18 | 18 primary-ability steps |
| `heldPlay` | 16 | Sabotage window |
| `setup` | 6 | SECRETS, CUSTODIANS, OBJECTIVES |
| `activeCombat` | 6 | space + ground, steps AFB / ROLL / RETREAT / DONE |
| `agendaPhase` | 6 | all 6 agenda steps |
| `productionGrant` | 6 | a card's one-shot production |
| `activeInvasion` | 5 | all 5 phases |
| `status` | 3 | all 3 status steps |
| `pendingOffers` | 2 | `generic`, `research` |
| `thundersEdge` | 2 | ingress and placement |
| `activeExploration`, `tacticalStep`, `phase` | 1 each | |

### Known but not reached

- `transactionTables` - the transaction-table invite. The driver's autonomous seats never open a
  table (`table_open` is in `FUZZ_NOT_YET_COVERED` as an autonomous-seat-only action); the
  `cards`/`mixed` scenarios accept ordinary offers but create no table. T-0258 (flow scenarios) or
  T-0256 should cover this invite.
- Offer class `deal` (a cooperative "use my component, I pay" offer, RULES 54.15), `pools`
  (Predictive Intelligence's token split) and `hyperlane` (Absol Hyperlane Development Program)
  never appeared. `hyperlane` cannot appear on the official set at all
  (`agendas:absol_hyperlane` is a PAX component), so it is a PAX-only key (T-0253).
- Battle steps `ANNOUNCE`, `ASSIGN` and `TRIGGERS` have no `activeCombat=<kind>.<step>` key of
  their own: while they are open, the timing window is the primary surface, so the state is
  saved under `pendingWindow=COMBAT_RETREAT` / `pendingWindow=COMBAT_ASSIGN_HITS` /
  `pendingWindow=REACTION` (with the battle overlay behind it).
- The Decision Center's optional "Available now" / "Ready" faction-ability cards are not a
  pending decision (the engine does not wait on them) and have no key; they are the component
  channel audit's (T-0254) subject.

## Components

`--components`: **484 of 745** implemented effects/hooks fired (383 hooks). The 261 never fired
are in `fuzz_reports/official/components_never.txt`:

| Category | Never fired | Notable |
|---|---|---|
| action cards | 8 | `dp1`-`dp4`, `lieinwait`, `spy`, `veto3`, `veto4` - every action card was dealt by `--deal-rotation` (see the test), so these were in a hand at least once and never played: candidates for T-0255 |
| relics | 2 | `enigmaticdevice`, `thetriad` - dealt, never fired |
| leaders | 33 | agents/commanders/heroes of factions not seated or never unlocked |
| technologies | 42 | incl. all upgrade techs (`sd2`, `cv2`, `dn2`...), `x89`, `parasite-obs` |
| abilities | 18 | faction abilities needing a precise board (`creuss_gate`, `aetherpassage`, ...) |
| explores | 78 | exploration cards whose planet/trait was not drawn |
| promissory notes | 33 | notes not traded in random play |
| breakthroughs | 3 | `deepwroughtbt`, `mentakbt`, `nekrobt` |
| planets | 6 | `custodiavigilia`, `illusion`, `industrex`, `lockedmallice`, `ordinianc4`, `phantasm` |
| units | 31 | faction-specific units of unseated factions |
| agendas / events / cards / unlocks | 8 | `agendas:covert`, `agendas:minister_industry`, `galactic_events`, `genericcards`, the unlock markers |

## Open questions (for the orchestrator, not fixed here)

1. Finding 1 (granted Sustain Damage deadlocks the assignment window): fix the planner
   (`src/engine/legal_tactical.py:179` add `or unit.granted > 0`) or stop counting granted
   sustain in `absorbable_hits` (`src/core/battle_units.py:632`,
   `src/core/space_cannon.py:1064`)? The orchestrator decides; nothing changed in `src/`.
2. Finding 2 (elimination): should `elimination.eliminate` clear/replace `active_player_id` and
   close the combat/window that pointed at the removed player, or should the fuzzer tolerate a
   removed active player? The invariant `tests/engine/fuzz.py:1080` says the state is invalid.
3. Finding 3 (Rearmament + Eidolon Maximum): gate the mandatory offer on "can place" or make the
   agenda's answer optional when the mech cannot be placed?
4. Iconoclast residual (harness artefact fixed): are two mandatory offers of the same WHEN window
   reachable in a real game? If yes, `triggers.py:787`/`:819-829` and `naalu.py:457-465` need the
   supply/condition re-check.
5. Coverage gate: list `law_token_spend` in `FUZZ_NOT_YET_COVERED` with a reason, or build a
   scenario that reaches it?
