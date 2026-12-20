---
id: T-0769
title: Activity feed text - capture names the planet, vote spacing, component and reveal-source names, infantry plural, host toggles
status: done
owner: builder
scope: frontend
created: 2026-12-19
---

## Goal

Feed lines read correctly: "Red took control of Lodor" (not "of 101", and no duplicate "gained Lodor" line),
"cast 3 votes", "produced 2 infantry", faction abilities / breakthroughs / units / legendary planet abilities
by their real names (never "used Arborecbt"), the leader that revealed a card by name (same as the banner),
and host editor toggles show the affected player and the real direction (readied vs exhausted).

## Context

- Source: director audit 2026-12-19 (`ponytail-audit` of `describeActivity.tsx`), findings 1-6, 8, 9; every
  Must finding was re-read by the director in the code.
- File: `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` (~2900 lines) and its
  `describeActivity.*.test.tsx` files (query by ARIA roles / text, as the existing ones do).
- Backend contract (T-0768 Step 1 pins it; do not change the backend): `tactical.capture` has
  `subject = planet`, `detail = system position` (`src/core/activity.py:421-422`). After T-0768,
  `tactical.component` / `component.use` can carry `subject = "planet:<planet id>"` for a legendary planet
  ACTION (`frontend/src/api/usePlanetAbility.ts:26` `planetComponentId`). The fix here must not wait for
  T-0768: write the test with a fixture entry.
