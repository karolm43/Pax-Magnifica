---
id: T-0880
title: Table panels - Objectives and General become one screen, Player and Players in the style of the game screen
status: done
owner: designer
scope: frontend
created: 2026-12-23
---

## Goal

The top bar has four pages: Map, Objectives, Player, Players. Objectives shows everything about the race for points and the
shared table, large enough to read across a room. Player and Players look like the same game as the map.

## Context

- User decision 90 in `docs/plans/ui-refactor.md`: Objectives and General are joined. The rest is the director's reading of the shots
  taken at 2560x1440 on 2026-12-23; the user agreed that the panels need a review.
- What is wrong today
  - **Objectives** (`domains/objectives/components/ScoreBoard/ScoreBoard.tsx`): small text, half of the screen empty.
  - **General** (`domains/game-shell/components/GeneralArea.tsx`): seats in turn order (already on the map), unpicked strategy cards, card pool,
    laws in play, and a technology catalogue that takes most of the page.
  - **Player** (`domains/player/components/PlayerTab/`): the best of the four, but navy blue while the game is dark brown.
  - **Players** (`domains/game-shell/components/PlayersTab.tsx`): useful, dense and small.
- Where the parts of General go
  - Card pool with draw and discard piles, laws in play and unpicked strategy cards: into Objectives. Laws are listed there already
    (`ScoreLawsRow`); one list, not two.
  - Seats: dropped, but nothing that only this list says may be lost.
  - Technologies: the question "who has what" is answered on the technology screen (`domains/technology/`), which must open for browsing at any
    time, in one click from the game. Check whether the catalogue shows anything that screen does not, and bring it along.
- Things that point at the old page: `domains/game-shell/components/mainTabs.ts:36`, `domains/navigation/mainTabStore.ts:4`, `pages/GameMapPage.tsx:148-151` (a deck search
  opens "general") and `:295`, `domains/tutorial/targets.ts:40`, `domains/tutorial/tourSteps.ts:300,470`, the phone tab strip and drawer.
- Hard limits: `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md`, layers from `frontend/src/styles/zIndexVariables.css`, 12 px floor, ARIA-role tests, no icons in
  text (T-0876), no backend or request changes. The user judges the running game before tests and reviews.
- Paths without a prefix are under `frontend/src/`.

## Steps

1. Baseline shots of the four pages at 2560x1440, in an early and a late round, with six players.
2. The joined Objectives page, then the technology question, then Player and Players.
3. Shots of the same states and 1920x1080, 1366x768. The orchestrator starts the game and the user judges it.
4. After the yes: tests, selectors in `frontend/e2e/**`, tour and tutorial targets, `docs/UI_DECISIONS.md`.

## Done when

