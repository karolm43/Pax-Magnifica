---
id: T-0009
title: Let bots use relics, leaders, notes, technologies and all other components
status: done
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

Every game component a person can use, a bot can use too: relics and relic fragments, leaders and
faction abilities, breakthroughs, promissory notes, technologies, legendary planets, frontier
cards, expeditions, Thunder's Edge and Fracture placement, space stations, captured units, optional
movement and combat abilities.

## Context

- The debt list is `EXEMPT` in `tests/engine/test_route_coverage.py` (entries marked `_GAP`).
  Transactions and debts (`/transactions/*`, `/debt/*`) belong to T-0011, the rest belongs here.
- Catalog pattern: `src/engine/actions_tactical.py` (model + `HANDLERS` entry calling EXACTLY the
  core function and the actor guard used by the router), `src/engine/actions.py` (the `Action`
  union), `src/api/bot_http.py` (`HTTP` mapping), checklist in `docs/bot/FUZZER.md` §9.
- The core already enumerates playable components, generically, with forms:
  `faction_components.playability` / `available_now`, `relic_cards.playability`,
  `relic_forge.options`, `frontier_cards.playability`, `promissory_play.playability`,
  `planet_abilities.playability`, `technology_abilities` (ACTION and free abilities),
  `battle_rerolls`, `battle.afb_extra_sources`, `movement_route.available_bonuses`. The form
  answers come from `legal_tactical.param_variants` / `legal.offer_param_variants`.
- Routers: `src/api/routers/{relics,frontier_cards,faction_components,promissory,technology,
  thunders_edge,stations,capture,battle,tactical,movement}.py`.
- No `if faction == ...`; no card lists. Only components with `implemented=True`: an action whose
  effect the engine does not apply would burn the bot's turn.
- Hold-play gate: `_HELD_ALLOWED_KINDS` in `actions.py` must match `api/app._held_allowed`. Do not
  edit `src/api/app.py` (a parallel session has changes there).

## Steps

1. `src/engine/actions_components.py` (new) - kinds and handlers: `relic_play`, `relic_forge`,
   `frontier_card_play`, `faction_component_play`, `promissory_play`, `technology_ability`,
   `component_action` (legendary planets and technologies with ACTION, through
   `/tactical/component-action` with the real component id and params), `station_convert`,
   `expedition_perform`, `thunders_edge_place`, `fracture_ingress`, `capture_return_own`,
   `afb_extra_dice`, `relic_reroll`, `relic_adjust`.
2. `src/engine/actions_tactical.py` - `tactical_move` gains the optional move choices the
   `/tactical/move` request accepts (bonuses such as Gravity Drive, route, galvanized cargo, ...),
   `tactical_produce` an explicit `spend`, `battle_afb` / bombard / defense fire the optional extra
   die source (Plasma Scoring and similar) the routes accept. All optional, defaults = today.
