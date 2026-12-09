# PAX fuzz audit: 96 random games, 2026-12-09

Ticket: T-0253. Finds and records only; nothing in `src/` or `tests/engine/fuzz.py` was changed.
Content set: `--content pax` (PAX 1.0 cards, decks and errata, `assets/config/pax.json`).

## Run

```
uv run python -m tests.engine.fuzz --content pax --scenario all --faction all \
  --deal-rotation --games 96 --until-vp 10 --rounds 9 --jobs 8 --web-data-every 5 \
  --illegal 0.1 --components --coverage-gate --clear-windows \
  --dump-windows fuzz_reports/windows --out fuzz_reports/pax --record
```

- 96 games, 145 076 steps, **6 failed**, **98 min** wall time (12 logical CPUs, 8 workers;
  a parallel pytest session ran part of the time).
- Every game used all seven scenarios (`--scenario all`) and rotated every implemented faction
  (`--faction all`), 3-6 players, `--until-vp 10 --rounds 9`, invariants after every step,
  web-data for every seat every 5 steps, illegal-mutation probe on 10 % of the steps.
- Artefacts: `fuzz_reports/pax_run_console.log` (the run log - `fuzz.py` writes no `run.log`),
  one bundle per failure (`fuzz_reports/pax/fuzz_<scenario>_seed<N>.json`),
  `fuzz_reports/pax/components_never.txt`, and the window snapshots below.
- `--record` added 5 seeds (4, 32, 45, 60, 78) to `tests/engine/fuzz_seeds.json`. Seed 16/mixed/pax
  was **not** added: an older seed 16/mixed/pax entry already exists in the corpus, and
  `record_failures` dedupes on seed+scenario+content (`tests/engine/fuzz.py:1774-1782`). Its bundle
  replays fine; only the corpus entry is missing.
- The coverage gate **passed** (no `COVERAGE GATE FAILED` line): on PAX every unlisted action kind
  was reached, including `agenda_rider` (3) and `law_token_spend` (57). The run exits 1 only
  because of the six failures.

### Sizing (step 1)

Five PAX games with the same flags, run one at a time: 197.0 / 80.0 / 187.8 / 204.6 / 376.6 s
(1046 s for 5 games, 209 s per game). Scaling T-0252's measured throughput by game cost and worker
count (8 instead of 10) predicted ~55 min for 96 games. The run took **98 min** (~1.0 games/min):
PAX games are heavier than the sample suggested (several games took 15-20 min under parallel
load) and the pytest session shared the CPU. 96 games is the sized run; the wall time is a
documented deviation from "about 60 minutes", not a different run.

### Attempts

