---
id: T-0900
title: Make a simulated move at least three times faster with the same result
status: done
owner: builder
scope: backend
created: 2026-12-23
---

## Goal

The bot looks at three or more times as many moves in the same thinking time, and nothing about the rules or its choices changes. Today it manages
only a few of about 20 possible actions in 2 seconds. People's moves on the server get faster too.

## Context

- Source: `docs/audit/2026-12-23/BOT_PLAN_REVIEW.md` finding 5; phase 1 of `docs/plans/bot-architecture.md`, moved before `planner` with the user's yes on 2026-12-23.
- Measured by the director (throwaway script, 12 activations per position, `_lookahead` of `greedy`, CPU time; values of all simulations identical):

| Position of `src.arena.bench` | Today | `covered_components` kept | and the hook memo around two reads |
|---|---|---|---|
| 3 players, round 1 | 0.55 s | 0.30 s | 0.13 s |
| 3 players, round 3 | 0.57 s | 0.28 s | 0.14 s |
| 6 players, round 2 | 0.90 s | 0.28 s | 0.21 s |

- Applying moves is 82 % of a simulation, listing moves 16 %, evaluation 0.9 %, projection 0.3 %. Do not spend time on the last two.
- **1.** `rules_hooks.covered_components` (`src/core/rules_hooks.py:1405`) builds the same set again on every call; `faction_components.form`
  (`src/core/faction_components.py:517`) calls it for every component of every player. The set depends on the registered hooks (complete after
  `_ensure_loaded`, but tests register more), on the registry (`variant_replaced`, `variant_entries`, version in play) and on the exclusion list, which is already kept
  by `load_exclusions`. The key must be the registry object itself with a strong reference, never a bare `id()`, and a later registration must empty it.
- **2.** `reaction_pause.eligible_players` (`src/core/reaction_pause.py:524`) and `movement._auto_route` (`src/core/movement.py:645`) ask the hooks of one state again and again.
  `rules_hooks.memoize_hooks` (`:1859`) exists for this and is safe only for a state nobody changes inside the scope; the comment above `_HookMemo` says why.
  Prove for both calls that nothing under them changes the state. What a nested scope does to an outer one (`legal.py:91`, `web_data.py:386`) must be clear and tested.
- `_hooks_at_uncached` walks the whole hook registry for every question. An index by point is the next candidate if the target is not met.
- `docs/bot/ARENA.md` section 5 says about 20 ms per move: `src.arena.bench` times only the default candidate, usually a cheap one.
- T-0886 and T-0887 change `reaction_pause.py`; this ticket starts after their commit. T-0892 changes `movement.py` later.

## Steps

1. `src/arena/bench.py`: one more column, the time of a whole `greedy` simulation (mean of several activations), so that the number the bot feels is in the report. Record
   the numbers before any other change.
2. `src/core/rules_hooks.py`: `covered_components` is computed once per registry and hook set.
3. `src/core/reaction_pause.py`, `src/core/movement.py`: the read-only questions run inside a hook memo scope.
4. Only if the target is missed: profile again, take the next largest item in `src/core/rules_hooks.py` or `src/core/tactical.py`, and write the profile into `## Result`.
5. `+tests/engine/test_simulation_speed_parity.py`: on several positions (action phase, open fight, invasion, a reaction window, official and PAX) the state after
   each legal move is the same with and without the new caches. No test measures seconds.
6. `tests/test_rules_hooks.py`: a hook registered later, another registry and another content set get their own answer; a changed state is never
   answered from an old entry.
7. `docs/bot/ARENA.md` section 5: the new numbers and what they mean for 2 s and 10 s.

## Done when

- One simulation is at least 3 times faster than before on the 3-player positions and at least 2.5 times on the 6-player one, same machine, same load, run in turns (old, new, old, new).
- With the same seed and iteration limit `greedy` returns the same order as before on every position of `tests/engine/test_greedy_positions.py`.
- No cache lives longer than its registry or survives a new hook registration; no cached value can be changed by a caller.
- `## Result` has the table before and after and `### Anti-vacuity` for the parity test (a deliberately stale entry makes it red).

## QA

