---
id: T-0439
title: Single fixes - one primary button at invasion ESTABLISH, strategy-primary dialog has a name, breakthrough producer shows its card name
status: done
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

## Result

All three fixes are in; the ticket's QA is green. **The backend change needs a server restart** to
show up in a running game (`src/api/routers/production.py`).

### 1. One primary button at invasion ESTABLISH

- `tacticalSteps.ts`: `StepContext` gains `invasionEstablish`; `PrimaryAction` gains an optional
  `emphasis: "primary" | "secondary"`. At `step === "INVASION" && ctx.invasionEstablish` the footer
  action is `{ kind: "next", label: "Next step", emphasis: "secondary" }` - the invasion panel's
  own gold "Close invasion" stays the only primary button.
- `TacticalActionPanel.tsx`: fills `invasionEstablish` from `activeInvasion.phase === "ESTABLISH"`
  and renders the footer button with `buttonClass(emphasis === "secondary" ? "default" : "primary", ...)`.
- `tacticalSteps.test.ts`: new case - ESTABLISH gives a secondary "Next step", a plain INVASION step
  keeps the primary (no `emphasis`).

### 2. Strategy-primary dialog has an accessible name

- `StrategyPrimaryStepModal.tsx`: `AppModal` now gets `title={label}` ("<card name> - primary")
  with `styles.title` visually hidden (1px, clipped) - `Dialog.Title` owns `aria-labelledby`, so
  screen readers and the sweep's `accessible-name` check see a name while the card's own
  `PromptShell` header stays the only visible title.
- New `StrategyPrimaryStepModal.test.tsx`: `getByRole("dialog", { name: /primary/i })`.

### 3. Breakthrough producer shows its card name

- `src/api/routers/production.py`: the producer name now comes from `_component_name`, which asks
  the central `component_text.describe_component` about every `ComponentCategory`, the category
  matching the hook's source kind first. A breakthrough is resolved like any other component, so
  the raw alias "ghostbt" never reaches the UI. (`registry.catalog.get` alone cannot resolve
  technologies/breakthroughs - they live on the registry's typed dicts, not in the catalog
  tables - so the central text lookup, already used elsewhere in this router, is the one place
  that knows all kinds.)
- `tests/factions/test_flows_ghost.py`: `test_particle_synthesis_producer_named_in_the_production_view`
  unlocks the breakthrough, puts a wormhole token and a destroyer in the active system, runs
  `GET /tactical/production/view` and asserts the `sourceId == "ghostbt"` producer is named
  "Particle Synthesis".

Changed files: `frontend/src/domains/game-shell/components/TacticalActionWindow/tacticalSteps.ts`,
`.../tacticalSteps.test.ts`, `.../TacticalActionPanel.tsx`,
`frontend/src/domains/game-shell/components/StrategyPrimaryStepModal.tsx`,
`frontend/src/domains/game-shell/components/StrategyPrimaryStepModal.test.tsx` (new),
`src/api/routers/production.py`, `tests/factions/test_flows_ghost.py`.

### Anti-vacuity

- Backend: reverted the producer-name line to the old `registry.technologies.get(...)`; the new
  test failed with `assert 'ghostbt' == 'Particle Synthesis'` (`test_flows_ghost.py:373`). Restored
  the line and the test passes.
- Footer button: commented out the ESTABLISH branch in `primaryAction`; `tacticalSteps.test.ts`
  failed at `:79` (`expected { kind: 'next', …(2) } to match object { kind: 'next', emphasis: 'secondary' }`).
  Restored and green.
- Dialog name: removed `title={label}` from `AppModal`; `StrategyPrimaryStepModal.test.tsx` failed
  with `Unable to find an accessible element with the role "dialog" and name /primary/i` (the dialog
  had an empty name). Restored and green.

### QA

Backend (repo root):
- `uv run pytest -q tests/factions/test_ghost.py tests/factions/test_flows_ghost.py tests/test_production.py tests/test_exploration_api.py tests/factions/test_flows_muaat.py tests/factions/test_flow_coverage.py`
  -> 116 passed.
- `uv run ruff check src/api/routers/production.py` -> clean.
- `uv run mypy src/api/routers/production.py` -> no issues.

