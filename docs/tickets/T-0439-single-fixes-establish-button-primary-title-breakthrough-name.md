---
id: T-0439
title: Single fixes - one primary button at invasion ESTABLISH, strategy-primary dialog has a name, breakthrough producer shows its card name
status: open
owner: builder
scope: mixed
created: 2026-12-12
---

## Goal

Three small fixes from the screenshot review:
1. After landing (invasion ESTABLISH) there is one gold primary button ("Close invasion"); the tactical footer
   button is secondary or hidden while the invasion panel owns the step.
2. The strategy-card primary window has an accessible name (screen readers, the sweep's `accessible-name` check).
3. The production window lists "Particle Synthesis" (with a fallback icon), never the raw alias "ghostbt".

## Context

- Findings (`docs/audit/2026-12-09/WINDOWS_REVIEW.md`): item 10 (03.2, 29.2), item 12 accessible name (28.2,
  29.3), N9 (17.2).
- 1: `frontend/src/domains/invasion/InvasionStepPanel.tsx:178-196` (ESTABLISH branch, primary "Close invasion");
  footer button from `frontend/src/domains/game-shell/components/TacticalActionWindow/tacticalSteps.ts:157-167`
  (`next` / `finish`, primary styling where it is rendered).
- 2: `frontend/src/domains/game-shell/components/StrategyPrimaryStepModal.tsx:100-109` - `AppModal` without
  `title` (own PromptShell header, comment `:108`). `ds/overlays.tsx:342-344` renders `title` as
  `Dialog.Title`; use `aria-label` / a visually hidden title so the visible header is not duplicated.
- 3: `src/api/routers/production.py:74-87` - producer `name` falls back to `registry.technologies.get(source_id)`
  and then to the raw id; breakthroughs are not technologies. Data: `assets/data/breakthroughs/te_breakthroughs.json:148-149`
  (`ghostbt` = "Particle Synthesis"). Use the central catalog lookup (`registry.catalog` / `ComponentCatalog`,
  see AGENTS.md "Static data") so any component kind resolves its name; frontend renders it at
  `frontend/src/domains/production/ProductionOverlay.tsx:538`. Hook: `src/core/hooks/factions/ghost.py:93`.
- T-0435 edits `AppModal.tsx` (not `StrategyPrimaryStepModal.tsx`); T-0426 edits production files - run after it.

## Steps

1. `tacticalSteps.ts` (+ where its button is rendered) - while `view.phase === "ESTABLISH"` the footer action is not
   primary (secondary style) or hidden; unit test in the existing `tacticalSteps` test.
2. `StrategyPrimaryStepModal.tsx` - accessible name "Strategy card - primary ability" (or the card name); test
   `getByRole("dialog", { name: /primary/i })`.
3. `src/api/routers/production.py` - name from the catalog for every `source.kind`; test in
   `tests/factions/test_flows_ghost.py` (or `tests/factions/test_ghost.py` if no flow file exists) via
   `GET /tactical/production/view` (pattern: `tests/factions/test_flows_muaat.py:271`) with a Particle Synthesis
   producer -> producer name "Particle Synthesis".

## Done when

- The three behaviours above; tests green.

## QA

```bash
uv run pytest -q tests/test_production.py tests/test_exploration_api.py tests/factions/test_flows_muaat.py tests/factions/test_ghost.py
uv run ruff check src/api/routers/production.py
uv run mypy src/api/routers/production.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/game-shell/components src/domains/invasion
npx vitest --run src/domains/game-shell/components/TacticalActionWindow src/domains/invasion src/domains/game-shell/components
```

(Add the ghost flow file to the pytest line if the new test lands there.)

## Out of scope

- The minor "Your move - <faction>" status in control-all mode (not counted in the review).
- Production rules; any other dialog's naming.
