---
id: T-0517
title: "What just happened" reuses the Activity panel filter; banner styles stop leaking; toggle tested
status: done
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

The short "What just happened" list in decision windows and reaction banners copies its filter and markup from the
Activity panel, so the two can disagree about which events a player sees. A style rule in the held-play banner also
restyles that list. This ticket makes the list reuse the Activity panel's own filter and line component, scopes the
banner style, and adds the missing toggle test.

## Context

- T-0424 nits (`docs/tickets/QUEUE.md` T-0424 row): "`HeldPlayBanner.module.css:42-46` `.text span` overrides
  RecentActivity styles; `hideRecentActivity` prop unused; filter/markup duplicated from ActivityPanel; no HeldPlayBanner
  toggle test".
- Files: `frontend/src/domains/game-shell/components/ActivityPanel/RecentActivity.tsx` (+ test), ActivityPanel filter
  (`rg -n "filter" frontend/src/domains/game-shell/components/ActivityPanel/*.tsx`),
  `frontend/src/shared/ui/DecisionFrame/DecisionFrame.tsx:108,146,289` (`hideRecentActivity` - used only by its test:
  either a real caller needs it or remove it), `BottomHandDock/HeldPlayBanner.tsx`, `HeldPlayBanner.module.css`
  (designer T-0494 owns this CSS file - wait for it).

## Steps

1. Extract the Activity panel's visibility filter into one exported function; `RecentActivity` uses it and the same line
   component as the panel.
2. `HeldPlayBanner.module.css` - scope `.text span` so it no longer matches RecentActivity.
3. `DecisionFrame.tsx` - remove `hideRecentActivity` (and its test case) unless a caller needs it.
4. `+frontend/src/domains/game-shell/components/BottomHandDock/HeldPlayBanner.test.tsx` - the "What just happened" toggle
   expands and collapses (by role).

## Done when

- One filter for both lists (test: an event hidden in the panel is hidden in the list); toggle test passes.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/BottomHandDock src/shared/ui/DecisionFrame
npx vitest --run src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/BottomHandDock src/shared/ui/DecisionFrame
```

## Out of scope

- Which events Activity shows (backend), banner layout.

## Result

Changed files:

- `frontend/src/domains/game-shell/components/ActivityPanel/activityFilter.ts` (new): the panel's
  category filters extracted as `ACTIVITY_FILTERS` + `matchesActivityFilter(entry, filter)` — one
  exported definition of visibility. `ActivityPanel.tsx` uses it for its toolbar chips and counts;
  `RecentActivity.tsx` reuses the default `"all"` view through the same function (plus its existing
  in-state `seq <= current_seq` drop, kept and documented: the panel keeps undone entries flagged,
  the short list never showed them).
- `frontend/src/domains/game-shell/components/ActivityPanel/ActivityLine.tsx` (new): one entry's
  headline + fact chips, shared by the panel's `Row` and `RecentActivity`'s `RecentRow` (each keeps
  its own frame). Side benefit: fact tone colours (`data-tone`) now style the short list too, via the
  panel's classes. The now-dead `.headline b`/`.facts`/`.fact` rules in `RecentActivity.module.css`
  were removed in Attempt 2 (below; grep showed no remaining user).
- `frontend/src/shared/ui/DecisionFrame/DecisionFrame.tsx`: `hideRecentActivity` removed (prop,
  default, conditional) — grep showed its only caller was its own test; `RecentActivity` now renders
  unconditionally after the subtitle. The opt-out case was removed from `DecisionFrame.test.tsx`.
- `frontend/src/domains/game-shell/components/BottomHandDock/HeldPlayBanner.test.tsx` (new): the
  "What just happened" toggle in the held-play banner expands and collapses the list (by role), and a
  CSS regression test asserts no `.text span` descendant selector exists in `HeldPlayBanner.module.css`.
- `HeldPlayBanner.module.css` is unchanged in this diff: the `.text > span` direct-child scoping the
  ticket asks for already landed in T-0434 (commit `829361a7`, "Direct children only: the nested spans
  of RecentActivity keep their own styles (T-0424 review)"); the new test locks it in.
- Tests: `activityFilter.test.ts` (new, unit: default view hides God Mode, each chip shows only its
  kinds, `admin` is the only God-Mode view) and a RecentActivity test proving an entry the panel hides
  by default is hidden in the short list too.

QA (in `frontend/`, this session):

- `npx tsc --noEmit -p tsconfig.app.json` — pass (exit 0), re-run after the final test-file lint fix.
- `npx eslint src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/BottomHandDock src/shared/ui/DecisionFrame`
  — pass (exit 0; one initial `require-await` error in the new test's mock fixed).
- `npx vitest --run src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/BottomHandDock src/shared/ui/DecisionFrame`
  — pass: 49 files, 241 tests.

Skipped: backend QA and `npm run build` (ticket QA does not include them; pure TS/CSS-module-internal
change, no new imports across bundles — the new modules are same-folder relative imports).

### Anti-vacuity

Each break was applied by editing only my own file, captured, then restored (no git stash/checkout):

1. Shared filter (mutation-based, not a behaviour-change proof): extracting the filter is a refactor —
   `RecentActivity` already excluded God Mode via its own copy, so no new behaviour is claimed here.
   The check is a mutation: in `activityFilter.ts` the default view temporarily returned `true`, and
   both the unit test and the RecentActivity integration test failed, proving both exercise the one
   shared function (a future drift back to a private copy would not be caught by the unit test alone,
   but the pair locks the contract). Failures:
   `activityFilter.test.ts > the default 'all' view hides God-Mode entries...` — `expected true to be false`;
   `RecentActivity.test.tsx > an entry the panel hides by default (God Mode) is hidden here too` —
   `expected [ 'Round 2 begins', …(2) ] to deeply equal [ 'Round 2 begins', 'Round 1 begins' ]`.
   Restored; both green again in the full QA run.
2. Banner CSS: temporarily changed `.text > span` back to `.text span` in `HeldPlayBanner.module.css`.
   Failure: `HeldPlayBanner.test.tsx > banner text styles never reach into RecentActivity's spans` —
   `expected '…' not to match /\.text\s+span/`. Restored to `.text > span` (identical to HEAD).
