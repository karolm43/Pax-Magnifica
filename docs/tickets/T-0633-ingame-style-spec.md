---
id: T-0633
title: In-game style spec written by the designer - her own visual language for the game table and its windows
status: done
owner: designer
scope: frontend
created: 2026-12-16
---

## Goal

The designer (GPT-6.3 Astra) defines the visual language of the game table and its windows and writes it down as
one page next to the design system. From here on she owns how the game looks (user decision 2026-12-16: "full
authority over the look"); every later in-game designer ticket applies her spec. The goal is one product that looks
designed by one hand, beautiful and consistent, readable at 1366 and 1920.

## Context

- User decision 2026-12-16: the designer has full authority over the look. Reviews and tickets describe problems and
  hard constraints; the visual solution is hers. Earlier specs and suggested fixes (`docs/audit/2026-12-15/PREGAME_REVIEW.md`
  `## Style spec`, `docs/audit/2026-12-14/SHELL_REVIEW.md`, T-0632 `INGAME_REVIEW.md`) are input she may keep,
  change or overrule - including the pre-game spec, as long as pre-game and in-game stay one family.
- Problems to solve: `docs/audit/2026-12-16/INGAME_REVIEW.md` (T-0632, findings + `## Patterns`),
  `SHELL_REVIEW.md` `## Patterns for the director`.
- Design system: `frontend/src/ds/` (`tokens.css`, `base.css`, `index.ts`, `FullscreenWindow.tsx`),
  `frontend/src/styles/typography.css`, `frontend/src/styles/zIndexVariables.css`.
- Hard constraints (user decisions / AGENTS.md - the only things the spec may not change):
  `docs/UI_DECISIONS.md` (a)-(f) (step trail, activation confirm, feed as turn log, planets in the hand dock, window
  layout: reaction banner slot on top and nothing covers it, no window covers the top bar `--map-viewport-top`,
  Decisions panel collapses to its pill; balanced layout, no jumping); 12 px floor
  (`frontend/src/styles/minFontSize.test.ts`); planets/systems picked on the map, techs only in `TechnologyOverlay`,
  unavoidable lists = large clickable chips; same game object = same component; z-index only from
  `zIndexVariables.css`; no new image or sound assets; tests query by ARIA roles.

## Steps

1. Write `+frontend/src/ds/STYLE.md` (English, about one page, structure is the designer's choice): surfaces and
   window frames, buttons and chips with their states, type roles and spacing, overflow cues and waiting pills, what
   holds at 1280 / 1366 / 1920. Every value is a `tokens.css` / `typography.css` token.
2. Add the tokens the spec introduces to `frontend/src/ds/tokens.css` (and `typography.css` if a type role changes),
   keeping existing token names working for current consumers.
3. Optional: a small `+frontend/src/ds/StyleSheetPreview.tsx` (or an addition to the existing dev UI page) that shows
   the surfaces, buttons and chips together, with a vitest render test, if the designer finds it useful.

The orchestrator, at commit: one line in `docs/UI_DECISIONS.md` and `docs/README.md` pointing to
`frontend/src/ds/STYLE.md`, and passes "Style: `frontend/src/ds/STYLE.md` (designer's own)" in every later in-game
designer brief.

## Done when

- `frontend/src/ds/STYLE.md` exists and every token it names exists in `ds/` or `styles/`.
- Existing screens still render (no token removed); the 12 px guard and the ds tests stay green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/ds
npx vitest --run src/ds src/styles
```

## Out of scope

- Restyling individual windows (their own tickets apply the spec).
- Backend, rules, data; `docs/` files (the orchestrator adds the pointers).

## Progress

- Reviewed all 9 cited playtest frames and 20 overlays as contact sheets. The contested corners and scaled text in `INGAME_REVIEW.md:65-80` call for measured lanes and screen-space type. `FullscreenWindow.module.css:9-20` already accounts for the banner and dock; `tokens.css:101-108` already supplies selection gold. Next: specify the lanes and add only missing primitives.
- Wrote `ds/STYLE.md:1` and added selection/focus and spacing/frame primitives in `ds/tokens.css:109,165-179`. Existing roles in `styles/typography.css:31-68` suffice. Next: validate references, additive-only diff and run the three frontend checks.
- QA complete. All 54 CSS references resolve (excluded the Markdown table separator from the reference scan). Ready for review.

## Result

- `frontend/src/ds/STYLE.md` defines the table, windows, controls and responsive HUD. `frontend/src/ds/tokens.css` adds eight declarations; no existing values changed.
- Reviewed the supplied 1366×768 and 1920×1080 shots for rail/dock collisions, status balance, scene clearance and clipping. These are baseline observations, not fixes to individual screens.
- App TypeScript and `eslint src/ds` clean; `vitest --run src/ds src/styles` passed 56 tests in 12 files including the font floor. Token diff check clean.
- No preview or runtime behaviour change; no new render test. Full suite, build and backend checks skipped (additive unused tokens only). Orchestrator to add the two documentation pointers.

Orchestrator: reviewer (Muse Ember) APPROVE - all 54 named tokens resolve, 8 tokens added, none changed; NIT: `MenuModal` is a CSS module, not a component. QA green (vitest src/ds src/styles 56). Pointers added in `docs/UI_DECISIONS.md` and `docs/README.md`. Every later in-game designer brief cites `frontend/src/ds/STYLE.md`.