```bash
uv run pytest -q -n auto tests/test_rules_hooks.py tests/test_rules_hooks_points.py tests/test_faction_components.py tests/test_reaction_pause.py tests/test_movement.py tests/test_movement_route.py tests/engine/test_legal_cache.py tests/engine/test_simulate.py tests/engine/test_actions_parity.py tests/engine/test_greedy.py tests/engine/test_greedy_positions.py tests/engine/test_simulation_speed_parity.py
uv run ruff check src/core/rules_hooks.py src/core/reaction_pause.py src/core/movement.py src/arena/bench.py tests/engine/test_simulation_speed_parity.py tests/test_rules_hooks.py
uv run mypy src/core/rules_hooks.py src/core/reaction_pause.py src/core/movement.py src/arena/bench.py tests/engine/test_simulation_speed_parity.py
uv run python -m src.arena.bench
```

The benchmark runs with no other heavy run beside it. The full suite is the batch run of the step.

## Out of scope

- A second, simplified copy of the rules (`engine/fast`), new dependencies, several cores for one decision.
- The evaluation and the choice of the bot (T-0899, T-0897); thinking time in `engine_config.json`.
- Whole bot games.

## Result

Changed files: `src/arena/bench.py` (step 1: `greedy cpu` column - mean CPU time of one
greedy `_lookahead` simulated move over all candidates x 2 activations, live settings;
recorded before any production change), `src/core/rules_hooks.py` (`covered_components`
cache keyed by the registry object itself held by identity + exclusion tuple + registration
generation + hook-list identity/length; every registration site and the `temporary_hooks`
restore invalidate it; by-point hook index (step 4) rebuilt lazily when the hook list is
swapped; memo scope thread guard) — superseded by Attempt 2: one epoch object replaces
generation/lock/list checks + thread guard, `eligible_players` scope removed (see
`### Attempt 2`), `src/core/reaction_pause.py` and `src/core/movement.py`
(memo scope wrappers around `eligible_players` / `_auto_route`),
`tests/test_rules_hooks.py` (cache/scope tests), `+tests/engine/test_simulation_speed_parity.py`,
`docs/bot/ARENA.md` section 5. `src/core/tactical.py` untouched (target met without it).

Memo-scope proof (also in the two docstrings): under `eligible_players` everything only
reads - `live_relation_subjects` (public deck/hand data), `window_component_users` ->
`faction_components.playability` (documented non-mutating; its one dry run
`play_component_action(run_effect=False)` works on a clone), promissory reads,
`salvage_yard_cards`; hooks are only listed, never fired, and only hook LISTS are cached
(each hook fn is still called with the live state by its caller). Under `_auto_route`,
`route_through`/`legal_routes` are pure searches and `can_move` is documented
non-mutating. Nested scopes shadow the outer scope (fresh answers inside, nothing leaks
out, outer restored intact - tested); a scope belongs to its opening thread (tested with a
deliberately inherited foreign scope). Step 4 note: after steps 2-3 the 3-player round-3
turn ratio was borderline (~2.95x), so the by-point index named in the ticket was added;
it also had to survive a wholesale `_REGISTRY` swap (found by `test_simulate`), hence the
lazy rebuild on list identity/length change. — superseded by Attempt 2: the index is built
locally per epoch and published atomically; no list-identity rebuild remains (registrations
go through the public API, `test_simulate` included).

Speed (CPU ms per simulated move; other builders/designer load this machine, so turns):
full bench before (load ~28% at start) -> after (load 7%):

| Bench position | Before | After | Ratio |
|---|---|---|---|
| 3p round 1 | 542.46 | 133.49 | 4.1x |
| 3p round 3 | 511.10 | 150.08 | 3.4x |
| 3p round 6 | 337.40 | 100.10 | 3.4x |
| 6p round 1 | 716.80 | 137.70 | 5.2x |
| 6p round 3 | 508.68 | 105.90 | 4.8x |
| 6p round 6 | 1444.60 | 173.30 | 8.3x |
| median | 526.78 | 135.59 | 3.9x |

