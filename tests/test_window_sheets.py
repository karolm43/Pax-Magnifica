"""T-0704 / T-0709: contact sheets pick the preferred width and skip stale sweep shots."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.window_sheets import WIDTH_ORDER, Shot, _rank, build_tiles, collect_shots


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


_OMIT = object()


def _write_sidecar(
    shots_dir: Path,
    content: str,
    name: str,
    *,
    key: str,
    run: str | None,
    load_error: object = _OMIT,
) -> Path:
    folder = shots_dir / content
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.json"
    data: dict[str, object] = {"key": key, "content": content, "windows": [], "checks": []}
    if run is not None:
        data["run"] = run
    if load_error is not _OMIT:
        data["load_error"] = load_error
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def _write_catalogue(shots_dir: Path, last_full_run: str | None) -> None:
    payload: dict[str, object] = {"run": last_full_run, "only": []}
    if last_full_run is not None:
        payload["last_full_run"] = last_full_run
    (shots_dir / "catalogue.json").write_text(json.dumps(payload), encoding="utf-8")


FULL_RUN = "2026-12-18T10:00:00.000Z"
STALE_RUN = "2026-12-17T10:00:00.000Z"
NARROWED_RUN = "2026-12-18T12:00:00.000Z"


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


def test_stale_sidecar_dropped(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_catalogue(tmp_path, FULL_RUN)
    _write_sidecar(tmp_path, "official", "fresh__2560", key="fresh-key", run=FULL_RUN)
    _write_sidecar(tmp_path, "pax", "stale__2560", key="stale-key", run=STALE_RUN)

    by_key = collect_shots(tmp_path)

    assert set(by_key) == {"fresh-key"}
    assert [shot.run for shot in by_key["fresh-key"]] == [FULL_RUN]
    out = capsys.readouterr().out
    assert "dropped 1 stale sidecar(s) from pax" in out


def test_load_error_sidecar_dropped_while_loaded_shot_kept(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_catalogue(tmp_path, FULL_RUN)
    _write_sidecar(tmp_path, "official", "fresh__2560", key="fresh-key", run=FULL_RUN)
    _write_sidecar(
        tmp_path,
        "pax",
        "broken__2560",
        key="broken-key",
        run=FULL_RUN,
        load_error="save failed to load",
    )
    _write_sidecar(
        tmp_path,
        "official",
        "broken_newer__2560",
        key="fresh-key",
        run=NARROWED_RUN,
        load_error="save failed to load",
    )

    by_key = collect_shots(tmp_path)

    assert set(by_key) == {"fresh-key"}
    assert [shot.json_path.name for shot in by_key["fresh-key"]] == ["fresh__2560.json"]
    tiles = build_tiles(["fresh-key"], by_key)
    assert tiles[0].source.endswith("fresh__2560.json")
    out = capsys.readouterr().out
    assert "dropped 2 load-error sidecar(s)" in out


def test_load_error_shot_dropped_when_catalogue_missing(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_sidecar(tmp_path, "official", "fresh__2560", key="fresh-key", run=FULL_RUN)
    _write_sidecar(
        tmp_path,
        "pax",
        "broken__2560",
        key="broken-key",
        run=FULL_RUN,
        load_error="save failed to load",
    )

    by_key = collect_shots(tmp_path)

    assert set(by_key) == {"fresh-key"}
    captured = capsys.readouterr()
    assert "dropped 1 load-error sidecar(s)" in captured.out
    assert "warning:" in captured.err


def test_include_stale_still_drops_load_error_shot(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_catalogue(tmp_path, FULL_RUN)
    _write_sidecar(tmp_path, "official", "fresh__2560", key="fresh-key", run=FULL_RUN)
    _write_sidecar(tmp_path, "pax", "stale__2560", key="stale-key", run=STALE_RUN)
    _write_sidecar(
        tmp_path,
        "pax",
        "broken__2560",
        key="broken-key",
        run=FULL_RUN,
        load_error="save failed to load",
    )

    by_key = collect_shots(tmp_path, include_stale=True)

    assert set(by_key) == {"fresh-key", "stale-key"}
    assert "dropped 1 load-error sidecar(s)" in capsys.readouterr().out


def test_null_and_empty_load_error_treated_as_loaded(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_catalogue(tmp_path, FULL_RUN)
    _write_sidecar(
        tmp_path, "official", "null__2560", key="null-key", run=FULL_RUN, load_error=None
    )
    _write_sidecar(
        tmp_path, "official", "empty__2560", key="empty-key", run=FULL_RUN, load_error=""
    )

    by_key = collect_shots(tmp_path)

    assert set(by_key) == {"null-key", "empty-key"}
    assert all(shot.load_error is None for shots in by_key.values() for shot in shots)
    assert "dropped 0 load-error sidecar(s)" in capsys.readouterr().out


def test_newer_narrowed_shot_kept_over_full_run_shot_of_same_key(tmp_path: Path) -> None:
    _write_catalogue(tmp_path, FULL_RUN)
    key = "phase=strategy"
    _write_sidecar(tmp_path, "official", "full__2560", key=key, run=FULL_RUN)
    _write_sidecar(tmp_path, "official", "narrowed__2560", key=key, run=NARROWED_RUN)

    by_key = collect_shots(tmp_path)

    assert len(by_key[key]) == 2
    chosen = min(by_key[key], key=_rank)
    assert chosen.json_path.name == "narrowed__2560.json"
    tiles = build_tiles([key], by_key)
    assert tiles[0].source.endswith("narrowed__2560.json")


def test_include_stale_keeps_all(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_catalogue(tmp_path, FULL_RUN)
    _write_sidecar(tmp_path, "official", "fresh__2560", key="fresh-key", run=FULL_RUN)
    _write_sidecar(tmp_path, "pax", "stale__2560", key="stale-key", run=STALE_RUN)
    _write_sidecar(tmp_path, "flows", "norun__2560", key="norun-key", run=None)

    default = collect_shots(tmp_path)
    assert set(default) == {"fresh-key"}
    capsys.readouterr()

    all_shots = collect_shots(tmp_path, include_stale=True)
    assert set(all_shots) == {"fresh-key", "stale-key", "norun-key"}


def test_missing_catalogue_warns_and_keeps_all(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_sidecar(tmp_path, "official", "fresh__2560", key="fresh-key", run=FULL_RUN)
    _write_sidecar(tmp_path, "pax", "stale__2560", key="stale-key", run=STALE_RUN)

    by_key = collect_shots(tmp_path)

    assert set(by_key) == {"fresh-key", "stale-key"}
    captured = capsys.readouterr()
    assert "dropped 0 stale sidecar(s)" in captured.out
    assert "warning:" in captured.err
    assert "catalogue.json" in captured.err
    assert "keeping every shot" in captured.err


def test_no_run_anywhere_warns_and_keeps_everything(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _write_catalogue(tmp_path, FULL_RUN)
    _write_sidecar(tmp_path, "official", "norun__2560", key="norun-key", run=None)

    by_key = collect_shots(tmp_path)

    assert set(by_key) == {"norun-key"}
    captured = capsys.readouterr()
    assert "dropped 0 stale sidecar(s)" in captured.out
    assert "warning:" in captured.err
    assert "keeping every shot" in captured.err
