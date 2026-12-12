---
id: T-0405
title: The 15 frontend data mirrors hold only enabled-source entries, generated like the action cards
status: done
owner: builder
scope: mixed
created: 2026-12-12
---

## Goal

The frontend card data (technologies, leaders, planets, agendas, relics, ...) contains only cards from the
enabled sources and PAX, generated from `assets/`, so no disabled or homebrew card (or a "placeholder" text) can
show up in the UI.

## Context

- User decision 2026-12-12: trim all 15 non-action mirrors (S-54), T-0320 pattern. S-53 (8 placeholder
  planets of the disabled `lost_star_charts_of_ixth`) is dropped - they leave with the trim.
- Source: `docs/audit/full_app_review_2026-12-11/wave5_ui.md` section 6 (`:197-234`): e.g. `tech.ts` 438 of 540, `leaders.ts` 301 of 405, `planets.ts` 317 of
  476 disabled. Precedent: T-0320 `scripts/gen_frontend_action_cards.py`, `tests/test_frontend_action_cards_sync.py`
  (uses the engine's own `select_entries`; PAX `bsp_*` come through `/variant-data` - keep that split).
- Mirrors: `frontend/src/entities/data/{abilities,agendas,attachments,breakthroughs,explorations,leaders,planets,promissoryNotes,publicObjectives,relics,secretObjectives,strategyCards,tech,tokens,units}.ts`.
  Some fields may be frontend-only (art ids, colors) - read the current file shape first; fields absent from
  `assets/` are kept from the old file for kept ids.
- Guard `src/audit/card_sources.py` / `tests/test_card_source_guard.py`; `npm run build` (imports change).

## Steps

1. `+scripts/gen_frontend_mirrors.py` - one generator for the 15 mirrors (or extend the T-0320 script), enabled
   sources only.
2. Regenerate the 15 files; fix compile errors from removed ids (tests / dev pages that reference disabled cards
   switch to official ones).
3. `+tests/test_frontend_mirrors_sync.py` - each mirror equals the generator output; every entry's source is
   enabled.

## Done when

- 0 disabled-source entries in the 15 mirrors; sync test green; tsc, vitest, build green.

## QA

```bash
uv run pytest -q tests/test_frontend_mirrors_sync.py tests/test_frontend_action_cards_sync.py tests/test_card_source_guard.py
uv run ruff check scripts/gen_frontend_mirrors.py tests/test_frontend_mirrors_sync.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx vitest --run
npm run build
```

## Out of scope

- Asset files themselves (homebrew asset files stay, user decision 2026-12-11).

## Question (answered — see Attempt 2 in ## Result)

Work is done in the tree (generator + sync test + regenerated mirrors + one neighbour
fix, see Progress below) but I cannot finish within the stated scope. Three decisions
are needed:

1. **`LIGHTNING` planet type (blocks tsc).** Five real enabled-source Thunder's Edge
   planets carry `planetTypes: ["LIGHTNING"]` in `assets/planets/` (`cocytus`, `lethe`,
   `phlegethon`, `styx`, `thundersedge`), but the `PlanetType` union in
   `frontend/src/entities/data/types.ts` has no `"LIGHTNING"` member, so `tsc` fails
   with exactly those 5 errors in the regenerated `planets.ts`. The old mirror hid this
   by omitting the trait or writing `"NONE"`. Per the orchestrator's instruction I did
   not widen the union (types.ts is out of scope) and did not clamp the value in the
   generator. **May I add `"LIGHTNING"` to `PlanetType` in types.ts (one line; runtime
   already falls back gracefully for unknown types), or should the generator clamp
   unknown planet types to `"NONE"`/omit them?** My recommendation: widen the union —
   the trait is real game data (Terraform makes Fracture planets explorable).
2. **Generic-unit lookup picked a disabled entry (blocks vitest).**
   `getGenericUnitDataByAsyncId("ws")` (`entities/lookup/units.ts`) previously resolved
   to the disabled `absol_warsun` (first faction-less entry, capacity 6); after the trim
   it resolves to the enabled placeholder `nowarsun` ("Not a War Sun Yet", no
   `capacityValue`), so `liveMovement` cargo boarding loses its delay and battle-FX
   tests fail. The fix belongs in lookup code (e.g. prefer an entry with `capacityValue`
   / `requiredTechId`) or in `assets/excluded_components.json` (`nowarsun`) — both
   outside my scope. **Where should this be fixed, and may I touch
   `frontend/src/entities/lookup/units.ts` under this ticket?**
3. **Step-2 test fallout vs. stated scope.** Full `npx vitest --run`: **22 files / 32
   tests fail**, almost all fixtures referencing removed ids (e.g. planets `faunus`,
   `ako40m`; agenda `absol_emergency1`; relic shard copies `absol_shardofthethrone1..3`;
   promissory `absol_red_ps`; PAX deck `absol_codex`; battle-FX generic units). Step 2
   says to switch such tests to official ids / variant payloads, but my dispatch scope
   was only the generator, the Python sync test, the 15 mirrors and this ticket.
   **May I edit the affected frontend test files (and lookup code per Q2) under this
   ticket, or should the fallout be split into follow-up tickets?**

### Progress / QA so far (for the re-dispatch)

- `scripts/gen_frontend_mirrors.py`: one generator for the 15 mirrors; selection via the
  engine's `select_entries` (enabled sources, R37.3 fan rule, user exclusions, id
  conflicts) like T-0320; emitted fields = the frontend type's fields parsed from
  `types.ts`; frontend-only fields absent from an asset entry are preserved from the
  current mirror by id (e.g. breakthrough `displayName`, leader `tfName`/`tfTitle`,
  planet `flavourText`, strategy-card `imageURL`); entries in asset encounter order.
