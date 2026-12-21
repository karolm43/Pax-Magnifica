---
id: T-0845
title: Interface sounds synthesized in WebAudio, quiet hover on every clickable, cancel-label rule
status: done
owner: builder
scope: frontend
created: 2026-12-21
---

## Goal

Every interface sound is a short, soft, synthesized sound instead of the disliked Kenney samples. Moving the
mouse onto any button, tab, chip or hand card gives a very quiet hover tick (once per entry); clicking gives a
quiet click, a slightly brighter confirm on primary buttons, and a falling "close" on Cancel / Close / Back
buttons. The overall level feels like tionline.app: always there, never loud.

## Context

- Spec: `docs/plans/ui-sound-and-dock.md` (decisions S1-S3, the tionline.app reference levels).
- Today: `frontend/src/shared/audio/uiSounds.ts` - `UiSound` union (:12-27), `playUi` plays files from the
  manifest (:37-55), `soundForClick` (:61-84, selector `CLICKABLE` :57-58), `installUiSounds` installs one
  capture `click` listener (:89-107). Installed by `shared/audio/AudioDirector.tsx:65` and
  `shared/audio/MenuMusic.tsx:11`.
- Engine: `frontend/src/shared/audio/audioEngine.ts` - one `AudioContext`, per-channel gain (:13-50),
  `playFile(url, channel, opts)` (:104-124), `sharedAudioContext()` (:64). There is no way yet to play a buffer or
  a node graph into the `"ui"` channel - add one small export (e.g. `channelInput("ui")` or
  `playBuffer(buffer, channel, opts)`), keep `playFile` unchanged.
- Settings: `shared/audio/audioSettings.ts` - `ui` default 0.5 (:27), `CHANNEL_TRIM.ui = 0.35` (:81). Keep the
  Interface slider as the only control; re-balance `CHANNEL_TRIM.ui` only if the synth level needs it.
- Callers of `playUi(...)` that must keep working with the same names: `main.tsx:55` (error),
  `ds/overlays.tsx:299-300` (open/close), `BottomHandDock.tsx:580,870,963` (drop),
  `domains/relics/RelicRevealWatcher.tsx:73` (relic), `domains/offers/AbilityPrompts.tsx:221` (notify),
  `domains/agenda/councilMotion.tsx:79-80` (transition/confirm), `AudioDirector.tsx:118` (cue `kind: "ui"`,
  names typed by `voiceCues.ts:15`).
- Existing tests: `frontend/src/shared/audio/audio.test.ts` (covers `soundForClick`, `data-sound` at :250-251).
- Reference levels (tionline.app, relative): hover about 7 dB under click, cancel about 1 dB over click, confirm
  about 3 dB over click; event sounds (turn, notify, relic, tech, activate, transition) 3-8 dB over click.
- Character: short (hover/click/tick/select at most ~80 ms, confirm/close at most ~200 ms, events at most
  ~700 ms), soft attack (no click transient), sine/triangle bodies, gentle low-pass, no harsh highs. Confirm =
  two quick rising notes; close = falling; error = low dull double; turn/notify = soft chime.

## Steps

1. `+frontend/src/shared/audio/uiSynthRecipes.ts` - typed recipe data: one `UiSynthRecipe` per sound name
   (layers of oscillator type / frequency / pitch glide / attack / decay / gain, optional filtered noise layer,
   low-pass cutoff), a runtime array `UI_SOUNDS` with `{ name, label, recipe }` where `label` says when it plays
   (e.g. "Pointer enters a button"), and a compile-time check that every `UiSound` has exactly one entry.
