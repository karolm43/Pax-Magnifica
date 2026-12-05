---
id: T-0104
title: Transit Diodes and Field Marshal Mercer use the paired-picks field
status: done
owner: builder
scope: mixed
created: 2026-12-05
---

## Goal

Every "take X, put it in Y" decision works the same way: Transit Diodes (move up to 4 ground forces)
and Field Marshal Mercer (Nomad) use the same one-at-a-time paired picker as Al'raith Ix Ianovar
(T-0103) — take a unit, click where it goes, next. No window guesses which field a map click belongs
to, and no window is chosen by sniffing field names.

## Context

- Depends on T-0103 (`pairs` kind + `PairsField`) being `done`.
- Inventory (explore report 2026-12-05):
  - Transit Diodes — `src/core/hooks/technologies_actions.py:441-511` (`unit1..4` ↔ `to1..4`, `_TD_SLOTS`
    :57); frontend special case `frontend/src/domains/offers/TransitDiodesPicker.tsx`, selected by key
    sniffing in `frontend/src/domains/offers/OffersModal.tsx:92-94,196`.
  - Field Marshal Mercer — `src/core/hooks/factions/nomad.py:332-379` (`forces` multi ↔ `planet_N`
    per pick, `when_count_gte`).
- Input-shape change only: legality, counts and effects stay exactly as today. A source option may be
  a STACK with `count > 1` (Transit Diodes): `PairsField` must allow the same source id up to its
  `meta.count` times — extend `pairs` with a per-source capacity (`meta.count`, default 1) if T-0103
  did not already.
- Tests: the existing Transit Diodes and Mercer tests (grep `transit_diodes`, `mercer` in `tests/`),
  flows `tests/factions/test_flows_nomad.py`, Transit Diodes flow wherever `@covers` names it.

## Steps

1. `src/core/hooks/technologies_actions.py` — Transit Diodes inputs → one `pairs` field
   (`source_label="Ground force"`, `target_label="Your planet"`, max 4, sources = stacks with count);
   effect reads pairs; same validation.
2. `src/core/hooks/factions/nomad.py` — Mercer → one `pairs` field; effect reads pairs.
3. `src/core/offer_inputs.py` / `frontend/src/domains/offers/PairsField.tsx` — source capacity via
   `meta.count` if missing; vitest case for a stack source used twice.
4. `frontend/src/domains/offers/OffersModal.tsx` — remove the `unit1`/`to1` sniffing branch;
   delete `TransitDiodesPicker.tsx` and its CSS/test if nothing else imports them.
5. Update the backend tests and flow scenarios for both components to the new field.

## Done when

- Transit Diodes and Mercer are played with the same paired picker as Al'raith Ix Ianovar.
- No key-sniffing branch remains in `OffersModal.tsx`.
- All touched backend tests, flows and `src/domains/offers` vitest pass.

## QA

```bash
uv run pytest -q tests/factions/test_flows_nomad.py tests/test_flow_coverage.py tests/test_tickets.py
uv run pytest -q -k "transit_diodes or mercer"
uv run ruff check src/core/hooks/technologies_actions.py src/core/hooks/factions/nomad.py src/core/offer_inputs.py
uv run mypy src/core/hooks/technologies_actions.py src/core/hooks/factions/nomad.py src/core/offer_inputs.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/offers
npx vitest --run src/domains/offers
npm run build
```

## Out of scope

- Refit Troops (pairs by count, different shape — stays as is).
- Any rule or legality change; visual polish (designer ticket).

## Result

Status: implementation done, QA green.

Changed files:

- `src/core/offer_inputs.py` — `pairs` source capacity: `source_capacity(option)` reads
  `meta.count` (default 1). Validation allows a source up to its capacity when
  `distinctSources` (message "Use each source up to its count"), `_enough_options` counts
  capacity, `_pairs_up_to` uses it, and `_pair_answers` now counts real answers with capacities
  (so "move 1 of 2 forces" still asks the player). Cabal behaviour unchanged (its tokens have no
  `count` = capacity 1); only its error wording changed.
- `src/core/hooks/technologies_actions.py` — Transit Diodes is ONE `pairs` field `moves`
  (`source_label="Ground force"`, `target_label="Your planet"`, min 1, max `min(4, stack size)`,
  `distinctTargets=False`); sources are stacks with `meta.count` (chips, no map id: several
  stacks share one system), targets are planets with `meta.planet` (map). Effect reads
  `"<system|zone|type>><system|planet>"` and keeps both checks (≤4, no more units than live).
  The dead `NONE` slot option was removed.
