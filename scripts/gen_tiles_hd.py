"""HD (sharper) copies of the system tiles: the map tile and the planet art.

For every tile in play (sources base, pok, codex3, thunders_edge and uncharted_space
in ``assets/systems/*.json``) the script writes, from the original in ``assets/tiles/``:

- ``assets/tiles_hd/map/<stem>.webp``    at 2x, for the map;
- ``assets/tiles_hd/planet/<stem>.webp`` at 4x, only when the tile has planets.

The official tiles carry a periodic print mesh: it is removed in the Fourier
domain (not for uncharted_space, which has no such mesh), the cleaned tile is
upscaled 4x with Real-ESRGAN (model realesrgan-x4plus, a whole folder per call),
the colours are locked to the original and the map is a 50/50 mix of the full
version and the cleaned original scaled up (printed names stay natural).
Existing results are skipped, so an interrupted run continues. Every file is
written to a temporary name first and then renamed.

Usage (Pillow, NumPy and OpenCV are needed only by this script):
    uv run --with pillow --with numpy --with opencv-python-headless \
        python scripts/gen_tiles_hd.py --exe <realesrgan-ncnn-vulkan.exe> \
        [--only NAME ...] [--force]
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

try:
    from scripts.gen_tile_brightness import metric
except ModuleNotFoundError:  # run as `python scripts/gen_tiles_hd.py`
    from gen_tile_brightness import metric  # type: ignore[no-redef]

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
TILES = ASSETS / "tiles"
SYSTEMS = ASSETS / "systems"
OUT = ASSETS / "tiles_hd"
MAP_DIR = OUT / "map"
PLANET_DIR = OUT / "planet"

SOURCES = frozenset({"base", "pok", "codex3", "thunders_edge", "uncharted_space"})
UNCHARTED = "uncharted_space"
MODEL = "realesrgan-x4plus"
CHUNK = 8  # tiles per upscaler folder call; an interrupted run repeats at most one chunk
CHUNK_TIMEOUT = 600  # seconds per upscaler call; a hung call is killed and retried once

# Mesh filter (spectrum of the brightness of the central window, Hann window).
PAD = 48
MIN_FREQ, RING, PROMINENCE = 0.27, 0.03, 4.0
NOTCH_SIGMA = 0.011
MAX_PEAKS = 60
# Colour lock: sigma 6 px of the original, weighted by alpha above 250.
LOCK_SIGMA = 6.0
LOCK_ALPHA = 250
# A rim brightness move above this is reported (metric of scripts/gen_tile_brightness.py).
RIM_LIMIT = 3.0


@dataclass(frozen=True)
class Tile:
    name: str  # image file name, e.g. 01_Jord.png
    source: str
    planets: bool

    @property
    def stem(self) -> str:
        return Path(self.name).stem


def tiles_in_play() -> list[Tile]:
    """Every tile image of the sources in play, with whether it has planets."""
    found: dict[str, tuple[str, bool]] = {}
    for path in sorted(SYSTEMS.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        source, name = data.get("source"), data.get("imagePath")
        if source in SOURCES and name:
            _, planets = found.get(name, (source, False))
            found[name] = (source, planets or bool(data.get("planets")))
    return [Tile(name, source, planets) for name, (source, planets) in sorted(found.items())]


def output_paths(tile: Tile) -> list[Path]:
    paths = [MAP_DIR / f"{tile.stem}.webp"]
    if tile.planets:
        paths.append(PLANET_DIR / f"{tile.stem}.webp")
    return paths


def spectrum_peaks(gray: np.ndarray) -> list[tuple[float, float]]:
    """Mesh peaks: at least MIN_FREQ, PROMINENCE times the median of their ring."""
    height, width = gray.shape
    window = np.outer(np.hanning(height), np.hanning(width))
    spectrum = np.abs(np.fft.fft2((gray - gray.mean()) * window))
    fy, fx = np.meshgrid(np.fft.fftfreq(height), np.fft.fftfreq(width), indexing="ij")
    radius = np.hypot(fx, fy)
    prominence = np.zeros_like(spectrum)
    for low in np.arange(MIN_FREQ, 0.72, RING):
        ring = (radius >= low) & (radius < low + RING)
        if ring.any():
            prominence[ring] = spectrum[ring] / np.median(spectrum[ring])
    found: list[tuple[float, float]] = []
    while prominence.max() > PROMINENCE and len(found) < MAX_PEAKS:
        y, x = np.unravel_index(prominence.argmax(), prominence.shape)
        peak = (float(fx[y, x]), float(fy[y, x]))
        found.append(peak)
        for sign in (1, -1):
            prominence[np.hypot(fx - sign * peak[0], fy - sign * peak[1]) < NOTCH_SIGMA] = 0
    return found


def remove_mesh(rgb: np.ndarray, alpha: np.ndarray) -> tuple[np.ndarray, int]:
    """RGB of the tile with the periodic mesh notched out of its spectrum; alpha untouched."""
    height, width = alpha.shape
    hole = cv2.dilate((alpha < 250).astype(np.uint8), np.ones((3, 3), np.uint8))
    filled = cv2.inpaint(rgb, hole, 3, cv2.INPAINT_TELEA)
    big = cv2.copyMakeBorder(filled, PAD, PAD, PAD, PAD, cv2.BORDER_REFLECT).astype(float)
    gray = cv2.cvtColor(filled, cv2.COLOR_RGB2GRAY).astype(float)
    peaks = spectrum_peaks(
        gray[int(height * 0.13) : int(height * 0.87), int(width * 0.26) : int(width * 0.74)]
    )
    fy, fx = np.meshgrid(np.fft.fftfreq(big.shape[0]), np.fft.fftfreq(big.shape[1]), indexing="ij")
    keep = np.ones(fx.shape)
    for px, py in peaks:
        for sign in (1, -1):
            # Frequencies wrap around at 0.5.
            dx = (fx - sign * px + 0.5) % 1 - 0.5
            dy = (fy - sign * py + 0.5) % 1 - 0.5
            keep *= 1 - np.exp(-(dx**2 + dy**2) / (2 * NOTCH_SIGMA**2))
    channels = [np.fft.ifft2(np.fft.fft2(big[..., c]) * keep).real for c in range(3)]
    out = np.clip(np.stack(channels, -1)[PAD : PAD + height, PAD : PAD + width], 0, 255)
    return out.round().astype(np.uint8), len(peaks)


def colour_lock(rgb: np.ndarray, reference: np.ndarray) -> np.ndarray:
    """Lock an upscaled RGB float image to the colours of the original-size RGBA reference."""
    height, width = reference.shape[:2]
    small: np.ndarray = cv2.resize(rgb, (width, height), interpolation=cv2.INTER_AREA)
    weight = (reference[..., 3] > LOCK_ALPHA).astype(np.float32)
    spread = np.maximum(cv2.GaussianBlur(weight, (0, 0), LOCK_SIGMA), 1e-6)
    diff = reference[..., :3].astype(np.float32) - small.astype(np.float32)
    blurred = np.stack(
        [cv2.GaussianBlur(diff[..., c] * weight, (0, 0), LOCK_SIGMA) / spread for c in range(3)],
        axis=-1,
    )
    added: np.ndarray = cv2.resize(
        blurred, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_LANCZOS4
    )
    locked: np.ndarray = np.clip(rgb.astype(np.float32) + added, 0, 255)
    return locked


def upscale_once(exe: Path, inputs: Path, outputs: Path) -> bool:
    """One upscaler call on a folder; False when it hit the time limit."""
    command = [
        str(exe), "-i", str(inputs), "-o", str(outputs), "-n", MODEL, "-s", "4", "-f", "png",
    ]  # fmt: skip
    try:
        done = subprocess.run(
            command, capture_output=True, text=True, check=False, timeout=CHUNK_TIMEOUT
        )
    except subprocess.TimeoutExpired:
        return False
    if done.returncode != 0:
        raise RuntimeError(f"realesrgan failed ({done.returncode}): {done.stderr.strip()[-1500:]}")
    return True


def upscale(exe: Path, inputs: Path, outputs: Path) -> bool:
    """Upscale 4x every PNG in the input folder with the model; one call per folder.

    A call that hits the time limit is killed and retried once; False means the chunk is skipped.
    """
    for attempt in (1, 2):
        if upscale_once(exe, inputs, outputs):
            return True
        for stale in outputs.iterdir():
            stale.unlink()
        print(f"  ! upscaler timed out after {CHUNK_TIMEOUT}s (attempt {attempt}/2)", flush=True)
    return False


def save_webp(image: Image.Image, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    image.save(tmp, format="WEBP", quality=95, method=6)
    os.replace(tmp, path)


def fmt_duration(seconds: float) -> str:
    minutes, rest = divmod(int(round(seconds)), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h{minutes:02d}m" if hours else f"{minutes}m{rest:02d}s"


def write_tile(
    tile: Tile,
    original: Image.Image,
    base_rgb: np.ndarray,
    raw: Image.Image,
) -> tuple[float, list[str]]:
    """Colour-lock the upscaled tile and write its map (and planet) files."""
    started = time.perf_counter()
    warnings: list[str] = []
    height, width = base_rgb.shape[:2]
    base = np.asarray(original.convert("RGBA"))
    base4: np.ndarray = cv2.resize(
        base_rgb, (width * 4, height * 4), interpolation=cv2.INTER_LANCZOS4
    )

    raw_arr = np.asarray(raw.convert("RGBA"))
    if raw_arr.shape[:2] != (height * 4, width * 4):
        raise RuntimeError(f"{tile.stem}: upscaler gave {raw_arr.shape[1]}x{raw_arr.shape[0]},"
                           f" expected {width * 4}x{height * 4}")
    alpha4 = raw_arr[..., 3].astype(np.uint8)
    full4 = colour_lock(raw_arr[..., :3], base)  # full version, colours locked
    full4_u8 = full4.round().astype(np.uint8)

    def webp(rgb: np.ndarray, alpha: np.ndarray, path: Path) -> Image.Image:
        image = Image.fromarray(np.dstack([rgb.round().astype(np.uint8), alpha]), "RGBA")
        save_webp(image, path)
        return Image.open(path).convert("RGBA")  # measure the file that is delivered

    products: list[tuple[str, Image.Image]] = []
    if tile.planets:
        planet = webp(full4_u8, alpha4, PLANET_DIR / f"{tile.stem}.webp")
        products.append(("planet", planet))

    # Map: 50/50 mix of the full version and the cleaned original scaled up, at 2x.
    mixed4 = 0.5 * full4 + 0.5 * base4.astype(np.float32)
    small2: np.ndarray = cv2.resize(
        mixed4, (width * 2, height * 2), interpolation=cv2.INTER_AREA
    )
    alpha2: np.ndarray = cv2.resize(
        alpha4, (width * 2, height * 2), interpolation=cv2.INTER_AREA
    )
    map2 = colour_lock(small2, base)
    map_image = webp(map2, alpha2, MAP_DIR / f"{tile.stem}.webp")
    products.append(("map", map_image))

    before = metric(original)
    for kind, image in products:
        if before is None:
            continue
        down = image.resize(original.size, Image.Resampling.BOX)
        after = metric(down)
        if after is not None:
            move = (after / before - 1) * 100
            if abs(move) > RIM_LIMIT:
                warnings.append(f"{tile.stem}: {kind} rim brightness moved {move:+.1f}%")
    return time.perf_counter() - started, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exe", required=True, type=Path, help="realesrgan-ncnn-vulkan executable")
    parser.add_argument(
        "--only", nargs="+", metavar="NAME", help="only these tiles (stem or file name)"
    )
    parser.add_argument("--force", action="store_true", help="rebuild files that already exist")
    args = parser.parse_args()

    exe = args.exe.resolve()
    if not exe.is_file():
        sys.exit(f"{exe}: no such executable")
    tiles = tiles_in_play()
    if args.only:
        wanted = {Path(name).stem for name in args.only}
        unknown = wanted - {tile.stem for tile in tiles}
        if unknown:
            sys.exit(f"not a tile in play: {', '.join(sorted(unknown))}")
        tiles = [tile for tile in tiles if tile.stem in wanted]
    pending = [
        tile
        for tile in tiles
        if args.force or not all(path.exists() for path in output_paths(tile))
    ]
    print(
        f"{len(tiles)} tiles, {len(tiles) - len(pending)} already done, {len(pending)} to make",
        flush=True,
    )

    warnings = 0
    skipped: list[str] = []
    started = time.perf_counter()
    processed = 0
    for offset in range(0, len(pending), CHUNK):
        chunk = pending[offset : offset + CHUNK]
        with tempfile.TemporaryDirectory(prefix="gen_tiles_hd_") as tmp:
            in_dir, out_dir = Path(tmp) / "in", Path(tmp) / "out"
            in_dir.mkdir()
            out_dir.mkdir()
            prepared: dict[str, tuple[Image.Image, np.ndarray, int]] = {}
            ready: list[Tile] = []
            for tile in chunk:
                try:
                    rgba = np.asarray(Image.open(TILES / tile.name).convert("RGBA"))
                    original_rgb, alpha = rgba[..., :3], rgba[..., 3]
                    if tile.source == UNCHARTED:
                        base_rgb, peaks = original_rgb.copy(), 0
                    else:
                        base_rgb, peaks = remove_mesh(original_rgb, alpha)
                    prepared[tile.stem] = (Image.fromarray(rgba, "RGBA"), base_rgb, peaks)
                    cleaned = Image.fromarray(np.dstack([base_rgb, alpha]), "RGBA")
                    cleaned.save(in_dir / f"{tile.stem}.png")
                    ready.append(tile)
                except Exception as exc:
                    skipped.append(tile.stem)
                    print(f"! SKIPPED {tile.stem}: {exc}", flush=True)
            if not ready:
                continue

            ups_started = time.perf_counter()
            try:
                upscaled = upscale(exe, in_dir, out_dir)
            except Exception as exc:
                for tile in ready:
                    skipped.append(tile.stem)
                    print(f"! SKIPPED {tile.stem}: {exc}", flush=True)
                continue
            if not upscaled:
                for tile in ready:
                    skipped.append(tile.stem)
                print(
                    f"! SKIPPED chunk after two timeouts: {' '.join(t.stem for t in ready)}",
                    flush=True,
                )
                continue
            up_seconds = time.perf_counter() - ups_started

            for tile in ready:
                try:
                    upscaled_path = out_dir / f"{tile.stem}.png"
                    if not upscaled_path.exists():
                        raise RuntimeError("upscaler wrote no output")
                    original, base_rgb, peaks = prepared[tile.stem]
                    raw = Image.open(upscaled_path).convert("RGBA")
                    seconds, tile_warnings = write_tile(tile, original, base_rgb, raw)
                except Exception as exc:
                    skipped.append(tile.stem)
                    print(f"! SKIPPED {tile.stem}: {exc}", flush=True)
                    continue
                warnings += len(tile_warnings)
                processed += 1
                elapsed = time.perf_counter() - started
                average = elapsed / processed
                left = average * (len(pending) - processed)
                print(
                    f"[{processed}/{len(pending)}] {tile.stem} source={tile.source}"
                    f" planets={int(tile.planets)} peaks={peaks}"
                    f" up={up_seconds / len(ready):.1f}s post={seconds:.1f}s"
                    f" eta={fmt_duration(left)}",
                    flush=True,
                )
                for warning in tile_warnings:
                    print(f"  ! {warning}", flush=True)

    print(f"done: {processed} tiles in {fmt_duration(time.perf_counter() - started)},"
          f" {warnings} warnings, {len(skipped)} skipped", flush=True)
    if skipped:
        print(f"! SKIPPED tiles (run again to retry): {' '.join(skipped)}", flush=True)
    return 1 if skipped else 0


if __name__ == "__main__":
    sys.exit(main())
