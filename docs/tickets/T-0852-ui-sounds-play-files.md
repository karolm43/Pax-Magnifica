---
id: T-0852
title: Interface sounds play sample files (variants, synth fallback) with a DEV audition override
status: open
owner: builder
scope: frontend
created: 2026-12-21
---

## Goal

Every interface sound (hover, click, confirm, close, turn, error ...) plays a real sample file when the game ships
one for that role, picking at random between variants, and falls back to today's synthesized recipe when it does
not. In the dev build a developer can temporarily assign candidate files to roles and hear them at once in a
running game, at the loudness the role will have. The interface channel is quieter by default.

## Context

- Spec: `docs/plans/ui-sound-samples.md` (U1, U4, U5, U6).
- Needs T-0851 for `frontend/src/shared/audio/uiSoundLevels.json` (role -> LUFS, `_candidate: -27`) and the
  manifest key `ui_candidates`; the playback code must also work with an empty manifest (no files -> synth).
- Entry point: `frontend/src/shared/audio/uiSounds.ts:40-48` (`playUi`: gap, micro-variation rate, then
  `playRecipe`). Keep the gap logic and micro-variation (apply `rate` to files too).
- Sample playback: `frontend/src/shared/audio/audioEngine.ts:103-129` - `playFile(url, "ui", { gain, rate })`
  returns `false` when locked or muted; `loadBuffer` caches decoded buffers (`:86-101`).
- Manifest: `frontend/src/shared/audio/audioManifest.ts:6-15` - add `ui_candidates: Record<string, string[]>`
  to the type and `EMPTY`; add `uiUrl(file)` -> `/static/extra/sfx/ui/<file>` and
  `uiCandidateUrl(path)` -> `/static/extra/sfx/ui_candidates/<pack>/<file>` (encode each segment).
- How the pre-T-0845 code did it (for reference only): `git show e23de5eb^:frontend/src/shared/audio/uiSounds.ts`
  (`loadFiles`, `preloadAudio`). Variant naming like battle samples: `battleSound.ts:190-208`
  (`soundOfFile` strips `-N`).
- Trim: `frontend/src/shared/audio/audioSettings.ts:78-85` - `CHANNEL_TRIM.ui` 0.6 -> 0.35, fix the comment.
- Existing tests to change: `frontend/src/shared/audio/audio.test.ts:359-366` asserts "no longer fetches UI
  sample files" - replace with the new resolution order. Synth recipe tests (`:315`, `:477`) stay.
- Stale `uiUrl` mocks exist in e.g. `frontend/src/domains/setup/preview/VoiceStrip.test.tsx:53`; they must keep
  compiling.

## Steps

1. `frontend/src/shared/audio/audioManifest.ts` - `ui_candidates` field, `uiUrl`, `uiCandidateUrl`.
2. `+frontend/src/shared/audio/uiSoundFiles.ts` - pure helpers: `groupUiFiles(files)` -> `Map<UiSound, string[]>`
   (`click.ogg`, `click-1.ogg`, `click-2.ogg` -> `click`; unknown roles ignored); `levelGain(role)` = linear gain
   of `level(role) - level("_candidate")` dB from `uiSoundLevels.json`; DEV audition store
   `getUiAudition() / setUiAudition(role, paths[]) / clearUiAudition()` in `localStorage["audio.uiAudition"]`
   (`{role: ["pack/file.ogg"]}`), all no-ops / empty outside `import.meta.env.DEV`.
3. `frontend/src/shared/audio/uiSounds.ts` - load the manifest once (lazy, on first `playUi` / install) and
   preload shipped UI files; `playUi` order: audition paths (DEV) -> `playFile(uiCandidateUrl, "ui",
   {gain: gain * levelGain(role), rate})`; else shipped files -> `playFile(uiUrl, "ui", {gain, rate})`, random
   variant; else `playRecipe` as today. Update the module doc comment.
4. `frontend/src/shared/audio/audioSettings.ts` - `CHANNEL_TRIM.ui = 0.35`.
5. `frontend/src/shared/audio/audio.test.ts` - cases: shipped `click.ogg` -> `playFile` with its URL and no
   `playRecipe`; two variants -> both URLs reachable with a stubbed `Math.random`; no file for `turn` -> synth;
   DEV audition for `hover` -> candidate URL with gain `10^(-7/20)`; audition cleared -> shipped file again;
   `groupUiFiles` ignores `LICENSES.md`-like and unknown names.

## Done when

- With files in `assets/extra/sfx/ui/` the game plays them (network tab shows `/static/extra/sfx/ui/...`); without
  files it plays the synth recipes as now.
- In the dev build, `setUiAudition("click", ["kenney-ui-audio/click1.ogg"])` makes every button click play that
  file; production builds ignore the audition store.
- Tests from step 5 pass; the old "no longer fetches" test is gone.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/audio
npx vitest --run src/shared/audio src/pages src/domains/setup
```

## Out of scope

- `/dev/sounds` UI for candidates - T-0853 (it only calls the audition API from step 2).
- `soundForClick` / hover selection rules and `playUi` call sites.
- Synth recipe values (`uiSynthRecipes.ts`), battle sounds, voices, music.
- Backend, scripts, asset files.
