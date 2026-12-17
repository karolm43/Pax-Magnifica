---
id: T-0677
title: With PAX on, the Faction Codex shows the 34 Discordant Stars factions with all their components (read-only)
status: open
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
