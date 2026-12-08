---
id: T-0227
title: All-bot games do not stall on Sh'val, Impulse Core and Tactical Bombardment hit assignment
status: done
owner: builder
scope: backend
created: 2026-12-08
---

## Goal

A bot always has a legal answer for the PAX "assign exactly N hits" decisions, so an all-bot game never stops
there. Human players see no change.

## Context

- Night audit 2026-12-08 (reproduced):
  - Sh'val, Harbinger: number fields 0..max (`src/core/hooks/factions/sardakk.py:891-921`), effect requires exactly
    N hits (`:1027-1028`); the bot tries only all-minimum or one field at max (`src/engine/legal_tactical.py:390-402`).
  - PAX Impulse Core: same pattern (`src/core/hooks/factions/yin.py:704-774`).
  - Tactical Bombardment: one multi-select of `count` planets (`src/core/hooks/action_cards_economy.py:439-451`) with a
    per-owner cap (`:493-495`); the bot only tries "first N options".
- `src/engine/CLAUDE.md`: every decision type needs a legal bot answer. Prefer a generic fix in the bot's
  parameter variants (one valid distribution for "sum = N" number forms and capped multi-selects) over per-card code.

## Steps

1. `src/engine/legal_tactical.py` (param variants) — produce at least one answer that satisfies a sum constraint /
   per-group cap, using what the form exposes; if the form does not expose the constraint, add it to the form
   metadata in the three hooks (no rules change).
2. `tests/engine/test_legal_windows.py` — three no-stall tests (the night repro setups).

## Done when

- The three windows get an accepted bot answer; the legal-window tests pass.

## QA

```bash
uv run pytest -q tests/engine/test_legal_windows.py tests/factions/test_flows_sardakk.py tests/factions/test_flows_yin.py tests/test_pax_action_cards.py
uv run ruff check src/engine src/core/hooks/factions/sardakk.py src/core/hooks/factions/yin.py src/core/hooks/action_cards_economy.py
uv run mypy src/engine
```

## Out of scope

- Who assigns the hits (rules), `frontend/**`.

## Result

### Changed files

- `src/engine/legal_tactical.py` — `param_variants` now emits (a) ONE legal distribution for
  "assign exactly N hits" number forms (`_hit_allocation` + `_hit_bank_options`: per unit bank
  the `(sustain, destroy, destroy_damaged)` splits are enumerated with the `battle.plan_losses`
  coupling — a sustained unit cannot be destroyed as undamaged, `weight` = hits one sustain use
  cancels — and a DFS picks one split per bank whose weighted total is exactly the form's total;
  banks are served by `priority`, so Impulse Core serves non-fighters first), and (b) legal pick
  sets for `multi` forms that expose a per-group cap (`_capped_selections`).
- `src/core/offer_inputs.py` — `hit_number`, the shared schema for the `hits` metadata
  (`total`, `unit`, `part`, `count`, `damaged`, `weight`, `priority`). Additive: unknown keys are
  ignored by `validate_params` and by the UI.
- `src/core/hooks/factions/sardakk.py` — Sh'val `pax_hits_inputs` attaches the metadata with
  the exact effect total `min(hits, absorbable)` (same `battle.absorbable_hits` the effect uses),
  planet+type banks and `cancels` as the sustain weight.
- `src/core/hooks/factions/yin.py` — Impulse Core `_ic_hits_inputs` attaches the metadata
  (one bank per base type, non-fighter banks `priority=1`).
- `src/core/hooks/action_cards_economy.py` — Tactical Bombardment `tactical_assign_inputs`
  publishes `capGroups` (planet -> owner) and `capLimits` (owner -> hits rolled).
- `tests/engine/test_legal_windows.py` — `_first_accepted_offer` helper and three no-stall
  tests: Sh'val 3 hits over 2+1 infantry, Impulse Core 2 hits over cruiser+destroyer, Tactical
  Bombardment 2 hits where the first two planets belong to one owner with a cap of 1.

No rules change: the effects, validators and limits are unchanged; the forms only describe the
constraint they already enforce.

### QA

- `uv run pytest -q tests/engine/test_legal_windows.py tests/factions/test_flows_sardakk.py tests/factions/test_flows_yin.py tests/test_pax_action_cards.py` → `109 passed in 21.68s`
- `uv run mypy tests/engine/test_legal_windows.py src/engine` → `No issues found`
- `uv run mypy src tests` (full repo QA, strict) → `No issues found`
- `uv run ruff check src/engine src/core/hooks/factions/sardakk.py src/core/hooks/factions/yin.py src/core/hooks/action_cards_economy.py src/core/offer_inputs.py tests/engine/test_legal_windows.py` → `No issues found`
- Extra: `uv run mypy src/core/hooks/factions/sardakk.py src/core/hooks/factions/yin.py src/core/hooks/action_cards_economy.py src/core/offer_inputs.py` → `No issues found`
- Extra: `uv run pytest -q tests/test_offer_inputs_structure.py tests/test_offers.py` → `42 passed`

The first draft typed `_first_accepted_offer` with the `Action` union and read `.params` off every
candidate (`mypy` union-attr). It now filters with `isinstance(action, act.OfferAccept)` and returns
`tuple[act.OfferAccept, GameState]`, so `.params` is narrowed by the type checker — no ignore.

### Anti-vacuity

Temporary guard `_ANTI_VACUITY = True` skipped both new branches in `param_variants` (reverted
before the green run; a later rename of `cap_groups` -> `capGroups` did not touch this logic):

- `uv run pytest -q tests/engine/test_legal_windows.py -k "shval or impulse_core or tactical_bombardment"` → `0 passed, 3 failed in 1.43s`
  - `test_shval_hits_are_spread_over_the_defenders_planets` — `tests/engine/test_legal_windows.py:777` in `_first_accepted_offer`: `AssertionError: none of the bot's answers was accepted: [{'destroy:newalbion:infantry': 0, ...`
  - `test_impulse_core_hits_reach_every_non_fighter_ship` — `:777`: `none of the bot's answers was accepted: [{'destroy:cruiser': 0, ...`
  - `test_tactical_bombardment_respects_the_per_owner_cap` — `:777`: `none of the bot's answers was accepted: [{'planets': ['rigeliii', 'rigelii']}]`
- Restored: the same `-k` selection → `3 passed in 1.22s`; the full QA block above → `109 passed`.

### Skipped checks

- Frontend QA (`tsc`, eslint, vitest): no frontend file changed.
- `tests/factions/test_flows_absol.py` (the API flow for Tactical Bombardment): not in the
  ticket QA; the form change is additive and `tests/test_pax_action_cards.py` passed.

### Open questions

- None.

