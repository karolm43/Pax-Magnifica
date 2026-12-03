---
id: T-0022
title: Make the Player tab look like a Twilight Imperium play area
status: done
owner: designer
scope: frontend
created: 2026-12-02
---

## Goal

The Player tab reads as one play area on a table: the faction sheet with its leaders and command
sheet, and in front of it the player's technologies, planets, strategy card, cards in play and hand,
all as physical pieces on the same mat. At 1920 x 1080 the whole faction sheet is visible without
scrolling. The analysis tables stay, but as a clearly separate advisor section below the pieces.

## Context

- Today (screenshots `05-tab-Player.png`, `08-player-1..3.png`): the top half is a starfield mat with
  a faction sheet about 1 250 px tall, so its last unit row is off screen. The bottom half is a
  dashboard with another look: flat panels, a wide table with empty space, thin technology bars.
- Files: `frontend/src/domains/player/components/PlayerTab/**` (`PlayerTab.tsx`, `TableStrip.tsx`,
  `EmpireDock.tsx`, `EmpirePanel.tsx`, `TablePanels.tsx`, `HandPanel.tsx`, `board/**`).
- Reuse, do not rebuild: `Tech`, `PlanetCard`, `StrategyCard`, `Leader`, `PromissoryNote`, `Relic`,
  `ObjectivesRack`, `ComponentCard`, `HandPanel`, `Unit`, `CommandCounter`. Click and hover
  behaviour of every piece stays.
- Standing decision in this tab: no inner tabs, everything is always there.
- Type and colour: `frontend/src/ds/tokens.css`, the `--ti-*` variables, the `--piece-*` variables in
  `board/PlayerBoard.module.css`. The player's colour is an edge or a tint, never a filled panel.

## Steps

1. `TableStrip.tsx` - seat switcher and badges become one compact row (about 48 px): each seat with
   emblem, faction, player name and VP; the shown player's status, strategy card, speaker and
   breakthrough on the right.
2. `board/FactionSheet.*`, `board/SheetUnit.*` - keep the printed arrangement (flagship top left,
   name over the portrait, abilities and commodities on the right, unit grid) in a landscape sheet of
   at most about 780 px at 1920 x 1080. Unit cells: name, silhouette, count, printed stats, abilities
   and upgrade strip. The "Can build / Can't build" block, which now dominates every cell, becomes a
   small chip with the details on hover or focus. No empty wells.
3. `board/LeaderWing.*` - leaders and mech look like cards: portrait, name, type, text. A locked
   leader is greyed with its unlock condition; heights follow the content so no card is half empty.
4. `board/CommandWing.*` - command sheet as today, then resources, planets and fragments close
   together; no large empty area under them.
5. `TablePanels.tsx` + `EmpireDock.tsx` - the second half of the mat, on the same surface and with
   the same piece chrome: technologies as cards in four colour columns plus unit upgrades (empty
   slots are quiet recesses), planet cards, strategy card(s) as the card image, cards in play, hand.
6. `EmpirePanel.tsx`, briefing, army strength - one "Advisor" section after the pieces: briefing
   first, then the comparison table and shipyard side by side using the full width.
7. Fix on the way: the army rank badge hanging out of its panel, the chat bubble covering the last
   row (bottom padding), text cut in the leader cards.
8. Tests: update the tests in the folder; add `PlayerTab` cases for the order of regions (sheet,
   table pieces, advisor) and for the chip's details by keyboard focus.

## Done when

- 1920 x 1080: sheet, leaders and command sheet fit in the first screen together with the seat row.
- 1366 x 768 and 2560 x 1440: no horizontal scroll, no overlapping text. The narrow layouts
  (container queries) still work.
- Checked with Sol, a faction with long ability texts (for example Nekro or Mahact), The Nomad
  (three agents) and a player with many technologies and planets.
- Viewing another player hides nothing that was public and shows nothing that was hidden.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/player
npx vitest --run src/domains/player
```

## Out of scope

- The "Players" tab, the player areas under the board (`deck/**`), shared components outside
  `PlayerTab/**` (an additive optional prop is fine; report it), the backend, new statistics.

## Result

- `PlayerTab/**` rebuilt as one playmat (`board/Playmat.tsx`, `Piece.tsx`, `TablePanels.module.css` new), then
  the Advisor section. Shared components got optional props only: `Tech` `card`, `StrategyCard` `art`.
- Sheet height at 1920 px: Sol 760, Mahact 801, The Nomad 853 (three agents); all fit the first screen.
- Found in review and fixed: the strategy card lookup by number ignored which printing is in the game, so
  Construction and Warfare showed the PoK text and image in Thunder's Edge games (also in the old hover
  cards). `entities/game/buildGameContext.ts` now builds `strategyCardIdMap` from the server's card list.
- QA: `tsc`, `eslint src/domains/player`, vitest `src/domains/player src/styles` 47 passed, new
  `buildGameContext.test.ts`. Screenshots at 1366, 1920 and 2560 px for Sol, Nekro, Mahact and The Nomad.
- Decided: seats show VP and name only (initiative is in the phase panel and on the selected player); unscored
  secrets lie in the hand, not among the cards in play.
- Skipped: `npm run build` and E2E (run with T-0025), two real clients for hidden hands (unit test only).