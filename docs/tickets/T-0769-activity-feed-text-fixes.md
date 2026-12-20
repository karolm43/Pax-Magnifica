---
id: T-0769
title: Activity feed text - capture names the planet, vote spacing, component and reveal-source names, infantry plural, host toggles
status: open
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
