---
id: T-0101
title: Shared PAX card test kit — one template proves a card with PAX and without PAX
status: done
owner: builder
scope: backend
created: 2026-12-05
---

## Goal

Every one of the ~220 PAX cards coded later (stages P2-P7) is tested by filling one shared template instead of writing
setup from scratch: the same scenario runs once in an official game and once in a PAX game, and the template checks the
R67 §67.8 points that can be checked mechanically. A card ticket then only declares the card, the scenario and the
expected difference.

## Context

- Source: `docs/rules/R67.md` §67.8 points 2, 4, 5, 6, 7 (PAX version coded, official untouched; Activity entry; same
  system as the bot; a test with PAX and without PAX; every mechanism serving the official card serves the PAX card).
  Pure test infrastructure — no rulings report.
- Depends on T-0095 (gate helpers) and T-0098 (catalogue guard); start after both are `review`/`done`. Reuse the
  guard's enumeration of gated registries rather than duplicating it.
- Existing patterns to read first: `tests/test_pax_content_set.py`, `tests/test_pax_alliance.py`,
  `tests/test_pax_errata_inherit.py`, `tests/test_pax_coverage.py`, `tests/conftest.py` fixtures, how a live PAX registry
  is built (`StaticDataRegistry(content_set=variants.PAX)`, audit `docs/plans/pax-foundation-audit.md` §0 "Method"),
  how faction flow tests drive the API (`tests/factions/test_flows_*.py`, `@covers`).
- The registry binding is global (`rules_hooks.bind_registry`); the kit must bind and restore it per run so official and
  PAX runs never leak into each other or into other tests under `-n auto`.

## Steps

1. New `tests/pax_kit.py` (helper module, not a test file):
   - `paired_games(...)` / a pytest fixture giving an official and a PAX game (state + registry + API client where the
     existing fixtures allow) built from the same seed and setup.
   - `PaxCardCase` dataclass: `component_key`, `setup(state, registry)`, `act(client_or_state)`, `expect_official`,
     `expect_pax` callables; optional `mechanisms` list naming which §67.8 point-7 mechanisms the card touches
     (playability, windows/offers, web-data values, bot legal moves, objective progress/score/payment/offer/bot value,
     combat/production/move previews).
   - `run_pax_case(case)` runs both games and asserts: official result unchanged; PAX result as expected; the PAX
     component has a variant registration (`rules_hooks.variant_delta_registered` or the T-0100 objective registration);
     an Activity entry was produced in PAX when the action is visible; `pax_component_status` is `coded`.
   - Small helpers per mechanism that a case can opt into (e.g. "appears in playability", "bot legal moves include it",
     "web-data shows PAX number").
2. `tests/test_pax_kit.py`: the kit's own tests, using one already-coded PAX card (e.g. E-Res Siphons 3 TG vs 4 TG, or a
   T-0092 objective cost) as the worked example; plus a negative test that a case for an uncoded PAX card fails the
   "has a variant registration" check.
3. Document the kit in `docs/WARIANTY.md` (the R67.8 recipe section): a 10-line "how a PAX card ticket writes its test"
   with the worked example.

## Done when

- The worked example passes through `run_pax_case` in both modes; the negative case fails as designed.
- Kit runs clean under `-n auto` (no global binding leaks).
- `docs/WARIANTY.md` shows how to use it.

## QA

```bash
uv run pytest -q tests/test_pax_kit.py
uv run pytest -q -n auto --dist worksteal --ignore=tests/engine
uv run ruff check src tests
uv run mypy src tests
```

## Out of scope

- Coding any PAX card. Converting existing PAX tests to the kit (allowed only for the worked example).
- Frontend.

## Result

Status: review. Shared kit + its tests + the WARIANTY recipe + one production predicate
(`variants.pax_registered`) and its use by `pax_component_status` and the T-0098 guard.

### Changed files

- `src/core/variants.py` — new `pax_registered(registry, key)`: ONE predicate that asks every
  variant-aware registry (hooks/effects/inputs/abilities + `declare_*` via
  `rules_hooks.variant_registered`, leader `register_unlock(variant=)`, the six
  `faction_components` variant tables, cooperative pull hooks/components, promissory conditions/
  blockers, relic blockers/agent/on-lost/planets, agenda riders, exploration instants by card
  name, tech contexts, objective declarations). `pax_component_status` now returns `coded` iff
  `pax_registered` is true (the old hooks-only + `covered_components` split is gone);
  `_objective_declared` removed as redundant.
- `tests/test_pax_catalogue_guard.py` (minimal edit) — `_pax_registered` delegates to
  `variants.pax_registered`, so the guard and the status share one registration list.
