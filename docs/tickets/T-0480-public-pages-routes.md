---
id: T-0480
title: Shareable page routes - /codex, /codex/:faction, /library, /round, /news
status: done
owner: builder
scope: frontend
created: 2026-12-13
---

## Goal

Our reference content gets real addresses you can open, bookmark and share, like `/rules` already does:
- the Faction Codex (`/codex`, `/codex/hacan`)
- the component encyclopedia (`/library`, `/library/relics/the-obsidian`)
- "How a round works" (`/round`)
- "What's new" (`/news`)

Each page has a top bar with Back (to the home screen, or back to the game when opened from it) and links to
the other pages.

## Context

- Router: `react-router-dom` `createBrowserRouter` in `frontend/src/main.tsx:36,101-169`. Existing pattern
  to copy: lazy `/rules` + `/rules/:slug` (`main.tsx:123-136`), with `?from=game&game=<id>` back-navigation
  (`frontend/src/domains/rules/topicHref.ts:17-24`, `RulesBrowserPage.tsx:76-77,201-234`, in-game link
  `HeaderGameControls.tsx:52`).
- `ComponentsLibrary` is a modal today (`frontend/src/domains/library/ComponentsLibrary.tsx:506-612`;
  `AppModal` `:536-542`; section default `:515`; `selectedId` `:237`; opened from `StartScreen.tsx:146,348-351`).
  Split its body from the modal shell so the same body renders in the modal and as `/library`. Add
  `initialSection` / `initialId` props. "Try it" (`:165,188-192`) must keep working.
- Tutorial content for `/round`: `CHAPTERS` in `frontend/src/domains/tutorial/tutorialContent.ts:29-251`
  (the `round` chapter `:141-153` and phase chapters `:154-251`).
- `/codex` and `/news` get placeholder page shells here. Their content is T-0481 and T-0483.
- Menu entries: `frontend/src/pages/StartScreen.tsx:292-293` and `MainMenu.tsx:216-283` navigate to the new
  routes instead of opening modals (the in-game "How to play" modal stays a modal).

## Steps

1. `+frontend/src/pages/public/PublicPageShell.tsx` (+ css) — shared top bar (Back honouring `from=game`, page
   links), our fonts.
2. `frontend/src/domains/library/ComponentsLibrary.tsx` — extract `+frontend/src/domains/library/ComponentsLibraryBody.tsx`;
   modal and page both use it; `initialSection` / `initialId`; selection syncs to the URL on the page.
3. `+frontend/src/pages/public/LibraryPage.tsx`, `+RoundPage.tsx` (renders the round + phase chapters in
   order, plain for now), `+CodexPage.tsx` and `+NewsPage.tsx` (shells), registered lazily in
   `frontend/src/main.tsx`.
4. `frontend/src/pages/StartScreen.tsx`, `frontend/src/pages/MainMenu.tsx` — menu entries navigate.
5. Tests: `+frontend/src/pages/public/routes.test.tsx` (each path renders its heading; `/library/<section>/<id>`
   preselects; Back with `from=game` goes to `/game`); `frontend/src/domains/library/ComponentsLibrary.test.tsx`
   stays green.

## Done when

- `/codex`, `/codex/:faction`, `/library[/:section[/:id]]`, `/round` and `/news` resolve. The library page
  is the same content as the modal. Menu links open the pages.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/library
