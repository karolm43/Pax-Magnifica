---
id: T-0585
title: Feed lines - no avatar column, one event icon per line, unit names with a hover hint
status: done
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

Feed lines are dense like a log: no big faction avatar column (the player is already named in colour inside the
sentence and on the turn header), just a small icon of the event kind at the left of each line. Unit names in lines
("2 Carriers, 1 Cruiser") are hover-able like planets and cards are, showing the unit's stats hint.

## Context

- Follows T-0584 (same `ActivityPanel.tsx`).
- `ActivityPanel.tsx:37-56` `PlayerBadge` (26 px faction icon) + glyph `:85-90` in `Row`; the kind icon already
  comes from `describeActivity(...).Icon`.
- Entity names: `ActivityPanel/Named.tsx` (`NamedKind` `:21-36`, no `unit`; hints via `hintFor` `:73-107`,
  `HintBody` `:263-276`, `Tooltip` `:303-314`).
- Unit text in sentences: `describeActivity.tsx:159` `unitList(...)` and `:313` `unitCount(...)` return strings;
  unit static data via the existing unit lookup in `frontend/src/entities/` (grep `getUnitData` / `unitStats`).
- Same game object = same component (AGENTS.md): reuse `Named`, do not add a second hint widget.

## Steps

1. `Named.tsx` - add `unit` kind; hint = unit name, cost, combat, move, capacity and abilities from static data.
2. `describeActivity.tsx` - `unitList` / `unitCount` return nodes where each unit name is `<Named kind="unit">`
   (keep counts and commas; callers adapted only where the return type changes).
3. `ActivityPanel.tsx` - `Row` without `PlayerBadge`; the kind icon at line start (14-16 px).
4. Tests: `ActivityLine.test.tsx` or a new case in `describeActivity.boosts.test.tsx`-style file for a move line - the
   unit name is rendered with a hint (role `tooltip` on hover or the `Named` marker); `ActivityPanel.test.tsx` (from
   T-0584) - rows have no faction avatar image.

## Done when

- Lines show icon + sentence only; unit names hover; all `describeActivity.*.test.tsx` stay green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/ActivityPanel
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- Tree/grouping (T-0584), backend, styling beyond the row structure (T-0587).

## Result

### Changed files

- `frontend/src/domains/game-shell/components/ActivityPanel/Named.tsx` — added the `unit` kind; its hint reads
  name, cost, combat, move, capacity and ability from `getUnitData` / `getGenericUnitDataByAsyncId` (static
  catalog mirror, no hardcoded stats).
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.tsx` — `unitList` / `unitCount`
  keep their text/counts and wrap each unit name in `<Named kind="unit">`; return type widened to `ReactNode`.
- `frontend/src/domains/game-shell/components/ActivityPanel/ActivityPanel.tsx` — removed `PlayerBadge` (and
  the tooltip import); each `Row` is now a 15 px kind icon (`describeActivity(...).Icon`) plus the sentence.
- `frontend/src/domains/game-shell/components/ActivityPanel/ActivityPanel.module.css` — row grid 16 px icon +
  body; removed avatar/glyph badge styles.
- `frontend/src/domains/game-shell/components/ActivityPanel/ActivityPanel.test.tsx` — new T-0585 case: rows
  show the kind icon and contain no faction avatar `img`.
- `frontend/src/domains/game-shell/components/ActivityPanel/describeActivity.unitHints.test.tsx` — new file:
  move line keeps text and wraps unit names in the `Named` marker; hover shows catalog stats; `hintFor("unit")`
  covers cost/combat/move/capacity/ability and async-id lookup.
- `RecentActivity.tsx` unchanged (it reuses `ActivityLine`, so unit hints work in "What just happened" too;
  its tests stay green).

### QA

```
cd frontend
npx tsc --noEmit -p tsconfig.app.json
# exit 0 (no output)

npx eslint src/domains/game-shell/components/ActivityPanel
# ESLint: No issues found

npx vitest --run src/domains/game-shell/components/ActivityPanel
# Test Files  39 passed (39)
#      Tests  185 passed (185)
```

Skipped checks: none.

### Anti-vacuity

Temporarily reverted the production changes with the edit tool: `unitList` / `unitCount` back to plain strings,
the `unit` case of `baseHint` disabled (`return null`), and the row avatar put back outside the `aria-hidden`
icon span.

- `describeActivity.unitHints.test.tsx` failed 3/3:
  - `draws... wraps each unit name in a Named marker`: `Unable to find an element with the text: cruisers`
    at `describeActivity.unitHints.test.tsx:44` (`expect` of the marker lookup; rendered headline contained
    plain `2 cruisers, 1 carrier`).
  - `hovering a unit name...`: same missing marker at `:69`.
  - `the unit hint reads capacity and abilities...`: `expected undefined to be 'Carrier I'` at `:78`.
- `ActivityPanel.test.tsx` T-0585 case failed:
  `expected <img alt="sol" ...> to be null` at `ActivityPanel.test.tsx:368`
  (`within(row).queryByRole("img")`).

Restored the production changes and re-ran the same QA above: all green (39 files / 185 tests, tsc and eslint
clean).

### Review

Reviewer APPROVE (orchestrator 2026-12-15); tsc + vitest ActivityPanel 39 files / 185 tests green. Nit: unit hint shows the base unit (Cruiser I) even when the actor owns the upgrade.
