---
id: T-0929
title: The explorer draws and sees every exploration card, and no thin red strip in the invasion before it
status: open
owner: builder
scope: mixed
created: 2026-12-25
---

## Goal

After a landing the exploration window opens for the explorer every time: a Draw button for each planet, the drawn card stays open to read with what became of it, then the next planet, then one button to close. During an invasion in the action panel no empty red strip shows before it.

## Context

- The user (2026-12-25, own game, the Crimson Rebellion): "w tactical action przy invade jest jakiś czerwony cienki pasek przed eksploracją" and "gracz widzi tylko powiadomienie, a nie ma opcji draw, jak są 2 planety to tylko 1 widać, ale chcę żeby było widać co dobierał, jest okno od tego albo przynajmniej było".
- **It replaces one earlier decision**: T-0906 step 7 and `docs/plans/notices-and-decisions.md` ("Exploration window of the explorer: only when there is something to choose"). A card without a choice still resolves without a second click; the draw and the closing are the player's clicks again.
- Read from a copy of the save (`C:\Users\Karol\AppData\Local\Temp\opencode\ravin\game-20261225-114006.db`, table `snapshots`):
  - 90 to 91: two planets in 302, the player pressed Draw for Corneeq; that one commit drew and resolved both cards and closed the window. Only one of the two reached the notice.
  - 127: Atlas alone; the card was drawn, resolved and closed inside `invasion:next`, the window never opened.
  - 89 and 126 are the invasions just before, for the red strip.
- `src/core/exploration.py`: `draws_itself` (1259), `_auto` (1275), `_only_option` (1212), `_finish_when_empty` (1297), `step_settle` (1805). Window: `frontend/src/domains/exploration/ExplorationOverlay.tsx`; it lists resolved cards as one line in `log`, without the card.
- Red strip, not reproduced yet: probably a panel in the colour of the player whose content is empty while the invasion advances by itself (`frontend/src/domains/invasion/InvasionPanelBody.tsx`, `frontend/src/domains/game-shell/components/TacticalActionWindow/`). A simple landing is in the action panel (T-0857).

## Steps

1. Reproduce both in the browser on the snapshots above; the cause of the strip goes into `## Result` before the fix.
2. `src/core/exploration.py`: for a human explorer the engine neither draws nor closes by itself, also with one planet, one trait or the last frontier token. A drawn card with nothing to choose resolves at once as today. Bots, and a seat covered by a bot, go on as today, without a click.
   - Everything that waits for the end of the exploration (offers, capacity check, the end of the invasion, the step after it) waits for the close, and nothing can be left hanging: a save, an undo, a player who leaves, a network game with nobody else to act.
   - An open exploration from an old save goes on.
3. The window: each planet with its Draw button (deck names when there are several); after a draw the whole card (`CardFace`) and one line on what happened ("Attached to Atlas", "Kept: Hazardous Relic Fragment"); the cards already resolved in this exploration stay visible as cards, not only as a line. Then Draw for the next planet, at the end one button "Done".
   The explorer gets no notice about the same cards.
4. The strip: nothing is drawn while the panel has nothing to say.
5. `docs/plans/notices-and-decisions.md` (table) and `docs/UI_DECISIONS.md` (g): the new rule with date. `docs/rules/R46.md` if it describes the automatic draw.
6. Tests: one planet, two planets, two traits, Distant Suns, a frontier token, several tokens, a card with production (Freelancers), a card with a choice, a bot explorer, a seat taken over by a bot in the middle, save and load in the middle, undo; the window in vitest; a flow through the API from the landing to the end of the turn.

## Done when

- One planet: Draw, the card is open to read, Done. Two planets: two draws, both cards visible, one Done.
- A bot explores without waiting for anybody; no game stops on an exploration.
- No strip and no empty panel between the landing and the exploration, in the state of the snapshots 89 and 126.
- The user accepts it in the running game. `## Result` has `### Anti-vacuity`.

## QA

```bash
uv run pytest -q -n 4 tests/test_exploration.py tests/test_invasion.py tests/test_bot_seat.py tests/test_activity.py tests/factions
uv run ruff check src tests
uv run mypy src tests
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/exploration src/domains/invasion src/domains/game-shell/components/TacticalActionWindow
npx vitest --run src/domains/exploration src/domains/invasion src/domains/game-shell/components/TacticalActionWindow
npm run e2e -- tactical-flow.e2e.ts
```

## Out of scope

- The notice and Activity for the other players (T-0926), their look (T-0909), the scene of a gained relic.
- What the cards do.
