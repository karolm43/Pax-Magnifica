"""Contact sheets of the decision-window gallery (T-0263).

The night sweep (T-0256) left 928 screenshots of decision windows: 104 distinct key strings over
245 key entries. Reviewing them one file at a time costs a whole session, so this tool cuts every
key down to the window it is about and tiles four crops per sheet - the human review then reads
~26 images instead of 104.

One crop per key:

* the save is picked by preference 2560 px -> 1366 px -> 1920 px, content official -> pax -> flows;
* the crop is the union of the sidecar's decision-window rects plus a 16 px margin, clamped to the
  image; a sidecar with no usable rect falls back to the whole viewport (recorded in ``index.md``);
* the crop is scaled so its longest side stays under 900 px, and again so it fits a 1600x1600 sheet.

Rendering: Pillow is not a project dependency, so the crops are laid out in HTML (an ``<img>``
cropped by an ``overflow:hidden`` frame - a real crop, the surrounding UI is never scaled away) and
rasterized with the Playwright CLI that already ships in ``frontend/node_modules``. The frontend
analogue of this tool is ``frontend/scripts/fx-sheets.mjs`` (unit previews).

Shots whose sidecar records a ``load_error`` are always dropped. By default only shots from the
last full sweep run (``catalogue.json``'s ``last_full_run``) or newer narrowed re-shoots are
used as well, so leftover screenshots from earlier runs never reach the sheets;
``--include-stale`` skips only that run filter (T-0709).

Run: uv run python scripts/window_sheets.py
Output: fuzz_reports/windows/sheets/sheet_<nn>.png + index.md (git-ignored).

The tool judges nothing: it only prepares the images. Reading the windows is a later session's job.
"""

from __future__ import annotations

import argparse
import html
import json
import shutil
import struct
import subprocess
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from math import ceil
from pathlib import Path
from typing import Any, cast

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / "fuzz_reports" / "windows" / "shots"
OUT = ROOT / "fuzz_reports" / "windows" / "sheets"
CATALOGUE_NAME = "catalogue.json"
FRONTEND = ROOT / "frontend"

#: Selection preference, cheapest review first: official flow beats the pax variant.
CONTENT_ORDER = ("official", "pax", "flows")
#: Width preference, reviewer's screen first: 2560 is the user's play viewport (T-0704);
#: 1366 -> 1920 keeps older shot sets usable.
WIDTH_ORDER = (2560, 1366, 1920)
MARGIN = 16
MAX_CROP_SIDE = 900

SHEET_SIDE = 1600
PAD = 8
HEADER_H = 26
LABEL_H = 46
CELL_W = (SHEET_SIDE - 3 * PAD) // 2
CELL_H = (SHEET_SIDE - HEADER_H - 4 * PAD - 2 * LABEL_H) // 2

FONT = 'Consolas, "DejaVu Sans Mono", "Courier New", monospace'


@dataclass(frozen=True, slots=True)
class Shot:
    """One screenshot plus the sidecar facts a crop needs."""

    key: str
    content: str
    json_path: Path
    png_path: Path
    size: tuple[int, int] | None
    rects: tuple[tuple[float, float, float, float], ...]
    failed: tuple[str, ...]
    load_error: str | None
    #: ISO start time of the sweep process that wrote this sidecar (T-0709).
    run: str | None = None


@dataclass(frozen=True, slots=True)
class Crop:
    """A crop of one shot, already scaled to its tile."""

    key: str
    shot: Shot
    box: tuple[int, int, int, int]
    source_size: tuple[int, int]
    display: tuple[int, int]
    factor: float
    whole_viewport: bool
    problem: str | None


@dataclass(frozen=True, slots=True)
class Tile:
    """A sheet cell: one crop, or a placeholder when the screenshot is gone."""

    key: str
    crop: Crop | None
    frame: tuple[int, int]
    source: str
    failed: tuple[str, ...]
    problem: str | None


def _load_json(path: Path) -> dict[str, Any]:
    return cast("dict[str, Any]", json.loads(path.read_text(encoding="utf-8")))


def _dicts(value: object) -> list[dict[str, Any]]:
    if not isinstance(value, list):
        return []
    return [cast("dict[str, Any]", item) for item in value if isinstance(item, dict)]


def _number(value: object, default: float = 0.0) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return default
    return float(value)


