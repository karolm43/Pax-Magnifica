"""``scripts/ui_sounds.py``: pure helpers + tmp-dir import/prepare with stubbed ffmpeg.

No network and no real ffmpeg runs (``_run_ffmpeg`` is stubbed where needed).
"""

from __future__ import annotations

import io
import json
import shutil
import zipfile
from pathlib import Path

import pytest

from scripts import ui_sounds

ROLES = {"hover", "click", "select", "tick"}


def test_target_names_single_file() -> None:
    assert ui_sounds.target_names("click", 1) == ["click.ogg"]


def test_target_names_several_files() -> None:
    assert ui_sounds.target_names("click", 3) == ["click-1.ogg", "click-2.ogg", "click-3.ogg"]


def test_target_names_rejects_zero() -> None:
    with pytest.raises(ValueError, match=">= 1"):
        ui_sounds.target_names("click", 0)


def test_level_for_reads_the_json_table() -> None:
    assert ui_sounds.level_for("hover") == -34
    assert ui_sounds.level_for("click") == -27
    assert ui_sounds.level_for("_candidate") == -27


def test_level_for_unknown_role_errors() -> None:
    with pytest.raises(ValueError, match="unknown UI sound role"):
        ui_sounds.level_for("nope")


def test_levels_table_has_all_sixteen_roles_plus_candidate() -> None:
    levels = ui_sounds.load_levels()
    assert set(levels) == {
        "hover", "click", "select", "open", "close", "confirm", "activate",
        "draw", "tech", "relic", "error", "drop", "transition", "turn",
        "notify", "tick", "_candidate",
    }  # fmt: skip


def test_ffmpeg_args_level_and_mono() -> None:
    args = ui_sounds.ffmpeg_args(Path("in.wav"), Path("out.ogg"), -34)
    joined = " ".join(args)
    assert "loudnorm=I=-34" in joined
    assert "silenceremove=start_periods=1" in joined
    assert args[args.index("-ac") + 1] == "1"
    assert args[args.index("-ar") + 1] == "48000"
    assert args[args.index("-c:a") + 1] == "libvorbis"
    assert args[args.index("-f") + 1] == "ogg"  # import temp names don't end in .ogg
    assert args[-1] == "out.ogg"


def test_parse_mapping_accepts_pack_files() -> None:
    mapping = ui_sounds.parse_mapping(
        {"click": ["kenney-ui-audio/click1.ogg", "sfxmint-soft/ui-click-56.ogg"]}, ROLES
    )
    assert mapping == {
        "click": ["kenney-ui-audio/click1.ogg", "sfxmint-soft/ui-click-56.ogg"]
    }  # fmt: skip


def test_parse_mapping_rejects_unknown_role() -> None:
    with pytest.raises(ValueError, match="unknown UI sound role"):
        ui_sounds.parse_mapping({"bogus": ["pack/click.ogg"]}, ROLES)


@pytest.mark.parametrize(
    "bad",
    [
        "../ui/click.ogg",
        "pack/../../ui/click.ogg",
        "/abs/click.ogg",
        "click.ogg",
        "raw/pack/click.ogg",
        "pack/click.wav",
        "pack\\click.ogg",
    ],
)
def test_parse_mapping_rejects_paths_outside_candidates(bad: str) -> None:
    with pytest.raises(ValueError, match="ui_candidates"):
        ui_sounds.parse_mapping({"click": [bad]}, ROLES)


def test_parse_mapping_rejects_empty_list() -> None:
    with pytest.raises(ValueError, match="non-empty"):
        ui_sounds.parse_mapping({"click": []}, ROLES)


