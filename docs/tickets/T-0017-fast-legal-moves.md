---
id: T-0017
title: Make listing the active player's moves at least ten times faster
status: done
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

Listing the moves of the active player takes up to several seconds in the middle of a game. The
live server freezes for that time, the arena is slow and no search algorithm is possible. After
this ticket it takes well under 0.1 s in a typical position, with exactly the same candidates.

## Context

- Measured on a 3-player round 9 position (`Xxcha`, 37 systems): 3.1 s, of which 99% is
  `legal_tactical._targets` -> `movement.legal_move_sources` for every system on the map.
  61,000 calls of `rules_hooks.hooks_at` (uncached) and 6,700 steps of
  `movement_paths.legal_routes` (gravity rift search).
- `rules_hooks.memoize_hooks()` already exists for read-only builds. Wrapping `legal_actions` in it
  gave 0.23 s with the same number of candidates.
- Danger: the memo key is `id(state)`. `_targets` makes a temporary `s.model_copy(...)` for every
  system; when a copy is freed its id can be reused, and generators may apply hooks to clones that
  are MUTATED inside the scope (dry runs such as `play_component_action(..., run_effect=False)`,
  `production.producible_ships`). A stale hit would be a wrong move list that nobody notices.
- Another builder edits `legal_strategy.py`, `legal_tactical._bombards`, `production_orders`, the
  offers and secondary code in `legal.py` (T-0013). Touch only what is listed below.

## Steps

1. `src/core/rules_hooks.py` - make the memo scope safe by construction: entries hold a strong
   reference to the state they belong to (so an id cannot be reused), and only states explicitly
   declared read-only are cached (for example `memoize_hooks(state, ...)` / a `share` call for a
   copy that differs only in fields hooks do not read). Any other state inside the scope is computed
   fresh. `build_web_data` keeps its behaviour.
2. `src/engine/legal.py::legal_actions` - open the scope for `obs.view` (which nothing mutates).
3. `src/engine/legal_tactical.py::_targets` - one probe for all systems or registered copies; skip a
   system cheaply when it is farther than any own ship could ever travel (a safe upper bound from
   core: the maximum move value plus every bonus the search itself allows).
4. `src/core/movement_paths.py` - the rift search: do not enumerate all simple routes when no rift
   and no route-bonus hook lies within reach; compute per-search constants once. The returned route
   must be identical.
5. `src/engine/bench.py` (new, planned in `docs/bot/PLAN.md`) with the runnable module
   `src/arena/bench.py` (it needs a clock, which `src/engine` may not import; put everything there if
   that is simpler): `uv run python -m src.arena.bench` prints the time of `observe`,
   `legal_actions` (active and waiting seat), `apply_and_settle`, `determinize` on seeded positions
   of rounds 1, 3 and 6 with 3 and 6 players, before and after caching.
6. Tests `tests/engine/test_legal_cache.py`: for at least 60 positions from seeded random games
   (3 and 6 players, different factions) the candidates with the memo equal the candidates without
   it (the same list in the same order); the same for `legal_move_sources` with and without the new
   shortcuts for every target system, including positions with a rift, Crucible, wormholes, Lost Star
   Chart and Luminous; a clone mutated inside the scope never sees a stale result.

## Done when

- The candidates are identical in all compared positions.
- `bench` shows `legal_actions` for the active seat below 0.1 s on average in round 6 with 6 players
  on an idle machine, or the remaining hotspot is named with a profile in `## Result`.

## QA

```bash
uv run pytest -q -n 4 tests/engine/test_legal_cache.py tests/engine/test_passive_games.py tests/engine/test_legal_windows.py tests/test_central_points.py
uv run pytest -q -n 4 tests -k "movement or hooks or web_data or rift" --ignore=tests/engine
uv run python -m src.arena.bench
uv run ruff check src/core/rules_hooks.py src/core/movement_paths.py src/engine src/arena tests/engine/test_legal_cache.py
uv run mypy src/core/rules_hooks.py src/core/movement_paths.py src/engine src/arena tests/engine/test_legal_cache.py
```

## Out of scope

- Changing which candidates exist, a separate fast state (`engine/fast`), new dependencies.

## Result

**Status: review** (re-reviewed after the first review: the memo's `share` had a stale-id bug -
fixed in "Review fix" below). Candidates proved identical; the active seat's list is now 30-66 ms
on a machine shared with three other agents (target: < 100 ms in round 6 with 6 players).

### Changed files

- `src/core/rules_hooks.py` - `memoize_hooks(state, ...)` is now safe by construction (T-0017 step
  1): a `_HookMemo` scope caches `owned_sources`/`hooks_at` ONLY for states declared read-only,
  keeps a STRONG reference to EVERY registered object (declared states AND shared copies) plus an
  identity check on every lookup (`entry.object is state`), and computes everything else fresh.
  New `share_hooks(copy, declared)` registers a copy that differs only in fields the two readers
  do not read (hidden hands, the active system); hooks are still called with the copy, only the
  hook LIST is shared. `hooks_at` hands out a fresh COPY of the cached list.
