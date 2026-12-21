---
id: T-0850
title: Main menu PAX description test follows the user's new text, PAX stays off by default
status: done
owner: builder
scope: frontend
created: 2026-12-21
---

## Goal

The user rewrote the PAX 1.1 switch description in the main menu (commit 478b9ccd). The T-0743 test still pins
the old sentence and fails. Make the test follow the new text and keep proving that PAX is off by default.

## Context

- `frontend/src/pages/MainMenu.tsx:186` - new `description` (user text, keep its meaning). It has a typo:
  "...mechanics to the game. as well as a rebalance of the base game." - fix only the punctuation
  ("...mechanics to the game, as well as a rebalance of the base game.").
- `frontend/src/pages/MainMenu.test.tsx:172-181` - "describes the PAX switch truthfully: off by default (T-0743)"
  looks for the old sentence.
- Default: `frontend/src/state/appStore.ts:80` `paxDefault: false` and `:136` (stored value only `true` turns it on).
  User decision 2026-12-21: PAX stays off by default.

## Steps

1. `MainMenu.tsx` - punctuation fix in the description only.
2. `MainMenu.test.tsx` - the T-0743 case: with fresh settings (no stored value) the PAX switch in the
   "Expansions (DLC)" region is unchecked (query by role), and the region shows the new description text.
   Keep the `On by default` absence check.

## Done when

- `MainMenu.test.tsx` green; anti-vacuity: the test fails when the effective fresh-load default becomes
  `true` (`appStore.ts:136`, which overrides `:80`), then restored.
- No behaviour change besides the punctuation.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages
npx vitest --run src/pages -t "MainMenu"
```

## Out of scope

- Any other menu layout or wording.

## Result

- Changed: `frontend/src/pages/MainMenu.tsx` (punctuation only: "game. as well" → "game, as well"),
  `frontend/src/pages/MainMenu.test.tsx` (T-0743 case now asserts the PAX switch is unchecked by role
  in the "Expansions (DLC)" region, shows the new description text, and keeps the `On by default`
  absence check), ticket file. No behaviour change besides the punctuation.
- QA (frontend/): `npx tsc --noEmit -p tsconfig.app.json` exit 0; `npx eslint
  src/pages/MainMenu.tsx src/pages/MainMenu.test.tsx` exit 0; `npx vitest --run
  src/pages/MainMenu.test.tsx` — 19 passed. Skipped: none of the requested checks (ticket's broader
  `src/pages` eslint/vitest selection not run; parent-specified targeted commands used instead).

### Anti-vacuity

- Literal ticket flip first: `appStore.ts:80` set to `paxDefault: true` alone → targeted test still
  passed (1 passed), because `loadSettingsFromStorage` (`appStore.ts:136`,
  `paxDefault: stored?.paxDefault === true`) overrides the DEFAULT_SETTINGS value on a fresh load.
- Effective-default flip (line 80 `true` plus line 136 `stored?.paxDefault !== false`, so a fresh
  no-stored-value load yields checked) → test failed as required:
  `expect(element).not.toBeChecked()` at `MainMenu.test.tsx:176`, element received `aria-checked="true"`.
- Both appStore edits restored by edit tool (`git diff frontend/src/state/appStore.ts` empty);
  full-file vitest green again after restore (19 passed).
- Open question for the orchestrator: ticket's "fails with appStore.ts:80 set to true" is not
  literally satisfiable while line 136 overrides the default; the failure above flips the effective
  fresh-load default at line 136 (with line 80 also set true).
