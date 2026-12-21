---
id: T-0853
title: /dev/sounds Candidates section - audition CC0 files, assign them to roles, copy mapping
status: open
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
