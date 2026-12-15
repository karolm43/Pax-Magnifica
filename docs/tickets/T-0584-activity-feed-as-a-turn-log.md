---
id: T-0584
title: Activity feed as a turn log - chronological, Round > Phase > Player's turn > Step, fold, search, export
status: done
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

## Result

### Changed files

- `frontend/src/domains/game-shell/components/ActivityPanel/activityTree.ts` (new) — pure `buildActivityTree`: Round > Phase > turn groups (by `turn_player`, split after `turn.end` / `turn.pass` / `turn.next`) > step headings (`MOVEMENT`, `SPACE_CANNON`, `SPACE_COMBAT`, `INVASION`, `PRODUCTION`; `ACTIVATION` none). Only phase `ACTION` entries with `turn_player` form turn groups; a STATUS commit carrying `turn_player`/`step` stays a loose phase line. Legacy entries stay loose under round/phase.
- `frontend/src/domains/game-shell/components/ActivityPanel/activitySearchText.ts` (new) — data-derived lowercase search text: actor/target/turn-player names, subject/detail, facts' value/detail/planet, static names via `hintFor` + system name; no React nodes, no private fields.
- `frontend/src/domains/game-shell/components/ActivityPanel/ActivityPanel.tsx` — chronological tree render, foldable round/phase/turn/step headers (`aria-expanded`), `<PlayerTag>` on turn headers, HH:MM header times with full-date tooltip, per-row relative time removed (row `title` only), `Search the log` searchbox combined with category/player filters, `Export the log` Blob download (`activity-r<round>.txt`) of visible `innerText` with folded groups temporarily expanded, sticky-bottom scroll. Existing digest, filters, undone/since markers kept.
- `frontend/src/domains/game-shell/components/ActivityPanel/ActivityPanel.module.css` — minimal class hooks for the new headers/search/export/step rows (look deferred to T-0587).
- `frontend/src/domains/game-shell/components/ActivityPanel/activityTree.test.ts` (new)
- `frontend/src/domains/game-shell/components/ActivityPanel/activitySearchText.test.ts` (new)
- `frontend/src/domains/game-shell/components/ActivityPanel/ActivityPanel.test.tsx` (new) — rendered under `StrictMode`.

`describeActivity.tsx` was not changed.

### QA

```text
$ cd frontend
$ npx tsc --noEmit -p tsconfig.app.json
TypeScript: No errors found

$ npx eslint src/domains/game-shell/components/ActivityPanel
ESLint: No issues found

$ npx vitest --run src/domains/game-shell/components/ActivityPanel
Test Files  38 passed (38)
     Tests  173 passed (173)
```

