---
id: T-0518
title: Strategy small fixes - capped Leadership headline, picker selection announced, typed secondary ability
status: done
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

When the Leadership token gain is capped, the window headline still promises "+1 token per 3 influence" although no more
tokens can be gained. The strategy card picker does not tell a screen reader which card is selected. The reaction banner's
secondary-ability field is a free string, so a typo would render a wrong sentence silently. This ticket fixes the three.

## Context

- T-0489 nit: "capped Leadership headline still offers +1 per 3 influence" - `frontend/src/domains/strategy/cards/Leadership.tsx`
  (+ test); rule `docs/rules/` Leadership section (the cap comes from the backend view, do not compute a number here).
- T-0427 nits: `aria-pressed` on the selected card; DS `Stack` for the confirm row -
  `frontend/src/shared/ui/StrategyCardPicker/StrategyCardPicker.tsx` (+ test).
- T-0484 nit: `strategyAbility` typed `string`, not a union - `frontend/src/entities/data/types.ts`,
  `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.tsx`; values come from
  `src/core/reaction_pause.py` (`ReactionPause.strategy_ability`).

## Steps

1. `Leadership.tsx` - headline reflects the cap (no "+1 per 3 influence" offer when capped); test.
2. `StrategyCardPicker.tsx` - `aria-pressed` on cards, confirm row in DS `Stack`; test by role.
3. `types.ts` - union of the backend values; `ReactionPauseBanner.tsx` exhaustive switch.

## Done when

