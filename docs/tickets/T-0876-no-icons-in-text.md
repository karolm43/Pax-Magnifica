---
id: T-0876
title: No icons in text - remove small icons, emoji and arrows from labels, sentences and log lines
status: open
owner: builder
scope: mixed
created: 2026-12-23
---

## Goal

The game reads as clean text. No ship beside "Fleet pool", no coin before "Cost: 1 command token", no triangle inside a
warning, no arrow or star in a sentence. Icons stay on buttons and as game symbols beside a number.

## Context

- User decision 77 in `docs/plans/ui-refactor.md`. The user asked for the whole game, not only the two examples.
- **The rule**
  - Remove: an icon, emoji or pictogram inside or in front of a label, heading, sentence, description, list row or log line.
  - Stays on a control: buttons, tabs, menu items, chips that are clicked, drag grips, close / fold marks, the tick on a chosen option.
  - Stays as a game symbol: resources, influence, trade goods, commodities, technology colours, planet traits, unit sprites,
    faction emblems, tokens, cards, wormhole letters - when the symbol **is** the value or the object ("3" + trade good).
  - Stays: large art of an empty state, and the glyphs of map and battle effects.
  - A meaning carried only by the icon moves into words ("Speaker" for a crown, "Warning" is not needed when the sentence warns).
    Tone may stay as text colour. Do not put a dot, bar or other mark where the icon was.
  - An arrow between two values or places becomes a word: "from 3 to 2", "Jord to Mecatol Rex".
- Read-only audit, 2026-12-23 (heuristic): about 250 icons in text, about 380 on controls, about 40 values. Start with the
  central places, which cover most of it:

| Place | What |
|---|---|
| `map/components/FleetPoolWarning.tsx:65,85,112,155,173` | ship beside "Fleet pool", triangles in warnings |
| `game-shell/components/SecondaryDecisionModal.tsx:398,415` | the coin before the cost, the triangle before the reason |
| `game-shell/components/ActivityPanel/describeActivity.tsx:91-129` | `KIND_STYLE` and `ACTION_GLYPH`, drawn in `ActivityPanel.tsx:118` and `RecentActivity.tsx:104`; arrows at `:2048,2928` |
| `HistoryPanel.tsx:27-62` | an icon with every row |
| `FactionBriefing.tsx:14-19,124` | icons in section headings |
| `AchievementCard.tsx:94-150,178` | icon beside the tag; a badge that is the medal itself stays |
| `scoreSources.tsx` | icon beside every points row |
| `EmpireDock.tsx:24-28,70`, `GameStatePanel.tsx:1005-1017`, `ChronicleBook.tsx:44,92` | row icons |
| `Construction.tsx:143`, `Diplomacy.tsx:47,174`, `Warfare.tsx:120` | icon before "Click a highlighted ..." (only the icon goes; these windows do not change otherwise) |
| `InvasionPlanetCard.tsx:168,177,182`, `BattleSummary.tsx:106,110,115` | icon beside a word; keep a symbol only where it stands alone with its number |
| `TechnologyOverlay.tsx:1148,1154`, `ThundersEdgeOverlay.tsx:51` | icon before a sentence |

- CSS pictograms in `content:`: `MoveRouteBox.module.css:177`, `ScoreTracker.module.css:127`, `SheetUnit.module.css:249`,
  `PlayerDeck.module.css:129`, `SeatRow.module.css:138`. Crowns in `room/SeatBoard.tsx:213,267` and `room/milty/PositionsTab.tsx:53`;
  `SeatBoard.test.tsx:36,102` asserts the crown and changes with it.
- Emoji: `PlayerEditorModal.tsx:81-83` (lock, tick, arrow in help text and labels), `GameMapPage.tsx:167` (page title).
  `entities/data/agendas.ts` has 19 emoji fields (`forEmoji`, `againstEmoji`) that nothing reads: delete them and their types
  (`entities/data/types.ts:1552-1553`) after checking that the file is not generated.
- Backend text with arrows: `src/core/offer_inputs.py:366`, `src/core/hooks/card_labels.py:78,95`,
  `src/core/hooks/card_previews.py:32,43,63,71,82`, `src/core/hooks/factions/ralnel.py:327`. Labels only: ids and option values stay.
- `cardLore.ts` and `paxLore.ts` belong to the user and are not touched.

## Steps

1. Central places from the table, then a pass folder by folder over `frontend/src`. Unsure cases: apply the rule, list them in
   `## Result` for the user. Fix the spacing where an icon left a gap or an empty column; no other change of look.
2. Backend labels in the four files above, with their tests (`tests/test_card_labels.py` and the flow tests that name them).
3. `+frontend/src/styles/noPictograms.test.ts` - fails on emoji and pictograms in rendered strings, JSX text and CSS `content:` in
   `frontend/src`; comments, tests and dev pages are skipped; controls that keep a glyph are a short list with a reason.
4. `frontend/src/ds/STYLE.md` - the rule above in a few lines.
5. Shots at 2560x1440 of Activity, a secondary ability, the fleet pool warning, the faction briefing and the score rows.

## Done when

- No icon or emoji stands inside or before text in the places above or in any other game window, by the rule.
- Buttons, values with a game symbol and unit / faction art look as before.
- Every removed icon with a meaning of its own has its meaning in words, also for a screen reader.
- The new guard passes, and fails when an emoji is put into a label.

## QA

```bash
uv run pytest -q tests/test_card_labels.py tests/test_components.py tests/test_activity.py tests/factions/test_ralnel.py
uv run ruff check src/core
uv run mypy src/core
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src
npx vitest --run src
npm run build
```

## Out of scope

- Main menu, dev pages, `frontend/trailer/`, card texts from `assets/`, lore files.
- New icons, new layout, and the windows T-0877, T-0866 and T-0878 rebuild (only their icons in text go here).

### Orchestrator note at the start (2026-12-24)

- Files with uncommitted designer work in the `ui-refactor` worktree are NOT edited here, so that merging `main` stays clean. Their icons in text are listed in
  `## Result` and removed in T-0877 / T-0878: `domains/battle/{BattleFleet,BattleOverlay}.tsx`, `BottomHandDock/BottomHandDock.tsx`, `GameScreen/{ScreenMenu,TopBar}.tsx`,
  `TacticalActionWindow/{TacticalActionPanel,TacticalActionWindow}.tsx`, `invasion/InvasionPanelBody.tsx`, `production/{IntegratedEconomy,ProductionOverlay,ProductionPanelBody}.tsx`,
  `technology/TechnologyOverlay.tsx`, `ds/FullscreenWindow`, `pages/GameMapPage.tsx`, their CSS and `GameScreen/gameScreen.css`. If the guard hits one of them, it gets a temporary
  exception that names the ticket.
- `agendas.ts` has 33 emoji lines today, not 19 fields. The arrows of `describeActivity.tsx` moved; search for them.