def _zip_bytes(names: list[str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in names:
            archive.writestr(name, b"x")
    return buffer.getvalue()


def test_unzip_rejects_windows_escape_entries(tmp_path: Path) -> None:
    dest = tmp_path / "dest"
    written = ui_sounds._unzip(
        _zip_bytes(
            [
                "good/ok.ogg",
                "../evil.ogg",
                "..\\..\\evil2.ogg",
                "C:\\evil3.ogg",
                "/abs.ogg",
                "a:b.ogg",
            ]
        ),
        dest,
    )
    assert written == 1
    assert (dest / "good" / "ok.ogg").is_file()
    assert not (tmp_path / "evil.ogg").exists()
    assert not (tmp_path / "evil2.ogg").exists()
    assert sorted(p.name for p in dest.rglob("*") if p.is_file()) == ["ok.ogg"]


@pytest.mark.parametrize("url", ["file:///etc/passwd", "ftp://x.test/a.ogg", "gopher://x.test/1"])
def test_get_bytes_rejects_non_http_schemes(url: str) -> None:
    with pytest.raises(ValueError, match="non-http"):
        ui_sounds._get_bytes(url)


@pytest.mark.parametrize(
    "text", ['{"x": true}', '{"x": NaN}', '{"x": Infinity}', '{"x": -Infinity}']
)
def test_load_levels_rejects_bool_and_non_finite(tmp_path: Path, text: str) -> None:
    path = tmp_path / "levels.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="bad loudness entry"):
        ui_sounds.load_levels(path)


def test_fetch_manual_pack_skip_prints_its_detail(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    # A manual pack dropped in without a CC0 SOURCE.txt: skipped, and the
    # printed detail must carry its manual-step instruction (not the generic
    # manual-drop message), so the manual branch runs before the generic one.
    raw = tmp_path / "raw"
    monkeypatch.setattr(ui_sounds, "RAW_DIR", raw)
    pack_dir = raw / "scifi-oga"
    pack_dir.mkdir(parents=True)
    (pack_dir / "click.ogg").write_bytes(b"x")
    source = next(s for s in ui_sounds.SOURCES if s.name == "scifi-oga")
    assert ui_sounds._fetch_one(source) is False
    out = capsys.readouterr().out
    assert "SKIPPED" in out
    assert "SOURCE.txt" in out  # from the pack detail, not the generic message
    assert not (pack_dir / "SOURCE.txt").exists()


def test_require_ffmpeg_missing_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    with pytest.raises(RuntimeError, match="install ffmpeg"):
        ui_sounds._require_ffmpeg()


def _fake_ffmpeg(src: Path, dst: Path, lufs: float) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(f"fake:{src.name}@{lufs:g}".encode())


def _tree(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, stub_check: bool = True
) -> tuple[Path, Path, Path]:
    """Point the script's dirs at tmp_path and stub ffmpeg (unless stub_check=False)."""
    candidates = tmp_path / "ui_candidates"
    raw = candidates / "raw"
    ui = tmp_path / "ui"
    monkeypatch.setattr(ui_sounds, "CANDIDATES_DIR", candidates)
    monkeypatch.setattr(ui_sounds, "RAW_DIR", raw)
    monkeypatch.setattr(ui_sounds, "UI_DIR", ui)
    monkeypatch.setattr(ui_sounds, "_run_ffmpeg", _fake_ffmpeg)
    if stub_check:
        monkeypatch.setattr(ui_sounds, "_require_ffmpeg", lambda: "ffmpeg")
    return candidates, raw, ui


def _candidate(candidates: Path, raw: Path, pack: str, stem: str) -> None:
    raw_pack = raw / pack
    raw_pack.mkdir(parents=True, exist_ok=True)
    (raw_pack / f"{stem}.ogg").write_bytes(b"raw")
    (raw_pack / "SOURCE.txt").write_text(
        f"Pack: {pack}\nSource: https://example.test/{pack}\nLicence: CC0 1.0\n",
        encoding="utf-8",
    )
    prepared = candidates / pack
    prepared.mkdir(parents=True, exist_ok=True)
    (prepared / f"{stem}.ogg").write_bytes(b"prepared")


def _mapping(tmp_path: Path, obj: dict[str, list[str]]) -> Path:
    path = tmp_path / "mapping.json"
    path.write_text(json.dumps(obj), encoding="utf-8")
    return path


def test_prepare_rejects_duplicate_stems(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    candidates, raw, _ui = _tree(tmp_path, monkeypatch)
    pack_dir = raw / "pack"
    pack_dir.mkdir(parents=True)
    (pack_dir / "click.wav").write_bytes(b"x")
    (pack_dir / "click.ogg").write_bytes(b"x")
    (pack_dir / "SOURCE.txt").write_text("Licence: CC0 1.0\n", encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate audio stem"):
        ui_sounds._prepare_pack("pack", -27)
    assert not (candidates / "pack").exists()


@pytest.mark.parametrize("source_txt", [None, "Licence: Royalty-Free (NOT CC0)\n"])
def test_prepare_skips_pack_without_cc0_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, source_txt: str | None
) -> None:
    candidates, raw, _ui = _tree(tmp_path, monkeypatch)
    pack_dir = raw / "scifi-audex"
    pack_dir.mkdir(parents=True)
    (pack_dir / "click.ogg").write_bytes(b"x")
    if source_txt is not None:
        (pack_dir / "SOURCE.txt").write_text(source_txt, encoding="utf-8")
    assert ui_sounds._prepare_pack("scifi-audex", -27) == 0
    assert not (candidates / "scifi-audex" / "click.ogg").exists()


def test_import_missing_candidate_leaves_existing_ui(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _candidates, _raw, ui = _tree(tmp_path, monkeypatch)
    ui.mkdir(parents=True)
    (ui / "click.ogg").write_bytes(b"old")
    with pytest.raises(ValueError, match="prepared candidate missing"):
        ui_sounds._import_mapping(_mapping(tmp_path, {"click": ["pack/nope.ogg"]}))
    assert sorted(p.name for p in ui.iterdir()) == ["click.ogg"]
    assert (ui / "click.ogg").read_bytes() == b"old"


def test_import_writes_variants_and_licences(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    candidates, raw, ui = _tree(tmp_path, monkeypatch)
    _candidate(candidates, raw, "pack-a", "click1")
    _candidate(candidates, raw, "pack-a", "click2")
    _candidate(candidates, raw, "pack-b", "hover1")
    mapping = _mapping(
        tmp_path,
        {"click": ["pack-a/click1.ogg", "pack-a/click2.ogg"], "hover": ["pack-b/hover1.ogg"]},
    )
    assert ui_sounds._import_mapping(mapping) == 0
    assert (ui / "click-1.ogg").read_bytes() == b"fake:click1.ogg@-27"
    assert (ui / "click-2.ogg").read_bytes() == b"fake:click2.ogg@-27"
    assert (ui / "hover.ogg").read_bytes() == b"fake:hover1.ogg@-34"
    licences = (ui / "LICENSES.md").read_text(encoding="utf-8")
    assert licences.count("# UI sound licences") == 1
    assert licences.count("- click:") == 2
    assert "- hover: `pack-b/hover1.ogg`" in licences
    assert "https://example.test/pack-a" in licences


def test_import_ffmpeg_failure_leaves_existing_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    candidates, raw, ui = _tree(tmp_path, monkeypatch)
    _candidate(candidates, raw, "pack-a", "click1")
    ui.mkdir(parents=True)
    (ui / "click.ogg").write_bytes(b"old")
    (ui / "LICENSES.md").write_text("old licences\n", encoding="utf-8")

    def boom(_src: Path, dst: Path, _lufs: float) -> None:
        dst.write_bytes(b"partial")  # a half render must be cleaned up too
        raise RuntimeError("ffmpeg boom")

    monkeypatch.setattr(ui_sounds, "_run_ffmpeg", boom)
    with pytest.raises(RuntimeError, match="ffmpeg boom"):
        ui_sounds._import_mapping(_mapping(tmp_path, {"click": ["pack-a/click1.ogg"]}))
    assert sorted(p.name for p in ui.iterdir()) == ["LICENSES.md", "click.ogg"]
    assert (ui / "click.ogg").read_bytes() == b"old"
    assert (ui / "LICENSES.md").read_text(encoding="utf-8") == "old licences\n"


def test_reimport_hover_only_keeps_click_licence_lines(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    candidates, raw, ui = _tree(tmp_path, monkeypatch)
    _candidate(candidates, raw, "pack-a", "click1")
    _candidate(candidates, raw, "pack-a", "click2")
    _candidate(candidates, raw, "pack-b", "hover1")
    _candidate(candidates, raw, "pack-b", "hover2")
    ui_sounds._import_mapping(
        _mapping(
            tmp_path,
            {"click": ["pack-a/click1.ogg", "pack-a/click2.ogg"], "hover": ["pack-b/hover1.ogg"]},
        )
    )
    ui_sounds._import_mapping(_mapping(tmp_path, {"hover": ["pack-b/hover2.ogg"]}))
    licences = (ui / "LICENSES.md").read_text(encoding="utf-8")
    assert licences.count("# UI sound licences") == 1
    assert licences.count("- click:") == 2
    assert "pack-b/hover1.ogg" not in licences
    assert "- hover: `pack-b/hover2.ogg`" in licences
    assert (ui / "click-1.ogg").is_file()
    assert (ui / "click-2.ogg").is_file()
    assert (ui / "hover.ogg").read_bytes() == b"fake:hover2.ogg@-34"


def test_import_without_ffmpeg_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    candidates, raw, ui = _tree(tmp_path, monkeypatch, stub_check=False)
    _candidate(candidates, raw, "pack-a", "click1")
    ui.mkdir(parents=True)
    (ui / "click.ogg").write_bytes(b"old")
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    with pytest.raises(RuntimeError, match="install ffmpeg"):
        ui_sounds._import_mapping(_mapping(tmp_path, {"click": ["pack-a/click1.ogg"]}))
    assert sorted(p.name for p in ui.iterdir()) == ["click.ogg"]
    assert (ui / "click.ogg").read_bytes() == b"old"
    with pytest.raises(RuntimeError, match="install ffmpeg"):
        ui_sounds.main(["prepare"])
