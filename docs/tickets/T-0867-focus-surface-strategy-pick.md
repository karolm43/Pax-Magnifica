---
id: T-0867
title: Game screen in style D - top bar, players, activity, action wheel, strategy card, strategy fan, shared window colours
status: done
owner: designer
scope: frontend
created: 2026-12-22
---

## Goal

The real game looks like the accepted style D prototype, with the user's last corrections. One top bar, players with
portraits on the left, activity and the hexagon action wheel on the right, the hand dock below, the board in the middle.
In the strategy phase the cards stand in a fan above the dock and the screen says what is being chosen and by whom. Windows
that are not rebuilt yet take the same colours and frames, so they do not look like another game.

## Context

- Spec: `docs/plans/ui-refactor.md`, decisions 13-43. Later decisions win over earlier ones. This ticket replaces the old
  T-0867 and T-0868; the transaction window is T-0866 and stays as it is here.
- **Visual reference: prototype commit `a315f72d`** on `prototype/art-direction`, folder
  `frontend/src/prototype/artDirection/` (`StyleD.tsx`, `ChromeD.tsx`, `FanD.tsx`, `styleD.css`, `chromeD.css`, `fanD.css`,
  `base.css`). Shots: `fuzz_reports/art-direction/round3/` in the worktree `..\pax-game-screen-proto`. The code is
  throwaway: it hides the old HUD and presses its buttons. Do not merge or copy that trick; replace the old parts.
- Worktree `..\pax-game-screen-proto`, new branch `ui-refactor` from `main`. The user judges the running game first; tests
  and reviews come after the yes. Ports and saves must not touch `:8000`, `:5173` or the main checkout's `saves/`.
- New corrections by the user (2026-12-22), not in the prototype:
  - Players and activity get a delicate background: dark, slightly see-through, in the hand dock's colour, no strong frame.
  - Strategy pick: the fan stands higher, with a clear gap above the dock, and looks good. One heading over it names the phase
    and the task ("Strategy phase - choose your card"; for others "Xxcha is choosing"). Only the board is gently dimmed;
    top bar, players, activity and dock stay normal. The arrow puts the cards aside to see the map and brings them back.
  - The panel under the board is good as in the prototype. Its cards do not change.
  - A list of every player passing a pause becomes "Everyone passed"; who passed stays reachable by unfolding.
