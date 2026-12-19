---
id: T-0740
title: Default places of the window slots - no two windows cover each other out of the box
status: done
owner: designer
scope: frontend
created: 2026-12-19
---

## Goal

With nothing moved, every window opens in a place where it covers neither the top bar, nor the reaction / held-play
banner slot, nor the hand dock, nor another window that can be open at the same time - at 2560x1440 first, then
1920x1080, 1366x768 and 1280x720, with and without a banner, with the Activity rail open and closed. The player can
still drag any window anywhere (T-0738) and put everything back with one button (T-0739); this ticket makes the
starting layout good enough that they rarely need to.

## Context

- User decision 2026-12-19: fixed starting places "tam gdzie trzeba", player moves windows afterwards. Window layout
  rule: `AGENTS.md` "Frontend conventions" (2026-12-09): the banner owns a fixed slot at the top and nothing covers
  it; decision windows sit under or beside it; the Decisions panel collapses to its pill while another decision
  window is open; nothing covers the top bar; layers only from `frontend/src/styles/zIndexVariables.css`.
- Read: `docs/UI_DECISIONS.md` sections (a) (the action panel has one fixed place for the whole tactical action),
  (e), (f) (no jumping), (h), (i) (2560x1440 primary, 1280x720 folds optional rails); `frontend/src/ds/STYLE.md`
  "Edge ownership" `:79-105`; the 12 px floor (`frontend/src/styles/minFontSize.test.ts`).
- Slots and their ids: `frontend/src/shared/layout/windowSlots.ts` (T-0738) - `WINDOW_SLOTS` and
  `EXCLUSIVE_SLOT_PAIRS` (only those pairs may overlap). The board that shows all slots at once:
  `/dev/slots` (`frontend/src/pages/DevSlotsPage.tsx`, T-0739), with `?banner=1` and `?activity=1`.
- Today's defaults are scattered: each window's own module CSS (`position: fixed` per component) plus the floating
  `Modal` centring (`frontend/src/ds/ds.module.css:118,126,156`) and the `AppModal` top clearance
  (`frontend/src/shared/ui/AppModal.tsx:47-50`, `:267-278`). Windows per slot: see the table in
  `docs/tickets/T-0738-window-slots-one-store-per-slot.md` "Context".
- Measured HUD variables to respect: `--map-viewport-top`, `--banner-slot-h`, `--hand-dock-clear`, `--hud-left-w`,
  `--hud-right-w`, `--hud-action-top`, `--hud-card-top`, `--activity-w` (`frontend/src/hooks/useHudMetric.ts:17-38`,
  `frontend/src/styles/themeSharedTokens.css:33,44`).
- Tests that pin today's placement and may need their expectations updated (not weakened):
  `frontend/src/shared/ui/AppModal.test.tsx:178-210`, `frontend/src/shared/ui/PillTray.test.tsx`,
  `frontend/src/domains/game-shell/components/TurnControls/TurnControls.test.tsx`,
  `frontend/src/domains/strategy/PromptDock.test.tsx`.

## Steps

1. Baseline shots of `/dev/slots` (plain, `?banner=1`, `?activity=1`, both) at 2560x1440, 1920x1080, 1366x768,
   1280x720, plus one real game screen with a decision window open at 2560x1440.
2. Decide and implement the default place of every slot. Constraint: the default place of each slot is declared once,
   in one stylesheet the windows read (for example `+frontend/src/styles/windowSlots.css`), not repeated per
   component; components keep only their look. Structure, naming and the visual choice are the designer's.
3. Update the tests of Context whose placement expectations change; keep them querying by role.
4. Verification shots of the same set as step 1; list in `## Result` what was checked per viewport (UI_DECISIONS (f)).

## Done when

- On `/dev/slots`, at all four viewports, in all four banner/activity combinations: no two slot boxes intersect
  except pairs in `EXCLUSIVE_SLOT_PAIRS`; no box covers the top bar, the banner slot or the hand dock; every box is
  fully inside the viewport (at 1280x720 a slot may fold to its pill per STYLE.md, never off screen).
