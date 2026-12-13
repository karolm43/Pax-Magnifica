---
id: T-0482
title: "How a round works" page - an interactive round timeline
status: done
owner: designer
scope: frontend
created: 2026-12-13
---

## Progress

- Read ticket, AGENTS frontend/rules discipline, TIONLINE_REFERENCE, current RoundPage + routes.test.
- Finding: `routes.test.tsx:155-171` requires all 8 chapter h2 headings in order on `/round`; therefore the timeline (h3 panel) sits above the unchanged ordered chapter sections, which stay as h2s.
- Finding: rules slugs verified in `docs/rules_tirules/` INDEX: `R_game_round`, `R_strategy_phase`, `R_strategy_card`, `R_action_phase`, `R_tactical_action`, `R_strategic_action`, `R_status_phase`, `R_objective_cards`, `R_agenda_phase`, `R_agenda_card`.
- Findings (art reuse): strategy images via `getStrategyCardByInitiative` (`entities/lookup/strategyCards.ts`, fallback plate like StrategyCardPicker); units via shared `Unit` (`--unit-fit` container); command token image as in `CommandTokenCard.tsx:27`; status via `ObjectiveDetailsCard` with `corner` objective; agenda via `AgendaCard` fed from `getAgenda("revolution")`.
- Next: build `round/RoundTimeline.tsx` + css, rewire RoundPage, add co-located test, then QA (tsc, eslint, vitest, build).
- Done: `round/RoundTimeline.tsx` (+ `.module.css`) — 4 tab stations, roving tabindex, Arrow/Home/End, panel with chapter text verbatim + rules links + action sub-chapter anchors; art from strategy-card lookup, `Unit` sprites (`--unit-fit`), command-token asset, `ObjectiveDetailsCard`, `AgendaCard`. `RoundPage.tsx` renders timeline above the unchanged 8 ordered h2 chapters.
- Done: `round/RoundTimeline.test.tsx` (6 tests). Interim run: `src/pages/public/round` + `routes.test.tsx` — 25 passed (1 initial failure was the test querying a unit sprite by alt text; sprites use role="img", fixed the query).
- Next: full QA — tsc, eslint src/pages, vitest src/pages src/styles, build.
- Done: full QA green (see Result). Anti-vacuity mutation checked and reverted. Ready for review.
- Attempt 2 (reviewer CHANGES_REQUESTED): replaced hand-rolled tablist with DS `Tabs` (Base UI);
  automatic activation via tab `onFocus` glue because Base UI defaults manual and the DS
  `Tabs.List` wrapper does not forward `activateOnFocus` (verified: arrows moved focus only, selection
  stayed — the keyboard test failed before the glue, passes after). Panels stay mounted/hidden so
  `aria-controls` resolves (new test). Panel trimmed to title (non-heading `<p>`) + intro + art +
  rules links + "Read the full chapter" anchor to the existing h2 ids; points/hint/sub-links removed.
  Vertical orientation under 720px via `matchMedia` listener (jsdom-guarded; new ArrowDown test with stub).
  NITs: plate fallback now `role="img"`, fan div label removed, initiatives [1,4,6,8] rationale commented,
  tests by accessible name + Home/End + from/game return-context, `RoundPage.module.css` moved beside
  `RoundPage.tsx` (deleted from `round/`). Interim: round + routes tests 28 passed.
- Next: full QA (tsc, eslint src/pages, vitest src/pages src/styles, build), then status review.

## Goal

`/round` shows one game round as a horizontal timeline of four phases: Strategy → Action → Status → Agenda.
Each phase is a large station illustrated with our real components:
- **Strategy:** the strategy cards.
- **Action:** command tokens, a system tile, unit sprites.
- **Status:** objectives.
- **Agenda:** an agenda card.

Clicking a station opens its explanation beneath it (intro, key points, tip) with links to the matching
`/rules/<slug>` topics. Keyboard arrows move between phases. On narrow screens the timeline becomes vertical.

## Context

- Page shell and plain content from T-0480 (`frontend/src/pages/public/RoundPage.tsx`).
- Text comes only from `CHAPTERS` (`frontend/src/domains/tutorial/tutorialContent.ts:29-251`: `round`
  `:141-153`, phases `:154-251`). Do not write new rules text. Missing text belongs in a separate ticket.
- Rules deep links: `frontend/src/domains/rules/topicHref.ts:17-24` (slugs from `GET /bot/rules`).
- Art to reuse: strategy card images and component art already rendered by `frontend/src/domains/strategy/**`,
  `frontend/src/domains/objectives/**`, `frontend/src/domains/agenda/**`, unit sprites
  (`frontend/src/shared/ui/Unit/unitSprites.css`). Find the existing image components and import them.
- Style rule: `docs/tickets/ref/TIONLINE_REFERENCE.md` "Lead with our strengths". 12 px floor, reduced
  motion, DS tabs/roles (`tablist` / `tab` / `tabpanel`). Depends on T-0480 and T-0481 (one designer at a time).

## Steps

1. `+frontend/src/pages/public/round/RoundTimeline.tsx` (+ css) — stations as `tab`s, the panel as
   `tabpanel`, illustrations from existing components.
2. `frontend/src/pages/public/RoundPage.tsx` — render the timeline.
3. `+frontend/src/pages/public/round/RoundTimeline.test.tsx` — 4 tabs in order; selecting "Agenda" shows the
   agenda chapter text; ArrowRight moves the selection; rules links point to `/rules/...`.

