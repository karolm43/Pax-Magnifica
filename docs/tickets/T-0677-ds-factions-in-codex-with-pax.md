---
id: T-0677
title: With PAX on, the Faction Codex shows the 34 Discordant Stars factions with all their components (read-only)
status: done
owner: builder
scope: frontend
created: 2026-12-17
---

## Goal

With PAX on (the main-menu PAX switch, or a running PAX game), the Faction Codex gallery has a "Discordant Stars"
group with all 34 DS factions. Opening one shows the same faction page as an official faction: portrait, quote,
lore, leaders strip, abilities, breakthrough, faction techs, units (flagship, mech, faction units), promissory
notes, faction components (DS tokens/attachments), starting tech, home planets, starting fleet and commodities,
with the Blue Reverie text where DS was reworked. DS factions are display only: no "Try it", no seat choice, and
nothing outside the Codex (lobby, game, engine) sees them. With PAX off the Codex is unchanged.

## Context

- User decisions 2026-12-17: DS in the Codex only with PAX; all components shown; no designer needed - the existing
  faction page layout is reused as is. Freeze exception (user priority).
- Data: `frontend/src/entities/data/dsCodex.ts` from T-0676 (generated; do not edit by hand).
- Codex list: `frontend/src/pages/public/CodexPage.tsx:36-54` (`CodexBody`, `useFactions()` -> `/bot/factions`,
  official only), menu/game split `:112-138` (`paxDefault` + `useContentSetVariantData` / `isPaxGame(cardPool)`).
  Gallery `frontend/src/pages/public/codex/CodexGallery.tsx:103-118` (expansion/complexity/search filters),
  ordering `codexFactions.ts:41-46`; expansion groups `frontend/src/domains/setup/factionVariants.ts:162-182`
  (every non base/pok source maps to `thunders_edge` today - DS needs its own group, PAX only).
- Faction page: `frontend/src/pages/public/codex/FactionCodexPage.tsx:116-121` -> `FactionPreview`
  (`frontend/src/domains/setup/preview/FactionPreview.tsx:233-264`, leaders strip `:92-135,199-209`, lore already
  falls back to `DS_FACTION_LORE` at `:192`) -> `frontend/src/domains/setup/FactionSummary.tsx` (sections
  `:692-915`; lookups `getUnitData/getLeaderById/getTechData/getAbility/getPlanetData` imported `:34-39`, lookup
  table `:161-164`, faction components `:594-596` via `factionComponents.ts:174-281`). "Try it" is
  `LabTryIt` in `FactionCodexPage.tsx:43-72`.
- Key constraint: DS ids must resolve **only** inside the Codex. Do not add DS entries to the global
  `entities/lookup/*` functions; pass a resolver (catalog) into `FactionPreview`/`FactionSummary` that defaults to
  the official lookups and, for a DS faction, reads `dsCodex.ts`. Generic units (fighter, infantry, ...) still
  resolve from the official data.
- Faction components: `factionComponents.ts` is the existing hand-kept table (title + role text per faction). Add
  DS entries for the DS tokens/attachments in `dsCodex.ts` (`glory`, `wound`, `gledge_core`, `blight`, `sigil`,
  `freesystems_raccoon`, `freepeople`, the 17 DS attachments). The owning faction and the role line come from the
  DS asset text that names the token (ability/tech/leader/unit text) - put the asset file:line in a comment next to
  each entry; a token no DS text references is left out and listed in `## Result`. Never invent a role.
- Stale comment: `frontend/src/entities/lore/dsFactionLore.ts:6-8` says DS factions do not appear in the Codex -
  update it.
- Existing tests: `FactionCodexPage.test.tsx` (stubs the faction list `:236-250`, fixtures `:107-158`),
  `FactionSummary.test.tsx`, `routes.test.tsx`. Tests query by ARIA role.

## Steps

