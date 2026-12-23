---
id: T-0875
title: New screen fix pack - activate hint, planet glow, spent legendary ability, planet click, token pile, chat corner, Reactions
status: open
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
