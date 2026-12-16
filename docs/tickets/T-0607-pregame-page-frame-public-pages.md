---
id: T-0607
title: Shared pre-game page frame in the design system, applied to Rules, Components, Codex, Round and News
status: open
owner: designer
scope: frontend
created: 2026-12-15
---

## Goal

Rules, Components, Faction Codex (gallery and faction page), How a round works and What's new share one page frame:
the same background, header row with title and back to menu, content width, panel surfaces and buttons, following the
style spec of `docs/audit/2026-12-15/PREGAME_REVIEW.md`. Every finding the review assigns to T-0607 is fixed.

## Context

- User request 2026-12-15 (consistent, nice style everywhere before the game); designer on Opus Medium (user decision).
- Spec and findings: `docs/audit/2026-12-15/PREGAME_REVIEW.md` (T-0606) - `## Style spec`, rows owned by `T-0607`.
- Pages: `frontend/src/domains/rules/RulesBrowserPage.tsx`, `frontend/src/pages/public/{LibraryPage,CodexPage,RoundPage,NewsPage}.tsx`,
  `frontend/src/pages/public/codex/**` (gallery + `FactionCodexPage`), `frontend/src/domains/library/ComponentsLibrary*.tsx`
  (layout CSS only), each with its own `*.module.css` today.
- Design system: `frontend/src/ds/` (`index.ts`, `tokens.css`); 12 px floor guard `frontend/src/styles/minFontSize.test.ts`.
  Tests query by ARIA roles.
- Balanced layout, no jumping: `docs/UI_DECISIONS.md` (f) (user decision 2026-12-16).

## Steps

1. `+frontend/src/ds/PageFrame.tsx`, `+frontend/src/ds/PageFrame.module.css`, `+frontend/src/ds/PageFrame.test.tsx`:
   the page frame from the spec (background, header with title + back to menu + optional actions slot, content
   column); export it from `frontend/src/ds/index.ts`. New tokens go to `frontend/src/ds/tokens.css`.
2. Move the five pages onto `PageFrame`; delete the page-level CSS it replaces; keep each page's content and routes.
3. Fix every `T-0607` finding of the review.
4. Re-shoot with `npm run e2e:shell`; in `## Result` list each finding id with its shot path.

## Done when

- The five pages share `PageFrame` (same header, width, background) and every `T-0607` finding is fixed on the shots
  at 1280, 1366 and 1920; `e2e:shell` 0 automated findings; vitest green. Opus screenshot check closes the ticket.
- (f) checked by eye at 1366x768 and 1920x1080; what was checked is listed in `## Result`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/ds src/pages/public src/domains/rules src/domains/library
npx vitest --run src/ds src/pages/public src/domains/rules src/domains/library src/styles
npm run e2e:shell
```

## Out of scope

- Main menu and its modals (T-0608); lobby browser, creator, lobby room (T-0609); in-game windows; page content.
