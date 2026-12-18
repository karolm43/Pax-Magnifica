"""T-0704: contact sheets prefer the 2560px shot, falling back to 1366 -> 1920."""

from __future__ import annotations

from pathlib import Path

from scripts.window_sheets import WIDTH_ORDER, Shot, _rank


def _shot(width: int | None, *, content: str = "official", name: str | None = None) -> Shot:
    stem = name or f"save__{width}"
    size = (width, width * 9 // 16) if width is not None else None
    return Shot(
        key="key",
        content=content,
        json_path=Path(f"{stem}.json"),
        png_path=Path(f"{stem}.png"),
        size=size,
        rects=(),
        failed=(),
        load_error=None,
    )


def test_width_order_prefers_2560_then_1366_then_1920() -> None:
    assert WIDTH_ORDER == (2560, 1366, 1920)
    shots = [_shot(1920), _shot(1280), _shot(1366), _shot(2560)]
    assert min(shots, key=_rank).size == (2560, 1440)


def test_fallback_without_2560_picks_1366_then_1920() -> None:
    older = [_shot(1920), _shot(1280), _shot(1366)]
    assert min(older, key=_rank).size == (1366, 768)

    without_1366 = [_shot(1280), _shot(1920)]
    assert min(without_1366, key=_rank).size == (1920, 1080)


def test_missing_screenshot_ranks_last_even_at_preferred_width() -> None:
    missing = _shot(None, name="save__2560")
    present = _shot(1280)
    assert min([missing, present], key=_rank).size == (1280, 720)
