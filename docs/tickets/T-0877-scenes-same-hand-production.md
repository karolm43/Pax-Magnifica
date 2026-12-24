---
id: T-0877
title: Big scenes with the same hand everywhere - battle, invasion, large production, quick landing, and a top bar that reads at a glance
status: done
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

## Progress

- 2026-12-24 night, designer: scope is steps 1, 2, 3, 5, 6. Step 4 waits for T-0886, step 7 for the user's yes.
- Done: save copies `saves/t0867/{sbattle,sground,sinvasion,squick,sproduction,sgrant}.seed.db`, all from `action.seed.db`
  (builder script: `%TEMP%\opencode\t0877\make_seeds.py`). Start one with `node scripts/ui_refactor_dev.mjs <name> --reset`.
- Done: steps 1, 2, 3, 5 and the shots of step 6. Nothing is running; the orchestrator starts the game for the user.
- Next: the user judges and picks the planet numbers, then step 4 (after T-0886) and step 7.
- Done: Round 2 (planet numbers, battle hand, unit tables), see `### Round 2 - result`. No server is running.
- Done: Round 3 (dials only, mixed mark, short tips, ship spread, tables without scrollbar, centring), see `### Round 3 - result`.
  My servers are stopped. Next: the user judges, then step 7.
- Done: Round 4 (old arrangement of the command tokens, in the bar over a full view), see `### Round 4 - result`. My server is stopped.
  Next: the user judges, then step 7.

## Result

Part of the ticket: steps 1, 2, 3, 5 and 6 (shots). `status` stays `open`. Nothing committed.

**How to look.** In the worktree: `node scripts/ui_refactor_dev.mjs <save> --reset --port=<5283-5299>`, saves `sbattle`, `sground`,
`sinvasion`, `squick`, `sproduction` (tactical), `sgrant` (Freelancers). `sground` starts at the landing; the fight follows it.

**What changed**

- Hand: the wide variant for scenes is gone (`BottomHandDock.module.css`, `gameScreen.css`), so one rule sizes it everywhere.
  Measured in battle, invasion, production, grant and quick landing: the same x, width and height per screen size and fold state.
- Scene edges: one rule in `ds/FullscreenWindow.module.css` for every scene that keeps the hand. The scene reaches the lower edge;
  `--scene-foot` holds its content above the hand. The battlefield haze runs on behind the hand too.
- Production: `ProductionOverlay.tsx` is a large scene over `production_bg_old.jpg`, the same for the tactical step and a grant. Left:
  capacity and notes. Middle: units. Right: order, payment, one finish button. It opens by itself; `Hide` shows the map and
  `Open production` returns with the order kept. Integrated Economy steps aside for the map pick by itself.
- Quick landing (`InvasionPanelBody.tsx`): unit buttons with their sprites, one line per planet, a click on a landed unit takes one
  back, one `Land N units`.
- Top bar: three whole tokens of one size inside the bar. They hung below it before, which is where the Fleet label got lost.
- Planet numbers, trial: menu (top right) -> `Planet numbers (trial)` -> `A` / `B`. A: a row per kind, the best large, `max N` smaller
  beside it. B: a column per kind, `max N` under the best. Tip and `aria-label` explain best, maximum, either kind and the total.
  Remove after the choice: `planetNumbersTrial.ts`, the row in `ScreenMenu.tsx`, the losing variant in `TopBar.*`.

**Shots**: `%TEMP%\opencode\t0877\before` and `after` (2560x1440, 1920x1080, 1366x768, hand folded and unfolded;
`bars-<width>.png` = the bar with two-digit values at UI scale 1, 1.25, 1.5 in both variants).

**QA**: `tsc` 0 errors, `eslint` on the changed `.tsx`/`.ts` 0 errors. Vitest only on touched folders. 12 tests are red and left
unchanged for step 7, because they pin what this ticket replaces:

- `ProductionOverlay.grantLayer.test.tsx` (6) and `ProductionSeats.test.tsx` (a): look for the old panel (`complementary`), the scene is a
  `dialog`. The seat tests pass in a temporary copy that expects the scene and keeps the seat, one-finish-button and payment checks.
  `ProductionSeats` (b), (c) and two grant-layer tests stay green only because they render the panel undocked; the game docks it on
  desktop. They need the new layout too, including "stays out of the tactical PRODUCTION step", which is no longer true.
- `InvasionPanelBody.test.tsx` (1): the text `Horizon: 2× Spec Ops` is now a button. `InvasionPlanetCard.test.tsx` (1), `battleCenterLayout.test.tsx`
  (1), `BottomHandDock.test.tsx` (1): CSS strings of the old edges and the wide hand.
