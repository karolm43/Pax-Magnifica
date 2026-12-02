---
id: T-0007
title: Let bot algorithms compose their own moves and simulate the game
status: done
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

A bot algorithm is a single file dropped into `src/engine/algorithms/`. It receives everything a
person in that seat can see, may pick a generated move or compose its own (for example an exact
fleet and cargo), may play the game forward on a private copy without seeing hidden cards, and
always answers within its time budget. The same file runs in the live game and in the arena.

## Context

- Rules: `docs/rules/R65.md` (65.1-65.7), `src/engine/CLAUDE.md`, `docs/bot/PLAN.md` §4.
- Current contract: `src/engine/compute.py`. Gaps today:
  - `DecisionResult.order` holds only indices into `request.legal`, so an algorithm cannot propose
    a move the generator did not list;
  - an algorithm gets no registry, map or clock, so it cannot simulate (a worker process has
    nothing);
  - `params` and `max_iterations` exist but nothing fills them from config;
  - a timeout throws away the best result found so far.
- Runner: `src/api/bot_runner.py`. Config model: `src/core/models.py::BotConfig`, data
  `assets/config/engine_config.json`.
- One full move = `src/engine/actions.apply_and_settle`; candidates =
  `legal.legal_actions(observation.observe(state, ctx, pid), ctx)`.
- What is hidden: `src/core/visibility.project_strict` (hands, deck order as `HIDDEN_CARD`
  placeholders, `rng_seed=0`, other players' offers with empty `ctx`).
- The map outside the state: `HexGrid.to_placements` / `from_placements`. Variant registries:
  `core/variants.overlay`, `src/api/context.py::registry_for`; `rules_hooks.bind_registry` is
  process-global and must be called in a worker.
- Guard `tests/engine/test_layer_guard.py`: no `time`, `os`, `datetime`, `secrets`, `uuid`, no
  unseeded random in `src/engine`. The clock is INJECTED: callers outside `engine/` pass
  `time.monotonic` (it is picklable by reference).
- T-0008 edits `legal.py` / `legal_tactical.py` and T-0006 edits `src/api/routers/game.py` at the
  same time. Do not touch those files.

## Steps

1. `src/engine/compute.py`
   - `DecisionRequest` gains `placements: tuple[dict[str, object], ...] = ()` (the map).
   - `DecisionResult` gains `actions: tuple[Action, ...] = ()`: moves composed by the algorithm,
     best first, tried BEFORE `order`. `order` may be empty when `actions` is not. Add
     `def moves(self, legal) -> list[Action]`: `actions`, then `legal` by `order`, then every
     remaining legal candidate in generator order (so the safe default is always still there), no
     duplicates. An action whose `player_id` is not the requester is dropped.
   - `class Budget`: built from `max_iterations`, `deadline_s` and an injected `clock`.
     `spend() -> bool` counts one iteration and says whether to go on; `expired`, `iterations`.
     The soft deadline is 85% of `deadline_s`, so an algorithm returns its best-so-far result
     before the hard timeout. No clock or no deadline = iterations only.
   - Algorithm signature: `Callable[[DecisionRequest, DecisionContext], DecisionResult]`, where
     `DecisionContext` (frozen dataclass) holds `engine: EngineContext`, `budget: Budget`,
     `rng: random.Random` (seeded from `request.seed`). Migrate `first` and `random`.
   - `Executor(mode, workers, *, registry, clock=None)`. Inline: uses the given registry. Process:
     the pool initializer builds the `StaticDataRegistry` once per worker and binds it; a request
     whose state has variants gets the same overlay the server uses (cached per variant tuple).
     Both modes rebuild the grid from `placements` (cache the last one).
   - A failed algorithm still falls back to `default_result`, but log the traceback with `logging`
     and put a short text in a new `DecisionResult.error: str | None`. Silent failures would make
     arena results worthless.
2. `src/engine/algorithms/__init__.py` (new package) - importing it loads every module in the
   package (`pkgutil`), each registering itself with `register_algorithm`. Move `first` and
   `random` to `src/engine/algorithms/baseline.py`. `compute` loads the package lazily on the first
   lookup (no import cycle). `algorithm_names()` triggers the load too.
3. `src/engine/simulate.py` (new)
   - `class Table`: `state`, `grid`, `registry`, `now`. `context()`, `seats_to_move() ->
     list[tuple[str, list[Action]]]` (players who have a candidate now, seating order),
     `apply(action)` = `apply_and_settle`, `advance_clock() -> bool` (only when the game waits for
     a fixed-length window: `reaction_pause` / `held_play`; jump just past its real end, do not
     hardcode 10 s), `finished`. It is used by simulations here and by the arena (T-0010), so keep
     it free of any statistics.
   - `determinize(observation, ctx, rng) -> GameState`: a full playable state consistent with the
     observation. Every placeholder in a hidden deck and every card in a foreign hand (use
     `hidden_card_counts`) is drawn from the cards the observer has not seen: the full component
     pool used by this game's setup minus everything visible (own hand, discards, revealed or
     scored objectives, laws, purged, attached, in play areas). Cover action cards, secret
     objectives (hands, decks, setup candidates), agendas, relics, stage 1 / stage 2 objectives,
     each exploration deck and promissory notes. Use the same functions that build the decks in
     `core/` (`objectives.setup_objectives`, `card_draw.ensure_agenda_deck`,
     `relics.ensure_relic_deck`, `variants.explore_deck_ids`, ...) to get the pools; do not write
     card lists. `rng_seed` becomes a non-zero number from `rng`. Counts of every hand and deck
     must stay the same.
   - `playout(table, policy, *, max_steps, stop=None) -> int`: repeatedly lets the first seat with a
     legal move play; `policy(pid, legal) -> Sequence[Action]` gives the try order.