- The user accepts the four pages in the running game.
- `## Result` has a table: every fact and control of the old General and Objectives, and where it is now.
- Scored and open objectives, points of every player and the points needed to win are readable at a glance at 2560x1440.
- A search for a deck still leads to that deck, and an old stored "general" page opens Objectives.
- Desktop only: the phone is parked (decision 96), no work and no check there.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src e2e
npx vitest --run src
npm run build
npx playwright test e2e/window-slots.e2e.ts e2e/tools.e2e.ts
```

## Out of scope

- Rules of scoring, new statistics, backend.
- The look of the technology screen (T-0878); here only what moves into it.

## Progress

- All steps and attempt 2 (both reviews) done, nothing committed. The user accepted all looks. Next: review.
- Shots: `%TEMP%/opencode/t0880/techs/`, `<late6|research>-<what>-<2560|1920|1366>.png`. All own servers are stopped.
- Restart: `node scripts/ui_refactor_dev.mjs late6 --reset --port=5284 --no-bots`; `tmany` on 5288 has a research under way.

## Result

### Risk cases

Tests are under `frontend/src/domains/`: SB = `objectives/components/ScoreBoard/ScoreBoard.test.tsx`, TT = `technology/TechTable.test.tsx`,
BS = `search/BoardSearch.test.tsx`.

| What can break | Test |
| --- | --- |
| 3 and 8 players: a row and a column for each, in initiative order; owners on a technology | SB "gives each of 3 / 8 players"; TT "with 3 / 8 players names every owner" |
| Equal points; everyone at 0 | SB "marks every leader of a tie", "marks no leader at zero points" |
| Winning score 14 | SB "runs the race to 14 points" |
| Negative points | SB "counts lost points against a player" |
| Points changed by hand, up and down; no such line when the cards explain the score | SB "explains points changed by hand", "has no line for hand-changed points" |
| A scored secret made public (Classified Document Leaks), alone and beside points changed by hand | SB "names a scored secret", "leaves only the points without a source by hand" |
| Hidden secret objectives of others, for a player and an observer | SB "tells of others' secret objectives only how many are scored". It feeds the page what the backend sends (`web_points.py`, "Drawn Secret"); the projection itself is unchanged and not tested again here |
| Face-down public objectives | SB "keeps face-down objectives nameless" |
| An old "general" page | `navigation/mainTabStore.test.ts` |
| Deck search | BS "a discarded card still opens its deck" |
| Search for a technology nobody has, or several have | BS, the other two; TT "opens on the asked technology" |
| Research under way: one window, the pick is kept, nothing can be picked in the second view | TT "is the second view of the one window" (reads another technology; the pick and its payment stay) |
| Research put aside as its pill, then the table is opened and closed | TT "asked for from the top bar while the research stands aside", "put aside with a pick" |
| Research begins while the table is read; the table a second time after it | TT "a research that begins while the table is read" |
| PAX and official technologies, one printing of each card | TT "a technology that only PAX has", "in its newest printing" |
| StrictMode (effects run twice) | All of SB and the research tests of TT render in it |
| An observer has nothing marked as "yours" | TT "an observer has no technologies of their own" |
| An exploration or relic scene over the table; focus after Escape | TT "waits under a scene", "opened under such a scene", "closes with Escape" |
| Entry from every page | `game-shell/components/GameScreen/TopBar.test.tsx` "has four pages"; SB "leads to the technologies" |
| Names in the race, leaders on Players | No test: looks are judged by eye (user decision 2026-12-21). Shots `late6-objectives-1366`, `late6-players-2560` |
| Save and load, bots | No test: only display state in memory, no request changed |

### Technologies of the whole table

- One tree for research and reading (`TechTree.tsx`), a technology has the same place in both. During a research the heading has the switch "My research / Whole table".
- Every generic technology and the faction technologies of the seated players, plus anything else a player holds. Technologies of factions that are not in the game are left
  out, as in the old catalogue.
- On each: emblems of the owners at the edge of their colour; an exhausted copy is grey and struck through. A click shows the card and "Who has it".
- Opens from the top bar (so from Map, Objectives, Player and Players), from Objectives and from the search.
- `GeneralTechCatalog` is deleted. The components library shows the technology cards themselves. "Newest printing" is now one function, `newestPrintings` in
  `entities/lookup/tech.ts`, shared with the player editor.
- Small fixes: at 1366 a name in the race takes a second line instead of being cut; on Players the leaders fill the width of their compartment.

### Where the old facts and controls are now

| Old place | Fact or control | Now |
| --- | --- | --- |
| General, seats | Turn order, strategy card with initiative, played or not | Objectives, "First to N points": row order and the line under the name |
| General, seats | Active, next, passed | Same row, the word before the points |
| General, seats | Player colour, name, victory points | Same row: edge of the portrait, name, numeral (leader in the gold hexagon) |
| General, seats | Faction emblem | Portrait in the race; the emblem marks scored objectives and stands in the Players header |
| General | Unpicked strategy cards with trade goods | Objectives, "Strategy cards nobody holds" |
| General | Decks, discard piles, purged cards, a click shows the cards | Objectives, "Decks and discard piles" |
| General and Objectives | Laws in play (two lists) | Objectives, "Laws in play" (one list) |
| General | Technology catalogue with owners and exhausted copies | Technologies, "Whole table": the top bar, a button on Objectives, the search |
| Objectives | Victory track | The race: one track for each seat, a gold line after the winning space |
| Objectives | Stage I and II with progress and scorers, a click opens the card | Objectives, "Where the points come from" |
| Objectives | Hidden objectives | A "Face down" line for each |
| Objectives | Custodians, Imperial, relics, laws, notes, "can be lost" | Same panel, "Other points" |
| Objectives | Scored, ready, possible, can be lost; the note on possible points | The race: legend, "Possible" column, note |
| Objectives | Pips under each seat: how many objectives of a stage it scored | On the page, points instead of pips: the coloured band of each stage. The pips stay in the table under the map |
| Objectives | "One point from victory" | The race: accessible text and title of the points |
| General | Text of a technology, always in view | In its card: hover, focus or a click in the list |
| General | Picture of the unit on a unit upgrade | In its card, not on the tile |
| General | "Requires" in words | Symbols on the tile; "Prerequisites" in the card |
| General | Round number | Objectives, beside "First to N points"; on the map in the left column |
| (new) | Points per source for every seat; scored secrets as a count only | Same panel, the coloured bands |
| (new) | Points that no card explains | Same panel, "Score changed by hand" |

Player: seats in turn order with portraits and points, brown plates instead of the navy starfield, larger rules text at 1440p, sentence case. The Latin motto
is gone. Players: the same plates, portrait and victory points in the header (this page showed no points before).

Files outside the listed scope, needed for the look: `GameScreen/Seats.tsx` (exports `Face` and `Points`), `CardPool/`, `player/components/PlayerCardHeader/`,
`player/components/composition/PlayerCard.tsx`. `PlayerScoreSummary` is shared, so the area under the map (G) shows the new race too.

`scripts/ui_refactor_dev.mjs` (untracked) is the dev launcher of this branch, not part of the ticket.

### QA

- `npx tsc --noEmit -p tsconfig.app.json`: clean. `npx eslint src e2e`: clean. `npm run build`: passes.
- `npx vitest --run src`: 4539 of 4540 tests. The two `fx*Views` files fail to load (known, CRLF). `domains/battle/manoeuvres.test.ts` failed one test in the full run; the file is
  not touched here and passes alone, 27 of 27.
- `npx playwright test e2e/window-slots.e2e.ts e2e/tools.e2e.ts` on ports 8135 / 5335: 5 of 5.
- Selectors in `frontend/e2e/**`: searched, none pointed at the General page, so no spec changed. The tour has a "Technologies" step in the chapter about cards.
- Not run: the rest of the e2e specs, backend tests (no backend change).

### Attempt 2

- **Ledger:** a secret made public by Classified Document Leaks has its own line under "Other points", with its name and everyone who scored it. The name and the points come from
  the `PO_1` entries of `playerScoreBreakdowns` (`objectivesOutsideStages` in `objectivePoints.ts`). "Score changed by hand" keeps only what no source explains.
  Limit of the data: the backend puts such an objective in neither stage list, so its line has no progress of the other players. The race does show it as possible. Not changed here.
- **Order of players:** `getTurnOrder` is used on Players and in `Seats` (outside the picking of strategy cards). `docs/UI_DECISIONS.md` now names the pages and says that the
  tables under the map keep the seat order.
- **"One point from victory"** is back in the race as accessible text and title.
- **Focus:** a table opened under a covering scene takes the keyboard when that scene ends. When it was open before, the focus returns to the same technology (`useBlockingSceneOpen`).
- **Tests:** another technology is clicked and the payment is checked; the pick survives being put aside; the secret in hand uses the real field `knownUnscoredSecrets`; "Changed by PAX" on
  generic technologies and unit upgrades in the library and on a tile of the list; order on Players (`PlayersTab.test.tsx`).
- **Clean-up:** `RailLabel/` deleted; the dead `@container scoreboard` removed; `LevelState` not exported; `TopBar` selects single fields; one `LawList` for both lists of laws.
  `.lbl` in `RailParts.module.css` stays: `NeedsToFollow.tsx` uses it.
- **QA:** `tsc` clean, `eslint src e2e` clean, `npm run build` passes, `vitest --run src` 4548 of 4548 tests (the two `fx*Views` files still fail to load, known, CRLF).
  Playwright not run: no selector in `frontend/e2e/**` was touched. Servers stopped.
- Shots at 2560: `%TEMP%/opencode/t0880/techs/att2-objectives-2560.png`, `att2-players-2560.png`. The saved game has no leaked secret, so that line is proved by tests only.
- Backlog, not touched: negative points without a token in the race; deck search for a discarded agenda or relic; `eliminated` always false.

### Anti-vacuity

Each line was broken on purpose, the test failed, and the file was restored.

| Broken | Test that failed |
| --- | --- |
| Ledger without the objectives outside the stages | SB "names a scored secret", "leaves only the points without a source by hand" |
| Ledger also takes entries that are not scored | SB "names a scored secret" |
| No line for points changed by hand | SB "explains points changed by hand", "leaves only the points without a source by hand" |
| Ledger prints the secrets in hand | SB "tells of others' secret objectives only how many are scored" |
| Race without the winning score on the points | SB "says who is one point from victory" |
| Host of the table: the research window is not counted | TT "a research that begins while the table is read" |
| A click in the table clears the pick | TT "is the second view of the one window" |
| Putting the research aside clears the payment | TT "put aside with a pick" |
| Focus not taken after the covering scene; focus taken from the technology | TT "opened under such a scene"; TT "waits under a scene" |
| No PAX mark on the tile; none on the card | TT "marks the technologies changed by PAX"; `library/ComponentsLibrary.test.tsx` "marks the generic technologies" |
| Redirect of the old "general" page | `navigation/mainTabStore.test.ts` |
| Search lists only owned technologies | BS "opens the technologies on one that nobody has" |
| Players in the order of the data | `game-shell/components/PlayersTab.test.tsx` |

### Orchestrator

- 2026-12-24: the user accepted the technology list and both small fixes from the screenshots in the chat ("akceptuję"). Technologies of factions that are not in the game stay out of the list.
- Opus shot check: OK (`%TEMP%/opencode/t0880/techs/`: `late6-card-2560`, `research-table-2560`, `late6-search-1920`, `late6-objectives-1366`, `late6-objectives-2560`, `late6-players-2560`).
