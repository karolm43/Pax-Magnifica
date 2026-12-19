---
id: T-0728
title: Greedy evaluation - exhausted planets count less, forging a relic scores as a gain
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

Greedy stops treating two things wrongly. Spending planets (votes, production, expedition costs) costs it
something until the planets ready again, and turning 3 relic fragments into a relic counts as a gain, so the bot
actually forges relics and then plays them.

## Context

- User decision 2026-12-19 (director session): exhausted planets count "partially" ("Tak, częściowo"). The bot
  is an app tester first and does not need to be balanced (same decision as T-0727). This overrides the queue
  freeze for this ticket.
- Findings: `docs/audit/2026-12-19/GREEDY_PAX.md` rows 2, 4, 9, 12:
  - `planets_value` (`src/engine/evaluate.py:57-75`) sums printed resources + influence of every controlled
    planet with no exhausted check (`:68-71`), so spending planets is free in the evaluation.
  - forge = 3 fragments -> 1 relic (`src/core/relic_forge.py:174-176`). With `relics` 5 and
    `relic_fragments` 3 (`assets/config/engine_config.json:43-44`) the forge scores 5 - 9 = -4, so greedy
    never prefers it.
- Exhausted planets: `PlayerState.exhausted_planets` (`src/core/game_state.py:865-869`). Relic pseudo-planets
  (`evaluate.py:72-74`) are out of scope here.
- Terms: `TERMS` dict `evaluate.py:157-170`, `weights_from` `:176-182` (a missing weight = 0). Weights only in
  `engine_config.json` `algorithm_params.greedy` (`:31-47`), documented in `docs/rules/R65.md` §65.8
  (`:89-92`).
- T-0727 also edits `engine_config.json` and `R65.md`: run after it, never in parallel.

## Steps

1. `src/engine/evaluate.py` - new term `exhausted_planets`: resources + influence (same `planet_stats` as
   `planets_value`) of the controlled planets that are in `exhausted_planets`. Register it in `TERMS`. Keep
   `planets` unchanged; the partial discount comes from a negative weight.
2. `assets/config/engine_config.json` `algorithm_params.greedy`: `"exhausted_planets": -1.0` (with `planets`
   2.0 an exhausted planet counts half) and `"relic_fragments": 1.5` (forge = 5 - 4.5 = +0.5). Note both in the
   `_comment`.
3. `docs/rules/R65.md` §65.8 - one bullet `⚠️ ASSUMPTION` (user decision 2026-12-19): the exhausted-planets term
   and the forge-positive fragment weight, with the numbers' reason (half value while exhausted; forge must
   score above 0).
4. Tests in `tests/test_engine_evaluate.py` (fast term tests, fixture pattern at `:17-50`); note
   `tests/engine/test_greedy.py:34` and `:421` iterate `TERM_NAMES`, so the new term must pass there too:
   - a player with one exhausted planet scores lower than the same player with it ready, by exactly
     `weights["exhausted_planets"] * (res + inf)`;
   - with the config weights, the state after a forge (3 fragments -> 1 relic) evaluates higher than before.
   Also check every test that pins `TERM_NAMES` or the term count (grep `TERM_NAMES`) still passes.

## Done when

- Exhausted planets lower the evaluation by the configured share (test).
- Forging a relic scores positive with the shipped weights (test).
- No number in code; R65 §65.8 documents both as assumptions.

## QA

