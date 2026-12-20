---
id: T-0784
title: Battle window and hand dock - no empty fields on the left and right
status: open
owner: designer
scope: frontend
created: 2026-12-19
---

## Goal

During a battle the battle window and the hand dock under it use the width they are given: no empty fields on the
left and right. User (2026-12-19, Polish): "mam chyba problem z panelami bitwy i ręką pod nią, są puste pola po lewej
i prawej".

## Context

- Battle window: `frontend/src/domains/combat/**` (BattleOverlay) on `FullscreenWindow`; hand dock: the hand dock
  component under it.
- **User decision 2026-12-20 (Polish): NO screenshots, no pixel hunting** ("builder się męczył na 3 px odstępach,
  nie ma sensu"). One pass from reading the CSS (widths, max-widths, margins, centring of the battle panels and the
  hand dock); the user checks it in the game. Do not iterate on 1-3 px differences.
- Window layout rules (AGENTS.md): slots from `windowSlots.css`, nothing covers the top bar.

## Steps

1. Find in the CSS what leaves empty side fields (fixed max-width, asymmetric margins, a column that does not grow)
   and write it in 2-3 lines in `## Result`.
2. Let the battle panels and the hand dock fill the free width (or centre them as one block with even margins)
   without covering the Activity rail.

## Done when

- The cause and the fix are named in `## Result`; QA below green.
- No screenshots, no e2e runs; the user reviews in the game.
- No behaviour, request or label change.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/combat
npx vitest --run src/domains/combat src/styles
```

## Out of scope

- Backend; game logic.
- `frontend/e2e/visual/**` (T-0748), `frontend/src/domains/exploration/**` (T-0775).
- `frontend/src/styles/windowSlots.css` only if the fix needs it - say why in Result.

## Result
