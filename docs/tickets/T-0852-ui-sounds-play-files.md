---
id: T-0852
title: Interface sounds play sample files (variants, synth fallback) with a DEV audition override
status: done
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

## Result

Changed files:

- `frontend/src/shared/audio/audioManifest.ts` — `ui_candidates` on the type + `EMPTY`;
  `uiUrl(file)` -> `/static/extra/sfx/ui/<file>`, `uiCandidateUrl("pack/file")` ->
  `/static/extra/sfx/ui_candidates/<pack>/<file>` (each segment encoded).
- `+frontend/src/shared/audio/uiSoundFiles.ts` — `groupUiFiles` (role + `-N` variants,
  unknown names ignored), `levelGain(role)` = `10^((level(role)-level("_candidate"))/20)`
  from `uiSoundLevels.json`, DEV audition store (`getUiAudition` / `setUiAudition` /
  `clearUiAudition`, `localStorage["audio.uiAudition"]`, all no-ops outside `import.meta.env.DEV`).
- `frontend/src/shared/audio/uiSounds.ts` — manifest loaded lazily once via exported
  `preloadUiSounds()` (also called from `installUiSounds`); `playUi` keeps gap +
  micro-variation `rate` and resolves audition (gain * `levelGain`) -> shipped file
  (random variant, `{gain, rate}`) -> synth recipe. A `playFile` that resolves `false`
  falls through to the next stage. Shortcut noted in code: files decode on first play
  via `audioEngine.loadBuffer`'s cache — `audioEngine.ts` has no `preloadAudio` export
  and is out of this ticket's scope.
- `frontend/src/shared/audio/audioSettings.ts` — `CHANNEL_TRIM.ui` 0.6 -> 0.35, comment fixed.
- `frontend/src/shared/audio/audio.test.ts` — old "no longer fetches UI sample files" test
  replaced by resolution-order cases (shipped `click.ogg` -> `playFile`, no synth; variants
  reachable via stubbed `Math.random`; no file for `turn` -> synth; DEV audition for `hover`
  -> candidate URL with gain `10^(-7/20)`; audition cleared -> shipped file again). Synth
  recipe tests unchanged. `audioManifest`/`audioEngine.playFile` mocked in this file.
- `+frontend/src/shared/audio/uiSoundFiles.test.ts` — grouping (incl. `LICENSES.md`/unknown
  ignored), `levelGain`, audition store round-trip + malformed data.
- `frontend/src/pages/DevSoundsPage.tsx` — ONE mechanical line only: `EMPTY_MANIFEST`
  literal gained `ui_candidates: {}` so `tsc` passes against the extended `AudioManifest`
  type. No T-0853 behaviour touched.

Stale `uiUrl` mocks (VoiceStrip/FactionPreview/FactionPreviewModal/FactionCodexPage tests):
checked — they compile/pass unchanged under the full QA run, so not edited.

QA (in `frontend/`, this session):

- `npx tsc --noEmit -p tsconfig.app.json` — exit 0 (after the DevSoundsPage literal fix).
- `npx eslint src/shared/audio` — exit 0.
- `npx vitest --run src/shared/audio src/pages src/domains/setup` — 48 files, 585 tests passed.
- Re-ran `npx vitest --run src/shared/audio` after the anti-vacuity restore — 39 passed.

Skipped: manual in-browser check (network tab `/static/extra/sfx/ui/...`) — `assets/extra/sfx/ui/`
is currently empty (synth fallback by design), so there is no shipped file to hear yet;
covered instead by the mocked-manifest unit tests above.

### Anti-vacuity

Temporarily disabled the new resolution in `playUi` (synth-only early return, edited only
`uiSounds.ts`), ran `npx vitest --run src/shared/audio/audio.test.ts -t "playUi"`:

- 4 failed, 1 passed (the `turn` synth-fallback case passes either way, as expected).
- Failing assertions: shipped-file test — `playFile` expected with
  `"/static/extra/sfx/ui/click.ogg"` (0 calls); variants test — same, 0 calls;
  DEV audition hover — `expected "spy" to be called 1 times, but got 0 times`
  (`audio.test.ts:459`); audition-cleared — last call `undefined` instead of the candidate URL.

Restored the change exactly; `npx vitest --run src/shared/audio` green again (39 passed).

Open questions: none. Note for T-0853: the audition API is `setUiAudition(role, ["pack/file.ogg"])`
from `uiSoundFiles.ts`; `preloadUiSounds()` is exported from `uiSounds.ts`.

### Attempt 2 (review rework)

- SHOULD 1: `audio.test.ts` now mocks `./audioManifest` via `importOriginal` + spread,
  overriding only `audioManifest()`; the real `uiUrl`/`uiCandidateUrl`/`musicUrl` etc. are
  used. Added assertion: real `uiCandidateUrl("a b/c#1.ogg")` =
  `"/static/extra/sfx/ui_candidates/a%20b/c%231.ogg"`.
- SHOULD 2: two new fall-through tests — shipped `click.ogg` with `playFile -> false`
  falls back to the synth recipe; auditioned `hover` with `playFile -> false` falls
  through to the next stage (synth, no shipped hover file in the mock manifest).
- SHOULD 3: `uiSoundFiles.ts` no longer duplicates the role list — `ROLE_SET` is derived
  from `UI_SOUNDS` (`uiSynthRecipes.ts`); new test asserts every `UI_SOUNDS` role groups.
- NIT: `shippedFiles` is a non-nullable `Map` initialised empty (comment fixed);
  `soundOfFile` duplication left as-is, no `battleSound.ts` change.

QA (attempt 2, this session): `npx tsc --noEmit -p tsconfig.app.json` exit 0;
`npx eslint src/shared/audio` exit 0;
`npx vitest --run src/shared/audio src/pages src/domains/setup` — 48 files, 589 tests passed
(585 + encoding assertion + 2 fall-throughs + UI_SOUNDS derivation).

Anti-vacuity (attempt 2): removed both `playFile -> false` fall-throughs in `uiSounds.ts`
(`.then(() => undefined)`), ran `npx vitest --run src/shared/audio/audio.test.ts -t "fails to play"`:
both new tests failed — `expected "playRecipe" to be called ... Number of calls: 0`
(lines 497 and 510). Restored exactly; full QA green above.
