---
id: T-0207
title: Demilitarized Zone placement rules and Diversify Research spend form
status: done
owner: builder
scope: mixed
created: 2026-12-07
---

## Goal

Demilitarized Zone: ground forces may always move to the space area of that system and no unit can be produced or
placed on the DMZ planet; Diversify Research can be scored from the game window, not only through the API.

## Context

- Rulings: `docs/rules_pax/C_exploration_cards.md#Demilitarized Zone`, `docs/rules_pax/C_objectives.md#Diversify Research`.
- Gaps: `src/core/exploration.py:986-987`, `:1015-1018` (space refused, ground forces removed);
  `src/core/production.py:586-600` (DMZ planet still offered; the ban is enforced for commits only,
  `src/core/invasion.py:314-315`); `frontend/src/domains/game-shell/components/StatusPhasePanel/ObjectiveSpendForm.tsx:286-299`
  (no `planet_traits` branch; backend `src/core/objective_payment.py:245-263` works).
- Lane D, after T-0206 (shares `production.py`). The form is a plain logic branch reusing the existing planet picking
  on the map; a visual polish, if any, is a later designer ticket.

## Steps

1. DMZ: exploration allows the space area; production and any placement refuse the DMZ planet (one central check).
2. Diversify: `ObjectiveSpendForm` branch for `planet_traits` (planets picked on the map, as the other spend forms).
3. Tests: `tests/test_pax_relics_a.py` (DMZ explore case) or `tests/test_exploration.py`, `tests/test_production.py`;
   vitest next to `ObjectiveSpendForm`; update the gap entries.

## Done when

- Both gaps gone; tests green.

## QA

```bash
uv run pytest -q tests/test_exploration.py tests/test_production.py tests/test_pax_relics_a.py tests/test_pax_objectives_public.py tests/test_pax_gate_exploration_tech.py tests/test_pax_literal_guard.py tests/test_tickets.py
uv run ruff check src/core/exploration.py src/core/production.py
uv run mypy src/core/exploration.py src/core/production.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run src/domains/game-shell/components/StatusPhasePanel
```

## Out of scope

- Other spend forms.

## Result

### Changed files

- `src/core/exploration.py` — PAX DMZ: the space area is always offered (`attach_space`), even with no other
  controlled planet; ground forces move to space and only the remaining units are removed. The old
  "nowhere to go and are removed" option is gone when no destination planet exists.
- `src/core/production.py` — one central `_accepts_units` check filters both `allowed_ground_zones` branches
  (grant and producer), the PAX Integrated Economy destinations, and its adjacent-placement validation, so a
  Demilitarized Zone planet is never offered or accepted as a ground-force zone. The check cites the official
  text (`assets/data/explores/explores.json:71` — "Attach: Units cannot be committed to, produced on, or placed
  on this planet"; `docs/rules_tirules/C_exploration_cards.md#Demilitarized Zone`): this applies to official and
  PAX games alike, not PAX only. The refusal details (zone pick and adjacent placement) now name the DMZ.
- `src/core/variants.py` — `OFFICIAL` / `PAX` are `Final[Literal[...]]`, so `state.decks.content_set` accepts
  them without a test edit (`tests/test_activity.py:1482` now type-checks).
- `frontend/.../StatusPhasePanel/ObjectiveSpendForm.tsx` (+ module CSS) — new `planet_traits` branch: the four
  planets are picked on the map through `useMapTargets` (the same `appStore.mapPick` entry as every map
  window), selected planets and their traits/specialty are listed, Auto restores the engine suggestion, and the
  form posts `{ planets }`. No fragment fallback any more.
- `frontend/src/entities/data/types.ts` — `planet_traits` added to `ObjectiveSpend.kind`; `planets` may hold
  `ObjectiveTraitPlanet` for that kind.
- Tests: `tests/test_exploration.py` (space-area case), `tests/test_production.py` (DMZ zone + 422 detail naming
  the DMZ, PAX Integrated Economy destinations/adjacent placement refused and not offered; API imports now at
  module level), `frontend/.../ObjectiveSpendForm.test.tsx` (new), and the three PAX tests that resolved the
  removed no-destination `attach` option (`test_pax_gate_exploration_tech.py`, `test_pax_literal_guard.py`).
- Docs: both gap bullets removed from `docs/rules_pax/C_exploration_cards.md` and
  `docs/rules_pax/C_objectives.md`; both cards stay `coded` in `docs/PAX_COVERAGE.md`, so no regeneration was
  needed.

### QA

- `uv run pytest -q tests/test_exploration.py tests/test_production.py tests/test_pax_relics_a.py tests/test_pax_objectives_public.py tests/test_pax_gate_exploration_tech.py tests/test_pax_literal_guard.py tests/test_tickets.py` — 198 passed, 1 failed. The only failure is lane C's
  `tests/test_pax_literal_guard.py::test_every_occurrence_is_classified_with_its_count`, on their uncommitted
  `agendas_pax_2.py` edit (`minister_policy` expected x1 found x2; their in-flight `sardakk.py` edit also
  shifted `sardakkhero` x3→x2 earlier), not on a file of this ticket. The same command with that one test
  deselected: 198 passed.
- `uv run ruff check src/core/exploration.py src/core/production.py src/core/variants.py tests/test_exploration.py tests/test_production.py tests/test_pax_gate_exploration_tech.py tests/test_pax_literal_guard.py` — no issues.
- `uv run mypy src/core/exploration.py src/core/production.py src/core/variants.py tests/test_exploration.py tests/test_production.py tests/test_pax_gate_exploration_tech.py tests/test_pax_literal_guard.py` — no issues.
- `uv run mypy src tests` — 7 errors, all in lane C's edited test files (`test_flows_absol.py`,
  `test_legal_windows.py`, `test_flows_sol.py`); none in this ticket's files. Earlier in this session it was
  clean before those edits.
