---
id: T-0424
title: Decision windows and reaction banners show "What just happened" (last few Activity entries)
status: open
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
