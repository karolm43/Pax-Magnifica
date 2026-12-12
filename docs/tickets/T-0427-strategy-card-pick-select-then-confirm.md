---
id: T-0427
title: Strategy card pick - click selects, confirm takes; double-click takes at once
status: done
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

## Result

- Changed files (scope only):
  - `frontend/src/shared/ui/StrategyCardPicker/StrategyCardPicker.tsx` — local
    `selected` state; single click selects only (`data-selected` + stronger
    glow through the card's existing CSS variables, tooltip text unchanged);
    DS primary confirm button "Take <name>" calls `picker.pick(selected)` and
    clears the selection; `onDoubleClick` picks at once; Esc clears via
    `useEscapeLayer(ESCAPE_PRIORITY.decision, …)` (same pattern as
    `shared/ui/DecisionFrame/DecisionFrame.tsx:159` — the ticket's
    `domains/offers/DecisionFrame.tsx` path does not exist). Selection resets
    when the picker changes, `mayPick` drops, or the card is gone/taken.
    Checks & Balances recipient row unchanged and still feeds the confirm pick.
  - `frontend/src/shared/ui/StrategyCardPicker/StrategyCardPicker.test.tsx` —
    updated C&B + hover-details tests to select-then-confirm; new tests:
    click selects without picking then confirm picks once, double-click picks
    exactly once, Esc clears, selection resets when the pick moves to another
    seat, nobody-up click shows no confirm button.
  - This ticket file.
- Note: `StrategyCardPicker.module.css` was deliberately not touched (out of
  the instructed scope); the selected highlight reuses the card's existing
  `--glow-*`/`--hover-scale` variables inline, and the confirm row is an
  unstyled flex group around the DS primary button. A stylesheet class can
  replace the inline vars later if wanted.
- QA (in `frontend/`):
  - `npx vitest --run src/shared/ui/StrategyCardPicker` — 15 passed.
  - `npx tsc --noEmit -p tsconfig.app.json` — exit 0, no output.
  - `npx eslint src/shared/ui/StrategyCardPicker` — exit 0, no output.
- Skipped: full frontend suite / build (ticket QA names only the picker
  folder; no imports or assets changed).

### Anti-vacuity

- Temporarily reverted the production change only (card `onClick` back to
  `onPickNow()` — pick on single click, edited via the edit tool, no git
  commands): `npx vitest --run src/shared/ui/StrategyCardPicker` → 10 failed /
  5 passed, e.g. C&B panel: `expected "spy" to not be called at all, but
  actually been called 1 times`; double-click: `expected "spy" to be called
  1 times, but got 2 times`; single-click tests: missing `data-selected`.
- Restored the change and re-ran: 15 passed; tsc and eslint exit 0 again.
