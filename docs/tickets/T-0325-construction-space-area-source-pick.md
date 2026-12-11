---
id: T-0325
title: Construction window - a structure source in a space area is picked by clicking its system on the map
status: done
owner: builder
scope: frontend
created: 2026-12-11
---

## Goal

When a player follows or plays Construction with no PDS / space dock left and the only free one on the board sits
in a space area (Ral Nel PDS or space dock in space, Saar Floating Factory), they pick it by clicking that system on
the map, the hint reads "<system name> (space)", and "Follow" becomes available. Planet sources keep working by a
planet click. This unblocks T-0304, which makes the backend offer such sources.

## Context

- User decision 2026-12-11: unblock T-0304 the recommended way (frontend pick first, then backend), see the old
  question in `docs/tickets/T-0304-board-source-structures-in-space.md`.
- Value format (existing, do not invent another): a board source is `"<position>|<zone>"`, `zone` = `space` or a
  planet id - `src/core/board_reinforcements.py:14,46-50`, label `source_label` `:105-116` -> "<system> (space)";
  `docs/rules/R63.md:10-21`. Production already uses it: `frontend/src/domains/production/useProduction.ts:25-29`,
  `ProductionOverlay.tsx:347-361`. For Construction T-0304 keeps planet sources as bare planet ids
  (`tests/test_strategy_construction_warfare.py:160`) and adds space sources as `"<position>|space"`.
- `frontend/src/domains/strategy/cards/Construction.tsx`: `board_sources: Record<string, string[]>` `:46-49`,
  `pickReady` `:54-56` (demands a source when the list is non-empty), sources `:79-82`,
  `useMapPick("planet", sources)` `:83-85`, labels via `getPlanetData` `:110,134`.
- Picker to use: `useMapTargets({systems, planets}, onPick, options)` - `frontend/src/domains/strategy/mapPick.ts:29-70`;
  mixed planet + system example: `frontend/src/domains/offers/GroupedMapField.tsx:158-165`.
- System name for the label: the same lookup the map uses for a position (find it next to `getPlanetData` in
  `frontend/src/entities/lookup/`).
- Map-only selection rule (AGENTS.md): no list or checkbox for the source; a hex click picks it.
- No Construction test exists yet; tests query by ARIA roles.

## Steps

1. `frontend/src/domains/strategy/cards/Construction.tsx` - split each source list into planet values and
   `"<position>|space"` values; pick through `useMapTargets({planets, systems})`, a system click maps back to its
   `"<position>|space"` value; label "<system name> (space)"; `pickReady` accepts either kind.
2. `+frontend/src/domains/strategy/cards/Construction.test.tsx` - (a) only a space source: clicking the system sets
   the source, the hint shows "(space)", Follow is enabled and submits `"<position>|space"`; (b) planet source still
   works; (c) mixed list: both targets are clickable.

## Done when

- The three test cases pass; Anti-vacuity: with the old `useMapPick("planet", …)` the space case fails.
- No visual change for planet-only sources.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/strategy/cards
npx vitest --run src/domains/strategy
```

## Out of scope

- Backend (`src/core/strategy_cards/common.py`, labels in `winnu.py` / `reactions_agenda.py`) - T-0304.
- Production, offers and the map components themselves.

## Result

Chosen approach: in `StructurePicker` the chosen structure's board-source list is split into bare
planet ids and `"<position>|space"` values. Picking now goes through
`useMapTargets({ planets, systems })` (was `useMapPick("planet", …)`): a planet click submits the
bare planet id, a hex/system click maps back to `"<position>|space"`, and re-clicking the same
target toggles it off, as before. The map `selected` marker for a space source is the bare
position (the map's system target id), not the full `"<position>|space"` value. The hint label
for a space source is `"<system name> (space)"` - system name via
`gameData.tiles[position].systemId` -> `getTileById(...).name` (the same lookup
`ProductionOverlay.systemNameOf` / `PickTargetsLayer` use), falling back to the position.
Planet-only sources keep the exact previous hint/label (`pickReady` already accepts any source
string, so it needed no change).

Changed files:

- `frontend/src/domains/strategy/cards/Construction.tsx` - split + `useMapTargets` + space label/hint.
- `frontend/src/domains/strategy/cards/Construction.test.tsx` (new) - (a) space-only source:
  system click sets `102|space`, hint shows "Mecatol Rex (space)", Follow enabled and submits
  `{planet:"jord", structure:"pds", source:"102|space"}`; (b) planet source ("darien") still
  works by planet click; (c) mixed list: both targets registered, system then planet clickable.

QA (exact commands from `## QA`, run in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` - exit 0, "TypeScript: No errors found"
  (an initial run flagged a missing `players` prop in the new test; fixed and re-run green).
- `npx eslint src/domains/strategy/cards` - exit 0, "ESLint: No issues found".
- `npx vitest --run src/domains/strategy` - exit 0, PASS (13) FAIL (0).

### Anti-vacuity

Temporarily reverted the production hunk to the old planet-only pick (inside
`StructurePicker`: targets back to `{ planets: sources }` and `source = id`, i.e. the old
`useMapPick("planet", sources)` behaviour) and ran
`npx vitest --run src/domains/strategy/cards/Construction.test.tsx`:

- FAIL (2), PASS (1): (a) `AssertionError: expected [ '102|space' ] to deeply equal []`
  (`Construction.test.tsx:87` - the space value was registered as a planet target, no system
  target); (c) `AssertionError: expected [ 'darien', '102|space' ] to deeply equal [ 'darien' ]`
  (`:122`). (b) the planet case stayed green, as expected.
Then restored the change (edit-tool undo of the two hunks) and re-ran: PASS (3) FAIL (0).

Skipped checks: none of the ticket QA. Backend/production/offers untouched per scope;
T-0304 still has to offer `"<position>|space"` sources and accept them in `place_structure`.
