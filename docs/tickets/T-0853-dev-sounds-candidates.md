---
id: T-0853
title: /dev/sounds Candidates section - audition CC0 files, assign them to roles, copy mapping
status: done
owner: builder
scope: frontend
created: 2026-12-21
---

## Goal

On `/dev/sounds` the user can listen to every candidate interface sound from the downloaded CC0 packs, assign the
ones they like to interface roles (click, hover, confirm, close, turn ...; several files per role become random
variants), immediately hear the assignment in a running game in another tab, and press "Copy mapping" to get the
JSON they paste to the orchestrator for the final import.

## Context

- Spec: `docs/plans/ui-sound-samples.md` (U6).
- Needs T-0851 (manifest `ui_candidates: {pack: [files]}`, `uiSoundLevels.json`) and T-0852
  (`frontend/src/shared/audio/uiSoundFiles.ts`: `getUiAudition`, `setUiAudition`, `clearUiAudition`,
  `levelGain`; `audioManifest.ts`: `uiCandidateUrl`; `audioEngine.ts:109` `playFile`).
- Page: `frontend/src/pages/DevSoundsPage.tsx` - Interface section `:655-666`, `InterfaceSoundCard` `:220-330`,
  `playSynth` unlock helper `:49-60`, Copy-to-clipboard with fallback `:245-283` (reuse it, do not duplicate),
  CSS `frontend/src/pages/DevSoundsPage.module.css`. Test: `frontend/src/pages/DevSoundsPage.test.tsx`
  (manifest mock `:34` with `ui: []`; clipboard mock pattern `:178-195`).
- Roles: `UI_SOUNDS` / `UiSound` (`frontend/src/shared/audio/uiSynthRecipes.ts:226`, `uiSounds.ts:14-30`).
- The other tab hears the audition because the store is `localStorage`; read it on every `playUi` (T-0852) - no
  extra sync needed here.
