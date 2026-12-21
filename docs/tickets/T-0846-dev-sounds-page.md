---
id: T-0846
title: /dev/sounds page - every sound in the game, play, live UI recipe tuning, copy recipe
status: done
owner: builder
scope: frontend
created: 2026-12-21
---

## Goal

A developer page `/dev/sounds` lists every sound the game can make, grouped by kind (Interface, Battle and map,
Faction voices, Music), each with a Play button and a line saying when it plays. For each interface sound the
user can move sliders (volume, pitch, length, brightness and the recipe's other numbers), hear the change at
once, and press "Copy recipe" to get the TypeScript literal to paste into `uiSynthRecipes.ts`.

## Context

- Spec: `docs/plans/ui-sound-and-dock.md` (decision S4).
- Needs T-0845: `UI_SOUNDS` + `UiSynthRecipe` (`frontend/src/shared/audio/uiSynthRecipes.ts`) and
  `playRecipe` (`frontend/src/shared/audio/uiSynth.ts`).
- Dev route pattern: `frontend/src/main.tsx:63-108` (`devRoutes`, DEV only, lazy import), e.g. `/dev/fx`
  (:78-81), `/dev/slots` (:102-106). Index links: `frontend/src/pages/DevIndexPage.tsx:139-182`; pages use
  `<DevBackLink />` (`DevSlotsPage.tsx:381`). Test pattern: `DevIndexPage.test.tsx`, `DevFxPage.test.tsx:14-18`
  (mocks `playBattleSound`), `DevSlotsPage.test.tsx:7-13` (`MemoryRouter`).
- Battle / map SFX: `frontend/src/domains/battle/battleSound.ts` - `SoundName` union (:14-48) has no runtime
  array; add an exported `BATTLE_SOUNDS` array typed so the compiler fails if it misses a `SoundName`
  (e.g. `satisfies Record<SoundName, string>` label map). `playBattleSound(name, opts)` (:428-461);
  `preloadBattleSounds` (:169).
- Voices: `frontend/src/shared/audio/voices.ts` - `loadVoices` (:36), `buildVoiceBank` (:22),
  `sayVoice(faction, category, random, file)` (:98-109); list factions -> categories -> files from the manifest.
- Music: `frontend/src/shared/audio/music.ts` - `buildPlaylists` (:33), tracks from `audioManifest().music`;
  play one track on the `"music"` channel via `connectMediaElement` (`audioEngine.ts:127-139`) with a Stop
  button; stop it when leaving the page.
- UI: DS primitives from `frontend/src/ds/` (sliders, buttons, chips); tests by ARIA roles.

## Steps

1. `frontend/src/domains/battle/battleSound.ts` - export `BATTLE_SOUNDS` (name + label "when it plays") checked
   against `SoundName`.
2. `+frontend/src/pages/DevSoundsPage.tsx` - four sections (`region` each): Interface (from `UI_SOUNDS`: Play,
   label, sliders bound to a local copy of the recipe, Reset, Copy recipe -> clipboard as a TS object literal),
   Battle and map (from `BATTLE_SOUNDS`: Play; variants note when samples exist), Faction voices (faction picker
   chips -> category list -> Play random line), Music (moods -> tracks, Play / Stop). A master "Unlock audio"
   hint if the context is still suspended.
3. `frontend/src/main.tsx` - `/dev/sounds` route in `devRoutes`.
4. `frontend/src/pages/DevIndexPage.tsx` - link "Sounds".
5. `+frontend/src/pages/DevSoundsPage.test.tsx` - renders one Play button per `UI_SOUNDS` and `BATTLE_SOUNDS`
   entry; moving a slider changes the recipe passed to a mocked `playRecipe`; Copy writes a string containing the
   sound name and the changed number to a mocked clipboard; Reset restores the code recipe.
6. `frontend/src/pages/DevIndexPage.test.tsx` - the new link.

## Done when

- `/dev/sounds` (dev server) lists every UI, battle/map, voice and music sound and plays each one.
- Changing a UI slider is audible on the next Play without reload; "Copy recipe" yields a pasteable literal.
- Tests from step 5-6 pass; `BATTLE_SOUNDS` missing a name fails `tsc`.

## QA

```bash
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/pages src/domains/battle
npx vitest --run src/pages src/domains/battle
```

## Out of scope

- Writing tuned values back to source automatically (copy-paste only).
- Changing any sound recipe values (the user tunes by ear and pastes).
- Production routes; the page is DEV-only like the other `/dev/*` pages.

## Result

Changed files:

- `frontend/src/domains/battle/battleSound.ts` — exported `BATTLE_SOUNDS` with one
  `{ name, label }` per `SoundName`; labels are a `Record<SoundName, string>`
  `satisfies` map, so a missing or unknown name fails `tsc`.
- `frontend/src/pages/DevSoundsPage.tsx` — `/dev/sounds`: four regions
  (Interface, Battle and map, Faction voices, Music). Interface cards have Play,
  label, sliders for every numeric recipe field bound to a local copy, Reset and
  Copy recipe (TS literal pasted into `uiSynthRecipes.ts`, with textarea fallback
  when `navigator.clipboard` is unavailable). Battle/map cards have Play and a
  sample-variant note from `GET /bot/battle/sounds` via `groupSampleFiles`.
  Voices pick faction -> category -> Play random line or a single file. Music
  picks mood -> tracks, plays one track via `connectMediaElement(..., "music")`,
  has Stop and stops on unmount. "Unlock audio" hint shows when the shared
  context is still suspended.
- `frontend/src/pages/DevSoundsPage.module.css` — styles for the page (immediate
  neighbour, same pattern as the other dev pages).
- `frontend/src/main.tsx` — `/dev/sounds` lazy route inside `devRoutes`.
- `frontend/src/pages/DevIndexPage.tsx` — "Sounds" link under UI.
- `frontend/src/pages/DevSoundsPage.test.tsx` — renders one Play per
  `UI_SOUNDS` / `BATTLE_SOUNDS` entry, plays UI and battle sounds, slider edit
  reaches `playRecipe`, Copy writes name + changed number to clipboard, Reset
  restores the coded recipe, voices and music list from the manifest.
- `frontend/src/pages/DevIndexPage.test.tsx` — asserts the new `/dev/sounds` link.

QA (frontend/):

- `npx tsc --noEmit -p tsconfig.app.json` — pass (no errors).
- `npx eslint src/pages/DevSoundsPage.tsx src/pages/DevSoundsPage.test.tsx src/pages/DevIndexPage.tsx src/pages/DevIndexPage.test.tsx src/domains/battle/battleSound.ts src/main.tsx` — pass.
- `npx vitest --run src/pages src/domains/battle src/shared/audio` — 720 pass, 1 failure
  in out-of-scope `src/pages/MainMenu.test.tsx` ("MainMenu describes the PAX
  switch truthfully: off by default (T-0743)"), untouched by this ticket.
- `npx vitest --run src/pages/DevSoundsPage.test.tsx src/pages/DevIndexPage.test.tsx src/domains/battle src/shared/audio` — 493 pass, 0 fail.

Skipped checks: none (backend untouched).

### Anti-vacuity

- Slider edit + Copy + Reset disabled together in `DevSoundsPage.tsx`: 4 tests failed —
  `plays the clicked UI recipe and battle sound` (`playBattleSound` not called with `"laser"`, 0 calls),
  `passes the slider-edited recipe to playRecipe` (`expected 0.08 to be 0.33`),
  `Copy recipe writes a literal...` (`expected ... to contain 'freq: 1234'`),
  `Reset restores the code recipe after edits` (`toHaveValue(1234)` received `620`).
- Reset alone disabled: `Reset restores the code recipe after edits` failed
  (`toHaveValue(620)` received `1234`). Restored, green.
- Dev index link removed: `links the two catalogues and the UI gallery` failed
  (`Unable to find an accessible element with the role "link" and name /^Sounds/`).
  Restored, green.

Open questions: none. Shared `frontend/src/shared/audio/**` was read only and not changed.

### Attempt 2

Findings addressed:

- **MUST 1** — `InterfaceSoundCard` copy now reports `Copied` only on a real success.
  `writeText` rejection falls back to a selection copy whose `execCommand` boolean is
  checked; on failure the textarea stays visible, focused and selected, the button
  reads "Press Ctrl+C" and a status note tells the user to press Ctrl+C.
- **SHOULD 2** — faction picker uses `ToggleChip`; voice-file buttons and the
  "Unlock audio" button use DS `Button size="compact-sm"`; `.chip`/`.chipOn` CSS
  deleted; the Unlock button sits beside the `role="status"` paragraph, not inside it.
- **SHOULD 3** — "Transmissions" card appears when `manifest.transmissions.length > 0`
  with "Play random transmission" calling `sayTransmission()`.
- **SHOULD 4** — Music lists the menu theme (`findMenuTheme`) as a playable row that
  calls `playMenuTheme()`; Stop and unmount also call `stopMenuTheme()`.
- **NICE 5** — track `ended` listener clears the "playing" marker.
- **NICE 6** — exported memoised `loadSampleIndex()` from `battleSound.ts`; both
  `preloadBattleSounds` and `BattleSection` use it (single fetch and parse path).
- **NICE 7** — tests await the manifest and battle sample index inside `renderPage()`
  (no `act()` warnings); added an Unlock-audio hint test with a fake suspended
  `AudioContext` (hint shows, button calls `unlockAudio`, `statechange` hides it);
  added the copy-failure test with rejecting `writeText` and `execCommand() === false`.

QA (frontend/):

- `npx tsc --noEmit -p tsconfig.app.json` — pass.
- `npx eslint src/pages/DevSoundsPage.tsx src/pages/DevSoundsPage.test.tsx src/pages/DevIndexPage.tsx src/pages/DevIndexPage.test.tsx src/domains/battle/battleSound.ts src/main.tsx` — pass.
- `npx vitest --run src/pages/DevSoundsPage.test.tsx src/pages/DevIndexPage.test.tsx src/domains/battle src/shared/audio` — 495 pass, 0 fail.

Anti-vacuity (Attempt 2):

- Temporarily set the fallback-failure branch to `setCopyState("copied")` (the old
  bug): `does not report Copied when clipboard and the fallback copy both fail`
  failed with `Unable to find role="button" and name "Press Ctrl+C"` (button read
  "Copied"). Restored, green.
- `BATTLE_SOUNDS` tsc guard: removing `podLand` from `BATTLE_SOUND_LABELS` made
  `npx tsc --noEmit -p tsconfig.app.json` fail with
  `TS1360 ... Property 'podLand' is missing in type ... but required in type 'Record<SoundName, string>'`
  (plus `TS7053` on the indexing line). Restored, tsc green.

### Attempt 3

- Failed-copy fallback textarea lifetime: `InterfaceSoundCard` keeps a per-card
  `areaRef`; the previous textarea is removed at the start of `copy()`, on
  `Reset`, on any slider edit (which hides the failure note) and in an unmount
  cleanup effect. Retry no longer stacks textareas, and leaving the page clears it.
- Fallback textarea styling moved out of inline styles into `.copyFallback` in
  `DevSoundsPage.module.css`, using `z-index: var(--z-toast, 3100)` from
  `zIndexVariables.css` (no hardcoded stacking value).
- Tests: copy-failure test no longer removes the textarea manually; it asserts the
  textarea disappears after a slider edit, after Reset and after unmount. Music
  test mocks `playMenuTheme`/`stopMenuTheme` (spread original module) and asserts
  Play menu theme calls `playMenuTheme`, while Stop music and unmount call
  `stopMenuTheme`.

QA (frontend/):

- `npx tsc --noEmit -p tsconfig.app.json` — pass.
- `npx eslint src/pages/DevSoundsPage.tsx src/pages/DevSoundsPage.test.tsx src/pages/DevIndexPage.tsx src/pages/DevIndexPage.test.tsx src/domains/battle/battleSound.ts src/main.tsx` — pass.
- `npx vitest --run src/pages/DevSoundsPage.test.tsx src/pages/DevIndexPage.test.tsx src/domains/battle src/shared/audio` — 495 pass, 0 fail.

Anti-vacuity (Attempt 3):

- Disabling `removeFallback()` in `reset` and the unmount cleanup made
  `does not report Copied when clipboard and the fallback copy both fail` fail with
  `AssertionError: expected <textarea readonly ...> to be null`. Restored, green.
