"""Chronological contact sheets for the agent playtest harness (T-0344).

The playtest sweep (``frontend/e2e/audit/playtest.playtest.ts``) leaves one screenshot per state
change under ``fuzz_reports/playtest/<game>/<seq:06d>.png`` with a JSON sidecar. Reading those
files one at a time is a whole session, so this tool tiles them in TIME order: 6 shots per sheet
(2x3, each scaled to ~960 px wide) under ``<game>/sheets/sheet_<nnn>.png``, with the caption
``seq | phase round | active seat | last activity`` under every tile. A caption goes red when
the sidecar recorded console errors since the previous shot. ``sheets/index.md`` maps every
sheet to its seq range and shot paths.

Rendering follows ``scripts/window_sheets.py`` (T-0263): the sheet is laid out in HTML and
rasterized with the Playwright CLI from ``frontend/node_modules`` — its ``_render`` helper is
imported and reused here, only the viewport width differs (960 px tiles instead of crops), so
``window_sheets.SHEET_SIDE`` is pointed at this tool's sheet width before rendering.

Run: uv run python scripts/playtest_sheets.py [--root fuzz_reports/playtest]
Output: <root>/<game>/sheets/sheet_<nnn>.png + index.md (git-ignored).
"""

from __future__ import annotations

import argparse
import html
import json
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import scripts.window_sheets as window_sheets
from scripts.window_sheets import FONT, _png_size, _relative

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ROOT = ROOT / "fuzz_reports" / "playtest"

PAD = 8
HEADER_H = 26
LABEL_H = 34
COLUMNS = 2
TILE_W = 960
SHEET_W = 2 * TILE_W + 3 * PAD
PER_SHEET = 6
ERROR_COLOUR = "#ff5d5d"


@dataclass(frozen=True, slots=True)
class Shot:
    """One playtest screenshot plus the sidecar facts its caption needs."""

    seq: int
    is_end: bool
    game: str
    png_path: Path
    json_path: Path
    size: tuple[int, int] | None
    caption: str
    has_errors: bool
    error_count: int


