---
id: T-0629
title: Pre-existing red tests fixed - lobby join in test_presence, emelpar literal guard, plus whatever else the backend suite shows
status: open
owner: builder
scope: mixed
created: 2026-12-16
---

## Goal

The backend suite (without `tests/engine`) is fully green again, so every later ticket's QA means something.

## Context

Confirmed failures on `193be166` (director, 2026-12-16):

- `tests/test_presence.py:437` `test_a_lobby_member_without_a_seat_relays_nothing` - `POST /lobby/join` returns 409
  "The game has already started - joining the lobby is closed". The test builds a started game (`_seats`) and then
  joins the lobby; the 409 guard came with the lobby work (T-0595 / T-0599 area, `src/api/lobby_draft.py`,
  `src/api/routers/network.py`). Decide which side is stale: the product rule "no lobby join after start" is
  intended (keep it) - so the test must reach the "member without a seat" state another way (spectator/watch path or
  joining before the start). Do not weaken the 409.
- `tests/test_pax_literal_guard.py:3425` `test_every_occurrence_is_classified_with_its_count` - two unclassified
  reads of `"emelpar"` in `src/core/milty_slices.py` (`:48` `_EMELPAR_ID`, `:444` in `_legendary_bonus`). Milty slice
  valuation is a draft-quality heuristic, not a PAX behaviour check: classify both in `_ALLOWED` with the class the
  guard uses for non-behaviour reads (T-0107 explains the classes; read the guard's docstring). If the guard's classes
  do not fit, set `status: blocked` with `## Question`.
- Handoff also lists a "PAX badge uncharted_space" failure (exact test unknown). Run the suite below to find it and
  any other red test.

## Steps

1. Run `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` once; list every failure in `## Result`.
2. Fix the two confirmed failures as described (test side / `_ALLOWED` entry).
3. For each other failure: fix it if the cause is a stale test expectation or a missing classification; if it is a
   real product bug or needs a rule, do not fix - write it under `## Question` with `status: blocked` after the rest
   is done.

## Done when

- The suite above is green, or every remaining failure is listed with its cause under `## Question`.

## QA

```bash
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- `tests/engine/`, frontend, the lobby join rule itself.