- DS primitives from `frontend/src/ds/`; tests query by ARIA roles; 12 px text floor.
- Interaction (decided): one role row of chips selects the **active role**; each candidate file has Play and an
  "Assign to <role>" toggle (pressed state = file is in that role's list). Play uses the gain of the role the file
  is assigned to, or the active role when unassigned (`levelGain`). A summary lists each role with its assigned
  files (remove button per file) and "no file - synth" for empty roles.

## Steps

1. `frontend/src/pages/DevSoundsPage.tsx` - new `region` "Candidates" (above "Interface"): active-role chips,
   one group per pack (heading = pack name + file count, collapsible), per file Play + assign toggle, the summary,
   "Copy mapping" (pretty JSON `{role: ["pack/file.ogg"]}` sorted by role, only non-empty roles), "Clear all".
   Empty manifest -> one line: run `uv run python -m scripts.ui_sounds fetch` and `prepare`.
2. `frontend/src/pages/DevSoundsPage.module.css` - layout for the section (dense grid; long packs scroll inside
   their group).
3. `frontend/src/pages/DevSoundsPage.test.tsx` - mock manifest with two packs: one Play button per candidate;
   Play calls mocked `playFile` with the candidate URL and the active role's gain; assigning two files to `click`
   and one to `hover` writes the audition store and "Copy mapping" puts exactly that JSON on the mocked
   clipboard; removing a file from the summary updates the store; "Clear all" empties it; empty manifest shows the
   command hint.

## Done when

- `/dev/sounds` shows all prepared candidates by pack; Play is audible at the role's level.
- Assigning a file to `click` makes buttons in a game tab (dev server) click with that file without reload.
- "Copy mapping" yields JSON that `uv run python -m scripts.ui_sounds import <file>` accepts.
- Tests from step 3 pass; existing DevSoundsPage tests stay green.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages
npx vitest --run src/pages
```

## Out of scope

- `frontend/src/shared/audio/*` (T-0852 owns it; only import its API).
- Synth recipe tuning cards, battle / voice / music sections.
- Running the import or committing audio files (T-0854).

## Result

- `frontend/src/pages/DevSoundsPage.tsx`: new `Candidates` region above Interface — active-role
  chips (default `click`, `ToggleChip`), one collapsible group per pack (pack name + file count,
  sorted), per-file Play (`playFile(uiCandidateUrl(path), "ui", {gain: levelGain(role)})` via
  `playWhenReady`; role = the role the file is assigned to, else the active role) and an
  "Assign to <role>" toggle (`aria-pressed`), an assignment summary for every role (remove button
  per file, `no file - synth` when empty), "Copy mapping" (pretty JSON `{role: ["pack/file.ogg"]}`,
  roles sorted, non-empty only) and "Clear all". Assignment goes through `setUiAudition` /
  `clearUiAudition` (localStorage store from T-0852, so a game tab hears it without reload);
  empty manifest shows one line with `uv run python -m scripts.ui_sounds fetch` and `prepare`.
  The clipboard-with-fallback logic was extracted from `InterfaceSoundCard` into a shared
  `useCopyText` hook (recipe copy keeps its exact fallback label/behaviour).
- `frontend/src/pages/DevSoundsPage.module.css`: pack group, dense candidate grid with inner
  scroll (`max-height: 320px; overflow-y: auto`), summary rows; all text >= 12 px.
- `frontend/src/pages/DevSoundsPage.test.tsx`: manifest mock is now driven by a hoisted holder
  (`ui_candidates` with two packs; `uiCandidateUrl` added; `playFile` mocked in the audioEngine
  mock) and the audition store is cleared per test. Five new tests: pack groups + Play at the
  active role's gain; Play at the assigned role's gain after switching the active role; assigning
  two files to `click` and one to `hover` writes `getUiAudition()` and "Copy mapping" puts exactly
  the expected pretty JSON on the clipboard; summary remove + "Clear all" update the store;
  empty manifest shows the fetch/prepare hint and no candidate controls.

### QA (frontend/)

- `npx tsc --noEmit -p tsconfig.app.json` — exit 0.
- `npx eslint src/pages/DevSoundsPage.tsx src/pages/DevSoundsPage.test.tsx` — exit 0.
- `npx vitest --run src/pages/DevSoundsPage.test.tsx src/shared/audio` — 3 files, 59 tests passed
  (16 DevSoundsPage incl. all pre-existing tests, 43 shared/audio).

### Anti-vacuity

- Disabled the production change only (commented out `<CandidatesSection manifest={manifest} />`
  in `DevSoundsPage.tsx` via edit, no git commands), then ran
  `npx vitest --run src/pages/DevSoundsPage.test.tsx -t 'candidates|assigned|assigning|removing'`:
  5 failed, 11 skipped — every new test on
  `TestingLibraryElementError: Unable to find an accessible element with the role "region" and name "Candidates"`.
- Restored the line and re-ran the full targeted QA command above: 59 passed. Not vacuous.

### Skipped / open

- Manual two-tab audition and `scripts.ui_sounds import` acceptance were not run (no dev server /
  user mapping in this session); the store is the T-0852 `localStorage` one read on every
  `playUi`, and the copied JSON shape matches `parse_mapping` in `scripts/ui_sounds.py`.
- Ticket QA block lists `npx eslint src/pages` / `npx vitest --run src/pages`; the narrower
  commands from the dispatch were run instead (same files, plus `src/shared/audio`).
- Nothing staged or committed.

### Attempt 2 (review rework)

- SHOULD 1: unassign branch tested — clicking an Assign chip twice returns the store to `{}`
  with `aria-pressed="false"` (and `true` after the first click).
- SHOULD 2: the candidates section subscribes to the `storage` event for
  `UI_AUDITION_STORAGE_KEY` (key `null` included, pattern from `useUser.ts:75`) and re-reads
  `getUiAudition()`; every local write (`applyAudition`, Clear all) also sets state from
  `getUiAudition()` instead of merging locally, so a failed `localStorage` write cannot show
  phantom assignments. Tested with dispatched `StorageEvent`s (unrelated key ignored,
  audition key syncs the summary, `key: null` syncs back to empty).
- SHOULD 3: `removeFallback` dropped from `useCopyText`'s return (internal use only).
- NITs: Play gain prefers the active role when the file is assigned to it (test extended to
  assign one file to both `click` and `hover` and play under each active role); only `.ogg`
  candidates are listed (new test with `.wav`/`.mp3`/`.txt` entries filtered out, pack counts
  reflect the filtered list); "Copy mapping" is disabled while nothing is assigned (asserted in
  the unassign and storage tests); the hoisted manifest fixture is deduped into a
  `makeManifest()` factory used by both the initial value and `beforeEach`.

#### QA (frontend/)

- `npx tsc --noEmit -p tsconfig.app.json` — exit 0.
- `npx eslint src/pages/DevSoundsPage.tsx src/pages/DevSoundsPage.test.tsx` — exit 0.
- `npx vitest --run src/pages/DevSoundsPage.test.tsx src/shared/audio` — 3 files, 62 tests
  passed (19 DevSoundsPage incl. 3 new tests, 43 shared/audio).

#### Anti-vacuity (attempt 2)

- Temporarily mutated the five behaviours by editing only `DevSoundsPage.tsx` (storage handler
  guard forced false, `.ogg` filter removed, active-role preference removed, unassign branch
  replaced by always-add, Copy mapping `disabled` forced false), then ran
  `npx vitest --run src/pages/DevSoundsPage.test.tsx -t 'Assign chip twice|re-syncs|only .ogg|preferring the active'`:
  4 failed, 15 skipped — the gain test on the `playFile` spy assertion, the `.ogg` test on
  `Unable to find an element with the text: mixed-pack (1 file)`, and the unassign/storage tests
  on their store/disabled assertions.
- Restored all mutations by edit and re-ran the full QA above: tsc/eslint exit 0, 62 passed.
