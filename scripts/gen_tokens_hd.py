"""HD (sharper) copies of the tokens, markers and attachments.

For the files of the T-0948 inventory (tokens, blocked wormholes, attachments,
command tokens, fleet tokens, control markers, the expedition board and the
planet trait combinations) the script writes, from the original in ``assets/``:

- ``assets/tokens_hd/<folder>/<stem>.webp`` at 4x;
- ``frontend/src/shared/assets/tokenSizes.generated.ts``, the size in px of every
  original that has an HD copy: the interface draws the copy at that size.

Tokens carry a transparent edge, so the pipeline differs from the tiles:

- the transparent area is filled with the colour of the nearest opaque pixel
  before the upscale (the upscaler would otherwise bleed black or white into
  the edge);
- a token with a print mesh (``has_mesh`` measures it) loses the mesh first,
  which the upscaler would otherwise draw as brick lines;
- the colour is upscaled 4x with Real-ESRGAN (realesrgan-x4plus) and locked to
  the original colours (``gen_tiles_hd.colour_lock``), then once more at a fine
  radius, because the thin white frames took a tint from the coarse lock;
- the alpha channel is upscaled separately and smoothed, so the edge keeps its
  shape and has no steps;
- the globe of a token planet comes from a larger picture of the same planet
  (``GLOBES``), because the upscaler invents scratches in clouds; frame and
  letters come from the upscaled token, mixed with the plain enlargement;
- the trait combinations are not upscaled but composed again from the large trait
  icons (``COMBOS``), in the arrangement of the original;
- the output box is always exactly 4x the original.

Existing results are skipped, so an interrupted run continues. Every file is
written to a temporary name first and then renamed. The process and its
upscaler children run at BelowNormal priority; every upscaler call has a time
limit (``gen_tiles_hd.upscale``, 600 s per chunk, retried once).

Usage (Pillow, NumPy and OpenCV are needed only by this script):
    uv run --with pillow --with numpy --with opencv-python-headless \
        python scripts/gen_tokens_hd.py --exe <realesrgan-ncnn-vulkan.exe> \
        [--only NAME ...] [--force]
"""

from __future__ import annotations

import argparse
import ctypes
import os
import re
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from gen_tiles_hd import colour_lock, fmt_duration, remove_mesh, save_webp, upscale  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
OUT = ASSETS / "tokens_hd"
SIZES = ROOT / "frontend" / "src" / "shared" / "assets" / "tokenSizes.generated.ts"

