---
id: T-0669
title: Design-system alignment pass - text, icons and controls sit on one line and boxes are inset evenly everywhere
status: done
owner: designer
scope: frontend
created: 2026-12-16
---

## Goal

Every box, button, chip, notice, tab, header and stepper in the game looks consistent and professionally made:
texts next to each other sit on the same line, icons are centred with their label, the content of a box has the
same inset on both sides, and the same kind of label has the same size and line height everywhere. Fixed once in
the design-system primitives, so every screen gets it.

## Context

- User report 2026-12-16: "teksty są niesymetrycznie w boxach, jakoś rozjechane, jedno niżej itd. i to widać
  wszędzie, jest paskudnie; ma być UI, które jest spójne i profesjonalnie wykonane".
- Systemic causes (explore 2026-12-16):
  - two type/line-height scales: `frontend/src/styles/typography.css:33-47,64-68` (`--text-*`, `--lh-*`) vs
    `frontend/src/ds/tokens.css:146-155` (`--ds-fz-*`, `--ds-lh-*`); `frontend/src/ds/typography.tsx:21-23`,
    `frontend/src/ds/styleProps.ts:103-126` map "sm" differently;
  - mixed title fonts with different metrics: `--ti-font-title` (`frontend/src/styles/tiChrome.css:43`) vs
    `--ds-font-display`; `--ds-label-font` switches per theme (`frontend/src/styles/themeContract.css:69,85,129`);
  - primitives in `frontend/src/ds/ds.module.css`: `.alert` `:37-42` (top-aligned parts, 14/12 px padding),
    `.button` `:56-69`, `.buttonCompact` `:81,83`, `.tab` `:242`, `.switchRoot`/`.switchTrack` `:261-273`
    (1 px nudge), `.toggleChip` `:277-283`, `.segment` `:288` (no flex, no line-height), `.input`/`.selectTrigger`
    `:302-326`, `.numberStep` `:341`, `.navLink` `:359-365`, `.modalHeader`/`.modalTitle` `:179-196`;
    `frontend/src/ds/forms.tsx:396-414` `CountStepper`; `frontend/src/shared/ui/primitives/Chip.module.css:9-11`.
- T-0668 findings (run after it): `npm run e2e:windows` / `npm run e2e:shell` sidecars list row misalignment and
  side-inset offenders - use them as the to-do list and as the after-check.
- Rules: `frontend/src/ds/STYLE.md` (typography `:23-30`, controls `:34-42`, layout `:16-22`) - update it if the
  pass changes a rule; `docs/UI_DECISIONS.md` (f); 12 px floor (`frontend/src/styles/minFontSize.test.ts`);
  ARIA-role tests; no hand-tuned 1 px nudges.
- Do not touch component CSS owned by open designer tickets except through the primitives: T-0636 (bottom HUD),
  T-0571, T-0586, T-0618, T-0663, T-0666, T-0667.

## Steps

1. Baseline: `npm run e2e:windows` and `npm run e2e:shell` (with T-0668 checks); note offender counts.
2. One type scale and line-height ladder used by the primitives (keep both token names working as aliases if
   removing one breaks call sites).
3. Primitives fixed in `ds.module.css`, `forms.tsx`, `typography.tsx`, `styleProps.ts`, `Chip.module.css`.
4. `STYLE.md` updated where a rule changed; DS tests updated.
5. After runs; `## Result` lists offender counts before/after and what was checked for (f) at 1366 and 1920.

## Done when

- Row misalignment and side-inset findings from T-0668 drop to zero for DS primitives (remaining offenders are
  listed with the owning component).
- No text under 12 px; DS and styles tests green; Opus shot check on a sample of windows at 1366 and 1920.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/ds src/shared/ui/primitives src/styles
npx vitest --run src/ds src/shared/ui src/styles
npm run e2e:windows
npm run e2e:shell
```

## Out of scope

- Component-specific layouts owned by other open designer tickets, new components, colour/theme changes.

## Result

Not executed. Superseded (director 2026-12-17, user: one large designer ticket per surface): the type-scale merge
moved to T-0670 (builder, Step 4); the primitive alignment pass is part of T-0672. No code changed.