- `uv run pytest -q tests/test_activity.py` — 101 passed.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — no errors.
- `npx eslint ObjectiveSpendForm.tsx ObjectiveSpendForm.test.tsx types.ts` — no issues.
- `npx vitest --run src/domains/game-shell/components/StatusPhasePanel` — 5 passed.

Skipped: none.

### Anti-vacuity

- `tests/test_exploration.py::test_pax_dmz_space_area_is_always_offered` — reverting the `_apply_pax_dmz`
  guard to `if to_space or param is not None:` failed with
  `ValueError: You control no other planet, so the units cannot be placed.` at `src/core/exploration.py:989`;
  restored, the test passes.
- `tests/test_production.py::test_demilitarized_zone_planet_is_not_a_ground_zone` — dropping the
  `is_demilitarized` clause from `_accepts_units` failed at the `allowed_ground_zones(...) == []` assertion
  (`assert ['jord'] == []`), and a direct rerun of the same API call with the clause removed returned
  `groundZones: ['jord']`, `POST status: 200` (accepted) — so the 422 detail assertion is not vacuous. Restored,
  the test passes with `422` and `"Demilitarized Zone" in detail`.
- `tests/test_production.py::test_integrated_economy_never_offers_or_places_on_a_dmz_planet` — reverting the
  destinations filter to `not is_space_station(...)` failed with `assert ['andeara'] == []` at
  `tests/test_production.py:385`; reverting only the adjacent-placement validation to
  `is_space_station(...)` failed with `DID NOT RAISE ValueError` at `tests/test_production.py:387`; restored,
  the test passes.
- `ObjectiveSpendForm.test.tsx` — disabling the `planet_traits` branch (condition renamed) failed 3 tests:
  `expected <p class="_summary">…` not to be null, and the form rendered
  `Purge 4 relic fragments: 0/4.` / `Nothing to choose from.` instead of the planet picker; restored, 5 pass.
- `tests/test_activity.py:1482` — reverting `PAX`/`OFFICIAL` to `Final[str]` made
  `uv run mypy tests/test_activity.py` fail with
  `L1482: [assignment] Incompatible types in assignment (expression has type "str", variable has type "Literal['official', 'pax-1.0']")`;
  restored to `Final[Literal[...]]`, mypy is clean.

### UI for the designer

- Diversify Research payment form (StatusPhasePanel → public/secret objective row → "Pay & score"): it now
  renders a hint, selected planets, and a read-only trait chip list; planets are picked by clicking them on the
  map. This is a plain logic branch reusing existing styles; the visual polish (trait icons, ordering, hint
  placement) can be a later designer ticket.

### Follow-up (not implemented)

- The DMZ "cannot be placed" rule is still spread over `src/core/invasion.py`, the agenda hooks, the Titans and
  Sardakk faction hooks, and `src/core/production.py`. One predicate at the central placement point (with these
  call sites delegating to it) would be the clean fix; out of this ticket's scope.

### Open questions

- None. The ticket said "planets picked on the map, as the other spend forms"; the other spend forms in this
  form actually use `PaymentTiles`, but AGENTS.md's map-pick rule and the ticket wording agree, so the map is
  used here.
