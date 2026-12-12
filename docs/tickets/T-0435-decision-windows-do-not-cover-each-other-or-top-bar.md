---
id: T-0435
title: Decision windows do not cover each other or the top bar; Decisions panel collapses while another decision window is open
status: done
owner: designer
scope: frontend
created: 2026-12-12
---

## Goal

When a decision window is open (strategy primary/secondary, fleet pool, Politics, Trade, setup objectives or
secrets, research), the Decisions panel shrinks to its pill and does not cover it. Two decision windows are never
stacked with one's header sticking out of the other. No window covers the top bar (Players, faction icons,
Search board) or the turn-order names / "Activate system" button. The Decisions panel never clips its own card.

## Context

- Layout rule (user decision 2026-12-09): T-0433.
- Findings (`docs/audit/2026-12-09/WINDOWS_REVIEW.md`): item 1 (Decisions panel covers other windows - shots
  05.4, 11.1, 21.3, 23.1, 23.2, 24.2, 24.3, 27.3, 30.3, 30.4), N2 (fleet pool over Construction primary, 20.2),
  N7 (Decisions column clips its own card: hint row sliced, Tactic/Fleet pool buttons half hidden, 07.1, 11.3),
  N11 (Strategy Phase panel / Politics cover the top bar, 09.3, 13.1), N12 (wide Trade primary covers turn-order
  names and "Activate system", 28.2).
- Decisions column: `frontend/src/domains/offers/DecisionColumn.tsx:72-83` (region "Decisions", REQUIRED
  `:110-118`, OPTIONAL `:119-141`); style `offers/AbilityPrompts.module.css:5-22` (`position:fixed; right:16px;
  top: var(--decisions-top); z-index: var(--z-app-modal); max-height: max(240px, ...); overflow:auto`).
  `OfferDock` (`offers/OffersModal.tsx:165-195`) renders inside it, not as a modal.
- Floating modals: `frontend/src/shared/ui/AppModal.tsx:38-39` (z `--z-app-modal`, `centered`), `ds/overlays.tsx`
  `MODAL_SIZE` `:70,286`, `ds/ds.module.css:118-123` (`.modalInner{position:fixed; inset:0}` + max-height).
  Users: `SecondaryDecisionModal.tsx:303-315`, `StrategyPrimaryStepModal.tsx:100-109` (size from
  `strategy/cards/index.ts:63-65`, Trade = 1080), `map/components/RemovalWindowModal.tsx:128-139`
  (fleet pool, via `FleetPoolModal.tsx:46-47`).
- Card fan: `strategy/StrategyCardTable.module.css:16-23` (`position:fixed; inset:0; place-items:center`).
- Top bar: `--map-viewport-top` = 114 px (`styles/themeSharedTokens.css:29-31`).
- Overlap guard already in the sweep: `frontend/e2e/audit/windows.audit.ts:347-376` (`not-covered`; another
  decision window on top counts as `stacked`, info only).
- Depends on T-0434 (same `AppModal.tsx`, `zIndexVariables.css`), T-0424 (`DecisionFrame.tsx`), T-0426
  (`OffersModal.tsx`).

## Steps

1. `DecisionColumn.tsx` - collapse to the existing pill whenever any other decision window is open (detect via a
   store flag or `[data-decision-zone]` / open floating AppModal count - reuse what `HeldPlayBanner.module.css:22`
   already keys on). Expanding the pill by click still works.
2. `AbilityPrompts.module.css` - the column sizes to its content up to the space left; the card inside never gets
   clipped mid-row (scroll the column, not the card; sticky footer for its buttons).
3. `AppModal.tsx` / `ds.module.css` - floating modals are laid out inside the map viewport: top edge
   `>= --map-viewport-top + --banner-slot-h`, never over the top bar.
4. Stacking: a second floating decision window (fleet pool over Construction) opens as the active one and the
   first one minimises to its pill (existing `minimizable`), instead of both visible offset.
5. `strategy/cards/index.ts` - Trade primary width so it leaves the turn-order strip and "Activate system" free
   (cap at viewport minus the side HUD; check 1280x800 and 1920x1080).
6. `StrategyCardTable.module.css` - the fan starts below the top bar.
7. Tests: `DecisionColumn` collapse test (role-based: region "Decisions" collapsed when a dialog is open).

## Done when

