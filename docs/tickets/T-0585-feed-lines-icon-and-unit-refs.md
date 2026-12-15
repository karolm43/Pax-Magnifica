---
id: T-0585
title: Feed lines - no avatar column, one event icon per line, unit names with a hover hint
status: open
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
