---
id: T-0588
title: Hand dock gets a Planets tab - my planet cards, exhausted state, attachments, group filter
status: open
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

In the hand dock at the bottom, the first tab is **Planets**: one planet card per planet I control (relic
pseudo-planets like The Triad after them), the same cards as in my player panel - values, traits, attachments,
legendary ability - and exhausted ones visibly exhausted. Hovering or clicking a card opens the same preview as in the
player panel. A "Filter" button in the dock bar lets me tick which tabs the dock shows (Planets, Action cards,
Objectives, Notes, Relics, Techs); the choice is remembered on this device.

## Context

- User decision 2026-12-14: planets in the hand "like there, but in our style", and they can be exhausted from the
  hand (T-0589). Recorded by T-0578. Our dock keeps its tabs (one group at a time); Planets becomes the first tab.
- Dock: `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.tsx` (805 lines) - tab state
  `:266` (`useState<HandTab>("actions")`, reset to `"actions"` at `:324`, `:683`, `:691`), tab bar `:498-516`.
  `HandCard.tsx:42-67` `HandTab` / `TABS`; `PLAYABLE_TABS` `:95` and `DRAG_TYPE` `:98-102` (planets are NOT playable
  by drag-to-play).
- Planet cards: reuse `frontend/src/domains/player/components/PlanetCard` exactly as
  `frontend/src/domains/player/components/PlayerCardPlanetsArea/PlayerCardPlanetsArea.tsx:25-68` does (regular,
  pseudo-planets with their `values`, ocean planets; `isExhausted`, `legendaryAbilityExhausted`, `playerId`). Same
  game object = same component (AGENTS.md) - no new planet card.
- Viewer's data: web-data `PlayerData.planets` (`frontend/src/entities/data/types.ts:1285`), `exhaustedPlanets`
  (`:1290`), `pseudoPlanets` (`:1289`); viewer seat via the hook the dock already uses for its hand.
- Runs after T-0563 and T-0572 (same dock files); the dock's default tab stays "actions" for now (T-0589 switches to
  Planets while a payment is open).

## Steps

1. `HandCard.tsx` - add `"planets"` to `HandTab` and as the first `TABS` entry (label "Planets", a planet icon from
   `@tabler/icons-react`); not in `PLAYABLE_TABS` / `DRAG_TYPE`.
2. `BottomHandDock.tsx` - Planets tab body renders the viewer's planets with `PlanetCard` as in
   `PlayerCardPlanetsArea` (extract the shared list into
   `+frontend/src/domains/player/components/PlayerCardPlanetsArea/planetCardList.tsx` if needed so both use it);
   empty state "No planets yet"; spectators see no Planets tab.
3. `BottomHandDock.tsx` - "Filter" button (ds `Popover` + `ToggleChip`s, one per tab), hidden tabs leave the bar,
   `localStorage` key `ti4_hand_tabs`; at least one tab stays on.
4. Tests: `BottomHandDock.test.tsx` - Planets tab lists a button per controlled planet (by accessible name); an
   exhausted planet is marked exhausted; unticking Planets in Filter hides the tab and survives a remount;
   `PlayerCardPlanetsArea.test.tsx` stays green.

## Done when

- Planets tab works for the viewer; filter persists; new tests red on HEAD, green after.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock src/domains/player/components
npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/player/components
```

## Out of scope

- Picking planets for payment (T-0589), visual polish (T-0590), backend.
