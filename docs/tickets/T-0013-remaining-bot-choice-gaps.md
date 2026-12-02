---
id: T-0013
title: Close the last bot choice gaps found in the generator review
status: done
owner: builder
scope: backend
created: 2026-12-02
---

## Goal

A bot can research a technology by skipping prerequisites the way a person does (a planet's
technology specialty, relics, captured units and other sources core knows), can bombard a planet
where several players coexist, and can pay for a strategy card secondary with the alternative
tokens core allows.

## Context

- Found while reviewing T-0008; work only after T-0009 is in (same files).
- Research: `src/engine/legal_strategy.py::research_payloads` only takes rows with status
  `available`. Skips: `src/core/technology.py` (`tree_view`, `specialty_skip_options`,
  `captured_skip_options`, `_captured_skip_view`), payload keys `skips`, `compound_planet`,
  `discounts` parsed in `src/core/strategy_cards/technology.py::_research_with_cost`. The same
  research view is used in offers (`kind="research"`, `legal._minimal_params`).
- Coexistence: `legal_tactical._bombards` skips planets with more than one defender because
  `InvasionBombard` carries no target player. Core has it: `invasion.BombardAssignment`, the
  `/tactical/invasion/bombard` request, rules `docs/rules/R40.md` and the coexistence section.
- Secondary payment: `strategic_action.step_options` returns `token_alternatives`; see
  `resolve_secondary` for the payload field. `legal._secondary_payable` currently hides these.
- Production: `_MAX_PRODUCTION_VARIANTS` cuts the list BEFORE validation, so with several ground
  zones the mixed bundles at the end are never offered.

## Steps

1. `src/engine/legal_strategy.py` - research variants with the needed skips: for each technology
   researchable only with skips, the cheapest set (planet specialty of the lowest value first, then
   relic and other sources), at most two variants per technology. The planets exhausted for a skip
   must not be used in the payment as well. Use core enumerators only.
2. `src/engine/legal.py` - the same for research offers, after the existing minimal answer.
3. `src/engine/actions_tactical.py`, `src/api/bot_http.py`, `src/engine/legal_tactical.py` -
   optional target player per bombard assignment; generate one variant per defender.
4. `src/engine/legal.py`, `legal_strategy.py` - a secondary variant for each token alternative.
5. `src/engine/legal_tactical.py` - validate first, then limit; keep at least one mixed bundle per
   capacity ship when it is legal.
6. `tests/engine/test_legal_choices.py` - a case for each of the above: the choice is offered, every
   candidate is accepted by `apply_and_settle`, the default stays first; HTTP parity for the bombard
   target.

## Done when

- The four choices above appear in crafted states and core accepts them.
- `docs/rules/R65.md` 65.8 no longer says that specialty skips are missing.

## QA

```bash
uv run pytest -q -n 4 tests/engine/test_legal_choices.py tests/engine/test_legal_windows.py tests/engine/test_actions_parity.py tests/engine/test_parity_invasion.py tests/engine/test_passive_games.py
uv run ruff check src/engine src/api/bot_http.py tests/engine
uv run mypy src/engine src/api/bot_http.py tests/engine
```

## Out of scope

- New rules, transactions, choosing well between the variants.

## Result

Changed files:

- `src/engine/legal_strategy.py` — `research_payloads` now also offers the `skippable`
  technologies: two orderings per technology (specialty planets from the lowest value, then
  relics/AIDA/grants/infantry/captured; and the free sources first), the subset validated by
  `technology.plan_with_skips`; payment never reuses a planet reserved by the plan (also across a
  free+paid pair). Specialist Compounds pay only when the resources are short.
  `token_alternative_payloads` decorates every secondary variant with each `token_alternatives`
  way to pay the token.
- `src/engine/legal.py` — the secondary window keeps the pass first and, when the pool token
  cannot be paid, offers only the token-alternative follows; research offers get the same skip
  variants (`offer_param_variants(..., state=, registry=, pid=)`).
- `src/engine/actions_tactical.py` — `InvasionBombard.assignments` carries `(type, planet, count,
  target player)`.
- `src/api/bot_http.py` — the bombard request sends `target` per assignment.
- `src/engine/legal_tactical.py` — `_bombards` builds one candidate per defender on a coexistence
  planet (the split variant picks one defender per planet); `production_orders` validates every
  order before the cap and keeps one mixed bundle per capacity ship.
- `src/engine/legal_components.py` — T-0009 leftover: Heart of Ixth offers both deltas wherever
  core accepts them (a 1 only goes up, a 10 only goes down, `battle_rerolls.adjust_die_with_relic`).
- `docs/rules/R65.md` 65.8 — Technology/skips, secondary token alternatives, production and the
  coexistence bombard added to the variant taxonomy.
- `tests/engine/test_legal_choices.py` — new cases: primary/paid/offer research with skips,
  coexistence bombard (one variant per defender), mixed bundle per capacity ship, secondary token
  alternative (real Mahact agent); the existing bombard test adapted to the 4-tuple.
- `tests/engine/test_parity_invasion.py` — `invasion_bombard` HTTP parity for the target player.

QA:

- `uv run pytest -q -n 4 tests/engine/test_legal_choices.py tests/engine/test_legal_windows.py
  tests/engine/test_actions_parity.py tests/engine/test_parity_invasion.py
  tests/engine/test_passive_games.py` → `74 passed in 99.73s (0:01:39)`.
- `uv run ruff check src/engine src/api/bot_http.py tests/engine` → 3 issues, all in
  `tests/engine/test_legal_cache.py` (`F401`, `F821`, `B007`) — an untracked file another builder
  created during this block (15:32), outside this ticket. The same command with
  `--exclude tests/engine/test_legal_cache.py` → clean.
- `uv run mypy src/engine src/api/bot_http.py tests/engine` → 2 errors, both in
  `tests/engine/test_legal_cache.py` (`Sequence` undefined at L74, `_HookMemo` not iterable at
  L365). With `--exclude test_legal_cache` → clean.
- Extra (not in QA): `uv run pytest -q -n 4 tests/engine/test_parity_components.py
  tests/engine/test_component_reach.py tests/engine/test_fuzz_probes.py` → `46 passed in 26.60s`.

Skipped: the full suite and the fuzz games (`tests/engine/fuzz.py`) — slow, untouched by scope.

Open questions:

- "Planet value" for the cheapest-first skip ordering is the ready-planet resource value from the
  research view (the view has no influence figure) — ⚠️ ASSUMPTION, noted in R65.8.
- Paid prerequisite skips (Inheritance Systems, `paid:<card>|...`) are not generated: that is a
  separate resource payment, not a cheap skip. A technology reachable only that way stays
  unoffered, exactly as before this ticket.