def _png_size(path: Path) -> tuple[int, int] | None:
    """Read the IHDR of a PNG; also proves the file is really a PNG (a truncated shot is not)."""
    try:
        with path.open("rb") as handle:
            header = handle.read(24)
    except OSError:
        return None
    if len(header) < 24 or header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", header[16:24])
    if width == 0 or height == 0:
        return None
    return width, height


def _rects(windows: object) -> list[tuple[float, float, float, float]]:
    boxes: list[tuple[float, float, float, float]] = []
    for window in _dicts(windows):
        rect = window.get("rect")
        if not isinstance(rect, dict):
            continue
        box = cast("dict[str, Any]", rect)
        width = _number(box.get("width"))
        height = _number(box.get("height"))
        if width <= 0 or height <= 0:
            continue
        boxes.append((_number(box.get("x")), _number(box.get("y")), width, height))
    return boxes


def _failed_checks(data: dict[str, Any]) -> tuple[str, ...]:
    """Failed check names, de-duplicated, sheet-level first, then per-window."""
    names: list[str] = []
    buckets: list[dict[str, Any]] = list(_dicts(data.get("checks")))
    for window in _dicts(data.get("windows")):
        buckets.extend(_dicts(window.get("checks")))
    for check in buckets:
        if check.get("ok") is not False:
            continue
        name = check.get("name")
        if not isinstance(name, str) or not name or name.startswith("window:"):
            continue
        if name not in names:
            names.append(name)
    return tuple(names)


def _png_path(json_path: Path, data: dict[str, Any]) -> Path:
    recorded = data.get("png")
    if isinstance(recorded, str) and recorded:
        candidate = ROOT / recorded
        if candidate.is_file():
            return candidate
    return json_path.with_suffix(".png")


def _read_sidecar(path: Path, content: str) -> Shot | None:
    try:
        data = _load_json(path)
    except (OSError, json.JSONDecodeError):
        return None
    key = data.get("key")
    if not isinstance(key, str) or not key:
        return None
    png = _png_path(path, data)
    load_error = data.get("load_error")
    run = data.get("run")
    return Shot(
        key=key,
        content=content,
        json_path=path,
        png_path=png,
        size=_png_size(png) if png.is_file() else None,
        rects=tuple(_rects(data.get("windows"))),
        failed=_failed_checks(data),
        load_error=load_error if isinstance(load_error, str) and load_error else None,
        run=run if isinstance(run, str) and run else None,
    )


def _run_rank(shot: Shot) -> float:
    """Newer sweep runs rank first; missing or unreadable run ids rank last."""
    if not shot.run:
        return float("inf")
    try:
        stamp = datetime.fromisoformat(shot.run.replace("Z", "+00:00"))
    except ValueError:
        return float("inf")
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=UTC)
    return -stamp.timestamp()


def _rank(shot: Shot) -> tuple[int, float, int, int, str]:
    """Missing image last, then newest run, WIDTH_ORDER, content and filename."""
    content = (
        CONTENT_ORDER.index(shot.content) if shot.content in CONTENT_ORDER else len(CONTENT_ORDER)
    )
    width = _width(shot)
    width_rank = WIDTH_ORDER.index(width) if width in WIDTH_ORDER else len(WIDTH_ORDER)
    return (0 if shot.size else 1, _run_rank(shot), width_rank, content, shot.json_path.name)


def _width(shot: Shot) -> int:
    return shot.size[0] if shot.size else 0


def _catalogue_last_full_run(catalogue_path: Path) -> tuple[str | None, str | None]:
    """Read ``last_full_run`` from the sweep catalogue; returns ``(value, warning)``."""
    if not catalogue_path.is_file():
        return None, f"warning: {_relative(catalogue_path)} is missing - keeping every shot"
    try:
        data = _load_json(catalogue_path)
    except (OSError, json.JSONDecodeError):
        return None, f"warning: {_relative(catalogue_path)} is unreadable - keeping every shot"
    value = data.get("last_full_run")
    if not isinstance(value, str) or not value:
        return (
            None,
            f"warning: {_relative(catalogue_path)} has no last_full_run - keeping every shot",
        )
    return value, None


def _filter_stale(
    by_key: dict[str, list[Shot]], last_full_run: str
) -> tuple[dict[str, list[Shot]], dict[str, int]]:
    """Keep shots whose ``run`` equals ``last_full_run`` or is newer; count drops per content."""
    kept: dict[str, list[Shot]] = {}
    dropped: dict[str, int] = {}
    for key, shots in by_key.items():
        fresh = [shot for shot in shots if shot.run is not None and shot.run >= last_full_run]
        for shot in shots:
            if shot.run is None or shot.run < last_full_run:
                dropped[shot.content] = dropped.get(shot.content, 0) + 1
        if fresh:
            kept[key] = fresh
    return kept, dropped