Frontend (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` -> no errors.
- `npx eslint src/domains/game-shell/components src/domains/invasion` -> clean.
- `npx vitest --run src/domains/game-shell/components/TacticalActionWindow src/domains/invasion src/domains/game-shell/components`
  -> 545 passed.

Skipped: the Playwright window sweep (`windows.audit.ts`) - no browser in this session; the
`accessible-name` check it runs is covered by the dialog-name test above.

Open question: none.

### Attempt 2

Reviewer's CHANGES_REQUESTED addressed (status stays `review`; **server restart still needed** - the
backend changed again).

1. **Core name lookup (SHOULD_FIX).** `_component_name` left the router. `src/core/component_text.py`
   now has `component_name(registry, kind, component_id)`: it maps the hook source kind through the
   central `rules_hooks._SOURCE_CATEGORY` (the map `hook_component_key` uses) and reads the name
   from `describe_component`. The router makes one call:
   `fallback = component_name(registry, kind, source_id) or source_id`.
   New `tests/test_component_text.py`, paramterized over the official and PAX content sets for the
   breakthrough (`ghostbt` -> "Particle Synthesis" in both), plus a technology and unknown kind/id.
2. **N9 icon (SHOULD_FIX).** `ProducerIcon` is exported and maps `kind === "breakthrough"` to
   `IconCards` - a breakthrough is a card, so its `asyncId` "system" never reaches
   `<Unit unitType="system">`. The `ProductionProducer.kind` doc in `useProduction.ts` lists it.
   New `ProducerIcon.test.tsx`: a breakthrough producer draws the card icon, a unit producer does not.
3. **NITs.**
   - `StrategyPrimaryStepModal.tsx` no longer passes `title`. `ds/overlays.tsx` `Modal` gained an
     additive `ariaLabel` prop forwarded to `Dialog.Popup`'s `aria-label` (`AppModal` already forwards
     `ModalProps`), so the dialog has an accessible name with no header strip and the minimize control
     stays where it was. The test is kept.
   - `tacticalSteps.ts`: `emphasis?: "secondary"` (narrowed).
   - `test_flows_ghost.py`: `_gain_breakthrough` calls `breakthrough.unlock_breakthrough` and writes
     the state back through `PUT /state`, instead of flipping `breakthrough_unlocked`.

Changed files this attempt: `src/core/component_text.py`, `src/api/routers/production.py`,
`tests/test_component_text.py` (new), `frontend/src/ds/overlays.tsx`,
`frontend/src/domains/game-shell/components/StrategyPrimaryStepModal.tsx`,
`frontend/src/domains/production/ProductionOverlay.tsx`,
`frontend/src/domains/production/ProducerIcon.test.tsx` (new),
`frontend/src/domains/production/useProduction.ts`,
`frontend/src/domains/game-shell/components/TacticalActionWindow/tacticalSteps.ts`,
`tests/factions/test_flows_ghost.py`.

#### Anti-vacuity (Attempt 2)

- `component_name`: replaced the map lookup with `category = None`; `tests/test_component_text.py`
  failed (`assert None == 'Particle Synthesis'` for both content sets, `assert None == 'Magmus Reactor'`).
  Restored -> 6 passed.
- `ProducerIcon`: commented out the breakthrough branch; `ProducerIcon.test.tsx` failed with
  `expected null not to be null` (`ProducerIcon.test.tsx:23`). Restored -> green.

#### QA (Attempt 2)

Backend (repo root):
- `uv run pytest -q tests/factions/test_flows_ghost.py tests/factions/test_ghost.py tests/test_production.py tests/test_actor_guard.py tests/test_component_text.py` -> 432 passed.
- `uv run ruff check src/core/component_text.py src/api/routers/production.py tests/test_component_text.py tests/factions/test_flows_ghost.py` -> clean.
- `uv run mypy ...` (same files) -> no issues.

Frontend (in `frontend/`):
- `npx tsc --noEmit -p tsconfig.app.json` -> no errors.
- `npx eslint src/domains/production src/domains/game-shell/components src/ds/overlays.tsx` -> clean.
- `npx vitest --run src/domains/production src/domains/game-shell/components` -> 578 passed.

