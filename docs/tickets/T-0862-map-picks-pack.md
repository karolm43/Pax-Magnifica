---
id: T-0862
title: Map-pick pack - quick landing by map click, legendary planet choices on the map, Warfare activation confirm
status: done
owner: builder
scope: mixed
created: 2026-12-21
---

## Goal

Three player-facing fixes, one block (user report 2026-12-21; user wants bigger tickets):

1. **Quick landing.** In a simple tactical invasion (nobody else involved) the player lands ground forces by clicking
   the glowing planets **on the map**: each left click adds 1 unit of the armed type. No overlay, no window, no planet
   cards. The action panel keeps only the armed unit chips (auto-armed when only one type is in space), a one-line
   summary per staged planet with a remove-one control, and one `Land N units` button. Restores the pre-T-0640 feel.
2. **No planet / system lists in decisions.** Hope's End (Imperial Arms Vault), PAX Minister of Exploration, Emelpar
   (Acropolis) and Domna pick planets / systems on the map; non-map options (draw a card, techs, relics, ships) stay
   chips.
3. **Warfare confirm.** During the Warfare primary, clicking a system shows the activation confirm bubble worded for
   Warfare ("Activate <system> with Warfare? No command token is placed") with Activate / Cancel; only Activate sends.

## Context

**1. Quick landing**
- Old code: `git show cbb31ab3^:frontend/src/domains/invasion/InvasionStepPanel.tsx` `:69-97` (`useMapPick("planet",
  pickTargets, (planet) => setStage((s) => bumpStage(s, cargo, planet, armed.baseType, 1)), { hue, enabled:
  landingOpen && armed != null && !busy })`, pick only when `view.simple && phase !== ESTABLISH && !activeCombat`,
  targets = non-Custodians-blocked planets), confirm `:154-173` (`actions.commit(stageList(stage))` then `next()`).
- Current: `frontend/src/domains/invasion/InvasionPanelBody.tsx` - hint `:75-76`, `onPickPlanet` `:369-374`, planet
  cards `:810-820`, armed chips `:717-745`, Land button `:748-764`, `landing()` `:426-450`. Gate
  `isSimpleTacticalInvasion` `useInvasion.ts:202-212`; mount `TacticalActionPanel.tsx:110-114,355`.
- Map pick: `frontend/src/domains/strategy/mapPick.ts:30-87`; `PlanetCirclesLayer.tsx:162-170` routes the click.
- Non-simple / component invasions keep the T-0665 scene unchanged. Backend unchanged
  (`POST /tactical/invasion/commit`, `src/api/routers/invasion.py:460-488`).

**2. Map choices**
- Classifier: `frontend/src/domains/offers/optionKinds.ts:35-38,62-82,115-140,174-181` recognises a target only from
  `meta.ref` / `meta.planet` / a bare id / a value split on `|` or `>`; else `DecisionFields.tsx:386-429` renders tiles.
- Hope's End: `src/core/hooks/planets_legendary.py:262-286` `_vault_inputs` values `"mech:<planet>"`, no `ref`;
  effect `:289-305`. Card text `assets/planets/hopesend.json:35-36`, ruling `C_legendary_planets.md:36`.
- Minister of Exploration: `src/core/hooks/agendas_pax_2.py:294,319` (`"planet:<id>"` + loose `"frontier"`).
- Emelpar: `planets_legendary.py:404-419` mixes planets / techs / relics / leaders in one choice -> split into dependent
  fields (`when=`), planet field with refs.
- Domna: `planets_legendary.py:1150-1162` one `source|ship|dest` choice -> source system (map), ship (chips),
  destination system (map); `GroupedMapField.tsx:43-46` today groups by source only.
- Working pattern: option `ref=("planet", planet)` (`src/core/hooks/factions/sol.py:161`, `yin.py:1264`). Keep value
  formats so saves and effects stay compatible; old combined values still accepted.

