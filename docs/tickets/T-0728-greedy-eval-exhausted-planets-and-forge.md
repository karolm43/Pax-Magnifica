---
id: T-0728
title: Greedy evaluation - exhausted planets count less, forging a relic scores as a gain
status: open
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
