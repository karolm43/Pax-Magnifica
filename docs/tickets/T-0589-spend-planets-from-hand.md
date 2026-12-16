---
id: T-0589
title: Pay with planets straight from the hand dock (click or drag a planet card into the open payment)
status: done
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

## Result

Changed files:
- `+frontend/src/state/paymentBridge.ts` - zustand stack of payment entries (`id`, `pickable`, `picked`,
  `toggle`), `usePaymentBridge(entry | null)` registration/update/unregistration with a stable toggle that
  calls the latest handler, top-entry selectors (`selectTopPayment` / `selectTopPickable` /
  `selectTopPicked` / `selectTopToggle`, `useTopPayment`) and `PLANET_DRAG_TYPE = "text/x-planet"`.
- `+frontend/src/state/paymentBridge.test.ts` - register/update/toggle/unregister, stack ownership and
  null-to-open-to-close transitions.
- `frontend/src/domains/offers/PaymentTiles.tsx` - registers ready (non-exhausted, not disabled) planets,
  picked ids and `onTogglePlanet`; the tiles container accepts a `text/x-planet` drop -> `onTogglePlanet`
  (ignores disabled/unknown/exhausted planets).
- `+frontend/src/domains/offers/PaymentTiles.test.tsx` - bridge registration, disabled pickable list, drop
  toggles and ignored drops.
- `frontend/src/domains/production/ProductionPanelBody.tsx` - registers its pickable planets
  (`!p.exhausted && !busy`), `payment.planets` and its own `togglePlanet`; comment updated (registration only,
  no other body changes).
- `frontend/src/domains/production/ProductionPanelBody.test.tsx` - production bridge registration and
  round-trip toggle sync with the Funds planet card.
- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.tsx` - Planets tab auto-switches
  while a bridge entry is open (shows the tab if filtered out), restores the previous tab on close unless the
  player selected another tab meanwhile; PlanetFan renders `PlanetCard` per controlled/pseudo/ocean planet
  with `data-pickable`, `data-picked` + `picked`, click -> bridge toggle, drag with `text/x-planet`; outside a
  payment cards remain preview-only.
- `frontend/src/domains/game-shell/components/BottomHandDock/HandCard.tsx` - `DRAG_TYPE.planets` uses the
  shared `PLANET_DRAG_TYPE`.
- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.test.tsx` - open `PaymentTiles`
  switches the dock to Planets, click/drag toggles, both-way picked sync, exhausted not pickable, close
  restores the previous tab (and does not restore after a manual tab change).

