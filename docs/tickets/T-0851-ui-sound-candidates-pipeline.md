---
id: T-0851
title: UI sound candidates pipeline - fetch CC0 packs, level them, manifest lists them, old Kenney UI files out
status: review
owner: builder
scope: mixed
created: 2026-12-21
---

## Goal

The developer can download the four chosen free CC0 interface-sound sources with one command, get every file
levelled to the same loudness as a short `.ogg`, and the game's audio manifest lists these candidates so the
`/dev/sounds` page (T-0853) can play them. A second command later copies the files the user picks into the game,
each at its own loudness. The old Kenney "Interface Sounds" files leave the shipped UI folder.

## Context

- Spec: `docs/plans/ui-sound-samples.md` (decisions U2, U3, U4, U6).
- Manifest: `src/api/routers/audio.py:28-34` (`audio_files`, extension set `:25`), `build_manifest` `:37-64`
  (`"ui"` entry `:63`). Tests: `tests/test_audio.py:25-47` (exact-dict asserts must gain the new key).
- Static serving: `src/api/app.py:671-674` mounts `assets/` under `/static`; a candidate file
  `ui_candidates/kenney-ui-audio/click1.ogg` is served at `/static/extra/sfx/ui_candidates/kenney-ui-audio/click1.ogg`.
  `GET /battle/sounds` (`src/api/routers/battle.py:309-322`) only scans files directly in `assets/extra/sfx/` and
  `battle/`, so a new sub-folder does not leak into battle sounds - keep it that way.
- Git: `.gitignore:56` ignores `assets/*`, `.gitignore:76` re-includes `assets/extra/`. Add an ignore line for
  `assets/extra/sfx/ui_candidates/` after it.
- Old files: `assets/extra/sfx/ui/` holds 15 Kenney `.ogg` + `LICENSE_Kenney_CC0.txt` (tracked). They are not
  played since T-0845; remove them with `git rm` (they would otherwise become active once T-0852 plays files).
- ffmpeg is installed on the user's machine (WinGet). Use `loudnorm` (single pass is enough for short sounds),
  mono, 48 kHz, `libvorbis` `.ogg`, trim leading silence (`silenceremove` start only).
- Sources (verify CC0 on each page before downloading; write the page URL + licence line into
  `ui_candidates/raw/<pack>/SOURCE.txt`; skip and report any pack that is not CC0):
  - `kenney-ui-audio` - https://kenney.nl/assets/ui-audio (zip link on the page).
  - `sfxmint-soft`, `sfxmint-crisp` - https://sfxmint.com/sets/ui-crisp and the matching "Soft UI" set
    (also on OpenGameArt: "SFXMint Soft UI Sound Effects Pack").
  - `foleykit-ui` - https://github.com/rudqlsdla/foleykit release WAV asset; keep only the `ui` pack files.
  - `scifi-oga` - https://opengameart.org/content/sci-fi-cyber-ui-sfx-%E2%80%94-free-5-sound-sample-cc0
  - `scifi-audex` - https://audexwav.itch.io/sci-fi-ui-sfx-vol1 (itch.io; if not scriptable, print the manual
    step: download and unzip into `ui_candidates/raw/scifi-audex/`).
  Pack folder names are ASCII lowercase with hyphens.
- Scripts style: `scripts/*.py` (e.g. `scripts/sync_card_texts.py`), run as `uv run python -m scripts.ui_sounds`.
  No new Python dependency (stdlib `urllib`, `zipfile`, `subprocess`).

## Steps

1. `+frontend/src/shared/audio/uiSoundLevels.json` - `{ "<UiSound>": <LUFS> }` for all 16 roles from spec U4,
   plus `"_candidate": -27`. Single source for both the script and the frontend.
2. `+scripts/ui_sounds.py` - subcommands:
   - `fetch [--pack NAME]` - download each source in a `SOURCES` list into `ui_candidates/raw/<pack>/`, unzip,
     write `SOURCE.txt`; skip packs already present.
   - `prepare` - every audio file under `raw/<pack>/` -> `ui_candidates/<pack>/<stem>.ogg` at the `_candidate`
     level; keeps `SOURCE.txt`.
   - `import <mapping.json>` - mapping `{role: ["pack/file.ogg", ...]}`; unknown role or missing file = error
     before any write; deletes existing `ui/<role>*.ogg` for mapped roles; one file -> `ui/<role>.ogg`, several ->
     `ui/<role>-1.ogg`, `-2` ...; normalises from the **raw** source to the role level; writes `ui/LICENSES.md`
     (role -> pack, original file name, source URL, licence).
   Pure helpers (`target_names(role, n)`, `level_for(role)`, `ffmpeg_args(src, dst, lufs)`,
   `parse_mapping(obj, known_roles)`) are separate functions.