4. `src/core/models.py::BotConfig` + `assets/config/engine_config.json`
   - `algorithm_params: dict[str, dict[str, Any]]` (algorithm name -> params, default `{}`),
     `max_iterations: int | None = None`.
5. `src/api/bot_runner.py` - build the executor with the registry and `time.monotonic`; fill
   `placements`, `params`, `max_iterations`; try `result.moves(legal)`. Pacing uses the first move
   of that list. The registry must be the CURRENT game's registry (variants).
6. Tests
   - `tests/engine/test_compute.py` (new): composed action is tried first; foreign `player_id` is
     dropped; after a rejected composed action the default still follows; `Budget` by iterations
     and by a fake clock; inline and process give the same decision for `random` with one seed; a
     raising algorithm falls back, sets `error` and logs; timeout falls back.
   - `tests/engine/test_simulate.py` (new): for a mid-game state (play two rounds with `playout`)
     and for each player: `determinize(observe(...))` keeps all hand and deck sizes, contains no
     `HIDDEN_CARD`, has no duplicated unique card, keeps everything visible to the observer equal
     (`project_strict` of the result equals the observation view except `rng_seed`), and is
     deterministic per rng seed; two different seeds give different foreign hands; a 100-step
     playout from it runs without an unexpected exception; the input state is never mutated.
   - A test that `determinize` never reads the true hidden information: two true states which
     differ only in foreign hands / deck order give the same result for one seed.
   - `tests/engine/test_bot_runner.py` - extend for a composed move sent over HTTP.

## Done when

- An algorithm module in `src/engine/algorithms/` is available by name in both executor modes with
  no other edit.
- All tests above pass; the live runner still plays complete rounds (`test_bot_runner.py`).
- `test_layer_guard.py` stays green without new exceptions.

## QA

```bash
uv run pytest -q -n 4 tests/engine/test_compute.py tests/engine/test_simulate.py tests/engine/test_bot_runner.py tests/engine/test_layer_guard.py
uv run ruff check src/engine src/api/bot_runner.py src/core/models.py tests/engine
uv run mypy src/engine src/api/bot_runner.py src/core/models.py tests/engine/test_compute.py tests/engine/test_simulate.py
```

## Out of scope

- Any smart algorithm, the arena, new action kinds, `legal.py`, `legal_tactical.py`.
- New dependencies.
- If a hidden component cannot be sampled without a rule decision, implement the rest, list it in
  `## Result` as an open question and cover it with an explicit test of the current behaviour.

## Result

Changed files:

