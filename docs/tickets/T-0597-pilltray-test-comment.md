---
id: T-0597
title: PillTray test comment matches the layout-effect pill-number claim (T-0521 leftover)
status: done
owner: builder
scope: frontend
created: 2026-12-14
---

## Goal

The comment above the "two pills created in the same commit get different keys" test describes how pill numbers are
really claimed, so the next reader does not "fix" working code.

## Context

- T-0521 review nit (handoff 2026-12-14): `frontend/src/shared/ui/PillTray.test.tsx:151-153` says the claim "must be
  atomic at creation - an effect-side claim would hand both of them `base`", but T-0521 claims the `#n` in a layout
  effect (StrictMode-safe, unique per commit) - see `frontend/src/shared/ui/DraggablePill.tsx`.

## Steps

1. `frontend/src/shared/ui/PillTray.test.tsx:151-153` - rewrite the comment to state what the test guards (two pills
   mounted in one commit get different `#n`, claimed in a layout effect) after reading `DraggablePill.tsx`. Comment only.

## Done when

- Comment matches the code; test unchanged and green.

## QA

```bash
cd frontend
npx eslint src/shared/ui/PillTray*
npx vitest --run PillTray
```

## Out of scope

- Any code change.

## Result

- Changed: `frontend/src/shared/ui/PillTray.test.tsx:151-154` (comment only, above the "two pills created in the
  same commit get different keys" test). Rewritten to state that both pills mount in one commit and claim their
  `#n` in a layout effect (`usePillKey`), where siblings' layout effects run in tree order - first takes `base`,
  second `base#2` - so dragging one stores only its own spot. Test body unchanged.
- QA (`cd frontend`):
  - `npx eslint src/shared/ui/PillTray*` -> `ESLint: No issues found`
  - `npx vitest --run PillTray` -> `PASS (14) FAIL (0)`
- Skipped: `npx tsc` (no TS code changed). Anti-vacuity: pure comment edit, no behaviour changed, not applicable.
