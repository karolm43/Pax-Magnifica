---
id: T-0877
title: Big scenes with the same hand everywhere - battle, invasion, large production, quick landing, and a top bar that reads at a glance
status: open
owner: designer
scope: frontend
created: 2026-12-23
---

## Goal

Battle, invasion and production are large scenes of one family. Above them stands the same top bar as everywhere, over their
lower edge lies the same hand as on the map, in the same size and place. Production is a big screen again instead of a
squeezed column. The small landing window of an undefended invasion looks like it belongs to the new screen, and the command
tokens in the top bar are even and fit, and the best use of the ready planets is the number that catches the eye there.

## Context

- User decisions 78-81 in `docs/plans/ui-refactor.md`. Style D as in the merged game screen; the user judges the running game
  before tests and reviews. Battle and invasion keep their graphics and the arrangement of their boxes (decision 10).
- **Hand.** Same component everywhere, but `[data-keeps-hand]` stretches it to the full width and hides the player's name
  (`BottomHandDock.module.css:48-68`, T-0784); on the map its width comes from `GameScreen/gameScreen.css:69`. The user wants no
  difference at all between the map and a scene.
- **Scene down to the lower edge.** Battle and invasion end above the hand now (`BattleOverlay.module.css:22`,
  `InvasionOverlay.module.css:21,33`, shell `ds/FullscreenWindow.module.css:31`). The board of the scene is to fill the screen below
  the top bar; the hand may cover its bottom. What must be read or clicked stays clear of the hand, also when the hand is
  unfolded, so `--hand-dock-clear` moves from the frame to the content. This replaces "the stage ends cleanly above the dock".
- **Production.** One body, `production/ProductionPanelBody.tsx`, lives in the right column during a tactical action
  (`TacticalActionPanel.tsx:363`, `TacticalActionWindow.tsx:129-140`) and in `ActionPanelFrame` for a production granted by a card
  (`ProductionOverlay.tsx`). It was a scene before T-0641: commits `92954186` and `da247c87` show the old one. Use that as a reference for
  size, not for look.
  - The user: not necessarily full screen, the rest of the UI stays visible as in battle, but it takes almost the whole screen.
  - Backdrop: `assets/extra/production_bg_old.jpg` (a shipyard, 3588x1184, tracked, used by nothing today).
  - Payment: planets are exhausted from the planet cards in the hand and in the window, so the hand must stay usable (`KEEPS_HAND`).
    `IntegratedEconomy.tsx:117` also takes planets from the map: keep an easy way to look at the map and come back.
  - Keep: one finish control, no extra click (`frontend/e2e/flowBudget.json`), seat gates, granted production during a battle below the battle
    (`ProductionOverlay.grantLayer.test.tsx`: dock > battle > grant), the return pill, Trade Convoys, tutorial targets.
- **Quick landing** (nobody defends): `invasion/InvasionPanelBody.tsx` in the right column. It stays a small window there, because the
  planets are clicked on the map (T-0862). The user calls it ugly and wants it rebuilt: units to land, what goes where, take one
  back, one `Land N units`. The glow of the planets is repaired in T-0875.
- **Command tokens in the top bar** (`GameScreen/TopBar.tsx` `Tokens`, `TopBar.module.css` `.tokens`): the user finds them sometimes too large and
  uneven. On the user's shot the Fleet triangle is cut off at the bottom with its label lost under a window, and it sits lower than
  the other two. Find the state and size where this happens. The axis of the bar stays the axis of the board (decision 33), and
  dragging a tactic token keeps working.
