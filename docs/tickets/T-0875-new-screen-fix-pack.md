---
id: T-0875
title: New screen fix pack - activate hint, planet glow, spent legendary ability, planet click, token pile, chat corner, Reactions
status: done
owner: builder
scope: mixed
created: 2026-12-23
---

## Goal

Eleven things found while playing the new screen. After "Activate system" the board says what to do next. In an
undefended invasion the planets you can land on glow. A used legendary planet ability is clearly grey and says "Exhausted".
A plain click on a planet card shows its information; only Shift + click moves the map to it. In a pile of command tokens
the upper token really covers the lower one, so the faction emblems no longer lie on top of each other. The chat button has the
corner and opens upwards, the Reactions button looks clickable, and the tutorial bubble no longer lies over the other pages. Three things the old
screen showed openly are back: the best use of your planets, whose move it is with the player list folded, and the log on every page.

## Context

- User decisions 72-76, 88, 89 and 92 in `docs/plans/ui-refactor.md`. No game rule changes: everything here is display.
- **Activate hint.** `GameScreen/Wheel.tsx:56` only toggles `activateMode`; the text "Now click a system on the map to
  activate it" (`useTurnActions.ts:195`) shows only while the button is hovered or focused (`Wheel.tsx:75`). The user does not
  want the whole map highlighted, only a line of text. Escape does not leave `activateMode` today.
- **Planet glow (root cause found by reading the code, not yet seen in a browser).** `InvasionPanelBody.tsx:566` passes
  `hue={attacker?.rgb}`, and `usePlayerLook` (`invasionUi.tsx`) returns bare components ("148 163 184"). `MapTile.module.css:427`
  uses `--pick-hue` as a whole colour (`border: 8px solid var(--pick-hue, ...)`, `color-mix`), so the declarations are invalid
  and no ring is drawn. `MovementStepPanel.tsx:159` does it right: `rgb(${...rgb})`. The first unit type is armed by itself
  (`InvasionPanelBody.tsx:361-364`), so the glow should be there as soon as the step opens.
- **Legendary ability.** `src/api/web_players.py:555` always sends `"exhaustedPlanetAbilities": []`. The real state is
  `player.exhausted_legendaries` (`src/core/game_state.py:949`), already used for `legendaryAbilities[].exhausted` at `:616`.
  The client reads the empty field in `BottomHandDock.tsx:199`, `PlayerCardPlanetsArea.tsx:34,61` and through them `PlanetCard`.
  - Even with data the grey is weak (`PlanetAbilityCard.module.css:29-58`) and the texts say nothing: `PlanetAbilityDetailsCard`
    gets no state, nor do `PlanetLegendary` (`shared/ui/PlanetCard/PlanetCardCore.tsx:347`) and `LegendaryAbility`
    (`map/components/SystemDossier/PlanetBand.tsx:93`).
  - The ability is exhausted independently of its planet (`src/core/legendary_planets.py`): never derive one from the other.
- **Planet click.** `player/components/PlanetCard/PlanetCard.tsx:147-154` toggles the information popover **and** calls
  `setScrollToPlanetId`; the legendary wrapper repeats the call at `:238`. Shift does nothing. In pick mode (`onPick`, payments)
  a click only picks: keep that, Shift included.
- **Token pile.** `map/components/FleetTokenStackBase.tsx` places tokens in `.token { position: absolute }` without a stacking
  context, while the emblem in `CommandCounter.tsx` has `zIndex: 1`: all emblems paint above all triangles. One
  `isolation: isolate` on `.token` in `FleetTokenStackBase.module.css` should be enough. `CommandCounterStack.tsx` gives every
  token its own z-index and is fine. The oversized tokens of the top bar belong to T-0877.
- **Chat.** On the map the launcher stands to the right of the own strategy card and the card has the corner (`GameScreen/gameScreen.css:49-54,142-143`,
  `GameScreen/MyCard.module.css`, `domains/chat/ChatPanel.module.css`). They change places. On the other pages the launcher hangs away from the corner, although no card
  is there. The open chat covers the lower part of "What now?" in the player list.