```bash
uv run pytest -q tests/engine/test_greedy.py tests/test_engine_evaluate.py
uv run ruff check src/engine/evaluate.py tests/test_engine_evaluate.py
uv run mypy src/engine/evaluate.py tests/test_engine_evaluate.py
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Terms for laws, plots, breakthroughs and leaders. T-0727's explore mode covers reaching them; new terms
  only if T-0726 Step 2 shows explore is not enough.
- Relic pseudo-planets exhausted state, weights other than the two named above.

## Result

Changed files:
- `src/engine/evaluate.py` - new `exhausted_planets_value` term (resources + influence of controlled
  planets in `exhausted_planets`, same `planet_stats` as `planets_value`) registered in `TERMS` as
  `exhausted_planets`; `planets_value` unchanged.
- `assets/config/engine_config.json` - `algorithm_params.greedy` gains `"exhausted_planets": -1.0`,
  `"relic_fragments"` changed 3.0 -> 1.5, `_comment` documents both.
- `docs/rules/R65.md` §65.8 - one `⚠️ ASSUMPTION` bullet (user decision 2026-12-19) documenting the
  exhausted-planets term and the forge-positive fragment weight with the numbers' reason.
- `tests/test_engine_evaluate.py` - fast tests: exhausted planet lowers `value` by exactly
  `weights["exhausted_planets"] * (res + inf)` while `planets_value` stays equal; `relic_forge.forge`
  (3 fragments -> 1 relic) raises `value` by +0.5 with the shipped config weights.
- `tests/engine/test_greedy.py` - only added the `exhausted_planets` branch to `_improve` (the test
  parametrizes over `TERM_NAMES`, so a new term must extend it). No pinned expectation changed: the
  explore test still yields order `(4, 5, 0, 1, 3, 2)` and RNG calls 385; weights alone do not alter
  the fixture's scoring order or the RNG draws.

QA (run in this session):
- `uv run pytest -q tests/engine/test_greedy.py tests/test_engine_evaluate.py` - passed (test_greedy:
  25 passed in 139.58s; test_engine_evaluate: 5 passed in 1.34s; after the anti-vacuity restore,
  test_engine_evaluate re-run 5 passed and test_greedy's files were unchanged, already green).
- `uv run ruff check src/engine/evaluate.py tests/test_engine_evaluate.py` - clean (also checked
  `tests/engine/test_greedy.py`: no issues).
- `uv run mypy src/engine/evaluate.py tests/test_engine_evaluate.py` - clean.
- `uv run pytest -q tests/test_tickets.py` - 6 passed.

Skipped checks: full engine suite / `-n` (shared CPU with a fuzz run per the brief); frontend QA
(backend-only change).

Open questions: none.

### Anti-vacuity

- Exhausted-planets test: temporarily made `exhausted_planets_value` return `0.0` (before computing
  the exhausted sum). `uv run pytest -q tests/test_engine_evaluate.py -k exhausted` failed:
  `test_exhausted_planet_lowers_the_value_by_the_configured_share`,
  `tests/test_engine_evaluate.py:102: AssertionError: assert 0.0 == 6.0` (where `0.0 =
  exhausted_planets_value(...)`). Restored the term, re-ran: 5 passed.
- Forge test: temporarily reverted `relic_fragments` in `engine_config.json` to `3.0`.
  `uv run pytest -q tests/test_engine_evaluate.py -k forging` failed:
  `test_forging_a_relic_scores_positive_with_shipped_weights`,
  `tests/test_engine_evaluate.py:132: AssertionError: assert 37.0 > 41.0` (`after > before`, forge
  scored -4). Restored `1.5`, re-ran: 5 passed.

### Attempt 2 - user decision: relics 8.0, relic fragments 1.0

User decision 2026-12-19 (orchestrator session, "relikty są ważne i powinny być domyślnie dążone do
kucia, nie ma sensu trzymać fragmentów"): relics matter and the bot should forge them by default, so
`relics` is 8.0 and `relic_fragments` is 1.0; a forge scores 8 - 3 = +5 and greedy forges whenever it
can.

Changed files:
- `assets/config/engine_config.json` - `algorithm_params.greedy`: `relics` 5.0 -> 8.0,
  `relic_fragments` 1.5 -> 1.0; `_comment` updated to state the forge score 8 - 3 = +5 and the
  reasons (relics above a technology at 3.0; fragments stay positive so collecting them counts).
- `docs/rules/R65.md` §65.8 - the bullet now records the user decision, the numbers (relics 8.0 above
  a technology at 3.0, fragments 1.0, forge = +5) and that collecting fragments still counts.
- `tests/test_engine_evaluate.py` - forge test now asserts the delta equals
  `weights["relics"] - 3 * weights["relic_fragments"]` and that value is `>= 5.0` with the shipped
  config (not only `> 0`).
- `tests/engine/test_greedy.py` - unchanged. Pinned order `(4, 5, 0, 1, 3, 2)` and RNG call count 385
  still pass, so the new relic/fragment weights did not change the fixture's ordering or RNG draws.

QA (run in this session, after the config edit):
- `uv run pytest -q tests/engine/test_greedy.py tests/test_engine_evaluate.py` - passed
  (test_engine_evaluate: 5 passed in 1.34s; test_greedy: 25 passed in 138.39s).
- `uv run ruff check src/engine/evaluate.py tests/test_engine_evaluate.py tests/engine/test_greedy.py`
  - clean.
- `uv run mypy src/engine/evaluate.py tests/test_engine_evaluate.py` - clean.
- `uv run pytest -q tests/test_tickets.py` - 6 passed.

Skipped checks: full engine suite / `-n` (shared CPU per brief); frontend QA (backend-only change).

Open questions: none.
