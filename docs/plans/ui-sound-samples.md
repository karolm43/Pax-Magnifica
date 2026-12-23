# UI sounds from CC0 sample files (replaces the synthesized set)

**Superseded 2026-12-23** by `docs/UI_DECISIONS.md` (k) and T-0894: our own rendered sounds, no packs.

User request 2026-12-21, decided with the director the same day. Follows `docs/plans/ui-sound-and-dock.md`
(T-0845 / T-0846), which this plan partly reverses (decision S1).

## Problem

The synthesized interface sounds of T-0845 are disliked: too loud / too sharp, and the timbre sounds like a
synthesizer. tionline.app (the reference the user likes) plays pre-rendered sample files of its own; their licence
does not allow reuse, so we copy the model (quiet hover, levelled categories), not the files.

## Solution (decisions)

| # | Decision |
|---|---|
| U1 | UI sounds play **sample files** again. Resolution per role (`UiSound`): DEV audition override -> shipped file(s) in `assets/extra/sfx/ui/` (`<role>.ogg`, variants `<role>-<n>.ogg`, random pick) -> synth recipe as fallback. The synth code stays (fallback + `/dev/sounds` tuning). |
| U2 | Candidates come from four free **CC0** sources: Kenney "UI Audio" (50), SFXMint "Soft UI" + "Crisp UI" sets, foleykit `ui` pack (soft / glass / mechanical sets), the small sci-fi UI samples (OpenGameArt "Sci-Fi & Cyber UI SFX" 5-sound sample, audex.wav "Sci-Fi UI Sound Pack Vol. 1" on itch.io). Each pack's CC0 status is verified on its page and recorded in a `SOURCE.txt`; a pack that is not CC0 is skipped. itch.io downloads that cannot be scripted are dropped in by hand. |
| U3 | Candidates live in `assets/extra/sfx/ui_candidates/` (**git-ignored**). Only the chosen files enter git, in `assets/extra/sfx/ui/`, with an aggregated `LICENSES.md`. The old Kenney "Interface Sounds" files leave `assets/extra/sfx/ui/` (they are in git history). |
| U4 | Loudness is levelled with ffmpeg `loudnorm` like tionline: candidates are prepared at the click level (-27 LUFS); on import each role gets its own target from one table `frontend/src/shared/audio/uiSoundLevels.json` (read by the frontend for audition preview gain and by the import script): hover -34, click -27, select -27, tick -30, close -26, confirm -24, open -24, drop -24, draw -23, error -22, transition -22, activate -21, notify -21, tech -20, relic -20, turn -20. Hover stays, barely audible. |
| U5 | The UI channel trim (`CHANNEL_TRIM.ui` in `audioSettings.ts`) returns to `0.35` (the pre-T-0845 value used with sample files); the user fine-tunes with the Interface slider. |
| U6 | Selection happens on `/dev/sounds`: a new "Candidates" section lists every candidate file by pack with Play (at the preview level of the role it is assigned to), a role picker per file (several files per role = variants), live audition in the running game through a DEV-only `localStorage` override, and "Copy mapping" (JSON `{role: ["pack/file.ogg", ...]}`). The user pastes the mapping to the orchestrator, which runs the import script and commits the files. |

## Implementation & testing

- `scripts/ui_sounds.py` (T-0851): `fetch` (download listed CC0 sources to `ui_candidates/raw/<pack>/`, write
  `SOURCE.txt`), `prepare` (every raw file -> mono 48 kHz `.ogg`, `loudnorm` to -27 LUFS, into
  `ui_candidates/<pack>/`), `import <mapping.json>` (copy chosen files to `ui/<role>[-n].ogg`, re-normalise to the
  role target, write `ui/LICENSES.md`). Pure parts (mapping -> target names, level table lookup, ffmpeg argv) are
  unit-tested; network and ffmpeg are not run in tests.
- Backend: `GET /audio/manifest` gains `ui_candidates: {pack: [files]}` (`tests/test_audio.py`).
- Frontend (T-0852): `playUi` resolves U1; preview / override gain from `uiSoundLevels.json`; tests in
  `audio.test.ts` replace "no longer fetches UI sample files".
- Dev page (T-0853): Candidates section, tests in `DevSoundsPage.test.tsx`.
- Import (T-0854): orchestrator, blocked until the user's mapping.

## Out of scope

- Battle / map SFX, faction voices, music.
- Which events trigger which role (`soundForClick`, `playUi` call sites stay as they are).
- Any tionline.app file or a recreation of its sounds.
