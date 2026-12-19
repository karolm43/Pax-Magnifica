# Bot Game Fuzzer (`tests/engine/fuzz.py`)

Random games played by bots through the **real API**, hunting for crashes, illegal-move gaps and
"silent" state corruption. Part of the bot plan (`docs/bot/PLAN.md`), stage B4/B5, rules contract
`RULES.md` 65 (bot layer) and 65.8 (reaction cards).

The fuzzer is a test tool: it may read the full state (the policy needs it) and it may use
`/god-mode/patch` to set up a starting situation. The bot itself never does either.

---

## 1. Quick start

```powershell
# pytest smoke (4 seeds x 2 rounds, part of the normal suite)
uv run pytest -q tests/engine/test_fuzz_games.py tests/engine/test_fuzz_probes.py

# a real sample: 8 games x 4 rounds, scenarios rotate, 3 worker processes
uv run python -m tests.engine.fuzz --games 8 --rounds 4 --scenario all --jobs 3 --web-data-every 5

# coverage gate: every ACTION_KINDS must appear or be listed in FUZZ_NOT_YET_COVERED
uv run python -m tests.engine.fuzz --games 40 --rounds 4 --jobs 6 --coverage-gate

# hard requirement for chosen kinds (fails the run if one never appears)
uv run python -m tests.engine.fuzz --games 10 --rounds 6 `
  --require-kinds battle_roll,battle_assign,agenda_vote,action_card_play,space_cannon_fire

# replay one game / replay every recorded failure
uv run python -m tests.engine.fuzz --replay 4 --scenario agenda
uv run python -m tests.engine.fuzz --corpus