Skipped: full frontend suite / `npm run build` / e2e (only the ticket's ActivityPanel QA requested; no Vite/asset/import-map changes).

### Anti-vacuity

1. Disabled production turn grouping (`isTurnEntry` returned `false` in `activityTree.ts`), ran `activityTree.test.ts` + `ActivityPanel.test.tsx`:
   - `activityTree.test.ts > splits turns after turn.end even when the same player acts again`: `AssertionError: expected [ 'entry', 'entry', 'entry' ] to deeply equal [ 'turn', 'turn' ]`
   - `activityTree.test.ts > groups step headings inside a turn, with no heading for ACTIVATION`: `AssertionError: expected 'entry' to be 'turn'` (line 91)
   - `activityTree.test.ts > treats a STATUS commit carrying turn/step as a loose phase line (closing action phase)`: `AssertionError: expected 'entry' to be 'turn'` (line 129)
   - `ActivityPanel.test.tsx > folds a turn, hiding its lines, and keeps the fold across new entries`: `Unable to find an accessible element with the role "button" and name /Sol's turn/`
   - `ActivityPanel.test.tsx > treats a STATUS commit carrying turn/step as a loose line, not a turn`: same missing `/Sol's turn/` button.
   - Restored -> `activityTree.test.ts` 10 passed, `ActivityPanel.test.tsx` 8 passed.

2. Disabled `activitySearchText` (returned `""`), ran `activitySearchText.test.ts` + `ActivityPanel.test.tsx`:
   - `activitySearchText.test.ts > includes actor, target and turn-player display names plus subject and detail`: `AssertionError: expected '' to contain 'federation of sol'`
   - `activitySearchText.test.ts > resolves fact values, details and planets through the static lookups`: `AssertionError: expected '' to contain 'gravity drive'`
   - `activitySearchText.test.ts > resolves a strategy card value and is lower-cased for matching`: `AssertionError: expected '' to contain 'leadership'`
   - `ActivityPanel.test.tsx > search hides non-matching lines (using resolved names) and empty groups`: `Unable to find an element with the text: /researched/`
   - `ActivityPanel.test.tsx > exports the visible log ...`: `Unable to find an accessible element with the role "button" and name /Nekro's turn/`
   - Restored -> both files green.

3. Reversed tree input and disabled the export handler in `ActivityPanel.tsx`, ran `ActivityPanel.test.tsx`:
   - `shows entries chronologically, oldest at the top ...`: `AssertionError: expected +0 to be truthy` (document-order check failed)
   - `folds a turn, hiding its lines, and keeps the fold across new entries`: `Expected the element to have attribute:` (fold state lost on reverse key)
   - `exports the visible log as activity-r<round>.txt ...`: `AssertionError: expected null to be 'activity-r1.txt'`
   - Restored -> `ActivityPanel.test.tsx` 8 passed; final full directory run 173 passed.

### Open questions

None.

### Attempt 2

Review fixes:

- `activityTree.ts`: round and phase keys now include `firstSeq` (`round:<n>:<seq>`, `phase:<n>:<phase>:<seq>`), so non-consecutive repeated rounds/phases (history jump) have distinct keys and fold independently. Added `filterActivityTree` to narrow a tree built from the full feed while preserving header keys/times; the panel now filters the unfiltered tree, so a turn's key stays stable when search hides its first entry.
- `ActivityPanel.tsx`: header `<time>` is `aria-hidden="true"` (round/phase accessible names are just their labels; turn already has an explicit `aria-label`); Export is disabled when the visible log is empty; search text is cached per `seq` in a `Map` keyed by `ctx` so typing does not rebuild it for every entry.
- `ActivityPanel.module.css`: removed dead `.band b`, `.bandLabel`, `.bandEnd`, `.time` rules.
- Tests added: repeated round/phase keys and `filterActivityTree` key preservation in `activityTree.test.ts`; unit async-id (`cv` -> Carrier) and `display_name` player search in `activitySearchText.test.ts`; repeated rounds independently foldable, turn fold state stable when search hides its first entry, legacy entry rendered as a loose line, Export disabled when empty/after no-match in `ActivityPanel.test.tsx`.

QA:

```text
$ cd frontend
$ npx tsc --noEmit -p tsconfig.app.json
TypeScript: No errors found

$ npx eslint src/domains/game-shell/components/ActivityPanel
ESLint: No issues found

$ npx vitest --run src/domains/game-shell/components/ActivityPanel
Test Files  38 passed (38)
     Tests  181 passed (181)
```

Anti-vacuity (attempt 2):

1. Temporarily reverted round/phase keys (dropped `firstSeq`), removed `<time aria-hidden>`, built the panel tree from `visibleEntries` again, and removed Export `disabled`; ran `activityTree.test.ts` + `ActivityPanel.test.tsx`:
   - `gives non-consecutive repeated rounds and phases distinct keys`: `AssertionError: expected 2 to be 3 // Object.is equality`
   - `shows entries chronologically ...`: `Unable to find an accessible element with the role "button" and name "Round 1"` (time leaked into the accessible name)
   - `search hides non-matching lines ...`: failed on the Export `toBeDisabled` assertion
   - `keeps turn fold state when search hides the turn's first entry`: `Expected the element to have attribute:` (aria-expanded)
   - `keeps repeated rounds independently foldable`: `Expected the element to have attribute:` (aria-expanded)
   - `disables Export when the visible log is empty`: Export enabled unexpectedly
   - Restored -> all green.

2. Temporarily removed actor/target/turn `playerName` pushes and unit-name resolution from `activitySearchText.ts`; ran `activitySearchText.test.ts`:
   - `resolves unit async ids to their unit names`: `AssertionError: expected 'p1 p1 p1 federation of sol cv cv' to contain 'carrier'`
   - `includes a player's display_name when no faction name is known`: `AssertionError: expected 'p3 p3' to contain 'carol'`
   - `includes actor, target and turn-player display names ...`: `AssertionError: expected 'p1 p2 p1 105 mecatol rex gd gd gravit…' to contain 'federation of sol'`
   - Restored -> 6 passed; final full directory run 181 passed.
