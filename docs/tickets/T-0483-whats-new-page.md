---
id: T-0483
title: "What's new" page fed by a player-facing changelog
status: open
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
