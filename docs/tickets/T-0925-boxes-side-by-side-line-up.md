---
id: T-0925
title: Boxes that stand side by side line up, and four corrections on the Player page
status: done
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

## Progress

- 2026-12-25: all steps are done. The user accepted the look (Last Bastion's and Xxcha's shoulder stays as it is) and, after `### Round 2`, Army strength too. The fixes of the second review are in `### Attempt 2`. Nothing is committed.

## Result

**Where to look:** both previews are stopped. Again: `node scripts/ui_refactor_dev.mjs late6 --port=5291 --no-bots`, then http://127.0.0.1:5291/game (round 6, 6 laws); Army strength is on the page Player at the bottom.

**Shots** (`frontend/test-results/T-0925/`, 2560x1440): `1-under-the-map-round-1.png`, `2-under-the-map-round-6-laws.png`, `3-objectives-round-6.png`, `4-player-last-bastion.png`, `5-player-jol-nar-army-strength.png`. Numbers 1 and 5 were taken again.

**Decided**

1. *Under the map* (`ExpandedPublicObjectives.tsx`, `LawsPanel.tsx`, `BoardHud.tsx`; `ScoreLawsRow` is gone): track; Stage I beside Stage II; Other points beside Laws in play; the race over the full width. One grid, one gap of 12 px.
   A face-down card keeps a place as tall as an open one, so both stages have the same rows from round 1 to the end. Laws lie in 1 to 3 columns, as many as it takes to stay about as tall as Other points.
2. *Objectives*: two equal columns that end on one line; spare height goes into the rows of the race and of the ledger.
3. *Figure* (`BoardScene.tsx`): placed by its own width, clear of the unit boxes on its left; a broad one leans right. With a tall abilities box (Last Bastion, Xxcha) one shoulder still goes behind that box.
4. *Command sheet* (`CommandWing`, `commandSheetGeometry.ts`): one field per pool, name on a band along the wide edge, tokens next to it, number in the narrow corner. The shelves have the same bands and end where the sheet ends.
   The faction's own tokens have a shelf with a name and "7 not on the board".
5. *Breakthrough*: first card of the row "Faction", its state in words (Locked, Exhausted, On the unit card), cards on Data Skimmer beside it. The chip above the board is gone (one fact, one home).
6. *Army strength* (`ArmyPanel.tsx`): see `### Round 2`. The small `ArmyStats` is unchanged.
7. *Advisor*: equal columns that end together; Shipyard 4 + 4.
8. *Point from the user, 2026-12-25, leader row* (`LeaderChip.tsx`, `Leader.module.css`): "Agent, Exhausted" broke into two lines and lay on the next row. Now always one line; what does not fit is left out as a whole word, the rank first (the chevrons show it), then the alliance, never the state.
   In the players' row (217 px, the narrowest place measured) "commander, alliance, exhausted" reads "Exhausted". The full text is the button's accessible name. Boosts and cooperative settings show only "agent" and need no change; they were read in the code, not opened.

**Measured:** left, right, top and bottom edges of the rows under the map are equal at 2560x1440 and 1366x768 in rounds 1 and 6, and at 1920x1080 in rounds 1, 2 and 6.
Player page: Mahact, Yssaril, Saar, Ral Nel, Last Bastion, Xxcha as they are in the save; Nomad, Crimson Rebellion, Nekro, Letnev, Hacan, Naalu with the faction swapped in the page's data, with 0 to 16 tokens in a pool and up to 24 trade goods.
Three-planet homes (Hacan, Argent Flight, Keleres with the Argent home), looked at without a saved shot: no head or upper body is cut by a unit box; the third planet stands partly behind Hacan's head and Keleres' hologram.

**Step 4, other pages**

| Page | Found |
|---|---|
| Players | cards were equal, their last box ended at different heights: fixed (`PlayerCardDeck`, `PlayerCardBox`). The boxes inside still start at different heights when one player has more secrets or technologies |
| Technologies | columns equal; unit upgrades end in a half row (War Sun alone). Files of T-0905, only listed |
| Strategy pick | nothing. Politics: the two agenda piles now have equal height (`StrategyPrompt.module.css`), changed from the code, not seen on screen |
| Status phase | scoring step: nothing, two lists without boxes |
| Production | the panel on the left is short, the order on the right is full height: free panels over the picture, left as it is |
| Agenda | not seen, no save has this phase; nothing in its CSS aligns boxes to the top |
| Lobby | not seen, the preview asks for a login; files of T-0921 |

### Round 2

The user, 2026-12-25: "nie rozumiem tylko trochę panelu army strength, skąd się biorą te liczby, most itd." Only `ArmyPanel.*` changed.

- One sentence first: "Can take 7 hits and deals about 1.9 a round: 5th of 6" ("tied for ..." when the place is shared).
- Under each number whose the best one is: "best [emblem] Sardakk N'orr 2.5", the emblems alone for a tie, "best at the table" for this player (with the emblems of those who share it).
- "Where the numbers come from" works out one unit this player has on the board, from `lookupUnit` like the unit boxes: "Carrier II, for example, costs 3, takes 1 hit and rolls 1 die that hits on 9 or more: 2 of 10 sides, so 0.2 hits a round on average."
- The order shows its number, and the sum is written out: "10.8 = 7 hits it can take + 2 × 1.9 it deals". The number is `armyValue` (`playerUtils.ts`), the one the places are made from.
- Rounding: dice times sides of ten and costs of a whole or a half are always whole tenths, so nothing is rounded away; only float noise is taken off and every sum on screen adds up.
- "Not counted" now also names abilities: Jol-Nar's Fragile changes rolls and the engine's count leaves it out.
- The box is level with Against the table at 2560x1440 and 1366x768 with six players; eight players are covered by a test of the list, not by a look.