def _report_dropped(dropped: dict[str, int], unloaded: int) -> None:
    if not dropped:
        print("dropped 0 stale sidecar(s)")
    else:
        for content in CONTENT_ORDER:
            count = dropped.get(content, 0)
            if count:
                print(f"dropped {count} stale sidecar(s) from {content}")
    print(f"dropped {unloaded} load-error sidecar(s)")


def collect_shots(
    shots_dir: Path = SHOTS, *, include_stale: bool = False
) -> dict[str, list[Shot]]:
    """Every loaded sidecar under ``shots/<content>/`` grouped by its key string.

    Shots whose sidecar recorded a ``load_error`` are always dropped. By default only shots
    from ``catalogue.json``'s ``last_full_run`` or newer are kept; ``include_stale`` skips only
    that run filter. A missing catalogue or a gallery with no run ids anywhere warns and keeps
    the rest.
    """
    by_key: dict[str, list[Shot]] = {}
    for content in CONTENT_ORDER:
        folder = shots_dir / content
        if not folder.is_dir():
            continue
        for path in sorted(folder.glob("*.json")):
            shot = _read_sidecar(path, content)
            if shot is not None:
                by_key.setdefault(shot.key, []).append(shot)
    loaded: dict[str, list[Shot]] = {}
    unloaded = 0
    for key, shots in by_key.items():
        loaded_shots = [shot for shot in shots if shot.load_error is None]
        unloaded += len(shots) - len(loaded_shots)
        if loaded_shots:
            loaded[key] = loaded_shots
    by_key = loaded
    if include_stale:
        _report_dropped({}, unloaded)
        return by_key
    if not any(shot.run for shots in by_key.values() for shot in shots):
        print("warning: no sidecar carries a run id - keeping every shot", file=sys.stderr)
        _report_dropped({}, unloaded)
        return by_key
    last_full_run, warning = _catalogue_last_full_run(shots_dir / CATALOGUE_NAME)
    if last_full_run is None:
        print(warning or "warning: no last_full_run - keeping every shot", file=sys.stderr)
        _report_dropped({}, unloaded)
        return by_key
    kept, dropped = _filter_stale(by_key, last_full_run)
    _report_dropped(dropped, unloaded)
    return kept


def _crop_box(shot: Shot) -> tuple[tuple[int, int, int, int], bool]:
    """Union of the decision-window rects plus the margin, clamped to the image."""
    if shot.size is None:
        return (0, 0, 0, 0), True
    img_w, img_h = shot.size
    if not shot.rects:
        return (0, 0, img_w, img_h), True
    left = min(box[0] for box in shot.rects)
    top = min(box[1] for box in shot.rects)
    right = max(box[0] + box[2] for box in shot.rects)
    bottom = max(box[1] + box[3] for box in shot.rects)
    x0 = max(0, int(left) - MARGIN)
    y0 = max(0, int(top) - MARGIN)
    x1 = min(img_w, int(ceil(right)) + MARGIN)
    y1 = min(img_h, int(ceil(bottom)) + MARGIN)
    if x1 <= x0 or y1 <= y0:
        return (0, 0, img_w, img_h), True
    return (x0, y0, x1 - x0, y1 - y0), False


def _crop(shot: Shot) -> Crop:
    box, whole = _crop_box(shot)
    source = shot.size or (box[2], box[3])
    width, height = box[2], box[3]
    longest = max(width, height)
    factor = MAX_CROP_SIDE / longest if longest > MAX_CROP_SIDE else 1.0
    factor = min(factor, CELL_W / width, CELL_H / height)
    display = (max(1, round(width * factor)), max(1, round(height * factor)))
    problem: str | None = None
    if shot.size is None:
        problem = "screenshot missing"
    elif not shot.rects:
        problem = "no window rect - whole viewport"
    elif whole:
        problem = "empty window rect - whole viewport"
    return Crop(
        key=shot.key,
        shot=shot,
        box=box,
        source_size=source,
        display=display,
        factor=factor,
        whole_viewport=whole,
        problem=problem,
    )


def _relative(path: Path) -> str:
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:  # --out outside the repo
        return path.as_posix()