## Done when

- `/round` is an illustrated, keyboard-navigable timeline using only existing text and art.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages/public
npx vitest --run src/pages/public src/styles
npm run build
```

## Out of scope

- Editing tutorial texts. The in-game HowToPlay modal.

## Result

Files (only in-scope paths touched):

- `frontend/src/pages/public/round/RoundTimeline.tsx` — 4-station tablist timeline; panel shows the
  station's `CHAPTERS` chapter verbatim (title/intro/points/hint), rules links via `topicHref`
  (slugs verified in `docs/rules_tirules/` INDEX and cited in the header comment), and for Action
  anchor links to its tactical/strategic/combat sections below. Art reused: strategy-card images via
  `getStrategyCardByInitiative` with plate fallback, command-token asset + `Unit` sprites
  (`--unit-fit`), `ObjectiveDetailsCard` (`corner`), `AgendaCard` (`getAgenda("revolution")`).
  Keyboard: roving tabindex, ArrowRight/ArrowLeft (wrapping), Home/End, automatic activation.
- `frontend/src/pages/public/round/RoundTimeline.module.css` — Chronicle gold track/stations on DS
  tokens, vertical track under 720 px, panel fade off under `prefers-reduced-motion`, no text < 12 px.
- `frontend/src/pages/public/round/RoundPage.module.css` — one framing line (navigation text only).
- `frontend/src/pages/public/RoundPage.tsx` — timeline above the unchanged 8 ordered chapter sections.
- `frontend/src/pages/public/round/RoundTimeline.test.tsx` — 6 tests by role: tab order/selected state,
  Agenda click shows agenda chapter + real agenda card, ArrowRight/ArrowLeft move selection and focus,
  rules links are exactly `/rules/R_strategy_phase|R_strategy_card|R_agenda_phase|R_agenda_card`,
  strategy-card and token/unit art present.

QA (`frontend/`, after final edit):

- `npx tsc --noEmit -p tsconfig.app.json` — no errors.
- `npx eslint src/pages` — no issues.
- `npx vitest --run src/pages src/styles` — 17 files, 167 tests passed (includes the unchanged
  `routes.test.tsx` round-page heading-order test).
- `npm run build` — built (only the pre-existing >500 kB chunk warning).
- Anti-vacuity: temporarily changed ArrowRight to select the current station — the keyboard test
  failed (1 of 6), proving the test bites; reverted and re-ran green (6 passed).

Skipped: backend QA (frontend-only); live-browser visual check (jsdom tests only — card sizes in the
art slot were not eyeballed in a real browser).

For the orchestrator to decide: the timeline panel repeats its chapter below the timeline because
`routes.test.tsx` requires all 8 chapters as h2 in order; if you want the timeline to replace the
chapter list, that test needs a deliberate update in a separate ticket.

### Attempt 2

Reviewer CHANGES_REQUESTED addressed; duplication decision applied (full chapters stay below,
`routes.test.tsx` untouched):

- Hand-rolled tablist replaced with the DS `Tabs` primitive (`Tabs.List/Tab/Panel`, controlled value).
  Panels stay mounted (hidden), so every tab's `aria-controls` resolves — new test asserts it.
  Automatic activation glue: DS `Tabs.List` does not forward Base UI's `activateOnFocus` (default
  `false`, arrows would only move focus — verified in a failing run before the glue), so each tab
  selects on focus; arrows/Home/End then move between phases as the ticket requires.
- Orientation follows the layout: `matchMedia("(max-width: 720px)")` listener flips the DS
  `orientation` to vertical (ArrowUp/ArrowDown work there), guarded for jsdom. New test stubs the
  query and drives ArrowDown.
- Panel trimmed per the duplication decision: chapter title as a non-heading `<p>` (NIT 2), intro line
  verbatim, art, rules links (`topicHref`), and "Read the full chapter" anchor to the existing stable
  h2 ids (`#round-chapter-<id>` in RoundPage). Points/hint/sub-chapter links removed; a test asserts
  the agenda panel does not contain the chapter's first point.
- NIT 3: strategy-plate fallback is `role="img"` with its label; the fan wrapper's role-less
  `aria-label` removed. NIT 5: `FAN_INITIATIVES` rationale commented (four faces, spread 1/4/6/8).
  NIT 6: tests query tabs/panels by accessible name (DOM order via `compareDocumentPosition`, no
  concatenated textContent), plus Home/End, ArrowLeft wrap, vertical ArrowDown, and a
  `?from=game&game=local-1` return-context case asserting the preserved query on rules hrefs.
  NIT 7: `RoundPage.module.css` moved from `round/` to beside `RoundPage.tsx`.
- Visual design kept: station discs/track/panel layout unchanged, restyled onto DS tab selectors
  (`data-active`; DS default underline suppressed, hidden panels forced `display:none` over the
  grid rule).
- QA after final edit: `tsc` clean; `eslint src/pages` clean (one unnecessary assertion in the test
  found and removed, then re-run clean); `vitest --run src/pages src/styles` 17 files / 170 tests
  passed (timeline now 9 tests); `npm run build` built (pre-existing chunk-size warning only).
- Anti-vacuity: the keyboard test failed against the plain DS Tabs (focus moved, `aria-selected`
  stayed) before the focus glue — proving it bites on activation; after the glue it passes.
  Skipped checks unchanged from Attempt 1 (no backend QA, no live-browser visual check).