2. `+frontend/src/shared/audio/uiSynth.ts` - `renderRecipe(ctx, recipe)` builds the node graph (or renders an
   `AudioBuffer` once per recipe and caches it - builder's choice) and `playRecipe(recipe, gain?)` plays it
   into the `"ui"` channel. Export `playRecipe` so `/dev/sounds` (T-0846) can play an edited recipe live.
3. `frontend/src/shared/audio/audioEngine.ts` - the one small export from Context so the synth reaches the
   `"ui"` channel gain (respects volume, unlock and mute exactly like `playFile`).
4. `frontend/src/shared/audio/uiSounds.ts` - add `"hover"` to `UiSound`; `playUi` plays the recipe (keep the
   per-name minimum gap, give hover its own larger gap ~100 ms, keep micro pitch variation for
   click/select/tick/hover); stop loading the UI file list from the manifest; `soundForClick` returns `"close"`
   for elements whose accessible label (`aria-label` or text) starts with cancel / close / back / no / dismiss /
   not now / x-mark glyphs; add `soundForHover(target)` (same `CLICKABLE` selector, same `data-sound="none"`
   opt-out, disabled excluded); `installUiSounds` adds a capture `pointerover` listener: mouse pointers only,
   plays `"hover"` only when the closest clickable differs from the last one.
5. `frontend/src/shared/audio/audioSettings.ts` - only if the trim needs re-balancing after step 4 (note the value
   chosen in `## Result`).
6. `frontend/src/shared/audio/audio.test.ts` - cases: every `UiSound` has a recipe in `UI_SOUNDS`; Cancel / Close
   / Back label -> `"close"`; hover fires once per element entry, not again while moving inside, not for
   `pointerType: "touch"`, not for disabled or `data-sound="none"`; `playUi` no longer fetches UI files;
   `renderRecipe` against a fake `AudioContext` creates the expected oscillator count and ends within the recipe
   length.
7. `docs/PROGRESS.md` - short block note.

## Done when

- In a game, hovering any button / tab / hand card gives one quiet tick; clicking gives a quiet click; Cancel /
  Close buttons give the falling close; no request to `/static/extra/sfx/ui/` is made any more.
- The Interface slider and Mute all still silence all of it.
- Tests from step 6 pass; anti-vacuity: the hover de-duplication test fails with the "last element" check
  removed.
- `tsc` clean; no `playUi` caller changed its name.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/audio
npx vitest --run src/shared/audio src/domains/game-shell/components/BottomHandDock
```

## Out of scope

- Battle / map SFX (`domains/battle/battleSound.ts`), voices, music, `GameIntro.tsx`.
- Deleting `assets/extra/sfx/ui/` or the manifest's `ui` list on the backend.
- The `/dev/sounds` page (T-0846).
- A separate hover on/off setting; map hex / planet hover sounds.

## Result

### Done 2026-12-21

- Changed files:
  - `+frontend/src/shared/audio/uiSynthRecipes.ts` - `UiOscLayer`, `UiNoiseLayer`, `UiSynthRecipe`, `UiSoundEntry`; `SOUNDS` typed `Record<UiSound, UiSoundDef>` (missing/extra sound fails `tsc`), runtime `UI_SOUNDS` with `{ name, label, recipe }`, `uiRecipe(name)`.
  - `+frontend/src/shared/audio/uiSynth.ts` - `renderRecipe(ctx, recipe, destination?, opts)` builds the WebAudio node graph (oscillators with attack/decay envelopes, optional low-pass, deterministic noise buffer), `playRecipe(recipe, gain?, rate?)` plays into the `"ui"` channel via `channelInput("ui")`.
  - `frontend/src/shared/audio/audioEngine.ts` - added `channelInput(channel)` export (one small gate: null when WebAudio locked or channel muted/zero); `playFile` unchanged.
  - `frontend/src/shared/audio/uiSounds.ts` - added `"hover"` to `UiSound`; `playUi` plays recipes (no manifest/file loading, per-name gap 60 ms, hover gap 100 ms, micro pitch variation kept for click/select/tick/draw/drop/hover); `soundForClick` returns `"close"` for accessible labels starting with cancel / close / back / no / dismiss / not now / × ✕ ✖ ✗ (word-aware; data-sound override still wins); `soundForHover(target)` added; `installUiSounds` adds a capture `pointerover` listener (mouse only, plays hover only when the closest clickable differs from the last one).
  - `frontend/src/shared/audio/audioSettings.ts` - `CHANNEL_TRIM.ui` re-balanced from 0.35 to **0.6** (synth click peaks at 0.5, matching the old Kenney loudness at the new recipe scale).
  - `frontend/src/shared/audio/audio.test.ts` - recipe catalog completeness + label/level checks, close-label cases (Cancel/Close/Back/No/Dismiss/Not now/glyphs; Backup/Confirm/letter x stay click), hover de-duplication and mouse-only/disabled/data-sound=none tests, `playUi` plays recipe without `fetch`, `renderRecipe` fake-AudioContext oscillator count and end-time bounds for every recipe.
- QA (in `frontend/`):
  - `npx tsc --noEmit -p tsconfig.app.json` - No errors found.
  - `npx eslint src/shared/audio` - No issues found.
  - `npx vitest --run src/shared/audio` - PASS (28) FAIL (0).
- Anti-vacuity:
  - Test: `hover sounds > installUiSounds plays hover once per clickable entry, not again while moving inside`.
  - With `if (el === lastHovered) return;` commented out of `uiSounds.ts`, run failed at `audio.test.ts:414`: `expected "playRecipe" to be called 1 times, but got 2 times` (moving inside the same button after advancing the clock re-fired hover).
  - Restored the check: `npx vitest --run src/shared/audio` -> PASS (28) FAIL (0).
- Skipped:
  - `docs/PROGRESS.md` note (Step 7) - orchestrator handles it per instructions.
  - `npx vitest --run .../BottomHandDock` - not run (parallel builder owns that folder; not in this harness's QA scope).
- Open questions: none.

### Attempt 2 — 2026-12-21

- Fixed `CLOSE_LABEL` false positive: word alternatives (`cancel|close|back|no|dismiss|not now`) keep `(?=$|\b|\s)`; x-mark glyphs (`×|✕|✖|✗`) now require `(?=$|\s)` so `<button><span aria-hidden="true">×3</span>Destroyer</button>` stays `"click"`.
- Added tests: "Notes"/"North" → click; `×3Destroyer` tile → click; `pointerType: "pen"` → no hover; `off()` cleanup removes the pointerover listener.
- Synth graph cleanup: `renderRecipe` tracks the last-ending source and sets `onended = () => master.disconnect()`; empty recipes disconnect the master immediately.
- Deleted dead exports `preloadAudio` (`audioEngine.ts`, zero production callers) and `uiUrl` (`audioManifest.ts`, only left in other folders' test mocks per instructions; `tsc` stays clean). `grep frontend/src` confirmed no production callers.
- Dropped `RecipeHandle.oscillators` (use `sources`) and the test-only `RenderOptions.startAt` (fake context sets `currentTime` instead).
- `pointerover` handler early-returns when `lastHovered?.contains(target)`; noise buffer cached per `BaseAudioContext` via `WeakMap` (1 s buffer, longer than any noise layer); fixed the stale "click = 0.5" comment in `uiSynthRecipes.ts`.
- QA (in `frontend/`):
  - `npx tsc --noEmit -p tsconfig.app.json` — No errors found.
  - `npx eslint src/shared/audio` — No issues found.
  - `npx vitest --run src/shared/audio` — PASS (30) FAIL (0).
- Anti-vacuity:
  - Reverted `CLOSE_LABEL` to the old combined lookahead → `soundForClick ... x-glyph labels give close` failed at `audio.test.ts:311: expected 'close' to be 'click'` (the `×3Destroyer` button). Restored → green.
  - Removed the `onended`/disconnect block in `renderRecipe` → `renderRecipe disconnects the master gain...` failed at `audio.test.ts:579: expected null to be type of 'function'`. Restored → green.
- Skipped: `docs/PROGRESS.md`; BottomHandDock QA (parallel builder owns it). Not committed.