- None of the listed shots' window pairs overlap in the dev UI page at 1280x800 and 1920x1080.
- New/updated vitest green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/offers src/shared/ui src/ds src/domains/strategy src/domains/map/components
npx vitest --run src/domains/offers src/shared/ui src/ds src/domains/strategy src/domains/map
```

## Out of scope

- Banner slot (T-0434). Battle window (T-0436). Clipped text in individual panels (T-0437).
- Decision content and backend.

## Progress

- Done (code): `AppModal.tsx` floating stack (`useFloatingStack`) + top clearance; `ds.module.css`
  `.modalFloating` max-height from `--ds-modal-top`; `overlays.tsx` `data-ds-window`; `DecisionColumn.tsx`
  `useOtherWindowOpen` collapse + peek; `AbilityPrompts.module.css` banner-slot top, collapsed bar, opaque
  footer; `strategy/cards/index.ts` Trade width; `StrategyCardTable.module.css` (real path
  `game-shell/components/StrategyCardTable/`) inset below top bar.
- Done (tests): `AppModal.test.tsx` (new), `DecisionColumn.test.tsx` (+2), `strategy/cards/layout.test.ts` (new).
- Done: QA, anti-vacuity, Result.
- Attempt 2 (review CHANGES_REQUESTED): code + tests written for items 1-4 (`DecisionFrame.tsx` `isConcealed`,
  ds `Modal` `concealed`, AppModal stack entries + `WaitingWindows` header handle, `.waiting` CSS, Popover
  test, floor comment). Done: QA, anti-vacuity, `### Attempt 2`.

## Result

Files (frontend only):

- `frontend/src/domains/offers/DecisionColumn.tsx` - `OTHER_WINDOW_SELECTOR` + `useOtherWindowOpen`: while a ds
  window (`data-ds-window`), a full-screen overlay or an expanded decision frame / phase window outside the column
  is open, the column shrinks to its bar with a "+N" button ("Show decisions (N waiting)", `aria-expanded=false`,
  `data-collapsed` on the region); a click shows it anyway until that window closes. Docked / inline columns never
  collapse. Popovers and tooltips do not count.
- `frontend/src/domains/offers/AbilityPrompts.module.css` - `--decisions-top` = max(top bar + 60px,
  `--banner-slot-h` + 8px) (the T-0434 reviewer note); collapsed bar style (auto width, top-right); a card's sticky
  footer is opaque inside the column, so a row scrolled under it is hidden whole, not sliced (N7).
- `frontend/src/shared/ui/AppModal.tsx` - `useFloatingStack`: the newest shown floating window is in front; an older
  `minimizable` one waits as its pill and comes back when the newer one closes or is minimized; restoring a pill
  brings that window to the front (N2). Floating frames start at max(own gap, `--map-viewport-top` + 8px,
  `--banner-slot-h` + 8px) and publish it as `--ds-modal-top` (N11). Non-floating modals unchanged.
- `frontend/src/ds/overlays.tsx` - `data-ds-window` on every ds Modal popup (window marker, not popovers).
- `frontend/src/ds/ds.module.css` - `.modalFloating` max-height = viewport minus `--ds-modal-top` minus gap.
- `frontend/src/domains/strategy/cards/index.ts` - `SIDE_HUD_CLEAR` + Trade primary width
  `min(1080px, max(560px, 100vw - 2 * max(324px, --hud-right-w + 12px)))`: 1080 at 1920, 632 at 1280 (N12).
