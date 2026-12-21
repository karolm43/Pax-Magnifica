---
id: T-0848
title: Hand card is the bare card with a name strip and timing pill (no tile box)
status: open
owner: designer
scope: frontend
created: 2026-12-21
---

## Goal

A card in the hand dock looks like a real card lying in the hand, not a card inside a box: the card image itself,
with its name readable on a dark strip at the bottom and a small pill above the name telling when it can be
played (ACTION / AFTER / WHEN / BEFORE / START / END) or, for other kinds, the VP value, the note's faction or
the relic tag. A card that can be played now glows on its own edge.

## Context

- Spec: `docs/plans/ui-sound-and-dock.md` (decision D3). User words: "karta sama, bez boxu, z ewentualnym
  przypisem kiedy, i żeby była też jej nazwa".
- Needs T-0847: `timing` from `useCardLabel` (`HandCard.tsx`) and `cardTiming.ts`.
- Component: `frontend/src/domains/game-shell/components/BottomHandDock/HandCard.tsx:242` (`cardWrap` :329,
  `button.card` :349-367, art :368-372, `PaxCardMark` :373, `cardMeta` name + tag :374-384, state glyph
  `STATE_LABEL` :228-235). The same `HandCard` is reused in `PlayerTab` - the new look applies there too (same
  object, same component).
- The box today: `BottomHandDock.module.css:482-507` (padding, gradient background, border, radius), hover lift
  :513-518, playable glow :646-652, locked :660-663, tinted :534-539, art :555-565; fan `.fanFrame` / `.fan`
  :355-380.
- States that must stay distinguishable: playable, locked (not playable now), queued / reaction state glyph,
  tinted owner colour for notes, PAX corner mark, drag-from-hand (only legal cards pick up).
- Constraints: `docs/UI_DECISIONS.md` (f) balanced / no jumping (hover must not reflow the fan), `frontend/src/ds/STYLE.md`,
  12 px text floor, z-index only from `frontend/src/styles/zIndexVariables.css`, ARIA-role tests keep working
  (the card stays a `button` with its accessible name).
- Viewports to check by eye (section (i)): 2560x1440, 1920x1080, 1366x768.

## Steps

1. Baseline shots of the hand dock (Action cards, Objectives, Notes, Relics tabs) at the three viewports.
2. Visual change in `HandCard.tsx` markup (presentational only) and `BottomHandDock.module.css` card rules:
   no tile box, name strip + pill on the card, edge glow for playable, clear locked / state looks.
3. Update tests / selectors that relied on the old tile structure (`BottomHandDock.test.tsx`, `HandCard`
   tests, `PlayerTab` tests if any) - by role, not by class.
4. Verification shots at the same viewports; list what was checked in `## Result`.

## Done when

- No border / background box around hand cards; the card image is the card.
- Name readable at 1366x768 (>= 12 px); timing pill shown for every action card, VP / faction / relic tag for
  the other kinds.
- Playable / locked / queued states and the PAX mark are still recognisable; drag from hand unchanged.
- No layout jump on hover; vitest and tsc green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock
npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/game-shell
```

## Out of scope

- Dock position and tabs (T-0847), Planet and Tech fans (`PlanetFan` / `TechFan`), card detail popover.
- Any behaviour or playability logic.
