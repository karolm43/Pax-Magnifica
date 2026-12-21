---
id: T-0851
title: UI sound candidates pipeline - fetch CC0 packs, level them, manifest lists them, old Kenney UI files out
status: done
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

### Attempt 2 (combined review rework)

All review MUST/SHOULD/NIT items addressed in `scripts/ui_sounds.py` +
`tests/test_ui_sounds_script.py` (42 tests now; was 24):

- **Zip-slip (Windows):** `_unzip` rejects entries with `\` or `:`, rejects `..`/absolute parts,
  and asserts `out.resolve().is_relative_to(dest.resolve())` before writing. Tested with a crafted
  zip (`../`, `..\..\`, `C:\`, `/abs`, `a:b` entries + one good file → only the good file lands).
  Note: CPython's zipfile itself normalizes `\` → `/` when reading on Windows, so a backslash
  escape arrives already converted and is then rejected by the `..` check; the dedicated test
  asserts the security property (nothing written outside `dest`) for that case.
- **ffmpeg preflight:** `_require_ffmpeg()` (`shutil.which`, clear "install ffmpeg" `RuntimeError`)
  runs before any write/delete in both `prepare` and `import`.
- **Import is render-then-swap:** every file renders to `.<target>.tmp.ogg` first; old
  `ui/<role>*.ogg` are deleted and temps renamed only after all ffmpeg runs succeed; on failure
  temps (incl. a partial render) are removed and existing files + `LICENSES.md` stay untouched.
- **Licence gate:** `Source.cc0_verified` per pack. `scifi-oga` is now `manual`/skip (was an
  auto-download scrape) until CC0 is verified on its page. Manual drop-ins are accepted only for
  verified-CC0 packs, or when a `SOURCE.txt` with a CC0 `Licence:` line is present. `prepare`
  refuses any pack without a recorded CC0 licence in `raw/<pack>/SOURCE.txt` (lines containing
  `NOT CC0`/`UNVERIFIED` don't count — caught by a test). Foleykit stays verified (CC0 read in
  `LICENSE-SOUNDS.md`) but still skip-reported while it has no release.
- **Stem collisions:** `prepare` fails fast with `ValueError` on duplicate (case-insensitive)
  stems before writing anything, keeping raw↔prepared 1:1. Tested (no prepared output created).
- **`_get_bytes`** rejects any non-http(s) scheme before touching the network. Tested.
- **New tests:** tmp-dir import with stubbed `_run_ffmpeg` — missing candidate raises and leaves
  existing `ui/click.ogg` (+ no new files); 2 click + 1 hover writes `click-1.ogg`, `click-2.ogg`,
  `hover.ogg` and `LICENSES.md`; ffmpeg failure mid-import leaves old files/licences untouched;
  re-import of hover only keeps the click licence lines with exactly one header; missing ffmpeg
  aborts import and prepare before any write.
- **NITs:** dropped dead checks (`isinstance(key, str)`, `"." in parts`), inlined `_z`,
  `load_levels` rejects bool/NaN/±Inf (tested).

Anti-vacuity (attempt 2, edits reverted then restored via the edit tool):

- Reverted `_unzip` guards → `test_unzip_rejects_windows_escape_entries` FAILED (the unguarded
  code tried to write `C:\abs.ogg`). Restored → green.
- Made `_licence_is_cc0` return `True` → `test_prepare_skips_pack_without_cc0_source` FAILED
  (`assert 1 == 0`, pack prepared despite `Licence: Royalty-Free (NOT CC0)`). Restored → green.

QA re-run: `uv run pytest -q tests/test_audio.py tests/test_ui_sounds_script.py` → **42 passed**;
ruff clean; mypy strict clean; fetch+prepare re-run (kenney 52 prepared, others skipped with the
new gate messages). Kenney deletions are left **unstaged** in the working tree (per orchestrator
instruction: staged files get swept into other commits) — the orchestrator stages them with the
T-0851 commit. Nothing else staged; still no commit.

### Attempt 3 (ponytail final rework)

- **CC0 encoded once:** dropped the `cc0_verified` field; gates now use
  `source.licence.startswith("CC0")` and `_licence_is_cc0` = any SOURCE.txt line starting with
  `LICENCE: CC0` (case-insensitive). All prior tests stay green unchanged.
- **scifi-audex detail** now says only "Not CC0 (Royalty-Free) - skipped; do not download this
  pack for the candidates pool." (no download/unzip instructions). The `kind == "manual"` branch
  moved above the generic manual-drop branch, so a skipped manual pack always prints its own
  detail (scifi-oga shows its CC0 SOURCE.txt instruction) — covered by the new
  `test_fetch_manual_pack_skip_prints_its_detail`.
- Deleted the duplicate `test_unzip_backslash_entry_cannot_escape` (first zip-slip test kept,
  it already includes backslash entries).
- **Temp names** in import no longer end in `.ogg` (`.<target>.tmp`), so a killed import's temp
  can never appear in the audio manifest; `ffmpeg_args` gained explicit `-f ogg` (asserted in
  `test_ffmpeg_args_level_and_mono`).
- **prepare** checks `RAW_DIR` exists before the ffmpeg preflight.

Anti-vacuity (attempt 3): removing `-f ogg` → `test_ffmpeg_args_level_and_mono` FAILED
(`ValueError: list.index(x): x not in list`, tests/test_ui_sounds_script.py:62); disabling the
manual branch → `test_fetch_manual_pack_skip_prints_its_detail` FAILED (`'SOURCE.txt' in out`
AssertionError, tests/test_ui_sounds_script.py:163). Both restored → green.

QA: `uv run pytest -q tests/test_audio.py tests/test_ui_sounds_script.py` → **42 passed**;
ruff clean; mypy strict clean; fetch+prepare re-run (kenney 52 prepared; sfxmint/foleykit/oga/
audex skipped with the new messages). Kenney deletions still unstaged; nothing staged; no commit.