Interleaved turns on 3p R1 / 3p R3 / 6p R3 (mean of 2 activations per run): new 172.6/157.5/155.8
(load 62%), old 747.6/513.6/482.6 (12%), new 182.7/175.6/117.6 (19%), old 571.7/467.9/627.2 (49%);
after the by-point index: new 121.6/132.8/114.1 (63%), full-old (no cache, no wrappers, no
index) 659.6/506.6/576.8 (25%), new 163.0/143.1/136.7 (74%). Adjacent old/new ratios with the
final code: 4.0-5.4x (3p R1), 3.5-3.8x (3p R3), 4.2-5.1x (6p R3). At ~140 ms/simulated move the
2 s budget tries ~12 moves (was ~3) and the 10 s budget ~60 (was ~16).

QA: `uv run pytest -q -n auto <ticket QA test list>` - 285 passed (first run 1 failure in
`test_simulate.py::test_declining_a_redacted_offer_settles_on_the_filled_state`, caused by
the new by-point index not seeing a monkeypatched `_REGISTRY`; fixed by the lazy index
rebuild + covered-cache list guard, then the full set re-ran green). `ruff check` on the
ticket files - clean. `mypy` on the ticket files - clean (5 files). `uv run python -m
src.arena.bench` - run above. Skipped: full pytest suite (orchestrator batch run per test
budget), `--content pax` bench (not in `## QA`; PAX correctness is covered by the parity
test), Playwright (none in `## QA`). No arena, no whole bot games.

### Anti-vacuity

Parity test, deliberately stale entry: edited `hooks_at` in `src/core/rules_hooks.py` to
store an empty list instead of the computed result (`scope.put(key, owner, [])`), ran
`uv run pytest -q tests/engine/test_simulation_speed_parity.py` - red:
`FAILED test_parity_action_phase_official ... assert with_caches == without At index 4 diff`
(1 failed, 4 passed). Restored the line; re-run of the parity file plus `test_rules_hooks.py`
green (22 passed).
Covered cache, production change reverted: made `covered_components` return
`_covered_components_uncached(registry)` directly - the two cache tests went red
(`test_covered_components_is_cached_and_a_later_registration_empties_it`,
`test_covered_components_cached_value_cannot_be_changed_by_a_caller`, identity assertions).
Restored; green again in the QA run above.

### Attempt 2 — review rework (both reviews: CHANGES_REQUESTED)

1. **Index race fixed by construction.** `_hooks_by_point()` now builds into a LOCAL dict
   and publishes with one assignment into the current cache epoch; the shared-dict
   clear-and-refill in `_sync_hook_index` is gone. Attempt-1 reproduction (throwaway
   script, `sys.setswitchinterval(1e-6)`, 300 trials x 8 barrier threads forcing a
   rebuild): the shared index ended with 120 entries for 15 hooks (8x duplicates, kept
   until restart). Honest limit of that probe: its `hooks_at` lists still matched the
   walk because the probe player owned no hooks at the probed point - the corruption was
   in the index itself (a MODIFY hook would double-count for an owning player). The new
   barrier test in `tests/test_rules_hooks.py` (20 trials) is green on the new code.
2. **One mechanism for both caches.** Generation counter, lock, list-identity and length
   checks are gone. Both caches live in one epoch object (`_HookCaches` in
   `rules_hooks.py`); `_registry_changed()` swaps in a fresh epoch with one assignment
   and is called by every registration and on `temporary_hooks` exit. The proposed
   `functools.lru_cache`/`cache` shape was NOT adopted for one reason, recorded also in
   the code comment: a build that started before a registration can finish and be STORED
   by `lru_cache` after the `cache_clear` meant to kill it, whereas the epoch check
   (`_HOOK_CACHES is caches` before each store) closes exactly that window lock-free -
   stores go to a complete local value or not at all. Covered answers are bounded
   (32-entry eviction, race-guarded). `tests/engine/test_simulate.py:358` now uses
   `temporary_hooks()` + the public `register` API instead of swapping `_REGISTRY`
   (extracted helper `_declining_offer_body`); the test-suite fake registry is a plain
   hashable class (identity hash, like `StaticDataRegistry`).
3. **Memo thread-id removed.** Grep/AST check of every `memoize_hooks` user confirms all
   four are synchronous (`engine.legal.legal_actions`, `api.web_data.build_web_data`,
   `movement._auto_route`, and the former `reaction_pause` wrapper): a scope opens and
   closes without yielding, and the `ContextVar` already isolates tasks/threads. The
   guard and its test are deleted. Exception-restores-outer is now tested instead
   (`test_nested_memo_scope_is_restored_after_an_exception_inside_it`).