- **Reactions.** `TurnControls/ReactionSettings.tsx` in the wheel cell `.prefs` (`GameScreen/Wheel.module.css`) is always clickable, but has the same dark rim as a blocked
  cell. Gold on the wheel means "you can do this in your turn now", so it must not be gold by default. `data-on` marks a declared pass.
- **Tutorial bubble.** The guide "Your first tactical action" (`domains/tutorial/guides/tacticalAction.ts`, drawn by `domains/tutorial/TutorialTour.tsx`) stays on top of
  Objectives, General, Player and Players and hides their content.
- **Back from the old screen** (audit of T-0867 against its parent, checked in the code)
  - The old `ResourceBar` showed the "optimal" resources and influence (each planet counted for its better value) and the flexible ones. The new bar has
    them only in a tooltip (`GameScreen/TopBar.tsx`, `Stores`; the numbers come from `usePlanetEconomics`).
  - `GameScreen/TableStatus.tsx` (whose move, and why) is inside the player list: folded (`GameScreen/Seats.tsx`, `EdgeTab`), it is gone. On the other pages it is not shown either.
  - "Full log" in the menu first opens the map (`GameScreen/ScreenMenu.tsx`, `showFullLog`), because `FullLog` is drawn by `GameScreen.tsx`, on the map only.
- Paths without a prefix are under `frontend/src/domains/game-shell/components/` or `frontend/src/domains/`.

## Steps

1. `src/api/web_players.py` - send `exhausted_legendaries` limited to the planets the player controls; case in
   `tests/test_web_data.py`: ability exhausted with a ready planet, and the other way round.
2. `PlanetAbilityCard`, `PlanetAbilityDetailsCard`, `PlanetLegendary` and `PlanetBand` - a spent ability is grey with its icon fully
   desaturated and the word "Exhausted" in every description. The dossier and map tooltip find the state through the
   planet's controller. One shared way to read the state, not four.
3. `InvasionPanelBody.tsx` - pass a full colour. Test the value handed to `useMapPick`; the current mock drops `hue`.
4. `PlanetCard.tsx` - plain click = information only; Shift + click = move the map, without opening the popover. The legendary
   wrapper follows the same rule, and its ability tab opens only the ability. Tests in `+frontend/src/domains/player/components/PlanetCard/PlanetCard.test.tsx`.
5. `FleetTokenStackBase.module.css` - the stacking fix above, also for Armada and Mahact tokens in the pile.
6. `+frontend/src/domains/game-shell/components/GameScreen/ActivatePrompt.tsx` (+ test) - while `activateMode` is on, a short line
   over the board, bottom centre just above the hand: "Click a system on the map" and a Cancel button. It stays until a system
   is confirmed or the player cancels, hides while the activation bubble is open, never blocks clicks on the map except on
   Cancel, and is a `role="status"`. Escape cancels too (`useEscapeLayer`, `ESCAPE_PRIORITY.hud`). Existing ds tokens only.
7. `GameScreen/gameScreen.css` and the chat / own card styles - launcher in the corner, card beside it, the panel opens above both and never over
   "What now?" or the hand, with one and with two strategy cards, on low screens and over the player areas. In the corner on every page.
8. `GameScreen/Wheel.module.css` - Reactions has a bright silver rim and bright text at all times; the rim turns gold only while a pass is declared in
   advance (`data-on`). Tokens from the ds only.
9. `domains/tutorial/` - a guide that belongs to the map is not shown on another page and is back, at the same step, on the map.
10. `GameScreen/TopBar.tsx` - the optimal value beside resources and influence, small and quiet, left out when it equals the main number. The axis of the bar stays
    on the axis of the board (decision 33), also at 1366x768 and at a large UI scale.
