---
id: T-0519
title: Public pages and lobby browser polish - leaders once, honest seat count, accessible home controls
status: open
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

The Faction Codex page shows each faction's leaders twice; the lobby browser row says "2/6 seated" while bot seats are
drawn as filled; the home screen's pause toggle does not announce its state and still shows under reduced motion; the
"Learn" tiles read their text twice to a screen reader; the round page's tabs work around the design-system Tabs; the
"What's new" copy says a window "closes as soon as everyone has passed" although the bluff delay can keep it open. This
ticket fixes these small but visible inconsistencies.

## Context

- T-0481 (`docs/tickets/T-0481-*.md:195-198`): `FactionSummary` needs a `hideLeaders` prop
  (`frontend/src/domains/setup/FactionSummary.tsx`); export the library's `LabAction` instead of the codex `LabTryIt`
  mirror (`frontend/src/pages/public/codex/**`, `frontend/src/domains/library/**`); add a PAX-positive from-game test.
- T-0482: DS `Tabs.List` does not forward `activateOnFocus` (`frontend/src/ds/**` Tabs; `frontend/src/pages/public/RoundPage.tsx`
  selects on focus itself) - forward the prop and remove the workaround.
- T-0476 nits: "N/M seated" counts humans only while bots render filled; `movedAgo` boundaries untested -
  `frontend/src/domains/network/LobbyRow.tsx`, `LobbyBrowser.test.tsx`.
- T-0472 nits: pause toggle `aria-pressed` + changing label; toggle hidden under `prefers-reduced-motion`; Learn blurb
  announced twice - `frontend/src/pages/home/{Transmission,LearnTiles}.*`.
- T-0483 nit: "closes as soon as everyone has passed" ignores the bluff delay - `frontend/src/content/whatsNew.ts`
  (rule: `docs/rules/R54.md:75`).

## Steps

1. `FactionSummary.tsx` `hideLeaders`; codex page uses it; shared `LabAction`; PAX from-game test.
2. DS Tabs forwards `activateOnFocus`; `RoundPage.tsx` uses it.
3. `LobbyRow.tsx` - seat count includes bots ("N/M filled") or bots render as open - pick the one matching the filled dots;
   `movedAgo` boundary tests.
4. Home: `aria-pressed` + label, reduced-motion hides the toggle, Learn blurb announced once.
5. `whatsNew.ts` - accurate sentence (mentions the bluff delay).

## Done when

- Each point has a test by role (or a text test for `whatsNew.ts`); leaders appear once on a codex page.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/setup src/pages src/ds src/domains/network src/content src/domains/library
npx vitest --run src/domains/setup src/pages src/ds src/domains/network src/content src/domains/library
```

## Out of scope

- Lobby backend (T-0511..T-0513); page layouts.