3. `src/engine/actions.py`, `src/api/bot_http.py` - union, handlers, HTTP mapping.
4. `src/engine/legal_components.py` (new) - the generators, joined in `legal.py`:
   - own turn, before the turn's action is taken: relics, forge, frontier cards, faction ACTIONs,
     ACTION notes, technology ACTIONs, legendary planets;
   - available any time or in a window ("During X: you may"): `faction_components` mode `window`,
     free technology abilities, stations, captured units, reaction notes, combat dice relics;
   - mandatory placements (Thunder's Edge, Fracture ingress) when the game waits for that player:
     these have no pass, so they must be generated or the game stalls;
   - expeditions at the end of the turn, with the cheapest payment for each open slice;
   - optional uses are APPENDED after the safe default and never repeat endlessly: do not offer a
     choice already made (for example extra AFB dice already assigned) and do not offer a free use
     that changes nothing.
   - performance: skip a component family quickly when the player owns none of it.
5. `tests/engine/test_route_coverage.py` - remove the mapped routes from `EXEMPT`. Keep exempt, with
   a precise reason: `/hold/play` (rewinds history, same as undo), `/leader/claim-unlock` (a manual
   override for conditions the engine cannot check), `/action-card/reveal` (information only).
6. Tests
   - `tests/engine/test_parity_components.py` (new): for every new kind a crafted state, the
     generator offers the action, `table.check(action)` returns no mismatch.
   - `tests/engine/test_component_reach.py` (new): for EVERY component with a registered effect in
     `rules_hooks` that has a play route (not offers), the route family it belongs to is mapped to
     an action kind. Parametrize from the registry, not from a hand-written list.
   - extend `tests/engine/fuzz.py` `FUZZ_NOT_YET_COVERED` only for kinds random play cannot reach,
     with a reason; update `docs/bot/FUZZER.md` numbers.

## Done when

- `EXEMPT` has no `_GAP` row left except the transaction and debt routes of T-0011.
- Every new kind has a parity test; 6 fuzz games (`--scenario all`) finish with 0 failures.

## QA

```bash
uv run pytest -q -n 4 tests/engine/test_parity_components.py tests/engine/test_component_reach.py tests/engine/test_route_coverage.py tests/engine/test_actions_parity.py tests/engine/test_legal_windows.py tests/engine/test_passive_games.py tests/engine/test_layer_guard.py tests/engine/test_bot_runner.py
uv run python -m tests.engine.fuzz --games 6 --rounds 4 --scenario all --jobs 3 --web-data-every 25
uv run ruff check src/engine src/api/bot_http.py tests/engine
uv run mypy src/engine src/api/bot_http.py tests/engine
```

## Out of scope

- Transactions, debt tokens, boost requests, bot reactions by default (T-0011).
- Fixing card effects. A core bug found on the way: report it in `## Result` with a repro.

## Result

Status: implemented, QA run below. Two fuzz failures are **core bugs surfaced by the new reach**
(repro + evidence in this section); everything else is green.

### Changed files

- `src/engine/actions_components.py` (new) - 15 kinds + handlers: `relic_play`, `relic_forge`,
  `frontier_card_play`, `faction_component_play`, `promissory_play`, `technology_ability`,
  `component_action` (real id: technology or `planet:<id>`), `station_convert`,
  `expedition_perform`, `thunders_edge_place`, `fracture_ingress`, `capture_return_own`,
  `afb_extra_dice`, `relic_reroll`, `relic_adjust`. Each calls the same `core/` function and the
  same actor guard as its router (`None` where the router only does `merge_claimed`).
- `src/engine/legal_components.py` (new) - `Scan` (one `faction_components.playability` per call,
  shared by both families) + generators: `turn_actions` (own turn, before the action),
  `any_time` (window uses, free tech abilities, stations, captured units; reaction notes and
  combat dice relics only with `reactions=True`, RULES.md 65.8), `mandatory` (Thunder's Edge,
  Fracture ingress - no pass, so they cannot be skipped), `end_of_turn` (expeditions, cheapest
  payment per open slice), `afb_extra_dice`. Every family first skips when the player owns nothing
  in it; every list is bounded (`_MAX_PER_FAMILY` 12, `_MAX_INGRESS` 40, `_MAX_COMBAT_DICE` 8).
- `src/engine/actions.py` - union + `_HANDLERS` entries.
- `src/engine/actions_tactical.py` - `tactical_move` gains `gravity_drive`, `tempesta`,
  `imperator`, `route`, `ion_storm_token`, cargo `galvanized`; `tactical_produce` gains an explicit
  `spend` (`spend_planets`, `spend_trade_goods`, `commodities_as_trade_goods`); bombard / defense /
  Space Cannon fire gain the optional extra-die fields the routes accept. Defaults = today.
- `src/engine/legal_tactical.py` - generates the optional move variants (one per available bonus,
  one explicit route, galvanized cargo when tokens exist), one explicit-payment production
  candidate (first order only, bounded), and plasma/extra-dice variants for Space Cannon, defense
  and bombardment when the player owns a source.
- `src/engine/legal.py` - joins the families; bonus-turn pass fix (below).
- `src/api/bot_http.py` - 15 HTTP mappings + the new optional fields.
- `tests/engine/test_parity_components.py` (new) - one crafted state per kind; `table.check` and
  a no-op assertion for every accepted action; a random-game no-op loop check.
- `tests/engine/test_component_reach.py` (new) - every component with a registered
  `rules_hooks` effect must belong to a family mapped to an `ACTION_KINDS` kind; parametrized from
  the registry (10 families, 262 effect components), no hand-written component list.
- `tests/engine/test_route_coverage.py` - removed the 15 mapped `_GAP` rows; `_GAP` now only
  transactions/debt (T-0011); `/action-card/reveal`, `/hold/play`, `/leader/claim-unlock` keep a
  non-gap "by design" reason.
- `tests/engine/test_actions_parity.py` - the 15 kinds moved to `TARGETED_KINDS`.
- `tests/engine/fuzz.py` - 13 new `FUZZ_NOT_YET_COVERED` entries with concrete reasons.
- `tests/engine/test_legal_windows.py` - bonus-turn tests (below).
- `docs/bot/FUZZER.md` - new §7a numbers and the two core bugs in §8.

### Bonus-turn loop (orchestrator addition)

`legal._action_phase`: a player who already passed and is in a Jupiter Brain bonus action
(`bonus_turn` with `not_a_turn=False`) no longer gets `turn_pass` (idempotent in core); the
generator offers the real bonus actions and, after one is taken, `turn_end` first. Puppets on a
String (`not_a_turn=True`) keeps today's behaviour (the pass IS the bonus action). Tests:
`test_jupiter_brain_passed_player_never_gets_a_second_pass`,
`test_jupiter_brain_bonus_action_ends_with_turn_end`, `test_puppets_bonus_action_still_passes`.

Core limitation found while crafting the test: in that state `turn_flow.end_turn` refuses
("You must take an action ... or pass") because `blocked_by_pass` is False during a bonus action
and `took_action_this_turn` is False - so with no legal action the generator returns `[]` (a stall)
instead of looping on a no-op pass. Repro: state `passed=True`, `bonus_turn.player=pid`,
`not_a_turn=False`, `took_action_this_turn=False`; `turn_flow.end_turn` raises, `pass_turn` returns
an identical state. Reported, not worked around (T-0014 owns core dead ends).

### QA (run in this session)

- `uv run pytest -q -n 4 tests/engine/test_parity_components.py tests/engine/test_component_reach.py tests/engine/test_route_coverage.py tests/engine/test_actions_parity.py tests/engine/test_legal_windows.py tests/engine/test_passive_games.py tests/engine/test_layer_guard.py tests/engine/test_bot_runner.py`
  -> **68 passed in 400.49s**.
- `uv run python -m tests.engine.fuzz --games 6 --rounds 4 --scenario all --jobs 3 --web-data-every 25`
  -> 6 games, 5772 steps, **4 OK / 2 failed**:
  - `seed=3 combat`: `p3 command tokens 15 != 16` after `faction_component_play` (p2 Nekro agent)
    -> p3 spends a token via the offer. `src/core/hooks/factions/nekro.py:742` calls
    `command_tokens.spend_from_pool` (token leaves the game); it must return to reinforcements
    (`spend_to_reinforcements` / RULES.md 47). Repro: `uv run python -m tests.engine.fuzz
    --replay 3 --scenario combat`.
  - `seed=6 siege`: max 4000 steps; pending mandatory "Slumberstate Computing: sleeper token"
    offers whose "Allow" always fails ("There is no sleeper token of yours there").
    `src/core/hooks/factions/titans.py:843-849` passes the offer's DECIDER (planet controller) to
    `_put_sleeper`, not the Titans; each re-offered breakthrough action also adds one offer per
    planet. Repro: `uv run python -m tests.engine.fuzz --replay 6 --scenario siege`.
  - Evidence that these are the new reach, not generator loops: with the component generators
    temporarily disabled, both replays finish clean (826 and 717 steps, 0 failures). No `core/`
    file was changed here.
- `uv run ruff check src/engine src/api/bot_http.py tests/engine` -> All checks passed.
- `uv run mypy src/engine src/api/bot_http.py tests/engine` -> Success, 35 source files.
- Targeted: `uv run pytest -q -n 4` on the five new/changed engine files + `tests/test_tickets.py`
  -> 47 passed.

### legal_actions cost (same mid-game state: round 4, ACTION, 4 seats, seed 7)

Median per seat, warm caches. **Before** the component joins: 0.5-0.9 ms per non-active seat,
active seat ~6.8 s. **After**: p1 (active) 6.85 s, p2 1.73 ms, p3 2.34 ms, p4 2.24 ms.
The added ~1.3 ms per seat is dominated by the one shared `faction_components.playability` call
(~1.1-3.1 ms, needed for off-turn window uses); every other family is skipped when the player owns
nothing. The active seat is unchanged - its time is the pre-existing `_targets` /
`movement.legal_move_sources` probe (0.55 s per system, `rules_hooks.owned_sources` not memoised
across seats), not this ticket.

### Notes / open questions

- `battle_afb` has no extra-die input in its route; the optional AFB die is the separate
  `afb_extra_dice` action (generated before the barrage), as on the HTTP side.
- A production order gets an explicit-`spend` candidate only for the first order (bounded
  ⚠️ design assumption); defaults stay the automatic payment.
- Galvanized MOVING SHIPS are not generated (only cargo); galvanize tokens are a T-0013
  "token alternatives" item, the model field is supported.
- Reaction promissory notes and combat dice relics are offered only with `reactions=True`
  (RULES.md 65.8), so random fuzz games with reaction seats reach them, plain bots do not.
- Fuzz `offer_accept` still has its own pre-existing gaps (e.g. a mandatory research offer whose
  minimal answer is `tech=None` is rejected); not this ticket's kind, mentioned for T-0013.
