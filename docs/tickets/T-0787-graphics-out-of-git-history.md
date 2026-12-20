---
id: T-0787
title: Old test screenshots deleted from the local disk (fuzz_reports), git untouched
status: done
owner: orchestrator
scope: mixed
created: 2026-12-19
---

## Goal

The ~24 GB of old test screenshots under `fuzz_reports/` are deleted from the local disk. Saves, summaries and reports
stay. Git, its history and the game graphics are NOT touched.

## Context

- **Rewritten by the user 2026-12-20 (Polish):** "nie chciałem wyrzucać assetów, tylko zrzuty testów". The earlier
  version of this ticket (move `frontend/public` / `assets/extra` graphics out of git + history rewrite + force push)
  was a misunderstanding and is cancelled. Do not touch `.gitignore`, git history, `frontend/public/` or `assets/`.
- Director check 2026-12-20: git history holds NO test screenshots (all image blobs are game graphics:
  `frontend/public` 318 MB, `assets/extra` 48 MB). `fuzz_reports/` is git-ignored; its size by folder (GB, images):
  `playtest_2026-12-13` 11.06, `windows` 6.77, `windows_backup_0574` 3.95, `shell` 0.78, `playtest` 0.60, the rest small.
- User choice: delete **images only** (`.png`, `.jpg`, `.jpeg`, `.webp`); keep `.db`, `.json`, `.md`, `.html`, logs.
  Exception: `fuzz_reports/windows_backup_0574/` goes away whole.
- Keep untouched: `fuzz_reports/visual/**` (T-0748 report), `fuzz_reports/window_slots/**` (T-0741, gate row E) and
  `frontend/e2e/visual/**` (T-0748 local baselines, not under `fuzz_reports`).
- `fuzz_reports/windows/official/*.db` + `index.json` are the T-0748 save source - they are not images, they stay.

## Steps

1. Preconditions: no e2e, fuzz or night run active (it could be writing there).
2. Dry run: list per top folder the count and size of files that would be deleted; write the table in `## Result`.
3. Delete them (PowerShell `Remove-Item` on the filtered list, never a whole folder except `windows_backup_0574`).
4. Report the `fuzz_reports` size before / after.

## Done when

- No `.png/.jpg/.jpeg/.webp` under `fuzz_reports/` except in `visual/` and `window_slots/`; `windows_backup_0574/`
  gone; every `.db/.json/.md` that existed before still exists (count before = after, outside the backup folder).
- `uv run python -m src.audit.gate --write` still reads its artefacts (rows unchanged versus before).

## QA

```powershell
(Get-ChildItem fuzz_reports -Recurse -File | Measure-Object Length -Sum).Sum / 1GB
(Get-ChildItem fuzz_reports -Recurse -File -Include *.db,*.json,*.md | Measure-Object).Count
uv run python -m src.audit.gate --write
```

## Out of scope

- Git, `.gitignore`, git history, game graphics; `fuzz_reports/visual/**`, `fuzz_reports/window_slots/**`,
  `frontend/e2e/visual/**`.

## Result

Orchestrator, 2026-12-20, user OK in chat.

- Dry run (GB of images by folder): `playtest_2026-12-13` 11.05 (9424 files), `windows` 6.68 (6980),
  `windows_backup_0574` 3.90 (4231; whole folder 3.95 GB, 9112 files), `shell` 0.77 (544), `playtest` 0.60 (529),
  the rest < 0.05 each.
- Deleted `fuzz_reports/windows_backup_0574/` whole and 17717 images elsewhere (none in `visual/`, `window_slots/`).
- `fuzz_reports` 23.56 GB -> 0.29 GB; `.db/.json/.md` outside the backup: 17277 before = 17277 after; 0 images left
  outside `visual/` and `window_slots/`.
- `uv run python -m src.audit.gate --write` right after the delete: `GATE.md` unchanged (empty `git diff`).
