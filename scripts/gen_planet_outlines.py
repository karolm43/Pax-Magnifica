"""Shapes of the planets and space stations that a standard circle cuts out badly.

`frontend/src/entities/lookup/planetTileArt.ts` cuts a planet out of its tile as a circle around the
centre from the tile data. This script writes the exceptions, in pixels of the tile image, to
`frontend/src/entities/data/planetOutlines.json`:

- `outlines`: planets that are not spheres and space stations, as one closed polygon;
- `circles`: round planets whose centre or radius in the tile data is wrong, as centre and radius.

An entry with `"hand": true` was drawn or corrected by hand and is never overwritten; to compute it
again, delete it from the file. The ones in `HAND_ONLY` have no guide, because their edge drowns in
the background: the script cannot compute them and stops when one is missing. To add a planet, give
it a rough guide in `GUIDES` (or a range of radii in `CIRCLES`), run the script and look at the
contact sheet.

Usage (Pillow, NumPy and OpenCV are needed only by this script):
    uv run --with pillow --with numpy --with opencv-python-headless \
        python scripts/gen_planet_outlines.py [--sheet FILE.png]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
DATA = ROOT / "frontend" / "src" / "entities" / "data"
OUT = DATA / "planetOutlines.json"

Points = list[tuple[float, float]]

# A loose polygon around each shape: everything outside it is background. Badges and name plates
# are left out of it.
GUIDES: dict[str, Points] = {
    "oluzstation": [
        (212, 151), (226, 160), (229, 178), (245, 181), (246, 198), (268, 212), (266, 217),
        (257, 222), (255, 233), (240, 229), (226, 232), (228, 256), (216, 262), (182, 262),
        (182, 240), (166, 232), (165, 222), (150, 217), (133, 211), (133, 200), (164, 195),
        (168, 180), (180, 175), (195, 160), (206, 151),
    ],
    "thewatchtower": [
        (209, 118), (214, 130), (219, 142), (221, 150), (219, 163), (233, 168), (237, 190),
        (222, 198), (237, 214), (222, 217), (217, 261), (189, 261), (182, 228), (173, 217),
        (160, 215), (169, 196), (177, 189), (173, 175), (174, 159), (192, 159), (201, 163),
        (197, 141), (204, 130),
    ],
    "lisisii": [
        (101, 38), (115, 30), (140, 30), (175, 50), (195, 88), (192, 114), (176, 131), (150, 137),
        (115, 130), (98, 114), (75, 78), (77, 62), (85, 53), (98, 48),
    ],
    "ragh": [
        (212, 145), (235, 143), (262, 152), (277, 178), (276, 206), (262, 236), (240, 253),
        (205, 257), (182, 243), (167, 212), (170, 185), (188, 167), (194, 157), (206, 154),
    ],
    "neutera": [
        (108, 54), (125, 42), (160, 36), (184, 38), (195, 60), (194, 90), (186, 108), (160, 119),
        (112, 122), (97, 134), (74, 124), (64, 104), (72, 83), (84, 80), (88, 68),
    ],
    "phlegethon": [
        (163, 163), (172, 168), (195, 156), (205, 148), (235, 153), (257, 178), (264, 205),
        (252, 238), (241, 246), (225, 251), (205, 263), (175, 256), (151, 230), (145, 200),
        (150, 180),
    ],
    "acheron": [
        (150, 70), (172, 64), (200, 71), (222, 88), (229, 115), (228, 150), (220, 172),
        (200, 184), (180, 189), (155, 184), (146, 177), (134, 172), (110, 156), (103, 130),
        (110, 106), (130, 98),
    ],
    "elnath": [
        (60, 80), (88, 75), (112, 78), (130, 93), (147, 128), (143, 155), (130, 178), (105, 191),
        (75, 191), (64, 182), (50, 172), (34, 165), (26, 135), (31, 100), (44, 90),
    ],
}

# Round planets with a wrong centre or radius in the data: the range of radii to look for.
STANDARD, LARGE = (52, 64), (85, 105)
CIRCLES: dict[str, tuple[int, int]] = {
    "zohbat": STANDARD,
    "ordinianc4": LARGE,
    # PAX: the tile data gives every tile layout one rounded centre, up to 11 px off the planet.
    **dict.fromkeys(("echo", "prism", "silence", "tarrock"), LARGE),
    **dict.fromkeys(
        (
            "debrbrae", "detic", "domna", "dorvok", "etirv", "fakrenn", "gwiyun", "inan", "larred",
            "lliot", "lodran", "mandle", "moln", "nairb", "qaak", "regnem", "rysaa", "salin",
            "sanvit", "sierpen", "swog", "troac", "vioss",
        ),
        STANDARD,
    ),
}


# Drawn by hand, nothing to compute them from.
HAND_ONLY = {"revelation", "tsionstation", "thedark"}


def load(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def planet_tile(planet_id: str) -> tuple[Image.Image, float, float, float]:
    """Tile image of a planet, with the centre and radius the tile data gives it."""
    planet = load(ASSETS / "planets" / f"{planet_id}.json")
    layout = planet.get("planetLayout") or {}
    center = layout.get("centerPosition") or planet["positionInTile"]
    systems = (load(path) for path in (ASSETS / "systems").glob("*.json"))
    system = next(s for s in systems if str(s["id"]).lower() == str(planet["tileId"]).lower())
    image = Image.open(ASSETS / "tiles" / system["imagePath"]).convert("RGBA")
    radius = (
        layout.get("planetRadius") or load(DATA / "planetArtRadius.json").get(planet_id) or 60
    )
    return image, float(center["x"]), float(center["y"]), float(radius)


def trace(image: Image.Image, guide: Points) -> Points:
    """The largest connected shape inside the guide (GrabCut), simplified to a polygon."""
    zoom = 3  # sub-pixel contour
    size = (image.width * zoom, image.height * zoom)
    pixels = np.asarray(image.convert("RGB").resize(size, Image.Resampling.LANCZOS))
    area = np.zeros(pixels.shape[:2], np.uint8)
    cv2.fillPoly(area, [np.rint(np.array(guide) * zoom).astype(np.int32)], 1)
    sure = cv2.erode(area, np.ones((3, 3), np.uint8), iterations=10 * zoom)
    mask = np.where(area == 0, cv2.GC_BGD, cv2.GC_PR_FGD).astype(np.uint8)
    mask[sure == 1] = cv2.GC_FGD
    cv2.setRNGSeed(1)
    models = np.zeros((1, 65)), np.zeros((1, 65))
    cv2.grabCut(pixels[:, :, ::-1].copy(), mask, None, *models, 6, cv2.GC_INIT_WITH_MASK)
    shape = np.isin(mask, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
    # Closing joins the halftone dots of the print; the median removes single-dot spikes.
    shape = cv2.morphologyEx(shape, cv2.MORPH_CLOSE, np.ones((zoom * 2 + 1,) * 2, np.uint8))
    shape = cv2.medianBlur(shape, zoom * 2 + 1)
    contours, _ = cv2.findContours(shape, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    polygon = cv2.approxPolyDP(max(contours, key=cv2.contourArea), 0.6 * zoom, True)
    return [(round(x / zoom, 1), round(y / zoom, 1)) for x, y in polygon[:, 0].tolist()]


def fit_circle(
    image: Image.Image, x: float, y: float, radii: tuple[int, int]
) -> dict[str, float]:
    """The circle near (x, y) with the strongest colour edge along its whole length."""
    pixels = cv2.GaussianBlur(np.asarray(image.convert("RGB"), np.float32), (0, 0), 1.2)
    height, width = pixels.shape[:2]
    angles = np.deg2rad(np.arange(0, 360, 3))

    def ring(cx: float, cy: float, r: float) -> np.ndarray:
        xs = np.clip(np.rint(cx + r * np.cos(angles)), 0, width - 1).astype(int)
        ys = np.clip(np.rint(cy + r * np.sin(angles)), 0, height - 1).astype(int)
        return pixels[ys, xs]

    def strength(cx: float, cy: float, r: float) -> float:
        step = np.abs(ring(cx, cy, r - 2) - ring(cx, cy, r + 2)).sum(axis=1)
        return float(np.median(step) + np.minimum(step, 120).mean())

    _, cx, cy, r = max(
        (strength(x + dx, y + dy, r), x + dx, y + dy, r)
        for dx in range(-16, 17)
        for dy in range(-22, 23)
        for r in range(*radii)
    )
    return {"x": cx, "y": cy, "r": r}


def cut(image: Image.Image, mask: Image.Image, x: float, y: float, r: float) -> Image.Image:
    """The masked image, framed around the square of half-side `r` at (x, y)."""
    out = Image.new("RGBA", image.size, (30, 60, 110, 255))
    out.paste(image, (0, 0), Image.composite(mask, Image.new("L", image.size), image.split()[3]))
    box = (round(x - r), round(y - r), round(x + r), round(y + r))
    return out.crop(box).resize((230, 230), Image.Resampling.LANCZOS)


def contact_sheet(data: dict[str, dict[str, Any]], path: Path) -> None:
    """Three pictures of every entry: the old circle, the new cut-out, the tile around it."""
    ids = [*data["outlines"], *data["circles"]]
    size, columns = 236, 2
    rows = (len(ids) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * 3 * size, rows * (size + 14)), (30, 60, 110))
    draw = ImageDraw.Draw(sheet)
    for n, planet_id in enumerate(ids):
        image, x, y, r = planet_tile(planet_id)
        before = Image.new("L", image.size)
        ImageDraw.Draw(before).ellipse((x - r * 0.9, y - r * 0.9, x + r * 0.9, y + r * 0.9), 255)
        after = Image.new("L", image.size)
        circle = data["circles"].get(planet_id)
        if circle:
            cx, cy, cr = circle["x"], circle["y"], circle["r"] * 0.9
            ImageDraw.Draw(after).ellipse((cx - cr, cy - cr, cx + cr, cy + cr), 255)
        else:
            points = [(px, py) for px, py in data["outlines"][planet_id]["points"]]
            ImageDraw.Draw(after).polygon(points, 255)
            xs, ys = [p[0] for p in points], [p[1] for p in points]
            cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
            cr = max(np.hypot(px - cx, py - cy) for px, py in points)
        ox, oy = (n % columns) * 3 * size, (n // columns) * (size + 14)
        whole = Image.new("L", image.size, 255)
        sheet.paste(cut(image, before, x, y, r * 0.9), (ox, oy))
        sheet.paste(cut(image, after, cx, cy, cr), (ox + size, oy))
        sheet.paste(cut(image, whole, cx, cy, cr * 1.4), (ox + 2 * size, oy))
        draw.text((ox + 4, oy + size - 4), f"{planet_id}: before | after | tile", fill="white")
    sheet.save(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sheet", type=Path, help="also write a contact sheet to this PNG")
    args = parser.parse_args()
    old = load(OUT) if OUT.exists() else {"outlines": {}, "circles": {}}
    data: dict[str, dict[str, Any]] = {
        kind: {key: entry for key, entry in old[kind].items() if entry.get("hand")}
        for kind in ("outlines", "circles")
    }
    kept = {*data["outlines"], *data["circles"]}
    if missing := HAND_ONLY - kept:
        sys.exit(
            f"{', '.join(sorted(missing))}: drawn by hand, there is no guide to compute it from. "
            f"Put the entry back into {OUT.name} (git has it), or give it a guide in GUIDES or "
            "CIRCLES and take it out of HAND_ONLY. Nothing was written."
        )
    if unknown := kept - HAND_ONLY - GUIDES.keys() - CIRCLES.keys():
        sys.exit(
            f"{', '.join(sorted(unknown))}: a hand entry without a guide. Add it to GUIDES, "
            "CIRCLES or HAND_ONLY. Nothing was written."
        )
    for planet_id, guide in GUIDES.items():
        if planet_id not in data["outlines"]:
            image, *_ = planet_tile(planet_id)
            data["outlines"][planet_id] = {"points": trace(image, guide)}
    for planet_id, radii in CIRCLES.items():
        if planet_id not in data["circles"]:
            image, x, y, _ = planet_tile(planet_id)
            data["circles"][planet_id] = fit_circle(image, x, y, radii)
    # One planet per line: a hand correction stays readable in a diff.
    blocks = [
        f' "{kind}": {{\n'
        + ",\n".join(f'  "{key}": {json.dumps(data[kind][key])}' for key in sorted(data[kind]))
        + "\n }"
        for kind in ("outlines", "circles")
    ]
    OUT.write_text("{\n" + ",\n".join(blocks) + "\n}\n", encoding="utf-8")
    print(f"{len(data['outlines'])} outlines, {len(data['circles'])} circles -> {OUT.name}")
    if args.sheet:
        contact_sheet(data, args.sheet)
    return 0


if __name__ == "__main__":
    sys.exit(main())