- Findings, with the lines:
  1. Capture reads the planet from `a.detail` (`:1013-1019`) and suppresses `planet_gained` against
     `a.detail` (`:1604`). Use `a.subject` in both.
  2. `agenda.vote` (`:1261`): `cast{a.detail ? <> <b>{a.detail}</b></> : " "}votes` renders "cast 3votes".
  3. `component.use` (`:1032-1045`) resolves only `leader` and `technology`; everything else is
     `prettifyId`. The module already has `componentName(id, kind)` (`:189-213`) that resolves leaders,
     abilities, action cards, techs, breakthroughs and relics and never prints a raw id. Route
     `component.use` through it; add a unit branch (`resolveUnitName`) and a `planet:<id>` branch (the
     planet data's `legendaryAbilityName`, `frontend/src/entities/data/types.ts:1404`) to `componentName`.
  4. `card_reveal_source` fact (`:1820-1829`) resolves only `action_card:`; `leaders:<id>` (Keleres Harka,
     `src/core/hooks/factions/keleres.py:863-867`) prints a raw id, while
     `CardRevealBanner.tsx:28-35` `sourceName` resolves it via `getLeaderById`. One shared helper for both;
     an empty value renders no "Revealed by" line.
  5. `unitList` plural (`:171-172`) lacks the `infantry` exception that `unitCount` has (`:325`); share one
     plural rule.
  6. `tech.exhaust` (`:1054-1059`) always says "exhausted" and names `a.actor_id` (the active player, the
     HostOnly label has no player - `src/core/activity.py:425-426`); `leader.state` (`:1081-1087`) likewise
     names the active player (`activity.py:431-432`). Read the affected player and the direction from the
     facts the backend already emits: `tech_exhausted` / `tech_readied` (`activity.py:1227,1248`) and the
     leader fact's `player_id`; fall back to the current text when no fact is present.
  7. Hardcoded names: `FACTION_NAMES` (`:55-58`), `gravity_drive` Dominus Orb / Gravity Drive
     (`:937-938`, `:2814-2826`), `setup.faction` prettifying the faction id (`:2741`). Resolve through the
     existing lookups (`resolveTechName`, `resolveEffectName`, the faction name source used for
     `faction_flipped`), one faction-name source for both lines. Keep `firmament.test.tsx` expectations
     ("The Obsidian", "The Firmament") green.
  8. Near-copies: nine identical local `system` builders (`:2225, 2256, 2293, 2337, 2481, 2520, 2541, 2609,
     2639`) -> one module-level helper; `phaseLabel` (`:215-219`) duplicates `phaseName`
     (`activityTree.ts:78`) -> import it; three `promissoryNotes.find` lookups (`:2111, 2131, 2198`) -> one.
- Conventions: no card/faction data hardcoded in the frontend; reuse `Named`; tests by role/text.
- Ponytail: smallest change; prefer deleting the copies.

## Steps

1. `describeActivity.tsx` - findings 1, 2, 5 (one-line class fixes) with a test each in the matching
   `describeActivity.*.test.tsx` (capture + vote in `describeActivity.publicActions.test.tsx` or the agenda
   test file; infantry in the production test).
2. `describeActivity.tsx` - finding 3: `component.use` via `componentName`, plus the unit and `planet:` branches.
   Tests: ability, breakthrough, unit, `planet:<legendary planet>` each render the data name.
3. `describeActivity.tsx`, `CardRevealBanner.tsx` - finding 4: one shared source-name helper (export it from
   one of the two files); test a `leaders:` source in the feed and an empty source.
4. `describeActivity.tsx` - finding 6: affected player + direction from facts. Tests: host readies p2's
   exhausted tech while p1 is active -> "p2 readied ..."; leader state for p2 while p1 is active names p2.
5. `describeActivity.tsx` - findings 7 and 8, no output change except the `setup.faction` name now matching
   `faction_flipped`.

## Done when

- Every new test fails with its production change reverted (anti-vacuity in `## Result`).
- All `ActivityPanel` tests stay green; `firmament.test.tsx` unchanged and green.
- No raw id is printed for `component.use` with a known component.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/ActivityPanel
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- `src/**` (backend; T-0768 owns `activity.py`).
- `ActivityPanel.tsx`, `RecentActivity.tsx` (T-0773 owns render performance and `displayName`).
- Visual styling of the feed.

## Result

Changed files:
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx`
  - Capture reads `a.subject` (headline and `planet_gained` suppression).
  - `agenda.vote` spaces the count from "votes".
  - Shared `unitNoun` plural rule (`infantry` never takes an s) used by `unitList` and `unitCount`.
  - `component.use` routed through `componentName`; `componentName` gained unit (`getUnitData` name / `resolveUnitName`) and `planet:<id>` (`legendaryAbilityName`, else planet name) branches.
  - Exported shared `revealSource` helper; `card_reveal_source` uses it for card and leader sources, and returns no line for an empty value. `CardRevealBanner` uses the same helper (removed its private `sourceName`).
  - `tech.exhaust` names the affected player and direction from `tech_exhausted` / `tech_readied`; `leader.state` names the affected player from the `leader` fact; both fall back to the old actor text when absent.
  - `gravity_drive` source uses `resolveEffectName` / `resolveTechName("gd")`; `setup.faction` shares `factionLabel` with `faction_flipped` (kept `FACTION_NAMES` as the one existing faction-name source — no asset faction lookup exists in the frontend).
  - Near-copies: module-level `systemNode` helper replaces the nine local `system` builders; local `phaseLabel` replaced by imported `phaseName`; one `findPromissoryNote` helper for the three lookups.
- `frontend/src/domains/game-shell/components/ActivityPanel/CardRevealBanner.tsx` — imports the shared `revealSource` helper.
- Tests: extended `describeActivity.publicActions.test.tsx` (capture, production infantry), `describeActivity.agendaRiders.test.tsx` (vote spacing), `describeActivity.setup.test.tsx` (setup.faction name), `CardRevealBanner.test.tsx` (leader reveal source, empty source); new `describeActivity.componentUse.test.tsx` (ability, breakthrough, unit, planet ability, legendary planet ACTION) and `describeActivity.hostToggles.test.tsx` (tech ready/exhaust, leader state, fallback).

QA (run in `frontend/` this session):
- `npx tsc --noEmit -p tsconfig.app.json` — passed (no output).
- `npx eslint src/domains/game-shell/components/ActivityPanel` — passed (no output).
- `npx vitest --run src/domains/game-shell/components/ActivityPanel` — 42 files, 218 tests passed, including unchanged `describeActivity.firmament.test.tsx`.
- Skipped: backend QA (frontend-only ticket), `npm run build` (no asset/import/Vite changes beyond TS imports).

### Anti-vacuity

Production changes were temporarily reverted by editing the files and restored after each run:
- Capture revert (`a.subject` -> `a.detail` in capture/planet_gained): `capture names the planet...` failed at `publicActions.test.tsx:208` (`Red took control of 112` vs `Red took control of Lodor`).
- Vote spacing revert: `a counted vote keeps a space...` failed at `agendaRiders.test.tsx:75` (`Jace cast 3votes for For`).
- Shared plural revert (removed `infantry` exception): `production names what came out of it` failed at `publicActions.test.tsx:194` (`2 infantrys`).
- `setup.faction` revert to `prettifyId`: `setup.faction names a flipped faction...` failed at `setup.test.tsx:112` (`Obsidian joined the table`).
- Finding 3 revert (old `component.use` ternary + disabled unit/planet branches in `componentName`): all 5 `describeActivity.componentUse.test.tsx` tests failed (`Laws Order`, `Cabalbt`, `Empyrean Mech`, `Planet:avernus`, `a component`); restored green.
- `card_reveal_source` revert (old action_card-only branch): `the feed names a leader reveal source` failed at `CardRevealBanner.test.tsx:157`, and `an empty reveal source renders no Revealed by line` failed at `:178`.
- Host toggles revert (old `tech.exhaust` / `leader.state` text): all 3 `describeActivity.hostToggles.test.tsx` tests failed at lines 47, 63, 77 (`Red ...` instead of `Green ...` / wrong verb).
- Green re-run after restore: the full QA commands above passed (218 tests).

Open questions: none. Note `FACTION_NAMES` remains the single faction-name source (no non-hardcoded official faction-name lookup exists in the frontend; `useFactions` is HTTP-only).

### Attempt 2

- Item 1: `systemNode(ctx, position)` now accepts `string | null | undefined` and returns `null` for an empty position; the local shadowing `systemNode` in `legendaryAbilityText` was deleted and its call sites use the module helper (`describeActivity.tsx`).
- Item 2: `componentName` has one combined unit branch (`kind === "unit" || unit`) using `const unit = getUnitData(id) ?? getGenericUnitDataByAsyncId(id)` and names from `unit?.name` (fallback `resolveUnitName(id)` when an explicit `kind="unit"` has no lookup entry); removed the duplicate earlier branch.
- Item 3: `revealSource` action-card arm now calls `resolveCardName("CARD_PLAY_ACTION_CARD", id)`.
- Item 4: left unchanged — guarding unknown ids for the explicit action_card/technology/relic/unit kinds is more than one line, so per the instruction it was not added.
- Test added: `describeActivity.componentUse.test.tsx` — unit named from its data entry even without `detail` kind (`empyrean_mech` -> `Watcher`).
- Anti-vacuity for item 2: temporarily restored naming via `resolveUnitName` and the new test failed at `describeActivity.componentUse.test.tsx:69` (`Red used Empyrean Mech` vs `Red used Watcher`); restored green.
- QA re-run (frontend/): `npx tsc --noEmit -p tsconfig.app.json` passed; `npx eslint src/domains/game-shell/components/ActivityPanel` passed; `npx vitest --run src/domains/game-shell/components/ActivityPanel` — 42 files, 219 tests passed.
