---
id: T-0314
title: New games default to 10 s reaction windows
status: done
owner: builder
scope: frontend
created: 2026-12-10
---

## Goal

A new game started from the UI uses 10 s reaction windows instead of 20 s. Quick windows and the bluff auto-pass
(a random private moment, 8 s range) stay on, and the "Pass" button stays. User decision 2026-12-10.

## Context

- UI default: `frontend/src/state/appStore.ts:90` `reactionWindowSeconds: 20`; migration of old stored values
  `:135-136` (4 or 5 -> 20); Settings clamp fallback `frontend/src/domains/settings/components/SettingsModal.tsx:248`
  `clampInt(value, 2, 60, 20)`; the value is sent on new game by `frontend/src/api/useNewGame.ts:192` (with
  `quick_reaction_windows: true` at `:194`).
- Backend `GameState.reaction_window_seconds = 20` (`src/core/game_state.py:1875`) stays: old saves and tests keep
  their value, as R54.13 already does for Quick windows (`docs/rules/R54.md:77`). The running game's length is changed
  by the host in `CurrentGameReactionWindow.tsx`.
- Rules text: `docs/rules/R54.md` after T-0310 (default 10 s).

## Steps

1. `frontend/src/state/appStore.ts` - default 10; the stored-settings migration maps 4, 5 and 20 (old defaults) to 10.
2. `frontend/src/domains/settings/components/SettingsModal.tsx:248` - fallback 10.
3. Tests: the store default and the migration (`+frontend/src/state/appStore.test.ts`, next to the store)
   plus the Settings fallback in `SettingsModal.test.tsx`.

## Done when

- A fresh browser starts a new game with `reaction_window_seconds = 10`; a stored 20 becomes 10; a stored 30 stays 30.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/state src/domains/settings
npx vitest --run src/state src/domains/settings
```

## Out of scope

- Backend defaults, the bluff range, Quick windows default; trailer files.

## Result

Changed files:

- `frontend/src/state/appStore.ts` — `DEFAULT_SETTINGS.reactionWindowSeconds` 20 → 10; the stored-settings
  migration now maps 4, 5 and 20 (old defaults) to 10 (comment cites R54.11, user decision 2026-12-10).
- `frontend/src/domains/settings/components/SettingsModal.tsx:248` — `clampInt(value, 2, 60, 10)`.
- `+frontend/src/state/appStore.test.ts` — fresh store default, migration of 4/5/20, stored 30 kept.
- `frontend/src/domains/settings/components/SettingsModal.test.tsx` — an emptied field stores 10 s, not the old 20.
  The number input has no accessible name (Base UI `NumberField.Input` is `type="text"`, no label id), so the test
  locates the `SettingRow` by its label text and queries `within(row).getByRole("textbox")`.
- This ticket file (status, Steps 3, Result).

QA (in `frontend/`):

```text
$ npx tsc --noEmit -p tsconfig.app.json
TypeScript: No errors found

$ npx eslint src/state src/domains/settings
ESLint: No issues found

$ npx vitest --run src/state src/domains/settings
✓ src/state/appStore.test.ts (3 tests)
  ✓ reaction window default > starts a fresh browser at 10 s
  ✓ reaction window default > migrates the old stored defaults (4, 5 and 20 s) to 10 s
  ✓ reaction window default > keeps a length the host picked themselves
✓ src/state/liveMoveReplay.test.ts (13 tests)
✓ src/domains/settings/components/SettingsModal.test.tsx (3 tests)
  ✓ SettingsModal > falls back to a 10 s reaction window when the field is emptied
Test Files  3 passed (3)
Tests       19 passed (19)

$ uv run pytest -q tests/test_tickets.py
6 passed in 0.41s
```

Skipped: none. `npm run build` was not needed (no imports/assets/Vite change).

### Anti-vacuity

Each production hunk was reverted by editing the file back, the test run captured, then the change restored.

1. Default reverted to `reactionWindowSeconds: 20` (migration left in place):
   `src/state/appStore.test.ts` > `starts a fresh browser at 10 s`
   `AssertionError: expected 20 to be 10 // Object.is equality` — 1 failed | 2 passed.
