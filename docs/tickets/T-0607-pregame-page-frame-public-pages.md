---
id: T-0607
title: Shared pre-game page frame in the design system, applied to Rules, Components, Codex, Round and News
status: done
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

## Progress

- Mapped PG-01..11. `PublicPageShell.tsx:26` already owns route-aware navigation; keep it as the PageFrame adapter. `ComponentsLibraryBody.tsx:675` puts PAX before layout; use a page-only grid. `FactionPreview.tsx:254` exposes a labelled section for scoped Codex styling without editing setup. Next: frame, readers and split views.
- `ds/PageFrame.tsx:12` and shared navigation wired, News/Round panel treatments added, `RulesBrowserPage.tsx:85` resolves the default topic. Next: library, gallery and scene sizing, then QA.
- Library page grid/default (`LibraryPage.tsx:28`), gallery and full-height preview (`FactionCodexPage.module.css:8`) done. Scoped the shared preview treatment to the public page per ownership. Next: run TS, ESLint, Vitest, build and shell sweep; verify shots.
- TS, lint, Vitest (148), build and full shell (60 shots / zero findings) green. Eye check caught a nested wrapper (`FactionSummary.tsx:494`) hiding the name override and the default Rules edge not matching NavLink on bare `/rules`. Adjusted selectors and neutralized resting input borders. Next: refresh the six affected shell views only and check final colors.
- Final public sweep passed. Verified gold default Rules edge and white faction names at all three widths (`RulesBrowserPage.module.css:19`, `FactionCodexPage.module.css:29`). Ready for screenshot review.

## Result

`frontend/src/ds/{PageFrame.*,index.ts,tokens.css}` supplies the frame and selection tokens. `pages/public/PublicPageShell.*` owns routing and return context. Updated `domains/rules/RulesBrowserPage.*`, `domains/library/ComponentsLibrary.module.css`, `pages/public/{LibraryPage.tsx,NewsPage.*,RoundPage.*,routes.test.tsx}`, `round/RoundTimeline.module.css` and `codex/{CodexGallery,FactionCodexPage}.module.css`. Rules and Components open populated, while explicit URLs take priority.

Shots relative to `fuzz_reports/shell/shots/` (gallery: `index.html`):

| Finding | 1280 | 1366 | 1920 |
|---|---|---|---|
| PG-01 | `codex__1280.png` | `codex__1366.png` | `codex__1920.png` |
| PG-02 | `library__1280.png` | `library__1366.png` | `library__1920.png` |
| PG-03 | `rules__1280.png` | `rules__1366.png` | `rules__1920.png` |
| PG-04 | `rules__1280.png` | `rules__1366.png` | `rules__1920.png` |
| PG-05 | `library__1280.png` | `library__1366.png` | `library__1920.png` |
| PG-06 | `round__1280.png` | `round__1366.png` | `round__1920.png` |
| PG-07 | `news__1280.png` | `news__1366.png` | `news__1920.png` |
| PG-08 | `codex__1280.png` | `codex__1366.png` | `codex__1920.png` |
| PG-09 | `codex__1280.png` | `codex__1366.png` | `codex__1920.png` |
| PG-10 | `codex-sol__1280.png` | `codex-sol__1366.png` | `codex-sol__1920.png` |
| PG-11 | `news__1280.png` | `news__1366.png` | `news__1920.png` |

(f) Compared all six views by eye at 1366x768 and 1920x1080, also checked 1280. Header/title/nav positions stay consistent; rail and reader bottoms align; gallery portraits, name slots and filters share baselines; portrait and summary fill the scene together; dates and text align across news cards; phase stations and chapter margins are balanced. Reviewed reserved lab row, fixed portrait ratios and constant chip weights for layout stability; static shots do not test transitions.

QA: app tsc and scoped ESLint clean, Vitest 23 files / 148 passed, build passed (large chunk warning), `npm run e2e:shell` 20 passed / 60 shots / 0 findings. After CSS-only corrections, refreshed all six public views via the same Playwright shell config, 6 passed and gallery still 0 findings. `git diff --check` clean apart from line-ending warnings. Backend QA skipped (frontend only).

Orchestrator: reviewer APPROVE (NITs only), targeted QA green; Opus shot check OK (`fuzz_reports/shell/shots/{codex,codex-sol,rules,library,round,news}__{1366,1920}.png`); user accepted 2026-12-16 (round chapter left gutter and library "Try it" offset noted, not reworked). PG-10 styles are scoped to public pages; T-0609 must apply matching heading/name treatment in the lobby modal because shared setup files and lobby are outside this ticket.
