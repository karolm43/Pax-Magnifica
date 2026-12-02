---
id: T-0008
title: Offer bots every real choice in strategy cards, fleets, production and tokens
status: done
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

Today a bot can only make a minimal choice in many places: it never spends influence on
Leadership, never scores with Imperial, never readies planets with Diplomacy, always moves a whole
fleet and builds one item at a time. After this ticket the generated candidates cover the
meaningful choices a person has in these windows, so an algorithm can actually play well.

## Context

- Rules: `docs/rules/R65.md` 65.4 and 65.8, `docs/rules/R30.md` (strategy cards), `R33`
  (production), `R31`/`R32` (movement, status). `src/engine/CLAUDE.md`.
- Generator: `src/engine/legal.py`, `src/engine/legal_tactical.py`. The payload formats and options
  come from `src/core/strategy_cards/*.py` (`_on_step`, `_secondary`, `_options`) and reach the
  generator through `obs.strategy_prompt["options"]`.
- The generator holds no rules. Use core enumerators and the prompt; a missing enumerator is added
  in `core/` as a pure read function next to the rule it reads.
- The FIRST candidate must stay the same safe default as today (R65.4) - passive games and the
  runner fallback depend on it.
- Candidate lists must stay bounded: at most about 60 candidates per decision step. Use the
  existing `_spread` helper and named module constants for limits. Order variants deterministically.
- Every candidate should normally be accepted by core. Do not emit ones the options already exclude.
- T-0007 edits `compute.py`, `simulate.py`, `bot_runner.py`, `models.py` and T-0006 edits
  `src/api/routers/game.py` at the same time. Do not touch them.

## Steps

1. `src/engine/legal_strategy.py` (new) - move `_primary_step`'s payload part, `_step_payloads`,
   `research_payloads` and the secondary branch of `_window` here; keep the old public names
   importable from `legal`. Extend:
   - Leadership `spend_influence` and secondary: payments for 0, 1, 2, ... tokens as far as the
     influence goes, cheapest waste first (planets, then trade goods), never more tokens than
     reinforcements; `distribute` and the secondary pools: all to one pool for each pool, plus an
     even split.
   - Diplomacy: every eligible system; readying: the most valuable exhausted planets by resources,
     by influence, and none; the secondary the same.
   - Politics: every player as speaker; agenda order: both orders on top, each card on the bottom,
     both on the bottom.
   - Trade: free players: none, each single player, everyone.
   - Construction: both options, all placements, all docks (as today), and the secondary.
   - Warfare: redistribution: unchanged plus moving the spare tokens to each pool; activation:
     every system that contains the player's command token or units or that their ships can reach
     (home first, as today).
   - Technology: as today, plus the second paid research, the secondary.
   - Imperial: scoring each objective from `options["objectives"]` (engine-chosen payment, see how
     `_on_step` reads `payment`) and the no-score default; every possible `return` when over the
     secret limit, in both the primary and the secondary.
2. `src/engine/legal.py`
   - `_status_phase` REDISTRIBUTE: today's default first, then gained tokens to each pool and the
     main alternative splits of the whole sheet. The fleet pool must never drop below what the
     fleets on the board need (there is a core report: `fleet_pool.fleet_report`).
   - `_strategy_phase`: when cards are given to others, every legal recipient, not only the first.
   - FLEET_POOL / CAPACITY windows: the default removal plus one alternative per removable type.
   - `discard_excess` as today.