def build_tiles(keys: list[str], by_key: dict[str, list[Shot]]) -> list[Tile]:
    tiles: list[Tile] = []
    for key in keys:
        shot = min(by_key[key], key=_rank)
        if shot.size is None:
            tiles.append(
                Tile(
                    key=key,
                    crop=None,
                    frame=(CELL_W, CELL_H // 3),
                    source=_relative(shot.json_path),
                    failed=shot.failed,
                    problem="screenshot missing",
                )
            )
            continue
        crop = _crop(shot)
        tiles.append(
            Tile(
                key=key,
                crop=crop,
                frame=crop.display,
                source=_relative(shot.png_path),
                failed=shot.failed,
                problem=crop.problem,
            )
        )
    return tiles


def _fails_label(tile: Tile) -> tuple[str, str]:
    """Text plus colour for the small line under a tile."""
    if not tile.failed:
        return "no failed checks", "#5fbf7a"
    names = ", ".join(tile.failed)
    if len(names) > 92:
        names = names[:89] + "..."
    return f"failed: {names}", "#ff5d5d"


def _cell_html(tile: Tile) -> str:
    frame_w, frame_h = tile.frame
    text, colour = _fails_label(tile)
    if tile.crop is None:
        inner = (
            f'<div style="position:absolute;inset:0;display:grid;place-items:center;'
            f'color:#ff5d5d;font:12px {FONT}">no screenshot on disk</div>'
        )
    else:
        factor = tile.crop.factor
        image = f"file:///{tile.crop.shot.png_path.as_posix()}"
        box_x, box_y = tile.crop.box[0], tile.crop.box[1]
        img_w, img_h = tile.crop.source_size
        left = -round(box_x * factor)
        top = -round(box_y * factor)
        inner = (
            f'<img src="{html.escape(image, quote=True)}" alt="" '
            f'style="left:{left}px;top:{top}px;width:{round(img_w * factor)}px;'
            f'height:{round(img_h * factor)}px">'
        )
    problem = (
        f'<div class="problem">{html.escape(tile.problem)}</div>' if tile.problem else ""
    )
    return (
        f'<div class="cell" style="height:{frame_h + LABEL_H}px">'
        f'<div class="frame" style="width:{frame_w}px;height:{frame_h}px">{inner}</div>'
        f'<div class="key">{html.escape(tile.key)}</div>'
        f'<div class="fails" style="color:{colour}">{html.escape(text)}</div>'
        f'{problem}</div>'
    )


def _sheet_html(number: int, tiles: list[Tile], total: int) -> str:
    head = (
        f"sheet_{number:02d} / {total:02d} "
        f"&middot; {len(tiles)} decision-window kind(s) &middot; "
        f"crop = window rects + {MARGIN} px"
    )
    cells = "".join(_cell_html(tile) for tile in tiles)
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><style>
* {{ box-sizing: border-box; }}
html, body {{ margin: 0; background: #0d1014; color: #dfe6ee; }}
.sheet {{ width: {SHEET_SIDE}px; padding: {PAD}px; font: 11px/1.35 {FONT}; }}
.head {{ height: {HEADER_H}px; line-height: {HEADER_H}px; color: #8b98a9;
  border-bottom: 1px solid #222a33; margin-bottom: {PAD}px; }}
.grid {{ display: grid; grid-template-columns: {CELL_W}px {CELL_W}px; gap: {PAD}px; }}
.frame {{ position: relative; overflow: hidden; background: #161b22;
  border: 1px solid #2a313a; }}
.frame img {{ position: absolute; display: block; }}
.key {{ margin-top: 3px; color: #cfe3ff; font-weight: 700; white-space: nowrap;
  overflow: hidden; text-overflow: ellipsis; }}
.fails {{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.problem {{ color: #d6a53a; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
</style></head>
<body><div class="sheet"><div class="head">{head}</div><div class="grid">{cells}</div></div>
<script>
const images = [...document.images];
Promise.all(images.map((image) => image.decode().catch(() => undefined)))
  .then(() => document.fonts.ready)
  .then(() => {{ document.body.dataset.ready = "1"; }});
</script></body></html>
"""


def _sheet_height(tiles: list[Tile]) -> int:
    rows = [tiles[index : index + 2] for index in range(0, len(tiles), 2)]
    height = PAD + HEADER_H + PAD
    for row in rows:
        height += max(tile.frame[1] for tile in row) + LABEL_H + 14
    return height + PAD


def _render(png: Path, page: Path, height: int) -> None:
    """Rasterize one sheet page with the Playwright CLI."""
    npx = shutil.which("npx")
    if npx is None:
        raise SystemExit("npx not found on PATH - Node is required (see AGENTS.md setup)")
    command = [
        npx,
        "playwright",
        "screenshot",
        "--viewport-size",
        f"{SHEET_SIDE},{height}",
        "--wait-for-selector",
        "body[data-ready='1']",
        page.as_uri(),
        str(png),
    ]
    result = subprocess.run(command, cwd=FRONTEND, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        tail = (result.stderr or result.stdout).strip().splitlines()[-6:]
        raise SystemExit(f"playwright screenshot failed for {page.name}:\n" + "\n".join(tail))


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out", default=str(OUT), help=f"output directory (default: {_relative(OUT)})"
    )
    parser.add_argument(
        "--only", default="", help="build only sheets holding a key that contains this substring"
    )
    parser.add_argument(
        "--include-stale",
        action="store_true",
        help="keep shots from older sweep runs as well (skip only the last_full_run filter)",
    )
    args = parser.parse_args(argv)
    out = Path(str(args.out))
    only = str(args.only)

    if not (FRONTEND / "node_modules" / "@playwright" / "test").is_dir():
        raise SystemExit("frontend/node_modules is missing - run `npm install` in frontend/")

    by_key = collect_shots(include_stale=bool(args.include_stale))
    if not by_key:
        raise SystemExit(f"no sidecars under {_relative(SHOTS)}")
    keys = sorted(by_key)
    if only:
        keys = [key for key in keys if only in key]
        if not keys:
            raise SystemExit(f"no key contains {only!r}")

    build = out / ".build"
    build.mkdir(parents=True, exist_ok=True)
    tiles = build_tiles(keys, by_key)
    batches = [tiles[index : index + 4] for index in range(0, len(tiles), 4)]
    total = len(batches)

    index_rows: list[tuple[int, int, Tile]] = []
    for number, batch in enumerate(batches, start=1):
        png = out / f"sheet_{number:02d}.png"
        page = build / f"sheet_{number:02d}.html"
        height = _sheet_height(batch)
        page.write_text(_sheet_html(number, batch, total), encoding="utf-8")
        _render(png, page, height)
        for position, tile in enumerate(batch):
            index_rows.append((number, position, tile))
        print(f"{_relative(png)}  {len(batch)} tile(s)")

    (out / "index.md").write_text(_index_md(total, len(tiles), index_rows), encoding="utf-8")
    print(f"{_relative(out / 'index.md')}  {total} sheet(s), {len(tiles)} key(s)")
    shutil.rmtree(build, ignore_errors=True)
    return 0


def _index_md(total: int, keys: int, rows: list[tuple[int, int, Tile]]) -> str:
    lines = [
        "# Decision-window contact sheets (T-0263)",
        "",
        "Generated by `uv run python scripts/window_sheets.py` from "
        f"`{_relative(SHOTS)}/`.",
        f"{keys} distinct key strings, {total} sheet(s), up to 4 crops per sheet, "
        f"{SHEET_SIDE}x{SHEET_SIDE} px max.",
        "",
        "Each crop is one save of that key: 2560 px shots first, then 1366 px, then 1920 px, "
        "then official before pax before "
        f"flows; the crop is the union of the sidecar's window rects plus {MARGIN} px, scaled so "
        f"the longest side stays under {MAX_CROP_SIDE} px.",
        "",
        "| sheet | tile | key | source screenshot | crop box (x y w h) | shown | failed checks |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for number, position, tile in rows:
        crop = tile.crop
        box = "whole source" if crop is None else " ".join(str(value) for value in crop.box)
        shown = "-" if crop is None else f"{crop.display[0]}x{crop.display[1]}"
        fails = ", ".join(tile.failed) if tile.failed else "-"
        lines.append(
            f"| [sheet_{number:02d}.png](sheet_{number:02d}.png) | {position + 1} | "
            f"`{tile.key}` | `{tile.source}` | {box} | {shown} | {fails} |"
        )

    problems = [tile for _, _, tile in rows if tile.problem]
    lines.extend(["", "## Tiles with a caveat", ""])
    if problems:
        for tile in problems:
            lines.append(f"- `{tile.key}` - {tile.problem} (`{tile.source}`)")
    else:
        lines.append("None: every key got a screenshot and a real window rect.")
    lines.append("")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
