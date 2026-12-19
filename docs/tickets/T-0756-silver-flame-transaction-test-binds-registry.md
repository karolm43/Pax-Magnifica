---
id: T-0756
title: The Silver Flame transaction test is green on HEAD (registry bound)
status: done
owner: builder
scope: backend
created: 2026-12-19
---

## Goal

The test proving that The Silver Flame can be traded while other relics cannot passes again, and the same
trade through the API works in a real game.

## Context

- `tests/test_transaction.py:333-350` fails on HEAD (also alone):
  `src/core/relics.py:119 ValueError: The static data registry is not bound`.
  Chain: `transaction.resolve_transaction` (`src/core/transaction.py:621`, no registry parameter) ->
  `_apply_side` (`:389`) -> `relics.transfer` (`src/core/relics.py:524-542`) -> `take_refused` (`:152`) ->
  `_required_registry` (`:109-122`: argument, else `rules_hooks.bound_registry()`, never a guess).
- The game binds the registry in `create_app`; the pure test never binds one (`tests/conftest.py:42-54`
  restores the previous binding, `None` in a fresh worker). Other tests bind with
  `rules_hooks.bind_registry(...)` in `try/finally` (e.g. `tests/test_pax_action_cards.py:2339-2346`).
- Other callers of `resolve_transaction`: `src/core/cooperative.py:929,931`, `src/core/transaction_table.py:252`.

## Steps

1. `tests/test_transaction.py` - bind a `StaticDataRegistry()` for this test (same `try/finally` pattern as
   `test_pax_action_cards.py:2339-2346`, or a small local fixture).
2. `tests/test_transaction.py` - add an API case with the existing `client` fixture (`:186-194`): a
   transaction giving `thesilverflame` succeeds (200), `emelpar` is refused (422). If this API case fails
   too, stop and report in `## Result` (production bug, the director re-plans).

## Done when

- `uv run pytest -q tests/test_transaction.py` all green, alone and under `-n auto`.

## QA

```bash
uv run pytest -q tests/test_transaction.py tests/test_tickets.py
uv run pytest -q -n auto tests/test_transaction.py
uv run ruff check tests/test_transaction.py
uv run mypy tests/test_transaction.py
```

## Out of scope

- Changing `src/core/relics.py` or the `resolve_transaction` signature.

## Result

Changed files:
- `tests/test_transaction.py`: bound a `StaticDataRegistry()` with `bind_registry` + `try/finally`
  around the pure Silver Flame exchange test; gave the `client` fixture p1 the two relics; added
  `test_api_silver_flame_relic_may_be_put_on_table` (`thesilverflame` -> 200, `emelpar` -> 422).
- `docs/tickets/T-0756-silver-flame-transaction-test-binds-registry.md`: status -> review, Result.

QA:
- `uv run pytest -q tests/test_transaction.py tests/test_tickets.py` -> 26 passed in 5.52s
- `uv run pytest -q -n auto tests/test_transaction.py` -> 20 passed in 22.67s
- `uv run ruff check tests/test_transaction.py` -> No issues found
- `uv run mypy tests/test_transaction.py` -> No issues found

Skipped checks: none.

Open questions: none. The API case passed without production changes.

### Anti-vacuity

- Pure test: temporarily commented out `rules_hooks.bind_registry(StaticDataRegistry())`;
  `uv run pytest -q tests/test_transaction.py -k silver_flame_may_be_exchanged` failed at
  `tests/test_transaction.py:348` with `src\core\relics.py:119: ValueError: The static data registry
  is not bound: pass the game's registry.` Restored binding -> green (20 passed under `-n auto`,
  26 passed together with `tests/test_tickets.py`).
- API test: temporarily flipped the expected statuses (thesilverflame 200 -> 422);
  `uv run pytest -q tests/test_transaction.py -k api_silver_flame` failed at
  `tests/test_transaction.py:364` `AssertionError: assert 200 == 422`. Restored -> green.

### Attempt 2

Ponytail rework:
- `test_silver_flame_may_be_exchanged_without_black_market_dealings` now takes the session
  `registry: StaticDataRegistry` fixture instead of manual `bind_registry` try/finally; local
  imports removed.
- Reverted the shared `client` fixture change and deleted `test_api_silver_flame_relic_may_be_put_on_table`;
  folded the `emelpar` -> 422 check into `test_stol_relikt_przez_api_przechodzi` before the Silver
  Flame 200 put, with p1 holding both relics and the final assertion expecting `["emelpar"]` left.
- Removed the triple blank line.

QA:
- `uv run pytest -q tests/test_transaction.py tests/test_tickets.py` -> 25 passed in 4.83s
- `uv run pytest -q -n auto tests/test_transaction.py` -> 19 passed in 12.38s
- `uv run ruff check tests/test_transaction.py` -> No issues found
- `uv run mypy tests/test_transaction.py` -> No issues found

### Anti-vacuity (Attempt 2)

- Dropped the `registry` fixture parameter from the Silver Flame test:
  `uv run pytest -q tests/test_transaction.py -k silver_flame_may_be_exchanged` failed with
  `src\core\relics.py:119: ValueError: The static data registry is not bound: pass the game's registry.`
  Restored parameter -> green.
- Flipped `relics=["emelpar"]` expectation 422 -> 200:
  `uv run pytest -q tests/test_transaction.py -k stol_relikt_przez_api_przechodzi` failed at
  `tests/test_transaction.py:366` `AssertionError: assert 422 == 200`. Restored -> green.
