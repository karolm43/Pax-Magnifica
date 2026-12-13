---
id: T-0483
title: "What's new" page fed by a player-facing changelog
status: done
owner: builder
scope: frontend
created: 2026-12-13
---

## Goal

`/news` lists what changed for players, newest first. Each entry has a date, a short headline, 1-3 plain
sentences and an optional link (`/codex/<faction>`, `/rules/<slug>`, `/library/...`). The home screen shows a
small "New" dot on the News link when there is an entry the player has not seen yet.

## Context

- No changelog source exists today (grep `changelog|whatsNew` finds nothing). `docs/PROGRESS.md` is the
  developer log: technical, English, per block. Use it only as raw material.
- Page shell from T-0480 (`frontend/src/pages/public/NewsPage.tsx`, `PublicPageShell.tsx`). Render with DS
  components (`frontend/src/ds/`). No custom visual design needed beyond a clean list.
- "Seen" state: localStorage key via the existing settings store pattern (`frontend/src/state/appStore.ts`).
- Writing style for entries: player language, no file names, no ticket ids, English.

## Steps

1. `+frontend/src/content/whatsNew.ts` — typed array `{date, title, body, href?}`, seeded with 8-12 entries
   summarising the player-visible changes of the last blocks in `docs/PROGRESS.md` (e.g. the new lobby room,
   the Codex and the Transmission home, once they land; earlier: window layout, PAX content, card lab "Try it").
2. `frontend/src/pages/public/NewsPage.tsx` — render the list; mark everything seen on open.
3. `frontend/src/pages/MainMenu.tsx` — "New" dot on the News link when the newest date is after the last seen.
4. `+frontend/src/content/whatsNew.test.ts` — entries sorted newest first, dates valid, `href`s match a known
   route prefix (`/codex`, `/rules`, `/library`, `/round`); `+frontend/src/pages/public/NewsPage.test.tsx` —
   list items render and the seen marker updates.

## Done when

- `/news` shows a readable, player-facing changelog, and the menu flags unseen news.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/content src/pages
npx vitest --run src/content src/pages
```

## Out of scope

- Automatic generation from git or PROGRESS. Future entries are added by hand as part of each block.

## Result

`/news` now renders a player-facing changelog and the main menu flags unseen news.

- `+frontend/src/content/whatsNew.ts` — 11 hand-written entries (newest first,
  2026-12-13 back to 2026-12-09), each `{date, title, body, href?}` in plain
  English taken from `docs/PROGRESS.md` / recent commits: shareable reference
  pages (`/codex`), the saga cover, the lobby browser tabs + read-only
  spectating, reading a save's story, the transmission hero (`/round`), the
  lobby room, VP target / first speaker (`/rules`), undo policy and faction
  deal, the window layout tidy, quicker reaction windows, and the library
  "Try it" (`/library`). No file names or ticket ids in the text. Seen state:
  `ti4_whatsNewSeenThrough` in localStorage via `readWhatsNewSeenThrough` /
  `markWhatsNewSeen` / `hasUnseenWhatsNew`, all guarded when storage is
  unavailable or the stored value is malformed.
- `frontend/src/pages/public/NewsPage.tsx` — semantic ordered list under
  `PublicPageShell`; entry titles with a `href` are links keeping the
  `?from=game&game=` return context (`withReturnContext`); a `<time dateTime>`
  per entry; marks everything seen on open.
- `frontend/src/pages/MainMenu.tsx` (dot only, +2 lines) — the "What's new"
  entry gets the existing `New` badge when `hasUnseenWhatsNew()`; NavItem's
  `aria-label` keeps the accessible name "What's new" unchanged.
- `+frontend/src/content/whatsNew.test.ts` (6 tests) and
  `+frontend/src/pages/public/NewsPage.test.tsx` (3 tests).

QA (all run in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` — clean.
- `npx eslint src/content src/pages` — no issues.
- `npx vitest --run src/content src/pages` — 13 files, 138 tests passed
  (incl. the existing `routes.test.tsx` and `MainMenu.test.tsx` suites).

### Anti-vacuity

1. Temporarily commented out `markWhatsNewSeen()` in `NewsPage.tsx` and ran
   `npx vitest --run src/pages/public/NewsPage.test.tsx`: **1 failed, 2 passed**
   — "marks everything seen on open" failed at
   `NewsPage.test.tsx:69` (`expected null to be '2026-12-13'`). Restored (edit
   tool) and re-ran green.
2. Temporarily made `hasUnseenWhatsNew()` return `false` in `whatsNew.ts`
   (the function the menu badge reads) and ran
   `npx vitest --run src/content/whatsNew.test.ts`: **4 failed, 2 passed**
   (e.g. `whatsNew.test.ts:107` `expected false to be true`). Restored and
   re-ran the full scoped QA above: 138/138 green.

