---
id: T-0590
title: Look of planet cards in the hand dock - fan, exhausted, pickable glow, lifted when picked
status: done
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

My planets in the hand dock look like a hand of planet cards: a slightly overlapping row that lifts the card under
the cursor, exhausted cards dimmed and turned, pickable cards (during a payment) with a soft glow, picked cards lifted
with a clear outline, and the Filter button sitting quietly in the dock bar. Many planets scroll sideways with fades
at the edges instead of shrinking the cards.

## Context

- Behaviour from T-0588 (Planets tab, Filter) and T-0589 (pickable / picked, drag).
- Reference (user decision 2026-12-14, "like there, in our style"): one row of real card faces with negative margin
  overlap (`-14px`), hover lifts 6 px, selected lifts 10 px with an accent outline, `playable` gets an inner + outer
  glow, exhausted cards are dimmed, overflow scrolls with arrow buttons and edge fades.
- Files: `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.module.css` (+ class hooks in the
  dock / `HandCard.tsx` only), planet card wrapper styles in
  `frontend/src/domains/player/components/PlanetCard/` only if the hand variant needs a modifier class; tokens from
  `frontend/src/ds/`; 12 px floor; `prefers-reduced-motion` respected.
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. Dock styles for the Planets tab (row, overlap, hover/lift, exhausted, pickable, picked, scroll fades).
2. Filter button + popover look.
3. Check by eye at 1366x768 and 1920x1080 with 3 and 12 planets, during a production payment; list what you saw in
   `## Result`.

## Done when

- Planets read as a hand of cards in all states; tests green; no text under 12 px.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/BottomHandDock src/domains/player/components/PlanetCard
npx vitest --run src/domains/game-shell/components/BottomHandDock src/domains/player/components src/styles
```

## Out of scope

- Behaviour, other tabs' cards, the player panel rack.

## Result

Not executed. Superseded by T-0636 (director 2026-12-16, user: "no work twice"): the planet card look in the hand dock is part of the one bottom-zone pass. No code changed.