11. `GameScreen/{Seats,TableStatus}.tsx`, `GameScreen/TopBar.tsx` - whose move it is stays visible with the list folded and on the other pages, with "Your move" clearly told apart.
12. `GameScreen/{ScreenMenu,Log,GameScreen}.tsx`, `pages/GameMapPage.tsx` - the full log opens over the page the player is on; key L does the same.
13. Look at all of it in the running game (own ports, not 8000 / 5173) and write in `## Result` what was seen. If the planets
   still do not glow, step 3 was not the whole cause: find the rest before closing.

## Done when

- After Activate the line is visible with the pointer anywhere, and goes away on activation, Cancel and Escape.
- In an undefended invasion every legal planet has a visible ring in the player's colour as soon as the step opens; a planet
  blocked by the Custodians has none.
- A used legendary ability is grey on the planet card and reads "Exhausted" in its description, the planet details and the
  system dossier, for own and other players' planets; it returns to normal when it is readied.
- Click and Shift + click on a planet card behave as described; paying with planets is unchanged.
- The chat button is in the corner on every page, opens upwards, and covers neither the card, "What now?" nor the hand.
- Reactions is told apart from a blocked cell at a glance; it is gold only with a declared pass.
- No tutorial bubble of the map lies over another page.
- The optimal resources and influence are readable without hovering.
- "Your move" or the name of the acting player is visible with the list folded and on every page.
- Opening the full log does not change the page.
- In a pile of 2 to 8 tokens only the top emblem is whole; the lower ones show just the uncovered strip.

## QA

```bash
uv run pytest -q tests/test_web_data.py tests/test_legendary_planets.py
uv run ruff check src/api/web_players.py tests/test_web_data.py
uv run mypy src/api/web_players.py tests/test_web_data.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/invasion src/domains/player src/domains/map src/domains/cards src/domains/chat src/domains/tutorial src/domains/game-shell src/shared/ui/PlanetCard
npx vitest --run src/domains/invasion src/domains/player src/domains/map src/domains/cards src/domains/chat src/domains/tutorial src/domains/game-shell src/shared/ui src/styles
npx playwright test e2e/tactical-flow.e2e.ts e2e/window-slots.e2e.ts
```

## Out of scope

- The look of the landing window, battle and production, and the tokens of the top bar (T-0877).
- Icons in text (T-0876). `useTurnActions.ts`, `expeditionButton.ts` and `ExpeditionModal.tsx` (T-0874, may run beside this one).
- Picking and flying ships (T-0879). The end of an action and of the turn, with the line about
  skipped steps (T-0881). The sound settings stay in the menu.

## Result

All eleven fixes are in. Paths without a prefix are under `frontend/src/`; `GS/` = `domains/game-shell/components/GameScreen/`.

1. `src/api/web_players.py` - `exhaustedPlanetAbilities` now carries `exhausted_legendaries` of the planets the player controls.
2. `hooks/usePlanetAbilityExhausted.ts` (new) is the one reader; used by `PlanetAbilityCard`, `PlanetAbilityDetailsCard`,
   `PlanetCardCore` and `PlanetBand`. The prop that was threaded through the player areas is gone (`BottomHandDock`,
   `PlayerCardPlanetsArea`, `PlayerCardDeck`, `PlayerDeckRow`, `PlayerCardSidebar`, `TablePanels`, `PlanetCard`).
3. `domains/invasion/InvasionPanelBody.tsx` - a full `rgb(...)` through the existing `playerRgb`.
4. `domains/player/components/PlanetCard/PlanetCard.tsx` - click = information, Shift + click = map, picking only picks.
5. `domains/map/components/FleetTokenStackBase.module.css` - `isolation: isolate` on each token.
6. `GS/ActivatePrompt.tsx` + css (new), mounted in `GS/GameScreen.tsx`.
7. `GS/gameScreen.css`, `GS/MyCard.module.css` - chat button in the corner, card beside it, panel above both.
8. `GS/Wheel.module.css` - silver rim; gold only with a declared pass ("Only mine" is not a pass and stays silver).
9. `domains/tutorial/` - `guides/types.ts` (`anyPage`), eight guides whose windows open on any page, `guides/useLiveGuide.ts`,
   `MilestoneTips.tsx`. A map guide waits at its step while another page is open.