4. **Index tests.** `hooks_at` equals a full walk (order included) for every registered
   point, official and PAX (`registry`/`pax_registry` bound); a later registration is
   seen at once and gone after `temporary_hooks`; concurrent first reads (barrier x8,
   20 trials) never duplicate or miss.
5. **Parity sensitivity.** `_without_caches` now also turns the index off (full walk per
   read); outcomes include the legal list and the seat's `faction_components.playability`
   rows (where a wrong `covered_components` shows - it cannot change apply outcomes, only
   the `implemented` flags). Each position carries a decisive component: movement bonus
   tech (action official/PAX), movement step into a defended planet + commit-from-planets
   permit (invasion), Antimass into an asteroid field held by an enemy fleet (open
   fight), planet-value swap hook + Xxcha Quash holder (agenda). Verified red per
   position: deliberately stale memo entry (empty list stored) -> all 5 parity tests
   FAILED; wrong covered (empty frozenset stored) -> all 5 FAILED. Restored code: green.
6. **Greedy order.** By script (throwaway, captures every position built in
   `test_greedy_positions.py` through its `_check`, including the monkeypatch one):
   whole `result.order` AND the legal list identical with/without caches for all
   20 positions x seeds 0/1/2, iteration limit 200 - TOTAL 60, MISMATCHES 0. (The forced-
   vote position was compared without its `required_outcomes` monkeypatch active - both
   modes under identical conditions.)
7. **Proof corrected** in `reaction_pause.eligible_players`: hook functions and input
   builders DO run under it (`playability` -> dry run -> `actions_allowed` -> `modify`);
   the real rule is nothing under it may WRITE to `state`. The eligible memo scope itself
   was then measured (point 10) and removed; the corrected proof stays as the function's
   contract note.
8. **Docs/bench.** `docs/bot/ARENA.md` section 5 now carries the final per-position table
   (ratios 4.1-10.9x, median 5.0x, 6p round 6 included). `src/arena/bench.py` passes the
   same shared `odds_cache` and shares as the real `greedy` (`greedy.py`), for old and new
   alike. `docs/bot/PLAN.md` gained the short "Simulation speed" row the engine CLAUDE.md
   asks for.
9. **Scopes measured alone** (bench harness, CPU ms/simulated move, turns): eligible
   scope on/off flipped sign by position (3p: 96.8/99.5 on vs 107.7 off; 6p: 85.9 on vs
   81.6 off) - nothing consistent once the index exists, so REMOVED. Movement scope off
   cost 195.3 vs ~97-129 ms on 3p (neutral on 6p) - KEPT.

Speed after attempt 2 (same harness, shared odds cache, old = no covered cache, no index,
no movement scope; turns with loads): new 100.2/115.5/108.5 (49%), old 567.3/627.5/551.2
(4%), new 158.3/157.9/99.0 (45%), old 835.6/571.5/776.5 (33%), new 132.5/125.8/125.4 (33%)
for 3p R1 / 3p R3 / 6p R3 - medians 5.3x / 4.8x / 6.1x, every adjacent ratio > 3.5x. Final
full bench (load 18%): greedy cpu 99.52 / 111.84 / 81.54 / 143.55 / 75.95 / 132.81 ms,
median 105.68 ms (pre-T-0900 bench median 526.78 ms).

QA (once, at the end): ticket `## QA` pytest list plus `tests/test_pax_kit.py`,
`tests/test_pax_catalogue_guard.py` and all six `tests/test_pax_gate_*.py` - 1794 passed.
`ruff check` on all touched files (including `tests/engine/test_simulate.py`) - clean.
`mypy` on the ticket's five files - clean. `uv run python -m src.arena.bench` - above.
Skipped: full pytest suite (orchestrator batch run). Anti-vacuity evidence for the parity
test is item 5 above (both breaks red on all five positions, restored green in QA);
attempt-1 evidence stands under `### Anti-vacuity`.

### Closing list