- `src/engine/compute.py` — `DecisionRequest.placements`; `DecisionResult.actions` + `.error` +
  `moves(legal)` (composed actions first, then `order`, then the remaining generator candidates,
  foreign `player_id` dropped, no duplicates); `Budget` (iterations and/or 85% soft deadline from
  an injected clock); `DecisionContext` (`EngineContext`, `Budget`, seeded `random.Random`);
  algorithm signature `(request, context)`; `Executor(mode, workers, *, registry, clock)` with an
  inline map cache and a process pool whose initializer builds and binds one `StaticDataRegistry`
  per worker (one registry per variant tuple, rebuilt from `placements`); failures/timeouts log and
  return `default_result` with `error`.
- `src/engine/algorithms/__init__.py`, `src/engine/algorithms/baseline.py` (new) — `first` and
  `random` moved here; importing the package loads every module with `pkgutil`; `compute` loads it
  lazily, `algorithm_names()` triggers the load.
- `src/core/visibility.py` — `fill_hidden(projected, *, hands, decks, rng_seed)`:
  the exact inverse of `project_strict` and the only place that writes hidden cards back. It is a
  pure function on a clone, touches only placeholders / redacted foreign hands, keeps visible
  entries and the viewer's own data untouched, and raises `ValueError` on a wrong count, an
  unknown deck/player, a non-hidden hand or a placeholder/empty sampled id. Exploration piles are
  written with the module's allowed `setattr`, as `project_strict` already does. No allowlist in
  `tests/test_central_points.py` was changed.