- `TopBar.test.tsx` (1): old wording of the numbers. New tests for best / maximum and `flexSpendOnly` are still to be written.
- `src/pages/fxGeometryViews.test.ts` and `fxSheetsViews.test.ts` do not load (`SyntaxError`). They import `frontend/scripts/fx-sheets.mjs`,
  which this ticket did not touch; not checked against a clean checkout.

**Skipped**: Playwright, the full vitest suite, `npm run build`, step 4 (T-0886), step 7. Not played through: Integrated Economy's map pick,
Trade Convoys, and a grant opened during a battle; the layer order for that last one was not changed.

**Corrections, 2026-12-24**

- `InvasionOverlay.module.css`: in a low window (1366x768 with a reaction window open) forces and structures share the rows of the
  defenders' box, so the whole garrison shows, Space Dock included.
- `InvasionPanelBody.module.css`: the armed unit button keeps its label on one line (`Scavenger Zeta (1 left)`), also at 1920.
- Decisions column over Objectives, General, Player and Players: **not caused by this ticket**. HEAD at 1920x1080 shows the same column at the
  same x and size (1093, 460x130) on all four pages, only 38 px lower. Left as it is.
- `fxGeometryViews.test.ts` / `fxSheetsViews.test.ts`: left alone, the user checks them.
- After the corrections: `tsc` 0, `eslint` 0, `vitest --run src/domains/invasion` still 2 red, both in the list above.

**To decide**: planet numbers, variant A or B.

### Round 2 - the user's verdict of 2026-12-24

"Everything great", with these corrections. Same save copies as before; the user looks again before step 7.

1. **Planet numbers in the top bar.** Neither A nor B: the word "max" is ugly. Show best and maximum in a nicer, more graphic way. Two new variants on the
   existing trial switch replace A and B. What they have to say stays as in `## Context` (best is the main number, the maximum is readable without hovering and
   cannot be mixed up with it, two-digit values fit at every container step and UI scale); how they say it is yours.
2. **Battle is cramped.** User decision:
   - In a battle, space and ground, the hand starts folded to its header, exactly like on the map when the player scrolls down to the player areas (`inAreas` and
     `peek` in `BottomHandDock.tsx`). Opening it there is temporary and does not change the stored choice.
   - The unit tables of both sides go to the very bottom of the scene, down to the folded hand or beside it. An open hand may cover them; this replaces "nothing
     is ever hidden under the hand" for these two tables only. Buttons, dice and results stay clear of the open hand.
   - The tables get shorter in length: the columns Unit, Combat, AFB and Sustain stand far apart today. The free room goes to the ships.
   - A full roster shows without a scrollbar at 2560x1440 and 1920x1080.
   - Check a reaction window during a battle: the cards that can be played are reachable with at most one click more than today.

Invasion, quick landing and production are accepted as they are.

### Round 2 - result

`status` stays `open`; nothing committed. Invasion, quick landing and production were not redesigned.

**What changed**
- Planet numbers (`TopBar.tsx`, `TopBar.module.css`): no word. The best use is the large number, a gauge in the colour of its kind fills up to it, and the
  maximum stands at the gauge's far end. A paler part of the gauge = planets that pay for either kind. Best equal to the maximum: full gauge, one number.
  **A** = two bars in two rows. **B** = two dials with the number inside and the icon in the opening. Tip and `aria-label` are unchanged.
- Hand in a battle, space and ground (`BottomHandDock.tsx`, `FOLDS_HAND` in `useDecisionZone.ts`): starts folded, one click on a section or the arrow opens it.
  The stored choice is untouched; hiding the battle brings it back. A hand over the limit still opens by itself (the discard happens there).
- Unit tables (`BattleOverlay.module.css`, `BattleFleet.tsx`): as long as their text, in the two bottom corners beside the hand. Where the corners are
  narrower than a table (scene under 1840 layout px) they stand on the folded hand and an open one covers part of them. Ground combat has no AFB column.
- Buttons, dice and results end above the hand, folded or open (`.centerHold`, `.diceTray`, `.dicePool`). `--hand-w` and `--hand-fold` are new in `gameScreen.css`.
- The freed room goes to the spacing of the ships, not to their size: the size cap (`MAX_FIT`) is the user's decision of T-0031.
- Reaction window in a battle: the hand no longer opens by itself. The window has a `Play <card>` button for each card that fits (no extra click), the folded
  hand marks the section with a dot, and one click opens the hand for dragging.