npx vitest --run src/pages src/domains/library
npm run build
```

## Out of scope

- Codex content and look (T-0481), round page look (T-0482), news content (T-0483).
- `/rules` (already a page).

## Result

Routes `/codex`, `/codex/:faction`, `/library`, `/library/:section`,
`/library/:section/:id`, `/round` and `/news` resolve (lazy, in `main.tsx`).
The library body was split out of the modal: `ComponentsLibrary` is now the
thin `AppModal` shell around the new `ComponentsLibraryBody` (same content,
"Try it" intact — the modal test suite stays green), and `/library` renders
that body controlled by the URL: section and selected faction come from the
path (plural section spellings like `relics` accepted; a deck `:id` seeds the
deck search by alias/name slug) and selection syncs back with history-replacing
navigation that preserves `?from=game&game=`. `PublicPageShell` (Back via the
rules `ReturnControl`, links to all public pages preserving the return
context) wraps the pages; codex/news are plain shells for T-0481/T-0483 and
`/round` renders the round + phase chapters in order for T-0482. Menu entries
navigate: StartScreen's Components/Codex/What's-new go to `/library`, `/codex`,
`/news` (the modal mount left StartScreen; the in-game How-to-play modal is
unchanged), and MainMenu gained Faction Codex / What's new entries.

Changed files: `frontend/src/main.tsx`, `frontend/src/pages/StartScreen.tsx`,
`frontend/src/pages/MainMenu.tsx`, `frontend/src/domains/library/ComponentsLibrary.tsx`
(thin modal), `+frontend/src/domains/library/ComponentsLibraryBody.tsx`,
`frontend/src/domains/library/ComponentsLibrary.module.css` (page-height
variant), `+frontend/src/pages/public/{PublicPageShell.tsx,.module.css,
LibraryPage.tsx,CodexPage.tsx,NewsPage.tsx,RoundPage.tsx,routes.test.tsx}`.

QA (all run in `frontend/`):

- `npx tsc --noEmit -p tsconfig.app.json` — clean (an early run showed two
  errors in the parallel T-0474 `domains/setup/room/` files; the final run is clean).
- `npx eslint src/pages src/domains/library src/main.tsx` — no issues.
- `npx vitest --run src/pages src/domains/library` — 13 files, 141 tests passed
  (includes the unchanged modal suite `ComponentsLibrary.test.tsx`, 14 tests,
  and the new `routes.test.tsx`, 11 tests).
- `npm run build` — built OK (pre-existing chunk-size warnings only); new lazy
  chunks for the public pages present.

### Anti-vacuity

Temporarily disabled the URL plumbing in `LibraryPage.tsx` (passed
`initialId={null}`, `selectedFactionId={undefined}`,
`onSelectedFactionIdChange={undefined}` to the body) and ran
`npx vitest --run src/pages/public/routes.test.tsx`: **3 failed, 8 passed** —
"preselects the faction named by /library/factions/:id" (expected
`aria-selected="true"`), "preselects a deck card named by
/library/:section/:id" (`expected <span> to be null` — unfiltered deck),
"syncs section and faction selection back to the URL" (path stayed
`/library`). Restored the wiring (edit tool) and re-ran: 11/11 passed; full
scoped suite 141/141 passed afterwards.

Skipped: e2e (out of scope, designer T-0474 territory), backend QA (frontend-only).
Open questions: none. Note for the orchestrator: the tree also carries T-0474's
uncommitted setup/chat/e2e work — untouched here; stage only this ticket's files.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed:

- SHOULD_FIX (`LibraryPage.tsx`): `goToSection` now keeps the `:id` only when
  re-clicking the section already open (`next === section`); switching sections
  drops it, so `/library/action/fs1` → Factions goes to `/library/factions`,
  not `/library/factions/fs1`. Regression-tested both ways (drop on switch,
  keep on same-section re-click).
- (a) Unknown-route fallbacks tested in `routes.test.tsx`: unknown `:section`
  falls back to Factions, unknown faction `:id` selects nothing, unknown deck
  `:id` shows the "No cards match" empty state, unknown `:faction` renders the
  codex shell naming it — no crashes.
- (b) MainMenu: the duplicate "Faction Codex" nav entry is gone (the Learn tile
  links `/codex`); "What's new" stays, with a test (`MainMenu.test.tsx`: button
  present, click calls the handler; no Faction Codex *button*). `onCodex` prop
  removed from MainMenu and StartScreen.
- (c) `withReturnContext` extracted to `domains/rules/topicHref.ts` (now used by
  `topicHref` itself); the copies in `PublicPageShell.tsx`/`LibraryPage.tsx`
  deleted, both import the shared helper.
- (d) Deck search follows the URL: an external `:id` change in the same section
  updates the search (effect over the applied id), and editing the search calls
  `onDeckQueryEdit`, which makes LibraryPage drop the `:id` (replace) — the
  user's typed query survives because the body remembers ids it edited itself.
- (e) Stale comments fixed (`ComponentsLibrary.tsx` header,
  `ComponentsLibraryBody.tsx` body doc — no more StartScreen claims).
  Modal shell usage: a grep shows **no production surface mounts
  `ComponentsLibrary` today** — only `ComponentsLibrary.test.tsx` does. It is
  left in place deliberately: its suite is the modal-presentation contract the
  Done-when equivalence refers to ("same content as the modal"), and a future
  in-game host can mount it without re-splitting the body.

Attempt-2 QA (all run in `frontend/`): `npx tsc --noEmit -p tsconfig.app.json`
— clean; `npx eslint src/pages src/domains/library src/domains/rules
src/main.tsx` — no issues; `npx vitest --run src/pages src/domains/library
src/domains/rules` — 18 files, 175 tests passed (routes.test.tsx now 19 tests);
`npm run build` — built OK (pre-existing chunk-size warnings only).

#### Anti-vacuity (attempt 2)

Temporarily restored the old carry logic in `LibraryPage.tsx`
(`next === "factions" && id`) and ran the new regression test alone
(`npx vitest --run src/pages/public/routes.test.tsx -t "does not carry"`):
**1 failed** — `Expected element not to have text content: fs1` with the probe
showing `/library/factions/fs1`, reproducing the reviewer's exact bug.
Restored the fix (edit tool) and re-ran the full scoped QA above: green.