10. `GS/TopBar.tsx` + css - "best 7", or "(7)" on a narrow bar.
11. `GS/{Seats,TableStatus,TopBar}.tsx` + css - the status plate beside the folded tab and beside the chat button on other pages.
12. `GS/{ScreenMenu,Log}.tsx`, `pages/GameMapPage.tsx`, `hooks/useKeyboardShortcuts.ts` - full log and L on every page.

Tests: `tests/test_web_data.py`; new `PlanetCard.test.tsx`, `PlanetBand.test.tsx`, `ActivatePrompt.test.tsx`, `Seats.test.tsx`,
`TopBar.test.tsx`; extended `InvasionPanelBody`, `MilestoneTips`, `ScreenMenu` and `useKeyboardShortcuts` tests.
Outside the listed files, needed for steps 2, 4 and 12: `hooks/usePlanetAbilityExhausted.ts`, `hooks/useKeyboardShortcuts.ts`,
a comment in `hooks/useScrollToPlanet.ts`, and the callers of the removed prop.

### QA

- `pytest tests/test_web_data.py tests/test_legendary_planets.py`: 144 passed. `ruff`: no issues. `mypy`: no issues in 2 files.
- `tsc`: no errors. `eslint` (ticket folders + `src/hooks`): clean.
- `vitest` (ticket folders + `src/hooks`): 263 files, 1884 tests passed.
- `playwright` `tactical-flow` + `window-slots`: 3 passed.
- These ran on the shared tree, with the uncommitted T-0881 changes in it.

### Seen in the browser

Ports 8137 / 5337: 8110 / 5283 were held by a server of another worktree (`pax-game-screen-proto`), left running.
Shots are in `fuzz_reports/T-0875/`, each as `-1366.png` and `-1920.png` unless noted.

- `hint-line`, `hint-line-confirm`: the line shows after Activate, goes on Escape and steps aside for the bubble.
- `planet-glow`: all three planets of an undefended system have a red ring (Sol plays red). Step 3 was the whole cause.
- `spent-ability-hand`, `spent-ability-details`: Mallice is ready, its ability grey and "Exhausted".
- `token-pile.png` (5x close-up): piles of 8 and 2; only the top emblem is whole.
- `chat-closed-1card`, `chat-closed-2cards`, `chat-open-1card`, `chat-open-2cards`, `chat-open-other-page`: no overlap with
  the cards, "What now?" or the hand. Over the map the open panel covers part of the board and, at 1366, touches the map tools.
- `reactions-off`, `reactions-pass`: silver, then gold with "Passing 1".
- `top-bar`, `scale-100`, `scale-150`: the tokens are within 0.01 px of the screen's axis at both sizes and scales.
- `folded-list`, `folded-list-your-move`, `page-objectives`, `page-general`, `page-players`, `page-objectives-your-move`,
  `page-players-scale-100`, `page-players-scale-150`.
- `guide-map`, `guide-other-page`: no bubble on Objectives, General, Player or Players; the same step again on the map.
- `full-log-other-page`: L opens the log over Players.

`guide-other-page`, `page-*` (without `scale`) and `full-log-other-page` predate the last tweak, which puts the plate's two lines side by side.
"Your move" was seen with a stubbed `/network/me` answer. A local game names the player instead (existing, tested rule).

### Not looked at in the browser

- The system dossier and the planet details with a spent ability, and other players' planets: unit tests only.
- A planet blocked by the Custodians: that filter was not changed.
- Armada and Mahact tokens in a pile (they share the changed `.token` rule).
- Steps 5, 7 and 8 are CSS only: checked by eye, no unit test, so no anti-vacuity run.

### Anti-vacuity

Each production change was undone by hand edit, its test run, and the file put back:

| Step | Test | Failure without the change |
|---|---|---|
| 1 | `test_web_data_legendary_ability_exhausts_apart_from_its_planet` | `assert [] == ['mallice']` |
| 2 | `PlanetBand` "says Exhausted for a spent ability", `PlanetCard` "reads Exhausted in its own card" / "in the planet's details" | `Unable to find an element with the text: Exhausted` / title `/: exhausted$/` |
| 3 | `InvasionPanelBody` "simple invasion: map clicks stage +1 each" | `expected '240 6 6' to match /^rgb\(...\)$/` |
| 4 | `PlanetCard` "a click opens the information...", "Shift + click moves the map..." | `expected 'jord' to be null`; popover found, expected null |
| 6 | `ActivatePrompt` Escape and confirmation-bubble cases | 2 failed of 3 |
| 9 | `MilestoneTips` "a guide of the map waits while another page is open" | `expected <div role="dialog"> to be null` |
| 10 | `TopBar` "shows the best use of the planets" | `toHaveTextContent` failed |
| 11 | `TopBar` "says whose move it is on every page but the map" | `Unable to find an element with the text: Your move` |
| 11 | `Seats` "whose move it is stays in sight" | `not.toContainElement` failed |
| 12 | `ScreenMenu` "opens the full log without leaving the page" | `expected { tab: 'map', nonce: 1 } to be null` |
| 12 | `useKeyboardShortcuts` "behind another page only L works" | `expected "spy" to be called 1 times, but got 0 times` |

Restored: 75 backend tests and 63 tests in the 9 frontend files passed.

### Open questions

None. The backend needs a restart to send the spent abilities.

### Attempt 2

Desktop only (user decision 2026-12-23): no phone work, checks or shots.

1. `GS/TableStatus.tsx` - a floated plate with nothing to say renders nothing. Tested with the real component, `tab` and `page`.
2. `GS/gameScreen.css` - the open chat stands right of the map tools and follows them to the edge when the list is folded.
3. `GS/ActivatePrompt.tsx` - not rendered on another page. `activateMode` did survive the end of the turn, a phase change and an
   activation by a dragged token. The mode is now cleared as soon as `canActivate` is false, when the seat at the desk changes
   (local game) and when the screen unmounts, so the map also stops taking clicks for it.
4. `domains/invasion/invasionUi.tsx` - `usePlayerLook` also gives the colour as a whole CSS value (`css`), and `InvasionPanelBody`
   passes `attacker?.css`. A literal `rgb(...)` there would have raised the raw colour baseline. The test expects the attacker's colour.
5. `TurnControls/ReactionSettings.tsx` - `data-pass` only for a declared pass; `GS/Wheel.module.css` selects it.
6. `Seats` and `TopBar` tests assert the `float` that is passed.

"best 7" / "(7)" in `TopBar.tsx`, keyboard access of planet cards and the context re-renders were left as they are.

QA:

- `pytest` 144 passed; `ruff`, `mypy`, `tsc`, `eslint` clean; `vitest` 263 files, 1893 tests passed.
- `playwright` `tactical-flow` + `window-slots`: the first run failed in `tactical-flow` with a backend 500, `NameError: name
  'movement' is not defined`. `src/core/activity.py` (T-0881) was saved during that run and has the import now. Rerun: 3 passed.

Browser (ports 8137 / 5337), each at 1366x768 and 1920x1080:

- Chat, 16 layouts (two sizes, UI scale 100 and 150, one and two cards, list open and folded): the panel overlaps none of the map
  tools, players' list, its tab, cards, hand, wheel, log or top bar; 10 to 19 px from the tools. It still covers part of the board.
  `chat-open-{1card,2cards}[-folded][-scale-150]`.
- `page-objectives-nobody`: no plate (the answer of `/web-data` was stubbed with no `waitReasons`).
- Activate, then the turn passes to Hacan and back: the line goes and does not return.
- `reactions-off`, `reactions-pass`: silver with nothing set and with "Only mine", gold with a pass.
- `planet-glow`: three rings, `rgb(240 6 6)`. Also retaken: `page-objectives`, `page-general`, `page-players`, `full-log-other-page`.
- The remaining shots are from attempt 1. `scale-*` show the closed chat only and are still valid.

