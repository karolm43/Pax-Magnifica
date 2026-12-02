---
id: T-0011
title: Ask the bot instead of deciding for it, including reactions and trades
status: done
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

A bot seat can be switched to full control: the game asks it about everything it asks a person,
including the starting secret objective, reaction windows, trades, boost requests and the epilogue
vote. With the switch off, bots behave exactly as today. The live game still runs at a watchable
pace and never waits forever.

## Context

- Places where `core/` decides for a bot today (`ControlType.BOT`): `game_setup.begin_setup`
  (random secret), `reaction_window.skips_automatically` (always passes),
  `transaction_table.set_ready` + `transaction.bot_accepts`, `cooperative.watching` and
  `cooperative.request` (`BOT_MIN_PAYMENT`), `economy.lendable_commodities`,
  `epilogue.open_vote` + `_bot_choice`, and `legal_tactical._human_with_afb_choice` in the
  generator. `combat_auto_assign` and the AFK strikes in `reaction_prefs` stay as they are: a bot
  needs neither.
- Rules: `docs/rules/R65.md` 65.1, 65.4, 65.8; `R47` (transactions, 47.7 binding terms stay off for
  bots), `R54` (reaction windows), `R45.3` (setup).
- Reactions generator: `legal_actions(..., reactions=True)`. Trades: `core/transaction_table.py`,
  `core/transaction.py`, `core/debt.py`, routers `transactions.py`, `boosts.py`.

## Steps

1. `src/core/game_state.py` - `PlayerState.bot_autonomy: bool = False` (public field, classify it in
   `player_fields`). `src/core/bot_seat.py` (new): `engine_decides(player) -> bool` = BOT and not
   autonomous. The ONE place; replace the conditions listed above with it.
2. `src/core/new_game.py` - option `bot_autonomy`; set on BOT seats only.
   `BotConfig.autonomy: bool = False` supplies the value for the live game.
3. `src/engine/actions_social.py` (new) + `actions.py` + `bot_http.py` - `table_open`, `table_side`,
   `table_ready`, `table_close`, `debt_give`, `debt_return`, `boost_request`, `boost_withdraw`,
   `reaction_pause_pass`, `epilogue_vote`. Update the hold-play allowlist if the routes pass it.
4. `src/engine/legal_social.py` (new) + `legal.py`, for autonomous seats only:
   - reaction windows: pass first, then every playable reaction card and note; nothing after the
     seat has passed, so the table knows the bot is done;
   - an open trade table with the bot's partner: the default is today's `bot_accepts` judgement
     (move that function to `engine/`, core keeps it only for seats where `engine_decides`):
     ready when it accepts, otherwise close; then the opposite;
   - proposals in the bot's own turn, after the safe default: for each legal partner a small set of
     simple trades (commodities for commodities, trade goods for a promissory note, and so on). No
     new proposal to a partner after one was closed this turn: use state that already exists; if
     there is none, propose only when no action was taken yet and document the limit;
   - boosts that core lists as available to the bot, each affordable price once;
   - setup secret and epilogue vote: as for a person.
5. `src/api/bot_runner.py` - no "for the eye" delay for a pass in a reaction window, so a table with
   five autonomous bots does not slow down; all other pacing unchanged.
6. `src/arena/` - contestants play with autonomy on by default; `--no-autonomy` turns it off.
7. `docs/rules/R65.md` - section 65.9 "Seat autonomy" with the list of what the bot is asked.
8. Tests
   - `tests/test_bot_seat.py`: with autonomy off, the result at every listed place is the same as
     for BOT today; with autonomy on core asks (pending chooser, window not auto-passed, table not
     auto-ready, vote not cast).
   - `tests/engine/test_parity_social.py`: parity for each new kind.
   - `tests/engine/test_route_coverage.py`: the transaction and debt rows leave `EXEMPT`, so no
     `_GAP` row remains.
   - A full all-bot autonomous game of 3 rounds through `Table` does not stall; a guard test that
     `ControlType.BOT` is read in `core/` only in an explicit allowlist of modules.

## Done when

- `EXEMPT` has no `_GAP` row. Autonomy off = today's behaviour (existing suites unchanged).
- Arena games with autonomous random bots finish with 0 invalid matches.

## QA

