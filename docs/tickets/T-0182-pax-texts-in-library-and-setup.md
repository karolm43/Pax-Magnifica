---
id: T-0182
title: PAX texts and marks in the Components library and the setup faction picker
status: done
owner: builder
scope: frontend
created: 2026-12-07
---

## Goal

With PAX 1.0 on, the main-menu Components library and the faction picker in game setup / network lobby show
the PAX version of every changed component (leaders, units, abilities, technologies, promissory notes,
breakthroughs, decks) with the PAX mark, exactly as a running PAX game does. With PAX off they show the
official cards and no marks.

## Context

- User bug report 2026-12-07 (see T-0181).
- Variant data is a module singleton: `frontend/src/entities/lookup/variantData.ts` (`setVariantData`,
  `withVariant`, `withVariantList`). Every lookup (`getLeaderById`, `getTechData`, `getUnitData`, `getAbility`,
  `getPromissoryNoteData`, breakthroughs, `cardPoolBrowser.ts` decks) already applies it.
- The only writer today is `frontend/src/api/usePlayerData.ts:49-114`, and only for a running game.
- Backend source: `GET /api/public/variant-data/{content_set}` (T-0181; `"pax-1.0"` / `"official"`,
  `PAX_CONTENT_SET` in `frontend/src/entities/data/officialSources.ts:22`). Same payload shape as
  `/api/public/game/{id}/variant-data`.
- Components library: `frontend/src/domains/library/ComponentsLibrary.tsx` â€” no PAX switch today;
  `FactionSummary` rendered at `:208` without `pax`.
- Setup (local wizard and network lobby share it): `useSetupStore.pax` (`frontend/src/domains/setup/useSetupStore.ts:295`),
  `Step_Faction.tsx:61,400` â†’ `FactionSummary pax` â†’ `factionComponents(faction.id, pax)`.
  Network lobby feeds the same store: `frontend/src/domains/network/setupSync.ts:119`.
- Menu default: `paxDefault` in `frontend/src/state/appStore.ts:78,127`.
- `PaxCardMark` is missing on the unit details card and the ability details card (explore report 2026-12-07).
- No rules involved â€” no rulings step.

## Steps

1. `frontend/src/api/useContentSetVariantData.ts` (new) â€” `useContentSetVariantData(pax: boolean)`: React Query
   key `["variantData", "contentSet", key]`, fetches `${config.api...}/api/public/variant-data/pax-1.0` when
   `pax`, `staleTime: Infinity`. **Apply the payload during render whenever the cached data is present**
   (`setVariantData(query.data)`), not only inside `queryFn` â€” a cached query does not re-run `queryFn` when
   PAX is switched off and on again. `pax === false` â‡’ `setVariantData(null)`. Returns `{ loading }`.
2. `ComponentsLibrary.tsx` â€” a PAX on/off chip in the library header (`aria-pressed`, label "PAX 1.0", the
   `PaxIcon` from `@/ds`), initial value = `paxDefault`; the library uses the hook; while loading, render the
   existing loading state instead of official cards; pass `pax` to `FactionSummary`. Keep the chip plain â€”
   the orchestrator styles it later.
3. Setup â€” call the hook with `useSetupStore.pax` at the wizard level (`SetupWizard.tsx`) so `Step_Faction`
   and `FactionSummary` render PAX data; the network lobby path gets it through the same store.
4. Leaving the library/setup must not leak PAX data into an official game: `prefetchGameDocument` /
   `useGameDocument` already reset it on game entry â€” add a test proving an official game after a PAX setup
   shows official text.
5. If the payload has `factions` entries, apply `withVariant("factions", id, faction)` to the faction object
   shown in `FactionSummary` and the library list.
6. Add `<PaxCardMark category="units" â€¦>` to the unit details card title and
   `<PaxCardMark category="abilities" â€¦>` to the ability details card title (same placement as
   `TechCard.tsx:87`).
7. Tests (vitest, `getByRole`, `fetch` mocked):
   - `frontend/src/api/useContentSetVariantData.test.ts` â€” on/off/on applies, clears and re-applies the payload.
   - `frontend/src/domains/library/ComponentsLibrary.test.tsx` â€” PAX chip on: a PAX-changed leader/card shows
     the PAX text and the "Changed by PAX" mark; off: official text, no mark.
   - `frontend/src/domains/setup/` â€” `FactionSummary`/`Step_Faction` with `pax` on shows the PAX text + mark.