QA (inside `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - No errors found.
- `npx eslint src/state src/domains/offers src/domains/production src/domains/game-shell/components/BottomHandDock` - No issues found.
- `npx vitest --run src/state src/domains/offers src/domains/production src/domains/game-shell/components/BottomHandDock src/domains/strategy` - PASS (359) FAIL (0).
- Skipped: backend QA (ticket scope is frontend only).

### Anti-vacuity

Each production hunk was temporarily disabled by editing only my own file, the new test was run to capture
the failure, then the hunk was restored and the full QA above ran green.
- Production registration off (`ProductionPanelBody.tsx` `usePaymentBridge` commented):
  `ProductionPanelBody - payment selection in one place registers its ready planets, picks and toggle with the
  hand-dock payment bridge (T-0589)` failed at `ProductionPanelBody.test.tsx:426`
  (`expected undefined to deeply equal ['jord']`).
- PaymentTiles registration and drop disabled:
  `PaymentTiles ... registers its ready planets, picks and toggle with the payment bridge` failed at
  `PaymentTiles.test.tsx:58` (`expected undefined to deeply equal ['jord', 'darien']`);
  `... registers no pickable planets while the payment is disabled` failed at `PaymentTiles.test.tsx:69`;
  `... toggles the planet when a text/x-planet card is dropped on the tiles container` failed at
  `PaymentTiles.test.tsx:78` (`expected "spy" to be called 1 times, but got 0 times`).
  With the same hunk off, the two new BottomHandDock payment tests failed at
  `BottomHandDock.test.tsx:435` / `:506` (`aria-selected` false instead of true).
- Dock auto-switch effect disabled (registration restored): the first payment test failed at
  `BottomHandDock.test.tsx:435` (`aria-selected` false instead of true).
- Bridge push disabled (`paymentBridge.ts` hook push commented): all three tests in
  `paymentBridge.test.ts` failed (`expected [] to have a length of 1 but got +0`).

Open questions: none.

Note: drag-drop is wired in `PaymentTiles` as the ticket's step 2 specifies; production remains
registration-only (click from hand and in-window sync work there; the production Funds area is not a drop
target per "registration only").

### Attempt 2

Addressed reviewer SHOULD_FIX/NIT items:
- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.test.tsx` - added a harness
  `Auto` case: clicking Auto in the payment window picks `jord` and the hand card becomes `data-picked` +
  window tile pressed (both ways sync); strengthened the close-restore/filter assertions to wait past the
  payment unmount so stale selection cannot mask the restored tab; added a filter-popover tab-change case.
- `frontend/src/domains/production/ProductionPanelBody.test.tsx` - seat-gate test asserts the bridge stack is
  non-null for the producing seat and `selectTopPayment` is null for a non-owner seat; added a Funds-area
  planet-drop test.
- `frontend/src/domains/production/ProductionPanelBody.tsx` - production Funds `<section>` is now a
  `text/x-planet` drop target (`data-planet-drop`, dragOver/drop -> same `togglePlanet`, only ready planets,
  busy ignored).
- `frontend/src/domains/game-shell/components/BottomHandDock/BottomHandDock.tsx` - filter-popover tab switch
  (`onToggleTab`) and both `onNeedHand` banner actions now go through `selectTab`, so they mark the
  in-payment player tab change and are not overridden on close.
- `frontend/src/domains/offers/PaymentTiles.tsx` - registers `null` with the bridge when disabled or when no
  ready planets exist (no dock switch, no shadowing an underlying payment); updated PaymentTiles tests cover
  disabled, empty, exhausted-only and an underlying enabled payment staying on top.
- `frontend/src/domains/production/ProductionOverlay.grantLayer.test.tsx` - added grant-host bridge checks:
  grant frame owner registers an entry and clears it on unmount; a player who cannot act gets no entry.
- `frontend/src/state/paymentBridge.test.ts` - added StrictMode double-mount test (one stack entry, cleared on
  unmount).

QA (inside `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` - No errors found.
- `npx eslint src/state src/domains/offers src/domains/production src/domains/game-shell/components/BottomHandDock` - No issues found.
- `npx vitest --run src/state src/domains/offers src/domains/production src/domains/game-shell/components/BottomHandDock src/domains/strategy` - PASS (364) FAIL (0).
- Skipped: backend QA (frontend-only ticket).

Anti-vacuity (attempt 2, each production hunk temporarily disabled by editing my own file, then restored):
- PaymentTiles null-registration reverted to always registering: `registers nothing while disabled or when there
  are no ready planets...` failed (`expected { id: 1, pickable: [], ... } to be null`).
- Production Funds `onDrop` disabled: `toggles a ready planet dropped from the hand on the Funds area` failed
  (`aria-pressed` false instead of true).
- Filter `onToggleTab` reverted to `setTab`: `counts a tab switch made through the filter popover as a player
  change while paying` failed (`aria-selected` false instead of true); this also showed the earlier waitFor
  could pass on the stale tab, so the final close assertions now wait past payment unmount.
- Bridge update effect disabled: `marks hand cards picked when Auto in the payment window picks planets` failed
  (`expected null not to be null` for the hand card `data-picked`).
- Bridge unmount cleanup disabled: `leaves one stack entry after a StrictMode double mount...` failed
  (`expected [ { id: 1 }, { id: 2 } ] to have a length of 1 but got 2`).
