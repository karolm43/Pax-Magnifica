"""Hyperlane tiles - lane matrices from AsyncTI4 data (``assets/data/hyperlanes.properties``).

R_hyperlanes (RULES.md 53.x / 2): "Systems that are connected by lines drawn across one or more
hyperlane tiles are adjacent for all purposes." Hyperlane tiles are not systems.

Data format (AsyncTI4): ``<tile id>=<6 rows of 6 flags>``, rows separated by ``;``. Row ``i``,
column ``j`` = 1 when a lane joins side ``i`` and side ``j`` of the tile. Sides are numbered
``0 = north`` and clockwise (``1`` NE, ``2`` SE, ``3`` S, ``4`` SW, ``5`` NW) - the same order as
the ring-1 positions ``101..106`` around Mecatol (``core/positions``), from which the cube
direction of every side is derived (verified against the 83B tile art). Lanes that only touch
at a point on a tile edge are separate lines (R_hyperlanes notes/2) - the matrix already says so.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from src import config
from src.core.hex_grid import Hex

HYPERLANES_PATH: Path = config.DATA_DIR / "hyperlanes.properties"


def _parse(text: str) -> dict[str, frozenset[tuple[int, int]]]:
    lanes: dict[str, frozenset[tuple[int, int]]] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        tile, matrix = line.split("=", 1)
        rows = matrix.split(";")
        if len(rows) != 6:
            raise ValueError(f"Hyperlane {tile!r}: expected 6 rows, got {len(rows)}")
        pairs: set[tuple[int, int]] = set()
        for i, row in enumerate(rows):
            flags = row.split(",")
            if len(flags) != 6:
                raise ValueError(f"Hyperlane {tile!r}: row {i} needs 6 flags")
            for j, flag in enumerate(flags):
                if flag.strip() == "1":
                    pairs.update({(i, j), (j, i)})  # a lane joins both ways
        lanes[tile.strip().lower()] = frozenset(pairs)
    return lanes


@lru_cache(maxsize=1)
def lane_matrices() -> dict[str, frozenset[tuple[int, int]]]:
    """``{tile id: {(entry side, exit side)}}`` for every hyperlane tile (cached, static data)."""
    if not HYPERLANES_PATH.is_file():
        return {}
    return _parse(HYPERLANES_PATH.read_text(encoding="utf-8"))


def is_hyperlane(system_id: str) -> bool:
    """The tile is a hyperlane (not a system)."""
    return system_id.lower() in lane_matrices()


@lru_cache(maxsize=1)
def side_directions() -> tuple[tuple[int, int, int], ...]:
    """Cube offsets of sides ``0..5`` (N, NE, SE, S, SW, NW) in the board coordinates."""
    from src.core.positions import load_positions  # local: positions imports hex_grid

    coords = load_positions()
    center = coords["000"]
    offsets: list[tuple[int, int, int]] = []
    for side in range(6):
        hexc = coords[f"10{side + 1}"]
        offsets.append((hexc.q - center.q, hexc.r - center.r, hexc.s - center.s))
    return tuple(offsets)


def step(hexc: Hex, side: int) -> Hex:
    """The hex across ``side`` of ``hexc``."""
    dq, dr, ds = side_directions()[side]
    return Hex(hexc.q + dq, hexc.r + dr, hexc.s + ds)