- Capped headline test, picker `aria-pressed` test, type-check green with the union.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/strategy/cards src/shared/ui/StrategyCardPicker src/entities/data src/domains/game-shell/components/BottomHandDock
npx vitest --run src/domains/strategy src/shared/ui/StrategyCardPicker src/domains/game-shell/components/BottomHandDock
```

## Out of scope

- Backend Leadership rules; picker visuals.

## Result

Changed files:

- `frontend/src/domains/strategy/cards/Leadership.tsx` — the primary headline is capped when
  `reinforcements <= base_gain` (base gain fills the pool): it keeps the "up to N command tokens
  (limited by your reinforcements)" wording and no longer offers "1 more token for every 3
  influence"; above the cap the per-token offer stays.
- `frontend/src/domains/strategy/cards/Leadership.test.tsx` — capped (1<3) and exactly-full (3=3)
  headlines assert no per-token offer; above the cap (10>3) the offer stays.
- `frontend/src/shared/ui/StrategyCardPicker/StrategyCardPicker.tsx` — pickable cards carry
  `aria-pressed` (selected card `true`, others `false`; non-pickable cards omit it); the confirm
  row is DS `Stack` (was an inline-styled `div`).
- `frontend/src/shared/ui/StrategyCardPicker/StrategyCardPicker.test.tsx` — `aria-pressed`
  assertions by role on select and on Esc-clear; mock fix (see below).
- `frontend/src/entities/data/types.ts` — new exported `StrategyAbility = "primary" | "secondary"`
  (the only values `src/core/reaction_pause.py`/`strategic_action.py` emit);
  `ReactionPauseData.strategyAbility` uses it instead of `string`.
- `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.tsx` —
  exhaustive `switch` over `strategyAbility` (`followsCardOwner`, `never` in `default`) decides
  "follows <owner>'s" vs "played"; local `playedBy`/`cardOwnerId` consts keep TS narrowing.
- `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.test.tsx` —
  explicit `"primary"` pause reads "played", not "follows" (secondary case already covered).

Picker test-mock regression (addition): the import chain pulling `useNetworkMe` into the picker
tests is `StrategyCardPicker.tsx:138` (`useStrategyPicker()`) -> `useStrategyPicker.ts:75`
(`useIsSpectator()`) -> `useIsSpectator.ts:12` (`useNetworkMe()`). The real
`@/domains/network/useNetworkMe` module exports `useNetworkMe`, so this is not a production bug —
the test mock only returned `useCanActAs`. Fixed in the mock: `useNetworkMe: () => ({ data: { network: false } })`.

QA (frontend/, run in this session):

- `npx tsc --noEmit -p tsconfig.app.json` — exit 0.
- `npx eslint src/domains/strategy/cards src/shared/ui/StrategyCardPicker src/entities/data src/domains/game-shell/components/BottomHandDock` — exit 0.
- `npx vitest --run src/domains/strategy src/shared/ui/StrategyCardPicker src/domains/game-shell/components/BottomHandDock` — 28 files, 139 tests passed (picker suite back from 15/15 red to green).

### Anti-vacuity

Temporarily disabled the three production changes by edit (Leadership `atCap = false`; picker
`aria-pressed={undefined}`; banner secondary case `return false`), ran the three touched test
files: 5 tests failed, 25 passed — e.g. `Leadership.test.tsx` "expected '…' to contain 'up to 1
command token'", picker "Expected the element to have attribute: aria-pressed", banner secondary
"Expected element to have text content: follows". Restored the changes; the full targeted run
above is green again (139/139).

Skipped checks: none of the ticket QA. Backend untouched (out of scope); `frontend/src/ds` and
`shared/ui/AppModal*` untouched (parallel designer work, pre-existing modifications left alone).

### Attempt 2

Reviewer changes addressed:

- Picker semantics (SHOULD_FIX): each card button was `<button role="listitem">`, so
  `aria-pressed`/`aria-disabled` on it were invalid on a `listitem` and ignored by AT. Now each
  `StrategyCardButton` is wrapped in an `<li className={styles.cardItem}>` under the existing
  `role="list"` (:231); the `<button>` keeps its real button role and carries
  `aria-pressed`/`aria-disabled`. `.cardItem` is layout-neutral (the button still sizes/rotates
  itself), so the fan/panel visuals are unchanged. Tests now click the card buttons and assert
  the accessible state by role — `getByRole("button", { name: "Leadership", pressed: true/false })`
  on select and Esc-clear, plus `aria-disabled="true"` on the button when nobody is up to pick.
  (On the attempt-1 markup these queries fail: the element is a `listitem`, not a `button`.)
- Mock NIT: the picker test now mocks `@/domains/network/useIsSpectator` directly
  (`useIsSpectator: () => false`) instead of hand-shaping `useNetworkMe`; the `useCanActAs` mock
  is kept.
- Leadership `|| 3` NIT: left in place. `options` is `Record<string, unknown>` and
  `num()` returns 0 for a missing value, so the types alone cannot prove `per_token` is present
  and non-zero; dropping the fallback risks a division by zero on malformed web-data without
  introducing a new hardcoded number elsewhere. (The backend always sends `per_token`.)
- Follow-up (left as is, per reviewer): at the cap the `PaymentPicker`/`SpendSummary` still
  render in the Leadership primary — the headline no longer offers the purchase, but the picker
  itself is unchanged. Hiding/disabling it at the cap is a follow-up, not this ticket.

QA (frontend/, this session): `npx tsc --noEmit -p tsconfig.app.json` exit 0;
`npx eslint src/domains/strategy/cards src/shared/ui/StrategyCardPicker src/entities/data
src/domains/game-shell/components/BottomHandDock` exit 0;
`npx vitest --run src/domains/strategy src/shared/ui/StrategyCardPicker
src/domains/game-shell/components/BottomHandDock` — 138/139 passed. The one failure is
`src/domains/strategy/cards/layout.test.ts` "the strategy card fan starts below the top bar":
a parallel session's uncommitted T-0496 change to
`StrategyCardTable/StrategyCardTable.module.css` rewrote `.overlay`'s
`inset: var(--map-viewport-top, …)` to an `inset: max(…)` form the test regex no longer matches.
That file/test are outside this ticket's scope and were left untouched; the three suites this
ticket touches pass together (30/30: Leadership, StrategyCardPicker 15/15, ReactionPauseBanner).

Anti-vacuity (attempt 2): temporarily set `aria-pressed={undefined}` on the card button and ran
`src/shared/ui/StrategyCardPicker` — 2 tests failed ("Unable to find an accessible element with
the role "button" and name "Leadership"" at the `pressed:` queries in the select and Esc tests),
13 passed. Restored; picker suite green again (15/15), full targeted run as above.