# invasion/PDS scenario and a per-faction sweep with component counters
uv run python -m tests.engine.fuzz --scenario siege --games 4 --rounds 6 --jobs 4
uv run python -m tests.engine.fuzz --faction all --games 60 --rounds 4 --jobs 6 --components
```

Exit code is non-zero when any game fails **or** a gate fails. Each failure also writes a JSON
file (default `fuzz_reports/`, gitignored).

---

## 2. What a game is

`run_game(registry, seed, ...)` builds a `BotTable` (`tests/engine/driver.py`):

1. `/game/new` with random factions (3–6, one variant per family), a random map
   (`core.map_string.random_map_string`) and per-seat `BOT` / `HUMAN` control.
2. Optional God-Mode patch (e.g. `custodians_removed`), then the agenda and relic decks are
   re-seeded from the game seed (`test deck seed`), so a seed reproduces the same game.
   `/game/new` takes the seed too (`NewGameRequest.seed`: objectives, the secret deal,
   random factions/map), so the setup itself is reproducible, not only the play.
3. A step: for every player (random order), `observe` → `legal_actions` → scenario policy picks a
   candidate → the move is applied **twice**: through the action catalog (`apply_and_settle`) and
   through HTTP (`POST` with `X-Actor-Id`). The resulting states must match. A simulated HUMAN seat
   (the `mixed` scenario) is also bounded by the round-scoped request record (`core.asks`): a free
   component use that only asks another player may be repeated for ever by the rules, and random
   play would spend its whole step budget asking (T-0040).
4. The driver advances the server clock only when the game waits on a fixed-length window
   (reaction pause, hold-play), so tests never depend on wall time.

`apply_and_settle` (`src/engine/actions.py`) reproduces the HTTP middleware: it releases an expired
reaction pause, lapses unanswered boosts and enforces the held-play gate (`action-card/*` only).
Without that, catalog and HTTP would commit different states.

---

## 3. What is checked after every accepted action

| Check | Where | Notes |
|---|---|---|
| Catalog ↔ HTTP parity | `BotTable._compare` | same resulting state (all fields except commit-only), so a divergence is a real bug. A mismatch prints the first four differing leaf paths (e.g. `players.p2.commodities: 3 != 4`), not only top-level fields |
| Catalog does not mutate its input | `BotTable.step` | the server state is snapshotted before `apply_and_settle`; a mutation (also while a candidate is rejected) fails the step, because the HTTP request below is applied to the same server state |
| State invariants | `fuzz.check_invariants` | non-negative TG/commodities/VP/command tokens, commodities ≤ value, active player valid, no negative units, one command token per player per system, fleet pool excess only with an open window |
| Conservation from the start | `fuzz.Invariants` | command tokens (`sheet + reinforcements + board + foreign fleet pool + status unassigned`) are conserved; action cards (deck + discard + hands + Data Skimmer + legendary planets + the held-play card) never grow **and never vanish** (except cards that sat on the Salvage Yard - playing them purges them) |
| Plastic supply | `fuzz.supply_problems` | units on the board + captured + on a hero card never exceed the component limit (`UNIT_CAP_BY_ASYNC_ID`) |
| VP recomputation | `fuzz.vp_problems` | `victory_points` == public objectives + secrets + Custodians + the `point_sources` ledger (`award_points` and the bookkeeping-only `objectives.record_point_source` are the only writers; the latter changes no VP) |
| Projection leaks | `fuzz.projection_problems` | `visibility.project_strict` per seat: no foreign private data, hidden decks, no RNG seed, no foreign secret id that is absent from a baseline projection (the bot decides only on this view) |
| JSON round-trip | `check_invariants(round_trip=True)` | `GameState.model_dump` → `model_validate` → identical dump (save/load and worker transport) |
| web-data document | `_Probe` | `GET /api/public/game/fuzz/web-data?viewing_player=…` returns 200 for every player (throttled by `--web-data-every`) |
| Illegal actions | `--illegal P` | mutates a legal action (wrong actor, bogus target, underpayment, negative numbers, over-counted units) and requires 403/422 **and** no state change; `core` must not mutate its input |

All problems are collected into one `AssertionError` per step, so a failure message names every
broken invariant at once.

---

## 4. Scenarios (`--scenario`)

| Scenario | Line-up | Policy | Purpose |
|---|---|---|---|
| `mixed` (default) | 50% HUMAN seats, reaction cards, 50% agenda | favors combat + agenda + cards | the realistic network mix; humans make `core` resolve what bots do not |
| `combat` | 6 rounds | favors activations/moves/battles, avoids pass | battles, invasions, Space Cannon |
| `agenda` | Custodians removed | favors votes/combat | voting, laws, riders |
| `cards` | reaction cards on | favors action cards + offers | ACTION cards, Sabotage/hold-play, offers |
| `siege` | 6 rounds, Custodians kept, every player gets a bombardment fleet (dreadnought, carrier, fighters) and a defended home planet (infantry, PDS) | favors combat | bombardment, invasion, defense fire, PDS |
| `late` | up to 10 VP / 12 rounds | favors combat + agenda + cards | late game, scoring, elimination |
| `random` | 4 rounds | uniform random | the old fuzzer; regression baseline |
| `all` | — | seeds rotate through the six scenarios | `--scenario all` |

The policy is a weighted random shuffle (`scenario_policy`): favored kinds get ×0.2 weight,
disfavored ×5. The combat scenarios additionally prefer hostile activations and invasions
(`_aggression`), which is what actually produces battles.

---

## 5. Flags

| Flag | Default | Meaning |
|---|---|---|
| `--games N` | 50 | number of games |
| `--seed S` | 1 | first seed, next games use `S+1…` |
| `--rounds` / `--max-rounds` | from scenario | play until the start of this round |
| `--until-vp` | from scenario | stop when someone reaches this many VP |
| `--scenario` | `mixed` | see above; `all` rotates |
| `--replay S` | — | a single game with seed `S` |
| `--corpus` | — | replay every seed from `tests/engine/fuzz_seeds.json` |
| `--record` | — | append seeds of new failures to the corpus (deduplicated; the entry keeps the resolved round count and replay arguments) |
| `--replay-file F` | — | re-run the game of a failure bundle `F` (seed + stored arguments) |
| `--max-first-rejected N` | — | fail when the generator's default candidate was rejected by core more than `N` times in total (`0` = never) |
| `--out DIR` | `fuzz_reports` | failure dumps |
| `--all-factions` | off | draw from all playable factions, not only implemented ones |
| `--faction X` | — | force one seat to faction `X`; `all` rotates every implemented faction across games |
| `--components` | off | count executed effects and fired hooks; report components that never fired |
| `--web-data-every N` | 1 | web-data document + JSON parse every N steps (large runs: 5–10); independent of `--roundtrip-every` |
| `--roundtrip-every N` | 1 | GameState JSON round-trip + projections + before/after web-data check every N steps (thinning a run needs this flag too: 5–10) |
| `--illegal P` | 0 | probability of an illegal-action probe after a step |
| `--jobs N` | 1 | worker processes (`ProcessPoolExecutor`) |
| `--require-kinds a,b` | — | fail unless every listed kind appears; `all` = coverage gate |
| `--coverage-gate` | off | fail on any `ACTION_KINDS` neither seen nor documented |

### 5a. Faction and component fuzzing

`--faction X` forces a seat, so a run can target one faction's abilities, leaders, mechs, faction
techs, promissory notes and breakthroughs. `--faction all` rotates through every implemented
faction (`src/core/faction_support.py`), which gives a cheap "every faction survives N games"
sweep:

```powershell
# every implemented faction gets ~2 games (60 / number of factions), 3 processes
uv run python -m tests.engine.fuzz --faction all --games 60 --rounds 4 --jobs 3 --out fuzz_factions

# one faction, with component usage counters
uv run python -m tests.engine.fuzz --faction arborec --games 5 --rounds 4 --components
```

`--components` instruments the hook registry for the test process only: `rules_hooks.effect_for`
returns a counting wrapper (lookups that only compare with `None` cost nothing) and every
`Hook.fn` is wrapped in place. At the end the run prints:

- `components fired: N/M` — `M` = every component with a registered effect or hook
  (`rules_hooks.all_input_keys() | covered_components()`),
- `never fired: [...]` — the debt list: components the games never touched (they still have their
  own unit/flow tests; this only shows they were not exercised *in a random game*). The console
  shows the first 40; the full list is written to `--out/components_never.txt` for a per-faction
  review (T-0040 step 4),
- the number of distinct hooks fired.

What this proves and what it does not:

- ✅ the component's code path runs in a real game without crashes, invariants or state loss,
- ✅ which components random play never reaches (a signal where to add scenarios or targeted tests),
- ❌ it does **not** prove the effect is correct — that is what `tests/factions/test_*.py`,
  `test_flows_*.py` and the rulings tests are for.

Component usage is aggregated per game in `GameResult.usage`, so `--jobs` works; the counters live
in each worker process and are only installed when the flag is passed.

---

## 6. Failure dump and replay

`fuzz_report_<scenario>_seed<N>.json` contains:

- `seed`, `scenario`, `factions`, `map` (the AsyncTI4 map string), `steps`,
- `failure` (exception/mismatch/stall + `actor.format_wait_reasons`),
- `wait_reasons` (who is blocking and why),
- `last_actions` (last 30 actions, JSON),
- `params` (the `run_game` arguments as passed) and `resolved` (rounds, VP target, step budget, Custodians, seat control) - `--replay-file` uses them,
- `first_rejected` / `first_rejected_examples` (default candidates core refused),
- `pre_state` + `attempt`: the state the failing step started from and the action under attempt - a one-step repro (`BotTable.inject(pre_state)`, then `table.check(attempt)`),
- `start_state` (the state before the first step) and `state` (full snapshot, for `BotTable.inject` or God-Mode analysis).

A seed reproduces the game exactly (factions, map, decks, seats) as long as the code matches the
run; the map string is stored so an old failure can still be rebuilt on a changed generator.

`--record` adds failing `(seed, scenario, rounds)` triples to `tests/engine/fuzz_seeds.json`; the
file is committed, so `--corpus` replays every historical bug in CI-sized chunks.

---

## 7. Coverage gates

`FUZZ_NOT_YET_COVERED` (top of `tests/engine/fuzz.py`) lists kinds a random game cannot reach,
with a reason. `--coverage-gate` fails when a kind is neither seen nor listed, and
`tests/engine/test_actions_parity.py::test_fuzzer_documented_gaps_are_known_here` keeps this list
consistent with the parity guard's `NOT_YET_COVERED` / `SCENARIO_KINDS` / `TARGETED_KINDS`.

Current state (2026-12-01):

- `--scenario all`, 7 games × 4 rounds, 3352 steps, 0 failures: 50 of 61 `ACTION_KINDS` seen,
  including `battle_roll` 80, `battle_assign` 55, `agenda_vote` 44, `action_card_play` 64,
  `held_release` 56, `invasion_commit` 15, `exploration_resolve` 15, `status_score` 8,
  `space_cannon_fire` 3, `battle_start` 2, `invasion_bombard` 1, `invasion_defense_fire` 1,
  `space_cannon_pass` 1, `objective_claim` 1.
- `--scenario siege`, 2 games × 6 rounds, 966 steps: `invasion_bombard` 1,
  `invasion_bombard_assign` 1, `space_cannon_fire` 10, `space_cannon_assign` 7,
  `capacity_resolve` 2, `battle_start` 2 - the bombardment/PDS paths random play rarely reaches.
- 18 fuzz-sample gaps, now all closed for correctness: 4 covered in `test_actions_parity.py`
  (`setup_custodians`, `phase_step`, `round_next`, `discard_excess`) and the other 14 by two
  targeted parity files built on crafted states (`table.inject`):
  - `tests/engine/test_parity_invasion.py` - `invasion_begin`, `invasion_defense_fire/assign/pass`,
    `invasion_custodians`;
  - `tests/engine/test_parity_rare.py` - `exploration_draw/choose`, `held_pass`,
    `space_cannon_pass`, `capacity_resolve`, `agenda_discard`, `battle_start`.
  `invasion_bombard` / `invasion_bombard_assign` stay listed in `FUZZ_NOT_YET_COVERED` because only
  the `siege` scenario reaches them. The fuzzer list stays too: a random sample can still miss these
  kinds, so `--coverage-gate` treats them as documented rather than failing a short run.

Before this block a 2-round sample produced **zero** `battle_*`, `agenda_*` and
`action_card_play`, so those paths were effectively untested by the fuzzer.

### 7a. B9 components (2026-12-02, T-0009)

`--scenario all`, 6 games × 4 rounds, 5772 steps: **4 clean**, 2 blocked by core bugs the new
reach surfaced (see §8). Observed component kinds: `faction_component_play` 1918 (window/action
abilities used every turn), `expedition_perform` 25, `fracture_ingress` 3, `component_action` 1,
`station_convert` 1, `relic_play` 1, `thunders_edge_place` 1. The rest of the new kinds are listed
in `FUZZ_NOT_YET_COVERED` with a reason and have a crafted-state parity test
(`tests/engine/test_parity_components.py`), one per kind.

The fuzzer now also reaches every component family by the registry check in
`tests/engine/test_component_reach.py` (a component with a registered effect but no play route in
the catalog fails that test, so a new component cannot silently stay bot-invisible).


---

## 8. Bugs this fuzzer already found

| Symptom | Cause | Fix |
|---|---|---|
| Bots never voted (`agenda_phase` always ended with abstains) | generator returned only `AgendaAbstain` | `legal._votes` emits `AgendaVote` for every outcome |
| Reaction cards never played | `action_card_plays` filtered `row["reaction"]` | `reaction_card_plays` + `legal_actions(reactions=True)` |
| Offers always answered minimally | `_offers` used `_minimal_params` | `offer_param_variants` covers every option of the first choice |
| Seed 4/agenda stalled (round 3, 511 steps) | `merge=True` cards (Reactor Meltdown) were sent `{"target": {...}}`; the effect reads `planet`/`owner` | `legal_tactical._merged_params` spreads the object value like the UI |
| Seed 7/random stalled (round 2, 202 steps) | Construction secondary had an empty payload in a Strategize window (`must_resolve`) | `legal._window` builds `{planet, structure}` payloads |
| Zero-vote candidates spammed rejections | empty-planet vote without Predictive Intelligence | skipped unless `single_vote` or Predictive adds votes |
| Seed 2/siege stalled (round 1, 94 steps) | Puppets on a String ("Perform 1 action") when the player has no legal action - `core` forbade passing and ending the turn | **fixed** (user decision 2026-12-01): a puppeteered player who played their strategy card may pass as the bonus action; `pass_turn` closes the window without a second PASS event and `end_turn` finishes the bonus |
| Seed 3/combat: `p3 command tokens 15 != 16` | Nekro Malleon's "spend 1 command token" calls `command_tokens.spend_from_pool` (token leaves the game) instead of `spend_to_reinforcements`; the bot reaches the offer only now that it uses faction components (`src/core/hooks/factions/nekro.py`) | **reported in T-0009** (core bug, not fixed here): `uv run python -m tests.engine.fuzz --replay 3 --scenario combat` |
| Seed 6/siege: 3968 steps, mandatory "Slumberstate Computing: sleeper token" offers nobody can answer | `slumberstate_consent` places the token for the OFFER'S DECIDER (the planet controller) instead of the Titans, so "Allow" always fails with "There is no sleeper token of yours there" (`src/core/hooks/factions/titans.py`); the generator also re-offers the breakthrough action every turn | **reported in T-0009** (core bug, not fixed here): `uv run python -m tests.engine.fuzz --replay 6 --scenario siege` |

Both stalled seeds now replay clean (588 and 444 steps, 0 failures); the siege seed 2 replay is
part of `tests/test_turn_flow.py::test_puppets_bonus_action_allows_pass_after_strategy_card`.

---

## 9. Adding a new action kind (checklist)

1. Add the `Action` model + handler in `src/engine/actions.py` (and `HTTP` mapping in
   `src/api/bot_http.py`).
2. Add a generator branch in `src/engine/legal.py` / `legal_tactical.py`; first candidate must be
   the safe default.
3. Add a targeted parity test in `tests/engine/test_actions_parity.py` (catalog vs HTTP on a
   crafted state) — B5 kinds still rely on the fuzzer, so this list is the debt register.
4. If random games cannot reach it, either extend a scenario (preferred) or document it in
   `FUZZ_NOT_YET_COVERED` with a concrete reason.
5. `uv run pytest -q tests/engine/test_fuzz_probes.py tests/engine/test_actions_parity.py`
   and one `--replay` of a seed that exercises the new kind.

---

## 10. Performance and determinism

- State cloning is ~0.4 ms; a 4-round game is 350–600 steps and 1–4 minutes. `--jobs` scales
  linearly; `--web-data-every 5–10 --roundtrip-every 5–10` removes most of the HTTP document
  and round-trip work from big runs (thinning only `--web-data-every` leaves the round-trip
  with its before/after web-data fetches running every step).
- Everything is seeded: factions, map, setup (`/game/new` seed), decks, policy, illegal probes (`seed * 7919 + 1`) and the
  server clock (only advanced on purpose). The same seed + flags = the same game. Caveat: string-set iteration order depends on `PYTHONHASHSEED`, so a replay in another process can diverge - `pre_state` + `attempt` in the bundle are the reliable repro.
- `--rounds` is never stored as 0 (it used to be, so every corpus replay ended instantly as OK); `run_game` rejects `rounds < 1`.
- No `time.time()`/`secrets` in `src/engine` — enforced by `tests/engine/test_layer_guard.py`.
