---
id: T-0732
title: Greedy novelty mode - prefer a legal move of a kind/component not yet played in this run
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

A testing greedy bot remembers (through its caller) which kinds of moves and which components were already
played in the run, and when a legal move it has never seen shows up (a rare card, relic, leader, law, reaction
window), it plays it. The bot still plays sensibly otherwise, so games reach the late game, but no rare move is
skipped just because random exploration did not happen to pick it. Live games keep today's greedy.

## Context

- User decision 2026-12-19: the bot is an app tester first; every mechanism in the full bot test.
- Builds on T-0727 explore mode (`src/engine/algorithms/greedy.py`, `_explore_first`, uniform kind pick) and
  T-0728 (same files). Read both tickets' `## Result` first.
- Algorithms have no memory between decisions: `DecisionRequest` (`src/engine/compute.py:44-57`) has
  `params: dict[str, Any]`, `DecisionContext` (`:147-153`) is fresh per decision with `random.Random(seed)`.
  The novelty memory therefore comes IN from the caller through `params` (e.g. `params["seen"]`: a collection of
  signature strings) and the chosen action's signature goes OUT so the caller can add it. Keep the algorithm a
  pure module-level function with picklable inputs (`src/engine/CLAUDE.md`, process executor).
- Signature: stable string from data the bot may see: the decision context (pending window type, or phase) +
  `action.kind` + the component id the action names (card / tech / leader / relic / promissory / law / agenda /
  ability id). Action shapes: `src/engine/actions.py`, `actions_components.py`, `actions_social.py`,
  `actions_tactical.py`. Unit ids, coordinates, counts, payment splits are NOT part of the signature
  (otherwise every tactical move is "new").
- Ending moves (`_ENDING`, `_SKIP_STEP` in `greedy.py`) are never pushed by novelty; rejected / untried
  candidates never move to the front (same rule as explore).
- Parameters only in `assets/config/engine_config.json` `bot.algorithm_params.greedy`; documented as
  `⚠️ ASSUMPTION` in `docs/rules/R65.md` §65.8 (design heuristic, user decision 2026-12-19).

## Steps

1. `+src/engine/signature.py` - `action_signature(action, observation) -> str` (pure, documented, unit-tested),
   with one table of which field names carry a component id.
2. `src/engine/algorithms/greedy.py` - setting `novelty` (probability 0..1, default 0). When `novelty > 0` and
   `params["seen"]` is given: among accepted non-ending candidates whose signature is NOT in `seen`, pick one
   (deterministic order: rarest kind first, then `context.rng`) and move it to the front with probability
   `novelty`. Novelty runs before explore; when novelty moved something, explore does not draw. With
   `novelty` 0 or absent: no extra RNG draw, identical orders. Return the signatures of the ordered candidates
   (or of order[0]) in `DecisionResult` only if a field exists for it; otherwise expose a module function the
   caller uses to compute the chosen action's signature (preferred: callers call `action_signature` directly).
3. `assets/config/engine_config.json` - `"novelty": 0.0` with a `_comment` mention. `docs/rules/R65.md` §65.8 -
   one `⚠️ ASSUMPTION` bullet.
4. `tests/engine/test_greedy.py` (+ `+tests/engine/test_signature.py`) - cases: novelty 0/absent = same order and
   same RNG draw count; novelty 1 with an unseen non-ending candidate puts it first; with every candidate seen
   nothing moves; a rejected candidate is never moved; two tactical moves with different units share a
   signature; two different action cards do not.

## Done when

- Tests above pass; anti-vacuity recorded; live default unchanged.

## QA

```bash
uv run pytest -q tests/engine/test_greedy.py tests/engine/test_signature.py
uv run ruff check src/engine/signature.py src/engine/algorithms/greedy.py tests/engine/test_greedy.py tests/engine/test_signature.py
uv run mypy src/engine/signature.py src/engine/algorithms/greedy.py tests/engine/test_greedy.py tests/engine/test_signature.py
uv run pytest -q tests/engine/test_layer_guard.py tests/test_tickets.py
```

## Out of scope

- Feeding `seen` from the fuzzer or arena (T-0733).
- Evaluation weights (T-0728), live-game defaults.

## Result