SCALE = 4
CHUNK = 32  # files per upscaler folder call; an interrupted run repeats at most one chunk
# Pixels with alpha at most this are transparent for the fill; their RGB may be junk.
FILL_ALPHA = 8
# Colour move limit (percent) for the warning line.
RIM_LIMIT = 3.0
# Print mesh: a peak on a spectrum axis of at least MESH_PEAK times the median, with texture on
# at least MESH_COVER of the surface. Drawn art has smooth areas; the filter would eat its lines.
MESH_PEAK, MESH_COVER, MESH_MIN_SIDE = 18.0, 0.95, 75
# Left out: copies, tests and sources of other files, which no game draws, and the large DMZ
# token, whose file (384 px) is larger than it is ever drawn (120 px, 260 at 200%).
UNUSED = re.compile(r" copy$|_test$|_source$|dummy$|^token_dmz_large$")
# Share of the upscaled colour, the rest is the plain enlargement; 1.0 unless named here.
# Milder where the model bends small letters or draws hairs into clouds and fur.
MIX = {
    **{f"token_brokenplanet{number}": 0.5 for number in range(1, 7)},
    "token_custc1": 0.5,
    "token_custodianvp": 0.4,
    "token_freepeople": 0.5,
    "token_illusion": 0.4,
    "token_phantasm": 0.4,
}
# No HD file, the original stays: letters too small to read become other letters.
LEFT_OUT = frozenset(
    {
        "token_br_tradestation",
        "token_custvpc1",
        "token_theodisi_lethara",
        "token_theodisi_skarnath",
    }
)
# Named by no data file and no code (checked 2026-12-25), so nothing draws them.
UNNAMED = frozenset(
    {
        "attachment_arcane_shield",
        "attachment_facilityembassy",
        "attachment_orbital_shipyard",
        "pc_attribute_combo_CHI_big",
        "token_asteroids_zelian",
        "token_crimsoncreussalpha",
        "token_crimsoncreussbeta",
        "token_crimsoncreussgamma",
        "token_custom_eronous_whalpha",
        "token_custom_eronous_whbeta",
        "token_custom_eronous_whno",
        "token_dmz",
        "token_frontier_cpti",
        "token_gedustation",
        "token_gg_hallucination_hidden",
        "token_mirage100",
        "token_mustache",
        "token_planetaryShieldBubble",
        "token_planetaryShield_orange",
        "token_sigma_lambda",
        "token_sigma_palace_emperors",
        "token_theodisi_fragmentumblue",
        "token_theodisi_fragmentumgray",
        "token_theodisi_fragmentumgreen",
        "token_theodisi_fragmentumred",
        "token_theodisi_worlddestroyed",
        "token_whepsilon",
        "token_wheta",
        "token_whkappa",
        "token_whzeta",
        "token_worlddestroyed_frac",
        "token_worlddestroyed_old",
        "token_worlddestroyed_riftset",
    }
)
# The user accepted this file as made without the mesh filter (2026-12-25).
KEEP_MESH = frozenset({"token_ingress"})
# Fine colour lock: radius in px of the original, and rounds.
FINE_SIGMA, FINE_ROUNDS = 1.0, 3
# Alpha smoothing in px of the original.
EDGE_SIGMA = 0.6
# A cut edge (alpha range of at least CUT_RANGE within 3x3 px) is made steeper again; a glow is not.
CUT_RANGE, CUT_GAIN = 200, 2.0

GROUPS = (
    "tokens/token_*.png",
    "tokens/agenda_wormhole_blocked*.png",
    "tokens/agenda_articles_of_war_*.png",
    "tokens/agenda_publicize_weapon_schematics_*.png",
    "attachment_token/*.png",
    "command_token/command_*.png",
    "command_token/fleet_*.png",
    "command_token/control_*.png",
    "general/Expeditions.png",
    "planet_cards/pc_attribute_combo_*.png",
    "extra/marker_valefar?.png",
    "decals/DimensionalTear.png",
)
BELOW_NORMAL_PRIORITY_CLASS = 0x00004000


@dataclass(frozen=True)
class Globe:
    """A larger picture of the planet on a token; the place is measured on the original token."""

    picture: str
    centre: tuple[float, float]
    diameter: float
    mix: float = 0.5  # MIX of the frame and the letters
    warp: bool = False  # same view, other curvature: a small smooth warp follows the fit


GLOBES = {
    "token_mirage": Globe("stickers/planets/Mirage.png", (69.95, 58.05), 104.06, mix=0.25),
    "token_avernus": Globe("emojis/planets/te/Avernus.png", (91.8, 67.3), 117.0, warp=True),
    "token_thundersedge": Globe("emojis/planets/te/ThundersEdge.png", (89.26, 76.42), 136.43),
}


# Trait combinations: large icon and its box (x, y, width, height) in px of the original,
# bottom first; the boxes are fitted to the original by the smallest difference.
COMBOS: dict[str, list[tuple[str, tuple[float, float, float, float]]]] = {
    "pc_attribute_combo_CH": [
        ("Hazardous", (1.06, 14.12, 31.69, 28.06)),
        ("Cultural", (10.0, 0.0, 36.0, 34.0)),
    ],
    "pc_attribute_combo_CHI": [
        ("Hazardous", (9.44, 0.38, 25.19, 22.88)),
        ("Cultural", (0.0, 13.5, 25.0, 24.0)),
        ("Industrial", (22.38, 14.44, 22.88, 23.0)),
    ],
    "pc_attribute_combo_CI": [
        ("Industrial", (1.0, 6.0, 32.0, 32.0)),
        ("Cultural", (10.0, 0.0, 36.0, 34.0)),
    ],
    "pc_attribute_combo_HI": [
        ("Industrial", (1.0, 2.0, 32.0, 32.0)),
        ("Hazardous", (14.44, 1.06, 31.19, 28.12)),
    ],
}