- `tests/test_frontend_mirrors_sync.py`: per mirror, file == generator output and every
  `source:` value is enabled.
- Neighbour fix already applied: `src/audit/card_sources.py` — removed 6 stale
  `ALLOWED` entries pointing at trimmed mirror lines (abilities `contagion`/`syndicate`,
  leaders `syndicate`, planets `silence`, promissoryNotes `syndicate`, tech `syndicate`);
  `test_card_source_guard.py::test_allowlist_is_not_stale` requires this.
- Counts (old mirror entries -> regenerated): abilities 282->73, agendas 382->63,
  attachments 110->22, breakthroughs 65->31, explorations 178->80, leaders 405->101,
  planets 476->160, promissoryNotes 168->39, publicObjectives 139->40, relics 105->24,
  secretObjectives 184->40, strategyCards 144->12, tech 540->99, tokens 72->29,
  units 617->120. Newly appearing enabled entries the old mirrors lacked:
  agenda `senate_sanctuary`, planet `loststation`, tokens `egress`/`fracture`.
  Excluded by `assets/excluded_components.json`: leaders `naaluagent`, `orlandohero`;
  tech `iihq`, `nekroc4y`, `nekroc4r`; promissory `rider`; units `naalu_mech`,
  `naalu_mech_omega`. Fan-file leak `absol_naaz_mech_space` (source `pok` in
  `absol.json`) is excluded by the R37.3 rule.
- QA run: `uv run pytest -q tests/test_frontend_mirrors_sync.py
  tests/test_card_source_guard.py tests/test_frontend_action_cards_sync.py` — **38
  passed**; `uv run ruff check` + `uv run mypy` on the new script/test and
  `src/audit/card_sources.py` — **clean**; `npm run build` — **green**;
  `npx tsc --noEmit -p tsconfig.app.json` — **fails** with the 5 `LIGHTNING` errors
  above; `npx vitest --run` — **22 files / 32 tests failed** (fallout above; a parallel
  session also has uncommitted WIP in this tree, so re-verify the exact count after
  their work lands).
- Anti-vacuity: planted a disabled entry (`alias: "planted_disabled", source: "absol"`)
  into the regenerated `tech.ts` by hand; `test_mirror_matches_generator[tech.ts]` and
  `test_mirror_has_only_enabled_sources[tech.ts]` both FAILED
  (`disabled sources in tech.ts: ['absol']`, test line 63/73 assertions). Restored by
  re-running the generator; all 30 sync tests green again.

## Result

Attempt 1 built the generator, the sync guard and the regenerated mirrors (details in
`## Question` above, which was resolved by the orchestrator's three answers).
Attempt 2 (below) applied those answers and finished the ticket.

### Attempt 1 (summary)

- `scripts/gen_frontend_mirrors.py` (new): one generator for the 15 mirrors. Selection
  via the engine's `select_entries` (enabled sources from
  `assets/enabled_sources.json`, R37.3 fan rule, user exclusions, id conflicts), T-0320
  pattern. Emitted fields are exactly the frontend type's fields parsed from `types.ts`;
  fields absent from an asset entry are preserved from the current mirror by id
  (breakthrough `displayName`, leader `tfName`/`tfTitle`, planet `flavourText`,
  strategy-card `imageURL`). Entries in asset encounter order.
- `tests/test_frontend_mirrors_sync.py` (new): per mirror, file == generator output and
  every `source:` value is enabled. 0 disabled-source entries in all 15 mirrors.
- Neighbour fix: `src/audit/card_sources.py` — removed 6 stale `ALLOWED` entries
  pointing at trimmed mirror lines (guard requires it).