Skipped: e2e and build (out of scope per ticket; no imports/assets changed
beyond the lazy `/news` page already registered by T-0480), backend QA
(frontend-only). The tree's parallel T-0474 setup/chat/e2e work was left
untouched; only this ticket's files are changed. Open questions: none.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed:

- BLOCKER: the false lobby-room claim ("host's choices are remembered for the
  next setup") is removed. The entry now says only that the host's settings
  are shared live with everyone at the table and the host can start once
  everyone is ready — verified against the live settings sync and the start
  gating below.
- SHOULD_FIX: the overstated "Peek at a saved game" entry is gone, merged
  into "Your saga": the card is built from the newest readable save's public
  story (fetched without loading the save) and shows chapter, standings and
  key moments. Entries: 11 -> 10.
- Every remaining entry re-verified sentence by sentence against the code
  (not just PROGRESS.md); text adjusted where it overstated (transmission
  voice is conditional on a clip existing, windows entry now only claims the
  newest-only stack / below-top-bar / "What just happened", "Try it" is
  conditional on a lab save existing). One-line evidence per entry:
  1. reference-pages — `frontend/src/main.tsx:140-170` routes `/codex`, `/library`, `/round`, `/news` exist as pages.
  2. your-saga — `frontend/src/pages/home/useLastSaga.ts:230-266` newest readable save's story is fetched without loading it; `SagaCard.tsx:246-286` renders chapter, standings, key moments.
  3. lobby-browser — `LobbyBrowser.tsx:554-556,576,600` Open lobbies / Your games / Watch tabs, search, filters; `:280-295` Watch mints a spectator (read-only).
  4. transmission-hero — `Transmission.tsx:4-9,285-289` portrait, typing quote, voice button only when a clip exists; `LearnTiles.tsx:18-37` Rules/Codex/Round tiles.
  5. lobby-room — `setupSync.ts:571-572,221-252` host settings PATCHed and read back by guests from the draft; `LobbyRoom.tsx:149-154` start stays blocked until blockers clear.
  6. victory-target — `lobbySettings.ts:13,30-32` VP options 10/12/14, speaker random-or-fixed; `SettingsColumn.tsx:181-211` Points and First speaker controls.
  7. undo-and-faction-deal — `lobbySettings.ts:21-25` Undo Everyone/Host only/Off; `SettingsColumn.tsx:288-289` each seat dealt two, picks one.
  8. window-layout — `AppModal.tsx:42-59` windows stay below the top bar, only the newest shows and others wait as pills; `RecentActivity.tsx:10-13` (mounted in `DecisionFrame.tsx:289`) last public moves.
  9. reaction-windows — `src/core/game_state.py:1944-1947` quick windows default on; `reaction_window.py:262-264` closes when all passed; `reactionWindowParts.tsx:7-18` neutral waiting line; `src/core/activity.py:2142-2167` grouped passed record on close.
  10. try-it — `ComponentsLibraryBody.tsx:206-242` "Try it" loads the card's lab save and opens the game as the acting seat; `:295-311` shown only where a lab save exists.
- NITs: transmission entry no longer links to `/round` (no href); dates now
  read "13 Dec 2026" via `formatWhatsNewDate` (ISO kept in `dateTime`); seen
  state is per-entry-id — localStorage holds the seen ids, so a new entry
  with an already-seen date still raises the dot (a legacy seen-through date
  migrates to the ids up to it); `MainMenu.test.tsx` gains badge tests
  (shown unseen, hidden after `markWhatsNewSeen()`).

Attempt-2 QA (all run in `frontend/`): `npx tsc --noEmit -p
tsconfig.app.json` — clean; `npx eslint src/content src/pages` — no issues;
`npx vitest --run src/content src/pages` — 13 files, 142 tests passed.

#### Anti-vacuity (attempt 2)

1. Forced `badge={undefined}` in `MainMenu.tsx` and ran
   `npx vitest --run src/pages/MainMenu.test.tsx`: **1 failed, 15 passed** —
   "badges What's new as New while news is unseen" failed at
   `MainMenu.test.tsx:98` (`getByText("New")` not found). Restored.
2. Temporarily replaced the per-id check in `hasUnseenWhatsNew()` with the
   old date-based logic and ran `whatsNew.test.ts` + `NewsPage.test.tsx`:
   **1 failed, 10 passed** — the new per-id test failed at
   `whatsNew.test.ts:99` (`expected false to be true`: all-but-newest seen,
   same date, date logic hid the dot). Restored; full scoped QA green again
   (142/142).

Skipped: e2e/build/backend (frontend-only, as before). No `domains/setup` or
chat files touched. Open questions: none.