def token_files() -> list[Path]:
    """Every file of the ticket inventory, sorted by its path under assets/."""
    found: dict[str, Path] = {}
    for pattern in GROUPS:
        for path in sorted(ASSETS.glob(pattern)):
            if (
                path.is_file()
                and not UNUSED.search(path.stem)
                and path.stem not in LEFT_OUT | UNNAMED
            ):
                found[path.relative_to(ASSETS).as_posix()] = path
    return [found[key] for key in sorted(found)]


def output_path(source: Path) -> Path:
    return OUT / source.relative_to(ASSETS).with_suffix(".webp")


def set_below_normal() -> None:
    """Lower this process (and with it the upscaler children) to BelowNormal."""
    if sys.platform == "win32":
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        kernel32.SetPriorityClass.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        kernel32.SetPriorityClass.restype = ctypes.c_int
        if not kernel32.SetPriorityClass(
            kernel32.GetCurrentProcess(), BELOW_NORMAL_PRIORITY_CLASS
        ):
            raise ctypes.WinError(ctypes.get_last_error())
    else:
        try:
            os.nice(10)
        except (AttributeError, PermissionError):
            pass


def fill_transparent(rgb: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """Replace transparent RGB with the colour of the nearest visible pixel."""
    known = alpha > FILL_ALPHA
    if known.all() or not known.any():
        return rgb.copy()
    source = np.where(known, 0, 255).astype(np.uint8)
    _, labels = cv2.distanceTransformWithLabels(
        source, cv2.DIST_L2, 3, labelType=cv2.DIST_LABEL_PIXEL
    )
    lut = np.zeros((int(labels.max()) + 1, 3), dtype=np.uint8)
    lut[labels[known]] = rgb[known]
    filled: np.ndarray = lut[labels]
    return filled


def has_mesh(rgb: np.ndarray, alpha: np.ndarray) -> bool:
    """True for a scan with a print mesh over its whole surface."""
    height, width = alpha.shape
    inner = cv2.erode((alpha > 250).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
    if min(height, width) < MESH_MIN_SIDE or inner.sum() < 500:
        return False
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    fine = gray - cv2.GaussianBlur(gray, (0, 0), 1.5)
    if (cv2.GaussianBlur(np.abs(fine), (0, 0), 2)[inner] > 1.0).mean() < MESH_COVER:
        return False
    # Even contrast, so that single strong lines do not count more than a pattern everywhere.
    even = np.clip(fine / (cv2.GaussianBlur(np.abs(fine), (0, 0), 4) + 2), -2, 2) * inner
    even = even[int(height * 0.1) : int(height * 0.9), int(width * 0.1) : int(width * 0.9)]
    window = np.outer(np.hanning(even.shape[0]), np.hanning(even.shape[1]))
    size = 256
    spectrum = np.abs(np.fft.fft2((even - even.mean()) * window, (size, size)))
    fy, fx = np.meshgrid(np.fft.fftfreq(size), np.fft.fftfreq(size), indexing="ij")
    band = np.hypot(fx, fy) >= 0.265
    angle = np.degrees(np.arctan2(np.abs(fy), np.abs(fx)))
    axes = band & ((angle <= 12) | (angle >= 78))
    return bool(spectrum[axes].max() >= MESH_PEAK * np.median(spectrum[band]))


def put_globe(
    globe: Globe, original: np.ndarray, colour4: np.ndarray
) -> tuple[np.ndarray, float]:
    """The larger picture in the disc of the token: (colour at 4x, correlation)."""
    height, width = original.shape[:2]
    picture = np.asarray(Image.open(ASSETS / globe.picture).convert("RGBA")).astype(np.float32)
    middle = (picture.shape[0] - 1) / 2
    yy, xx = np.mgrid[: height * SCALE, : width * SCALE].astype(np.float32)
    x = (xx - 1.5) / SCALE - globe.centre[0]
    y = (yy - 1.5) / SCALE - globe.centre[1]
    per_px = picture.shape[0] / globe.diameter
    if per_px > SCALE:
        picture = cv2.GaussianBlur(picture, (0, 0), 0.45 * per_px / SCALE)

    def sample(dx: np.ndarray, dy: np.ndarray) -> np.ndarray:
        found: np.ndarray = cv2.remap(
            picture[..., :3],
            ((x + dx) * per_px + middle).astype(np.float32),
            ((y + dy) * per_px + middle).astype(np.float32),
            cv2.INTER_CUBIC,
            borderMode=cv2.BORDER_REPLICATE,
        )
        return np.clip(found, 0, 255)

    radius = np.hypot(x, y) / (globe.diameter / 2)
    flat = np.zeros_like(x)
    placed = sample(flat, flat)
    token = original[..., :3].astype(np.float32)

    def small(image: np.ndarray) -> np.ndarray:
        shrunk: np.ndarray = cv2.resize(image, (width, height), interpolation=cv2.INTER_AREA)
        return shrunk

    if globe.warp:
        token4 = cv2.resize(token, placed.shape[1::-1], interpolation=cv2.INTER_CUBIC)

        def gray(image: np.ndarray) -> np.ndarray:
            level = cv2.GaussianBlur(image.mean(axis=-1), (0, 0), 1.2 * SCALE)
            level = level - cv2.GaussianBlur(level, (0, 0), 10 * SCALE)
            return np.clip(level * 2 + 128, 0, 255).astype(np.uint8)

        flow = cv2.calcOpticalFlowFarneback(
            gray(token4), gray(placed), None, 0.5, 4, 81, 10, 7, 1.5, 0
        )
        taper = np.clip((0.95 - radius) / 0.25, 0, 1)
        flow = cv2.GaussianBlur(flow * taper[..., None], (0, 0), 5 * SCALE) / SCALE
        placed = sample(flow[..., 0], flow[..., 1])

    inside = small((radius < 0.97).astype(np.float32)) > 0.99
    # Symbols and plates that lie on the globe: where the token differs from the picture,
    # joined to the rim.
    reference = np.dstack([original[..., :3], np.where(inside, 255, 0).astype(np.uint8)])
    locked = colour_lock(placed, reference)
    differs = cv2.GaussianBlur(np.abs(small(locked) - token).max(axis=-1), (0, 0), 1.0)
    limit = 3.0 * float(np.median(differs[inside]))
    marked = ((differs > max(limit, 28.0)) & inside).astype(np.uint8)
    marked = cv2.morphologyEx(marked, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    outer = inside & (small(radius) > 0.88)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(marked, connectivity=8)
    covered = np.zeros_like(marked)
    for label in range(1, count):
        blob = labels == label
        if stats[label, cv2.CC_STAT_AREA] >= 25 and (blob & outer).any():
            covered[blob] = 1
    covered = cv2.dilate(covered, np.ones((3, 3), np.uint8), iterations=2)
    free = inside & (covered == 0)
    locked = colour_lock(
        placed, np.dstack([original[..., :3], np.where(free, 255, 0).astype(np.uint8)])
    )
    keep = cv2.resize(
        1 - covered.astype(np.float32), placed.shape[1::-1], interpolation=cv2.INTER_LINEAR
    )
    keep = cv2.GaussianBlur(keep, (0, 0), 0.5 * SCALE)
    mask = np.clip((0.985 - radius) / 0.05, 0, 1) * keep
    fine_a, fine_b = (
        (image - cv2.GaussianBlur(image, (0, 0), 6))[free] for image in (token, small(locked))
    )
    match = float((fine_a * fine_b).sum() / np.sqrt((fine_a**2).sum() * (fine_b**2).sum()))
    joined: np.ndarray = colour4 + (locked - colour4) * mask[..., None]
    return joined, match


def upscale_alpha(alpha: np.ndarray, width: int, height: int) -> np.ndarray:
    """Alpha at 4x: cubic interpolation, a blur against the pixel steps, cut edges steep again."""
    resized = cv2.resize(
        alpha.astype(np.float32),
        (width * SCALE, height * SCALE),
        interpolation=cv2.INTER_CUBIC,
    )
    smooth = cv2.GaussianBlur(
        np.clip(resized, 0, 255), (0, 0), EDGE_SIGMA * SCALE, borderType=cv2.BORDER_REPLICATE
    )
    top = max(int(alpha.max()), 1)  # a half-transparent marker has a cut edge too
    steep = np.clip((smooth - top / 2) * CUT_GAIN + top / 2, 0, top)
    near = np.ones((3, 3), np.uint8)
    cut = (cv2.dilate(alpha, near).astype(int) - cv2.erode(alpha, near)) >= CUT_RANGE * top / 255
    weight = cv2.resize(
        cv2.dilate(cut.astype(np.float32), near),
        (width * SCALE, height * SCALE),
        interpolation=cv2.INTER_LINEAR,
    )
    mixed = smooth + (steep - smooth) * weight
    return np.clip(np.rint(mixed), 0, 255).astype(np.uint8)


def fine_lock(rgb: np.ndarray, reference: np.ndarray) -> np.ndarray:
    """Bring the colours back to the original at a radius of about one pixel."""
    height, width = reference.shape[:2]
    locked = rgb.astype(np.float32)
    for _ in range(FINE_ROUNDS):
        small = cv2.resize(locked, (width, height), interpolation=cv2.INTER_AREA)
        diff = cv2.GaussianBlur(reference.astype(np.float32) - small, (0, 0), FINE_SIGMA)
        added = cv2.resize(
            diff, (width * SCALE, height * SCALE), interpolation=cv2.INTER_CUBIC
        )
        locked = np.clip(locked + added, 0, 255)
    return locked


def colour_moves(
    original: np.ndarray, delivered: np.ndarray
) -> tuple[float | None, float | None]:
    """Relative RGB move (percent) of the opaque mean and the soft edge colour."""
    height, width = original.shape[:2]
    if delivered.shape[:2] != (height * SCALE, width * SCALE):
        return None, None
    delivered_alpha = delivered[..., 3].astype(np.float64)
    premultiplied = delivered[..., :3].astype(np.float64) * (
        delivered_alpha[..., None] / 255.0
    )
    small_premultiplied = cv2.resize(
        premultiplied, (width, height), interpolation=cv2.INTER_AREA
    )
    small_alpha = (
        cv2.resize(delivered_alpha, (width, height), interpolation=cv2.INTER_AREA) / 255.0
    )
    new_rgb = small_premultiplied / np.maximum(small_alpha[..., None], 1e-9)

    original_alpha = original[..., 3].astype(np.float64)
    base_rgb = original[..., :3].astype(np.float64)

    def shift(mask: np.ndarray) -> float | None:
        if int(mask.sum()) < 8:
            return None
        weight = original_alpha[mask]
        total = float(weight.sum())
        if total <= 0:
            return None
        old = (base_rgb[mask] * weight[:, None]).sum(axis=0) / total
        new = (new_rgb[mask] * weight[:, None]).sum(axis=0) / total
        return float(np.linalg.norm(new - old) / max(float(np.linalg.norm(old)), 1.0) * 100.0)

    mean_move = shift(original_alpha > 250)
    edge_move = shift((original_alpha > FILL_ALPHA) & (original_alpha <= 250))
    return mean_move, edge_move


def compose_combo(stem: str, size: tuple[int, int]) -> Image.Image:
    """A trait combination at 4x from the large icons, in the arrangement of the original."""
    width, height = size[0] * SCALE, size[1] * SCALE
    out = np.zeros((height, width, 4), np.float32)  # premultiplied
    for name, (x, y, box_width, box_height) in COMBOS[stem]:
        icon = np.asarray(Image.open(ASSETS / f"general/{name}.png").convert("RGBA"))
        layer = icon.astype(np.float32)
        layer[..., :3] *= layer[..., 3:] / 255
        sx = box_width * SCALE / icon.shape[1]
        sy = box_height * SCALE / icon.shape[0]
        layer = cv2.GaussianBlur(layer, (0, 0), 0.42 / sx)  # the icons are made smaller
        place = np.array(
            [
                [sx, 0, x * SCALE + sx / 2 - 0.5],
                [0, sy, y * SCALE + sy / 2 - 0.5],
            ],
            np.float32,
        )
        layer = cv2.warpAffine(layer, place, (width, height), flags=cv2.INTER_LINEAR)
        out = layer + out * (1 - layer[..., 3:] / 255)
    out[..., :3] *= 255 / np.maximum(out[..., 3:], 1e-3)
    return Image.fromarray(np.clip(np.rint(out), 0, 255).astype(np.uint8), "RGBA")


def write_sizes() -> None:
    """The original size of every token that has an HD copy, for the interface."""
    lines = []
    for source in token_files():
        if output_path(source).exists():
            with Image.open(source) as image:
                key = source.relative_to(ASSETS).with_suffix("").as_posix()
                lines.append(f'  "{key}": [{image.width}, {image.height}],\n')
    SIZES.write_text(
        "/** Generated by scripts/gen_tokens_hd.py - do not edit. */\n\n"
        "/** Size in px of the original of every file in `assets/tokens_hd/`, by its path without"
        " the extension. */\n"
        "export const TOKEN_SIZES: Readonly<Record<string, readonly [number, number]>>"
        " = {\n" + "".join(lines) + "};\n",
        encoding="utf-8",
        newline="\n",
    )


def write_token(
    source: Path,
    original: np.ndarray,
    prepared: np.ndarray,
    raw: np.ndarray,
) -> tuple[float, list[str]]:
    """Colour-lock the upscaled colour and combine it with the upscaled alpha."""
    started = time.perf_counter()
    warnings: list[str] = []
    height, width = original.shape[:2]
    if raw.shape[:2] != (height * SCALE, width * SCALE):
        raise RuntimeError(
            f"{source.stem}: upscaler gave {raw.shape[1]}x{raw.shape[0]},"
            f" expected {width * SCALE}x{height * SCALE}"
        )

    alpha = original[..., 3]
    reference = np.dstack([prepared, np.where(alpha > FILL_ALPHA, 255, 0).astype(np.uint8)])
    locked = fine_lock(colour_lock(raw, reference), prepared)
    globe = GLOBES.get(source.stem)
    share = globe.mix if globe else MIX.get(source.stem, 1.0)
    if share < 1.0:
        plain = cv2.resize(
            prepared.astype(np.float32),
            (width * SCALE, height * SCALE),
            interpolation=cv2.INTER_CUBIC,
        )
        locked = locked * share + np.clip(plain, 0, 255) * (1 - share)
    if globe:
        locked, match = put_globe(globe, original, locked)
        print(f"  globe from {globe.picture}, correlation {match:.2f}", flush=True)
    colour4 = np.clip(np.rint(locked), 0, 255).astype(np.uint8)
    alpha4 = upscale_alpha(alpha, width, height)
    image = Image.fromarray(np.dstack([colour4, alpha4]), "RGBA")
    path = output_path(source)
    save_webp(image, path)
    delivered = np.asarray(Image.open(path).convert("RGBA"))  # measure the file delivered

    mean_move, edge_move = colour_moves(original, delivered)
    for label, value in (("mean colour", mean_move), ("edge colour", edge_move)):
        if value is not None and value > RIM_LIMIT:
            warnings.append(f"{source.relative_to(ASSETS).as_posix()}: {label} moved {value:+.1f}%")
    return time.perf_counter() - started, warnings


def only_names(source: Path) -> set[str]:
    """The names by which ``--only`` finds a file."""
    return {source.name, source.stem, source.relative_to(ASSETS).with_suffix("").as_posix()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path, help="realesrgan-ncnn-vulkan executable")
    parser.add_argument(
        "--only", nargs="+", metavar="NAME", help="only these files (stem or file name)"
    )
    parser.add_argument("--force", action="store_true", help="rebuild files that already exist")
    args = parser.parse_args()

    exe = args.exe.resolve()
    if not exe.is_file():
        sys.exit(f"{exe}: no such executable")
    sources = token_files()
    if args.only:
        wanted = set(args.only)
        unknown = wanted.difference(*map(only_names, sources))
        if unknown:
            sys.exit(f"not a token file: {', '.join(sorted(unknown))}")
        sources = [source for source in sources if only_names(source) & wanted]
    pending = [
        source for source in sources if args.force or not output_path(source).exists()
    ]
    print(
        f"{len(sources)} files, {len(sources) - len(pending)} already done, {len(pending)} to make",
        flush=True,
    )
    for source in [source for source in pending if source.stem in COMBOS]:
        with Image.open(source) as image:
            save_webp(compose_combo(source.stem, image.size), output_path(source))
        pending.remove(source)
        print(f"  composed: {source.stem}", flush=True)
    if not pending:
        write_sizes()
        return 0

    set_below_normal()
    warnings = 0
    skipped: list[str] = []
    started = time.perf_counter()
    processed = 0
    for offset in range(0, len(pending), CHUNK):
        chunk = pending[offset : offset + CHUNK]
        with tempfile.TemporaryDirectory(prefix="gen_tokens_hd_") as tmp:
            in_dir, out_dir = Path(tmp) / "in", Path(tmp) / "out"
            in_dir.mkdir()
            out_dir.mkdir()
            prepared: dict[str, tuple[Path, np.ndarray, np.ndarray]] = {}
            for index, source in enumerate(chunk):
                original = np.asarray(Image.open(source).convert("RGBA"))
                rgb = fill_transparent(original[..., :3], original[..., 3])
                if source.stem not in KEEP_MESH and has_mesh(rgb, original[..., 3]):
                    print(f"  print mesh removed: {source.stem}", flush=True)
                    rgb, _ = remove_mesh(rgb, np.full(rgb.shape[:2], 255, np.uint8))
                name = f"{index:03d}.png"
                Image.fromarray(rgb, "RGB").save(in_dir / name)
                prepared[name] = (source, original, rgb)

            ups_started = time.perf_counter()
            if not upscale(exe, in_dir, out_dir):
                skipped.extend(source.stem for source in chunk)
                print(
                    f"! SKIPPED chunk after two timeouts: {' '.join(t.stem for t in chunk)}",
                    flush=True,
                )
                continue
            up_seconds = time.perf_counter() - ups_started

            for name, (source, original, rgb) in prepared.items():
                if not (out_dir / name).exists():
                    raise RuntimeError(f"{source.stem}: upscaler wrote no output")
                raw = np.asarray(Image.open(out_dir / name).convert("RGB"))
                seconds, token_warnings = write_token(source, original, rgb, raw)
                warnings += len(token_warnings)
                processed += 1
                elapsed = time.perf_counter() - started
                average = elapsed / processed
                left = average * (len(pending) - processed)
                print(
                    f"[{processed}/{len(pending)}] {source.relative_to(ASSETS).as_posix()}"
                    f" {original.shape[1]}x{original.shape[0]} ->"
                    f" {original.shape[1] * SCALE}x{original.shape[0] * SCALE}"
                    f" up={up_seconds / len(chunk):.1f}s post={seconds:.1f}s"
                    f" eta={fmt_duration(left)}",
                    flush=True,
                )
                for warning in token_warnings:
                    print(f"  ! {warning}", flush=True)

    write_sizes()
    print(
        f"done: {processed} files in {fmt_duration(time.perf_counter() - started)},"
        f" {warnings} warnings, {len(skipped)} skipped",
        flush=True,
    )
    if skipped:
        print(f"! SKIPPED files (run again to retry): {' '.join(skipped)}", flush=True)
    return 1 if skipped else 0


if __name__ == "__main__":
    sys.exit(main())
