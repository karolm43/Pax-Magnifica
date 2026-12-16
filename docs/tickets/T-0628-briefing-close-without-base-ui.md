---
id: T-0628
title: Briefing window closes through the ds Modal, no direct @base-ui import
status: open
owner: builder
scope: frontend
created: 2026-12-16
---

## Goal

The faction briefing window uses only the design system: the Close button works exactly as today, but through the ds
`Modal` API instead of reaching into `@base-ui` directly.

## Context

- `frontend/src/domains/briefing/FactionBriefing.tsx:2` `import { Dialog } from "@base-ui/react/dialog";`, used only
  at `:76-78` `<Dialog.Close render={<Button variant="primary" size="md" />}>Close</Dialog.Close>` in the `Modal`
  `footer`; `Modal`, `Button` already come from `@/ds` (`:3`, `<Modal>` at `:60`).
- ds `Modal`: `frontend/src/ds/overlays.tsx:243` (props incl. `footer` `:99`, rendered `:374`), exported
  `frontend/src/ds/index.ts:49`. Use its close callback / open-state prop (read the props) for a plain ds `Button`
  `onClick`. Focus return to the opener (T-0617) must keep working.
- Tests: `frontend/src/domains/briefing/FactionBriefing.test.tsx` (close + focus return cases exist).

## Steps

1. `frontend/src/domains/briefing/FactionBriefing.tsx` - remove the `@base-ui` import; the footer Close is a ds
   `Button` that closes through the `Modal`'s own close path.
2. `frontend/src/domains/briefing/FactionBriefing.test.tsx` - existing close/focus tests stay green; add one asserting
   the Close button closes the window via role query.

## Done when

- `grep "@base-ui" frontend/src/domains` finds nothing in `briefing/`; tests green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/domains/briefing
npx vitest --run src/domains/briefing
```

## Out of scope

- Look of the window (T-0618), `frontend/src/ds/**`.