- Counts (old -> new): abilities 282->73, agendas 382->63, attachments 110->22,
  breakthroughs 65->31, explorations 178->80, leaders 405->101, planets 476->160,
  promissoryNotes 168->39, publicObjectives 139->40, relics 105->24,
  secretObjectives 184->40, strategyCards 144->12, tech 540->99, tokens 72->29,
  units 617->120. Newly appearing enabled entries: agenda `senate_sanctuary`, planet
  `loststation`, tokens `egress`/`fracture`.

### Anti-vacuity (Attempt 1)

Planted a disabled entry (`alias: "planted_disabled", source: "absol"`) into the
regenerated `tech.ts`; `test_mirror_matches_generator[tech.ts]` and
`test_mirror_has_only_enabled_sources[tech.ts]` FAILED
(`disabled sources in tech.ts: ['absol']`). Restored by re-running the generator; green.

### Attempt 2

Orchestrator answers applied:

1. **LIGHTNING**: added `"LIGHTNING"` to the `PlanetType` union in
   `frontend/src/entities/data/types.ts` (one line; 5 real Thunder's Edge planets carry
   it in assets). No data clamped. `tsc` clean.
2. **Warsun/generic lookup**: fixed in `frontend/src/entities/lookup/units.ts`
   (`getGenericUnitDataByAsyncId` now prefers a tech-gated generic base — real unit —
   over the pre-tech `nowarsun` placeholder, falling back to a stats-bearing entry;
   no hardcoded unit id, and `nowarsun` no longer reaches players as "the" generic
   war sun). Two further production fixes of the same class, found while fixing the
   fallout:
   - `frontend/src/shared/ui/Unit/factionUnit.ts`: `factionUnitOf` keys version II by
     `upgradesFromUnitId` only when that id is the faction's own previous version;
     the Corsair (`mentak_cruiser3`, upgrades from generic `cruiser2`) is its own key.
     Without this the faithful mirror broke the Corsair look in real games.
   - `frontend/src/entities/lookup/promissoryNotes.ts`: `resolveVariantColorNote` now
     also consults `/variant-data` entries (Absol notes are PAX-split content, no
     longer in the official mirrors).
3. **Test fixtures**: replaced removed-id fixtures with enabled equivalents or with
   variant-data payload entries (the real PAX data path); no behaviour assertions
   weakened. Changed test files (22 previously failing files + 1 harness):
   - Variant-entry fixtures (Absol/PAX content via `setVariantData` entries):
     `src/entities/data/officialSources.test.ts`,
     `src/entities/lookup/promissoryNotes.test.ts`,
     `src/entities/lookup/relics.test.ts`,
     `src/domains/cards/model/cardPoolBrowser.test.ts`,
     `src/domains/game-shell/components/ActivityPanel/describeActivity.relics.test.tsx`,
     `src/domains/player/components/Relic/Relic.test.tsx`,
     `src/domains/player/components/PlayerCardShared/ObjectivesRack.test.tsx`,
     `src/domains/player/components/PlayerCardShared/PaxHoldings.look.test.tsx`,
     `src/domains/player/components/PlayerTab/TablePanels.paxTokens.test.tsx`,
     `src/domains/relics/RelicRevealScene.test.tsx`,
     `src/domains/battle/carrierFighterFx.test.tsx`,
     `src/domains/battle/cruiserTitanFx.test.tsx`,
     `src/domains/battle/heavyFx.test.tsx`,
     `src/domains/agenda/AgendaOverlay.test.tsx`,
     `src/domains/agenda/AgendaHistory.emergency.test.tsx`,
     `src/shared/ui/PlanetCard/PlanetCardCore.test.tsx`.
   - Enabled-id fixture swaps: `src/domains/agenda/AgendaOverlaySpecial.test.tsx`
     (revote law `absol_abolishment` -> official `abolishment`),
     `src/shared/ui/PlanetCard/planetCardModel.test.ts` (`ako40m` -> `avernus`),
     `src/domains/player/components/PlanetCard/stationConvert.test.ts`
     (`briareus` -> `loststation`),
     `src/domains/game-shell/components/ActivityPanel/CardRevealBanner.test.tsx` and
     `describeActivity.publicActions.test.tsx` (`abandonedkeel1` -> `aw1`
     "Abandoned Warehouses").
   - Harness: `src/domains/agenda/agendaOverlayHarness.tsx` (clears variant data in
     `resetAgendaWindow`).
   - Unchanged files from the original 22 fail list now pass via the production fixes:
     `src/entities/replay/liveMovement.test.ts` (generic warsun resolution).

QA (Attempt 2, all run in this session):

