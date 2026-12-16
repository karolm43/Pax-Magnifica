---
id: T-0589
title: Pay with planets straight from the hand dock (click or drag a planet card into the open payment)
status: open
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

Whenever a window asks me to pay (production, technology, Leadership, objectives, Custodians, expedition, any offer
with a payment field), the hand dock switches to my Planets tab by itself. Planets I can spend glow; clicking one adds
it to that payment exactly as if I had clicked its tile in the window (and clicking again removes it); dragging it onto
the payment area does the same. Picked planets are lifted in the hand and highlighted in the window, both ways in
sync. When the payment window closes, the dock goes back to the tab it showed before. "Auto" spending in the window
keeps working.

## Context

- User decision 2026-12-14: "let it also be possible to exhaust from the hand". AGENTS.md exception recorded by T-0578.
  Payment confirmation stays the window's own confirm button; picking in the hand is reversible, no extra confirm.
- No global payment state today. Widgets are controlled per window:
  - `frontend/src/domains/offers/PaymentTiles.tsx:17-55` ("one payment widget in the whole game"; props `planets,
    picked, onTogglePlanet, tradeGoods, onTradeGoods, onAuto, paid, disabled`) - used by `PaymentPicker`
    (`frontend/src/domains/strategy/PromptParts.tsx:83-155`; callers `Leadership.tsx:110,239`,
    `TechnologyOverlay.tsx:770`, `ExpeditionModal.tsx:224`, `CustodiansClaim.tsx:136`, `ObjectiveSpendForm.tsx:192`)
    and directly by `frontend/src/domains/offers/DecisionFields.tsx:468`.
  - Production keeps its own selection: `frontend/src/domains/production/ProductionOverlay.tsx:93`
    (`manual` / `setManual`), effective payment `:171-173`, planet cards `:645-668` (`pickable = !p.exhausted && !busy`).
- Hand dock Planets tab from T-0588 (`BottomHandDock.tsx`, `HandCard.tsx`); `PlanetCard` wrapper already has
  `picked` / `onPick` (`frontend/src/domains/player/components/PlanetCard/PlanetCard.tsx:78-85`).
- Registering in `PaymentTiles` covers every `PaymentPicker` caller and `DecisionFields` at once; production registers
  separately. If two payments are mounted, the most recently mounted one owns the hand (stack).
- Runs after T-0588, T-0565 and T-0569 (they own `ProductionOverlay.tsx`).
- Director 2026-12-16: T-0641 splits production into `frontend/src/domains/production/ProductionPanelBody.tsx`
  inside the action panel; run after T-0641 and register the production selection where T-0641 left it (the
  `ProductionOverlay.tsx` lines above are pre-T-0641).

## Steps

1. `+frontend/src/state/paymentBridge.ts` - small zustand store: a stack of `{ id, pickable: string[], picked:
   string[], toggle(planetId) }`; `usePaymentBridge(entry | null)` registers on mount, updates on change,
   unregisters on unmount; selectors for the top entry.
2. `frontend/src/domains/offers/PaymentTiles.tsx` - register `planets` (non-exhausted, not `disabled`), `picked`,
   `onTogglePlanet`; the tiles container accepts a planet drop (`text/x-planet`) -> `onTogglePlanet`.
3. `frontend/src/domains/production/ProductionOverlay.tsx` - register its pickable planets / current picks / toggle
   (same function its own cards call).
4. `BottomHandDock.tsx` / `HandCard.tsx` - while a bridge entry exists: switch to Planets (remember the previous tab,
   restore on close unless I changed tabs meanwhile); pickable cards `data-pickable`, picked cards `picked`; click ->
   `toggle`; planet cards draggable with `text/x-planet`; outside a payment, clicks only preview as before.
5. Tests: `+frontend/src/state/paymentBridge.test.ts` (stack order, unregister); `BottomHandDock.test.tsx` (an open
   `PaymentTiles` -> dock shows Planets, clicking a pickable card calls `onTogglePlanet`, exhausted card not
   clickable, closing restores the previous tab); `frontend/src/domains/offers/DecisionTiles.test.tsx` or a new
   `+frontend/src/domains/offers/PaymentTiles.test.tsx` (drop of `text/x-planet` toggles).

## Done when

- Paying from the hand works in production and in a `PaymentPicker` window (tests); window and hand stay in sync;
  new tests red on HEAD.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/state src/domains/offers src/domains/production src/domains/game-shell/components/BottomHandDock
npx vitest --run src/state src/domains/offers src/domains/production src/domains/game-shell/components/BottomHandDock
```

## Out of scope

- Backend, spending rules (what is pickable stays the window's decision), map-click planet picks, visual polish (T-0590).