3. `src/api/routers/audio.py` - `build_manifest` adds `"ui_candidates": {pack: [files]}` from
   `assets/extra/sfx/ui_candidates/<pack>/` (sub-folders only; `raw/` excluded; empty dict when missing).
4. `tests/test_audio.py` - update both exact-dict asserts; new case: two packs + `raw/` folder + a `SOURCE.txt`
   -> only the prepared audio files per pack.
5. `+tests/test_ui_sounds_script.py` - `target_names` (1 vs several files), `level_for` reads the JSON (hover -34,
   click -27, unknown -> error), `ffmpeg_args` contains `loudnorm=I=<lufs>` and `-ac 1`, `parse_mapping` rejects an
   unknown role and a path outside `ui_candidates`.
6. `.gitignore` - ignore `assets/extra/sfx/ui_candidates/`.
7. `git rm` the 15 Kenney `.ogg` and `LICENSE_Kenney_CC0.txt` in `assets/extra/sfx/ui/`.
8. Run `fetch` then `prepare` once locally; report in `## Result` how many files per pack landed and which packs
   needed manual steps or were skipped.

## Done when

- `uv run python -m scripts.ui_sounds fetch` + `prepare` leave levelled `.ogg` candidates in
  `assets/extra/sfx/ui_candidates/<pack>/`, each pack with `SOURCE.txt`; `git status` shows none of them.
- `GET /bot/audio/manifest` (dev server) has `ui_candidates` with those packs; `ui` is empty.
- Tests from steps 4-5 pass.

## QA

```bash
uv run pytest -q tests/test_audio.py tests/test_ui_sounds_script.py
uv run ruff check scripts/ui_sounds.py src/api/routers/audio.py tests/test_audio.py tests/test_ui_sounds_script.py
uv run mypy scripts/ui_sounds.py src/api/routers/audio.py tests/test_audio.py tests/test_ui_sounds_script.py
uv run python -m scripts.ui_sounds --help
git status --short assets/extra/sfx
```

## Out of scope

