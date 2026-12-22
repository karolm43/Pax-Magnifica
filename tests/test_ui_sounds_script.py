"""``scripts/ui_sounds.py``: pure helpers + tmp-dir import/prepare with stubbed ffmpeg.

No network and no real ffmpeg runs (``_run_ffmpeg`` is stubbed where needed).
"""

from __future__ import annotations

import io
import json
import re
import shutil
import urllib.request
import zipfile
from collections.abc import Callable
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


def test_prepare_rejects_duplicate_stems(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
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
    _candidates, raw, ui = _tree(tmp_path, monkeypatch)
    # The pack carries an explicit CC0 record, so the licence guard passes
    # and the missing prepared candidate is what fails the import.
    (raw / "pack").mkdir(parents=True)
    (raw / "pack" / "SOURCE.txt").write_text("Licence: CC0 1.0\n", encoding="utf-8")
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


def test_sonniss_sources_are_marked_local_only() -> None:
    sonniss = [s for s in ui_sounds.SOURCES if s.kind == "sonniss"]
    assert [s.name for s in sonniss] == [f"sonniss-2026-part{n}" for n in range(1, 6)]
    for source in sonniss:
        assert source.local_only is True
        assert source.licence.startswith("LOCAL ONLY")
        assert source.page_url == "https://gdc.sonniss.com"
    # The CC0 packs stay importable (not local-only).
    assert all(not s.local_only for s in ui_sounds.SOURCES if s.kind != "sonniss")


def test_battle_sound_names_match_the_frontend_catalog() -> None:
    ts = (ui_sounds.ROOT / "frontend" / "src" / "domains" / "battle" / "battleSound.ts").read_text(
        encoding="utf-8"
    )
    labels = re.search(r"BATTLE_SOUND_LABELS = \{(.*?)\} satisfies", ts, re.S)
    assert labels is not None
    names = re.findall(r"^\s{2}(\w+):", labels.group(1), re.M)
    assert list(ui_sounds.BATTLE_SOUND_NAMES) == names


def test_licence_is_local_only_reads_source_txt(tmp_path: Path) -> None:
    pack = tmp_path / "pack"
    pack.mkdir()
    assert ui_sounds._licence_is_local_only(pack) is False
    (pack / "SOURCE.txt").write_text("Licence: CC0 1.0\n", encoding="utf-8")
    assert ui_sounds._licence_is_local_only(pack) is False
    assert ui_sounds._licence_allows_prepare(pack) is True
    (pack / "SOURCE.txt").write_text("Licence: LOCAL ONLY - never commit\n", encoding="utf-8")
    assert ui_sounds._licence_is_local_only(pack) is True
    assert ui_sounds._licence_allows_prepare(pack) is True


def test_extract_audio_zip_skips_non_audio_and_escapes(tmp_path: Path) -> None:
    zip_path = tmp_path / "pack.zip"
    with zipfile.ZipFile(zip_path, "w") as archive:
        archive.writestr("Lib/one.wav", b"wav1")
        archive.writestr("Lib/two.ogg", b"ogg2")
        archive.writestr("Lib/readme.txt", b"text")
        archive.writestr("Lib/run.exe", b"binary")
        archive.writestr("../evil.wav", b"evil")
        archive.writestr("..\\evil2.wav", b"evil2")
        archive.writestr("a:b.wav", b"evil3")
    dest = tmp_path / "extracted"
    assert ui_sounds._extract_audio_zip(zip_path, dest) == 2
    assert sorted(p.name for p in dest.rglob("*") if p.is_file()) == ["one.wav", "two.ogg"]
    with pytest.raises(ValueError, match="non-empty"):
        ui_sounds._extract_audio_zip(zip_path, dest)


class _FakeResponse:
    def __init__(
        self, body: bytes, *, status: int = 200, total: int | None = None, etag: str | None = None
    ) -> None:
        self._body = body
        self.status = status
        self.headers = {"Content-Range": f"bytes 0-0/{total}"} if total is not None else {}
        if etag is not None:
            self.headers["ETag"] = etag

    def read(self, _n: int = -1) -> bytes:
        body, self._body = self._body, b""
        return body

    def __enter__(self) -> _FakeResponse:
        return self

    def __exit__(self, *_args: object) -> None:
        return None


def _patch_opener(
    monkeypatch: pytest.MonkeyPatch, handler: Callable[[object], _FakeResponse]
) -> None:
    class _FakeOpener:
        def open(self, request: object, timeout: float | None = None) -> object:
            return handler(request)

    monkeypatch.setattr(urllib.request, "build_opener", lambda _h=None: _FakeOpener())


def _write_meta(dest: Path, etag: str | None) -> None:
    Path(f"{dest}.meta.json").write_text(json.dumps({"etag": etag}), encoding="utf-8")


def test_download_resumable_appends_to_partial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dest = tmp_path / "part.zip.part"
    dest.write_bytes(b"hello")
    _write_meta(dest, "v1")
    seen_ranges: list[str | None] = []

    def fake_open(request: object) -> _FakeResponse:
        range_header = request.headers.get("Range")  # type: ignore[attr-defined]
        seen_ranges.append(range_header)
        if range_header == "bytes=0-0":
            return _FakeResponse(b"x", total=10, etag="v1")
        assert range_header == "bytes=5-"
        return _FakeResponse(b"world", status=206)

    _patch_opener(monkeypatch, fake_open)
    assert ui_sounds._download_resumable("https://downloads.sonniss.com/x.zip", dest) == 10
    assert dest.read_bytes() == b"helloworld"
    assert seen_ranges == ["bytes=0-0", "bytes=5-"]


def test_download_resumable_checks_free_disk_first(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dest = tmp_path / "part.zip.part"

    def fake_open(request: object) -> _FakeResponse:
        return _FakeResponse(b"x", total=10**9)

    _patch_opener(monkeypatch, fake_open)

    class _Usage:
        free = 0

    monkeypatch.setattr(shutil, "disk_usage", lambda _p: _Usage())
    with pytest.raises(RuntimeError, match="free disk"):
        ui_sounds._download_resumable("https://downloads.sonniss.com/x.zip", dest)
    assert not dest.exists()


def test_download_resumable_200_instead_of_206_restarts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dest = tmp_path / "part.zip.part"
    dest.write_bytes(b"hello")
    _write_meta(dest, "v1")

    def fake_open(request: object) -> _FakeResponse:
        range_header = request.headers.get("Range")  # type: ignore[attr-defined]
        if range_header == "bytes=0-0":
            return _FakeResponse(b"x", total=10, etag="v1")
        return _FakeResponse(b"helloworld", status=200)  # Range ignored

    _patch_opener(monkeypatch, fake_open)
    assert ui_sounds._download_resumable("https://downloads.sonniss.com/x.zip", dest) == 10
    assert dest.read_bytes() == b"helloworld"


def test_download_resumable_changed_etag_discards_partial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dest = tmp_path / "part.zip.part"
    dest.write_bytes(b"stale!")
    _write_meta(dest, "v1")
    seen_ranges: list[str | None] = []

    def fake_open(request: object) -> _FakeResponse:
        range_header = request.headers.get("Range")  # type: ignore[attr-defined]
        seen_ranges.append(range_header)
        if range_header == "bytes=0-0":
            return _FakeResponse(b"x", total=10, etag="v2-changed")
        return _FakeResponse(b"newcontent", status=200)

    _patch_opener(monkeypatch, fake_open)
    assert ui_sounds._download_resumable("https://downloads.sonniss.com/x.zip", dest) == 10
    assert dest.read_bytes() == b"newcontent"
    assert seen_ranges == ["bytes=0-0", None]  # restarted without a Range header


def test_download_resumable_size_mismatch_deletes_partial(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dest = tmp_path / "part.zip.part"

    def fake_open(request: object) -> _FakeResponse:
        range_header = request.headers.get("Range")  # type: ignore[attr-defined]
        if range_header == "bytes=0-0":
            return _FakeResponse(b"x", total=10, etag="v1")
        return _FakeResponse(b"short", status=200)

    _patch_opener(monkeypatch, fake_open)
    with pytest.raises(RuntimeError, match="incomplete"):
        ui_sounds._download_resumable("https://downloads.sonniss.com/x.zip", dest)
    assert not dest.exists()
    assert not Path(f"{dest}.meta.json").exists()


def test_download_resumable_size_cap_refuses(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dest = tmp_path / "part.zip.part"
    monkeypatch.setattr(ui_sounds, "MAX_SONNISS_DOWNLOAD_BYTES", 100)

    def fake_open(request: object) -> _FakeResponse:
        return _FakeResponse(b"x", total=10**6)

    _patch_opener(monkeypatch, fake_open)
    with pytest.raises(RuntimeError, match="oversized"):
        ui_sounds._download_resumable("https://downloads.sonniss.com/x.zip", dest)
    assert not dest.exists()


@pytest.mark.parametrize(
    "url",
    [
        "https://downloads.sonniss.com/x.zip",
        "https://gdc.sonniss.com/x.zip",
        "https://sonniss.com/x.zip",
    ],
)
def test_validate_sonniss_url_accepts_sonniss_hosts(url: str) -> None:
    ui_sounds._validate_sonniss_url(url)  # does not raise


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.example/x.zip",
        "https://sonniss.com.evil.example/x.zip",
        "https://fake-sonniss.com/x.zip",
        "file:///etc/passwd",
    ],
)
def test_validate_sonniss_url_rejects_foreign_hosts(url: str) -> None:
    with pytest.raises(ValueError, match="non-Sonniss"):
        ui_sounds._validate_sonniss_url(url)


def test_redirect_handler_rejects_foreign_host() -> None:
    handler = ui_sounds._SonnissRedirectHandler()
    request = urllib.request.Request("https://downloads.sonniss.com/x.zip")
    with pytest.raises(ValueError, match="non-Sonniss"):
        handler.redirect_request(request, None, 302, "Found", {}, "https://evil.example/x.zip")


def test_fetch_sonniss_bad_zip_deletes_part(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw = tmp_path / "raw"
    monkeypatch.setattr(ui_sounds, "RAW_DIR", raw)

    def fake_download(url: str, dest: Path) -> int:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"this is not a zip")
        Path(f"{dest}.meta.json").write_text("{}", encoding="utf-8")
        return dest.stat().st_size

    monkeypatch.setattr(ui_sounds, "_download_resumable", fake_download)
    source = next(s for s in ui_sounds.SOURCES if s.name == "sonniss-2026-part1")
    with pytest.raises(zipfile.BadZipFile):
        ui_sounds._fetch_sonniss(source, raw / source.name)
    assert not (raw / f"{source.name}.zip.part").exists()
    assert not Path(f"{raw / f'{source.name}.zip.part'}.meta.json").exists()


def test_parse_set_definition_valid_and_rejects() -> None:
    parsed = ui_sounds.parse_set_definition(
        {
            "c1": {
                "ui": {"click": ["sonniss-2026-part2/Lib/click.wav"]},
                "battle": {
                    "laser": [
                        [{"src": "sonniss-2026-part2/Lib/boom.wav", "gain_db": -3}],
                        "sonniss-2026-part2/Lib/zap.wav",
                    ]
                },
            }
        },
        ROLES | {"turn"},
    )
    laser = parsed["c1"]["battle"]["laser"]
    assert laser[0][0]["gain_db"] == -3.0
    assert str(laser[1][0]["src"]).endswith("zap.wav")
    with pytest.raises(ValueError, match="unknown sound set"):
        ui_sounds.parse_set_definition({"c9": {"ui": {"click": ["p/f.wav"]}}}, ROLES)
    with pytest.raises(ValueError, match="unknown role"):
        ui_sounds.parse_set_definition({"c1": {"battle": {"bogus": ["p/f.wav"]}}}, ROLES)
    with pytest.raises(ValueError, match="escapes raw"):
        ui_sounds.parse_set_definition({"c1": {"ui": {"click": ["../evil.wav"]}}}, ROLES)
    with pytest.raises(ValueError, match="unknown layer keys"):
        ui_sounds.parse_set_definition(
            {"c1": {"ui": {"click": [[{"src": "p/f.wav", "bogus": 1}]]}}}, ROLES
        )


def test_set_ffmpeg_args_single_and_layered() -> None:
    single = ui_sounds.set_ffmpeg_args(
        [Path("raw/a.wav")],
        [{"src": "p/a.wav", "delay_ms": 0, "gain_db": 0, "start_ms": 0, "duration_ms": None}],
        Path("out.ogg"),
        -27,
    )
    joined = " ".join(single)
    assert "loudnorm=I=-27" in joined
    assert "afade=t=in" in joined and "areverse" in joined
    assert "amix" not in joined
    layered = ui_sounds.set_ffmpeg_args(
        [Path("raw/a.wav"), Path("raw/b.wav")],
        [
            {"src": "p/a.wav", "delay_ms": 0, "gain_db": 0, "start_ms": 0, "duration_ms": None},
            {"src": "p/b.wav", "delay_ms": 120, "gain_db": -6, "start_ms": 50, "duration_ms": 400},
        ],
        Path("out.ogg"),
        -20,
    )
    joined = " ".join(layered)
    assert "amix=inputs=2:normalize=0" in joined
    assert "adelay=120:all=1" in joined
    assert "volume=-6dB" in joined
    assert "loudnorm=I=-20" in joined
    measured = ui_sounds._loudnorm_filter(
        -20,
        {
            "input_i": "-26.5",
            "input_tp": "-3.0",
            "input_lra": "5.0",
            "input_thresh": "-36.0",
            "target_offset": "0.4",
        },
    )
    assert "measured_I=-26.5" in measured and "linear=false" in measured


def test_import_refuses_local_only_pack(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    candidates, raw, ui = _tree(tmp_path, monkeypatch)
    pack_raw = raw / "sonniss-2026-part2"
    pack_raw.mkdir(parents=True)
    (pack_raw / "click.wav").write_bytes(b"raw")
    (pack_raw / "SOURCE.txt").write_text("Licence: LOCAL ONLY - never commit\n", encoding="utf-8")
    prepared = candidates / "sonniss-2026-part2"
    prepared.mkdir(parents=True)
    (prepared / "click.ogg").write_bytes(b"prepared")
    with pytest.raises(ValueError, match="local-only pack"):
        ui_sounds._import_mapping(_mapping(tmp_path, {"click": ["sonniss-2026-part2/click.ogg"]}))
    assert not ui.exists() or sorted(p.name for p in ui.iterdir()) == []


def test_import_refuses_built_set_pack(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    candidates, raw, ui = _tree(tmp_path, monkeypatch)
    set_raw = raw / "set-c1"
    set_raw.mkdir(parents=True)
    (set_raw / "click-1.ogg").write_bytes(b"raw")
    prepared = candidates / "set-c1"
    prepared.mkdir(parents=True)
    (prepared / "click-1.ogg").write_bytes(b"prepared")
    (prepared / "SOURCE.txt").write_text(
        "Licence: LOCAL ONLY - built from local pack\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="built sound set pack"):
        ui_sounds._import_mapping(_mapping(tmp_path, {"click": ["set-c1/click-1.ogg"]}))
    assert not ui.exists() or sorted(p.name for p in ui.iterdir()) == []


def test_build_sets_writes_files_and_local_only_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    candidates, raw, _ui = _tree(tmp_path, monkeypatch)
    sonniss_raw = raw / "sonniss-2026-part2" / "Lib"
    sonniss_raw.mkdir(parents=True)
    (sonniss_raw / "click.wav").write_bytes(b"x")
    (sonniss_raw.parent / "SOURCE.txt").write_text(
        "Licence: LOCAL ONLY - never commit\n", encoding="utf-8"
    )
    definition = tmp_path / "sets.json"
    definition.write_text(
        json.dumps(
            {
                "c1": {
                    "ui": {"click": ["sonniss-2026-part2/Lib/click.wav"]},
                    "battle": {"laser": ["sonniss-2026-part2/Lib/click.wav"]},
                }
            }
        ),
        encoding="utf-8",
    )
    calls: list[list[str]] = []

    def fake_run(args: list[str]) -> None:
        calls.append(args)
        Path(args[-1]).write_bytes(b"set-file")

    monkeypatch.setattr(ui_sounds, "_run_ffmpeg_args", fake_run)
    assert ui_sounds._build_sets(definition) == 0
    assert (candidates / "set-c1" / "click.ogg").is_file()
    assert (candidates / "set-c1" / "laser.ogg").is_file()
    levels = [a for a in calls if any("loudnorm=I=-27" in part for part in a)]
    battle_levels = [
        a for a in calls if any(f"loudnorm=I={ui_sounds.BATTLE_LUFS:g}" in part for part in a)
    ]
    assert levels and battle_levels
    source_txt = (candidates / "set-c1" / "SOURCE.txt").read_text(encoding="utf-8")
    assert "Licence: LOCAL ONLY" in source_txt
    assert "Built-Set: true" in source_txt
    assert ui_sounds._pack_is_local_only("set-c1") is True
    assert (candidates / "set-loudness.json").is_file()


def test_limiting_needed_db() -> None:
    # Sparse variant at -27.5 LUFS / -2 dB peak needs +7.5 dB gain to -20:
    # peak would hit +5.5, so 7.0 dB must be held back by the limiter.
    assert ui_sounds._limiting_needed_db(-27.5, -2.0, -20.0) == 7.0
    assert ui_sounds._limiting_needed_db(-19.0, -4.0, -20.0) == 0.0
    assert ui_sounds._limiting_needed_db(-26.9, -2.16, -20.0) == pytest.approx(6.24)


def test_measure_file_levels_short_and_sparse_files(tmp_path: Path) -> None:
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        pytest.skip("ffmpeg/ffprobe not available")
    import wave as wave_module

    def write_wav(name: str, samples: list[int]) -> Path:
        path = tmp_path / name
        with wave_module.open(str(path), "wb") as wav:
            wav.setnchannels(1)
            wav.setsampwidth(2)
            wav.setframerate(48000)
            wav.writeframes(b"".join(int(s).to_bytes(2, "little", signed=True) for s in samples))
        return path

    # Very short click: 120 ms burst (single-play loudnorm would gate to -inf).
    short = write_wav("short.wav", [12000] * int(0.12 * 48000))
    lufs, peak, kind = ui_sounds._measure_file_levels(short)
    assert lufs is not None and -40 < lufs < 0
    assert peak is not None and peak > -12
    assert kind == "true peak"

    # Sparse: 40 ms bursts every 700 ms over 2.8 s (low duty cycle).
    sparse_samples: list[int] = []
    for burst_start in (0, 33600, 67200, 100800):
        sparse_samples += [0] * (burst_start - len(sparse_samples))
        sparse_samples += [14000] * int(0.04 * 48000)
    sparse_samples += [0] * (int(2.8 * 48000) - len(sparse_samples))
    sparse = write_wav("sparse.wav", sparse_samples)
    lufs2, peak2, _kind2 = ui_sounds._measure_file_levels(sparse)
    assert lufs2 is not None and -50 < lufs2 < 0
    assert peak2 is not None and peak2 > -12


def test_download_resume_lifecycle_after_interrupt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dest = tmp_path / "part.zip.part"
    run = [1]
    ranges: list[str | None] = []

    class _InterruptingResponse(_FakeResponse):
        def read(self, _n: int = -1) -> bytes:
            if run[0] == 1 and self._body:
                body, self._body = self._body, b""
                return body
            raise ConnectionError("simulated interruption")

    def fake_open(request: object) -> _FakeResponse:
        range_header = request.headers.get("Range")  # type: ignore[attr-defined]
        ranges.append(range_header)
        if range_header == "bytes=0-0":
            return _FakeResponse(b"x", total=10, etag="v1")
        if run[0] == 1:
            return _InterruptingResponse(b"hello", status=200)
        assert range_header == "bytes=5-"
        return _FakeResponse(b"world", status=206)

    _patch_opener(monkeypatch, fake_open)
    with pytest.raises(ConnectionError):
        ui_sounds._download_resumable("https://downloads.sonniss.com/x.zip", dest)
    # Validators were written when the download STARTED, partial survived.
    assert dest.read_bytes() == b"hello"
    assert Path(f"{dest}.meta.json").is_file()
    run[0] = 2
    assert ui_sounds._download_resumable("https://downloads.sonniss.com/x.zip", dest) == 10
    assert dest.read_bytes() == b"helloworld"
    assert "bytes=5-" in ranges  # second run really resumed via Range


def test_download_cap_from_content_length_without_range(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dest = tmp_path / "part.zip.part"
    monkeypatch.setattr(ui_sounds, "MAX_SONNISS_DOWNLOAD_BYTES", 100)
    seen: list[str | None] = []

    def fake_open(request: object) -> _FakeResponse:
        seen.append(request.headers.get("Range"))  # type: ignore[attr-defined]
        response = _FakeResponse(b"x" * 500, status=200)
        response.headers = {"Content-Length": "1000000"}
        return response

    _patch_opener(monkeypatch, fake_open)
    with pytest.raises(RuntimeError, match="oversized"):
        ui_sounds._download_resumable("https://downloads.sonniss.com/x.zip", dest)
    assert seen == ["bytes=0-0"]  # refused on the probe, no download request
    assert not dest.exists()


def test_download_streaming_cap_unknown_total(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dest = tmp_path / "part.zip.part"
    monkeypatch.setattr(ui_sounds, "MAX_SONNISS_DOWNLOAD_BYTES", 50)

    def fake_open(request: object) -> _FakeResponse:
        range_header = request.headers.get("Range")  # type: ignore[attr-defined]
        if range_header == "bytes=0-0":
            return _FakeResponse(b"x", status=200)  # no Content-Range/Content-Length
        return _FakeResponse(b"y" * 200, status=200)

    _patch_opener(monkeypatch, fake_open)
    with pytest.raises(RuntimeError, match="oversized"):
        ui_sounds._download_resumable("https://downloads.sonniss.com/x.zip", dest)
    assert not dest.exists()


def test_swap_rolls_back_when_second_rename_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    candidates, raw, _ui = _tree(tmp_path, monkeypatch)
    _cc0_raw(raw, "pack-a")
    for set_id in ("c1", "c2"):
        live = candidates / f"set-{set_id}"
        live.mkdir(parents=True)
        (live / "click.ogg").write_bytes(f"live-{set_id}".encode())
    definition = _build_definition(
        tmp_path,
        {
            "c1": {"ui": {"click": ["pack-a/Lib/click.wav"]}, "battle": {}},
            "c2": {"ui": {"click": ["pack-a/Lib/click.wav"]}, "battle": {}},
        },
    )

    def fake_run(args: list[str]) -> None:
        Path(args[-1]).write_bytes(b"new-file")

    monkeypatch.setattr(ui_sounds, "_run_ffmpeg_args", fake_run)
    real_rename = Path.rename
    calls = {"n": 0}

    def flaky_rename(self: Path, target: Path) -> Path:
        calls["n"] += 1
        if calls["n"] == 4:  # backup c1, backup c2, place c1, place c2 <- boom
            raise OSError("rename boom")
        return real_rename(self, target)

    monkeypatch.setattr(Path, "rename", flaky_rename)
    with pytest.raises(OSError, match="rename boom"):
        ui_sounds._build_sets(definition)
    monkeypatch.undo()
    # Both working sets restored, no staged leftovers, no backup folder.
    assert (candidates / "set-c1" / "click.ogg").read_bytes() == b"live-c1"
    assert (candidates / "set-c2" / "click.ogg").read_bytes() == b"live-c2"
    assert not (candidates / ".sets-old-tmp").exists()


def test_interrupted_swap_restored_before_build(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    candidates, raw, _ui = _tree(tmp_path, monkeypatch)
    # A crashed earlier swap left a backup without a live folder.
    backup = candidates / ".sets-old-tmp" / "set-c1"
    backup.mkdir(parents=True)
    (backup / "click.ogg").write_bytes(b"from-backup")
    pack_dir = raw / "mystery-pack" / "Lib"
    pack_dir.mkdir(parents=True)
    (pack_dir / "click.wav").write_bytes(b"x")  # no licence record: build refuses
    definition = _build_definition(
        tmp_path,
        {"c1": {"ui": {"click": ["mystery-pack/Lib/click.wav"]}, "battle": {}}},
    )
    monkeypatch.setattr(ui_sounds, "_run_ffmpeg_args", lambda _a: None)
    with pytest.raises(ValueError, match="no explicit CC0 or LOCAL ONLY"):
        ui_sounds._build_sets(definition)
    # Restore happened before anything else, despite the refused build.
    assert (candidates / "set-c1" / "click.ogg").read_bytes() == b"from-backup"
    assert not (candidates / ".sets-old-tmp").exists()


def _build_definition(tmp_path: Path, obj: dict[str, object]) -> Path:
    definition = tmp_path / "sets.json"
    definition.write_text(json.dumps(obj), encoding="utf-8")
    return definition


def _cc0_raw(raw: Path, pack: str, filename: str = "click.wav") -> Path:
    pack_dir = raw / pack / "Lib"
    pack_dir.mkdir(parents=True, exist_ok=True)
    (pack_dir / filename).write_bytes(b"x")
    (raw / pack / "SOURCE.txt").write_text("Licence: CC0 1.0\n", encoding="utf-8")
    return pack_dir / filename


def test_build_sets_refuses_origin_without_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    candidates, raw, _ui = _tree(tmp_path, monkeypatch)
    pack_dir = raw / "mystery-pack" / "Lib"
    pack_dir.mkdir(parents=True)
    (pack_dir / "click.wav").write_bytes(b"x")  # no SOURCE.txt at all
    definition = _build_definition(
        tmp_path,
        {"c1": {"ui": {"click": ["mystery-pack/Lib/click.wav"]}, "battle": {}}},
    )
    monkeypatch.setattr(ui_sounds, "_run_ffmpeg_args", lambda _a: None)
    with pytest.raises(ValueError, match="no explicit CC0 or LOCAL ONLY"):
        ui_sounds._build_sets(definition)
    assert not (candidates / "set-c1").exists()
    assert not (candidates / ".sets-build-tmp").exists()


def test_build_sets_interrupted_leaves_live_set_and_marked_staging(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    candidates, raw, _ui = _tree(tmp_path, monkeypatch)
    _cc0_raw(raw, "pack-a")
    live = candidates / "set-c1"
    live.mkdir(parents=True)
    (live / "click.ogg").write_bytes(b"live-old")
    definition = _build_definition(
        tmp_path,
        {
            "c1": {
                "ui": {"click": ["pack-a/Lib/click.wav"]},
                "battle": {"laser": ["pack-a/Lib/click.wav"]},
            }
        },
    )
    calls: list[list[str]] = []

    def flaky_run(args: list[str]) -> None:
        calls.append(args)
        if len(calls) == 2:
            raise RuntimeError("ffmpeg boom")
        Path(args[-1]).write_bytes(b"partial")

    monkeypatch.setattr(ui_sounds, "_run_ffmpeg_args", flaky_run)
    with pytest.raises(RuntimeError, match="ffmpeg boom"):
        ui_sounds._build_sets(definition)
    # The live set the user may be listening to is untouched...
    assert (live / "click.ogg").read_bytes() == b"live-old"
    # ...and the interrupted staging pack already carries the Built-Set marker.
    staging_source = (candidates / ".sets-build-tmp" / "set-c1" / "SOURCE.txt").read_text(
        encoding="utf-8"
    )
    assert "Built-Set: true" in staging_source


def test_build_sets_removes_stale_files_on_swap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    candidates, raw, _ui = _tree(tmp_path, monkeypatch)
    _cc0_raw(raw, "pack-a")
    live = candidates / "set-c1"
    live.mkdir(parents=True)
    (live / "stale.ogg").write_bytes(b"stale")
    (live / "click-9.ogg").write_bytes(b"stale-variant")
    definition = _build_definition(
        tmp_path,
        {"c1": {"ui": {"click": ["pack-a/Lib/click.wav"]}, "battle": {}}},
    )

    def fake_run(args: list[str]) -> None:
        Path(args[-1]).write_bytes(b"set-file")

    monkeypatch.setattr(ui_sounds, "_run_ffmpeg_args", fake_run)
    assert ui_sounds._build_sets(definition) == 0
    assert (live / "click.ogg").is_file()
    assert not (live / "stale.ogg").exists()
    assert not (live / "click-9.ogg").exists()


def test_import_refuses_renamed_copy_of_built_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    candidates, _raw, ui = _tree(tmp_path, monkeypatch)
    copied = candidates / "renamed-pack"
    copied.mkdir(parents=True)
    (copied / "click-1.ogg").write_bytes(b"prepared")
    (copied / "SOURCE.txt").write_text(
        "Licence: CC0 1.0\nBuilt-Set: true - copied from set-c1\n", encoding="utf-8"
    )
    # No raw counterpart exists: the guard must fire before the raw lookup.
    with pytest.raises(ValueError, match="built sound set pack"):
        ui_sounds._import_mapping(_mapping(tmp_path, {"click": ["renamed-pack/click-1.ogg"]}))
    assert not ui.exists() or sorted(p.name for p in ui.iterdir()) == []


def test_import_refuses_pack_without_cc0_record(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    candidates, raw, ui = _tree(tmp_path, monkeypatch)
    pack_raw = raw / "unknown-pack"
    pack_raw.mkdir(parents=True)
    (pack_raw / "click.ogg").write_bytes(b"raw")  # no SOURCE.txt: licence unknown
    prepared = candidates / "unknown-pack"
    prepared.mkdir(parents=True)
    (prepared / "click.ogg").write_bytes(b"prepared")
    with pytest.raises(ValueError, match="no explicit CC0 record"):
        ui_sounds._import_mapping(_mapping(tmp_path, {"click": ["unknown-pack/click.ogg"]}))
    assert not ui.exists() or sorted(p.name for p in ui.iterdir()) == []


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
