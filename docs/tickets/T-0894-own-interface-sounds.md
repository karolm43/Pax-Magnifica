---
id: T-0894
title: The game gets its own quiet interface sounds, one sound per action, the old sets and synth go
status: open
owner: builder
scope: mixed
created: 2026-12-23
---

## Goal

The interface sounds like a well-made app: a light dry tick on ordinary clicks, a soft drop when something changes (switch,
confirm, game event), and never two sounds for one action. The user judged these exact sounds by ear and approved them
("1, a bit quieter, and it is good"). Nothing of the rejected sets, the old synth "beeps" or their tools stays behind.

## Context

- Decisions: `docs/UI_DECISIONS.md` section (k). The approved files are ready in `docs/tickets/ref/ui-sounds/` (14 WAV files, about 210 KB,
  with their generator). They are our own work, rendered from code: no licence question. **Do not re-tune, convert or re-level them.**
- Why the old ones annoyed: pure tones of 500-600 Hz played as little melodies, a hover sound on every clickable element, and a
  window sound on top of the click that opened it.
- Engine: `frontend/src/shared/audio/uiSounds.ts` (roles 21, `playUi` 115, `CLICKABLE` 167, `soundForClick` 195, `soundForHover` 226, listeners 238),
  `audioEngine.ts` (`playFile` 116, `loadBuffer` 93), `audioSettings.ts` (`CHANNEL_TRIM` 78).
- Callers: `frontend/src/ds/overlays.tsx:292-293` (window open / close), `frontend/src/main.tsx:56` (error), `shared/audio/AudioDirector.tsx:116-118`
  with `voiceCues.ts:150-189`, `domains/relics/RelicRevealWatcher.tsx:73`, `domains/agenda/councilMotion.tsx:79-80`,
  `domains/offers/AbilityPrompts.tsx:221`, `BottomHandDock.tsx:522,763,857`.
- Main button = the gold plate, `primary` in `frontend/src/ds/buttonClass.ts` (also the default of `Button`). Gold buttons with their own
  class exist too, for example `GameScreen/StrategyPick.tsx:98` and the middle of `GameScreen/Wheel.tsx`.
- Trap: the kit's `Switch` (Base UI, `ds/forms.tsx:132`) may send a second click to a hidden input, and a click on its label is
  forwarded. A native checkbox already has its new `checked` value in a capture listener; `aria-checked` still has the old one.
- To delete: the DEV sets C1-C3 and candidates of T-0851..T-0853 and T-0870, rejected for interface **and battle** on 2026-12-23. The shipped
  battle samples, their synth fallback, faction voices and music stay exactly as they are.
- Line numbers are from 2026-12-23.

## Steps

1. Move the 14 files to `assets/extra/sfx/ui/` and the generator to `+scripts/render_ui_sounds.py`; remove `docs/tickets/ref/ui-sounds/`.
2. `frontend/src/shared/audio/uiSounds.ts`: the roles are exactly the 14 file names. `playUi` plays `/static/extra/sfx/ui/<role>.wav`; a file that fails is
   silent. Files are decoded when the listeners are installed, so the first click is not late. Every play varies its rate by at most 2 %.
   Old `relic` calls play `tech`, old `transition` calls play `activate`; the per-call gains (0.65, 0.7, 0.75, 0.6) go, the levels are in the files.
3. Same file, what a click plays, first match wins: `data-sound`; cancel-like label -> `close`; switch or checkbox -> `toggleOn` / `toggleOff` by the state
   **after** the click, once per click; tab, radio, option, select -> `select`; main button -> `confirm`; everything else -> `click`.
   Hover plays only on enabled main buttons. The main-button test is one helper next to `buttonClass`; gold buttons with their own class get
   `data-sound="confirm"` and count as main buttons for hover.
4. One action, one sound: `ds/overlays.tsx` plays nothing. `AudioDirector.tsx` plays at most one interface sound per batch of new entries, the most
   important one: `turn`, `tech`, `activate`, `confirm`, `draw`. Buttons whose success comes back as such a sound are silent on click
   (`data-sound="none"`, hover kept): Activate in `ActivationConfirm.tsx`, the research confirm in `TechnologyOverlay.tsx`, Confirm choice in `StrategyPick.tsx`.
   A refused action still plays `error`. If more buttons double up, list them in `## Result` with what you did.
5. `frontend/src/shared/audio/audioSettings.ts`: `CHANNEL_TRIM.ui` = 1. With the default sliders this is the approved loudness, about 4 dB under the audition page.
6. Delete `uiSynth.ts`, `uiSynthRecipes.ts`, `uiSoundFiles.ts`, `uiSoundLevels.json`, `soundSets.ts`, `devStorage.ts` and their tests (all in
   `frontend/src/shared/audio/`), `scripts/ui_sounds.py`, `tests/test_ui_sounds_script.py`, the set code in `frontend/src/domains/battle/battleSound.ts`, engine
   exports nobody uses any more, and the keys `ui` and `ui_candidates` of the manifest (`src/api/routers/audio.py`, `audioManifest.ts`). The local folder
   `assets/extra/sfx/ui_candidates/` is already deleted (user decision 2026-12-23); its `.gitignore` line stays as a safety net.
7. `frontend/src/pages/DevSoundsPage.tsx`: "Interface" is a plain list of the 14 sounds with when they play and a Play button; sets, candidates and
   recipe sliders go. Battle, voices and music sections stay.
8. Tests: `frontend/src/shared/audio/audio.test.ts` (rules of step 3, one sound for one click on the kit's `Switch` and on its label, hover on main buttons
   only, batch priority), `frontend/src/pages/DevSoundsPage.test.tsx`, `frontend/src/domains/battle/battleSound.test.ts`, `tests/test_audio.py`, `tests/test_battle_sounds.py`; a test that every role has its
   file in `assets/extra/sfx/ui/`.

## Done when

- A click, a tab, a switch on, a switch off, a confirm and a cancel each give exactly one sound, the one from step 3.
- Moving the mouse over cards, tabs and quiet buttons is silent; over a gold button there is one very short tick.
- Opening or closing a window adds nothing to the click; activating a system, researching and picking a strategy card give one sound each.
- `git grep` finds no trace of the synth, the sets or the candidates outside `docs/` and `.gitignore`.
- The user approves the loudness in the running game; if needed only `CHANNEL_TRIM.ui` changes. No backend restart is needed to hear it.

## QA

```bash
uv run pytest -q tests/test_audio.py tests/test_battle_sounds.py
uv run ruff check src/api/routers/audio.py tests/test_audio.py
uv run mypy src/api/routers/audio.py tests/test_audio.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/audio src/pages src/domains/battle src/ds
npx vitest --run src/shared/audio src/pages src/domains/battle src/ds src/domains/agenda src/domains/relics src/domains/technology src/domains/game-shell
npm run build
```

## Out of scope

- Shipped battle and map sounds, voices, music, new events with a sound, a separate switch for hover sounds.
- The look of any button; `data-sound` attributes only.