- **Round 2 (user, 2026-12-23, after playing steps 1-4).** The style stays; the user did not reject the screen. Decisions 47-64 in
  `docs/plans/ui-refactor.md` on `main`, repeated here because this branch does not have them yet:
  - Own strategy card (`GameScreen/MyCard.tsx`): a click shows the text **and a Play button on the card**, in the screen's style. Play
    starts the same action as the wheel and is there only when the wheel would allow it.
  - Heading "Strategy phase - choose your card" (`GameScreen/StrategyFan.module.css`, `.head h2`): "poor, a bare text in a box". The
    user names the wheel's buttons as the good example.
  - The whole strategy pick (`GameScreen/StrategyFan.tsx`): the cards belong higher on the screen and the choice has to look better, not
    only its heading. Today a low row of small cards sits just over the hand, and the text can be read only on the raised card. Make
    **two finished variants** in the running game, switched by `?pick=a` / `?pick=b`; the user picks one and the other is deleted.
    What stays in both: reading any card (also a taken one), who took it, trade goods on it, Take, giving a card away (Checks and
    Balances), two cards per player, 3 to 8 players, putting the cards aside to see the map. The tutorial guide does not cover the cards.
    **Correction (user, 2026-12-23, after seeing the first version; it wins over the lines above):** "the designer is going in the wrong
    direction: the strategy cards are to form a fan, as before; when choosing, let them only animate gently, not grow to the whole
    screen, and the same on hover." Both variants are a fan like in steps 1-4 (prototype `a315f72d`, `FanD`), no row, grid or spread.
    Hover, focus and pick: a small lift and a slight straightening, no card grows. `a` and `b` differ only in height on the screen,
    tightness of the arc, the heading, and how owner / trade goods / Take are shown. The text is readable in a small panel that covers
    no other card and does not jump. Everything under "What stays in both" is still valid.
  - Activity (`GameScreen/Log.module.css`): newest lines at full strength, fading further down, as it used to be. Older lines become
    readable when the player scrolls to them. The full log stays behind the expand button.
  - Chat (`gameScreen.css`, slot `chat`): the button fits in the lower left corner, but the chat covers the strategy card.
  - Board to player areas (`useTableView`, `data-game-screen` board / areas): the user likes that the UI hides and the bar gets
    smaller, but it jumps. Wanted: a gentle, smooth hide, return and resize. Columns unmount today (`GameScreen.tsx`, `!areas`).
  - Active system (`Ring` in `GameScreen/Tactical.tsx`, `.ring`): the user finds the highlight ugly and sees it stay behind when the map
    moves. Cause, measured by the director: it is a `position: fixed` drawing over the page that copies the hexagon's place in a
    `requestAnimationFrame` loop, so while scrolling it is one frame late (12-13 px behind at 15 px per frame, right again once the
    map stops). It has to be part of the hexagon on the map (`MapTile.tsx` draws its other outlines that way, `tileOutline` also
    gives the irregular shapes); no copied position. Then windows cover it like the rest of the map. It gets a new, finer look
    that is told apart from the move sources, the map picks and the replay glow, and never hides planets, units or tokens.
  - End turn (`GameScreen/Wheel.tsx`): a delicate pulse when ending the turn is what is left to do.
  - Click on a system: the history must not disappear. `Side` in `GameScreen/Tactical.tsx` swaps the log for the panel already in the
    stages `choose` and `confirm`; the user wants it only in `run`. At the system there are two choices, **Activate** and **More info**
    (`ActivationConfirm.tsx` still has its bubble; More info is today's System details). Escape or a click elsewhere closes it.
    The Warfare and own-token notes in that component must stay readable, and the token cost clear.
  - Tactical panel after the activation: in the place of Activity. There is no room between Activity and the wheel at a large UI
    scale, and the user does not want clutter: Activity folds away for that time and can be unfolded. The panel, production
    included (`ProductionPanelBody`), gets the style of the screen now, so it is not redone later.
  - Folding: the player list and Activity each get a fold / unfold control. The choice is remembered and the freed space is the map's.
  - `?` helps (`domains/tutorial/HelpPopover.tsx`, texts in `microHelps`): also at Undo, Hold and Boosts, and at other buttons that
    are not obvious. Their wrong position is a shared bug fixed in T-0872 on `main`; do not work around it here.
  - Reactions and decisions: the user likes the panel but finds it inconsistent and asks for a review. Found by the director:
    `DecisionColumn.tsx` puts an "Optional" header over part of the rows and none over the required ones; the decline button reads
    "Don't use", "Not now", "Leave", "Decline", "Cancel" or "Pass" (`OffersModal.tsx:209`, `AbilityPrompts.tsx:329`,
    `HandReactionPrompts.tsx:136`, `TransactionOfferPrompt.tsx:165`, `ReactionPauseBanner.tsx`); one moment can show in the top
    banner and in the column at once. The user's example: Captain Mendosa's agent offer; "sometimes there are more reactions".
    Different words are right where they mean different things (a trade is declined, an ability is not used). What a button does,
    which offers appear and when, and Enter / Escape do not change.
  - Reaction windows can be moved by the player (user: "it appears and disappears"), the one exception to fixed panels. The Decisions
    column already can (`AbilityPrompts.tsx:128`, slot `decisions-column`) and keeps it; the reaction banner (`ReactionPauseBanner.tsx`)
    cannot and gets it. The place is remembered in the existing window slots (`shared/layout/windowSlots.ts`), the default place stays, and
    "Reset window positions" covers it. A moved window is always fully on screen; a moved banner leaves no empty slot at the top.
  - Nothing the old screen could do may be lost (user). Compared by the director's `explore` run (old = `git show HEAD:<file>` in this
    worktree). The look is free and nothing here asks for more text on the screen; each function needs one place. **Missing now, has to
    come back (list agreed with the user):**
    - Whose move it is and what the table waits for, with the reason (`network/TurnStatusChip.tsx`), what is going on right now ("Casting
      votes", a combat and its system) and the step inside a phase (Scoring, Voting): old `GameStatePanel.tsx:90-132`, `:239-248`, `:517-555`,
      `:668-673`; how many answers are still queued: `:750-757`, `:861-867`.
    - Who still has to answer a strategy card's secondary (`GameStatePanel.tsx:486-515`), and who is the speaker, in the player list.
    - New entries since the last look at Activity (`useActivityUnread`): needed again once Activity can be folded.
    - The reason why a button is disabled, on hover and on keyboard focus: today only `title` on a disabled button (`Wheel.tsx:22`, `:90`).
    - Zoom back to 100 % in one step.
    - The own cards from the full views (old `desktopOpenHand` in `GameMapPage.tsx`).
    - When it is your pick and you are at the player areas, a visible way to the strategy cards; the pick stays out of the way of dice
      scenes (old `diceGate` in `StrategyCardTable.tsx`). Check first, the comparison was not sure about the dice.
    - "Next player" without a pass in a loose agenda (old `TurnControls.tsx:780-790`): bring it back if that state can still be reached.

    Replaced on purpose, not to be restored: free dragging and resizing of the other panels (now fixed places and folding), the phase track
    and the long tactical trail in the header, the "Your cards" fan on the board (the hand dock), badges that moved into the menu.
  - Dragging a command token onto a system works in the new bar and stays (`useTokenDrag` in `TopBar.tsx`; tried by the director with
    synthetic pointer events: legal system marked, activation asked). It also stays on the token pile on the board (`TacticPool.tsx`). After a
    drop the same choice as after a click appears; leaving it takes the token back.
  - Moving the map: the board goes far to the left but not to the right. The scroller starts at 0, which is already the centred board,
    and has room on the right side only. At "Fit" in a 1051 px window: equal gaps of 187 px, 924 px of travel one way and 0 the other;
    that extra width is the player area section under the board (`hudSection`, wider than the window). When zoomed in, the left
    side of the board also cannot be pulled out from under the player list. Wanted: the same travel left and right around the centre at every
    zoom, enough to bring any edge hexagon out from under a column; start and "Fit" stand on the centre (decision 33).
    `useWheelZoom`, `useScrollToPlanet` and `useScrollToReplayHighlight` compute scroll positions and have to stay right.
  - Command token piles on the player fields of the board (`FleetTokenStackBase.tsx`, a fixed step of 20 per token; Armada and Mahact variants
    beside it): with many tokens (the user's shot shows 10) the pile runs out of its hexagon and nothing can be told apart. Any count fits inside
    the hexagon, the number is easy to read, the three pools are told apart, and few tokens still look like a pile of tokens. Armada
    (+2), Mahact's foreign tokens and picking up the own top tactic token keep working.
  - Victory points in the player list (`GameScreen/Seats.tsx`, `.vp`): plain numbers now. They get a fine lettering or fill of their own, and the
    leader a different one than the rest. Leader = most points; with a tie all of them, at 0 nobody. Told apart not by colour alone.
- Known prototype gaps to solve here: the fan has no recipient choice for the law Checks and Balances, and two strategy cards
  per player (games with few players) were never tried, neither in the fan, the player list nor the table card.
- Code to replace or restyle:
  - Header rows: `frontend/src/layout/SiteHeader.tsx`, `frontend/src/pages/GameMapPage.tsx` (tab row, `TabsControls` at 234),
    `frontend/src/domains/game-shell/components/TabsControls/TabsControls.tsx`,
    `frontend/src/domains/game-shell/components/ResourceBar/ResourceBar.tsx` (own tactic tokens are dragged to activate a
    system: keep that). Everything these rows offer stays reachable (decision 20).
  - Height constants: `--map-viewport-top` in `frontend/src/styles/themeSharedTokens.css:25-33` and `:214-235` (pinned in
    `frontend/src/styles/zIndexVariables.test.ts:236-244`), `APP_HEADER_HEIGHT` in `frontend/src/shared/ui/AppHeader.tsx:11`,
    `VIEWPORT_TOP` in `frontend/e2e/audit/windowChecks.test.ts:32`.
  - Players: `frontend/src/domains/game-shell/components/GameStatePanel.tsx` (`buildSeats` 204, `TurnOrder` 419; it also uses
    the picker's `panel` layout).
  - Actions: `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx`; the end-of-turn window and
    `expeditionButton.ts` rules (T-0863) keep working.
  - Strategy fan: `frontend/src/domains/game-shell/components/StrategyCardTable/StrategyCardTable.tsx`,
    `frontend/src/shared/ui/StrategyCardPicker/StrategyCardPicker.tsx` (recipient choice 224 and 392-412).
  - Activity: `frontend/src/domains/game-shell/components/ActivityPanel/` (grouped passers: `describeActivity.tsx:264-282`,
    `:993`, `:1432`). Structure per `docs/UI_DECISIONS.md` (c); no effect may disappear from the feed.
  - Board centring and fit: `frontend/src/domains/game-shell/components/layouts/PannableMapView.tsx` (decision 33).
  - Shared windows, colours and frames only: `frontend/src/shared/ui/AppModal.tsx`, `DecisionFrame`, `Surface`, `Panel`,
    `frontend/src/shared/ui/hudChrome.module.css`, `frontend/src/ds/FullscreenWindow.tsx`.
- Portraits: `portraitCandidates` in `frontend/src/domains/setup/FactionBackdrop.tsx`; files are large, check the load.
  The prototype knows where the face is for six factions only (`FACES` in `art.ts`); every faction needs a good crop. A
  faction without a portrait falls back to its emblem.
- Tutorial steps point at `tutorialTarget(...)` elements: every target on a replaced part moves to its new place.
- Hard limits: `docs/UI_DECISIONS.md`, `frontend/src/ds/STYLE.md`, layers only from
  `frontend/src/styles/zIndexVariables.css`, 12 px font floor, ARIA-role tests, no backend or request changes. No TI Digital art.
- Online beta runs beside this on `main`: do not touch `frontend/src/pages/MainMenu.tsx`, `frontend/src/main.tsx`,
  `frontend/src/domains/account/**` or `frontend/src/api/actorIdentity.ts`.

## Steps

1. Baseline shots at 2560x1440: your turn, another player's turn, tactical action, strategy pick (yours, theirs, set aside),
   a decision window, battle.
2. The game screen in style D with the corrections above. The parts it replaces are deleted, not hidden.
3. Shared windows take the new colours and frames; their layout and behaviour do not change.
4. Shots of the same states, plus two strategy cards per player, Checks and Balances, and an empty and a large hand. The
   orchestrator starts the game from the worktree and the user judges it.
5. Round 2: every point of "Round 2" in `## Context`. Start with a look at all decision and reaction windows side by side (one offer,
   several at once, required, trade, card from the hand, top banner, inside battle) and make them one family.
6. Shots before and after at 2560x1440, 1920x1080 and 1366x768, plus the smallest and largest UI scale: click on a system, running tactical
   action, production, both columns folded, strategy pick, own card open with Play, chat open, player areas, map moved to both ends, a pile of many tokens, one and several
   reactions. The orchestrator starts the game from the worktree and the user judges it again.
7. After the yes: tests, E2E selectors, tutorial targets, `frontend/src/ds/STYLE.md` and `docs/UI_DECISIONS.md` (c)-(e), (j).

## Done when

- The user accepts the screen in the running game.
- Decisions 13-43 hold on the main screen, and nothing the old header rows offered is lost.
- Players and activity are readable over their background, also when the board is zoomed under them.
- In the strategy phase the phase, the task and the choosing player are clear at a glance, the fan touches neither the dock
  nor the player list, and the map is reachable and back by mouse and keyboard.
- Checks and Balances and two strategy cards per player work.
- The action wheel has the same size and place on every player's turn.
- A reaction banner that arrives at any time is visible and usable; nothing covers the top bar.
- Nothing overlaps or clips at 2560x1440, 1920x1080 and 1366x768.
- Battle and invasion keep their graphics and box layout, with the same hand dock.
- Round 2: a click on a system leaves Activity in place and offers Activate and More info; the tactical panel comes only after the
  activation and leaves both Activity and the wheel reachable, also at the largest UI scale.
- The player list and Activity fold and unfold by mouse and keyboard, and the choice survives a reload.
- The strategy card can be played from the card itself; the chat never covers it.
- The highlight of the active system stays exactly on its hexagon in every frame while the map is scrolled and zoomed.
- Both variants of the strategy pick work at the three sizes and stand clearly higher than today; no card is covered by the hand,
  the guide or a column.
- Every function on the "has to come back" list is reachable; `## Result` has a table: function, where it is now, how it was checked.
- The reaction banner and the Decisions column can be moved, open next time where the player left them, and reset with the other windows.
- A command token dragged from the top bar or from the own pile onto a system starts the activation.
- The map can be moved equally far left and right from the centre at every zoom, and any edge hexagon can be brought clear of the columns.
- Token piles of 0 to 16 tokens, also with Armada and Mahact's Edict, stay inside their hexagon with a readable number.
- The points leader is recognisable at a glance, also with a tie.
- Moving between the board and the player areas has no visible jump; with reduced motion nothing slides or pulses.
- Every decision and reaction window has the same order of parts, and required ones are told apart in the same way everywhere.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src
npx vitest --run src
npm run build
npx playwright test e2e/window-slots.e2e.ts e2e/tactical-flow.e2e.ts e2e/network-game.e2e.ts e2e/tools.e2e.ts e2e/training-game.e2e.ts
```

## Out of scope

- The transaction window (T-0866), new layouts of the full views and decision windows, production, council, setup, battle
  layout, map tiles, main menu, card art, pick rules, backend.

## Progress

- Done: Steps 1-4. Nothing is committed; everything is in the worktree on branch `ui-refactor`.
- The user judged it on 2026-12-23: the style stays, with the corrections of round 2.
- Steps 5 and 6 are done, with the user's correction (the pick is a fan again). Next: the user judges it; Step 7 after the yes (list at the end of Result).
- Round 2, written and looked at in the game: decision windows as one family with a movable reaction
  banner; outline of the active system in `MapTile.tsx` (`Ring` is gone); map travel left and right (`useBoardCentre.ts`);
  `ActivationConfirm.tsx` with Activate and More info; tactical panel under Activity only while an action runs; folding
  (`columnFold.ts`); head of the player list (`TableStatus.tsx`), points and leader; reasons on blocked wheel buttons and the End turn
  pulse (`Wheel.tsx`); Play on the own card (`MyCard.tsx`); pick variants `?pick=a|b` (`StrategyPick.tsx` replaces
  `StrategyFan.tsx`); 100% zoom; own cards over full views; smooth move to the player areas (`[data-hud-side]` in
  `gameScreen.css`); chat above the card; `?` at the wheel, the pick, the map tools and Undo / Hold / Boosts.
- Round 2, also done: token piles (`FleetTokenStackBase.tsx`); on low screens the wheel lies down to one icon row while an action
  runs (`Wheel.module.css`). Checked in the game: click on a system, folding and reload, areas move, own card, chat, pick a / b at
  three sizes, run at three sizes.
- Round 3 (decisions 66-68 on `main`), started 2026-12-23. The user plays on 5283 and 5285: never restart or reset them. Own scenes:
  action on 5294, strategy on 5295 (backends 8121, 8122). Order: strategy pick (variant `b`, existing info window, Confirm choice),
  Activity fade with its background, columns folding sideways with edge tabs; shots into `round3/`; then `### Round 3` in Result.
- Blitz in Build, checked on 5294: it stays (45 s, also after a reload) because the server says so. `hold_rewind.just_passed`
  (`src/core/hold_rewind.py:174`, RULES 53.7) offers a card whose window passed with the last step; `src/api/routers/action_cards.py:54-65` sends
  `playable: true, hold_seq`. Not from T-0867. Real bug behind it, also in `HEAD`: Play from the Decisions column answers 422, because
  `offers/AbilityPrompts.tsx:353` opens the form without `seq`; the hand dock passes it (`BottomHandDock.tsx:540`, `:923`).
- **The user accepted the screen on 2026-12-23 ("yes, it looks nice").** Round 3 and the top bar at UI scale 1.5 are done (see Result).
- (A) done in code and looked at (mocked states, `rare-*` shots): `SecondaryQueueChip.tsx` ("Queue" / "Follow" / "Pass", filled hexagon when queued), four tools fit
  the same cell; also found and fixed: "Passing: This combat" cut in the wheel, the hint plate under the list of two strategy cards, labels against the seal
  (`Wheel.module.css`), hand tabs as bare numbers at a narrow hand, hand limit notice across the tools (`gameScreen.css`).
- (B) done: the 12 red tests (all intended changes), new `SecondaryQueueChip.test.tsx` and `TableStatus.test.tsx`; tutorial targets walked in the game: new target
  `menu` (Settings, Bug, Guide, Sound and Chronicle lie in the closed menu), texts of `tourSteps.ts`, `tutorialContent.ts`, `microHelps.ts`, `guides/reactions.ts`.
- E2E: selectors rewritten in all specs and audits (names from the new screen; helpers `openMenu`, `strategyPick` in `e2e/fixtures.ts`). Passed: `window-slots`, `tactical-flow`.
  `tactical-flow` found a real bug, fixed: after a battle the tactical panel mounted twice (own frame, then the column) and sent `step/next` twice, the second got 422;
  `TacticalActionWindow` now has `docked` and waits for the column (`TacticalActionWindow.tsx`, new test). Also returned to the screen: skipped steps in the step row
  (`GameScreen/Tactical.tsx`) and the name of the invasion sub-step (`InvasionOverlay.tsx`), both lost with the old top-bar trail.
- E2E all green one at a time: `window-slots`, `tactical-flow`, `training-game`, `tools`, `network-game`, `board-rotation`, `solo-game`, `popover-scale`. "Everyone passed" test,
  `STYLE.md` and `UI_DECISIONS.md` (a)-(e), (j) done. Own servers 5287, 5294, 5295 stopped. Left: unused code, full tsc/eslint/vitest/build, `### Step 7` in Result.
- Other players' hands checked in the browser and covered in `network-game` (see `### Step 7`). `### Step 7` is complete; nothing left for this ticket but the review.
- Start a scene with `node scripts/ui_refactor_dev.mjs <scene> --reset --port=5283` from the
  worktree root. Scenes: action, others, strategy, battle, decision, checks, two, twoact, large, production.
- Rework round 1 started 2026-12-23 (list at the end of the ticket). A1: checked first, the buttons never rendered on a phone at `HEAD`.
- Rework round 1: code and unit tests of A2, A3, B1-B4, C, D1-D4 are written (tsc, eslint and the touched test folders pass). A1 is not a loss: at HEAD the condition was isMobileDevice() && !isMobileDevice(), and computeMapZoom ignores the ladder on a phone. Next: shots into round4/ (own scenes 5294 strategy, 5287 action), full vitest, build, Playwright one by one, Result.
- Rework round 1: E1 (`ActivationConfirm.tsx`, 200 px wide, 69 px high) and E2 (`--line` in `gameScreen.css`) are done and looked at in `round4/`; the Result below is
  written. Full QA has run (see the Result). Nothing left but the review and the user's word on E1 and E2.

## Result

### Rework round 1 (result)

Shots in `fuzz_reports/ui-refactor/t0867/round4/`.

**E. The user's two new points**

- E1 bubble: 328x132 -> at most 200 wide, 69 high. Name; token with "5 → 4", Activate, More info as an icon with a name and a tooltip. Warfare says
  "Warfare: no token placed" (157x86), Il Na Viroset "both tokens return, your turn ends" (200x102). A long name wraps to two lines (86 high).
  48 px targets for a finger. Enter, Escape, click outside, focus, pointer and clamping are unchanged. The `tileMenu` is as wide (194) with the
  same small text, so it stays. `ActivationConfirm.tsx`, `.module.css`. Tests: `ActivationConfirm.test.tsx`, `MapTile.activation.test.tsx`; no e2e selector
  changed. Shots: `bubble-before-*` / `bubble-after-*`, `-long-*`, `-warfare-*`, `-edge-*`, `-edge-tooltip-*`, `-viroset-1920`, `-phone`, `tile-menu-1920`.
- E2 proposal: the 1 px contour of the dock is gold on its top edge and fades to the old grey down the sides. One value, `--line` in `gameScreen.css`;
  the comment there gives the old one. No test (looks only). Shots: `dock-before-*`, `dock-after-*` (dark board), `dock-bright-1366`, `dock-bright-1920`.

**A. Functions**

- A1 **is not a loss, nothing built.** At `HEAD` the condition was `isMobile && !hideZoomControls`, and `hideZoomControls` is `isMobileDevice()` too, so the
  buttons never rendered on a phone; `computeMapZoom` ignores the zoom ladder there. Shot: `phone`.
- A2 `OpenGames.tsx` in the menu, only when there is another game: switch, rename, close; Escape leaves the name first, then the menu.
  Test: `ScreenMenu.test.tsx`. Shots: `menu-games-2560`, `menu-games-1366`, `menu-games-rename-2560`.
- A3 `useTurnActions.ts`: the true reason for another player's turn, another phase, a running tactical action and an open reaction window.
  Test: `TurnControls.test.tsx`. Shot: `reason-other-phase-2560`.

**B. Behaviour**

- B1 `useStrategyPicker.ts`: the recipient belongs to one pick of one picker. Test: `StrategyCardPicker.test.tsx`.
- B2 `utils/zoom.ts` (`nextZoom`), `appStore.ts` (`fitZoom`): from Fit, + and - go to the next step around the real zoom. A saved 40% is an ordinary 40%.
  Test: `appStore.test.ts` (small and large window). Shots: `zoom-1366-*`, `zoom-2560-*`.
- B3 the mount effect in `GameScreen.tsx` and `initialRailOpen` with its stored value are gone; the full log starts closed. Its old test went with it.
- B4 `ScreenMenu.tsx` closes when the focus leaves it. Test: `ScreenMenu.test.tsx`.

**C. UI scale (plan decision 69)**

- `uiScaleFor` in `state/uiScale.ts`, used by `useUiScale`, `main.tsx` and Settings: 115% at 1280x720, 125% at 1366x768, 150% from 1920x1080. The stored
  choice is kept; Settings says "This window fits 125%; 150% is kept." The phone keeps its range. Tests: `uiScale.test.ts`, `SettingsModal.test.tsx`.
  Docs: `UI_DECISIONS.md` (i), `STYLE.md`. Shots: `pick-1280-stored150*`, `pick-1366-stored150*`, `pick-1920-ui150*`, `settings-1366-stored150`,
  `settings-1920-same-browser` (the same window made larger).

**D. Small**

- D1 `coachHint.ts` says Activity. D2 the heading "You can also use" and the bar of Decisions are opaque (`AbilityPrompts.module.css`), shots
  `decisions-90-1920`, `decisions-90-2560` (the row in the panel is faked in the browser). D3 all listed leftovers removed or corrected. D4 ticket text corrected, the script stays on disk only.

**QA**

- `npx tsc --noEmit -p tsconfig.app.json`, `eslint src e2e`: clean. `npm run build`: OK.
- `npx vitest --run src`: 512 files and 4079 tests passed; 2 files fail to load, `fxGeometryViews` and `fxSheetsViews`, for the CRLF reason given in Step 7.
- Playwright, one spec at a time on 8135/5335, all passed: `tactical-flow` (1), `popover-scale` (2), `window-slots` (2), `tools` (3), `training-game` (1),
  `network-game` (3).
- Skipped: backend QA (no backend change); `solo-game`, `board-rotation` and the audits (not in this round's list, last run in Step 7 or not at all).
- Mocked in the browser for the shots, not real games: the long name, Il Na Viroset, the tokens for `tile-menu-1920`, the Decisions row, the open games.
  The Warfare, long-name, edge, Il Na Viroset and phone bubbles were opened through the store, not by a click.

**To decide:** E2 is a proposal: keep the gold line or not (user).

### Step 7

**Queue chip and rare states (A)**

- `SecondaryQueueChip`: a hexagon tool in the row with Undo, Hold and Boosts: "Queue", then "Follow" or "Pass", filled while queued.
- Looked at with mocked states (`rare-*` shots). Fixed there: "Passing: This combat" cut in the wheel, the hint plate under the list of two
  strategy cards, wheel labels against the seal, hand tabs as bare numbers in a narrow hand, the hand limit notice across the tools.

**The 12 red tests: all intended changes, no lost function**

- `ActivationConfirm` (5) and `MapTile.activation` (3): the question at the system is new: cost, Activate, More info; a click outside or Escape cancels.
- `ReactionPauseBanner` (2) and `ReactionBannerShell` (2): Pass is on the wheel, the heading is new, and the opaque background has another variable.
- New tests: `SecondaryQueueChip`, `TableStatus` (whose move and why), `Tactical` (current, done and skipped steps), "Everyone passed"
  unfolds to the names, the sub-step in the invasion heading, the tactical panel mounts once.

**Real bugs found by the specs, fixed**

- After a battle the tactical panel mounted twice and sent `step/next` twice; the second got 422 (`TacticalActionWindow.tsx`, `docked`).
- Skipped steps and the name of the invasion sub-step had disappeared with the old top-bar trail; both are back (`Tactical.tsx`, `InvasionOverlay.tsx`).
- The guide callout covered the open menu, so "Report bug" could not be clicked. The old header's `data-header-disclosure` marker is back
  (`ScreenMenu.tsx`), with the layer `--z-header-disclosure`; pinned in `tools`.
- A reaction banner covered the heading of the strategy pick and "See the map". Heading and cards now start under the banner (`StrategyPick.module.css`).
- A long system name was cut in the tactical panel; the Activity tab lay over its top edge.

**Tutorial:** every target walked in the game. Settings, guide, bug report, sound and chronicle now point at the menu (new target `menu`); texts
use the names on the screen; the hint for Build no longer names a button that does not exist.

**Other players' hands** (two browsers, network game): work, no change in the code.

- The hand lies on the same tile to 0.1 px, both ways, on tiles 000, 101, 104, 201, 204 and 103: 1366x768 with Fit against 1920x1080 at 75%, 90% and Fit.
- Onto the top bar, tokens, player list, Activity, wheel, hand, map tools and own card: exactly one message, "no pointer", and the hand is gone for the other player.
- The empty table beside the board still counts, up to the window corners.
- `network-game` had this check in one direction at one window size. Now: both directions, two window sizes, two tiles, and Activity as the panel. Its helper
  `boardZoom` ignored the scale of the interface in small windows and is corrected. Shots: `round3/s7-hands-guest-fit`, `s7-hands-guest-zoomed`.

**Overlaps looked at again** (2560, 1920 and 1366 at scale 1; 1366 at 1.5 and 0.75; 2560 at 1.5): the Hold panel and the reason plate stay in the
window and off the wheel. The Boosts panel was not opened there: that scene has no boost.

**Docs:** `frontend/src/ds/STYLE.md` (edges, small windows), `docs/UI_DECISIONS.md` (a), (c), (d), (e), (j). `scripts/ui_refactor_dev.mjs` is not committed: it needs local saves and stays on this disk only.

**QA**

- `npx vitest --run src`: 511 files and 4044 tests passed; 2 files fail, `fxGeometryViews` and `fxSheetsViews`. Only cause: this worktree has
  `scripts/fx-sheets.mjs` with CRLF at its `#!` line. Read with LF, all 21 tests in them pass.
- `npx tsc --noEmit -p tsconfig.app.json` and `npx eslint src e2e`: clean. `npm run build`: OK.
- Playwright, one spec at a time on 8135/5335, all passed: `window-slots` (2), `tactical-flow` (1), `network-game` (3), `tools` (3, twice in a row),
  `training-game` (1), `solo-game` (4), `popover-scale` (2), `board-rotation`. After the last two fixes (menu layer, pick under the banner) only
  `tools` and `training-game` ran again. `tools` waits up to 30 s for the first cards: with some random factions 10 s was too short.
- **Skipped**: backend QA (no backend change); the audits `monkey.playtest` and `windows.audit` (selectors updated and linted, not run);
  `milty-draft`, `opening` and `shell.audit` (not changed, not run).

### Round 3 (decisions 66-68)

Nothing is committed. It replaces what Round 2 below says about the pick, the Activity fade and folding. Shots: `fuzz_reports/ui-refactor/t0867/round3/`.

| Point | Now | Checked |
| --- | --- | --- |
| Strategy pick | `StrategyPick.tsx`: only the fan of `b`. Variant `a`, `?pick=`, the text panel and Take are deleted. A click opens `StrategyCardDetailsCard` with **Confirm choice** at its foot. Another card switches the window; the same card, Escape or a press outside closes it, and that press does not reach the map. A taken card, or any card out of turn, has no button | `pick-{rest,leadership,warfare,imperial,taken}-*` at 2560, 1920, 1366, UI scale 0.75 and 1.5; `StrategyPick.test.tsx` |
| Place of the window | Centred under the fan, always the same place. It covers neither the heading, the hand nor the open card | all 8 cards opened and measured at 1920, 1366, 0.75 and 1.5 |
| Low screens (1366x768, scale 1.5) | The window is wider and the two abilities stand side by side, with the button under the second. At 1.5 it covers the lower tips of the other cards | `pick-*-1366`, `pick-*-ui150` |
| Checks and Balances | Names beside the button, which is disabled with "First choose who gets it" | `pick-checks-*`, `pick-checks-named-*`. At scale 1.5 the card's text scrolls about 50 px; the button stays in view |
| Keyboard | Enter opens the window, Tab reaches the button, Escape gives the focus back to the card | in the game and in the test |
| Activity fade | `Log.module.css`: the text fades first, then the ground goes with it down to the bare board; the top is at full strength | `activity-fade-bright-1920` (board at 100%) |
| Folding | `EdgeTab.tsx`, `columnFold.ts`: players go out left, Activity out right; a tab with icon and name stays, Activity's with "N new". Arrows point the way of the movement. The map tools move to the left edge under the tab | `fold-{open,both,tactical}-*` at five sizes, `fold-moving-1920`, `fold-tactical-peek-1920`; focus there and back, stored choice, player areas, reduced motion; `Log.test.tsx` |
| Tactical action | Activity goes out the same way; its tab has a row of its own over the panel and covers neither it nor the wheel | `fold-tactical-*` |
| `?` bubbles after T-0872 | At their buttons: pick heading, map tools, Undo / Hold / Boosts, wheel | `help-*` at 1920, 1366, 0.75, 1.5 |
| Top bar at a large UI scale (new, `HEAD` did not have it) | `TopBar.module.css`: the pages and the menu keep the right edge; the brand becomes "CE", the unit counts sit on their icons, the search field shrinks. All five pages, the menu and Settings clickable at 1920 and 2560 at 1.5, 1366x768 at 1, 1.25 and 1.5, also with relic fragments and two-digit counts. The menu's "Bug" has its word back there | `topbar-*`, `topbar-menu-*`, `topbar-player-*`, `topbar-HEAD-*` |
| Owner on a taken card, low screens | The name stands under the sign and higher, clear of the open window and of the next card | `pick-{rest,warfare}-ui150` |
| Tutorial | Hint, guide, tour and help say Click a card and Confirm choice; the guide's "read a card" step now counts the click | tutorial tests |

**Different from the order**: the window is not in `SmoothPopover`. It is the same card, placed in the layout under the fan, because a
popover moves and flips by itself and covered cards or the hand at 1366x768. `StrategyCardDetailsCard` only got an optional `footer`.

**Blitz in Build: not from T-0867, not changed.** The row stays (45 s, also after a reload), because the server sends it:
`src/api/routers/action_cards.py:54-65` with `src/core/hold_rewind.py:174` (RULES 53.7) offers a card whose window passed with the last
step, as `playable` with `hold_seq`. The real bug is in the frontend and also in `HEAD`: `offers/AbilityPrompts.tsx:353` opens the
form without `seq`, so Play from the Decisions column answers 422 "There is no open window for this card right now." The hand dock
passes it (`BottomHandDock.tsx:540`, `:923`). The column also says "Window open now", which is not true for such a card. Shots:
`blitz-in-build-1366`, `blitz-form`, `blitz-play-answers-422` (the last two from round 2).

**QA**: `tsc` and `eslint src --quiet` clean. `vitest --run src`: 4017 passed, 12 failed, 6 of 510 files red: the same 12 tests and 2 files as
in Round 2, all listed there. **Skipped**: `npm run build` (no new assets or Vite change), Playwright E2E (Step 7), backend QA.

### Round 2 (Steps 5 and 6)

Nothing is committed. Code is in `frontend/src/domains/game-shell/components/GameScreen/` unless a path is given. Shots:
`fuzz_reports/ui-refactor/t0867/round2/`. "Mock" = the reply was changed only in the test browser; the game was not touched.

| Point | Now | Checked |
| --- | --- | --- |
| Strategy pick, with the user's correction | `StrategyPick.tsx`: both variants are a fan. Hover, focus and pick lift a card by 10-16 px and straighten it a little; none grows. Text in a fixed panel. `a`: high on the screen, flat arc, owner's emblem on a taken card, text with Take under the fan. `b`: in the middle, tighter arc, text above the fan, Take under it, owner on a strip. Removed: the one-row and the large two-row versions | `after-pick-{a,b}-{2560,1920,1366}-{rest,hover,picked,taken}`, also `-checks`, `-two`, `-ui075`, `-ui150`. Tab, Enter, Escape, aside and back; reduced motion runs no animation |
| Heading of the pick | Hexagon ribbon, gold on your pick | same shots |
| Play on the own card | `MyCard.tsx`, same action and same condition as the wheel | `after-own-card` |
| Activity fades with age, readable on scroll | `Log.tsx` | `after-board` |
| Chat over the card | slot `chat` in `gameScreen.css`, opens above the card | `after-chat` |
| Board to player areas | columns stay mounted and slide out | `after-areas` |
| Active system | outline drawn in `map/components/MapTile.tsx`; the fixed `Ring` and its frame loop are gone, so it cannot lag | seen on the map while an action runs; not measured frame by frame |
| End turn pulse | `Wheel.tsx`, only when no action is left | `after-end-turn` (mock); no animation with reduced motion |
| Click on a system | Activate and More info in `ActivationConfirm.tsx`, Activity stays | `after-ask` |
| Tactical panel and production | in the place of Activity, which folds to its header; units come before the rules text; the wheel is one icon row on low screens | `after-production-{2560,1920,1366,ui150}` |
| Folding | `columnFold.ts`, players and Activity | `after-folded`, reload |
| `?` helps | wheel, pick, map tools, trade goods, tokens, tactical action, Undo / Hold / Boosts | placed; their position is T-0872 |
| Decisions as one family | same order of parts, `Optional` tag, one wording per meaning; an offer in the column no longer repeats in the top banner | `after-reactions-{2560,1366}` (mock, four at once), `after-decision`, `after-battle` |
| Reaction banner can be moved | grip, remembered place, kept on screen, double-click resets | `after-reaction*` (mock): move, reload, two corners, reset. "Reset window positions" itself not clicked |
| Map travel | `map/components/hooks/useBoardCentre.ts` | `after-map-left`, `after-map-right`: 853 px each way from the centre |
| Token piles | `FleetTokenStackBase.tsx` | `after-token-piles` (mock): 0 to 16 tokens, Armada, Edict |
| Points and leader | `Seats.tsx`: gold hexagon with a crown for the leader, all of them on a tie, nobody at 0 | every board shot; tie from the code only |
| Token drag | top bar and own pile | both by mouse; `after-pile-drag`: asks, Escape gives the token back |

**Has to come back**

| Function | Where it is now | Checked |
| --- | --- | --- |
| Whose move and why, combat and its system, step in a phase | `TableStatus.tsx`, head of the player list, from `waitReasons` | turn, pick, primary ability and combat in five scenes; scoring and voting only in the code (`src/core/actor.py:488-502`) |
| Answers still queued | `TableStatus.tsx` | code only |
| Who still owes a secondary | `Seats.tsx`, "Still to answer Politics" | `after-end-turn` (mock) |
| Speaker | `Seats.tsx`, token at the name | seen in the game |
| New entries in Activity | `Log.tsx`, "N new" on the folded header | code only |
| Why a button is blocked | `Wheel.tsx`: blocked buttons stay focusable and show the reason in a plate | hover and focus |
| Zoom to 100% | `MapTools.tsx` | `after-large-100` |
| Own cards from the full views | `TopBar.tsx`, "Your cards"; same access rule as before (local game or signed in) | `after-own-cards-full-view` (mock of a local game) |
| Way to the pick from the player areas | "Choose your strategy card" pill | `after-areas-pick`, there and back |
| Pick out of the way of dice scenes | `useDiceGate` in `StrategyPick.tsx` | code only |
| "Next player" in a loose agenda | `Wheel.tsx` and `ScreenMenu.tsx`; still reachable when a host opens the phase by hand | code only |

**QA**

- `npx tsc --noEmit -p tsconfig.app.json`, `eslint src --quiet`: clean. `npm run build`: OK.
- `npx vitest --run src`: 3933 tests passed, 12 failed; 6 of 505 files are red.
  - 12 tests on wording and behaviour changed on purpose, for Step 7: `ActivationConfirm` (5), `MapTile.activation` (3),
    `ReactionPauseBanner` (2), `ReactionBannerShell` (2). They expect the old question, Cancel, System details, Pass in
    the banner, the old heading and the old background variable (the banner is still opaque).
  - 2 files as before: `fxGeometryViews`, `fxSheetsViews` (CRLF at the `#!` line of `scripts/fx-sheets.mjs`).
- New test: the production rules text comes after the units (`ProductionPanelBody.test.tsx`).

**Skipped**: Playwright E2E (selectors are Step 7), backend QA (no backend change), 3 and 8 players, UI scale 0.75 and 1.5
only at 2560x1440.

**To decide**

- (Done in Round 3: the user chose `b`, `a` is deleted.)
- The director: several offers show in the server's order, so a required one can wait behind an optional one ("+3 more").
  The ticket forbids changing the order.

### Steps 1-4

**Screen** (`frontend/src/domains/game-shell/components/GameScreen/`, new): top bar and menu, map tools, player list with
portraits, own card, activity and full log, tactical column, action wheel, strategy fan, `gameScreen.css`. Mounted from
`PannableMapView.tsx` and `GameMapPage.tsx`. The phone keeps the old header, player panel, card table and `TurnControls`.

- Turn and tactical logic moved out of the old panels: `TurnControls/useTurnActions.ts`, `TurnControls/TurnDialogs.tsx`,
  `TacticalActionWindow/useTacticalRun.ts`.
- Portraits: `shared/ui/factionPortrait.ts` has a face position for each faction; no picture means the emblem.
- Strategy fan: heading with phase and task, only the board dims, the arrow sets the cards aside and back, recipient chips
  for Checks and Balances, two cards per player in the fan, player list, own card and wheel.
- "Everyone passed" (or "Everyone but X passed") unfolds to the names: `ActivityPanel/describeActivity.tsx`.
- Production in the right column: catalogue scrolls, End action wraps; the wheel hides there on low screens
  (`ProductionPanelBody.module.css`, `Tactical.module.css`, `Wheel.module.css`).
- Deleted: `FloatingMapToolbar/`, `shared/ui/map/ZoomControls.tsx`, and desktop-only code in `TurnControls.tsx`,
  `activityRail.ts` and `MapUI.module.css`. `DevSlotsPage` has its own rail styles now.
- Tutorial: one hint text and the "card picked" condition for two cards (`coachHint.ts`, `useCoachContext.ts`).

**Shared windows**, colours and frames only: `ds.module.css`, `FullscreenWindow`, `AppModal`, `DecisionFrame`, `Surface`,
`Panel`, `hudChrome`.

**Shots**: `fuzz_reports/ui-refactor/t0867/` in the worktree, 15 `before-*` and 68 `after-*`, at 2560x1440, 1920x1080 and
1366x768.

**QA**

- `npx tsc --noEmit -p tsconfig.app.json`: clean. `npx eslint src`: no errors (run with `--quiet`, so warnings not listed).
- `npx vitest --run src`: 503 files and 3945 tests passed, 2 files failed: `src/pages/fxGeometryViews.test.ts` and
  `src/pages/fxSheetsViews.test.ts`. Both stop on a syntax error at the `#!` line of `frontend/scripts/fx-sheets.mjs`,
  which this worktree checked out with CRLF. This ticket does not touch that file. Not run on `main` to compare.
- `npm run build`: OK.
- `fitBoard.test.ts` lost the cases for deleted code; `BottomHandDock.test.tsx` uses the new tab names.

**Skipped**: Playwright E2E (selectors change in Step 7), backend QA (no backend change).

**Step 7, after the yes**

- The 12 red tests listed under Round 2.
- Of the new `GameScreen/` components only `StrategyPick` and `Log` have tests of their own. Neither has the unfolding "Everyone passed" line.
- E2E selectors on replaced parts: `e2e/audit/monkey.playtest.ts:490`, `e2e/audit/windowChecks.ts:142`,
  `e2e/audit/windows.audit.ts:251` ("Strategy Cards on the table" is phone only now), `e2e/network-game.e2e.ts:45` ("Main
  menu"). To check: `shell.audit`, `board-rotation`, `milty-draft`, `tactical-flow`, `tools`, `training-game`,
  `window-slots`.
- Walk through the tutorial targets; update `frontend/src/ds/STYLE.md` and `docs/UI_DECISIONS.md` (c)-(e), (j).

### Opus shot check (orchestrator, written before the Muse reviews were opened)

18 shots of `round3/` opened: `pick-rest-1366`, `pick-warfare-{1920,ui150}`, `fold-open-{2560,ui075}`, `fold-tactical-{1366,1920}`,
`rare-wheel-{agenda,technology}-1366`, `rare-hold-open-1366`, `rare-hand-limit-1366`, `rare-queue-follow-1920`, `rare-tabs-dots-{ui150,1366-ui150}`,
`topbar-1366-ui150`, `s7-hands-guest-zoomed`, `s7-tour-story-3`, and `s7-e2e-battle`. Centring, top bar, wheel, hand and columns are right at 1366,
1920 and 2560 and at scale 0.75 and 1.5 on 1920. The other player's hand is seen on Mecatol Rex.

1. 1366x768 at scale 1.5 (`topbar-1366-ui150`): the pick heading covers the "100%" map tool and its `?` lies under Activity.
2. `tutorial/coachHint.ts:205` says "Event log"; the panel on the screen is called Activity.
3. Nit (`s7-hands-guest-zoomed`): over a bright board at 90% the tile number shows through the line "You can also use 1" of Decisions.

The Blitz bug under "To decide" is already fixed on `main` (T-0873, `fbd31193`); no file of this ticket changed on `main` since the base.

### Rework round 1

After both reviews (Muse Ember) and the shot check. The look stays accepted. The orchestrator checked A1-A3 and B1-B2 in the code; the designer verifies the rest and says so if a point is wrong.

**A. Functions lost**

1. Phone: the zoom buttons are gone (`HEAD` `PannableMapView.tsx:294`, `isMobile && !hideZoomControls` -> `ZoomControls`), and nothing replaces them:
   `MapTools` is desktop only. Bring them back on the phone.
2. Desktop: the list of open games of the old header (`GamesBar` -> `HeaderMenu`: switch, close, rename) has no place. Put it where it costs no
   space, e.g. in the menu, shown only if there is something to switch to.
3. `useTurnActions.ts` `why.activate` / `why.component`: outside your own action turn they give a false reason. Give the true one: another player's
   turn, other phase, tactical action running. Test the cases.

**B. Wrong behaviour**

1. `useStrategyPicker.ts:84`: the recipient of Checks and Balances survives into the next pick. Reset it after a pick and when the picker changes. Test.
2. Zoom from Fit: `FIT_ZOOM = 0.4` stands for a computed zoom, so + and - (buttons, keys, wheel) go to 0.5 / 0.3 whatever Fit really is. From Fit, +
   goes to the next ladder step above the real zoom and - to the next one below. Saved 40% from before must not become a trap. "100%" as the button
   back to full size is fine. Test with a small and a large window.
3. `GameScreen.tsx:34` closes the full log in a mount effect, so "Full log" can lose the race if the map was not mounted. Drop the effect together
   with the dead stored value (`activityRail.ts` `initialRailOpen`), if nothing else reads it.
4. Menu: Tab out of the open menu leaves it hanging; the old one closed on `focusin`.

**C. User decision 2026-12-23** (plan decision 69 on `main`):

> 69. A large UI scale is not supported in a small window (user, 2026-12-23). The slider ends at the highest 5% step at which the
>     layout viewport stays at least 1280x720 (never below 100%): 125% at 1366x768, 115% at 1280x720, 150% from 1920x1080 up. The
>     stored choice is kept and comes back in a bigger window; the phone layout keeps its range. Built in T-0867.

Do not repair the 1366x768 / 1.5 layout; limit the scale.

- Top value: the highest 5% step, never below 100% and never above 150%, at which the layout viewport (`inner size / (auto x slider)`) is at least
  1280x720. The phone layout keeps its present range.
- One pure function in `state/uiScale.ts`, used by `useUiScale`, the first paint in `main.tsx` and Settings.
- The stored choice is not overwritten: in a bigger window 150% is back. Settings shows the value in force and one short line why it cannot go
  higher; Reset works as before.
- Tests: the limits, resize there and back, a stored 1.5 in a small window, rounding exactly at 1280x720. Update `docs/UI_DECISIONS.md` (i) and
  `STYLE.md`. Layout code that serves only more than 125% at 1366x768 may go if nothing else needs it.

**D. Small**

1. `tutorial/coachHint.ts:205` says "Event log"; the panel is called Activity.
2. Decisions panel: over a bright board at 90% the tile number shows through the line "You can also use 1" (`s7-hands-guest-zoomed`).
3. Dead or untrue: `.current` in `ThemeSwatches.module.css`, the source-text assertions in `BottomHandDock.test.tsx:290-293`, the comment in
   `windowSlots.css:33`, the Pass claim in `ReactionPauseBanner.tsx:111`, Polish and outdated comments moved into `TurnDialogs.tsx`, the literal
   `z-index: 5` in `Tip.module.css`.
4. `scripts/ui_refactor_dev.mjs` will not be committed (needs local saves). Leave the file on disk; correct the ticket text.

**E. Two new points from the user (2026-12-23), done before the rest of the list**

1. Plan decision 70: the window on a left click on a system is much too large, it must be clearly smaller. This is the activation bubble,
   `domains/map/components/ActivationConfirm.tsx` + `.module.css` (now 328px wide, 14px padding, h5 title, a sentence, two large buttons).
   Orchestrator's target, adjust by eye: at most about 200px wide and about half of today's height. Suggested: system name in one line, the cost
   short (token icon with 3 -> 2 instead of a sentence), a small Activate button and More info as a small icon button with an accessible name and
   tooltip. Width may follow the content. Keep: name, cost, Activate, More info, Enter / Escape / click outside, focus, the pointer to the hex,
   clamping at screen edges. The Warfare and Il Na Viroset variants must still say what is different (no token placed; both tokens return and
   your turn ends), in few words; long system names must not break it. On the phone keep touch-sized targets. If the small left-click menu of a
   system that cannot be activated (`tileMenu` in MapTile) looks oversized next to it, bring it to the same scale. The System Dossier (right
   click / More info) is not part of this.
2. Plan decision 71: a gold accent on the hand dock; the user said "maybe", so this is a proposal. Restrained, e.g. a thin gold line on the dock's
   top edge or on the active tab; the existing `--ds-cta` family, no new colour. Gold still marks the next step, so it must not compete with the
   Activate / Confirm plate or with playable cards. Size, layout, tabs and cards of the dock stay. One place in the CSS, so it is one edit to
   remove if the user says no.

Tests: the bubble's tests and e2e selectors by role and name, behaviour assertions kept. Shots into `round4/`: bubble on a normal system, with a
long name, Warfare, at a screen edge, at 1366x768, 1920x1080 and 2560x1440, plus a before/after pair; the dock with the accent at 1366x768 and
1920x1080, over a dark and a bright board. Run `tactical-flow` too.

Blitz ("To decide") is fixed on `main` (T-0873, `fbd31193`): drop that point from the ticket.

QA: tsc, eslint src e2e, vitest src, build; Playwright one spec at a time on 8135/5335: `window-slots`, `tools`, `training-game`, `network-game`,
`popover-scale`, plus `tactical-flow` if its path is touched. Shots into `round4/`. Write `### Rework round 1` in Result with file, test and shot per
point, set `status: review`.

### Review of rework round 1 (Muse Ember): both APPROVE

- The user accepted the small activation bubble and the gold line in the running game (2026-12-23) and asked for the merge into `main`.
- A1 was a wrong finding of the first review, repeated by the orchestrator: at `HEAD` the phone never showed the zoom buttons. Muse withdrew it.
- Opus shot check: OK. Opened in `round4/`: `bubble-before-1920`, `bubble-after-1920`, `bubble-long-1366`, `bubble-viroset-1920`, `dock-after-1366`,
  `dock-bright-1920`, `phone`, `menu-games-1366`, `settings-1366-stored150`, `pick-1366-stored150-warfare`, `pick-1920-ui150-warfare`, `zoom-2560-2-plus`,
  `decisions-90-1920-close`. Not opened: the other shots of the round.

Left as nits:

- `OpenGames.tsx:13`: a rename can outlive the closed menu where a click does not focus a button (Safari) and takes one Escape.
- The Fit zoom before the first measure is written twice (`appStore.ts:186`, `boardFit.ts:21`).
- `useTurnActions.ts:200-223`: the reasons for Transaction, Expedition, Pass and End turn have no test of their own.
- `ActivationConfirm.tsx` measures itself only on opening; a token change while it is open at a screen edge can shift it by a few px.
- Fit below the lowest zoom step (very small window): "-" does nothing but looks live.