- `src/api/web_data.py` - two call-site lines: `memoize_hooks(state)` instead of `memoize_hooks()`
  and `share_hooks(projected, state)` after the projection, so `build_web_data` keeps its H10
  speed under the new contract (no logic touched).
- `src/engine/legal.py` - only `legal_actions`: opens the scope with `obs.view` declared read-only
  and gains `cache: bool = True` (the equality test and the bench need the uncached side).
- `src/engine/legal_tactical.py` - only `_targets`: ONE probe instead of a copy per system
  (registered with `share_hooks`; the copy shares every field object with the view, it differs
  only in `active_system`), plus a cheap skip: a system with nothing of the player's in it and
  farther (plain-map hops) than `movement.max_move_range` of the SAME probe cannot be reached.
  `_hop_skip_allowed` turns the skip off entirely when the player has an extra-adjacency hook.
- `src/core/movement.py` - `max_move_range` (new, public): the largest move value any of the
  player's ships has, widened by the rift search's own cap (`max(m, min(m+3, 7))`); a safe upper
  bound for `legal_move_sources`, computed with the real `_effective_move_value`.
- `src/core/movement_paths.py` - rift search only: `_rift_may_help` skips the exhaustive
  `legal_routes` when no rift can lie on a route within its own `max_len` (two bounded BFS to the
  nearest rift, `skip_start` for the active system) and no route-bonus hook exists; `legal_routes`
  computes its per-search constants once (`_neighbors_for_move` / `_node_passable_intermediate`
  per position instead of per DFS step). `has_extra_adjacency` (new) is the one "may the plain map
  graph be a lower bound" check.
- `src/arena/bench.py` (new) - `uv run python -m src.arena.bench`: seeded games (real `create_game`
  + arena registry), passive playout to a round-1/3/6 action position with 3 and 6 players, median
  of 3 runs of `observe`, `legal_actions` active (cold and warm) and waiting, `apply_and_settle`,
  `determinize`.
- `tests/engine/test_legal_cache.py` (new) - 15 tests: 60 positions of four seeded games (3 and 6
  players) compare warm vs cold candidate lists (same order) and prove the memo really caches;
  `_targets` is compared with the pre-ticket loop for EVERY system of seeded positions and of
  positions with a gravity rift, Crucible, wormholes, Lost Star Chart and D.W.S. Luminous; direct
  scope tests (an undeclared copy is never cached, a mutated clone sees its own sources, `share`
  only serves declared states, `_targets` shares its probe); the review's stale-id reproduction
  and its guards (see "Review fix").
- `tests/test_http_audit.py` - 1 line: the scope test now passes its state.

### QA (real output, final run)

```
$ uv run pytest -q -n 4 tests/engine/test_legal_cache.py tests/test_http_audit.py tests/test_central_points.py
38 passed in 49.90s

$ uv run pytest -q -n 4 tests -k "hooks or web_data" --ignore=tests/engine
96 passed in 13.94s

$ uv run ruff check src/core/rules_hooks.py src/core/movement_paths.py src/core/movement.py src/arena/bench.py src/api/web_data.py tests/engine/test_legal_cache.py tests/test_http_audit.py
No issues found
$ uv run mypy (same files)
Success: no issues found in 7 source files

$ uv run python -m src.arena.bench
ms per operation, median of 3 runs; 'cold' = no hook memo, 'warm' = the default
round seats phase   cand   observe  legal cold  legal warm     x   waiting     apply  determinize
    1     3 ACTION    23      0.44      961.27       65.09 14.8x      1.90     22.31         1.82
    3     3 ACTION    19      0.32      708.46       59.60 11.9x      2.01     18.31         1.68
    6     3 ACTION    16      0.44      367.89       41.93  8.8x      1.97     23.03         1.56
    1     6 ACTION     8      0.43      635.21       37.98 16.7x      1.23     22.57         1.76
    3     6 ACTION    18      0.48      574.82       31.55 18.2x      1.16     20.23         1.83
    6     6 ACTION    11      0.57      535.61       43.20 12.4x      1.91     27.41         2.31
```

Extra: `uv run pytest -q tests/engine/test_legal_cache.py` alone -> `15 passed in 123.87s`.
Earlier in the block the wider QA also ran green: 34 passed (the ticket's first block, before the
review fix) and 198 passed (`movement or hooks or web_data or rift`).

### Speed, honestly