2. Migration reverted to the old `4 || 5 ? 20` rule (default left at 10):
   `src/state/appStore.test.ts` > `migrates the old stored defaults (4, 5 and 20 s) to 10 s`
   `AssertionError: stored 4: expected 20 to be 10 // Object.is equality` — 1 failed | 2 passed.
3. `SettingsModal.tsx` fallback reverted to `clampInt(value, 2, 60, 20)`:
   `SettingsModal.test.tsx` > `falls back to a 10 s reaction window when the field is emptied`
   `AssertionError: expected 20 to be 10 // Object.is equality` — 1 failed | 2 passed.
4. All three restored: the green run above (19 passed).

Open questions / notes:

- `docs/rules/R54.md:55` still reads "default 20 s"; T-0310 (scribe, rules) is still open and owns that text.
  This ticket's `## Context` cites R54 after T-0310, so no rules file was touched here.
- Backend `GameState.reaction_window_seconds` stayed 20, as the ticket requires; only the UI new-game value moved.

### Attempt 2 — one-shot migration marker, store reset, row locator

Review findings addressed:

1. **The 4/5/20 -> 10 migration no longer runs on every load.** `Settings` gained an internal
   `reactionWindowMigrated10: boolean` (default `false`) that the settings blob persists. `loadSettingsFromStorage`
   now migrates only when the raw stored object does not carry `reactionWindowMigrated10 === true`; in that pass it
   writes the marker into the in-memory settings, so the next `updateSettings` stores it. A 20 s the host types
   afterwards is kept on reload. A fresh browser gets the marker too, so the first saved settings already carry it.
   No `localStorageSettings.ts` change was needed: `mergeStoredSettings` and `saveJsonSettings` persist any declared
   field generically, and the marker lives in the same `ti4_settings` blob.
2. **`SettingsModal.test.tsx` restores the shared store.** A file-level `initialSettings` snapshot is put back in
   `afterEach` inside `act(...)` (after the rendered tree updates; no act warning), together with
   `localStorage.clear()`, so the tests are order-independent. `npx vitest --run src/domains/settings
   --sequence.shuffle` passes (seed 1796928047444, 3 tests).
3. **Row locator left as `getByText(...).closest("div")` + `within(row).getByRole("textbox")`, with a comment.**
   The labelled-textbox ARIA query is not possible without editing the shared `ds/forms.tsx`: `NumberInput` drops
   the `aria-label` it is given (`FieldFrame` only reads `label`/`description`), and its `NumberField.Input` is not
   a `Field.Control`, so the `SettingRow`'s `<label>` is not associated with it either. Attempting
   `getByRole("textbox", { name: "Window length (seconds)" })` fails with
   `Unable to find an accessible element with the role "textbox" and name "Window length (seconds)"`.
   Fixing that means passing `aria-label`/`id` through `NumberInput`, which is outside this ticket.

Changed files in this attempt: `frontend/src/state/appStore.ts`, `+frontend/src/state/appStore.test.ts`,
`frontend/src/domains/settings/components/SettingsModal.test.tsx` (this ticket file).

QA (in `frontend/`):

```text
$ npx tsc --noEmit -p tsconfig.app.json
TypeScript: No errors found

$ npx eslint src/state src/domains/settings
ESLint: No issues found

$ npx vitest --run src/state src/domains/settings
✓ src/state/appStore.test.ts (4 tests)
  ✓ reaction window default > starts a fresh browser at 10 s
  ✓ reaction window default > migrates the old stored defaults (4, 5 and 20 s) to 10 s
  ✓ reaction window default > keeps a length the host picked themselves
  ✓ reaction window default > migrates once, so a 20 s saved afterwards survives a reload
✓ src/state/liveMoveReplay.test.ts (13 tests)
✓ src/domains/settings/components/SettingsModal.test.tsx (3 tests)
Test Files  3 passed (3)
Tests       20 passed (20)

$ uv run pytest -q tests/test_tickets.py
6 passed in 0.46s
```

#### Anti-vacuity (attempt 2)

The one-shot hunk was reverted to the attempt-1 unconditional migration, run, then restored:

- `src/state/appStore.test.ts` > `migrates once, so a 20 s saved afterwards survives a reload`
  `AssertionError: expected 10 to be 20 // Object.is equality` — 1 failed | 3 passed.
- Restored: the green run above (20 passed).

The store reset and the locator comment are test hygiene, not game behaviour, so they have no production hunk to
revert.
