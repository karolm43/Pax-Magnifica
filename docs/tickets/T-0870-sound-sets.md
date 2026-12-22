---
id: T-0870
title: Three ready sound sets for interface and battle, switched live from /dev/sounds
status: open
owner: builder
scope: mixed
created: 2026-12-22
---

## Goal

On `/dev/sounds` the user picks "Current", "C1", "C2" or "C3" and plays a real turn and a real battle with that whole set.
They assign nothing by hand; they only say which set, and which single sounds, they like.

## Context

- User decisions 2026-12-22: direction **C, mixed**: real objects (cards, coins, metal tokens, latches) for everyday
  events and a restrained space accent for important moments (your turn, technology, activation). Battle sounds are to be
  rethought too. Voices and music are not mentioned: leave them.
- Rejected before: the synth UI set (too sharp, sounds like a synthesizer) and Kenney UI Audio. Battle samples come mostly
  from Kenney and OpenGameArt (`assets/extra/sfx/battle/SOURCES.md`), so most need a better candidate.
- The three sets are takes on C: **C1** closest to the table (dry, close objects), **C2** balanced, **C3** closest to the
  ship (latches, servos, low tones). Battle in each: weight and distance instead of arcade lasers, layered from low impact,
  body and debris; no two shots in a row sound the same.
- Restraint: hover silent or nearly so, plain clicks very quiet, a clear sound only when something happens.
- **Sources, free first.** Sonniss GDC 2026 bundle, https://gdc.sonniss.com, five zips, 7.47 GB, 347 files, with a track list
  on the page. Checked by name on 2026-12-22: about fifteen interface sounds, plus useful objects ("Casino Cards", "Board
  Game" kit, "Foley Coin Flip", "HD Lock And Mechanism", "Tower Deploy ... Servo"). Older bundles:
  https://sonniss.com/gameaudiogdc (over 200 GB: read track lists, fetch only the parts needed). CC0 files stay allowed.
- **Licence** (https://sonniss.com/gdc-bundle-license/): free use in a game, no attribution, but the sounds may not be passed
  on as sound effects, also modified. **This repository is public: no Sonniss file, raw or processed, may be committed.**
  `assets/extra/` is tracked; only `assets/extra/sfx/ui_candidates/` is ignored (`.gitignore:76-77`).
- Pipeline: `scripts/ui_sounds.py` (fetch, prepare, import; refuses packs that are not CC0, `_licence_is_cc0` 358). ffmpeg
  is installed. Levels: `frontend/src/shared/audio/uiSoundLevels.json`.
- Playback: `frontend/src/shared/audio/uiSounds.ts` (roles, `playUi` 75), `uiSoundFiles.ts` (DEV audition override 44-96),
  `frontend/src/domains/battle/battleSound.ts` (`SoundName`, `playBattleSound` 481, sample then synth fallback).
  Battle sounds have no audition override today. Manifest route: `src/api/routers/battle.py:311` and the audio manifest.
- Page: `frontend/src/pages/DevSoundsPage.tsx` (`CandidatesSection` 368, `BattleSection` 565).
- The synth stays as a tool: a set may use a tuned recipe for a role or a layer, if it no longer sounds like a synthesizer.
- Agents cannot hear. Choose by library, name, length, loudness, attack and spectral brightness (ffmpeg analysis), say so in
  `## Result`, and leave the verdict to the user.

## Steps

1. `scripts/ui_sounds.py` - Sonniss as a source with its own licence record, marked "local only"; download into the ignored
   candidates folder, resumable. The CC0 check stays for everything that may be committed.
2. Build the sets C1, C2 and C3 under the ignored candidates folder: one mapping file per set covering every `UiSound` role
   and every battle `SoundName`, 3 or more variants for frequent sounds. Trim, fade, layer and level them.
3. `frontend/src/shared/audio/uiSoundFiles.ts` and `frontend/src/domains/battle/battleSound.ts` - a DEV-only active set that
   overrides both UI and battle sounds in the running game and falls back to the current sound per missing role.
4. `frontend/src/pages/DevSoundsPage.tsx` - set switch at the top; per role "Current / C1 / C2 / C3" play buttons side by
   side for interface and battle; a "keep this one" mark per role; "Copy my choice" gives the mapping for T-0854.
5. Tests: `tests/test_ui_sounds_script.py` (a local-only source can never be imported into a tracked folder),
   `frontend/src/shared/audio/audio.test.ts`, `frontend/src/pages/DevSoundsPage.test.tsx` and the battle sound tests.
6. `## Result`: table role -> source file per set, roles without a good candidate, and total download size.

## Done when

- The user switches sets on `/dev/sounds` and hears the change in the running game without a reload, in interface and battle.
- Every role has a sound in every set or is listed as a gap; gaps are not filled with a poor sound silently.
- Loudness is even within a role across the sets, so the louder one does not win by volume.
- `git status` shows no audio file from Sonniss, and a test guards it.
- A production build ignores the audition set.

## QA

```bash
uv run pytest -q tests/test_ui_sounds_script.py tests/test_battle_sounds.py tests/test_audio.py
uv run ruff check scripts/ui_sounds.py tests/test_ui_sounds_script.py
uv run mypy scripts/ui_sounds.py tests/test_ui_sounds_script.py
cd frontend
npx tsc --noEmit -p tsconfig.app.json
npx eslint src/shared/audio src/domains/battle src/pages
npx vitest --run src/shared/audio src/domains/battle src/pages
```

## Out of scope

- Faction voices, music, new events that trigger sounds, buying a library (the user decides after hearing these sets),
  moving the chosen files into the game (T-0854).