Anti-vacuity (undone by hand, run, put back):

| Point | Undone | Failure |
|---|---|---|
| 1 | the early `return null` | `TableStatus` "a plate of its own (tab)" and "(page)": `expected <div class="_status..."> to be null` |
| 2 | - | CSS only, no unit test; measured in the browser |
| 3 | `!onMap` | `ActivatePrompt` "is not there on another page": prompt found, expected null |
| 3 | the `canActivate` effect | "the mode ends when the turn is over / the phase is over / a dragged token activated a system": 3 failed |
| 3 | the seat effect | "does not pass to the next player of a local game": prompt found, expected null |
| 4 | `css` back to `rgb` | `InvasionPanelBody`: `expected '240 6 6' to be 'rgb(240 6 6)'` |
| 5 | `data-pass` removed | `ReactionSettings` "the button carries data-pass": `toHaveAttribute("data-pass")` failed |
| 5 | `data-pass` set like `data-on` | the same test: `not.toHaveAttribute("data-pass")` failed for "Only mine" |
| 6 | `float` not passed | `Seats` and `TopBar`: `toHaveAttribute("data-float", "tab" / "page")` failed |

Restored: 6 files, 50 tests passed.

### Attempt 3

- `domains/map/useCanActivateSystem.ts` - the one rule is split: `hasActivationLeft` (action phase, own turn, action left, not
  passed, no active system) and, on top of it, `canActivateNow` (no pending window; same answers as before). The hook also returns
  `activationOver`: the chance is gone, not just held up by a window or by missing data.
- `GS/ActivatePrompt.tsx` - clears `activateMode` only on `activationOver`. While a window is pending or data is missing the line
  (and its Escape) is off and the mode stays on. A click on the map meanwhile is refused by the existing `canActivate` check in
  `MapTile` (unchanged). The seat effect also took a desk without data for a seat change; it no longer does.
- Tests: only hidden with a window open, game state missing, desk missing; mode ends on turn, phase, dragged token, passed,
  no action left, next local player, unmount.

QA: `tsc` clean; `eslint` on the three files clean; `vitest` `src/domains/map` + `src/domains/game-shell`: 172 files, 1244 tests
passed. An earlier run had one failure in `TurnControls.test.tsx` ("a turn ended by force...", T-0881); it passed after T-0881
saved `useTurnActions.ts` and `expeditionButton.ts`. No Playwright and no new shots, as asked.

Anti-vacuity (undone by hand, run, put back; `ActivatePrompt.test.tsx`):

| Undone | Failure |
|---|---|
| clear on every false `canActivate` | "only hides while a timing window is open / the game state is missing / the desk is missing": `expected false to be true` (mode) |
| missing desk counts as a seat change | "only hides while the desk is missing": `expected false to be true` |
| line not hidden by `canActivate` | the same three: prompt found, expected null |
| unmount effect | "the mode ends with the screen": `expected true to be false` |

Restored: 14 passed.

### Orchestrator check

- Opus shot check: OK after rework 1 (`fuzz_reports/T-0875/`: hint-line, planet-glow, chat-open-2cards, folded-list-your-move, spent-ability-details, page-objectives-nobody, reactions-off, token-pile, top-bar). In round 1 the open chat covered half of a map tool. Not yet judged by the user in the running game.
- QA after rework 1: pytest 144, vitest 286 files / 2232 tests, ruff, mypy, tsc and eslint clean. Attempt 3 (two frontend files): tsc, eslint and vitest for map and game-shell run by the builder. Playwright by the builder only (3 of 3); the orchestrator runs it together with T-0881.
- Reviews (Muse Ember 1.1): round 1 one APPROVE and one CHANGES_REQUESTED (empty plate), round 2 the other way round (a timing window cancelled the choice of a system; the approving reviewer missed it), Attempt 3 APPROVE.
- "best 7" on the top bar was not understood by the user; it is redone in T-0877.
- The backend needs a restart (`exhaustedPlanetAbilities`).