Changed files:
- `+src/engine/signature.py` - pure `action_signature(action, observation) -> str` and
  `decision_context(observation)`: `window:<WindowType>` when `pending_window` is open, else
  `phase:<Phase>`, then `action.kind`, then component ids from ONE allowlist table
  `COMPONENT_ID_FIELDS` (`card`, `card_id`, `component_id`, `law`, `note_id`, `objective_id`,
  `relic_id`, `tech_id`; field -> stable label). Unit ids, coordinates, counts and payment splits
  are not in the table and never enter the signature.
- `src/engine/algorithms/greedy.py` - `novelty` setting (clamped 0..1, default 0); docstring point 8.
  `params["seen"]` is read into a `frozenset`; when `novelty > 0` and `seen` is given, one
  `context.rng.random()` coin is drawn, then `_novelty_first` moves the rarest-kind unseen accepted
  non-ending candidate to the front (`min` on `(count, kind)`, then `rng.choice` among its
  indices). Ending kinds, rejected and untried candidates are excluded; empty pool returns the order
  unchanged and `False`. Novelty runs before explore; explore is skipped (no draw) only when novelty
  actually moved something. With `novelty` 0/absent no extra draw (verified: order `(4,5,0,1,3,2)`,
  385 calls/state unchanged). No `DecisionResult` field added; callers call `action_signature`.
- `assets/config/engine_config.json` - `algorithm_params.greedy.novelty = 0.0` and `_comment`
  mention (0 for live games, fuzzer/arena passes seen signatures in T-0733).
- `docs/rules/R65.md` §65.8 - one `⚠️ ASSUMPTION` bullet for novelty mode, signature contents,
  explore interaction and live default 0.
- `tests/engine/test_greedy.py` - 6 novelty tests: absent/0 with `seen` keeps order and 385 RNG
  calls (same state); novelty 1 moves the unseen non-ending candidate (faction component 5) first
  while baseline top 4 is seen; rarest kind wins with everything unseen (`5` over the four
  `tactical_activate` variants); every candidate seen moves nothing; rejected activation stays
  last and only the accepted non-ending index 1 comes first; novelty moving something skips the
  explore draw (same RNG call count and state as `explore=0`).
- `+tests/engine/test_signature.py` - 12 tests: tactical moves with different units share a
  signature; different action cards differ (same card with other params shares); coordinates,
  counts and payment splits ignored; component id fields separate signatures with their labels;
  every table field is a real string field on some action; pending-window context vs phase and two
  window types differ.

QA (run in this session):
- `uv run pytest -q tests/engine/test_greedy.py tests/engine/test_signature.py` - 43 passed in
  181.56s.
- `uv run ruff check src/engine/signature.py src/engine/algorithms/greedy.py
  tests/engine/test_greedy.py tests/engine/test_signature.py` - No issues found.
- `uv run mypy src/engine/signature.py src/engine/algorithms/greedy.py
  tests/engine/test_greedy.py tests/engine/test_signature.py` - No issues found.
- `uv run pytest -q tests/engine/test_layer_guard.py tests/test_tickets.py` - 10 passed in 1.37s.

Skipped checks: full engine suite / `-n` (shared CPU per brief); arena/fuzz/smoke feeding of
`seen` is out of scope (T-0733); frontend QA (backend-only change).

### Anti-vacuity

Temporarily changed the novelty guard line in `src/engine/algorithms/greedy.py` to
`if False and novelty > 0.0 and seen is not None and context.rng.random() < novelty:` (disabling
the novelty preference), ran
`uv run pytest -q tests/engine/test_greedy.py -k "novelty_one or rarest or rejected or skips"`:
- `test_novelty_one_moves_an_unseen_non_ending_candidate_first` failed at
  `tests/engine/test_greedy.py:515`: `assert chosen == 5` -> `assert 4 == 5`.
- `test_novelty_prefers_the_rarest_kind_among_unseen_candidates` failed at
  `tests/engine/test_greedy.py:533`: `assert novel.order[0] == 5` -> `assert 4 == 5`.
- `test_novelty_never_moves_a_rejected_candidate_to_the_front` failed at
  `tests/engine/test_greedy.py:573`: `assert result.order[0] == 1` -> `assert 0 == 1`.
- `test_novelty_moving_something_skips_the_explore_draw` failed at
  `tests/engine/test_greedy.py:598`: `assert (4, 5, 0, 1, 3, 2) == (5, 4, 0, 1, 3, 2)`.

Restored the exact original guard line (verified no `if False` / `ANTI-VACUITY` remains anywhere in
the changed files); the full QA run above then passed 43/43.

Open questions: none.