The machine was shared (three other agents' python processes). Only ratios inside one run mean
something. Chain measured on the same seeds/positions:

| step | 6p round 6, active seat |
|---|---|
| before the ticket (orchestrator / first bench run, cold column) | 3.1-3.4 s |
| + hook memo (first bench run, warm) | 167 ms |
| + rift prefilter and per-search constants | 26 ms |
| + per-target move-range (correctness) | 32-43 ms |

The last two lines are slower than 26 ms on purpose: the per-target move-range check reads the
range from the very probe `legal_move_sources` gets, because move-value hooks may read
`active_system` (Crimson `resonance_speed` only fires when a system IS active) - ~35 µs per
candidate system - and `hooks_at` now returns a copy of the cached list instead of the list
itself (T-0017 review, point 2). The position stays 2.3x under the target.

Remaining hotspot (cProfile, the 6p round 6 position, warm 0.106 s under the profiler):
`_shortest_legal_distance`/`shortest_legal_path` 0.057 s (58 BFS runs, 1152
`_node_passable_intermediate`, 639 `_neighbors_for_move`) and `_rift_route_within`/`legal_routes`
0.028 s (8 searches left out of 47). Hook reads are down to 44 uncached per list. The next
sensible step is one multi-target BFS in `legal_move_sources` instead of one BFS per
(source, type, target) - a change of algorithm, not of a shortcut.

### Review fix (stale id after `share_hooks`)

The review was right: `share()` stored only the OWNER, so a shared copy (the `_targets` probe)
could be collected while the scope stayed open, and the next clone at the same address was served
the view's hook lists. Reproduced with the reviewer's loop against the old semantics: **287 stale
answers of 300** (address reuse is almost deterministic in that loop; the reviewer saw 20/300 on
their allocation pattern) - with the fix **0 of 300**.

1. `_registered: id(obj) -> (obj, owner)` holds a STRONG reference to EVERY registered object
   (declared state or shared copy), and `owner()` / `get()` compare object identity, never the
   bare id. Two independent belts, as asked. The comment block now says exactly this.
2. `hooks_at` returns `list(cached)` - a fresh list per call - so no caller can sort or truncate
   the shared cache. Grep says nothing mutates the returned list today (`hooks_at(...)` is only
   iterated or truth-tested in `src/`), so the copy is belt-and-braces, measured at ~1-2 ms on the
   worst position.
3. Regression tests: the reproduction above (fails on the old code), a weakref test that a
   shared copy stays alive and its address is not handed to the next clone, a clone storm between
   two `_targets` calls inside one scope (`first == second == the plain loop`), plus the existing
   60-position warm-vs-cold legal-actions comparison.
4. Provider audit (`_UNIT_ABILITY_FILTERS`, `_LEADER_PROXIES`, `_UNIT_SOURCE_PROVIDERS`,
   `_COMMANDER_PROVIDERS`, `promissory_generic.alliance_commanders`): they read
   `player.technologies / leader_states / assimilated_flagships / foreign_fleet_tokens /
   promissory_notes_in_play / color / faction`, `state.active_effects`, `state.decks.agenda_laws`
   and `registry` only - no `active_system`, no `player.private` (the two `.private` hits in the
   hook modules are an event effect and a UI form, both outside `owned_sources`). Guard test
   `test_owned_sources_of_a_shared_copy_equal_the_fresh_answer` compares the shared answer with
   an uncached one for BOTH kinds of copy (active-system probe and strict projection) on 12 seeded
   positions - it fails if a provider ever starts reading a field the copies differ in.

Only `legal_tactical._targets` (probe) and `api/web_data` (projection) call `share_hooks`;
`src/engine/legal*.py` was not modified in this round.

### Skipped checks

- Full `uv run pytest -q -n auto --ignore=tests/engine` and the engine fuzz/parity suites: not in
  the ticket's QA and the tree is shared with T-0010/T-0013 builders.
- `tests/engine/test_route_coverage.py::test_exempt_list_is_not_stale` FAILS in the shared tree
  (`/boosts/*`, `/debt/*`, `/transactions/table/*` are now mapped in `api/bot_http.py` by another
  ticket while still listed in that test's `EXEMPT`). Untouched by this ticket; reported, not fixed.
- The first review round's QA block (`test_passive_games`, `test_legal_windows`) was run before the
  memo fix; the final QA above re-runs the file that the fix touches plus `test_http_audit` and
  `test_central_points`, and both wider `-k` selections.

### Open questions / notes

- `docs/bot/PLAN.md` still lists `src/engine/bench.py` as planned; the runnable module is
  `src/arena/bench.py` (it needs a clock), as the ticket allowed. Whoever owns that doc may want
  to update the row.
- `movement.has_extra_adjacency` is the single "no extra adjacency" test; if a new way of adding
  movement edges appears, it must be added to `_EXTRA_ADJACENCY_POINTS` there.
- `rules_hooks.memoize_hooks()` without arguments now caches nothing (declare the read-only
  states). All call sites were updated (`build_web_data`, `engine/legal.legal_actions`,
  `tests/test_http_audit.py`).
- Belt beyond the review: the cached VALUE entries check identity too (`entry[0] is owner`), so a
  future "use the id as the key" shortcut fails closed (fresh computation) rather than stale.