1. **Thread test fixed and proven.** The probed point now carries hooks p1 owns
   (three registered inside `temporary_hooks` for its faction/technologies;
   `len(expected) >= 2` asserted), `sys.setswitchinterval(1e-6)` is set around the loop
   and restored in `finally`, the session `registry` fixture is bound INSIDE each thread
   (spawned threads start with an empty context). Anti-vacuity: with attempt 1's shared
   clear-and-refill index put back temporarily the test was red in 5 of 5 runs
   (duplicate entries in the answers); with the current code green in 5 of 5 runs
   (~0.6 s each, under the ~2 s budget).
2. **Every registration path tested.** `test_every_registration_path_changes_the_cache_epoch`
   discovers the public `register*`/`declare*` names from the module itself (plus
   `on_event`) and fails if a new one has no entry; each runner asserts the epoch object
   changed inside `temporary_hooks`, covered-feeding paths also assert their probe key in
   `covered_components` (including a variant registration against a fake registry), and
   nothing leaks out. `temporary_hooks` now also snapshots `_VARIANT_EFFECTS`,
   `_VARIANT_INPUTS`, `_VARIANT_ABILITIES`, `_VARIANT_ABILITY_INPUTS`, `_PREVIEWS`,
   `_SUPERSEDED`, `_ABILITIES`, `_ABILITY_INPUTS` (plus `_RULE_SOURCES` and the four
   provider lists), and the four provider registrations + `declare_rule_source` now call
   `_registry_changed()` like every other registration. Anti-vacuity: with the
   `_registry_changed()` call removed from `register_effect`'s official path the test
   went red (`_HOOK_CACHES is not epoch_before` failed); restored, green.
3. **Comments state rules only.** Epoch/memo comments in `rules_hooks.py` (one-assignment
   publish, identity check before a store kept, nesting shadows/restores, three memo
   users), `reaction_pause.py` ("nothing may write to state" kept, measurement history
   removed), and the listed test comments no longer carry attempt/review/measurement
   history.
4. **Eviction** is the snapshot-key form: take the oldest key from `list(...)`, then
   `pop(oldest, None)` - no try/except, cannot raise when another thread changes the dict.
5. **Small tests:** `_fake_registry` wrapper dropped (the hashable class used directly),
   the frozenset/mutation check folded into the first cache test (second test deleted),
   unused `monkeypatch` parameter removed from the redacted-offer test.
6. **Shared greedy setup.** `bench.greedy_pass_setup` (determinize + live settings +
   shared odds cache/shares) is used by both the bench column and the parity test;
   `src/engine/algorithms/greedy.py` untouched. Bench docstrings and ARENA.md now say the
   pass setup is included in the timed time; `measure`'s "four operations" wording fixed.
7. **Numbers.** ARENA.md load range corrected to the final turns (4-49%, ratios
   3.6-7.8x); the legal-warm/apply figures carry their source (the final bench run in
   Attempt 2). The two superseded spots in the first `## Result` are marked as replaced
   by Attempt 2.

QA once: ticket `## QA` without the benchmark plus `tests/test_hook_coverage.py`,
`tests/test_pax_catalogue_guard.py`, `tests/test_variants.py`,
`tests/test_pax_errata_inherit.py`, `tests/test_pax_gate_leaders.py`,
`tests/test_pax_gate_objectives.py` - 1699 passed. `ruff check` on all touched files
(including `tests/engine/test_simulate.py`) - clean. `mypy` on the ticket's five files -
clean. Epoch cache, index and movement scope unchanged in behaviour except items 2/4
(snapshot/invalidation additions and the eviction form). Skipped: full pytest suite
(orchestrator batch run), benchmark re-run (bench code changed only by sharing the setup
helper; numbers in Attempt 2 already use the same timed setup).
Post-closing fix (orchestrator QA): the registration runners in
`tests/test_rules_hooks.py` rewritten as `(thunk, probe)` pairs (no tuple trick, no
ignores) - `uv run mypy src tests` clean (903 files), ruff clean, the file's tests green.

### Orchestrator (2026-12-24)

- Both reviews (DeepSeek V4.1 Flash) found the caches correct; their points were tests, comments and numbers. The closing list was read by the orchestrator, no further review round.
- QA: pytest 1616 passed (ticket list, layer guard, PAX catalogue guard, variants, hook coverage); ruff and mypy on `src tests` clean.
- Own bench, final code, machine load 27-50 %: greedy cpu median 128.38 ms (81-181 ms), 4.1x against 526.78 ms.
