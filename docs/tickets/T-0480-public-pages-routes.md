---
id: T-0480
title: Shareable page routes - /codex, /codex/:faction, /library, /round, /news
status: open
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
