---
id: T-0070
title: Every clickable thing with hover details takes the first click
status: done
owner: builder
scope: frontend
created: 2026-12-05
---

## Goal

Wherever a clickable element opens its details on hover (cards, chips, buttons), the first click does what it says.
Today any such element can lose the first press, as the Strategy Card did (T-0068).

## Context

- Cause found in T-0068: `frontend/src/shared/ui/SmoothPopover.tsx` mounts its `<Popover>` wrapper only on the first
  open; that changes the element type around `children`, React remounts the target and a press that started on the
  old node emits no `click`. Fix there: opt-in `armed` prop, used by `StrategyCardPicker.tsx`.
- About 20 other `SmoothPopover` call sites keep the lazy mount (it saves work where nothing is clicked).
- User decision 2026-12-05: review all call sites.
- Runs after T-0061 (some call sites may be in the game shell HUD and hand dock).

## Steps

1. Audit (read-only, `explore`): every `SmoothPopover` call site with `file:line`, whether the target is clickable
   (button, link, drag source, onClick), whether it opens on hover, and so whether it can lose the first press. Table
   in `## Audit`.
2. Pass `armed` at each site that is clickable and opens on hover; leave the others lazy. If a site uses another
   popover/tooltip component with the same lazy-wrapper pattern, name it in the Result (do not widen the fix).
3. Tests: one per changed site, or a shared test on `SmoothPopover` plus one site test per component family, by ARIA
   role: details open -> one click -> the action fires once.

## Audit

Done by `explore` 2026-12-05: 44 `SmoothPopover` call sites in 40 files. Click-driven opens are safe (the `onClick`
runs on the old node before the remount); only hover-driven opens on a clickable target lose the press. No other
component has the lazy-wrapper pattern (`ds` `Tooltip` and direct `Popover` users always mount their root).

| Site | Hover open | Clickable | Decision of the orchestrator |
|---|---|---|---|
| `shared/ui/StrategyCardPicker/StrategyCardPicker.tsx:473` | yes | yes | already `armed` (T-0068) |
| `game-shell/components/TurnControls/TurnControls.tsx:1105` (`StrategyCardImage`, `Play` button :1146, hover :1117) | yes | yes | pass `armed` (one instance) |
| `map/components/Token.tsx:157` (`TokenWithInfo`, 500 ms hover delay :168, `forwardClickBelow` :179) | yes, delayed | yes (forwarded to the hex) | many instances on the map: do NOT arm on first render. Arm when the pointer enters (`armed={pointerInside}` or a one-way latch on `pointerenter`), so the wrapper is in place before any press; first prove with a test that a press across the 500 ms open is lost, then that it is kept |
| `player/components/DebtTokens/DebtTokens.tsx:91` | yes | no | leave |
| all other 40 sites | no (click) | yes | leave |

## Done when

- The audit table exists; every clickable hover site is armed and tested; non-clickable sites unchanged.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint <changed files>
npx vitest --run src/shared/ui <folders of the changed call sites>
```

## Out of scope

- The look and timing of the popovers, backend, replacing `SmoothPopover`.

## Result

Status: done, waiting for review. Only the two sites the audit armed were touched.

### Changed files

- `frontend/src/domains/game-shell/components/TurnControls/TurnControls.tsx`
  - `StrategyCardImage` now passes `armed` to `SmoothPopover` (one card per slot, details open on hover,
    Play is pressed in the same gesture). Exported the component so its test can mount it directly instead
    of the whole HUD. No other part of the file changed by this ticket.
- `frontend/src/domains/map/components/Token.tsx` — `TokenWithInfo` keeps a one-way `armed` latch set in
  `onMouseEnter` (pointer enter), passed as `armed={armed}`. Tokens mount closed without a popover wrapper;
  once touched, the span stays the same node, so a press spanning the 500 ms open is not dropped.
- `frontend/src/domains/game-shell/components/TurnControls/StrategyCardImage.test.tsx` (new) — one press while
  the hover details open (red before the fix: `onPlay` 0 calls), one press when already open, Played badge.
- `frontend/src/domains/map/components/Token.test.tsx` (new) — press across the 500 ms open is kept, plain
  click still forwards, details still open after the delay. `forwardClickBelow` is mocked (it needs real hit
  testing). The press is replayed with `fireEvent` because `userEvent` pins the pointer target and never
  models the remount; the first test fails before the fix at `expect(pressed.isConnected).toBe(true)` and at
  `forwardClickBelow` 0 calls.
- `frontend/src/shared/ui/SmoothPopover.tsx` — unchanged; T-0068's boolean `armed` was enough.

Left alone per the audit: `player/components/DebtTokens/DebtTokens.tsx:91` (not clickable) and the 40
click-driven sites. No other lazy-wrapper component found.

### QA (all run in this session, exit 0)

```
npx tsc --noEmit -p tsconfig.app.json                  -> No errors found
npx eslint <the 4 changed files>                       -> No issues found
npx vitest --run src/shared/ui \
  src/domains/game-shell/components/TurnControls \
  src/domains/map                                       -> 43 files, 267 tests passed
```

Red-first evidence: before the two component edits the two new files failed exactly on the intended
assertions (Token: pressed node detached; StrategyCardImage: `onPlay` called 0 times). After the edits the
same files pass.

### Skipped

- `npm run build` — no imports/assets/Vite change.
- `docs/PROGRESS.md` — the orchestrator owns the block entry and the commit.