## Done when

- Library with PAX on shows PAX leaders/units/abilities/techs/notes/decks with marks; off shows official.
- Setup and network lobby with PAX on show the same in the faction picker.
- A following official game shows official text (test).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/api src/domains/library src/domains/setup src/domains/cards
npx vitest --run src/api src/domains/library src/domains/setup src/domains/cards src/shared/ui
```

## Out of scope

- `src/**`, `tests/**` (backend, T-0181). `frontend/src/shared/ui/PaxCardMark.module.css` and the mark's
  look (orchestrator, T-0183). Styling of the new chip beyond plain DS components.

## Result

Changed files:

- `frontend/src/api/useContentSetVariantData.ts` (new) â€” content-set variant hook (query key
  `["variantData", "contentSet", key]`, `staleTime: Infinity`); applies cached data during render, clears on
  PAX off, returns `{ loading }`.
- `frontend/src/domains/library/ComponentsLibrary.tsx` â€” PAX `ToggleChip` (PaxIcon, `aria-pressed`) in the
  library header, initial value from `paxDefault`; hook at the window level; loading state while the payload
  lands; `pax` passed to `FactionSummary`/deck sections (deck memo depends on it); faction records merged with
  `withVariant("factions", â€¦)`.
- `frontend/src/domains/library/ComponentsLibrary.module.css` â€” `.libraryBar` layout container only (chip is a
  plain DS `ToggleChip`, styling left to the orchestrator).
- `frontend/src/domains/setup/SetupWizard.tsx` â€” hook called with `useSetupStore.pax`; faction list merged with
  `withVariant("factions", â€¦)` and passed to every step (local wizard and network lobby share the store).
- `frontend/src/domains/setup/FactionSummary.tsx` â€” shows the variant-merged faction (base and derived),
  memoized on the payload so `onActiveFactionChange` identity stays stable.
- `frontend/src/domains/cards/components/UnitDetailsCard/UnitDetailsCard.tsx` â€” `PaxCardMark category="units"`
  in the title.
- `frontend/src/domains/cards/components/AbilityDetailsCard.tsx` â€” `PaxCardMark category="abilities"` in the
  title.
- Tests: `frontend/src/api/useContentSetVariantData.test.ts`,
  `frontend/src/domains/library/ComponentsLibrary.test.tsx`,
  `frontend/src/domains/setup/FactionSummary.test.tsx`,
  `frontend/src/domains/setup/paxReset.test.ts` (official game after a PAX setup clears the payload).

QA (run inside `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` â€” no errors.
- `npx eslint src/api src/domains/library src/domains/setup src/domains/cards` â€” no errors.
- `npx vitest --run src/api src/domains/library src/domains/setup src/domains/cards src/shared/ui` â€”
  30 files, 231 tests passed (existing Step_Players act() warnings only).
- `uv run pytest -q tests/test_tickets.py` (ticket format guard) â€” 3 passed.

Skipped: backend QA (`src/**`, `tests/**`) â€” out of scope; Playwright e2e â€” not needed for this change.

Open questions: none. A failed content-set fetch leaves the chip on while official cards render (no error UI
was specified); noted for the orchestrator only.

### Fix round (review finding)

- `ComponentsLibrary` is mounted permanently by `StartScreen` (`opened={componentsOpen}`), so its hook ran while
  closed and its render-time `setVariantData(null)` fought the `SetupWizard` hook for the same start-screen
  payload. The window body now lives in `LibraryWindow`, rendered only when `opened` is true; the outer
  `ComponentsLibrary` has no hooks and returns `null` while closed. Re-mounting per open also re-reads
  `paxDefault` every time instead of only at first mount.
- `ComponentsLibrary.test.tsx` gained a start-screen harness (`SetupWizard`-equivalent hook at `pax=true`,
  library closed): re-renders keep the PAX payload, opening with `paxDefault=false` clears it, closing lets the
  wizard re-apply it. A second test proves `paxDefault` is re-read on every open.

QA after the fix:

- `npx tsc --noEmit -p tsconfig.app.json` â€” no errors.
- `npx eslint src/api src/domains/library src/domains/setup src/domains/cards src/pages` â€” no errors.
- `npx vitest --run src/api src/domains/library src/domains/setup src/domains/cards src/shared/ui src/pages` â€”
  37 files, 302 tests passed.
