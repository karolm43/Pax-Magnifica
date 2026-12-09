---
id: T-0292
title: Card lab - "Try it" on faction components in the Components library
status: open
owner: builder
scope: frontend
created: 2026-12-09
---

## Goal

In the Components library, a faction's abilities, faction technologies, units, leaders, promissory note and
breakthrough show the same "Try it" button as deck cards when the lab has a save for them. One click opens the
game at the moment that component is usable, as the seat that must act. Today the lab holds 217 faction
component saves and none of them is reachable from the library. The setup wizard, which shows the same faction
summary, does not change.

## Context

- T-0282 `## Result` "Open question" (`docs/tickets/T-0282-card-lab-library-button.md:130-150`): the user
  accepted the gap and asked for this follow-up. Lab index keys today: `abilities` 30, `breakthroughs` 20,
  `leaders` 81, `promissory_notes` 33, `technologies` 29, `units` 24 (`fuzz_reports/lab/index.json`, built by
  `uv run python -m tests.lab_build`).
- Library: `frontend/src/domains/library/ComponentsLibrary.tsx` - `useLabIndex` `:146`, `LabAction` `:166`
  (button + load + open the game + error reporting), faction detail `:309`
  `<FactionSummary faction={selected} variantSwitch={variantSwitch} pax={pax} keepDetailsOpen />`; deck wiring
  for reference `:324-365`.
- Faction summary (shared with the setup wizard): `frontend/src/domains/setup/FactionSummary.tsx:730-849` -
  each chip already sits in `<PaxTagged category="..." id={id}>` (abilities `:734`, breakthrough `:745`,
  faction tech `:773`, leaders `:820`, promissory notes `:843`); units `:785` (`FactionUnit`) have no
  `PaxTagged` - use category `units`.
- Key: `"<category>:<id>"`, the same string the index uses. Verify one key per category against
  `fuzz_reports/lab/index.json` (units and leaders especially) and write the result in `## Result`.
- Reuse `LabAction` and the library's error `Alert` exactly as the deck rows do; design-system button, no new
  styling beyond placing it under the chip in the existing row.
- Tests query by role (`getByRole("button", { name: /try it/i })`).

## Steps

1. `frontend/src/domains/setup/FactionSummary.tsx` - optional prop
   `componentAction?: (category: string, id: string) => ReactNode`, rendered under each chip listed above;
   absent prop = output identical to today.
2. `frontend/src/domains/library/ComponentsLibrary.tsx` - pass `componentAction` that returns `LabAction`
   when the key is in the lab index and nothing otherwise (no "no scenario yet" hint on faction chips).
3. `frontend/src/domains/library/ComponentsLibrary.test.tsx` - mocked index with one ability and one leader key:
   buttons only on those two chips; click calls `loadLab("<key>")`, closes, opens the game; empty index -> no
   button.
4. `frontend/src/domains/setup/FactionSummary.test.tsx` - without the prop, no "Try it" button renders.

## Done when

- With the lab built, the library's faction view shows "Try it" on every component that has a save; a click
  lands in the game with that component usable.
- The setup wizard shows no button.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/library src/domains/setup
npx vitest --run src/domains/library src/domains/setup
```

## Out of scope

- Backend and the lab build. Deck cards (T-0282, T-0293). Visual polish beyond the design-system default.