3. `src/engine/legal_tactical.py`
   - `_moves`: besides the whole fleet with and without cargo: each ship type alone (one ship and
     all of that type), the fleet without its last capacity ship when units would stay behind, and
     cargo variants: fighters only, ground forces only, leave one ground force on each planet.
     Cargo may come only from zones core allows (`movement` pickup rules). Respect ship capacity.
   - `production_orders`: single items as today, plus bundles that use the available PRODUCTION
     and budget: for each ship type "as many as possible", infantry/fighter fill-up of the
     remaining limit, and one mixed bundle per capacity ship (carrier + fighters + infantry). Place
     ground units on each allowed ground zone, not only the first one. Include buildable
     structures only if core production allows them.
   - `_commits`: all forces on each planet (as today), all but one, and an even split over the
     planets when there are two or more.
   - `_bombards`: every target planet (as today) plus a split over two targets when there are
     several groups.
   - `invasion_custodians`: cheapest sufficient planet set first, then planets + trade goods; do
     not exhaust everything. Use `core/custodians.influence_options`.
   - `loss_plans`: besides the two existing plans, "protect capacity ships" and "lose the cheapest
     by cost" when different. Same totals, same directed-hit handling.
4. `docs/rules/R65.md` 65.8 - update the variant list so it describes the new behaviour (English,
   short, keep the `⚠️ ASSUMPTION` mark).
5. Tests
   - `tests/engine/test_legal_choices.py` (new): for every strategy card step and secondary above,
     a crafted state (see `tests/engine/test_parity_invasion.py` for the `inject` pattern) where
     each listed kind of choice is present and EVERY generated candidate is accepted by
     `apply_and_settle`; the first candidate equals the documented default; the number of
     candidates is within the limit. The same for redistribution, moves with cargo variants,
     production bundles, commits, custodians and loss plans.
   - A bounded random-game check: two 3-round games through `BotTable` with a random policy,
     asserting 0 mismatches, no stall, `first_rejected` empty, and rejected candidates below 15% of
     tried candidates (record the number in the assertion message).

## Done when

- A bot can score through Imperial, buy tokens with Leadership, ready planets with Diplomacy,
  redistribute tokens, move part of a fleet with chosen cargo and build a mixed order (tests).
- Passive games, parity and fuzz smoke tests still pass; the default candidate is unchanged.

## QA

```bash
uv run pytest -q -n 4 tests/engine/test_legal_choices.py tests/engine/test_legal_windows.py tests/engine/test_passive_games.py tests/engine/test_actions_parity.py tests/engine/test_parity_invasion.py tests/engine/test_parity_rare.py tests/engine/test_scoring_actions.py tests/engine/test_fuzz_games.py tests/engine/test_fuzz_probes.py
uv run ruff check src/engine tests/engine
uv run mypy src/engine tests/engine
```

## Out of scope

- New action kinds (T-0009), transactions, reaction policy, evaluating which choice is good.
- Optional "may" abilities inside movement and combat (Gravity Drive, AFB extra dice): T-0009.

## Result

Status: review (not committed).

### Changed files

- `src/engine/legal_strategy.py` (new) - every strategy-card payload builder: Leadership
  (payments 0..N tokens, cheapest waste first, pools/distribution), Diplomacy (all systems,
  ready by resources / by influence / none), Politics (every speaker, both agenda orders), Trade
  (none / each / everyone), Construction (both options, every placement incl. board source, every
  dock), Warfare (redistribution variants, activation of every meaningful system, home first),
  Technology (decline, every available tech, free + paid pair in one window), Imperial (no score,
  every `options["objectives"]` entry, every secret return). `status_redistributions` covers the
  status-phase step 5. Lists are deduped and capped at 60 candidates.
- `src/engine/legal.py` - delegates the primary/secondary payloads to `legal_strategy` (old names
  `research_payloads`, `_step_payloads` still importable), offers every legal recipient when the
  chosen card is given away, fleet-pool window uses `fleet_pool.removal_options`, status
  redistribution uses `legal_strategy.status_redistributions` with the fleet minimum, and a
  secondary "follow" is no longer offered when the token cannot be paid (`_secondary_payable`).
  `loss_plans` gets the registry/faction/techs for the two new plans.
