---
id: T-0539
title: Main menu showcase - frame every faction portrait, centre the quote and the caption under the character
status: open
owner: designer
scope: frontend
created: 2026-12-14
---

## Goal

Every faction in the main-menu showcase looks deliberately framed: the character is a similar size and position from
faction to faction (enlarged or shrunk and shifted where needed - Deepwrought looks the worst today), and the quote and
the caption under the character are centred, not left-aligned.

## Context

- User decision 2026-12-14: portraits adjusted per faction (designer sets the values), quote and caption centred.
- Framing table + CSS variables from T-0538: `frontend/src/pages/home/portraitFraming.ts`, applied in
  `frontend/src/pages/home/Transmission.tsx` / `Transmission.module.css` (`--portrait-scale`, `--portrait-x`,
  `--portrait-y`).
- Left alignment today: `Transmission.module.css:163-178` (`.overlay` `align-items:flex-start; text-align:left`),
  `:203-213` (`.quoteBox`), `.author` `:226`; quote markup `Transmission.tsx:312-319`; portrait box `:64-79`
  (`object-position: left bottom`).
- Screenshots: `frontend/e2e/audit/shell.audit.ts` has a menu shot; to see every faction, temporarily drive the
  channel (e.g. a test-only query param or a loop in the audit) and shoot each at 1366x768 and 1920x1080.

## Steps

1. Shoot every faction channel at both sizes; list the bad ones (Deepwrought first).
2. `frontend/src/pages/home/portraitFraming.ts` - scale / x / y per faction until the figures sit consistently
   (head height and horizontal position roughly equal, nothing cropped at the top).
3. `frontend/src/pages/home/Transmission.module.css` - quote block and caption centred (text and box), under / over
   the character as fits the composition; no overlap with the menu buttons.
4. Keep `frontend/src/pages/home/portraitFraming.test.ts` ranges valid; re-shoot and keep the final shots in
   `fuzz_reports/shell/shots/`.

## Done when

- Shots of all factions at both sizes: consistent figure size / position, centred quote and caption, nothing clipped,
  text >= 12 px; `npm run e2e:shell` 0 findings.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages e2e/audit
npx vitest --run src/pages src/styles
npm run e2e:shell
```

## Out of scope

- Removing controls / stats (T-0538); faction preview window (T-0540); lobby (T-0537, T-0541).
