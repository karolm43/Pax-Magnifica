---
id: T-0263
title: Contact sheets of the decision-window gallery for a cheap visual review
status: done
owner: builder
scope: docs
created: 2026-12-09
---

## Goal

The night sweep (T-0256) left 928 screenshots. A human-eye review by the orchestrator must cost a small part of
the Claude limit, so the review needs one crop per decision-window kind, cut to the window itself and tiled into
a few sheets. This ticket only prepares the images; the review happens in a later session.

## Context

- Screenshots and sidecars: `fuzz_reports/windows/shots/<content>/<save>__<width>.png` + `.json` (the sidecar
  records the checked windows, their rects and the failed checks), `fuzz_reports/windows/shots/catalogue.json`,
  gallery `fuzz_reports/windows/shots/index.html`. Report: `docs/audit/2026-12-09/WINDOWS.md`.
- 104 distinct key strings over 245 key entries (official / pax / flows).
- Pillow is available through `uv run` if it is a dependency; if not, check `pyproject.toml` and use what is
  installed (Playwright in `frontend/` can also crop). Do not add a new dependency without saying so in `## Result`.

## Steps

1. `+scripts/window_sheets.py` - for every distinct key string pick one save (prefer the 1366 shot, prefer
   official, then pax, then flows), crop it to the union of the decision-window rects from the sidecar plus 16 px
   margin (whole viewport if no rect), scale so the longest side is at most 900 px.
2. Tile 4 crops per sheet (2x2, label each tile with the key string and the failed checks in small red text
   under it) into `fuzz_reports/windows/sheets/sheet_<nn>.png`, at most 1600x1600 px per sheet; write
   `fuzz_reports/windows/sheets/index.md` listing sheet -> keys -> source screenshot path.
3. Keys whose crop is empty or whose screenshot is missing are listed in `index.md`, not dropped.

## Done when

- `uv run python scripts/window_sheets.py` writes about 26 sheets covering every distinct key string once.
- `fuzz_reports/windows/sheets/index.md` maps every sheet tile to its key and source file.

## QA

```bash
uv run python scripts/window_sheets.py
uv run ruff check scripts/window_sheets.py
uv run mypy scripts/window_sheets.py
uv run pytest -q tests/test_tickets.py
```

## Out of scope

- Judging the windows (later orchestrator session); any change in `frontend/`, `src/`, the screenshots.
- Trailer files of the paused parallel session.

## Result

**26 sheets, 104 distinct key strings - one crop per key, 4 per sheet.** Output is
`fuzz_reports/windows/sheets/` (covered by `.gitignore:111 fuzz_reports/`, so nothing lands in git).

### Changed files

- `+scripts/window_sheets.py` (new) - builds the crops and the index.
- `docs/tickets/T-0263-window-gallery-contact-sheets.md` - status + this section.
- Outputs: `fuzz_reports/windows/sheets/sheet_01.png` … `sheet_26.png`, `index.md`.

### Pillow is not a dependency - no dependency added

`pyproject.toml` does not list Pillow (three older scripts import `PIL` and are documented as
`uv run --with pillow ...`; that is not the case here). Per the ticket's own fallback, the crops are
laid out in HTML and rasterized with the Playwright CLI that already ships in
`frontend/node_modules` (`npx playwright screenshot`). The script is pure stdlib Python plus that
one subprocess; mypy strict passes without third-party stubs. Requirements: `npm install` in
`frontend/` and a downloaded Playwright Chromium. 26 launches take ~40 s.

### What the script does

- Picks one save per key: 1366 px before 1920 px, official before pax before flows, existing PNG
  before a broken one.
- Crop = union of the sidecar's `windows[].rect` + 16 px, clamped to the image; whole viewport when
  the sidecar has no usable rect.
- Scales so the longest side stays under 900 px, then to fit a 788x725 cell; every sheet stays under
  1600x1600 (largest observed: 1600x1355).
- Each tile is labelled with the key string and its failed check names in small red text
  (`no failed checks` in green when the save passed); the sheet header names the sheet, its tile
  count and the crop rule.
- `index.md` maps every tile to its key, source screenshot, crop box, shown size and failed checks,
  and has a "Tiles with a caveat" section.

### QA

| command | outcome |
| --- | --- |
| `uv run python scripts/window_sheets.py` | exit 0, ~39 s, last line `fuzz_reports/windows/sheets/index.md  26 sheet(s), 104 key(s)` |
| `uv run ruff check scripts/window_sheets.py` | `Ruff: No issues found` |
| `uv run mypy scripts/window_sheets.py` | `mypy: No issues found` (strict) |
| `uv run pytest -q tests/test_tickets.py` | `6 passed` |

### Anti-vacuity

The ticket names no test file, so the acceptance criteria were verified with a throwaway checker
(temp script, not added to the repo) that re-reads `index.md`, the sidecars and the sheet PNG
headers:

- green run: `index rows 104 distinct 104`, `sidecar keys 104`, `sheets 26 max size (1600, 1355)`,
  `missing keys []`, `extra keys []`, `oversize sheets []` → `OK`, exit 0.
- same checker on a copy of the output with one table row deleted: `index rows 103`,
  `missing keys ['activeCombat=space.AFB']` → `FAIL`, exit 1. The check bites.
- spot-checked by eye: `sheet_01.png` (four combat windows) and `sheet_25.png`
  (`setup=SECRETS`, `status=COMPLETE`, `status=REDISTRIBUTE`, `status=SCORE_OBJECTIVES`) - crops
  land on the window, no surrounding UI is scaled away, labels are legible.

### Notes / open questions

- Nothing was judged about the windows themselves (out of scope).
- 16 of the 928 sidecars record no window rect; only 2 of them are the chosen save of their key
  (`activeInvasion=COMMIT`, `activeInvasion=ESTABLISH`), so exactly 2 tiles fall back to the whole
  viewport and both are listed under "Tiles with a caveat". Nothing is dropped.
- The run is deterministic for a given shot set (keys sorted, sheets numbered by that order).
- No blockers; the ticket is ready for review.