- `src/engine/legal_tactical.py` - `loss_plans`: cheapest-first and protect-capacity plans (same
  totals, same directed hits); `_moves`: one ship / all ships of each type, the fleet without its
  last capacity ship, cargo as fighters only / ground forces only / leaving one per planet, each
  variant filtered with `movement.can_move`; `_cargo` uses `movement.ship_capacity` /
  `cargo_capacity_used` and no longer double-counts ships that fly as cargo; `production_orders`:
  single items, "as many as possible", fighter/infantry fill-up and one mixed bundle per capacity
  ship, every allowed ground zone, filtered with `production.validate_production`; `_commits`: all
  forces / all but one / even split (skipping sealed, station and DMZ planets); `_bombards`: every
  target plus a split over two targets; `_custodians_commits`: cheapest sufficient planet set and
  planets + trade goods (no exhausting everything); `capacity_window` uses
  `capacity.removal_options`; `invasion_begin` is not offered once the invasion was resolved.
- `src/core/capacity.py` - `removal_options(report)` (pure enumerator next to `auto_removal`).
- `src/core/fleet_pool.py` - `removal_options(state, registry, player_id, report)`.
- `docs/rules/R65.md` 65.8 - variant list rewritten for the new behaviour (still an
  `⚠️ ASSUMPTION`; combat / Space Cannon / exploration / action-card / "may" lines kept).
- `tests/engine/test_legal_choices.py` (new) - 35 tests: every primary step and secondary above on a
  real `BotTable` state (every candidate through `apply_and_settle`, default first, lists bounded),
  redistribution, fleet pool, capacity, moves with cargo, production bundles, commits, bombardment,
  Custodians, loss plans, strategy-phase recipients, and two 3-round random-policy games.

### QA (real output)

```
uv run pytest -q -n 4 tests/engine/test_legal_choices.py tests/engine/test_legal_windows.py tests/engine/test_passive_games.py tests/engine/test_actions_parity.py tests/engine/test_parity_invasion.py tests/engine/test_parity_rare.py tests/engine/test_scoring_actions.py tests/engine/test_fuzz_games.py tests/engine/test_fuzz_probes.py
101 passed in 694.11s (0:11:34)

uv run ruff check src/engine tests/engine
All checks passed!

uv run mypy src/engine tests/engine
Success: no issues found in 29 source files
```

Extra checks (core files I touched, not in the ticket QA):
`uv run pytest -q tests/test_capacity.py tests/test_fleet_pool.py tests/test_status_phase.py` -> 53
passed; `ruff`/`mypy` on `src/core/capacity.py src/core/fleet_pool.py` -> clean.

Random games (the ticket's check, numbers recorded): seed 11 `steps=387 rejected=5 tried=392
ratio=1.276%`, seed 12 `steps=447 rejected=5 tried=452 ratio=1.106%`, 0 mismatches, no stall,
`first_rejected = {}` in both.

### Skipped checks

- No frontend QA (backend-only change).
- Full `pytest -q -n auto` (whole repo) not run: other workers' files (`src/engine/compute.py`,
  `src/engine/simulate.py`, `src/core/models.py`, `src/api/**`) were dirty in the same worktree;
  the ticket QA above is green with them in place.
- `tests/engine/test_compute.py` / `test_simulate.py` (other builders' new files) were not run.

### Open questions / notes

- ⚠️ ASSUMPTIONS recorded in R65.8: Leadership "cheapest waste" = planets from the largest down,
  trade goods for the remainder; Warfare redistribution moves single tokens into each pool plus an
  even/"spare" split; the status split keeps the fleet pool at `fleet_pool.ships_by_system` max.
- Leadership / Imperial / status payloads are capped (`_MAX_TOKEN_COUNTS`, `_MAX_SECOND_PAIRS`,
  `_MAX_CANDIDATES`) so a decision step never exceeds ~60 candidates.
- `docs/PROGRESS.md` / `docs/bot/PLAN.md` were not updated (out of the ticket's file list; the
  orchestrator owns the block entry and the commit).