- **Best use of the planets in the top bar** (merged from T-0883; user decision 95): "best is the most important, so make it more
  visible, but show the max too; let us try to fit it into the top bar, readable". The user could not read "best 7" and "(7)" of T-0875.
  - A planet is exhausted once, for resources or for influence. The numbers of `usePlanetEconomics`: `optimal` = every planet pays the
    value it is better at; `flex` = planets with two equal values, in neither `optimal` number; `total.current...` = all ready planets
    pay for one kind, the maximum; `total.total...` counts exhausted planets too. `flexSpendOnly` (Xxcha): one number, no best.
  - Example: Jord 4/2, Lisis 2/2, Luthien VI 3/1, Mallice 0/3, all ready: best 7 resources and 3 influence, 2 of either kind,
    maximum 9 resources or 8 influence.
  - The best is large, the maximum smaller beside it with a word or mark that explains itself, no bare brackets. The value of either
    kind is on the bar if it reads at a glance, otherwise in the tip; the total with exhausted planets is in the tip. Tip and
    `aria-label` say in plain words what each number means. Best equal to the maximum: one number.
  - Code: `Stores` and `Stat` in `GameScreen/TopBar.tsx`. The bar has container steps at 2100, 1880, 1580 and 1180 px.
- Hard limits: `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md`, layers only from `frontend/src/styles/zIndexVariables.css`, 12 px floor, ARIA-role tests,
  no icons in text (T-0876), no backend or request changes.
- **Reaction windows** above the hand (`BottomHandDock/{ReactionPauseBanner,HeldPlayBanner}.tsx`): T-0885 and T-0886 give them new content (what happened, the cards you
  can play with full text, what follows a pass, the last 3 events, a short result) in a plain layout. Arrange it so that it reads in seconds, over the map and over a battle.
  The window has no countdown to its end in network play, on purpose: the end is secret. It keeps its slot at the top and covers neither the top bar nor the hand.
- Tests that pin the old geometry and change with it: `battleCenterLayout.test.tsx:349`, `BottomHandDock.test.tsx:678`,
  `ds/FullscreenWindow.test.tsx:181-196`. `useDockCovered` and `zIndexVariables.test.ts` keep their meaning.

## Steps

1. Baseline shots at 2560x1440: space battle, ground battle, invasion with a defender, quick landing, tactical production, granted
   production, each with the hand folded and unfolded; the top bar at UI scale 1, 1.25 and over a full view.
2. Hand and scene edges, shared by battle, invasion and production in the scene shell, not three separate fixes.
3. Production as a large scene, the same for a tactical and a granted one.
4. The reaction window, for the protective pause and for Sabotage.
5. Quick landing window and the top bar: tokens, and two variants of the planet numbers for the user to choose from.
6. Shots of the same states and 1920x1080, 1366x768. The orchestrator starts the game and the user judges it.
7. After the yes: tests, selectors in `frontend/e2e/**`, `docs/UI_DECISIONS.md` (a) and (h), `frontend/src/ds/STYLE.md`.

## Done when

- The user accepts battle, invasion, production, the quick landing and the reaction window in the running game.
- Going from the map into a battle and back, the hand does not change its size, place or content.
- The scenes reach the lower edge of the screen; no control, number or dice result is ever hidden under the hand, folded or unfolded.
- Everything needed to build and pay is visible at 2560x1440 without scrolling in an ordinary production, and the click count is not higher.
- The three tokens in the top bar have one size and one rhythm, are whole and readable at every supported UI scale, and nothing covers them.
- At 1366x768 and 1920x1080 the best and the maximum of the planets are both readable without hovering and cannot be mixed up;
  two-digit values (12 of 24) fit at every container step and at UI scale 1, 1.25 and 1.5. The user has chosen a variant.
- Tests in `TopBar.test.tsx` fail when best and maximum are swapped or the `flexSpendOnly` branch is dropped.
- Desktop only: the phone is parked (decision 96), no work and no check there.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src e2e
npx vitest --run src
npm run build
npx playwright test e2e/tactical-flow.e2e.ts e2e/window-slots.e2e.ts e2e/solo-game.e2e.ts
```

## Out of scope

- Battle graphics, effects and box arrangement; rules, backend and requests.
- Construction and the other strategy card windows (user decision 82), transaction (T-0866), technology (T-0878), agenda.
