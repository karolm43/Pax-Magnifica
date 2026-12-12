---
id: T-0424
title: Decision windows and reaction banners show "What just happened" (last few Activity entries)
status: done
owner: builder
scope: frontend
created: 2026-12-12
---

## Goal

Every decision window and both reaction banners have a small collapsed "What just happened" toggle. Opened, it
lists the last 3-5 Activity entries (same wording as the Activity feed), so a player asked "Play something?" or
"Use your agent?" sees why without opening the Activity panel. Collapsed by default; the choice to keep it open
is remembered per browser.

## Context

- User decision 2026-12-12 (from tionline.app's "Last moves" in every prompt).
- `frontend/src/domains/offers/DecisionFrame.tsx:39-94` (props), footer/shortcuts `:149-170,347,357`.
- Banners: `frontend/src/domains/game-shell/components/BottomHandDock/ReactionPauseBanner.tsx`,
  `HeldPlayBanner.tsx` (T-0423 changes them first; this ticket depends on it).
- Activity data + text: `useActivityFeed` and `describeActivity.tsx`
  (`frontend/src/domains/game-shell/components/ActivityPanel/`, digest logic `ActivityPanel.tsx:218-235`).
  Render through the same describe function the feed uses, so text and privacy match the feed exactly.
- Remembered toggle: the existing local settings store `frontend/src/state/appStore.ts` (settings persisted via
  `saveSettingsToStorage`, `:151-153`) - add one boolean.
- 12 px text floor guard: `frontend/src/styles/minFontSize.test.ts`.

## Steps

1. `+frontend/src/domains/game-shell/components/ActivityPanel/RecentActivity.tsx` - collapsed toggle +
   last N entries via `useActivityFeed` + `describeActivity`; `+RecentActivity.test.tsx` (role-based).
2. `DecisionFrame.tsx` - render `RecentActivity` under the subtitle (opt-out prop for stacked prompts if needed).
3. `ReactionPauseBanner.tsx`, `HeldPlayBanner.tsx` - same component.
4. `frontend/src/state/appStore.ts` - persisted `showRecentActivity` flag.

## Done when

- Toggle present in decision windows and both banners; opened it shows the latest entries in feed wording;
  state survives reload. Enter/Esc shortcuts of DecisionFrame still work (focus not stolen by the toggle).

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/ActivityPanel src/domains/offers src/domains/game-shell/components/BottomHandDock src/state
npx vitest --run src/domains/game-shell/components/ActivityPanel src/domains/offers src/domains/game-shell/components/BottomHandDock src/styles
```

## Out of scope

- Activity feed panel itself (grouping, search), backend.

## Result

Done. Every expanded decision window and both reaction banners show a collapsed
"What just happened" toggle; opened, it lists the last 5 current Activity entries
(newest first) in the feed's own wording (`useActivityFeed` + `useActivityContext` +
`describeActivity`, the same path as `ActivityPanel`). God-Mode and undone (past
`current_seq`) entries are excluded, matching the feed's default view — only the public
Activity feed is read, so no hand information can leak. The open/closed choice is the
persisted `showRecentActivity` setting (default collapsed, survives reload). The feed
query only mounts while open, so collapsed windows pay no fetch, and the toggle never
takes focus on mount (DecisionFrame Enter/Esc verified intact).

Note on paths: the ticket cited `frontend/src/domains/offers/DecisionFrame.tsx`, which
does not exist — the only `DecisionFrame` is `frontend/src/shared/ui/DecisionFrame/DecisionFrame.tsx`
(the file with the subtitle/footer/shortcuts the ticket describes), so that is the file
edited. A `RecentActivity.module.css` sits next to the new component (12 px floor:
all text uses `--text-data`/`--text-meta`).

Changed files:

- `frontend/src/domains/game-shell/components/ActivityPanel/RecentActivity.tsx` (+ `.module.css`, `RecentActivity.test.tsx`) — new.
- `frontend/src/shared/ui/DecisionFrame/DecisionFrame.tsx` — renders `RecentActivity` under the subtitle; new opt-out prop `hideRecentActivity` for stacked prompts. Its test updated (footer button list + toggle/Enter/Esc test).
- `frontend/src/domains/game-shell/components/BottomHandDock/{ReactionPauseBanner,HeldPlayBanner}.tsx` — same component at the end of the banner text (+ toggle test in `ReactionPauseBanner.test.tsx`).
- `frontend/src/state/appStore.ts` — persisted `showRecentActivity` boolean (default `false`), saved via the existing `saveSettingsToStorage`.

QA (in `frontend/`, real output this session):

- `npx tsc --noEmit -p tsconfig.app.json` — exit 0.
- `npx eslint <changed files>` (RecentActivity + test, DecisionFrame + test, both banners + test, appStore) — exit 0, no findings.
- `npx vitest --run src/domains/game-shell/components/ActivityPanel src/domains/game-shell/components/BottomHandDock src/domains/offers src/state src/styles src/shared/ui/DecisionFrame` — 66 test files, 323 tests passed (includes the 12 px `minFontSize` guard over the new CSS).

Skipped: backend QA and e2e (frontend-only change, per AGENTS.md); the mandated
vitest folder list was run plus `src/shared/ui/DecisionFrame` because that is where
`DecisionFrame` lives.

### Anti-vacuity

Temporarily disabled the production change by editing only my own file
(`RecentActivity.tsx`: inserted `return null; // ANTI-VACUITY TEMP DISABLE` before the
render), then ran the new/extended tests:

- `npx vitest --run RecentActivity.test.tsx DecisionFrame.test.tsx ReactionPauseBanner.test.tsx`
  → 3 files failed, 7 tests failed / 20 passed. First failures:
  `TestingLibraryElementError: Unable to find an accessible element with the role "button" and name "What just happened"`
  (all 4 RecentActivity tests, the DecisionFrame toggle test, the ReactionPauseBanner toggle test) and
  `AssertionError: expected [ 'Never ask', 'Skip Esc', …(2) ] to deeply equal [ 'What just happened', …(4) ]`
  (DecisionFrame footer order).

Restored the render (edit tool only, no git revert) and re-ran: the same three files
green (31 tests), then the full QA above green (323 tests, tsc 0, eslint 0).