3. Toggle: temporarily commented out `<RecentActivity />` in `HeldPlayBanner.tsx`. Failure:
   `HeldPlayBanner.test.tsx > 'What just happened': the toggle expands and collapses the recent list` —
   `Unable to find an accessible element with the role "button" and name "What just happened"`.
   Restored (file back to HEAD).

Open questions: none.

### Attempt 2

Reviewer CHANGES_REQUESTED fixes, same folders only:

- SHOULD_FIX: `RecentRow`'s body wrapper in `RecentActivity.tsx` is now a `<div>` instead of a
  `<span>` (the shared `ActivityLine` renders `<div>`s; a span wrapper was invalid HTML). Same class,
  no layout change (the element is a flex item either way).
- NIT: removed the dead `.headline b`, `.facts` and `.fact` rules from `RecentActivity.module.css`
  (grep for `styles.headline|facts|fact` across `frontend/src` found no remaining user — the one hit
  is SystemDossier's own module).
- NIT: `HeldPlayBanner.test.tsx` CSS assertion now uses `/\.text\s*>\s*span/`.
- NIT: new `ActivityLine.test.tsx` — headline + fact chips render by text with their `data-tone`
  attributes; a fact-less entry renders the headline only. Anti-vacuity (mutation): temporarily
  disabling the facts block in `ActivityLine.tsx` failed `renders the headline and every fact chip
  with its tone` (`Unable to find an element with the text: to Quann`); restored, green in the full run.
- NIT: the Anti-vacuity note for the RecentActivity filter test (item 1 above) is reworded as
  mutation-based — a refactor with unchanged behaviour, guarding the shared contract rather than
  proving a new behaviour.

QA (Attempt 2, in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` — pass (exit 0).
- `npx eslint src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/BottomHandDock src/shared/ui/DecisionFrame`
  — pass (exit 0).
- `npx vitest --run src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/BottomHandDock src/shared/ui/DecisionFrame`
  — pass: 50 files, 243 tests (241 + 2 new ActivityLine tests).