The first launch was killed by a 90-minute tool timeout after 92 of 96 games (no summary, index
or record). The whole run was repeated with a 3-hour limit and `--clear-windows`; it finished all
96 games. Both runs produced the same six failures on the same seeds and step counts (the first
run's bundles were overwritten by the second).

### Replay

Every failure is reproduced by its bundle, verified with the exact command (same seed, same step
count, same failure):

```
uv run python -m tests.engine.fuzz --replay-file fuzz_reports/pax/<bundle> --out fuzz_reports/replay_pax
```

`--replay-file` re-runs the seed with the stored `params` (scenario, rounds, VP target, faction,
`deal_rotation`, `illegal`, `web-data-every`, `components`). Result of the check: all 6 bundles
failed again with the same step counts (4: 731, 16: 736, 32: 1349, 45: 434, 60: 1629, 78: 674).

Seed 4 stalled in the STRATEGY phase during the 5-game timing sample as well; with the fixed
fuzzer it reproduces at 731 steps, round 4 (finding 3 below), so it is a real failure, not a
timing artefact.

## Findings

### 1. Commodity value can fall below held commodities (3 games)

| | |
|---|---|
| Signature | `AssertionError: p5.commodities 5 > value 3` (seed 16) / `p1.commodities 3 > value 2; p2.commodities 3 > value 2` (60) / `p1.commodities 3 > value 2` (78) |
| Seeds | 16/mixed (p5 hacan), 60/agenda (p1 titans, p2 keleresm), 78/random (p1 keleresx) |
| Games | 3 of 96 |
| Replay | `--replay-file fuzz_reports/pax/fuzz_mixed_seed16.json` (and `fuzz_agenda_seed60.json`, `fuzz_random_seed78.json`) |
| Invariant | `tests/engine/fuzz.py:1075` (`check_invariants`, commodities vs `economy.commodity_value`) |

The effective value is read through `economy.commodity_value` (`src/core/economy.py:211-223`),
not the raw sheet field. In seed 16 p5 (Hacan) has `commodities 5`, raw `commodity_value 6`,
**effective 3**; it holds `absol_plenaryorbital` and the `convoys` promissory note. In seed 60
every player sits at 3 commodities (p1/p2 raw value 2, p3 4, p4 3, p5 0), in seed 78 p1 has
commodities 3 with raw value 2. The pattern is a value that was 3 at replenish time and later
reads lower: `commodity_value` takes the minimum of every `economy.commodity_value_set` pin and
ignores modifiers while a pin is in play, but the excess is only returned by explicit
`cap_commodities` calls (e.g. Economic Equality "For", `src/core/hooks/agendas_pax.py:423-435`) -
nothing caps held commodities when the effective value drops afterwards.

### 2. Command tokens disappear from the pools (1 game)

| | |
|---|---|
| Signature | `AssertionError: p3 command tokens 14 != 16 at start` |
| Seed | 45/combat, step 434, round 2 |
| Games | 1 of 96 |
| Replay | `--replay-file fuzz_reports/pax/fuzz_combat_seed45.json` |
| Invariant | `tests/engine/fuzz.py:1299` (`Invariants`, via `command_token_totals` `:1132-1143`) |

p3 (Jol'Nar at the failure state) has 4 tactical + 4 fleet + 1 strategic + 5 reinforcements = 14
tokens, with no tokens on systems and none in a foreign fleet pool, while the game started with
16. Last accepted actions: `p4 station_convert revelation`, `p4 agenda_reveal`,
`p3 action_card_play diplo_rider {outcome: against, position: 307}`, `p2 held_release`, the three
`agenda_vote`s, `p4 agenda_abstain`, `p4 agenda_confirm`, `p4 offer_accept of53 {winner: p3}`.
Two tokens are unaccounted for - either an effect removed them without returning them, or they
were moved somewhere the invariant does not count.

> **Correction (T-0271):** the two tokens vanished in the Seed of an Empire "Against" resolution:
> the gain took all three tokens from the reinforcements first, the fleet token hit the Fleet
> Regulations cap, and its fallback took two more - no effect removed a token elsewhere.

### 3. Strategy-pick stall with one strategy card left (1 game)

| | |
|---|---|
| Signature | `stalled: round 4, phase STRATEGY, active p4, window None, ...` |
| Last rejected action | none for `strategy_pick`; the last rejections are older (`invasion_bombard: Bombardment has already been resolved`, `agenda_discard: Wrong agenda step`) |
| Seed | 4/agenda, 731 steps, round 4 |
| Games | 1 of 96 |
| Replay | `--replay-file fuzz_reports/pax/fuzz_agenda_seed4.json` |
| Pending decision | `p4 (sol) turn: picking a strategy card` |

At the stall p1, p2 and p3 already hold two strategy cards each, p4 holds `[5]`
(`strategy_choices: {p1: 2, p2: 2, p3: 2, p4: 1}`) and strategy card 3 is still unpicked
(`strategy_card_tg` lists it). The bot generates no legal candidate for p4, so the game stops
instead of either picking card 3 or advancing the phase. p4 is not passed and has no
`exhausted_strategy_cards`.

### 4. Agenda COUNTED stall: the speaker cannot confirm (1 game)

| | |
|---|---|
| Signature | `stalled: round 8, phase AGENDA, ... agenda step=<AgendaStep.COUNTED> agenda_id='seed_empire' ...` |
| Last rejected action | `agenda_confirm: Not enough command tokens in your reinforcements.` |
| Seed | 32/agenda, 1349 steps, round 8 |
| Games | 1 of 96 |
| Replay | `--replay-file fuzz_reports/pax/fuzz_agenda_seed32.json` |
| Pending decision | `p3 (deepwrought) speaker: confirming the vote result (speaker)` |

The vote is counted (`p1 for 5`, `p2 against 2`, `p3 against 11`, `pending_outcome='against'`) and
the speaker must confirm, but the only offered action is rejected with "Not enough command tokens
in your reinforcements." p3 has 7 tactical + 3 fleet + 0 strategic + 6 reinforcements = 16 tokens,
so the rejection is either a spending requirement the state cannot see, or a wrong check. This is
a different facet of the token accounting of finding 2, on a different seed.

> **Correction (T-0271):** the rejected check is on the tie-break winner p2, not on the speaker p3:
> p2's fleet pool already holds 4 tokens at the Fleet Regulations cap and p2 has 3 tokens in the
> reinforcements, so the Seed of an Empire "Against" gain took three, failed on the fleet token and
> its fallback failed on the empty reserve. p3's token count is not the failing one.

### 5. Generator quality: the default candidate is often illegal (1897 rejected candidates)

```
rejected candidates: 1897 (default candidate rejected: technology_ability 140, agenda_continue 10,
strategy_primary_step 6, agenda_abstain 2, tactical_end 2, exploration_finish 2, action_card_play 1,
agenda_confirm 1)
```

The generator's FIRST candidate (the bot's "safe move") is refused most often for
`technology_ability` with `Psychoarchaeology can be used only during your own turn.` - the
generator offers the free ability outside its own turn (140 times in 96 games). Other defaults:
`agenda_continue` while a production window is open (10), `strategy_primary_step` while another
timing window is open (6), `agenda_abstain` on an agenda with no valid outcome (2),
`tactical_end` while another player's production is pending (2), `exploration_finish` while a PAX
production window is open (2). Not a crash: the driver tries other candidates and the game
continues. (`--max-first-rejected` was not part of this run; it would fail.)

### Illegal moves

**No leak.** 10 % of the steps tried a mutated action: 10 497 wrong-actor, 1026 bad targets,
323 negative numbers, 149 over-counts, 163 over-productions, 68 under-payments. 8032 were
rejected with 422 and 4194 with 403, **0 were accepted and 0 changed the state** (no failure
signature in the run mentions `illegal`). 342 mutations were legal moves by the rules and were
skipped as such; 1925 probes found no candidate to mutate.

## Window snapshots

`--dump-windows fuzz_reports/windows` wrote **92 decision-window keys, 177 saved games** to
`fuzz_reports/windows/pax/` (85 keys with 2 saves, 7 keys with 1).

- `index.json`: key -> `files` (`.db`), the `seat` that must decide (plus all blocking `seats`),
  `step`, `round`, `phase`, the key's `segments`, and a `variants` list with every kept save's own
  seed/scenario/faction/content.
- File name: `<slug>-<key-digest>__<content>-<scenario>-seed<N>.db`. The `.db` extension is the
  format `POST /saves/load` reads (`SaveManager` accepts only `*.db`); the ticket's `.json` suffix
  would not load (T-0252's documented deviation, kept here).
- Each file is one `EventStore` snapshot of the game at the moment the key first appeared, plus
  the game's map and seat metadata (`AppContext.map_meta`). The merge verifies every listed file
  by opening it. The Undo history is not stored (not needed to show a window).

Decision-window key = the sorted join of the primary web-data surface (the window the player
faces first, in `core.actor.describe_wait_reasons` order) plus the open `WindowType` and the kind of
an active reaction pause, as described in `FUZZ_OFFICIAL.md`.

### Reached

The "keys" column counts how many of the 92 keys **contain** that surface (a key can contain two),
not how many distinct windows of that surface exist.

| Surface | Keys | Notes |
|---|---|---|
| `pendingWindow` | 32 | all 7 `WindowType` values reached (CAPACITY, COMBAT_ASSIGN_HITS, COMBAT_RETREAT, FLEET_POOL, REACTION, SPACE_CANNON, STRATEGY_SECONDARY) |
| `reactionPause` | 21 | 4 of 6 pause kinds: `strategy.action.when`, `agenda.revealed.after`, `unit.sustain_damage.after`, `economy.commodities_replenished.when` |
| `pendingStrategy` | 18 | 18 primary-ability steps |
| `heldPlay` | 16 | Sabotage window |
| `activeCombat` | 6 | space + ground, steps AFB / ROLL / RETREAT / DONE |
| `agendaPhase` | 6 | all 6 agenda steps |
| `setup` | 6 | SECRETS, CUSTODIANS, OBJECTIVES |
| `activeInvasion` | 5 | all 5 phases |
| `pendingOffers` | 4 | `generic`, `research`, `generic+research`, `generic+hyperlane` |
| `productionGrant` | 4 | a card's one-shot production |
| `status` | 3 | all 3 status steps |
| `thundersEdge` | 2 | ingress and placement |
| `activeExploration`, `tacticalStep`, `phase` | 1 each | |

### PAX-only window keys

Keys present in `fuzz_reports/windows/pax/index.json` and absent from the official index
(T-0252) - **7 of 92**:

- `pendingOffers=generic+hyperlane` - the Hyperlane Development Program offer
  (`agendas:absol_hyperlane` is a PAX agenda);
- `pendingOffers=generic+research`;
- `heldPlay|pendingWindow=CAPACITY|reactionPause=unit.sustain_damage.after`;
- `heldPlay|pendingWindow=REACTION|reactionPause=economy.commodities_replenished.when`;
- `heldPlay|pendingWindow=STRATEGY_SECONDARY|reactionPause=strategy.action.when`;
- `pendingWindow=COMBAT_RETREAT|reactionPause=economy.commodities_replenished.when`;
- `pendingWindow=STRATEGY_SECONDARY|reactionPause=strategy.action.when`.

11 official keys were not reached on PAX, mostly the `combat.won.after` and `phase.end` pause
combinations plus `pendingWindow=COMBAT_*|productionGrant`.

### Known but not reached

- `transactionTables` - the transaction-table invite. The driver's autonomous seats never open a
  table (`table_open` is in `FUZZ_NOT_YET_COVERED` as an autonomous-seat-only action). T-0258 or
  T-0256 should cover this invite.
- Offer classes `deal` (RULES 54.15) and `pools` (Predictive Intelligence's token split) never
  appeared, though `hyperlane` (PAX-only) did.
- Pause kinds `combat.won.after` and `phase.end` were not reached this run.
- Battle steps `ANNOUNCE`, `ASSIGN` and `TRIGGERS` have no `activeCombat=<kind>.<step>` key of
  their own; the timing window is the primary surface while they are open (same as official).
- The Decision Center's optional "Available now" faction-ability cards are not a pending decision
  and have no key; they are T-0254's subject.

## Components

`--components`: **483 of 745** implemented effects/hooks fired (404 hooks). The 262 never fired are
in `fuzz_reports/pax/components_never.txt`:

| Category | Never fired | Notable PAX entries |
|---|---|---|
| explores | 78 | exploration cards whose planet/trait was not drawn |
| technologies | 46 | all upgrade techs (`sd2`, `cv2`, `dn2`, `helios2`...), `x89` and `x89_base` (the Sundered X-89 technology was never researched), `htp`, `lgf`, `scc`, `yso` |
| leaders | 42 | agents/commanders/heroes of factions not seated or never unlocked |
| units | 27 | faction-specific units of unseated factions |
| promissory notes | 22 | incl. PAX notes `gift`, `malevolency`, `ms`, `pop`, `ragh`, `spynet`, `war_funding`, `ambuscade` - not traded in random play |
| abilities | 18 | faction abilities needing a precise board (`creuss_gate`, `aetherpassage`, `sundered`, ...) |
| action cards | 11 | `crashlanding`, `disable`, `dp1`-`dp4`, `ghost_squad` (the only PAX-specific one), `lieinwait`, `spy`, `veto3`, `veto4` - every action card was dealt by `--deal-rotation`, so these were in a hand at least once and never played: candidates for T-0255 |
| planets | 6 | `custodiavigilia`, `illusion`, `industrex`, `lockedmallice`, `ordinianc4`, `phantasm` |
| breakthroughs | 4 | `deepwroughtbt`, `mentakbt`, `nekrobt`, `saarbt` |
| relics | 4 | `emphidia`, `enigmaticdevice`, `obsidian`, `thetriad` |
| unlocks | 2 | unlock markers |
| agendas | 1 | `agendas:covert` |
| galactic events | 1 | `galactic_events` |

Every other PAX component fired at least once.

## Known gaps

None of the six failures matches a declared gap: `docs/PAX_COVERAGE.md` currently lists 0
`partial` and 0 `text-only` cards, and the Sundered `destroy_intruders` X-89 gap
(`docs/handoff/ACTIVE.md`) is about destruction not asking X-89 - no failure above involves
destruction. Nothing is marked "known"; all six are new findings.

## Open questions (for the orchestrator, not fixed here)

1. Finding 1 (commodities above the effective value): should every place that lowers the
   commodity value (a new pin, a lost pin/modifier) cap held commodities, or should a pin never
   lower a player below what they already hold? `economy.commodity_value` is the single read point
   but the cap is only applied where a hook calls `cap_commodities`.
2. Finding 2 (command tokens 14 != 16): is a token removed somewhere without returning it to the
   reinforcements, or placed outside the pools the invariant counts? `command_token_totals`
   (`tests/engine/fuzz.py:1132-1143`) is the definition of "everywhere".
3. Finding 3 (strategy-pick stall): should p4 be able to pick strategy card 3, or should the phase
   advance once every remaining card is unwanted? The bot generates no candidate at all.
4. Finding 4 (agenda COUNTED): why does `agenda_confirm` ask for a command token from the
   speaker's reinforcements, and is the check correct when the speaker has 6 there?
5. Corpus: `record_failures` dedupes on seed+scenario+content, so the PAX failure of seed 16 was
   not recorded because an older seed 16/mixed/pax entry exists. Add the new failure anyway
   (different note/params), or is replaying it from the bundle enough for T-0252's dedupe?