1. `frontend/src/domains/setup/FactionSummary.tsx` + `frontend/src/domains/setup/preview/FactionPreview.tsx` - an
   optional catalog/resolver prop (default = today's official lookups, so every existing caller is unchanged);
   starting tech shows `startingTechText` when present (Edyn).
2. `frontend/src/domains/setup/factionComponents.ts` - DS entries as described, each with its source comment.
3. `frontend/src/pages/public/CodexPage.tsx`, `frontend/src/pages/public/codex/{codexFactions.ts,CodexGallery.tsx,FactionCodexPage.tsx}`,
   `frontend/src/domains/setup/factionVariants.ts` - with PAX on, append the DS factions from `dsCodex.ts` as a
   "Discordant Stars" group (filter chip + section like the other expansions); with PAX off they are absent and a
   direct DS URL shows the existing "not found" state; DS page passes the DS catalog, hides "Try it" and any seat
   action; prev/next navigation includes DS only with PAX on.
4. `frontend/src/entities/lore/dsFactionLore.ts` - header comment only.
5. Tests: `FactionCodexPage.test.tsx` (PAX off -> no DS group, DS URL not found; PAX on -> DS group with 34
   factions; a DS page shows its abilities, faction techs, leaders, notes, flagship + mech by name; Tnelis mech is
   "Daedalon" with the Blue Reverie text; Edyn starting tech text; no "Try it"), `FactionSummary.test.tsx` (default
   resolver unchanged; an official faction never resolves a DS id).
6. Shots: `fuzz_reports/shell/shots/t0677-codex-ds-{gallery,edyn}__{1366,1920}.png` via the existing shell audit
   (`frontend/e2e/audit/shell.audit.ts:814-823` pattern) - report only, no layout work.

## Done when

- PAX on: gallery shows a Discordant Stars group of 34; each DS page lists every component kind the faction has,
  Blue Reverie reworks visible; read-only.
- PAX off: Codex identical to today; lobby, game and `/bot/factions` unchanged.
- Tests above green; anti-vacuity: remove the PAX gate and the PAX-off test fails.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages/public src/domains/setup src/entities/lore
npx vitest --run src/pages/public src/domains/setup src/entities/lore
```

## Out of scope

- Any visual redesign (no designer; reuse the layout). Lore for DS components (T-0679..T-0682).
- Backend, registry, enabled sources, lobby, game UI, engine.
- Editing `frontend/src/entities/data/dsCodex.ts` by hand (regenerate via T-0676's script).

## Result

### Changed files
- `frontend/src/domains/setup/FactionSummary.tsx` — `FactionCatalog` resolver (default = official lookups; `ds` flag for the Codex-only DS catalog), DS component chips/cards (abilities, techs, units, breakthroughs, leaders, notes, planets), `startingTechText` rendering (Edyn), catalog passed through fleet/planet/leader/component resolution.
- `frontend/src/domains/setup/preview/FactionPreview.tsx` — optional `catalog` prop; leaders strip resolves DS leaders and opens DS leader details; passes catalog to `FactionSummary`.
- `frontend/src/domains/setup/factionComponents.ts` — DS token/attachment entries with owning faction, role line and asset `file:line` source comment per entry. Included tokens: `glory` (kjalengard), `wound` (nivyn), `gledge_core` (gledge), `sigil` (edyn); attachments: all 17 (`encryptionkey`, `gledgebase`, 7 `lizhotrap*`, 4 `veldyr*`, `automatons`, `garden_worlds`, `olradin_mech_res`, `olradin_mech_inf`). Omitted tokens not referenced by any DS asset text: `blight`, `freesystems_raccoon`, `freepeople` (no DS asset text names a role for them).
- `frontend/src/domains/setup/factionVariants.ts` — `ds` expansion group/function/label, plus `CODEX_EXPANSION_ORDER` so the lobby's `EXPANSION_ORDER` stays unchanged.
- `frontend/src/pages/public/CodexPage.tsx` — appends `dsCodex.factions` to the display list only when `pax` is true.
- `frontend/src/pages/public/codex/CodexGallery.tsx` — renders the Discordant Stars filter chip only when DS entries are present.
- `frontend/src/pages/public/codex/FactionCodexPage.tsx` — DS catalog built from `dsCodex.ts` with official fallbacks for generic units/techs/planets; hides `LabTryIt` for DS factions.
- `frontend/src/entities/lore/dsFactionLore.ts` — header comment lines 6-7 only.
- `frontend/src/pages/public/codex/FactionCodexPage.test.tsx` — PAX-off absence + DS URL not found; PAX-on gallery 34 DS; Tnelis page components + Blue Reverie Daedalon text + no Try it; Edyn starting-tech text + Sigil token.
- `frontend/src/domains/setup/FactionSummary.test.tsx` — default catalog leaves every DS id unresolved for an official faction.

### QA
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — PASS (exit 0).
- `npx eslint src/pages/public src/domains/setup src/entities/lore` — PASS (exit 0).
- `npx vitest --run src/pages/public src/domains/setup src/entities/lore` — PASS: 37 test files, 376 tests passed.

### Anti-vacuity
- Temporarily removed the PAX gate in `CodexPage.tsx` (`dsList` always `Object.values(dsFactions)`).
- Ran `npx vitest --run src/pages/public/codex/FactionCodexPage.test.tsx -t "PAX off: no Discordant Stars group"` — FAILED at `FactionCodexPage.test.tsx:510`: `expect(screen.queryByRole("button", { name: "Discordant Stars" })).toBeNull()` — received the Discordant Stars button (DS group rendered with PAX off). The sibling PAX-off direct-URL test also failed at line 518 (`No codex entry for` missing; DS page resolved).
- Restored the PAX gate; reran the full QA command — PASS (376 tests).

### Skipped checks
- Screenshots `fuzz_reports/shell/shots/t0677-codex-ds-{gallery,edyn}__{1366,1920}.png`: skipped. Adding the two shots requires editing `frontend/e2e/audit/shell.audit.ts` (`SCREENS`), and that file currently has uncommitted changes owned by another session; per instructions it was left untouched.

### Open questions
- None.

### Attempt 2

#### Changed files / fixes
- Removed every parallel `Ds*` chip/card component from `FactionSummary.tsx`. DS items now render through the same components official pages use, with an optional record override (official callers omit it and keep global lookups):
  - `Ability` / `AbilityDetailsCard`, `Tech` / `TechCard`, `Breakthrough` / `BreakthroughCard`, `PromissoryNote` / `PromissoryNoteCard` (under `domains/player/components` and `domains/cards/components`).
  - `LeaderChip` / `LeaderDetailsCard` (+ `leaderPortraitSrc` in `entities/lookup/showLeader.ts`), `PlanetDetailsCard` (+ `planet` override in `shared/ui/PlanetCard/planetCardModel.ts`), `UnitDetailsCard`.
  - `FactionSummary` / `FactionPreview` pass catalog records; DS icons come from existing shared rendering (`getFactionImage` / `FactionIcon`): faction tech, promissory note, breakthrough and home planet card all show the DS faction icon; unit sprites stay the generic frame fallback (no new art).
- DS leader portraits as data: `LeaderData.imagePath?` added in `entities/data/types.ts`; `scripts/gen_ds_codex.py` maps DS leaders deterministically to `assets/emojis/leaders/ds/<CamelCase>.png` by faction + role (case-insensitive id match; Ghemina `gheminaherolady`/`gheminaherolord` mapped to `GheminaHeroLady.png`/`GheminaHeroLord.png`). All 103 DS leaders matched, 0 unmatched; 27 extra emoji files belong to factions outside the 34-faction mirror. Regenerated `frontend/src/entities/data/dsCodex.ts`; `tests/test_ds_codex_mirror.py` now asserts every mapped portrait exists on disk and matches the leader id. Leader components use `assetUrl(imagePath)` when present, else the existing `/leaders/<id>.webp` → faction-icon fallback.
- Running PAX game (`?from=game`): `CodexFromGame` passes `useGameDocument().isLoading` as `pending` to `CodexBody`; loading gate now covers not-found and DS gallery rendering, with tests for the DS URL and DS gallery from-game paths.
- `FactionSummary.test.tsx`: planet leg now explicitly asserts the raw-id fallback (`discordia`) and two `?` values (no longer vacuous).
- `factionComponents.ts`: Glory comment now also cites `assets/data/abilities/ds.json:362-367` (Valor).
- Header faction icon path verified: all 34 DS `assets/factions/<id>.png` exist and all are in `assetManifest.json` (including `factions/tnelis.png`); `FactionSummary`/`FactionHeader` now resolve it through `getFactionImage` (assetUrl) instead of the raw `/static/factions/...` string.
- Tests added: shared-component record path via DS page component test; DS faction icon on faction tech, promissory note, breakthrough detail cards and home planet card; DS leader emoji image src; from-game DS URL + DS gallery loading waits.

#### QA
- `uv run python scripts/gen_ds_codex.py` — PASS (`Wrote frontend\src\entities\data\dsCodex.ts`).
- `uv run pytest -q tests/test_ds_codex_mirror.py tests/test_frontend_mirrors_sync.py tests/test_card_source_guard.py` — PASS (46 passed).
- `uv run ruff check scripts/gen_ds_codex.py tests/test_ds_codex_mirror.py` — PASS (No issues found).
- `uv run mypy scripts/gen_ds_codex.py tests/test_ds_codex_mirror.py` — PASS (No issues found).
- `cd frontend && npx tsc --noEmit -p tsconfig.app.json` — PASS (exit 0).
- `npx eslint src/pages/public src/domains/setup src/shared src/entities/lookup` — PASS (exit 0).
- `npx vitest --run src/pages/public src/domains/setup src/shared/ui` — PASS: 53 test files, 546 tests passed.

#### Anti-vacuity (Attempt 2)
- Leader portrait path: temporarily ignored `imagePath` in `FactionPreview.tsx`; Tnelis DS-page test failed at `FactionCodexPage.test.tsx:571` (`Davish S'Norri` expected `src=/static/emojis/leaders/ds/TnelisAgent.png`); restored → green.
- From-game wait: removed `pending={isLoading}` from `CodexFromGame`; both new from-game tests failed at `FactionCodexPage.test.tsx:730` (DS URL rendered `No codex entry for "tnelis"` while loading) and `:768` (gallery lost the loading state and rendered without DS); restored → green.
- Shared component record override: temporarily ignored `techOverride` in `Tech.tsx`; DS page test failed (`Daedalon Flight System` missing); restored → green.
- Planet fallback test: temporarily changed the unresolved planet fallback name to `Discordia`; `FactionSummary` isolation test failed at the new `Discordia` assertion (`FactionSummary.test.tsx:228-229`); restored → green.

#### Skipped checks (Attempt 2)
- Screenshots remain skipped: adding shots requires editing `frontend/e2e/audit/shell.audit.ts`, which still has another session's uncommitted changes.


Orchestrator: attempt 2 reviewer APPROVE (shared-component overrides strictly additive), QA green (pytest mirror 10, tsc/eslint clean, vitest 79 files / 720). Shots skipped: shell.audit.ts held by a parallel session; user checks the Codex visually.