### Tests

- `frontend/e2e/under-the-map.e2e.ts` (new, **not run**: Playwright is the orchestrator's): edges of all rows under the map in round 1 and in a late round with six laws, at three sizes; the leader row is one line and its state is not cut. The same edge comparison, run by hand over the preview, was equal at three sizes in rounds 1 and 6.
- New: `ExpandedPublicObjectives.test.tsx`, `ArmyPanel.test.tsx`. Extended: `Leaders`, `PlayerTab` (breakthrough: locked, unlocked, exhausted, flipped, trade goods, another player, Data Skimmer, setting off), `PlayerBoard` (shelves of own tokens, drawn fleet tokens 7 instead of 6), `commandSheetGeometry`.
- The boxes under the map and the victory track have a group name for screen readers; the tests find them by it.
- Readers of the old markup: none left of `ScoreLawsRow`, `GhostWormholeTokens` and the removed chip in `src/` and `e2e/`. No selector in `frontend/e2e` and no tutorial target needed a change.

### Anti-vacuity

Each change was edited out, the tests ran red, then it was put back:

| Edited out | Red |
|---|---|
| face-down cards in one row | 2 of 10, `expected [ 2, 1 ] to deeply equal [ 2, 3 ]` |
| laws always in one column | 3 of 10, `expected '1' to be '2'` |
| the rank claims the leader's line first | 3 of 6 |
| no breakthrough in the Faction row | 9 of 16 |
| breakthrough without its state in words | 5 of 16, `expected null to be 'Locked'` |
| own tokens without a shelf | 1 of 16 |
| Army strength: float noise left in | 3 of 16 |
| Army strength: best number without its owner | 1 of 16, `expected '5best 6' to be '5best Hacan 6'` |
| Army strength: base unit instead of the upgrade | 4 of 16 |
| row edges (by hand, styles put over the preview): boxes aligned to the top; uneven columns | bottom of Other points 2300.3 / 2290.4; middle line 1333.3 / 1316.0 |

### QA

- `tsc` (app) and `eslint` (objectives, game-shell, player, strategy, the new spec) clean.
- `vitest` over objectives, game-shell, player and styles: 167 files, 1399 tests passed. `npm run build` passed.
- Not run: Playwright.

### Attempt 2 - fixes of the second review

The user accepted Army strength (2026-12-25). The code review approved; the look is unchanged, apart from the "Full 3/3" note, which has its warning colour again.

- One `ordinal()`: `player/components/ordinal.ts`, used by `ArmyStats`, `EmpirePanel` and `ArmyPanel`.
- `commandSheetGeometry.test.ts` also checks the left and right edge of every name against its field, for the fleet pool with "Full 3/3", "Full 16/16" and "Largest 10/16". The width is an estimate from the number of letters.
- `under-the-map.e2e.ts`, late round: the law buttons share one left edge and stand on six different lines. **Not run** (Playwright is the orchestrator's).
- `CommandWing`: the lost warning colour of `.fleetUse`; the tokens on a shelf carry their names (`alt`).
- `ArmyPanel`: `useId()`, `?? 0` as in `armyValue`; cost, hits and average hits of the example come from `summarizeRows` in `SystemDossier/fleetMath.ts` (now exported, no new layer).
- `Leaders.test.tsx`: the test says that it checks the order in the markup, and where the look is checked. `BoardScene.test.tsx`: the place of a wide figure.

Anti-vacuity, edited out and put back: fleet name 8 units further right, note as large as the name, figure back at 71%, tokens without names - one red test each.

QA: `tsc` and `eslint` on the changed folders clean; `vitest --maxWorkers=3` over player, objectives and styles: 31 files, 239 tests passed. No build and no Playwright, as asked. The previews are stopped.

**The leader row in the browser** (`under-the-map.e2e.ts`, red in its first run: 0.849 lines instead of 1). The measure was wrong, not the row: it divided the height on the screen, which has the UI scale in it (0.85 at 1600x900), by the computed `line-height`, which has not. The player saw one whole line.

- The height of the caption is now compared with the height of its own state word, both read on the screen, so the UI scale cancels out. Checked at 2560x1440, 1920x1080 and 1366x768.
- The first load has 90 s and a test 180 s: run alone, the spec pays the cold Vite start (as in `board-rotation.e2e.ts`).
- Runs of `-g "a leader's row"` on 8118/5291: green (1 passed, 1.2 min). Red with the caption two lines high (`height: 2.6em`: 2.0009 instead of 1) and red with a cut state (`max-width: 40px`: "the state is not cut", false). The CSS was put back after each.
- Four earlier runs were red before the page had loaded, beside the full pytest with the processor at 100%; they never reached the check. On a machine that busy the spec can still run out of its 90 s.
- `eslint` on the spec clean.