- `tests/conftest.py` (new) — `pax_registry`: one PAX 1.0 registry per session/worker, so stage
  tickets need no module fixture.
- `tests/pax_kit.py` (rewritten):
  - `PaxGame` carries `state`, `registry`, the REAL map (`state_grid.grid_from_state`, re-synced
    after every act) and a controlled `now`; `client` is built from the prepared state with the
    same map and clock (`create_app(now=...)`, `ctx.set_map(...)`). After an API act the kit reads
    the app's `current_state()` and the stored `activity_feed()` entry back, so a POST is diffed
    and its server-derived Activity entry is used.
  - `PaxRun` fields `game`/`before`/`after`/`label`/`entry`/`facts`; `PaxCardCase` fields add
    `label` (real endpoint commit label for a state act), `outcome` (the value proving the two
    halves differ) and `same_in_both`.
  - `run_pax_case` asserts: both expectations; the OFFICIAL registry has no PAX registration;
    the PAX registration exists via `variants.pax_registered`; `pax_component_status == coded`;
    every declared mechanism is exercised (`playability`, `windows-offers`, `web-data`,
    `bot-legal-moves`, the five objective mechanisms, and the three previews through web-data);
    a visible act left an Activity entry (a state act without a real label is refused); and the
    official/PAX outcomes differ unless `same_in_both=True`.
  - `paired_games` restores the caller's registry binding even when it builds the registries
    itself (`official=None`), which construction would otherwise rebind.
  - Mechanism helpers use `game.grid` / `game.now`: `bot_legal_moves`, `web_data`,
    `objective_value` (plus `playability`, `faction_form`, `pending_offer_labels`).
- `tests/test_pax_kit.py` (rewritten, 19 tests): E-Res Siphons state-level via the real label
  `tactical:activate:102` (official 7 TG, PAX 6) and through a real `POST /tactical/activate`
  (kit reads the app state and the server's `tactical.activate` entry); Centralize Galactic
  Trade via `status:score:centralize_trade` (10 vs 14, objective mechanisms exercised); a
  map-dependent movement case (a `tactical_move` from 104 exists only with the state grid);
  binding restored on the `official=None` path; no PAX registration in an official registry;
  negative uncoded card (`raise_fleet`) → `UnregisteredPaxCardError`; missing Activity entry,
  missing real label, identical outcomes, unknown mechanism, malformed key, objective mechanism
  on a non-objective all fail as designed; leader `register_unlock(variant=)` and
  `faction_components.window_use(variant=)` probes count as coded; client content set and the
  default state are pinned.
- `docs/WARIANTY.md` — self-sufficient recipe: the `pax_registry` fixture, `PaxCardCase`/`PaxRun`
  fields, helper signatures, and one complete copy-pasteable E-Res test.

### QA (run in this session)

- `uv run pytest -q tests/test_pax_kit.py` → **19 passed**.
- `uv run pytest -q -n auto tests/test_pax_kit.py` → **19 passed** (in the PAX/guard selection,
  1286 passed there).
- `uv run pytest -q -n auto --dist worksteal --ignore=tests/engine` → **7849 passed, 1 failed,
  112 skipped**. The failure is `tests/test_settle_label_classification.py::test_every_literal_label_is_classified`:
  the parallel session's `reaction-settings:strategy-window:` label in
  `src/api/routers/reaction_settings.py:54` is unclassified. Outside this ticket; reported, not
  fixed.
- `uv run pytest -q tests/test_pax_catalogue_guard.py tests/test_pax_coverage.py tests/test_pax_gate_leaders.py tests/test_pax_gate_objectives.py tests/test_variants.py` → **1285 passed**
  (guard/status change green).
- `uv run python -m src.audit.pax_coverage --write` → report byte-identical (no side-registry
  PAX registration exists yet, so no status moves).
- `uv run ruff check src tests` → **No issues found**.
- `uv run mypy src tests` → **No issues found**.
- `uv run pytest -q tests/test_tickets.py` → **3 passed** (after this section).

Skipped: `tests/engine/` (excluded by the ticket QA; bot simulation untouched) and frontend QA
(backend-only ticket).

### Notes / open questions

- The T-0098 guard's own registration copy is now a delegate to `variants.pax_registered` (the
  reviewer asked for one list). Its leak probes still verify "no official logic under PAX";
  the "coded without a registration" half is now shared with the status rather than a second
  independent list.
- Preview mechanisms (`combat`/`production`/`move`) are exercised through `web_data`, which is
  where the viewer reads those numbers; a preview with a dedicated helper can replace that call
  in a later kit iteration.
- An API case gives the kit the server's commit label and stored Activity entry; a state-level
  case must name the same label (`PaxCardCase.label`) or the run fails.


