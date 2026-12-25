---
id: T-0925
title: Boxes that stand side by side line up, and four corrections on the Player page
status: open
owner: designer
scope: frontend
created: 2026-12-25
---

## Goal

The part of the screen under the map reads as one calm table: the boxes share their left and right edges, and two boxes in one row end at the same height. The same holds on every page with boxes beside each other.
On the Player page the figure stands free, the command sheet is tidy, the breakthrough lies with the faction's other cards, and Army strength explains itself.

## Context

- The user (2026-12-25, with a screenshot of the area under the map in round 1): "nie podoba mi się też bardzo to czemu rozbiła się symetria, nigdzie nie chcę czegoś takiego, że boxy są aż tak różne".
- The rule exists already: `docs/UI_DECISIONS.md` (f), "Boxes that sit side by side in one row have the same height ... a long bar on the left next to a short one on the right is a defect". This screen breaks it.
- What is wrong, seen at 2560 px width with six players, two open Stage I objectives and no law:
  - Two grids lie on top of each other and do not match: `PublicObjectives.module.css:24` has two equal columns and a gap of 12 px, `ScoreLawsRow.module.css:12` has 1.1 to 1 and a gap of 16 px. The middle line jumps by about 45 px between the rows.
  - All grids have `align-items: start`. Stage I ends far above Stage II with Other points; the race is six rows high and Laws in play beside it is one small box, with an empty hole below.
  - The empty box "No laws in play" has the width of half the screen.
- Where it is put together: `frontend/src/domains/game-shell/components/layouts/BoardHud.tsx:80-130` (`ScoreTracker`, `ExpandedPublicObjectives`, `ScoreLawsRow`), `frontend/src/domains/objectives/components/{PublicObjectives,ScoreLawsRow,PlayerScoreSummary,LawsInPlay}/`.
- The Objectives page (`objectives/components/ScoreBoard/`, `ScoreBoard.module.css:4`) has 1 to 1.12 columns that end at different heights. `PlayerScoreSummary` and the law list are shared by both places.
- The content changes during a game: 0 to about 6 laws, 1 to 5 open objectives per stage, 3 to 8 players, long names. The layout has to hold in round 1 and in round 6.
- Constraints: `docs/UI_DECISIONS.md` (f), (i), (j), `frontend/src/ds/STYLE.md`, 12 px floor, desktop only. Asymmetry that carries a meaning stays (main column beside a side panel, attacker and defender, the hand and the wheel).
- The screens before the game were accepted by the user on 2026-12-25, and so was the Player page apart from the four points below: beyond them only a real break of the rule is changed there, not their look.

**Player page** (the user, 2026-12-25: "portret postaci musi iść trochę w prawo, te panele z tokenami po prawej mają teksty nad swoimi polami, trzeba je upiększyć, brakuje w Faction przełomu, army strength trzeba rozbudować, zrobić zrozumiałe, co pokazuje"). `PT/` = `frontend/src/domains/player/components/PlayerTab/`. Seen with the Crimson Rebellion in the wide layout:

1. **Figure.** `PT/board/BoardScene.module.css` `.portrait` and `.light` stand at `left: 71%` of the scene; the shoulder and arm go behind the Cruiser, Destroyer and PDS boxes. It has to move a little to the right; it may not end up behind the abilities instead. Holds for wide, narrow and free-hanging figures.
2. **Command sheet** (`PT/board/CommandWing.{tsx,module.css}`, `commandSheetGeometry.ts`). In every sector the name crosses the edge of its inner field or lies outside it ("Reinforcements", "Tactic", "Fleet"), only a text shadow keeps it readable.
   Name, number, tokens and "Full 3/3" have to look like they belong into their field. The shelves under it (Ready to spend, Planets, Relic fragments) are part of the same look, and the loose faction tokens at the end (`ReinforcementTokensGroup`, here the breach tokens) have neither a box nor a name.
   The numbers stay readable with 0 and with 16 tokens; `commandSheetGeometry.test.ts` reads the sizes from the CSS.
3. **Breakthrough.** The row "Faction" under the technologies (`PT/TablePanels.tsx`, `TechnologiesPanel`, `loadout`) lists the faction technologies and the promissory note, but not the breakthrough. It is only a chip in the line over the board (`PT/TableStrip.tsx:148`). Reuse `Breakthrough` with its real state
   (locked, unlocked, exhausted, flipped, stored trade goods). One fact has one home (`docs/UI_DECISIONS.md` (j)): the designer decides whether the chip above stays.
4. **Army strength** (`PT/EmpireDock.tsx:110`, `frontend/src/domains/player/components/ArmyStats/`). Today six small numbers beside three icons, whose meaning is only in a tooltip, and a medal without a word, in a box that is mostly empty.
   What the numbers are (`src/core/army_strength.py`): only ships, infantry and mechs on the board, ground and space apart; the cost of the units; hits they can take (1 each, 2 with SUSTAIN DAMAGE); average hits in one round of combat. Structures are not counted, neither are cards, technologies that change rolls or
   damage already taken. The place is `calculateArmyRankings` (`frontend/src/entities/game/playerUtils.ts:63`): hits they can take plus twice the average hits.
   A player who sees it for the first time has to understand without a tooltip what is counted, whether it is much, and how it compares with the others. `gameData.playerData` has the same six numbers for every player.
   The small version of `ArmyStats` is also used in the row of players (`PlayerDeckRow.tsx:424`, `PlayerCardDeck.tsx:233`); that one keeps its size.

## Steps

1. The area under the map: one grid for all rows, equal edges, equal heights in a row, no large empty hole. How the boxes are arranged, merged or ordered is yours; every fact and control that is there today stays.
2. The Objectives page by the same rule.
3. The Player page: the four points above, then its boxes by the same rule (the advisor at the bottom ends ragged: Against the table is long, Shipyard and Army strength beside it are short).
4. One look over the other pages and windows with boxes side by side (Players, technologies, strategy pick, agenda, status phase, production, lobby). Break of the rule: fix it when it is a matter of layout, otherwise list it in `## Result`. Files of a ticket that is running are only listed.
5. The user judges the running game before tests and reviews (address and 4 to 6 shots at 2560x1440 in the chat); corrections go under `### Round 2`.
6. Tests and selectors that the new markup changes; one final set of shots.
7. `docs/UI_DECISIONS.md` (f): one line on how rows of boxes are built, so that it does not come back.

## Done when

- The user accepts it in the running game.
- Under the map and on Objectives the vertical edges of all rows match, and two boxes in a row have the same height: in round 1 without laws, and in a late round with several laws and all objectives open; at 2560x1440, 1920x1080 and 1366x768.
- A vitest or e2e check compares the edges of the rows under the map, or `## Result` says why it is not possible.
- Player page, looked at with at least six factions (a broad figure, a narrow one, a free-hanging one, one with five leaders, one with own tokens, a three-planet home): the figure's head and upper body are not cut by a unit box, and no name on the command sheet crosses a line.
- The breakthrough is in the Faction row in every state, with its card on click, for the own player and for others.
- Army strength says in words what each number is and who is ahead; it adds no number that the engine does not give.
- `## Result` lists the pages looked at in step 4 and what was found on each.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/objectives src/domains/game-shell src/domains/player
npx vitest --run src/domains/objectives src/domains/game-shell src/domains/player src/styles
npm run build
```

## Out of scope

- What the boxes say (apart from Army strength), the order of players, requests and rules; how the engine counts an army.
- Notice, Decisions panel and Activity (T-0909), the transaction window (T-0866), battle and invasion scenes.