```bash
uv run pytest -q -n 4 tests/test_bot_seat.py tests/engine/test_parity_social.py tests/engine/test_route_coverage.py tests/engine/test_actions_parity.py tests/engine/test_bot_runner.py tests/engine/test_arena.py tests/engine/test_passive_games.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run python -m src.arena --bots random,first --games 3 --players 4 --seed 11
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Good trading or reaction strategy; binding deal terms for bots (R47.7); chat; frontend.

## Result

### Changed files

- `src/core/bot_seat.py` (new) - `engine_decides(player)` / `autonomous(player)` / `apply_autonomy`.
  The ONE decision point; every core rule that used to test `control_type is BOT` calls it
  (`game_setup`, `reaction_window`, `transaction_table`, `cooperative` watching + request,
  `economy.lendable_commodities`, `epilogue.open_vote`). `combat_auto_assign` and `reaction_prefs`
  stay unchanged (a bot needs neither).
- `src/core/asks.py` (new) + `GameState.asks` / `AskRecord` - public, round-scoped request record
  (see the follow-up addition below). Written by `transaction_table.open_table`,
  `cooperative.request` and `triggers._new_offer` (a decision for a DIFFERENT player). Dropped by
  `step_settle` when the round number changes. Serialised with the state.
- `src/core/game_state.py` (`PlayerState.bot_autonomy`, `AskRecord`, `GameState.asks`),
  `player_fields.py` (`bot_autonomy` public), `new_game.py` (`NewGameOptions.bot_autonomy`, BOT
  seats only), `models.py` (`BotConfig.autonomy = False`), `step_settle.py` (round trim),
  `triggers.py` / `transaction_table.py` / `cooperative.py` (write the record; `cooperative.expire`
  now withdraws lapsed offers safely instead of declining an out-of-order one).
- `src/engine/actions_social.py` (new) - `table_open/side/ready/close`, `debt_give/return`,
  `boost_request/withdraw`, `reaction_pause_pass`, `epilogue_vote`, each calling exactly the core
  function of the matching router.
- `src/engine/legal_social.py` (new) + `legal.py` - autonomous-seat families: reaction pause pass
  first then reaction cards/notes (nothing after passing), table answers/proposals, boosts,
  epilogue vote, and the generic "free ask of another player" filter (`asked_component`) for BOT
  seats. A table with goods on it always goes through the judgement (`_judged`: giving more than
  getting puts `TableClose` first, never a lone Ready); a responder with an empty side gets
  equal-value counter-sides (`counter_shapes`) besides Ready/Close. `legal._action_phase`
  untouched; only `_enumerate`/`_legal_actions` reaction branch.
- `src/engine/actions.py`, `legal_tactical.py` (`_seat_with_afb_choice`), `src/api/bot_http.py`,
  `bot_runner.py` (no "for the eye" delay for `reaction_pause_pass`), `src/api/routers/game.py`
  (`bot_autonomy=registry.engine_config.bot.autonomy`; the `_OFF_BOARD_HEX` alias removed - the
  two tests import `OFF_BOARD_HEX` from `src.core.new_game`), `src/arena/{config,match,__main__}.py`
  (autonomy on by default, `--no-autonomy`), `assets/config/engine_config.json`
  (`"autonomy": false` for the live game), `docs/rules/R65.md` 65.9.
- Tests: `tests/test_bot_seat.py` (new), `tests/engine/test_parity_social.py` (new),
  `tests/engine/{test_route_coverage,test_actions_parity,fuzz}.py`, `tests/test_game_state.py`,
  `tests/test_objective_rulings.py`, `tests/rulings_general/test_rulings_board_edge.py`
  (`OFF_BOARD_HEX` import), `tests/test_{technologies,agendas}_smoke.py` (instrumentation teardown).
- `src/core/transaction.py` - public `side_value(side)` (the judgement's yardstick, reused by
  `counter_shapes`; `bot_accepts` is unchanged in behaviour).

### QA (final run, review round)

- `uv run pytest -q -n 4 tests/test_bot_seat.py tests/engine/test_parity_social.py tests/engine/test_route_coverage.py tests/engine/test_actions_parity.py tests/engine/test_bot_runner.py tests/engine/test_arena.py tests/engine/test_passive_games.py` - **66 passed**.
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` - **6278 passed, 0 failed, 112 skipped** (the former `test_variants` flake is fixed, see below).
- `uv run python -m src.arena --bots random,first --games 2 --players 4 --seed 11` (full games, T-0017 in) - **8/8 matches ok, invalid: 0**, all 8 ended by victory (9 rounds, 1177-1519 steps).
- `uv run ruff check src tests` - clean.
- `uv run mypy src tests` - clean (the T-0006 `_OFF_BOARD_HEX` re-export errors are gone).
- `uv run pytest -q -n 4 tests/test_central_points.py tests/test_tickets.py tests/test_game_state.py` - **18 passed**.
- `uv run python -m tests.engine.fuzz --replay 6 --scenario siege` - **OK, 581 steps, 0 failed** (round 6, limit 5000).
- Extra regression (autonomy off = today's behaviour): `tests/engine/test_legal_windows.py tests/engine/test_legal_choices.py tests/engine/test_parity_components.py tests/engine/test_legal_cache.py` - **85 passed**.

### Follow-up: one mechanism for repeatable asks (tables, boosts, Slumberstate)

- `GameState.asks` + `core/asks.py`: a public `AskRecord(actor, kind, round, target, subject)`.
  Written by the central places (`open_table`, `cooperative.request`, `triggers._new_offer` when the
  decider is another player); dropped by `step_settle` when the round changes; serialised with the
  state and read ONLY by the bot generator (people may ask again). A BOT seat asks the same
  `(kind, target, subject)` at most once per round. `R65.9` marks it `⚠️ ASSUMPTION`.
- Generic detection in `legal_social.asks_another`: a hook with a `decider` (`decide=True`, e.g.
  Slumberstate Computing) or a mutual cooperative component - no faction check. Tables and boosts
  use the same record (`TABLE_OPEN` per partner, `BOOST_REQUEST` per boost id). Documented in
  `R65.9`.
- All-random autonomous Titans game (test `test_all_random_autonomous_titans_game_does_not_stall`,
  worst case: the Slumberstate ask is always taken when offered) - **reaches round 3 in ~300-360
  steps, no stall**; the targeted
  `test_free_window_ask_is_offered_once_per_round` covers ask -> refuse -> not offered to that
  controller -> other controllers still offered -> new round.
- `cooperative.expire` bug found while testing: several lapsed boost requests in one step made the
  second withdrawal fail as out-of-order. It now withdraws lapsed offers with
  `triggers.set_aside_offer` (single deal path unchanged); covered by the all-random test and the
  arena/fuzz runs.

### Review fixes

1. **Free gifts.** `legal_social._one_table`: every decision of a seat with goods on the table now
   goes through `_judged` - a partner Ready on an empty side gives `[TableClose, TableReady]` (the
   seat gives more than it gets, so Close is the default; nothing is transferred). A responder
   whose own side is empty and who sees goods gets equal-value `counter_shapes`
   (`transaction.side_value`: commodities for the offer, trade goods, or a mixture; bounded, equal
   value first, best effort only when nothing equals it) besides Ready/Close. Tests:
   `test_partner_ready_on_an_empty_side_is_never_a_free_gift`,
   `test_two_autonomous_seats_complete_a_fair_commodity_swap` (both sides built from generated
   candidates only; 2 commodities -> 2 TG each), `test_a_gift_opened_by_a_person_is_accepted`.
   A seat places its side only while its own side is empty, so there is no loop.
2. **Per-asked-player ask bound.** `asked_component` now derives the target from the action's
   params (the planet's controller; a `target` player param as fallback) and passes it to
   `asks.recorded`; only when the target cannot be derived is the bound per component. The
   targeted test asserts the Titans can still ask a DIFFERENT controller in the same round.
   `R65.9` says the same.
3. **`_OFF_BOARD_HEX`.** The alias is removed from `src/api/routers/game.py`;
   `tests/test_objective_rulings.py` and `tests/rulings_general/test_rulings_board_edge.py` import
   `OFF_BOARD_HEX` from `src.core.new_game`. `mypy src tests` is clean.
4. **`test_variants` flake - cause and fix.** Reproduction:
   `uv run pytest -q -p no:randomly "tests/test_technologies_smoke.py::test_technology_smoke[amd]" tests/test_variants.py::test_effects_route_to_variant_version`
   failed before the fix (`effect_for` returned the `install_usage_counters` wrapper, not the
   monkeypatched variant effect). Cause: `tests/engine/fuzz.install_usage_counters()` permanently
   replaced the module-level `rules_hooks.effect_for` (and wrapped every `Hook.fn`), and the smoke
   modules never restored it, so any test in the same xdist worker that compares the real function
   afterwards saw the wrapper. Fix: `remove_usage_counters()` restores `effect_for` and the wrapped
   hooks; the module-scoped `_usage` fixtures in `tests/test{,_agendas,_technologies}*smoke.py` call
   it on teardown. Both reproduction commands (technologies and agendas smoke before the variant
   test) now pass; the full parallel suite is 0 failures.

### Skipped checks

- `npm`/frontend: nothing frontend changed.
- No test for the arena `--no-autonomy` flag itself (covered by the config round trip through
  `config_to_dict`/`config_from_dict`; the flag only flips one bool).

### Open questions

- The live default stays passive (`assets/config/engine_config.json` `"autonomy": false`, per
  Step 2); switching the live game to full-control bots is one config edit. The arena turns it on
  by default.
- R65.9 is a design contract, not a TI4 rule: the once-per-round ask bound (per asked player when
  derivable, per component otherwise), the simple trade/counter shapes, the boost prices and the
  "free ask" detection are marked `⚠️ ASSUMPTION`.