- `src/engine/simulate.py` (new) — `Table` (`context`, lazy `iter_seats`/`seats_to_move`,
  `apply_and_settle`, `advance_clock` to a window's real end, `finished`), `playout` (uses the lazy
  seat iterator), `determinize`:
  - per-category pools from `objectives.deck_card_ids` / `exploration.deck_card_ids`; the
    promissory pool is the union of notes `game_setup.deal_promissory_notes` deals to THIS game's
    seats (common notes of each colour + faction notes);
  - "used" ids come from real card LOCATIONS (hands, decks, discards, play areas, laws,
    attachments, purged, revealed/scored objectives, peeks, held play, exploration window), split
    into hard/soft per category; ids seen only as loose strings are the last resort in `_draw`,
    never a hard ban, so a card shown and shuffled back or a cross-category id cannot make the
    deal short; a real shortage raises instead of padding a hand;
  - order: sampling only; the drawn hands/decks and the seed go to
    `core.visibility.fill_hidden`; the viewer's agenda peeks stay on top/bottom; observation never
    mutated; foreign bookkeeping lists are padded; THEN redacted foreign offers
    (`ctx == {}`, `label == ""`) are settled on the filled, seeded state with the safe default
    (decline, RULES.md 65.4), and unanswerable ones (mandatory, or a hook raising `KeyError`/
    `ValueError` while rebuilding the redacted form) are dropped through `triggers.park_offers`
    (the field's owner). A resumed flow after a decline therefore draws/rolls on real cards and a
    non-zero seed, never on the projection;
  - promise: without foreign offers `project_strict(result)` equals the observation; with them
    only the settled consequences differ (module + `determinize` docstrings).
- `src/engine/algorithms/__init__.py` — a module that fails to import (SyntaxError/ImportError)
  is logged with its module name and remembered while the rest keep loading; `compute.decide`
  reports that real import error when the failed name is requested.
- `tests/engine/test_compute.py` — broken-module test (good algorithms survive, error is logged
  and reported); `tests/engine/test_simulate.py` — promissory notes resolve to a template and an
  owner in the game, a redacted offer whose hook raises `KeyError` is dropped, a crafted position
  whose redacted offer decline resumes a parked combat (round end, a draw) proving the settle
  happens after the fill (no `HIDDEN_CARD`, same seed = same dump), plus two seeded random-policy
  games (different factions) that determinize every ~20 steps for every seat and play 15 random
  steps on each copy. `tests/test_visibility.py` (new) — `fill_hidden` puts cards back without
  mutating the projection, keeps visible deck entries, round-trips the projected counts, and
  rejects wrong counts / unknown decks / non-hidden hands / bad card ids.
- `src/core/models.py` — `BotConfig.algorithm_params`, `BotConfig.max_iterations` (only this class).
- `assets/config/engine_config.json` — bot section: `algorithm_params`, `max_iterations`.
- `src/api/bot_runner.py` — executor built with the current registry and `time.monotonic`, refreshed
  each step; request carries `placements`, `params`, `max_iterations`; the runner tries
  `result.moves(legal)` and paces combat on its first move.
- `tests/engine/test_compute.py`, `tests/engine/test_simulate.py` (new), `tests/engine/test_bot_runner.py`
  (composed `status_redistribute` sent through HTTP).

QA (real output):

- `uv run pytest -q -n 4 tests/test_central_points.py tests/test_visibility.py tests/engine/test_simulate.py tests/engine/test_compute.py tests/engine/test_layer_guard.py`
  → `41 passed in 609.47s (0:10:09)` (the two seeded random-game stress tests dominate the time)
- `uv run ruff check src/core/visibility.py src/engine/simulate.py tests/test_visibility.py tests/engine/test_simulate.py`
  → `All checks passed!`
- `uv run mypy src/core/visibility.py src/engine/simulate.py tests/test_visibility.py tests/engine/test_simulate.py`
  → `Success: no issues found in 4 source files`
- Repository-wide guards: `uv run pytest -q -n 4 tests -k "guard or central or coverage" --ignore=tests/engine --ignore=tests/factions`
  → `370 passed in 14.90s`
- Earlier run of the full ticket QA (before this round):
  `pytest -q -n 4 tests/engine/test_compute.py tests/engine/test_simulate.py tests/engine/test_bot_runner.py tests/engine/test_layer_guard.py`
  → `32 passed in 670.48s`; `mypy src/engine src/api/bot_runner.py src/core/models.py …` →
  `Success`; `ruff check src/engine src/api/bot_runner.py src/core/models.py tests/engine` →
  `All checks passed!`

Skipped checks: none. Not touched: `src/engine/legal.py`, `src/engine/legal_tactical.py`,
`src/api/routers/game.py`, `src/api/{app,context,actor,seats,lobby_draft,__main__}.py`,
`src/arena/`, `tests/test_central_points.py` (its OWNERS/`_SETATTR_ALLOWED` were not changed).

Implementation notes:

- Hidden-card writes live in `core/visibility.fill_hidden` (the inverse of `project_strict`), not
  in `engine/`; `simulate.determinize` keeps only pools, sampling and the offer decision. The
  central-points guard passes without allowlisting `engine/`.

- Card ids are unique per category, not globally (e.g. the TE action card `crisis` and the PoK
  agenda `crisis`). Determinization tracks located/used ids per pool and the duplicate test checks
  per category; a global no-duplicate assertion would be wrong.
- `determinize` reads only `Observation.view` (never the true state); the fairness test tampers with
  foreign hands/deck order/`rng_seed` and expects the same result for one seed.
- A foreign player's private bookkeeping lists that are not card hands (agenda peeks, muted cards,
  revealed secrets, plot seats) are padded with a neutral marker: their count is observable through
  `hidden_card_counts` (so it must be kept), but their contents are that player's knowledge, and
  drawing real cards for them would consume cards that must stay in the deck.
- `_draw` has three tiers: no real location and no loose sighting, then allow loose sightings
  (chronicle/logs/labels), then allow mixed piles (purged/common area). It raises rather than
  silently shortening a hand or deck; the stress tests never reach the last two tiers.
- A redacted mandatory foreign offer cannot be answered, so it is dropped and the playout stops
  there instead of raising; a redacted "may" offer is declined (safe default). Offers are parked
  in `determinize` after filling (`triggers.park_offers`), not in `fill_hidden`.
- The decline-resume regression test uses a real engine flow (a combat parked in `TRIGGERS`,
  resumed by the decline to round end) plus a test-only `COMBAT_WON` hook that draws a card. No
  shipped decline path draws or rolls through RNG today (`core/battle.py` has no RNG), so the
  hook supplies the draw that exposes the ordering; the old order fails it because the draw moves
  a `HIDDEN_CARD` placeholder out of the projection's deck.