def _load_json(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return cast("dict[str, Any]", data) if isinstance(data, dict) else None


def _str(value: object) -> str:
    return value if isinstance(value, str) and value else "-"


def _int(value: object, default: int) -> int:
    return value if isinstance(value, int) and not isinstance(value, bool) else default


def activity_text(last_activity: object) -> str:
    """The caption's last-activity fragment, from the sidecar's structured entry."""
    if isinstance(last_activity, str) and last_activity:
        return last_activity
    if not isinstance(last_activity, dict):
        return "-"
    entry = cast("dict[str, Any]", last_activity)
    text = entry.get("text")
    if isinstance(text, str) and text:
        return text
    parts = [entry.get(key) for key in ("action", "subject", "detail")]
    joined = " ".join(part for part in parts if isinstance(part, str) and part)
    if joined:
        return joined
    kind = entry.get("kind")
    return kind if isinstance(kind, str) and kind else "-"


def caption_for(data: dict[str, Any], errors: tuple[str, ...]) -> str:
    """`seq | phase round | active seat | last activity`, with an error suffix when flagged."""
    seq = _int(data.get("seq"), 0)
    caption = (
        f"{seq:06d} | {_str(data.get('phase'))} round {_int(data.get('round'), 0)} | "
        f"{_str(data.get('activeSeat'))} | {activity_text(data.get('lastActivity'))}"
    )
    if errors:
        caption += f" | CONSOLE ERRORS ({len(errors)})"
    return caption


def _errors(data: dict[str, Any]) -> tuple[str, ...]:
    raw = data.get("consoleErrors")
    if not isinstance(raw, list):
        return ()
    return tuple(item for item in raw if isinstance(item, str))


END_SUFFIX = "__end"


def _shot_seq(stem: str) -> tuple[int, bool] | None:
    """(seq, is_end) from a sidecar stem, or None when the stem is not a shot name.

    Only numeric stems are shots: `<seq>` for the main shot and `<seq>__end` for the
    end-screen shot. `STALL.json` carries a `seq` in its body but its stem does not parse,
    so it (and any other non-shot JSON, e.g. a `__1366` alt-size name) is never a tile.
    """
    if stem.isdigit():
        return int(stem), False
    if stem.endswith(END_SUFFIX) and stem[: -len(END_SUFFIX)].isdigit():
        return int(stem[: -len(END_SUFFIX)]), True
    return None


def read_shot(game: str, json_path: Path) -> Shot | None:
    """One sidecar -> a Shot, or None for a non-shot JSON (e.g. `STALL.json`)."""
    parsed = _shot_seq(json_path.stem)
    if parsed is None:
        return None
    seq, is_end = parsed
    data = _load_json(json_path)
    if data is None:
        return None
    errors = _errors(data)
    png_path = json_path.with_suffix(".png")
    caption = caption_for(data, errors)
    if is_end:
        caption += " | END SCREEN"
    return Shot(
        seq=seq,
        is_end=is_end,
        game=game,
        png_path=png_path,
        json_path=json_path,
        size=_png_size(png_path) if png_path.is_file() else None,
        caption=caption,
        has_errors=bool(errors),
        error_count=len(errors),
    )


def collect_game(root: Path, game: str) -> list[Shot]:
    """Every shot of one game under `<root>/<game>/`, in seq (chronological) order."""
    folder = root / game
    if not folder.is_dir():
        return []
    shots = [shot for path in sorted(folder.glob("*.json")) if (shot := read_shot(game, path))]
    # Chronological: by seq, and the end-screen shot of a seq right after its main shot.
    return sorted(shots, key=lambda shot: (shot.seq, shot.is_end))


def collect_games(root: Path) -> dict[str, list[Shot]]:
    """Every `<root>/<game>/` folder with at least one shot, keyed by game name."""
    if not root.is_dir():
        return {}
    games: dict[str, list[Shot]] = {}
    for folder in sorted(path for path in root.iterdir() if path.is_dir()):
        shots = collect_game(root, folder.name)
        if shots:
            games[folder.name] = shots
    return games


def batches(shots: list[Shot], per_sheet: int = PER_SHEET) -> list[list[Shot]]:
    """Chronological chunks of at most `per_sheet` shots."""
    return [shots[index : index + per_sheet] for index in range(0, len(shots), per_sheet)]


def _display_size(shot: Shot) -> tuple[int, int]:
    """Tile size: scaled down to ~960 px wide, never upscaled (a missing shot gets a stub)."""
    if shot.size is None:
        return TILE_W, 135
    width, height = shot.size
    if width <= TILE_W:
        return width, height
    factor = TILE_W / width
    return TILE_W, max(1, round(height * factor))


def sheet_height(batch: list[Shot]) -> int:
    """Full HTML height of one sheet, so the screenshot viewport never clips a row."""
    height = PAD + HEADER_H + PAD
    for start in range(0, len(batch), COLUMNS):
        row = batch[start : start + COLUMNS]
        height += max(_display_size(shot)[1] for shot in row) + LABEL_H + PAD
    return height + PAD


def _cell_html(shot: Shot) -> str:
    disp_w, disp_h = _display_size(shot)
    if shot.size is None:
        inner = (
            f'<div style="position:absolute;inset:0;display:grid;place-items:center;'
            f'color:{ERROR_COLOUR};font:12px {FONT}">no screenshot on disk</div>'
        )
    else:
        image = f"file:///{shot.png_path.as_posix()}"
        inner = (
            f'<img src="{html.escape(image, quote=True)}" alt="" '
            f'style="width:{disp_w}px;height:{disp_h}px">'
        )
    colour = ERROR_COLOUR if shot.has_errors else "#cfe3ff"
    return (
        f'<div class="cell">'
        f'<div class="frame" style="width:{TILE_W}px;height:{disp_h}px">{inner}</div>'
        f'<div class="caption" style="color:{colour}">{html.escape(shot.caption)}</div>'
        f"</div>"
    )


def sheet_html(number: int, total: int, game: str, batch: list[Shot]) -> str:
    """The full HTML page for one sheet (the `window_sheets` rasterize pattern)."""
    head = (
        f"sheet_{number:03d} / {total:03d} &middot; {html.escape(game)} &middot; "
        f"{len(batch)} shot(s) in time order"
    )
    cells = "".join(_cell_html(shot) for shot in batch)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><style>
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; background: #0d1014; color: #dfe6ee; }}
.sheet {{ width: {SHEET_W}px; padding: {PAD}px; font: 11px/1.35 {FONT}; }}
.head {{ height: {HEADER_H}px; line-height: {HEADER_H}px; color: #8b98a9;
  border-bottom: 1px solid #222a33; margin-bottom: {PAD}px; }}
.grid {{ display: grid; grid-template-columns: {TILE_W}px {TILE_W}px; gap: {PAD}px; }}
.frame {{ position: relative; overflow: hidden; background: #161b22;
  border: 1px solid #2a313a; }}
.frame img {{ position: absolute; left: 0; top: 0; display: block; }}
.caption {{ height: {LABEL_H}px; margin-top: 3px; font-weight: 700; white-space: nowrap;
  overflow: hidden; text-overflow: ellipsis; }}
</style></head>
<body><div class="sheet"><div class="head">{head}</div><div class="grid">{cells}</div></div>
<script>
const images = [...document.images];
Promise.all(images.map((image) => image.decode().catch(() => undefined)))
  .then(() => document.fonts.ready)
  .then(() => {{ document.body.dataset.ready = "1"; }});
</script></body></html>
"""


def _render_sheet(png: Path, page: Path, height: int) -> None:
    """Rasterize one sheet page via the imported `window_sheets` helper."""
    # The helper screenshots at `window_sheets.SHEET_SIDE` wide: point it at our sheet width.
    window_sheets.SHEET_SIDE = SHEET_W
    window_sheets._render(png, page, height)


def _md_cell(text: str) -> str:
    """Escape table pipes: captions are `seq | phase | ...`, which would break the columns."""
    return text.replace("|", "\\|")


def index_md(game: str, sheet_batches: list[list[Shot]]) -> str:
    """`sheets/index.md`: sheet -> seq range -> every shot path of the game."""
    lines = [
        f"# Playtest contact sheets - {game} (T-0344)",
        "",
        "Generated by `uv run python scripts/playtest_sheets.py` from the playtest sidecars, "
        "in time order, up to 6 shots per sheet. Red captions had console errors.",
        "",
        "| sheet | seq range | shots |",
        "| --- | --- | --- |",
    ]
    all_shots: list[tuple[int, Shot]] = []
    for number, batch in enumerate(sheet_batches, start=1):
        all_shots.extend((number, shot) for shot in batch)
        seq_range = f"{batch[0].seq:06d}..{batch[-1].seq:06d}"
        lines.append(
            f"| [sheet_{number:03d}.png](sheet_{number:03d}.png) | {seq_range} | {len(batch)} |"
        )
    lines.extend(["", "## Shots", "", "| seq | caption | screenshot | sidecar |"])
    lines.append("| --- | --- | --- | --- |")
    for number, shot in all_shots:
        lines.append(
            f"| {shot.seq:06d} (sheet_{number:03d}) | `{_md_cell(shot.caption)}` | "
            f"`{_relative(shot.png_path)}` | `{_relative(shot.json_path)}` |"
        )
    lines.append("")
    return "\n".join(lines)


def build_sheets(root: Path, *, render: bool = True) -> dict[str, list[Path]]:
    """Build every game's sheets; returns {game: [sheet png paths]} (planned when not rendered).

    With `render=False` no PNGs are written (the unit test's path): the sheet layout, captions
    and `index.md` are still produced, so the grouping can be asserted without a browser.
    """
    games = collect_games(root)
    if not games:
        raise SystemExit(f"no playtest sidecars under {_relative(root)}")
    if render and not (ROOT / "frontend" / "node_modules" / "@playwright" / "test").is_dir():
        raise SystemExit("frontend/node_modules is missing - run `npm install` in frontend/")

    built: dict[str, list[Path]] = {}
    for game, shots in games.items():
        groups = batches(shots)
        out = root / game / "sheets"
        out.mkdir(parents=True, exist_ok=True)
        sheet_paths = [out / f"sheet_{number:03d}.png" for number in range(1, len(groups) + 1)]
        if render:
            build = out / ".build"
            build.mkdir(parents=True, exist_ok=True)
            try:
                pairs = zip(groups, sheet_paths, strict=True)
                for number, (batch, png) in enumerate(pairs, start=1):
                    page = build / f"sheet_{number:03d}.html"
                    page.write_text(
                        sheet_html(number, len(groups), game, batch), encoding="utf-8"
                    )
                    _render_sheet(png, page, sheet_height(batch))
                    print(f"{_relative(png)}  {len(batch)} shot(s)")
            finally:
                shutil.rmtree(build, ignore_errors=True)
        (out / "index.md").write_text(index_md(game, groups), encoding="utf-8")
        print(
            f"{_relative(out / 'index.md')}  {game}: {len(groups)} sheet(s), {len(shots)} shot(s)"
        )
        built[game] = sheet_paths
    return built


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        default=str(DEFAULT_ROOT),
        help=(
            "playtest output root holding one folder per game "
            f"(default: {_relative(DEFAULT_ROOT)})"
        ),
    )
    args = parser.parse_args(argv)
    build_sheets(Path(str(args.root)), render=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