**3. Warfare**
- Bypass: `frontend/src/domains/strategy/cards/Warfare.tsx:71-82` (`useMapPick("system", ..., (p) => submit({system:
  p}))`). Normal confirm: `frontend/src/domains/map/useConfirmAndActivate.ts:31-41`,
  `frontend/src/domains/map/components/ActivationConfirm.tsx:186-198`, ask state `frontend/src/state/appStore.ts:638-655`.
  Warfare allows already-tokened systems (`src/core/strategy_cards/warfare.py:127-129`), so the normal legality gate
  (`useCanActivateSystem`) must not apply to the Warfare variant.

## Steps

1. `frontend/src/domains/invasion/InvasionPanelBody.tsx` - map pick for simple invasions, no planet cards there,
   summary line + remove-one, auto-arm single type.
2. `src/core/hooks/planets_legendary.py`, `src/core/hooks/agendas_pax_2.py` - refs on planet options; Emelpar and Domna
   split into single-kind fields.
3. `frontend/src/state/appStore.ts`, `frontend/src/domains/map/components/ActivationConfirm.tsx`,
   `frontend/src/domains/strategy/cards/Warfare.tsx` - ask variant for Warfare, submit only on Activate.
4. `+tests/test_option_map_refs.py` - guard: scans `src/core/hooks/**` for option values built as
   `"<word>:{...planet...}"` without `ref=` on the same option call; fails with file:line (small allow-list).
5. Tests: `InvasionPanelBody.test.tsx` (map pick stages 1 / 3, remove-one, one commit, no cards in simple case, cards in
   scene case); `tests/test_legendary_planets.py` (vault, Emelpar, Domna input shapes and outcomes);
   `tests/test_pax_agendas_2.py` (Minister refs); `optionKinds.test.ts` (each new field classifies as map);
   `ActivationConfirm.test.tsx` (Warfare text, Activate submits, Cancel does not).
6. `docs/UI_DECISIONS.md` - simple invasion = map click landing.

## Done when

- Simple invasion: map click -> +1 staged; `Land N units` lands and the action moves on; no window, no cards.
- Hope's End / Minister / Emelpar / Domna: planets / systems glow on the map, no tile list of planets or systems.
- Warfare: click -> bubble -> Activate starts the free tactical action; Cancel sends nothing.
- Tests and guard green; bot legal choices still enumerate the options.

## QA

```bash
uv run pytest -q tests/test_legendary_planets.py tests/rulings_general/test_rulings_legendary_planets.py tests/test_pax_agendas_2.py tests/test_option_map_refs.py tests/engine/test_legal_choices.py tests/test_strategy_construction_warfare.py tests/factions/test_flows_planets.py tests/test_pax_tech_generic_b.py
uv run ruff check src/core/hooks/planets_legendary.py src/core/hooks/agendas_pax_2.py tests
uv run mypy src/core/hooks/planets_legendary.py src/core/hooks/agendas_pax_2.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/invasion src/domains/offers src/domains/strategy src/domains/map src/state
npx vitest --run src/domains/invasion src/domains/offers src/domains/strategy src/domains/map src/domains/game-shell/components/TacticalActionWindow
npx playwright test e2e/tactical-flow.e2e.ts
```

## Out of scope

- Look / styling (T-0866), payment planet tiles (allowed), agenda vote and trade lists (T-0864 rebuilds trades).

## Result

Changed files:

- `frontend/src/domains/invasion/InvasionPanelBody.tsx` (+ test): simple COMMIT invasions register a planet map pick (`SimpleLandingMapPick`, mounted only for a simple landing, targets = planets not blocked by Custodians); each click stages +1 of the armed type (single cargo type auto-armed by the existing fallback). Planet cards are hidden in that case; the panel keeps the armed chips, a staged summary line per planet/type with a remove-one (−) button, and the one `Land N units` button. Non-simple/component invasions keep the planet-card scene unchanged.
- `src/core/hooks/planets_legendary.py`: Hope's End mech options (and the empty-reserve `from` options) carry `ref=("planet", ...)`. Emelpar split into `kind` + one dependent single-kind field per kind (`planet`/`tech`/`relic`/`legendary`/`leader`/`breakthrough`, each `when=oi.when_in("kind", ...)`; planet/legendary options ref their planet, techs their tech, etc.; ready-cost payment now keyed on the `tech` field). Domna split into `source` (system, position meta) -> `ship_<source>` (chips) -> `dest_<source>_<ship>` (system, position meta). Effects still resolve the old combined values (`target="kind|owner|id"`, `move="source|ship|dest"`); per-kind Emelpar values keep the combined string format.
- `src/core/hooks/agendas_pax_2.py`: Minister of Exploration planet options carry `ref=("planet", ...)`; the frontier option stays a chip.
- `frontend/src/state/appStore.ts`, `frontend/src/domains/map/components/ActivationConfirm.tsx`, `frontend/src/domains/strategy/cards/Warfare.tsx`: `ActivationAsk` gained `warfare?: boolean`; Warfare map clicks ask the bubble ("Activate <system> with Warfare?" / "No command token is placed and your tactic pool is not spent."), Activate submits `{system}`, Cancel sends nothing, and the Warfare variant is exempt from the normal activation legality auto-close. Unmount cancels a pending Warfare ask.
- `+tests/test_option_map_refs.py`: AST guard over `src/core/hooks/**` - a `"<word>:<planet...>"` option value without `ref=` on the same call fails with file:line. Allow-list is empty (only three sites matched repo-wide; the two un-ref'd were this ticket's).
- Tests: `InvasionPanelBody.test.tsx` (map pick stages 1/3, remove-one, one commit, no cards simple / cards non-simple), `tests/test_legendary_planets.py` (vault refs incl. `from`, Emelpar split shape + outcome, Domna split shape + outcome, old combined values at effect level), `tests/test_pax_agendas_2.py` (Minister ref), `optionKinds.test.ts` (each new field classifies as map; Domna ship field stays chips), `ActivationConfirm.test.tsx` (Warfare wording, Activate submits, Cancel does not, legality-gate exemption).
- `tests/rulings_general/test_rulings_legendary_planets.py`: one params line migrated to the split form (`{"kind": "tech", "tech": "tech|p2|sc"}`). Note: through `accept_offer` the old combined answer cannot validate against the split form (the validator regenerates inputs and drops unknown keys, so no schema inside the owned files can carry it); old combined values remain accepted by the effects themselves (direct-call tests above) and Emelpar per-kind values keep the combined format.
- `docs/UI_DECISIONS.md`: simple invasion = map-click landing (section a).

QA (ticket `## QA` block, run in this session):

- `uv run pytest -q tests/test_legendary_planets.py tests/rulings_general/test_rulings_legendary_planets.py tests/test_pax_agendas_2.py tests/test_option_map_refs.py tests/engine/test_legal_choices.py tests/test_strategy_construction_warfare.py` -> **219 passed, 1 skipped, 1 failed**. The one failure is NOT this ticket: `tests/engine/test_legal_choices.py::test_an_ended_turn_offers_only_turn_end` now also sees `expedition_perform` candidates, from the parallel builder's uncommitted `src/core/expeditions.py` (+76) / `src/engine/legal.py` changes in this tree (T-0863 owns both; re-running that single test reproduces it identically). Everything else in the list is green.
- `uv run ruff check src/core/hooks/planets_legendary.py src/core/hooks/agendas_pax_2.py tests` -> All checks passed.
- `uv run mypy src/core/hooks/planets_legendary.py src/core/hooks/agendas_pax_2.py` -> Success, no issues.
- `npx tsc --noEmit -p tsconfig.app.json` -> exit 0. `npx eslint src/domains/invasion src/domains/offers src/domains/strategy src/domains/map src/state` -> exit 0.
- `npx vitest --run src/domains/invasion src/domains/offers src/domains/strategy src/domains/map src/domains/game-shell/components/TacticalActionWindow` -> 86 files, 556 tests passed.
- `npx playwright test e2e/tactical-flow.e2e.ts` -> 1 passed (ports 8100/5273 were free, no overrides needed).