- `src/core/hooks/factions/nomad.py` — Mercer inputs are ONE `pairs` field `places`
  (`source_label="Ground force"`, `target_label="Your planet"`, min 0, max 2,
  `distinctTargets=False`); one source per individual force (unique id already), planet options
  now carry `meta.planet` (map-pickable). Effect reads pairs; same checks as before.
- `src/engine/legal_tactical.py` — `_pair_variants` / `_pair_sets_of_size` respect source
  capacity (a stack can be used `meta.count` times) and `distinctTargets=False`; the bot can now
  move both ground forces from one Transit Diodes stack.
- `frontend/src/domains/offers/PairsField.tsx` — capacity (`meta.count`) instead of a used-once
  set; `distinctTargets=False` keeps a used planet pickable; mixed map targets via
  `useMapTargets` (planet or system per option) instead of a single `useMapPick`; chips only for
  options without a map id (unit stacks); rows keyed by index (duplicate pairs are possible);
  "Place it on your planet" step wording.
- `frontend/src/domains/offers/OffersModal.tsx` — removed the `unit1`/`to1` sniffing, the
  `graphical`/`graphicalReady` state and its render branch; every offer now goes through
  `DecisionFields`.
- `frontend/src/domains/offers/TransitDiodesPicker.tsx` + `.module.css` — deleted (nothing else
  imported them).
- `frontend/src/domains/offers/PairsField.test.tsx` — stack-source case: the same source can be
  picked twice, both pairs land on one planet (`distinctTargets: false`), the chip disappears
  after its count is used; map clicks take a kind (system/planet).
- `tests/test_offer_inputs_structure.py` — `pairs` capacity cases (two uses legal, three rejected,
  `has_legal_answer` by capacity, one-answer auto-apply); distinctness message updated.
- `tests/test_technologies_actions.py`, `tests/rulings_general/test_rulings_technology.py`,
  `tests/factions/test_titans.py`, `tests/factions/test_nomad.py`,
  `tests/factions/test_flows_nomad.py` — moved to `moves` / `places` pairs; new Mercer test for
  one pairs field, same planet twice, unknown target rejected. The TD test module also binds the
  shared registry per test (autouse fixture) — see "Isolation fix" below.
- `tests/engine/test_legal_choices.py` — capacity enumeration test (stack used twice).
- `tests/factions/test_cabal.py` — one error-message regex updated to the new wording (Cabal
  input shape and behaviour unchanged).

QA (run in this session):

```text
uv run pytest -q tests/test_offer_inputs_structure.py tests/test_technologies_actions.py tests/factions/test_nomad.py tests/rulings_general/test_rulings_technology.py
144 passed in 5.72s
uv run pytest -q tests/factions/test_flows_nomad.py tests/factions/test_flow_coverage.py tests/test_tickets.py tests/factions/test_titans.py tests/factions/test_flows_cabal.py tests/factions/test_cabal.py tests/engine/test_legal_choices.py
175 passed in 143.80s
uv run pytest -q -k "transit_diodes or mercer"
12 passed in 8.90s
uv run pytest -q tests/test_offers.py tests/test_activity.py
82 passed in 1.87s
uv run pytest -q tests/factions/test_flows_nomad.py tests/factions/test_flow_coverage.py tests/test_tickets.py
12 passed in 4.07s
uv run ruff check <all changed .py>
No issues found
uv run mypy <all changed src/tests .py>
No issues found
cd frontend && npx tsc --noEmit -p tsconfig.app.json
No errors found
cd frontend && npx eslint src/domains/offers
No issues found
cd frontend && npx vitest --run src/domains/offers
69 passed
cd frontend && npm run build
built in 1m 58s (only pre-existing unresolved static/font and chunk-size warnings)
```

Path corrections (files named differently in the ticket):

- flow coverage guard is `tests/factions/test_flow_coverage.py` (no `tests/test_flow_coverage.py`).
- the Transit Diodes flow lives in `tests/test_technologies_actions.py` /
  `tests/rulings_general/test_rulings_technology.py`; there is no `tests/factions/test_flows_*`
  scenario for `technologies:td`.

Design notes:

- Transit Diodes sources are unit STACKS, not map objects: several stacks can share one system,
  so they stay chips (with the remaining count) while destination planets are picked only on the
  map. This keeps the "planets/systems only on the map" rule and makes the exact stack choosable.
- Mercer sources keep their `position`/`planet` meta, so they glow on their planet/system;
  `PairsField` now supports both map layers in one step.

Skipped checks: none.

Open questions: `docs/AUDIT_OFFER_INPUTS.md` still names the deleted `TransitDiodesPicker.tsx`
(rows for Transit Diodes and Mercer) - the file is a generated/audited report outside this
ticket's scope; regenerate it or file a doc ticket.

Isolation fix (verification follow-up):