- Frontend playback (`frontend/src/shared/audio/*.ts`) - T-0852; dev page - T-0853.
- Running `import` (needs the user's mapping) - T-0854.
- Battle / map SFX, voices, music; `src/api/routers/battle.py`.
- Committing candidate audio files.

## Result

Changed files:

- `+frontend/src/shared/audio/uiSoundLevels.json` — all 16 roles per spec U4 plus `_candidate: -27`.
- `+scripts/ui_sounds.py` — `fetch [--pack]`, `prepare`, `import <mapping.json>`; pure helpers
  `load_levels`/`level_for`, `target_names`, `ffmpeg_args`, `parse_mapping`. No new dependency
  (stdlib `urllib`/`zipfile`/`subprocess` + ffmpeg). `fetch` skips packs already present
  (`SOURCE.txt` marks a complete fetch; partial downloads are cleaned up; manually dropped files
  in `raw/<pack>/` are accepted and get a `SOURCE.txt`).
- `src/api/routers/audio.py` — `build_manifest` adds `ui_candidates` (sub-folders of
  `assets/extra/sfx/ui_candidates/` except `raw/`; empty dict when missing).
- `tests/test_audio.py` — both exact-dict asserts gained `"ui_candidates": {}`; new
  `test_manifest_lists_ui_candidates_excluding_raw` (two packs + `raw/` + `SOURCE.txt`).
- `+tests/test_ui_sounds_script.py` — `target_names` (1 vs several, zero rejected), `level_for`
  (hover -34, click -27, `_candidate`, unknown raises), levels table completeness (16 + candidate),
  `ffmpeg_args` (`loudnorm=I=<lufs>`, `silenceremove`, `-ac 1`, `-ar 48000`, `libvorbis`),
  `parse_mapping` (accepts pack files; rejects unknown role, `..`/absolute/`raw/`/non-`.ogg`/
  backslash paths, empty list).
- `.gitignore` — `assets/extra/sfx/ui_candidates/` ignored after `!assets/extra/`.
- `git rm` of the 15 Kenney `.ogg` + `LICENSE_Kenney_CC0.txt` in `assets/extra/sfx/ui/`
  (staged deletions are the only staged changes; nothing committed).

Licence verification (2026-12-21, each page fetched and read):

- `kenney-ui-audio` — CC0 1.0 ✓ (kenney.nl/assets/ui-audio). Fetched.
- `sfxmint-soft` / `sfxmint-crisp` — CC0 1.0 ✓ (API `license: CC0-1.0`), but file downloads need
  a free `SFXMINT_API_KEY` (site docs: 3 downloads/day, 10/month via API; keyless `/dl/` answers
  429 `download_limit`). The script sends `Authorization: Bearer $SFXMINT_API_KEY` when set and
  otherwise prints the manual step (download the pack ZIP in a browser, unzip into
  `ui_candidates/raw/<pack>/`, rerun `fetch`). **Skipped locally — 0 files.**
- `foleykit-ui` — CC0 1.0 for rendered sounds ✓ (`LICENSE-SOUNDS.md`), but the GitHub repo has
  **no releases at all** (`GET /releases/latest` → 404; README's release claim is currently false).
  The script implements the release-asset fetch (keeps only `ui` pack files) and reports the skip.
  **Skipped locally — 0 files.**
- `scifi-oga` — page URL from the ticket returns **404** (also unreachable via search; the author's
  itch announcement of 2026-12-20 claims CC0, but the OGA page itself could not be verified or
  downloaded). The script implements the page-scrape fetch and reports the failure. **Skipped — 0 files.**
- `scifi-audex` — licence on the itch page is **Royalty-Free, not CC0** ("may not resell or
  redistribute these files as standalone assets"). Per the ticket rule (skip non-CC0) it is
  **skipped**; `fetch` prints the manual step and the licence warning instead of downloading.

`fetch` + `prepare` actually run (2026-12-21):

- `kenney-ui-audio`: **52 audio files** fetched (50 pack sounds under `Audio/` + `Preview.ogg`
  montage + 1 more in the zip) and 52 prepared to mono 48 kHz Vorbis `.ogg` at -27 LUFS
  (ffprobe-verified: `vorbis,48000,1`). `SOURCE.txt` present in both `raw/` and prepared folders.
  Note: `Preview.ogg` (the pack's preview montage) is prepared like every other raw file per the
  ticket's "every audio file" rule; it shows up as a candidate the user simply won't pick.
- All other packs: 0 files, reasons above. So `GET /audio/manifest` (the `/bot` prefix is stripped
  by the real server's bundle dispatcher) currently returns `ui: []` and
  `ui_candidates: {"kenney-ui-audio": [52 files]}` — verified live via TestClient.
- `git status --short assets/extra/sfx` shows only the staged Kenney deletions; no candidate
  files appear (git-ignored). ✔ Done-when holds except that only 1 of 6 packs landed, for the
  verified reasons above — the developer can complete the rest with the printed manual steps
  (SFXMint ZIP drop-in, foleykit once a release exists, OGA once its page is back) and rerun
  `fetch`/`prepare`; no code change needed.

`import` smoke-tested in a sandbox copy (real run is T-0854): mapping with 2 click variants + hover
produced `ui/click-1.ogg`, `click-2.ogg`, `hover.ogg` at the role levels (-27/-34) from the raw
files, mono 48 kHz, plus `ui/LICENSES.md`; a mapping with a missing file was rejected before any
write (existing outputs untouched).

### Anti-vacuity

- Reverted the `build_manifest` hunk (removed `ui_candidates`) by editing `src/api/routers/audio.py`:
  `test_manifest_lists_ui_candidates_excluding_raw` and
  `test_manifest_lists_only_audio_files_by_folder` FAILED (`Right contains 1 more item:
  {'ui_candidates': {}}`, tests/test_audio.py:38). Restored → green.
- Temporarily made `level_for` return -27 for unknown roles in `scripts/ui_sounds.py`:
  `test_level_for_unknown_role_errors` FAILED (`Failed: DID NOT RAISE ValueError`,
  tests/test_ui_sounds_script.py:34). Restored → green.

QA (all run in this session):

- `uv run pytest -q tests/test_audio.py tests/test_ui_sounds_script.py` → **24 passed**.
- `uv run ruff check <the 4 files>` → no issues.
- `uv run mypy <the 4 files>` → success, no issues (strict).
- `uv run python -m scripts.ui_sounds --help` → OK (fetch/prepare/import listed).
- `uv run python -m scripts.ui_sounds fetch` + `prepare` → see above; candidate counts per pack:
  kenney-ui-audio 52, sfxmint-soft 0, sfxmint-crisp 0, foleykit-ui 0, scifi-oga 0, scifi-audex 0.
- Skipped: none of the ticket QA commands. `import` itself not run against the real tree
  (out of scope, T-0854); sandbox-smoked instead.
- No commit made. `docs/PROGRESS.md` untouched.
