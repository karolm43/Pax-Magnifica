---
id: T-0584
title: Activity feed as a turn log - chronological, Round > Phase > Player's turn > Step, fold, search, export
status: open
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

The Activity feed reads like a game log: oldest at the top, newest at the bottom (it follows new entries unless I
scrolled up). Lines sit under foldable headers: **Round 2** -> **Action phase 20:32** -> **[Sol] Sol's turn 20:33** ->
small step headings **MOVEMENT**, **SPACE COMBAT**, **INVASION**, **PRODUCTION** inside a tactical action. Other
players' secondaries and reactions stay inside the turn they happened in. A search box ("Search the log") hides
lines that do not match; an "Export the log" button downloads the visible log as text. The existing category and
player filters and the "since your last action" note keep working.

## Context

- User decision 2026-12-14: "in the feed everything like there" (reference log: `Round` > `Phase` (time) > `<player>'s
  turn` (time) > `Tactical action: X activates ...` > step headings > lines; rounds, phases and turns fold; search +
  export). Recorded by T-0578.
- Needs T-0583 (`activity.turn_player`, `activity.step`; `frontend/src/api/boardQueries.ts:743`). Legacy entries
  have neither -> they still group by round and phase, as loose lines.
- `frontend/src/domains/game-shell/components/ActivityPanel/ActivityPanel.tsx` (271 lines): `groupByRound` `:103-118`
  (round only), newest-first via `[...visibleEntries].reverse()` `:182`, band header `:249-254`, `Row` `:58-101`
  (relative time per row), filters `:171-181`, `:206-238`, digest `:187-205`.
- Turn boundaries: a new turn group starts when `turn_player` changes, or after an entry whose `action` is
  `turn.end`, `turn.pass` or `turn.next` (`src/core/activity.py:341-347`) - so two turns in a row by the same player
  (everyone else passed) are two groups.
- Step headings: when `step` changes inside a turn to `MOVEMENT`, `SPACE_CANNON`, `SPACE_COMBAT`, `INVASION`,
  `PRODUCTION` (labels "Movement", "Space cannon", "Space combat", "Invasion", "Production"); `ACTIVATION` gets no heading.
- Turn header player: `PlayerTag` (`frontend/src/shared/ui/PlayerTag/PlayerTag.tsx`, `known` from `ctx.players`) -
  the same tag the lines already use (`describeActivity.tsx:213-223`).
- Times: headers show `HH:MM` of their first entry (`formatAbsoluteTime` from
  `../GameEventPanel/eventFormatting`); lines keep the time only as a tooltip.
- Search text cannot come from React nodes; build it from data: actor/target/turn-player display names, `subject`,
  `detail`, each fact's `value`/`detail`/`planet`, plus static names resolved like `Named.tsx` `hintFor` (`:73-107`).
- Export: the visible list's `innerText` (headers + lines, folded groups expanded for the export) to
  `activity-r<round>.txt` via a Blob link; no server call.

## Steps

1. `+frontend/src/domains/game-shell/components/ActivityPanel/activityTree.ts` - pure
   `buildActivityTree(entries)` -> rounds -> phases -> items (`turn` groups with step headings, or loose lines).
2. `+frontend/src/domains/game-shell/components/ActivityPanel/activitySearchText.ts` - `activitySearchText(entry, ctx)`.
3. `ActivityPanel.tsx` - render the tree chronologically; headers are buttons with `aria-expanded` (fold state per
   header key, default expanded); stick-to-bottom scroll; search box (`role="searchbox"`, `aria-label="Search the
   log"`) combined with the existing filters (empty groups hidden); "Export the log" button; drop the per-row
   relative time (tooltip only).
4. Tests: `+frontend/src/domains/game-shell/components/ActivityPanel/activityTree.test.ts` (turn split on `turn.end`;
   same player twice = two turns; secondary by B inside A's turn; step headings; legacy entries loose);
   `+frontend/src/domains/game-shell/components/ActivityPanel/activitySearchText.test.ts`;
   `+frontend/src/domains/game-shell/components/ActivityPanel/ActivityPanel.test.tsx` (oldest first; folding a turn
   hides its lines; search hides non-matching lines; export button present).

## Done when

- Feed grouped and ordered as above; filters, digest and undone marking still work; new tests red on HEAD.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components/ActivityPanel
npx vitest --run src/domains/game-shell/components/ActivityPanel
```

## Out of scope

- `describeActivity.tsx` sentences, backend, the rail placement (T-0586), visual polish (T-0587), `RecentActivity.tsx`.