- `uv run pytest -q tests/test_frontend_mirrors_sync.py
  tests/test_card_source_guard.py tests/test_frontend_action_cards_sync.py` —
  **38 passed**.
- `uv run ruff check scripts/gen_frontend_mirrors.py
  tests/test_frontend_mirrors_sync.py src/audit/card_sources.py` — clean;
  `uv run mypy` on the same files — clean.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — **clean** (exit 0).
- `cd frontend && npx vitest --run` — **359 test files / 2464 tests passed**
  (the 22 previously failing files all green).
- `cd frontend && npm run build` — **green**.
- `npx eslint` on all changed frontend files (incl. the 15 mirrors) — clean
  (one unused-var cleanup in heavyFx from the fixture change).

### Anti-vacuity (Attempt 2 production fixes)

- `factionUnitOf`: temporarily reverted the faction-prefix condition in
  `factionUnit.ts`; `cruiserTitanFx.test.tsx -t "Corsair"` FAILED (1 failed). Restored;
  green.
- `getGenericUnitDataByAsyncId`: temporarily reverted to first-generic-match in
  `lookup/units.ts`; `liveMovement.test.ts -t "boards its cargo"` FAILED
  (`expected +0 to be 700`). Restored; green (full suite passes above).

Skipped checks: none of the ticket QA. Open questions: none.

### Attempt 3 - deferred full-suite regressions (card texts + external URLs)

Diagnosis: the Attempt-1 generator emitted asset strings verbatim and preserved
mirror values only for fields absent from the asset entry. Two conventions of the
previous mirrors were lost:

1. `scripts/sync_card_texts.py` renders markdown escapes (`\_` -> `_`) — and strips
   `[Note ...]` remarks — when it writes card texts, so mirror texts differed from raw
   assets (only visible diff: `leaders.ts: nekroagent.tfTitle`, asset
   `\_ERROR\_ERROR...` vs cleaned mirror `_ERROR_ERROR...`).
2. Asset `imageURL`s are external CDN/ti4ultimate URLs; the previous mirrors carried
   frontend-local forms (`/hover_images/...` for techs/relics/units,
   `/strat_cards/<imageFileName>.png` for strategy cards), which is also the form the
   locality guard allows. Emitting asset URLs verbatim produced 246 external-URL
   findings outside the allowlist.

Fix (generator only; mirrors regenerated, never hand-edited):

- `scripts/gen_frontend_mirrors.py`: asset-sourced string values (recursively) now go
  through the sync convention (`\_` -> `_`); asset `imageURL`s are written in local
  form (CDN hover images -> `/hover_images/...` without query; strategy cards ->
  `/strat_cards/<imageFileName>.png` when the asset carries an imageURL).
  Frontend-only values absent from the asset entry are still preserved from the
  current mirror by id, exactly as they stand.
- Regenerated mirrors changed: `frontend/src/entities/data/leaders.ts` (tfTitle
  cleaned), `relics.ts`, `strategyCards.ts`, `tech.ts`, `units.ts` (imageURLs
  localized). The other 10 mirrors regenerated byte-identical.
- `tests/test_card_text_sync.py`: `test_nekro_codex_names_render_without_markdown_escapes`
  updated — the `???` Nekro techs (`nekroc4r`/`nekroc4y`) are T-0260-excluded
  components and correctly absent from the trimmed mirror, so the escape assertion now
  covers the surviving Nekro placeholder (agent `tfTitle` cleaned in `leaders.ts`)
  plus the no-`\_` property on `tech.ts`. Intent preserved; no other assertion touched.

QA (Attempt 3, all run in this session):

- `uv run pytest -q tests/test_card_text_sync.py tests/test_card_texts_sync.py
  tests/test_locality_guard.py tests/test_frontend_mirrors_sync.py
  tests/test_frontend_action_cards_sync.py` — **43 passed**.
- `uv run ruff check` + `uv run mypy` on `scripts/gen_frontend_mirrors.py` and
  `tests/test_card_text_sync.py` — clean.
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — clean;
  `npx vitest --run` (full) — **360 files / 2486 tests passed**;
  `npx eslint` on the changed mirrors — clean.

Anti-vacuity (Attempt 3): with `_clean_asset_value` temporarily made identity +
regenerated, `test_frontend_card_texts_match_assets` and
`test_nekro_codex_names_render_without_markdown_escapes` FAILED; with
`_local_image_url` temporarily made identity + regenerated,
`test_frontend_has_no_external_urls_outside_allowlist` FAILED. Both restored and
regenerated; all green above.

Changed files (Attempt 3): `scripts/gen_frontend_mirrors.py`,
`tests/test_card_text_sync.py`,
`frontend/src/entities/data/{leaders,relics,strategyCards,tech,units}.ts` (regenerated),
this ticket.