**How to look**: `node scripts/ui_refactor_dev.mjs <save> --reset --port=5283`, saves `sbattle`, `sground`, and the new `sroster` (seven unit types a side; its
start opens a reaction window with two playable cards). Numbers: menu -> `Planet numbers (trial)` -> `A` / `B`.

**Shots**: `%TEMP%\opencode\t0877\round2`: `{sbattle,sground,roster,reaction}-{2560,1920,1366}-{fold,open}.png`; `bars-{2560,1920,1366}.png` = A and B at UI scale
1, 1.25 and 1.5 (two-digit texts 12 / 11 / 24 put in by script, so there the gauges still show the real 10 of 13 and 3 of 7).

**QA**: `tsc` and eslint on the changed files are clean. In the shots, seven rows a side have no scrollbar at 2560x1440 and 1920x1080, with or without a reaction
window, hand folded or open. Not run: vitest, Playwright, build.

**Known limits**
- 1366x768 with a reaction window: the window takes half of the screen, so the tables scroll and the barrage button needs `More below`. With the hand opened on
  top of that, the hand also covers part of the HP bars and the centre column shrinks to its `More below` button.
- During a battle the hand is `aria-hidden` (probably the modal dialog under `ds/FullscreenWindow.tsx`, not changed here): `getByRole` does not find it there.

**Tests for step 7**: `battleCenterLayout.test.tsx` (`.rosterHold` `align-items: start`, `.stage` `padding-bottom`), `TopBar.test.tsx` (numbers and gauge, best and
maximum swapped, `flexSpendOnly`), `BottomHandDock.test.tsx` (new: folded in a battle, stored choice kept, a reaction does not open it), plus the list in `## Result`.

### Round 3 - the user's verdict of 2026-12-24 on Round 2

"I like it", with these corrections. Same save copies.

