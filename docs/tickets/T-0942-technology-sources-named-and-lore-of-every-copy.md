---
id: T-0942
title: The technology window names every source of a prerequisite, and the library shows the lore of every copy
status: open
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

Jol-Nar players see that their ability Analytical covered a missing prerequisite, and in PAX the owner of the Quantumcore sees that all four colours count for each other. A card that exists in several copies with different lore shows all of it in the library and in the piles.

## Context

1. **Analytical.** `free_prerequisite_ignores()` (`src/core/technology.py:482`) gives only a number and `_after_free_ignores` (`:448`) lowers `missing`; the row of `tree_view` (`:1417-1446`) does not say why. So a prerequisite looks fulfilled for no reason.
2. **Quantumcore (PAX).** The rule is right (`synergy()`, `:204`; hooks in `relics_passive.py:473` and `relics_pax_b.py:1020`), but `breakthrough_view()` (`:399`) sends only the pair of the breakthrough. `techModel.ts:109`, `:155`, `:455` expect a pair.
3. **Pattern.** `_symbol_sources` (`src/core/strategy_cards/technology.py:171-235`) already sends named sources with `component_name`.
4. **Lore.** `actionCardPool()` (`frontend/src/domains/cards/model/cardPoolBrowser.ts:106`) and `entriesFromIds` (`deckPiles.ts:95`) keep the lore of the first copy. `explorationPool` (`cardPoolBrowser.ts:252`) already joins the different texts and drops equal ones.
   `cardLore.ts` and `paxLore.ts` belong to the user and are not edited.

Line numbers are older than T-0905 and T-0911: check them first.

## Steps

1. `src/core/technology.py`, `src/core/strategy_cards/technology.py`: the row names what was ignored for free and by which component; the synergy that is really in force and its source are sent. Legality does not change.
2. The window shows both with the same strip as the other sources; no faction or card name in the frontend code.
3. `actionCardPool` and `entriesFromIds` use one shared joining of lore, the one `explorationPool` has.
4. Tests: `tests/factions/test_jolnar.py`, `tests/factions/test_flows_pax_tech.py`, `techModel.test.ts`, `cardPoolBrowser.test.ts`, `+frontend/src/domains/cards/model/deckPiles.test.ts`.

## Done when

- Jol-Nar, one prerequisite missing: the window says that Analytical covers it; for a unit upgrade, which it does not cover, it says nothing.
- PAX with the Quantumcore: all four colours are shown as linked, with its name; without it the pair of the breakthrough.
- "Diplomatic Pressure" shows the lore of its four copies; a card with the same lore on each copy shows it once.
- `### Anti-vacuity`.

## QA

```bash
uv run pytest -q tests/test_technology.py tests/factions/test_jolnar.py tests/factions/test_flows_pax_tech.py
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/technology src/domains/cards
npx vitest --run src/domains/technology src/domains/cards
```

## Out of scope

- New lore, the look of the technology window, rules of research.