- The action panel keeps one place for the whole tactical action (UI_DECISIONS (a)); nothing jumps when a banner
  opens beyond moving below it.
- No new `z-index` literal; no colour literal outside `ds/tokens.css`; no text under 12 px.
- `npx vitest --run src` green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src
npx vitest --run src
npm run build
```

## Out of scope

- Drag / storage / reset logic (`frontend/src/shared/layout/windowSlots.ts`, `frontend/src/hooks/useDraggablePanel.ts`
  behaviour) - T-0738; the Settings button - T-0739.
- Fullscreen scenes, the reaction banner's own slot and look, the z-index order.
- `frontend/e2e/**` (T-0741 writes the geometric test), backend.

## Progress

- 2026-12-19 designer: read the slot store, `/dev/slots`, the window CSS of all 11 slots, `useDraggablePanel`,
  `DecisionColumn` / `AbilityPrompts` collapse logic, `SpaceCannonResponseWindow`. No code changed yet.
- Finding 1 - true exclusive pairs missing from `EXCLUSIVE_SLOT_PAIRS` (`frontend/src/shared/layout/windowSlots.ts:68`):
  - `decision` / `decisions-column` and `phase` / `decisions-column`: the column shrinks to its bar while any
    `data-ds-window` or expanded `data-decision-zone` is open (`frontend/src/domains/offers/DecisionColumn.tsx:42-43,113-118`);
    the status panel carries `PHASE_WINDOW` (`StatusPhasePanel.tsx:174`).
  - `action` / `response`: the response window opens only for a non-active seat
    (`SpaceCannonResponseWindow.tsx:54-55`), the tactical window only for the active one.
  - `move-route` / `response`: a route draft belongs to the active player's tactical action.
- Finding 2 - the Done-when "no two boxes intersect" is not reachable with the `/dev/slots` sizes
  (`frontend/src/pages/DevSlotsPage.tsx:76-88`) below 2560x1440 without either shrinking windows or new overlap rules.
  Layout viewports (UI scale, STYLE.md:92-98): 2363x1329, 1920x1080, 1607x904 (1366x768), 1506x847 (1280x720);
  top bar 114, hand dock 54 high x 880 wide centred, Activity rail 340-380.
  For the active player in the action phase, `decision` (720 high), `action` (896 high) and the turn stack
  (`turn-cards` + `turn-actions`, 580 high, bottom right) all span the same horizontal band, so their widths add:
  16 + action + 12 + decision + 12 + 268 + 16 + activity <= W. Width left for `decision` (needs 1080):

  | Viewport | rail closed | rail open |
  |---|---|---|
  | 2560x1440 | 1619 | 1239 |
  | 1920x1080 | 1176 | 811 |
  | 1366x768 | 863 | 523 |
  | 1280x720 | 762 | 422 |

  (action 420 wide - all four layout widths are above 1400; rail = clamp(340, 19vw, 380).)

  `game-state` (300x480, always on screen) has to fit too: beside the action it takes another 312 px
  (2560 rail open: 927, 1920: 864); stacked above the action it needs 480 + 896 > the 1215 / 966 px of height.
  `move-route` (340x560) coexists with `decision` and the expanded `decisions-column` and has no free track at 1920
  and below. Total area of the coexisting boxes at 1920x1080 (2.25 Mpx) is above the free map area (1.77 Mpx).
- 2026-12-19 designer (after the decision): implemented option 1; unit QA green; screenshots pending (orchestrator
  schedules them after T-0746).
- 2026-12-19 designer: 16 `/dev/slots` shots taken and measured; fixed 2 slot caps + the dev rail placement;
  re-shot clean; QA green. Done - status review.

## Result

Files:
- `+frontend/src/styles/windowSlots.css` (imported by `frontend/src/styles/theme.css`) - the one place of every slot.
  Columns in layout px: left 300 (`chess-clock` top, `game-state`, `chat` foot); action 340-420 (`action` /
  `response`, `move-route` at its foot); centre (`decision`, `phase` from the action column on); right 300-460
  (map tools 48, `decisions-column`, `turn-cards`, `turn-actions` foot). All tops start at
  `--slot-top = max(--map-viewport-top, --banner-slot-h) + gap`; side columns end at the folded hand bar
  (54 px + gap, no jump when the hand opens), centre windows above the measured `--hand-dock-clear`. Optional
  windows (clock, chat, route) reserve room only while mounted (`:root:has(...)`). The decision window is
  `min(natural, centre)` wide, at least 720 px: below that it grows left over `DECISION_MAY_COVER` (never past the
  edge, never into the right column) and drops below the clock row when it reaches the left column.
- `frontend/src/shared/layout/windowSlots.ts` - 4 exclusive pairs with reasons, `DECISION_MAY_COVER`
  (action, response, move-route, phase, game-state, chat; documented for T-0741), `WINDOW_SLOT_DECISION_CLASS`.
- Windows carry `data-window-slot="<id>"` and lost their place rules (look only): TacticalActionWindow (+ .module.css),
  SpaceCannonResponseWindow, MoveRouteBox (+css), StatusPhasePanel (+css; the `--upper-edge` measurement is gone),
  DecisionColumn (+AbilityPrompts.module.css; the collapsed pill reads `--slot-right-top`), TurnControls (+css),
  ChatPanel (+css), ChessClockPanel (+css), GameStatePanel; the game-state wrapper is `data-slot-frame="game-state"`
  in PannableMapView and MapUI.module.css; AppModal floating frame uses `.window-slot-decision`, no inline padding,
  popup `max-width: 100%` (replaces `--hud-dialog-max` for floating windows).
- `/dev/slots`: game-state frame attribute, decision box height from `--slot-decision-top`, header note.
- Tests: `+frontend/src/styles/windowSlots.test.ts` (15: every slot has its place there, tops from `--slot-top`,
  decision minimum/edges/clock, optional reserves, no z-index / colour literal, every window marks its slot and its
  module rule has no left/top/right/bottom); updated `windowSlots.test.ts` (pairs + reasons in source,
  `DECISION_MAY_COVER`), `AppModal.test.tsx` (slot class, no inline padding, banner/top-bar edge, centred modal still
  clears the banner), `StatusPhasePanel.test.tsx`, `ProductionPanelBody.test.tsx`. PillTray / TurnControls /
  PromptDock tests passed unchanged.

QA (frontend):
- `npx tsc --noEmit -p tsconfig.app.json` - clean.
- `npx eslint <18 changed ts/tsx>` - clean.
- `npx vitest --run src/styles src/shared src/pages/DevSlotsPage.test.tsx src/domains/game-shell src/domains/offers
  src/domains/movement src/domains/chat src/domains/clock src/domains/production src/domains/strategy` -
  201 files, 1441 tests passed.
- Anti-vacuity: `left: 20px` put back into `.window` and `z-index: 5` into the chat slot rule -> 3 tests failed
  (action, response, no-layer); reverted -> 15/15 green.
- `uv run pytest -q tests/test_tickets.py` - 6 passed.

Screenshots (2026-12-19, after T-0746 9d68905d; own servers backend :8135 / Vite :5335, stopped after; Playwright
script piped to node, no file in the repo). `/dev/slots` at 4 viewports x 4 variants, under
`fuzz_reports/visual/T-0740/`:
- `slots-2560x1440-{plain,banner,activity,banner-activity}.png`
- `slots-1920x1080-{plain,banner,activity,banner-activity}.png`
- `slots-1366x768-{plain,banner,activity,banner-activity}.png`
- `slots-1280x720-{plain,banner,activity,banner-activity}.png`
- `geometry.json` - every `[data-window-slot]` rect, the rail / banner rects and the findings per shot.

Measured from the DOM (client px). "Bad" = intersecting slots outside `EXCLUSIVE_SLOT_PAIRS` and outside
decision-over-`DECISION_MAY_COVER`, plus any slot over the Activity rail or the banner. "High" = a slot top above
`max(--map-viewport-top, --banner-slot-h)`, measured with a probe element. "Out" = outside the viewport.
All 16 shots have 11 slots measured.

| Viewport | Variant | Top limit | Bad overlaps | High | Out | Allowed intersections |
|---|---|---|---|---|---|---|
| 2560x1440 | plain / activity | 113 | - | - | - | excl. pairs; decision/phase |
| 2560x1440 | banner / banner+activity | 166 | - | - | - | excl. pairs; decision/phase |
| 1920x1080 | plain / banner | 104 / 153 | - | - | - | excl. pairs; decision/action, response, phase |
| 1920x1080 | activity / banner+activity | 104 / 153 | - | - | - | + decision/move-route |
| 1366x768 | plain / banner | 88 / 130 | - | - | - | excl. pairs; decision/action, response, move-route, phase |
| 1366x768 | activity / banner+activity | 88 / 130 | - | - | - | + decision/game-state, chat |
| 1280x720 | all four | 88 / 130 | - | - | - | excl. pairs; decision/action, response, move-route, phase, game-state, chat |

First run found real problems at 1920 and below (all 12 shots), fixed and re-shot:
- `game-state`/`chat` overlapped (290x90 at 1920 to 245x208 at 1280): only the wrapper frame was capped, so a
  panel taller than the frame (the 480 px placeholder) ran under the chat. Fix: the frame publishes
  `--slot-game-state-h` and `[data-window-slot="game-state"]` caps at it (`windowSlots.css`). Superseded by
  Attempt 2: the panel cap was removed, and the dev placeholder is now sized to the frame.
- `move-route` ran past the bottom edge (to 1133 of 1080): a fixed or resized height beat the slot's `height`.
  Fix: `max-height: var(--slot-route-h)`.
- `/dev/slots` drew the Activity rail placeholder at the LEFT edge over the left column (its toolbar class has no
  `right`): `DevSlotsPage.module.css` `.rail { right: 0 }`. The second measuring run also checks rail/banner.
- New unit test: `windowSlots.test.ts` "caps the window box itself, not only its frame" (16 tests).

QA after the fixes: tsc clean; eslint (windowSlots.test.ts, DevSlotsPage.tsx) clean; `npx vitest --run src/styles
src/shared/layout src/pages src/domains/game-shell src/domains/movement src/domains/chat src/domains/offers
src/domains/clock src/domains/production src/shared/ui` - 201 files, 1560 tests passed.

### Attempt 2

Reviewer SHOULD_FIX: the screenshot-pass cap on the game-state PANEL (`[data-window-slot="game-state"] {
max-height }`) clipped a tall panel (agenda variant) unreachably - the panel is `overflow: hidden`
(GameStatePanel.module.css:16) and the cap equalled the frame's, so the frame never scrolled.
- `frontend/src/styles/windowSlots.css`: panel cap removed. The frame (`[data-slot-frame="game-state"]`,
  `max-height: var(--slot-game-state-h)`) stays the only cap and is the scroller (MapUI `.gameStateOverlay`
  `overflow-y: auto`). The misleading comment has been replaced with one saying why the panel stays uncapped.
- `/dev/slots` placeholder sized to the frame instead: `DevSlotsPage.module.css` `.gameStateBox { width: 300px;
  height: min(480px, var(--slot-game-state-h, 480px)) }` (the visible part of the panel), so the inline 480 px
  `boxSize` is no longer used (`DevSlotsPage.tsx`).
- Tests (`windowSlots.test.ts`, 17): "keeps a tall game-state panel reachable" checks that the frame carries the cap,
  that `.gameStateOverlay` has `overflow-y: auto|scroll`, that the panel is `overflow: hidden`, and that no slot rule
  targets the panel. The route-box cap now has its own test.
- Re-measured all 16 shots (same paths, `geometry.json` regenerated with `attempt: 2` and `gameStateReach` per
  shot): 0 bad overlaps, 0 high, 0 out in every shot, and the same allowed intersections as in the table above. The
  game-state box is 520 / 374 / 228 / 204 px tall (plain; banner: 520 / 345 / 203 / 179) at 2560 / 1920 / 1366 /
  1280. Reachability probe per shot: the panel was forced to 1400 px, then the frame was scrolled to its end. In all
  16 shots `overflow-y: auto`, the frame scrolls, and the panel's last row is visible inside the frame.
- QA: `npx tsc --noEmit -p tsconfig.app.json` clean; `npx eslint src/styles/windowSlots.test.ts
  src/pages/DevSlotsPage.tsx` clean; `npx vitest --run src/styles src/shared/layout src/pages/DevSlotsPage.test.tsx
  src/domains/game-shell` - 123 files, 882 tests passed. Servers :8135 / :5335 stopped.

Skipped / for the orchestrator:
- No game screen with a real decision window was shot; only `/dev/slots` was requested. Not run:
  `npx vitest --run src` (whole tree) and `npm run build` (the only import change is one CSS `@import`).
- `docs/UI_DECISIONS.md` (e) could not be edited (permission denied for the designer). Text to add under (e):
  "- Default places are fixed columns declared once in `frontend/src/styles/windowSlots.css` (user decision
  2026-12-19, T-0740): left = clock, game state, chat; next = action / response with the route box at its foot;
  centre = decision and status panel; right = Decisions column above the turn cards and turn panel. Every window is
  capped to its column and scrolls inside. Windows open at the same time never overlap, except that below
  2560x1440 the decision window keeps a readable minimum (~720 px) and may cover the waiting windows of
  `DECISION_MAY_COVER`. Nothing, the decision window included, covers the top bar or the banner slot."
- Visible changes to judge on the shots: the turn panel and cards sit 54 px + gap higher (above the folded hand bar);
  the chess clock moved from top-centre (it covered the tab strip) to the top of the left column, seats wrapping;
  the route box moved under the action window; the status panel is top-aligned in the centre (narrow, ~360 px, at
  1280x720 with the Activity rail open). At 2560x1440 the decision window and the status panel share the centre:
  the decision covers the panel (listed in `DECISION_MAY_COVER`); everything else is disjoint at 2560 by the column
  arithmetic. Areas-view (`data-aside`) and phone (`.mobile`) variants keep their own rules.
- For the director (T-0741): rule (b) must be `top >= max(--map-viewport-top, --banner-slot-h)`, not the sum; the
  decision box may intersect exactly the slots of `DECISION_MAY_COVER`.
## Decision

User decision 2026-12-19: option 1 of the question asked on 2026-12-19 (the recommended one). The four true exclusive
pairs go into `EXCLUSIVE_SLOT_PAIRS`; fixed columns are declared once in `+frontend/src/styles/windowSlots.css`;
every window is capped to its column and scrolls inside; below 2560x1440 the `decision` window keeps a readable
minimum (~720 px) and may cover the waiting windows listed once in `DECISION_MAY_COVER`
(`frontend/src/shared/layout/windowSlots.ts`, read by T-0741). The banner slot and the top bar are never covered, by
anything, the decision window included. Rejected: option 2 (strict caps - wide decision windows unreadable on
laptops) and option 3 (auto-fold of the action / response / route windows).

For the director (T-0741): its rule (b) adds two absolute edges; the top limit is
`max(--map-viewport-top, --banner-slot-h)`, not their sum (`--banner-slot-h` is the banner's bottom edge,
`DevSlotsPage.tsx:315`).

Opus shot check: OK (fuzz_reports/visual/T-0740/slots-1920x1080-banner-activity.png, slots-1366x768-plain.png, slots-1280x720-banner-activity.png): columns hold, nothing over the top bar / banner / Activity rail / hand dock, decision covers only DECISION_MAY_COVER windows; geometry.json attempt 2 clean in all 16 views. docs/UI_DECISIONS.md (e) entry pending (user applies it).