1. Planet numbers: variant **B**, the dials. Remove the trial switch, variant A and `planetNumbersTrial.ts`.
2. Planets that pay for either kind ("mixed") are marked by a paler part of the gauge today; the user reads it as a blur. Mark them clearly, not by a shade alone.
3. The tip on hover is too long. Say the same in a few short words or lines, not in sentences; the `aria-label` may stay longer.
4. Ships may use the room further down, to the tables and the folded hand. Only their spread grows, the size cap of T-0031 stays (user's answer).
5. No scrollbar in the unit tables, at any supported size, also at 1366x768 and with a decision open.

Step 4 (the reaction window) is dropped from this ticket: reactions move to the Decisions panel, `docs/plans/reaction-windows.md` section 2b, own ticket.
Do not work on the window at the top any more. "Everything else is great."

Addition of the same day, the user on the top bar: "this is probably not centred" (the `+3` between the dials).

### Round 3 - result

`status` stays `open`; nothing committed. The reaction window and the Decisions panel were not touched.

**What changed**
1. Dials only (`TopBar.tsx`, `TopBar.module.css`): variant A, the menu switch and `planetNumbersTrial.ts` are gone; `ScreenMenu.tsx` has no change left.
2. Mixed planets: a hexagon between the two dials, left half in the resource colour, right half in the influence colour, with `+N` inside. The gauges have
   no pale part any more. No mixed planets: no hexagon.
3. Tips: a title and short rows, e.g. `Resources` / `Best 10` / `Mixed +1` / `Most 13` / `Exhausted +4`. The `aria-label` keeps the sentences.
4. Ships (`formationLayout.ts`, `BattleFleet.tsx`, `BattleOverlay.module.css`): a line of ships above a unit table ends at the table, the others go down to the
   hand, folded or open. Only the gaps grow; `MAX_FIT` is still 1. Flights keep clear of the tables (`flightMath.ts`, `flightDirector.ts`, `patrols.ts`).
5. Unit tables: no scroll container any more. The rows get lower when the field is low (32 px down to 16 px, text never under 12 px).
6. Centring: a dial is now as wide as its circle and the maximum hangs outside it, the same way at both dials, so it pushes nothing.

**Measured in the top bar** (`getBoundingClientRect`, layout px, 2560 / 1920 / 1366, UI scale 1; real numbers, then two digits and one digit put in by script)

| Offset | With the mark | Without the mark |
| --- | --- | --- |
| Hexagon from the middle between the dials, horizontal and vertical | 0.01 or less | - |
| `+N` from the centre of the hexagon | 0.01 or less | - |
| Number and icon from the axis of their dial, one and two digits | 0.01 or less | 0.01 or less |
| Maximum: overlap with its dial, left / right dial | 5 / 5 | 5 / 5 |
| Dial from the vertical centre of the bar | 0.5 / 0.5 / 0.6 up | the same |
| Free space from the right maximum to the trade goods, one / two digits | 32 / 23 | 32 / 23 |

Horizontally the whole group is not centred between the search field and the tokens: it stands beside the tokens, as the unit counts do on the other side, and
the free space is left of it (336 / 140 / 16 px to the search field). This is the layout of Round 2.

After the user's yes to Round 3: the gap between the dials is 6 px wider and the hexagon stands 3 px right of the measured middle, so it looks centred between the
left maximum and the right dial (`bar-final-1920.png`, `bar-final-1366.png`). This replaces the first row of the table.

**How to look**: `node scripts/ui_refactor_dev.mjs <save> --reset --port=5283`, saves `sbattle`, `sground`, `sroster`.

**Shots**: `%TEMP%\opencode\t0877\round3`: `{battle,ground,roster,reaction}-{2560,1920,1366}-{fold,open}.png`; `bar-{2560,1920,1366}.png` = close-ups with the
mixed mark, `bar-*-ui125.png` / `-ui150.png` = UI scale 1.25 and 1.5; `tip-{res,mix,inf}-2560.png`.

**QA**: `tsc` and eslint on the changed files are clean. In all 24 battle shots the tables have `overflow: visible`, so no scrollbar can appear, and every row is
on the screen. Not run: vitest, Playwright tests, build.

**Known limits**
- 1366x768 with the reaction window: the ships are very small (about 40 px of height is left above the tables), and the barrage button is under `More below`
  until the reaction is answered. This goes away when reactions move to the Decisions panel.
- 1366x768 with the hand opened by hand: it covers part of the tables, and with the reaction window also part of the HP bars and the centre column.

**Tests for step 7** (on top of the list in Round 2)
- `TopBar.test.tsx`: old text of the numbers and tips; new: the hexagon only with mixed planets, short rows in the tip, long `aria-label`.
- `formationLayout.test.ts`: lines above the table end at it, others use the full height, `fit` never above 1, a box without height keeps small ships.
- `flightDirector.test.tsx`, `manoeuvres.test.ts`: `Field.bottom` is now the edge of the hand and `Field.tables` holds the tables.
- `battleCenterLayout.test.tsx`: the rows of the unit table and `.rosterHold`.

**Opus shot check (Round 3): OK** - `%TEMP%\opencode\t0877\round3\`: `battle-1920-fold.png`, `roster-1366-fold.png`, `ground-2560-fold.png`, `bar-2560.png`, `bar-1366.png`, `tip-mix-2560.png`.
Hexagon in the middle of the dials, no scrollbar in the tables, ships down to the tables and the hand. Remark: a two-digit maximum of the left dial almost touches the hexagon. Waits for the user's verdict.

### Round 4 - command tokens (user, 2026-12-24)

Round 3 is accepted. The user noticed that the tokens in the top bar look different from before and chose the **old arrangement, without clipping**:
Tactic and Strategy point down, Fleet points up between them, interlocked, on the tray that hangs below the bar. This replaces "whole inside the bar, all pointing up" of step 5.

- Windows and scenes start under the tray, so nothing ever cuts a token or its label (the reason for user decision 80).
- One size on the map, over a scene and over the pages: the three stay equal and never shrink or jump between views.
- The planet dials, the unit counts and everything else of Round 3 stay.

### Round 4 - result

The user corrected the brief during the work: over a full view (battle, invasion, production, technology), in the player areas and on the pages the
tokens go back **into the bar**. This replaces the point "One size on the map, over a scene and over the pages".

- **On the map**: Tactic and Strategy point down, Fleet up between them, on the tray that hangs below the bar. Windows start under the tray.
- **Over a full view, in the player areas, on the pages**: the same arrangement, smaller, inside the bar, without tray and names. Scenes start at the bar as
  in Round 3 and lose no height.
- **One switch** for both: `--low` in `gameScreen.css` sets the size of the tokens and the place where windows start (`--map-viewport-top`).

**Where a token could be covered** (read from the code; the old version was not run)
- Windows started at the edge of the bar, so they could lie over the hanging tray. Now they start under it.
- A window that the player had moved to the top stayed there after a reload, over the tokens. `useDraggablePanel` now keeps every moved window under the tray.
- A scene opened at once while the tokens shrank for 360 ms. Now a scene or a page switches them without a transition. The transition stays only for the
  scroll between the map and the player areas.

**Measured** (px at 2560 / 1920 / 1366): bottom of the tray 106 / 98 / 83 on the map; in the bar the tokens end at 61 / 56 / 48 and the bar at 65 / 60 / 51.
The Fleet token is on the axis of the board. Frame by frame through opening and hiding the battle, changing pages, and scrolling to the player areas and back
with the chat window moved to the top edge: no frame with a covered token.

**Files**: `GameScreen/TopBar.tsx`, `TopBar.module.css`, `gameScreen.css`, `hooks/useDraggablePanel.ts`, `BottomHandDock/ReactionBannerShell.tsx` (its own
limit moved into the hook).

**Shots**: `%TEMP%\opencode\t0877\round4`: `{map,areas,sbattle,reaction,moved-window}-{2560,1920,1366}.png`, `sroster-{2560,1366,1366-open}.png`,
`player-1920.png`, `component-1920.png`, `tokens-map.png`, `tokens-battle.png`, `drag-mid.png`, `drag-end.png`. In `reaction-2560.png` two ships are behind
the tables because the fleet is still flying in.

**QA**: `tsc` and eslint on the changed files are clean. Not run: vitest, Playwright tests, build.

**Tests for step 7** (on top of the lists above)
- `useDraggablePanel.test.ts`: a moved window has `marginTop` that keeps it under `--map-viewport-top`; `top` is still the saved number.
- `ReactionBannerShell.test.tsx`: the limit no longer comes from its own `top`.
- `e2e/tactical-flow.e2e.ts` uses the command tokens; check the drag of a tactic token.

### Step 7 - result

The look, layout and CSS numbers of Rounds 1-4 stay; tests follow them. Step 4 stays dropped (T-0908).
Verdict per red test: **no lost behaviour in production code** - Hide and the pill, the covering-window
marker (dropped on hide, back on open), the grant shown only on its owner's seat, payment registered
and cleared on unmount, and one Land commit all work in the new surfaces; the tests below pin them
there. The exception is `ProductionSeats` (b)/(c), which were green only because they rendered the
tactical panel undocked: they now render it docked in a real slot column, as on the desktop.

| # | Test (old contract / lost behaviour) | What was done |
|---|---|---|
| 1 | `minFontSize`: `TopBar.module.css:83 font shorthand 5px` - false alarm on a token, not text | The `5px` is a calc operand added to `27px` (`calc(27px + 5px * var(--low, 0))`). Narrow exception with a reason: `font-floor-exempt` marker on that one line; the scanner is unchanged. |
| 2 | `battleCenterLayout` roster track (`align-items: start`) - old contract | Tables now stand in the bottom corners: `align-self: end`, `align-items: end`, rows share half the field height (`--row` clamp), table text floored at 12 px; centre column room ends `--scene-foot` above the edge. |
| 3 | `battleCenterLayout` scene clearance (`.overlay` padding-bottom hand reserve) - old contract | Shared shell rule (`ds/FullscreenWindow.module.css`): inset below bar/banner down to the lower edge (`0 0` bottom), `--scene-foot` holds content above the hand; battle carries `KEEPS_HAND` + `FOLDS_HAND`. |
| 4 | `InvasionPanelBody` quick landing (`Horizon: 2× Spec Ops` text) - old contract | Staged count now asserted on the remove-one button itself (count text + planet line), then remove-one and one `Land` commit as before. |
| 5 | `InvasionPlanetCard` overlay top clearance - old contract | Top clearance read from the shared shell rule; the frame reaches the lower edge, no hand reserve on `.overlay`. |
| 6 | `ProductionOverlay.grantLayer` scene alongside battle (`complementary` frame) - old contract | `role="dialog"` scene: `data-grant-window`, `data-production`, `data-covering-window`, `data-keeps-hand`, scene classes; battle still mounted underneath, scene last. |
| 7-8 | `grantLayer` "stays out of the tactical PRODUCTION step" (2 tests) - old contract, no longer true | Replaced by the new contract: the tactical step opens the same large scene (one finish control), and a grant during own PRODUCTION shows exactly one scene/body - no duplicate. |
| 9 | `grantLayer` Hide -> pill - behaviour kept | Same assertions in the scene: Hide hides the dialog, pill is the only way back, battle untouched. |
| 10 | `grantLayer` covering-window marker - behaviour kept | Marker on the visible scene, gone from the DOM when hidden, back on reopen. |
| 11 | `grantLayer` shared pill tray + payment register/clear + owner-seat-only (part of the 6) - behaviour kept | Same assertions against the dialog scene; payment registered for the owner seat, cleared on unmount; foreign grant invisible to turn player and Speaker. |
| 12 | `ProductionSeats` (a) grant owner B during A's PRODUCTION - old contract | A: docked panel waits, no finish/End control, no scene. B: exactly one scene with one finish control, no docked panel. (b)/(c) additionally docked (see above): (b) one body in the scene, none in the panel; (c) seatless host pays inside the scene (produce called once, no next/skip). |
| 13 | `BottomHandDock` wide scene tray (T-0784) - old contract | One width everywhere: no `[data-keeps-hand]` dock rule remains, `--dock-w: var(--hand-w)` once in `gameScreen.css`, one centred `.dock` rule. New: in a battle the hand starts folded, one click opens it temporarily (stored choice untouched), leaving the battle restores it. |
| 14 | `TopBar` planet numbers wording - old contract | Dial contract: best is the large number, most hangs at the gauge end (gauge fill best/most), best = most is one number with a full dial, exhausted planets in tip (`Exhausted +N`) and `aria-label`; mixed planets show one hexagon (`Mixed planets: N more`), none without flex; `flexSpendOnly` shows one either-kind number per dial, no best/most split, no hexagon. Swapping best and most fails (see Anti-vacuity). |

New coverage beyond the 14 (behaviour/contracts, no CSS pixel copies): scenes reach the lower edge
through the one shell rule (battle + invasion tests); the hand keeps size/place/content map <-> battle
(one `--dock-w`, folded-in-battle behaviour above); planet dials incl. exhausted and mixed; command
tokens render Tactic/Fleet/Strategy in order and go into the bar over a full view through the one
`--low` switch (tray and names fade with it, windows start under the tray) - `TopBar` CSS contract plus
`useDraggablePanel` (`marginTop` under `--map-viewport-top`, saved `top` unchanged); production as one
large scene for tactical and granted (grantLayer + seats above).

**Icons in text (T-0876 skipped list), removed:** hand-dock empty-state icons, the trash before the
hand-limit sentence and the drop-zone label icons (plus the now-dead `.cardLockReason svg` rule);
the crosshair on the tactical window heading and its fold tab; the lock before the tactical callout
sentence; the arrow before the Integrated Economy destination and the pin before its "Click a
highlighted…" hint; the factory icon on the production scene/grant headings; the alert/check/info
icons before the production cost-status text. `FoldTab`/`ActionPanelFrame` gained an optional `icon`.
**Kept by the T-0876 rule** (icons stay on controls): ScreenMenu item icons and the Sound summary,
TopBar's icon-only cards button, and the button/stepper/tab icons in the tactical window, invasion
and production - removing those would empty icon-only controls, so they stay; flagging for the
orchestrator if a stricter reading was intended. `domains/battle/**`: test file only, no production
file - its remaining icons and exceptions stay for the other agent, as instructed.

**Docs/e2e:** `docs/UI_DECISIONS.md` (a) production is a scene (panel only waits), quick-landing
staged line; (h) rewritten: scenes reach the lower edge, same hand everywhere, `--scene-foot`
reserve, the unit-table exception, folded-in-battle hand, `--low` tokens. `frontend/src/ds/STYLE.md`
Top/Bottom rows say the same, short. `frontend/e2e/tactical-flow.e2e.ts`: production buttons scoped
to the `Production in …` dialog; the top-chrome probe measures the bar itself (over a full view the
tokens stand in it).

**QA**: `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint src e2e` clean;
`npx vitest --run src` -> **4439 tests passed** (only `pages/fxGeometryViews` and `fxSheetsViews`
fail to load - the known worktree CRLF issue, left as instructed); `npm run build` green.
Playwright once on free ports (`E2E_BACKEND_PORT=8140`, `E2E_FRONTEND_PORT=5340`): first run
5 failed on the fixture console guard - 775 asset 404s (`/static/factions/…`, tiles, sheets): this
worktree had no synced local graphics. No behaviour failed before the guard. Copied the missing
manifest graphics into this worktree only (`uv run python -m src.audit.sync_assets`, 8645 files,
read-only source = the main checkout's `assets/`; nothing there was modified), then reran only the
red files: `tactical-flow` 1 passed, `solo-game` + `window-slots` 6 passed.
Skipped: the two fx CRLF files (left per instruction).

### Anti-vacuity

- TopBar dials: temporarily rendered `{most}` instead of `{best}` in `PlanetStat` ->
  `TopBar planet dials > shows the best use…` red (`Expected element to have text content`) ->
  restored -> green in the full run.
- Production scene marks: dropped `...KEEPS_HAND` from the scene in `ProductionOverlay` ->
  2 grantLayer tests red (`Expected the element to have attribute` data-keeps-hand) -> restored -> green.
- Hand folded in battle: removed `inBattle ||` from `overlayOpen` in `BottomHandDock` ->
  `starts folded in a battle…` red (`expected 'true' to be 'false'` - the stored choice was overwritten) -> restored -> green.
- Font marker: removed the `font-floor-exempt` comment from `TopBar.module.css:83` ->
  `minFontSize` red (`TopBar.module.css:83 font shorthand 5px`) -> restored with its reason -> green.

**Open question:** none blocking. The one judgement call is the kept control icons above
(ScreenMenu/TopBar/invasion button icons) - kept under the T-0876 rule as written; say the word if
they should go anyway.

### Attempt 2

Both reviews' points, no new visible lines or controls; the accepted look is unchanged.

1. **Hidden production no longer pays.** `ProductionPanelBody` gained `away`: while the scene is
   stepped aside (Hide, an Integrated Economy map pick, AgendaOverlay hiding it) it stays mounted
   with its order and picks but registers `null` with the payment bridge, so the hand pays nothing
   meanwhile (on a map pick the planets are picked on the map, as before). Nothing else of the
   hidden scene acts: it has no keyboard handlers, its map targets exist only while a pick runs,
   and the pill is the only live control. Tests: Hide -> top payment `null`, reopening brings the
   queue, the picked planets and the entry back as left, and the bridge toggle works again; same
   for the map pick (stand-in IE section flips the scene's picking flag).
2. **Xxcha dials:** the `flexSpendOnly` branch adds the exhausted flex planets back - an
   `Exhausted +N` tip row and "With the exhausted planets: N." in the aria-label, from
   `flex.totalFlex`; the dial face stays one either-kind number. Tested with `totFlexValue` 9 >
   `flexValue` 6.
3. **End action now reason:** in the docked quick landing the callout line is suppressed, so the
   lock reason now rides on a wrapper span's `title` (a disabled button takes no hover title of
   its own) plus a hidden twin span referenced by the button's `aria-describedby`. Tested docked:
   disabled button, wrapper title and describedby text both carry the invasion lock.
4. **Focus.** Hide lands keyboard focus on the "Open production" pill (focused on its mount in
   `ReturnPill`, once the tray is ready), reopening focuses the scene (existing effect), and when
   production ends focus returns to the element focused when the scene opened - captured at mount,
   restored on unmount only if focus was lost and it is still connected (the
   `useBlockingSceneOpen` pattern; no new mechanism). Tested by keyboard through the whole trip
   Hide -> pill -> scene -> invoker. `TechnologyOverlay` had the same Hide->pill gap with the same
   shape, so its pill now takes focus the same way. (Correction in the closing list below: its reopen
   focus was not a Dialog's at all on the strategy-card path - plain `SceneShell` - and dropped to
   `<body>`; fixed there.)
5. **`useDomPresence`:** `data-folds-hand` added to the `attributeFilter`, and the initial value
   is read from the DOM before the first paint, so a battle's folded hand never flashes open.
6. **Hand test:** the stored-OPEN case added next to the folded one - folded in the battle, a
   click peeks, the stored choice stays "true", and after the battle folding writes the stored
   choice (proving peek never replaced it).
7. **`TacticalProductionStep` in the scene** no longer runs its own invalidations or dice gate and
   never flashes "Loading production…": in-scene it only shows the waiting line to a bystander
   (the view read stays - one shared cache entry - for that seat check).
8. **`scripts/ui_refactor_dev.mjs`** untracked (`git rm --cached`, file left on disk).
9. **Page title:** the ⏳ in `GameMapPage`'s document title became words ("<player> to move"), and
   the last whole-file exception in `noPictograms.test.ts` is gone (the record and its filter use
   deleted; the guard scan now covers the file and stays green).
10. **Comments:** the grant-layer test's layer story corrected (production in `#root` on
    `--z-grant-window` 2950, battle in `#ds-scene-portal-root` on `--z-scene-portal` 3000);
    `zIndexVariables.css` and `useDecisionZone.ts` now say production also keeps the hand, without
    the portal.

**QA**: `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint src e2e` clean;
`npx vitest --run src` -> **4444 tests passed** (only the two fx CRLF files fail to load, as before);
`npm run build` green; Playwright `e2e/tactical-flow.e2e.ts` only (8140/5340) -> 1 passed.

### Anti-vacuity

- (1) Hidden payment: temporarily registered the entry unconditionally again (`away` ignored) ->
  grantLayer `while hidden registers no payment…` and `during an Integrated Economy map pick…` red
  (`expected { id: 8, pickable: ['jord'], … } to be null`) -> restored -> green.
- (2) Flex total: temporarily dropped the exhausted rows/sentence from the `flexSpendOnly` branch ->
  `flexSpendOnly (Xxcha breakthrough)…` red (tip text assertion) -> restored -> green.
- (3) End-action reason: temporarily removed the wrapper span's `title` ->
  `in the docked quick landing, the disabled End action now carries its reason…` red
  (`Expected the element to have attribute: title`) -> restored -> green.
- (4) Focus: temporarily blurred instead of focused in `ReturnPill`'s mount effect ->
  `moves keyboard focus Hide -> pill -> scene…` red (`Expected element with focus`) -> restored -> green.

### Closing list

1. **Footer look restored, proven in a browser.** The wrapper span is now the flex item:
   `.endActionWrap` carries `margin-left: auto` (the button's own rule no longer does) and is
   `display: flex`, so it adds no baseline height. Measured in a real browser (own e2e backend
   :8140 + Vite :5340, scenario built through the API, no save touched): the "End action now"
   button rect wrapped vs unwrapped (pre-wrapper layout, button carrying its old auto margin
   itself) differs by **0 px** in both states - with Undo beside it in MOVEMENT
   (x 1481.75, y 534.17, 93.47x23.25 in both) and alone in the docked quick landing
   (x 1481.75, y 575.80, same size). Shots: `%TEMP%\opencode\t0877\footer\footer-movement-undo-beside.png`,
   `footer-quick-landing-alone.png` (button hard at the right edge in both, no extra row height).
2. **Pill focus only from the player's Hide.** `ProductionScene` sets a one-shot flag in the Hide
   button's own click; `ReturnPill` focuses only when that flag is set (and clears it). AgendaOverlay
   hiding production to bring the Council forward sets no flag, so the pill appears without taking
   focus. Both paths tested.
3. **TechnologyOverlay reopen focus.** On the strategy-card path it is a plain `SceneShell`, no
   Dialog to restore focus - reopening from the pill dropped focus on `<body>`. Now: when `hidden`
   goes true -> false (never on first mount), focus returns inside the scene via the existing
   `focusFirstFocusable` helper on the overlay root (consumed once, and only once no blocking
   scene covers it); the pill likewise takes focus when it becomes visible after `sceneBlocked`
   clears. Tested Hide -> pill -> scene by keyboard. (The Attempt 2 sentence claiming a Dialog
   owned this is corrected above.)
4. The docked quick-landing tooltip test also asserts the callout lock paragraph is absent there.
5. **TopBar:** one `exhaustedOf(ready, total)` helper feeds both branches (tip rows + spent
   sentence); the two copies are gone.
6. **`useDomPresence` comment** now says only what is true: the first read is right at mount (a
   dock mounting under an already-open battle starts folded); a battle opened later folds through
   the observer after its first frame.

`scripts/ui_refactor_dev.mjs` stays untracked on disk exactly as left (staged deletion stands for
the commit to take).

**QA**: `npx tsc --noEmit -p tsconfig.app.json` clean; eslint on the changed files clean;
`npx vitest --run src/domains/production src/domains/technology src/domains/game-shell src/domains/agenda src/hooks src/styles`
-> **169 files, 1388 tests passed**; `npm run build` green. No Playwright suite this round (the
browser measurement above ran on the free ports with its own scenario backend).

### Anti-vacuity

- (2) Pill focus scope: temporarily focused whenever the scene passed the ref (flag ignored) ->
  `when another window hides production (AgendaOverlay), the pill does not take focus` red ->
  restored -> green.
- (3) Tech reopen focus: temporarily removed the reopen-focus effect ->
  `Hide -> pill -> scene by keyboard…` red (focus fell to `<body>`) -> restored -> green.

### Orchestrator

- Second reviews (DeepSeek): both CHANGES_REQUESTED (End action now moved to the left, focus of the return pills); fixed in the closing list and read by the orchestrator, no third review. Shots of the footer row looked at: button at the right edge.
- QA 2026-12-24, together with T-0878: tsc clean, `eslint src e2e` clean, Vitest 4446 passed (the two fx view suites do not load in a worktree because of line endings; run them in main), build green.
- Playwright: 6 passed and `tactical-flow` red once, waiting for the bot's Space Cannon answer while other test runs loaded the machine; alone it passed.
- The look was accepted by the user on 2026-12-24 (rounds 1 to 4).