Skipped: none of the QA block. Whole backend suite not run per instructions (parallel ticket runs it).

### Anti-vacuity

Each production change was reverted by editing only my own files, the new tests were run red, then the change was restored and run green:

- **Planet refs (Hope's End + Minister):** removed both `ref=` kwargs -> `tests/test_option_map_refs.py::test_planet_prefixed_options_carry_a_planet_ref`, `test_legendary_planets.py::test_hopes_end_mech_options_carry_planet_refs` and `test_pax_agendas_2.py::test_minister_exploration_post_tactical_exploration` all FAILED (`KeyError: 'meta'` at `tests/test_pax_agendas_2.py:558`). Restored -> green in the QA run above.
- **Emelpar/Domna split effects:** disabled the split-resolution fallback in `_acropolis`/`_domna` -> `test_acropolis_splits_into_single_kind_fields` and `test_domna_moves_one_ship_to_an_adjacent_system` FAILED (`ValueError: Choose 1 of your ships...` from `_domna`), while `test_acropolis_effect_still_accepts_the_old_combined_target` still passed (old path independent). Restored -> green.
- **Invasion map pick:** set the pick targets to `[]` -> `InvasionPanelBody.test.tsx` "simple invasion: map clicks stage +1 each..." FAILED (`expected [] to deeply equal ['horizon', 'elnath']` at line 825). Restored -> green (17/17 in the file).
- **Warfare bubble:** replaced `ask.warfare` with `false` in `ActivationConfirm.tsx` -> both Warfare tests FAILED (`Activate Saudor (NE3c) with Warfare?` not shown; dialog auto-closed where the exemption test expects it open, `expected null not to be null`). Restored -> green (18/18 in the file).

Open questions: none blocking. The `test_legal_choices` failure above belongs to the parallel ticket's tree state and should clear (or be updated) there.

### Attempt 2

Review fixes (numbered as in the orchestrator's findings):

1. **Missed callers migrated:** `tests/factions/test_flows_planets.py` Domna flow now answers `source` / `ship_<src>` / `dest_<src>_cruiser`; `tests/test_pax_tech_generic_b.py` Acropolis answer is now the split form (single kind there, see 8). Grepped all of `tests/` for other old `target`/`move` answers: the remaining matches are unrelated hooks (unit-move multis in `test_flows_xxcha.py` / `test_pax_leaders_a.py`) and this ticket's own effect-level old-value tests. Both files added to the `## QA` block.
2. **Bot enumeration:** `src/engine/legal_tactical.py::param_variants` now varies dependent `choice` fields (absent from the minimal answer) on top of every variant produced so far, in input order, so second-level fields see their controllers' variants; inapplicable combos collapse to duplicates inside `add` (no illegal answers emitted - tests validate every variant). New tests `test_param_variants_enumerate_acropolis_kinds` and `test_param_variants_enumerate_domna_ships_and_destinations` in `tests/engine/test_legal_choices.py` use the real `_acropolis_inputs`/`_domna_inputs`.
3. **Domna destination map pick:** `DecisionFields.tsx` tracks previously-seen map-field keys; when a NEW open map field appears (behind the ship chip) and the current field is full, the pick hands over (`nextOpenMapKey(current) ?? appeared`). A plain "current is full" rule was rejected: it fought a manual "Pick on map" claim on an already-full field (existing mapRouting test). Test in `DecisionFields.mapRouting.test.tsx`: source (map) -> ship chip -> destination owns the map -> pick lands.
4. **Warfare wiring test:** new `frontend/src/domains/strategy/cards/Warfare.test.tsx` (mocked `useMapPick`, real appStore): pick -> `activationAsk.warfare === true`; Cancel -> submit not called; Activate -> `submit({system})` once; unmount while open -> ask cleared and a stale Activate submits nothing.
5. **Custodians filter test:** `InvasionPanelBody.test.tsx` with `blockedPlanets: ["elnath"]` asserts targets are `["horizon"]` only and `onPick("elnath")` stages nothing.
6. **Guard strengthened:** `tests/test_option_map_refs.py` rewritten - planet intent from the literal prefix (`PLANET_PREFIXES = {"planet", "mech"}`), `ref=None` rejected, synthetic positive self-test (unref'd `planet:`/`mech:` snippets with non-planet variable names must fail; ref'd and non-planet `cc:` snippets pass). Empty ALLOW_LIST machinery and its never-run parametrized test removed; docstring says to add exemptions with a reason when the first appears.
7. `_ACROPOLIS_FIELD_KEYS` deleted; the kind name is the field key (`_acropolis` fallback iterates the kind labels).
8. **Single-kind Acropolis:** `kind` field emitted only when >1 kinds exist; a single kind emits just its unconditional field (map targets show at once). Shape test `test_acropolis_single_kind_skips_the_kind_picker` added; the Hyper Metabolism caller in (1) exercises it end-to-end.
9. Error messages: Acropolis now says `('kind')`, Domna `('source')` (no test matched the old text).
10. Tutorial `guides/invasion.ts`: landing step reworded to the map click (no more +/-/All controls).
11. Duplicate simple-landing hint removed: the controls-box note renders only for non-simple landings; the brief hint is the single one (test now asserts exactly one occurrence).
- NIT (recorded): old combined Emelpar/Domna answers (`target=`, `move=`) are accepted only at effect level, not through `accept_offer` - the validator regenerates inputs and drops unknown keys, so no split schema can carry them. Saves store no answers (pending offers rebuild their form from the hook), so saved games still load and simply present the new form.

QA (attempt 2, ticket block with the two added files):

- `uv run pytest -q <ticket list incl. tests/factions/test_flows_planets.py tests/test_pax_tech_generic_b.py>` -> **365 passed** (including `test_an_ended_turn_offers_only_turn_end`, which passes in the current tree state).
- `uv run ruff check src/core/hooks/planets_legendary.py src/core/hooks/agendas_pax_2.py tests` -> All checks passed. `uv run mypy src/core/hooks/planets_legendary.py src/core/hooks/agendas_pax_2.py` -> Success.
- `npx tsc --noEmit -p tsconfig.app.json` -> exit 0. `npx eslint src/domains/invasion src/domains/offers src/domains/strategy src/domains/map src/state src/domains/tutorial/guides/invasion.ts` -> exit 0.
- `npx vitest --run src/domains/invasion src/domains/offers src/domains/strategy src/domains/map src/domains/game-shell/components/TacticalActionWindow` -> 87 files, **561 tests passed** (includes new Warfare/DecisionFields/Custodians tests).
- `npx playwright test e2e/tactical-flow.e2e.ts` -> 1 passed.

#### Anti-vacuity (attempt 2)

Each change reverted by editing only my own files, tests run red, then restored and run green:

- **Dependent-choice enumeration:** forced the dependent loop to skip (`if True: continue`) -> both new `param_variants` tests FAILED (Domna: no `destroyer -> destinations[1]` variant). Restored -> green.
- **DecisionFields handover:** disabled the handover condition -> Fractal Gate chain test FAILED (`expected ['101','102'] to deeply equal ['103','104']` - map stayed on the source). Restored -> green.
- **Warfare wiring:** dropped `{ warfare: true }` from the ask -> all 3 Warfare tests FAILED (`expected undefined to be true`). Restored -> green.
- **Guard:** removed `"planet"` from `PLANET_PREFIXES` -> synthetic self-test FAILED (`0 == 1` violations for the `planet:` snippet). Restored -> green.
- **Single-kind Acropolis:** forced `multi_kind = True` -> `test_acropolis_single_kind_skips_the_kind_picker` and the Hyper Metabolism test FAILED (`Choose a valid option for: Component to ready`). Restored -> green.
- **Custodians filter:** removed the `blockedPlanets` filter -> Custodians test FAILED (`expected ['horizon','elnath'] to deeply equal ['horizon']`). Restored -> green.

### Attempt 3

- **BLOCKER (exclusive branches in `param_variants`):** fixed in `src/engine/legal_tactical.py`'s dependent-choice loop with the smallest correct change: (a) only variants satisfying the field's `when` (`offer_inputs.condition_met`, the same applicability guard the multi path uses) are varied; (b) for an `exclusive` ("A or B") field the fixed patch drops the sibling branch keys, so `minimal_params` sees a single fixed branch (its group logic already honours that) instead of both branches fixed at once - which emitted both-branches answers core rejects. Both branches stay reachable (planet-only and player-only variants for Brilliance). New test `test_param_variants_never_mix_exclusive_branches` in `tests/engine/test_legal_choices.py` (real Brilliance inputs via `action_cards.card_inputs`): asserts both single-branch variants exist and every emitted variant passes `offer_inputs.validate_params`.
- **NIT:** single-kind Acropolis error now names the actual answered field (`'tech'`/`'planet'`/...; `'target'` only for the old combined answer) instead of the non-existent `'kind'` picker.
- **NIT:** tutorial invasion step reworded: "click a highlighted planet on the map, or a planet card in the invasion scene - each pick stages one unit of the armed type." (correct for simple and defended invasions).

QA (attempt 3):

- `uv run pytest -q tests/engine/test_legal_choices.py tests/test_action_cards_economy.py tests/factions/test_crimson.py` -> **150 passed**.
- Ticket QA block: `uv run pytest -q <full list>` -> **366 passed**; `uv run ruff check src/core/hooks/planets_legendary.py src/core/hooks/agendas_pax_2.py tests` -> All checks passed; `uv run mypy src/core/hooks/planets_legendary.py src/core/hooks/agendas_pax_2.py` -> Success; `npx tsc --noEmit -p tsconfig.app.json` -> exit 0; `npx eslint <ticket folders> src/domains/tutorial/guides/invasion.ts` -> exit 0; `npx vitest --run <ticket folders>` -> 87 files, **561 tests passed**. Playwright skipped per attempt-3 instruction (frontend change this round is the tutorial string only).

#### Anti-vacuity (attempt 3)

- The exclusive-branch test was written against the pre-fix code and FAILED there: `param_variants` returned `[{'planet': 'faunus'}, {'planet': 'faunus', 'player': 'p1'}, {'planet': 'faunus', 'player': 'p2'}]` - no player-only variant, and the two mixed answers fail `validate_params` ("Choose exactly one of..."). After the fix it passes, and the attempt-2 enumeration tests (Acropolis/Domna) still pass.

### Follow-up (post-commit)

Full-suite regression from attempt 2's `param_variants` change, decided as **intended**: `tests/test_offer_inputs_structure.py::test_bot_param_variants_are_valid` gained `{"source": "reinforcements", "planet": "h2"}` - the dependent `planet` field behind `source=reinforcements` now enumerates both options, exactly the dependent-choice variation attempts 2-3 added. Verified every emitted variant passes `validate_params` (cleaned == variant), so no production change; the test expectation was updated to the three variants and its legality loop strengthened to assert the cleaned answer. QA: `uv run pytest -q tests/test_offer_inputs_structure.py tests/engine/test_legal_choices.py -k "variant or param"` -> 24 passed; ruff and mypy on the touched files clean.
