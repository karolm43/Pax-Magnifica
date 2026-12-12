---
id: T-0427
title: Strategy card pick - click selects, confirm takes; double-click takes at once
status: open
owner: builder
scope: frontend
created: 2026-12-12
---

## Goal

In the strategy phase a single click on a card only selects it (highlighted, its text shown) and a
"Take <card>" button confirms the pick; a double-click takes it at once. A misclick no longer locks in the wrong
card. Esc clears the selection.

## Context

- User decision 2026-12-12 (tionline.app: "Select Politics, then confirm in the banner, or double-click to take it").
- `frontend/src/shared/ui/StrategyCardPicker/StrategyCardPicker.tsx:488-491` - today
  `onClick={() => { if (!canPick) return; picker.pick(card.initiative); }}`; pick goes through
  `useStrategyPicker().pick` (`useStrategyPicker.ts:73,140-145`, guarded by `pickerId`/`mayPick`/`busy`).
  Checks & Balances recipient row `:332-364` must keep working (selection + recipient, then confirm).
- Escape layers: `useEscapeLayer(ESCAPE_PRIORITY.decision)` pattern from
  `frontend/src/domains/offers/DecisionFrame.tsx:159-170`.
- Test file: `frontend/src/shared/ui/StrategyCardPicker/StrategyCardPicker.test.tsx` (queries by role).

## Steps

1. `StrategyCardPicker.tsx` - local `selected` state; click selects; `onDoubleClick` picks; confirm button
   "Take <name>" (DS primary) calls `picker.pick(selected)`; Esc clears; selection resets when it is no longer
   this player's pick.
2. `StrategyCardPicker.test.tsx` - click selects without picking; confirm picks; double-click picks once (not
   twice); Esc clears; Checks & Balances flow still sends the recipient.

## Done when

- No pick happens on a single click; confirm and double-click both pick exactly once.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/ui/StrategyCardPicker
npx vitest --run src/shared/ui/StrategyCardPicker
```

## Out of scope

- Backend, bots, strategy card art.
