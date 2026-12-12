---
id: T-0435
title: Decision windows do not cover each other or the top bar; Decisions panel collapses while another decision window is open
status: open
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