- Cause: PRE-EXISTING, not introduced by T-0104. `tests/test_technologies_actions.py`
  shadowed the bound session `registry` fixture with a module-scoped one that returned
  `StaticDataRegistry()` without `rules_hooks.bind_registry(...)`. Tests run alone (or alone in
  an xdist worker) therefore had `rules_hooks.bound_registry() is None`: Transit Diodes
  `_td_ready` returned False (no offer) and `component_action.play_component_action` skipped the
  effect (`if component_id and registry is not None`), so "not ready" never raised. HEAD has the
  same fixture, the same `_td_ready` registry check and the same `component_action` guard, so
  the exact HEAD code fails the same isolated selections. The ticket's `-k "transit_diodes or
  mercer"` only passed because other selected tests bound the registry first.
- Fix (test setup only, no game logic): removed the module-scoped `registry` fixture and added
  an autouse `_bind_registry(registry)` fixture that binds the shared session registry before
  each test and restores the previous binding afterwards. Every test in the file now runs with
  the same binding it gets in a full-suite run.

QA after the fix (run in this session):

```text
uv run pytest -q tests/test_technologies_actions.py -n auto
32 passed in 6.54s
uv run pytest -q tests/test_technologies_actions.py -n auto --dist worksteal
32 passed in 13.92s
uv run pytest -q tests/test_technologies_actions.py
32 passed in 4.83s
uv run pytest -q tests/test_technologies_actions.py::test_transit_diodes_waliduje_wybor
1 passed in 0.59s
uv run pytest -q tests/test_technologies_actions.py::test_transit_diodes_waliduje_wybor tests/test_technologies_actions.py::test_sling_relay_wyczerpana_karta_nie_dziala
2 passed in 0.59s
uv run ruff check tests/test_technologies_actions.py
No issues found
uv run mypy tests/test_technologies_actions.py
No issues found
```

Reviewer follow-up:

- (1) `PairsField.tsx`: a map click now gathers every FREE option at that spot. Exactly one ->
  picked as before; several (Mercer: infantry + mech on one planet) -> a chooser section lists
  just those sources as unit tiles (`Tile` + `UnitSprite`, same meta as `GroupedMapField`) and
  the pair is made only after the player clicks one; Esc or × closes the chooser without picking.
  The engine never takes the first source. Transit Diodes sources are chip-only (a stack has no
  map object of its own and several stacks share a system), so its infantry/mech stacks were
  already chosen directly from the chips; the chooser fixes the Mercer map-spot ambiguity.
  Vitest: two sources on one planet -> chooser appears -> choosing the mech yields
  `101|a|mech|0>b`.
- (2) `docs/rules/R57.md:15` and `docs/rules/R62.md:312` now describe the single `pairs` field
  (one pair at a time; legality unchanged) instead of the removed slot / `planet_N` fields.
- (3) `technologies_actions.py`: removed `asyncId` and `placeName` from the Transit Diodes stack
  meta (the deleted picker was the only reader) and the now-unused `ASYNC_ID_BY_BASE_TYPE`
  import; `tests/test_technologies_actions.py` no longer asserts `asyncId`.
- (4) `offer_inputs._pair_answers` now counts unordered pair MULTISETS (a permutation of the
  same pairs is one decision), matching `_pairs_up_to`; the ordered-sequence counter is gone.
  Test `test_pairs_answers_are_unordered_pair_sets`: one stack of 2 + two targets + min=max=2
  with distinct targets = exactly one answer (auto-applied); with `distinct_targets=False` the
  lawful destination multisets are {B,B}, {B,C}, {C,C}, so the player is still asked (that is
  the only semantics consistent with two forces landing on one planet).
- (5) `PairsField.valueOf`: rows show a planet's display name (`getPlanetData`, e.g. "Jord")
  instead of its id; a system still shows its position, a unit stack its label.

QA (run in this session):

```text
uv run pytest -q tests/test_offer_inputs_structure.py tests/test_technologies_actions.py tests/factions/test_nomad.py tests/factions/test_flows_nomad.py tests/factions/test_cabal.py tests/engine/test_legal_choices.py tests/test_tickets.py -n auto
210 passed in 74.29s
uv run ruff check src/core/offer_inputs.py src/core/hooks/technologies_actions.py tests/test_offer_inputs_structure.py tests/test_technologies_actions.py
No issues found
uv run mypy src/core/offer_inputs.py src/core/hooks/technologies_actions.py tests/test_offer_inputs_structure.py tests/test_technologies_actions.py
No issues found
cd frontend && npx tsc --noEmit -p tsconfig.app.json
No errors found
cd frontend && npx eslint src/domains/offers
No issues found
cd frontend && npx vitest --run src/domains/offers
70 passed
```
