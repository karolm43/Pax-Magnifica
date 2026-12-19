---
id: T-0744
title: Main menu shows that the PAX 1.1 expansion exists and can be turned on
status: open
owner: designer
scope: frontend
created: 2026-12-19
---

## Goal

A player who opens the main menu sees, without scrolling, that an optional expansion (PAX 1.1) exists, whether it is on
or off, and how to turn it on. Today the only PAX switch sits at the very bottom of the scrolling menu, under the Learn
tiles and the saga card, and nobody finds it.

## Context

- User decision 2026-12-19 (Polish): "w menu nikt nie widzi tego paska jak się zescrolluje z PAX; niech będzie
  informacja, że można". v1 is official content; PAX is the optional DLC, off by default (T-0742, T-0743).
- Menu: `frontend/src/pages/MainMenu.tsx` - hero + nav `:180-256`, `.below` block `:260-282` (Learn tiles, `SagaCard`,
  the "Expansions (DLC)" section with `PaxDlcTile` `:273-281`); `.layout` scrolls (`MainMenu.module.css:12-15`).
- Tile: `frontend/src/shared/ui/PaxDlcTile.tsx` (+ `.module.css`, `.test.tsx`); the creator uses the same tile
  (`frontend/src/domains/setup/creator/LobbyCreator.tsx:517-551`) - same game object, same component.
- Constraints: `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md` (single sources, one gold), 12 px floor, layers only
  from `frontend/src/styles/zIndexVariables.css`, tests by ARIA role. Viewports 2560x1440 first, then 1920x1080,
  1366x768, 1280x720.
- Depends on T-0743 (copy and behaviour of the switch).

## Steps

1. Baseline shots of the main menu at the four viewports (scrolled to top), PAX off and on.
2. Make the expansion visible above the fold: its existence, on/off state and the way to switch it. The form (badge,
   hero line, nav caption, moved tile...) is the designer's choice; one switch only, no second toggle that can
   disagree with the first.
3. Update `frontend/src/pages/MainMenu.test.tsx` / `PaxDlcTile.test.tsx`: the PAX state is reachable by role from the
   top of the menu.
4. Verification shots of the same set; `## Result` lists what was checked per viewport.

## Done when

- At all four viewports, scrolled to top, the menu shows PAX 1.1 and its state; switching works from there or leads
  straight to the switch.
- Tests green; no text under 12 px; no colour or z-index literal.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/shared/ui
npx vitest --run src/pages src/shared/ui
```

## Out of scope

- The remembered setting and sync logic (T-0743); backend; the lobby creator's own layout beyond reusing the tile.
