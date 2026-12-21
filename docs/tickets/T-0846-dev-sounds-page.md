---
id: T-0846
title: /dev/sounds page - every sound in the game, play, live UI recipe tuning, copy recipe
status: open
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