- `frontend/src/domains/game-shell/components/StrategyCardTable/StrategyCardTable.module.css` - the fan overlay
  starts at `--map-viewport-top` (the ticket's `strategy/StrategyCardTable.module.css` path does not exist).
- Tests: `shared/ui/AppModal.test.tsx` (new, 5), `offers/DecisionColumn.test.tsx` (+2),
  `strategy/cards/layout.test.ts` (new, 2).

QA (in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` - no errors.
- `npx eslint` on the 7 changed TS/TSX files - no issues.
- `npx vitest --run src/domains/offers src/shared/ui src/ds src/domains/strategy src/domains/map src/styles
  src/domains/game-shell/components/StrategyCardTable src/domains/game-shell/components/BottomHandDock` -
  105 files passed. Whole frontend `npx vitest --run` - 375 files, 2627 tests passed.

### Anti-vacuity

Each production change reverted in place, the new tests run, then restored:

| mutant | tests | result |
|---|---|---|
| `collapsed = false && ...` (DecisionColumn) | DecisionColumn.test.tsx | 1 failed / 5 passed |
| `hidden = canMinimize && minimized` (no stacking) | AppModal.test.tsx | 2 failed / 3 passed |
| `bar = false && floating ...` (no top-bar clearance) | AppModal.test.tsx | 1 failed / 4 passed |
| Trade `5: 1080` + fan `inset: 0` | layout.test.ts | 2 failed / 2 |
| restored | all three files | 13 passed |

Skipped: `npm run build` (no asset / Vite / new-package change; `zustand` already a dependency); the window sweep
and the eye check at 1280x800 / 1920x1080 (T-0294 per the brief) - "Done when" item 1 is unverified in a browser.

For the orchestrator:

- `PromptDock` (strategy primary "dock" steps, e.g. Construction `place_structure`) is not an AppModal, so it does
  not join the stack; out of my scope (`strategy/PromptDock.tsx`). If shot 20.2 is that step, a fleet pool over it
  still overlaps; the dock carries `data-phase-window`, so the Decisions column already yields there.
- A collapsed column keeps its DecisionFrames mounted (hidden): the required offer's Enter/Esc shortcuts stay live
  while another floating window is open (Esc is held back only by `aria-modal` dialogs, `DecisionFrame.tsx:173`).
  Same as before (the frame was visible then), but now unseen - consider gating on `data-collapsed` (T-0437 or new).
- Trade at 1280 px wide is 632 px; the TradingTable inside may need its own narrow layout check.
- `StrategyCardTable.module.css:19` still uses `calc(var(--z-phase-banner) - 1)` (pre-existing, not changed).

### Attempt 2

Review CHANGES_REQUESTED, items 1-4:

1. BLOCKER, hidden offer answers Enter/Esc. `shared/ui/DecisionFrame/DecisionFrame.tsx`: new `isConcealed(frame)`
   (frame under a `[hidden]` ancestor). The expanded frame's `<section>` has a ref. Both the window `keydown`
   Enter handler and the Esc escape layer return early (Esc: `false`, so lower layers still get the key) while
   concealed. This covers the collapsed Decisions column (`.body[hidden]`) and a stacked window waiting behind a
   newer one (item 2).
2. SHOULD_FIX, waiting window unmounted. `ds/overlays.tsx`: new `Modal` prop `concealed`. The dialog stays open
   and mounted under a `hidden` frame (`.modalInner[hidden] { display: none }` in `ds.module.css`). While
   concealed it ignores every close request and skips the floating refit. `AppModal.tsx` now passes
   `opened={opened && !minimized}` + `concealed={waiting}`, so only a player's own minimize unmounts (as before
   T-0435). Content state (`pick`, `drawn`) survives a newer window opening and closing.
3. SHOULD_FIX, no visible handle. `AppModal.tsx` `WaitingWindows`: the front window's header controls (title
   header, or `WindowControls` in a content header like `PromptShell`) get a chip per minimizable window waiting
   behind it ("Show waiting window: <label>", `IconStack2`), and a click brings that window to the front. The
   stack store now keeps `{ id, label, minimizable }` entries. A label change updates its entry in place and never
   reorders the stack. Style `.waiting` in `AppModal.module.css`. The pill stays as a second handle;
   `zIndexVariables.css` is unchanged.
4. NITs. The DecisionColumn "does not collapse" test now opens a real ds `Popover`. `strategy/cards/index.ts`
   comment explains the `max(560px, …)` floor: below a ~1208 px viewport the window again reaches over the side HUD.

Tests added or changed:
- `DecisionColumn.test.tsx`: collapsed column + open floating window, Enter/Esc do not call `onUse`/`onSkip`; both
  work again after the window closes. Also the real Popover test.
- `AppModal.test.tsx`: picks survive waiting (concealed, `not.toBeVisible`, back after close). Header handle
  rendered in the front window and it swaps the front. A stacked window's frame ignores Enter while waiting.
  Pill names are now exact, because the header chip also carries the label.
- `DecisionFrame.test.tsx`: a frame under `<div hidden>` ignores Enter/Esc, and answers once shown.

QA (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json`: no errors.
- `npx eslint` on the 8 changed TS/TSX files: no issues.
- `npx vitest --run src/domains/offers src/shared/ui src/ds src/domains/strategy src/domains/map
  src/domains/game-shell/components/StrategyCardTable src/styles`: 91 files, 562 tests passed.
- Whole frontend `npx vitest --run`: 375 files, 2633 tests passed.

#### Anti-vacuity (attempt 2)

| mutant | tests | result |
|---|---|---|
| `isConcealed` always `false` | AppModal + DecisionColumn + DecisionFrame tests | 3 failed / 26 passed |
| waiting window unmounted again (`opened && !(minimized \|\| waiting)`) | AppModal.test.tsx | 1 failed / 7 passed |
| no header handle (`false && waitingBehind.length > 0`) | AppModal.test.tsx | 1 failed / 7 passed |
| column selector counts any `[role=dialog]` | DecisionColumn.test.tsx | 1 failed / 6 passed (the Popover test) |
| restored | all three files | 29 passed |

Skipped: `npm run build` (no new package or asset; `@tabler/icons-react` `IconStack2` resolves under tsc), the
window sweep and the browser eye check (T-0294).

Notes for the orchestrator:
- A concealed window still carries `data-decision-zone` / `data-ds-window` in the DOM. That is harmless for the
  column (a front window is open anyway). DOM-presence watchers (tutorial `domSignals`, `cleanView`) also see it,
  and they already see the front window.
- Only `DecisionFrame` key handlers are gated. A grep of `addEventListener("keydown")` / `useEscapeLayer` finds no
  other handler inside the strategy / fleet-pool window content.
