"""Prepare CC0 UI sound candidates, then import the chosen ones into the game.

Candidates come from free CC0 packs (see ``SOURCES``; every pack's licence is
verified on its page and recorded in ``raw/<pack>/SOURCE.txt``; a pack that is
not CC0, has no release, or whose page is gone is skipped and reported, and a
pack without a CC0 ``SOURCE.txt`` is never prepared).
``fetch`` downloads the raw files, ``prepare`` levels every raw file to the
candidate loudness, and ``import`` copies the files the user picked (mapping
``{role: ["pack/file.ogg", ...]}``) into ``assets/extra/sfx/ui/`` at the role
loudness, writing ``ui/LICENSES.md``. Loudness targets live in one table,
``frontend/src/shared/audio/uiSoundLevels.json``, shared with the frontend.

Usage: ``uv run python -m scripts.ui_sounds fetch [--pack NAME]``,
``... prepare``, ``... import <mapping.json>``. Stdlib only, plus ffmpeg.
"""

from __future__ import annotations

import argparse
import html as html_module
import io
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parent.parent
LEVELS_PATH = ROOT / "frontend" / "src" / "shared" / "audio" / "uiSoundLevels.json"
SFX_DIR = ROOT / "assets" / "extra" / "sfx"
CANDIDATES_DIR = SFX_DIR / "ui_candidates"
RAW_DIR = CANDIDATES_DIR / "raw"
UI_DIR = SFX_DIR / "ui"
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"
AUDIO_EXTENSIONS = {".ogg", ".wav", ".mp3", ".flac", ".m4a", ".opus"}


@dataclass(frozen=True)
class Source:
    """One candidate pack and how to fetch it."""

    name: str
    kind: str  # kenney | sfxmint | github-release | manual
    page_url: str
    licence: str  # verified CC0 packs start with "CC0"; anything else is skipped
    detail: str = ""  # sfxmint set id, GitHub "owner/repo", or manual instructions


# Licence lines below were verified on each page on 2026-12-21.
SOURCES: tuple[Source, ...] = (
    Source(
        "kenney-ui-audio",
        "kenney",
        "https://kenney.nl/assets/ui-audio",
        "CC0 1.0 (Creative Commons Zero) - kenney.nl/assets/ui-audio",
    ),
    Source(
        "sfxmint-soft",
        "sfxmint",
        "https://sfxmint.com/sets/ui-soft",
        "CC0 1.0 - sfxmint.com/sets/ui-soft (API license field: CC0-1.0)",
        detail="ui-soft",
    ),
    Source(
        "sfxmint-crisp",
        "sfxmint",
        "https://sfxmint.com/sets/ui-crisp",
        "CC0 1.0 - sfxmint.com/sets/ui-crisp (API license field: CC0-1.0)",
        detail="ui-crisp",
    ),
    Source(
        "foleykit-ui",
        "github-release",
        "https://github.com/rudqlsdla/foleykit/releases",
        "CC0 1.0 for rendered sounds - github.com/rudqlsdla/foleykit LICENSE-SOUNDS.md",
        detail="rudqlsdla/foleykit",
    ),
    Source(
        "scifi-oga",
        "manual",
        "https://opengameart.org/content/sci-fi-cyber-ui-sfx-%E2%80%94-free-5-sound-sample-cc0",
        "UNVERIFIED - CC0 claimed by the author announcement; page returned 404 on "
        "2026-12-21, so licence and files could not be verified; skipped",
        detail="Manual step (only after verifying CC0 on the page): re-check the page "
        "above; if it shows a CC0 licence, download the files into "
        "assets/extra/sfx/ui_candidates/raw/scifi-oga/ and add a SOURCE.txt there "
        "with a 'Licence: CC0 ...' line, then fetch/prepare will accept the pack.",
    ),
    Source(
        "scifi-audex",
        "manual",
        "https://audexwav.itch.io/sci-fi-ui-sfx-vol1",
        "Royalty-Free (NOT CC0) - audexwav.itch.io/sci-fi-ui-sfx-vol1; skipped",
        detail="Not CC0 (Royalty-Free) - skipped; do not download this pack for the "
        "candidates pool.",
    ),
)


def load_levels(path: Path = LEVELS_PATH) -> dict[str, float]:
    """Loudness table (role -> LUFS) from ``uiSoundLevels.json``."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"{path}: loudness table must be a JSON object")
    levels: dict[str, float] = {}
    for key, value in raw.items():
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError(f"{path}: bad loudness entry {key!r}: {value!r}")
        levels[key] = float(value)
    return levels


def level_for(role: str, levels: dict[str, float] | None = None) -> float:
    """Target LUFS for a role (``_candidate`` included); unknown role = error."""
    table = levels if levels is not None else load_levels()
    if role not in table:
        raise ValueError(f"unknown UI sound role: {role!r}")
    return table[role]


def target_names(role: str, count: int) -> list[str]:
    """Shipped file names for ``count`` chosen files of one role."""
    if count < 1:
        raise ValueError(f"count must be >= 1, got {count}")
    if count == 1:
        return [f"{role}.ogg"]
    return [f"{role}-{index}.ogg" for index in range(1, count + 1)]


def ffmpeg_args(src: Path, dst: Path, lufs: float) -> list[str]:
    """ffmpeg argv: trim leading silence, loudnorm to ``lufs``, mono 48 kHz ogg."""
    level = f"{lufs:g}"
    return [
        "ffmpeg",
        "-y",
        "-i",
        str(src),
        "-af",
        "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.05,"
        f"loudnorm=I={level}:TP=-1.5:LRA=11",
        "-ac",
        "1",
        "-ar",
        "48000",
        "-c:a",
        "libvorbis",
        "-f",
        "ogg",  # explicit: import temp names must not end in .ogg (manifest gate)
        str(dst),
    ]


def parse_mapping(obj: object, known_roles: set[str]) -> dict[str, list[str]]:
    """Validate an import mapping ``{role: ["pack/file.ogg", ...]}`` (pure).

    Each path must stay inside the prepared candidates area: relative POSIX
    path, at least ``<pack>/<file>.ogg``, no ``raw/`` pack, no ``..``.
    """
    if not isinstance(obj, dict):
        raise ValueError("mapping must be a JSON object {role: [pack/file.ogg, ...]}")
    mapping: dict[str, list[str]] = {}
    for role, files in obj.items():
        if role not in known_roles:
            raise ValueError(f"unknown UI sound role in mapping: {role!r}")
        if not isinstance(files, list) or not files:
            raise ValueError(f"mapping[{role!r}] must be a non-empty list of files")
        cleaned: list[str] = []
        for item in files:
            if not isinstance(item, str) or not item:
                raise ValueError(f"mapping[{role!r}] entries must be non-empty strings")
            if "\\" in item:
                raise ValueError(f"mapping path must use '/' inside ui_candidates: {item!r}")
            path = PurePosixPath(item)
            parts = path.parts
            if (
                path.is_absolute()
                or len(parts) < 2
                or ".." in parts
                or parts[0] == "raw"
                or path.suffix.lower() != ".ogg"
            ):
                raise ValueError(
                    f"mapping path escapes ui_candidates (want <pack>/<file>.ogg): {item!r}"
                )
            cleaned.append(path.as_posix())
        mapping[role] = cleaned
    return mapping


def _get_bytes(url: str, referer: str | None = None, api_key: str | None = None) -> bytes:
    if urllib.parse.urlparse(url).scheme.lower() not in ("http", "https"):
        raise ValueError(f"refusing non-http(s) URL: {url!r}")
    headers = {"User-Agent": USER_AGENT}
    if referer is not None:
        headers["Referer"] = referer
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    request = urllib.request.Request(url, headers=headers)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                data: bytes = response.read()
                return data
        except urllib.error.HTTPError as error:
            # 429 is a quota answer (SFXMint: pass the message on, do not retry).
            if error.code not in (500, 502, 503) or attempt == 3:
                raise
            time.sleep(2 * (attempt + 1))
    raise AssertionError("unreachable")  # pragma: no cover


def _get_json(url: str, referer: str | None = None) -> object:
    return json.loads(_get_bytes(url, referer).decode("utf-8"))


def _unzip(data: bytes, dest: Path) -> int:
    """Unzip ``data`` under ``dest``, skipping any entry that escapes it.

    Zip-slip guard for Windows: reject backslash separators and drive/colon
    names outright, then assert the resolved target stays inside ``dest``.
    """
    dest.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest.resolve()
    written = 0
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for info in archive.infolist():
            name = info.filename
            if info.is_dir() or not name or "\\" in name or ":" in name:
                continue
            parts = PurePosixPath(name).parts
            if not parts or ".." in parts:
                continue
            out = dest.joinpath(*parts)
            if not out.resolve().is_relative_to(dest_resolved):
                continue
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(archive.read(info))
            written += 1
    return written


def _audio_files(folder: Path) -> list[Path]:
    if not folder.is_dir():
        return []
    return sorted(
        p for p in folder.rglob("*") if p.is_file() and p.suffix.lower() in AUDIO_EXTENSIONS
    )


def _write_source_txt(source: Source, pack_dir: Path) -> None:
    pack_dir.mkdir(parents=True, exist_ok=True)
    today = datetime.now(UTC).date().isoformat()
    (pack_dir / "SOURCE.txt").write_text(
        f"Pack: {source.name}\n"
        f"Source: {source.page_url}\n"
        f"Licence: {source.licence}\n"
        f"Downloaded: {today} by scripts/ui_sounds.py fetch\n"
        + (f"Note: {source.detail}\n" if source.detail and source.kind == "manual" else ""),
        encoding="utf-8",
    )


def _fetch_kenney(source: Source, pack_dir: Path) -> str:
    page = html_module.unescape(_get_bytes(source.page_url).decode("utf-8", "replace"))
    match = re.search(r"data-download-id='([^']+)'\s+data-download-url=\"([^\"]+)\"", page)
    if match is None:
        raise ValueError("kenney download link not found on page")
    download_id, download_url = match.group(1), match.group(2)
    link = _get_json(f"{download_url}/{download_id}", referer=source.page_url)
    if not isinstance(link, dict) or not isinstance(link.get("url"), str):
        raise ValueError("kenney download endpoint returned no url")
    _unzip(_get_bytes(link["url"], referer=source.page_url), pack_dir)
    return f"{len(_audio_files(pack_dir))} audio file(s)"


def _fetch_sfxmint(source: Source, pack_dir: Path) -> str:
    data = _get_json(f"https://sfxmint.com/api/v1/sets/{source.detail}")
    if not isinstance(data, dict):
        raise ValueError("sfxmint API returned no object")
    licence = str(data.get("license", ""))
    if "CC0" not in licence:
        raise ValueError(f"sfxmint licence is {licence!r}, not CC0 - skipped")
    urls = data.get("download_urls")
    if not isinstance(urls, dict) or not urls:
        raise ValueError("sfxmint API returned no download_urls")
    pack_dir.mkdir(parents=True, exist_ok=True)
    api_key = os.environ.get("SFXMINT_API_KEY") or None
    for url in urls.values():
        if not isinstance(url, str):
            continue
        name = Path(urllib.parse.urlparse(url).path).name
        try:
            data = _get_bytes(url, api_key=api_key)
        except urllib.error.HTTPError as error:
            if error.code == 429:
                raise ValueError(
                    "SFXMint download limit (429): file downloads need a free "
                    "SFXMINT_API_KEY (3/day, 10/month) - or download the pack ZIP "
                    f"in a browser from {source.page_url} and unzip it into "
                    f"ui_candidates/raw/{source.name}/, then rerun fetch"
                ) from error
            raise
        (pack_dir / name).write_bytes(data)
    return f"{len(_audio_files(pack_dir))} audio file(s)"


def _fetch_github_release(source: Source, pack_dir: Path) -> str:
    try:
        data = _get_json(
            f"https://api.github.com/repos/{source.detail}/releases/latest",
        )
    except urllib.error.HTTPError as error:
        if error.code == 404:
            raise ValueError("no GitHub release found (skipped)") from error
        raise
    assets = data.get("assets") if isinstance(data, dict) else None
    zip_url = next(
        (
            a.get("browser_download_url")
            for a in assets or []
            if isinstance(a, dict) and str(a.get("name", "")).lower().endswith(".zip")
        ),
        None,
    )
    if not isinstance(zip_url, str):
        raise ValueError("latest release has no zip asset (skipped)")
    _unzip(_get_bytes(zip_url), pack_dir)
    kept = 0
    for path in _audio_files(pack_dir):
        if "ui" not in {part.lower() for part in path.relative_to(pack_dir).parts[:-1]}:
            path.unlink()
        else:
            kept += 1
    return f"{kept} ui-pack audio file(s) kept"


_FETCHERS = {
    "kenney": _fetch_kenney,
    "sfxmint": _fetch_sfxmint,
    "github-release": _fetch_github_release,
}


def _licence_is_cc0(pack_dir: Path) -> bool:
    """True when ``pack_dir/SOURCE.txt`` records a CC0 licence (prepare gate)."""
    txt = pack_dir / "SOURCE.txt"
    if not txt.is_file():
        return False
    return any(
        line.upper().startswith("LICENCE: CC0")
        for line in txt.read_text(encoding="utf-8").splitlines()
    )


def _require_ffmpeg() -> str:
    """Path to ffmpeg, or a clear install error - call before any write/delete."""
    found = shutil.which("ffmpeg")
    if found is None:
        raise RuntimeError(
            "ffmpeg not found on PATH - install ffmpeg (with loudnorm/libvorbis) "
            "and rerun; nothing was written"
        )
    return found


def _fetch_one(source: Source) -> bool:
    """Fetch one pack into ``raw/<pack>/``; True when files landed."""
    pack_dir = RAW_DIR / source.name
    # Manual packs never auto-download: they are accepted only when files are
    # already dropped in with a CC0 SOURCE.txt; otherwise skip and say why.
    if source.kind == "manual":
        if _audio_files(pack_dir) and _licence_is_cc0(pack_dir):
            print(f"{source.name}: OK (manual files with CC0 SOURCE.txt already in raw/) - "
                  f"{len(_audio_files(pack_dir))} audio file(s)")
            return True
        print(f"{source.name}: SKIPPED - {source.licence}")
        print(f"  {source.detail}")
        return False
    # SOURCE.txt is written only after a complete fetch, so a pack left
    # half-downloaded by a failed run is refetched, not trusted as present.
    # Audio files without SOURCE.txt are a manual drop (documented manual
    # step): accept them only when the pack's licence starts with "CC0" -
    # an unverified/non-CC0 drop is never accepted.
    if _audio_files(pack_dir) and not (pack_dir / "SOURCE.txt").is_file():
        if not source.licence.startswith("CC0"):
            print(f"{source.name}: SKIPPED - manual files present but licence is not "
                  f"verified CC0 ({source.licence}); pack not accepted")
            return False
        _write_source_txt(source, pack_dir)
        print(f"{source.name}: OK (manual files already in raw/) - "
              f"{len(_audio_files(pack_dir))} audio file(s)")
        return True
    if (pack_dir / "SOURCE.txt").is_file() and _audio_files(pack_dir):
        print(f"{source.name}: already present ({len(_audio_files(pack_dir))} files), skipped")
        return True
    before = set(_audio_files(pack_dir))
    try:
        summary = _FETCHERS[source.kind](source, pack_dir)
        if not _audio_files(pack_dir):
            raise ValueError("zero audio files after download (skipped)")
    except Exception as error:  # keep fetching the other packs; drop partial files
        for path in set(_audio_files(pack_dir)) - before:
            path.unlink(missing_ok=True)
        print(f"{source.name}: SKIPPED/FAILED - {error}")
        return False
    _write_source_txt(source, pack_dir)
    print(f"{source.name}: OK - {summary}")
    return True


def _run_ffmpeg(src: Path, dst: Path, lufs: float) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(ffmpeg_args(src, dst, lufs), capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed for {src}:\n{result.stderr[-2000:]}")


def _prepare_pack(pack: str, candidate_lufs: float) -> int:
    raw_pack = RAW_DIR / pack
    out_pack = CANDIDATES_DIR / pack
    # Licence gate: never prepare a pack without a recorded CC0 licence.
    if not _licence_is_cc0(raw_pack):
        print(f"{pack}: SKIPPED - no CC0 SOURCE.txt in raw/ (licence unverified); not prepared")
        return 0
    files = _audio_files(raw_pack)
    # Fail fast on duplicate stems (case-insensitive on Windows) so prepared
    # and raw stay 1:1 instead of silently overwriting each other.
    stems: dict[str, Path] = {}
    for src in files:
        key = src.stem.lower()
        if key in stems:
            raise ValueError(
                f"{pack}: duplicate audio stem {src.stem!r} ({stems[key]} and {src}); "
                "rename one raw file so prepared and raw stay 1:1"
            )
        stems[key] = src
    count = 0
    for src in files:
        _run_ffmpeg(src, out_pack / f"{src.stem}.ogg", candidate_lufs)
        count += 1
    source_txt = raw_pack / "SOURCE.txt"
    if source_txt.is_file():
        out_pack.mkdir(parents=True, exist_ok=True)
        (out_pack / "SOURCE.txt").write_text(
            source_txt.read_text(encoding="utf-8"), encoding="utf-8"
        )
    print(f"{pack}: prepared {count} file(s)")
    return count


def _source_info(pack: str) -> tuple[str, str]:
    """(source url, licence) for a pack, from its recorded SOURCE.txt."""
    txt = RAW_DIR / pack / "SOURCE.txt"
    source_url, licence = "", ""
    if txt.is_file():
        for line in txt.read_text(encoding="utf-8").splitlines():
            if line.startswith("Source: "):
                source_url = line[len("Source: ") :].strip()
            elif line.startswith("Licence: "):
                licence = line[len("Licence: ") :].strip()
    known = next((s for s in SOURCES if s.name == pack), None)
    return source_url or (known.page_url if known else ""), licence or (
        known.licence if known else ""
    )


def _raw_counterpart(rel: str) -> Path:
    """Raw (unlevelled) file behind a prepared ``<pack>/<file>.ogg`` mapping path."""
    path = PurePosixPath(rel)
    pack_dir = RAW_DIR / path.parts[0]
    stem = Path(path.name).stem
    matches = [p for p in _audio_files(pack_dir) if p.stem == stem]
    if not matches:
        raise ValueError(f"no raw source file for mapping entry {rel!r} (pack {path.parts[0]!r})")
    return sorted(matches)[0]


def _import_mapping(mapping_path: Path) -> int:
    _require_ffmpeg()  # before any write or delete
    levels = load_levels()
    known_roles = set(levels) - {"_candidate"}
    mapping = parse_mapping(
        json.loads(mapping_path.read_text(encoding="utf-8")), known_roles
    )
    # Validate everything before any write.
    plan: list[tuple[str, str, Path, str]] = []  # role, target name, raw src, mapping rel
    for role, files in mapping.items():
        for rel, target in zip(files, target_names(role, len(files)), strict=True):
            prepared = CANDIDATES_DIR.joinpath(*PurePosixPath(rel).parts)
            if not prepared.is_file():
                raise ValueError(f"prepared candidate missing: {rel!r}")
            plan.append((role, target, _raw_counterpart(rel), rel))
    licence_lines: dict[str, list[str]] = {}
    for role, _target, _src, rel in plan:
        pack = PurePosixPath(rel).parts[0]
        url, licence = _source_info(pack)
        licence_lines.setdefault(role, []).append(
            f"- {role}: `{rel}` (raw: `{_src.name}`) - {url} - {licence}"
        )
    UI_DIR.mkdir(parents=True, exist_ok=True)
    # Render to temp names first; only when every ffmpeg succeeded do we
    # delete the old role files and rename the replacements into place.
    # A failure leaves the existing ui/<role>*.ogg and LICENSES.md untouched.
    rendered: list[tuple[Path, Path]] = []  # (temp file, final file)
    try:
        for role, target, src, _rel in plan:
            tmp = UI_DIR / f".{target}.tmp"
            rendered.append((tmp, UI_DIR / target))
            _run_ffmpeg(src, tmp, level_for(role, levels))
    except Exception:
        for tmp, _final in rendered:
            tmp.unlink(missing_ok=True)
        raise
    for role in mapping:
        for old in list(UI_DIR.glob(f"{role}.ogg")) + list(UI_DIR.glob(f"{role}-*.ogg")):
            if old.is_file():
                old.unlink(missing_ok=True)
    for (tmp, final), (role, _target, src, _rel) in zip(
        rendered, plan, strict=True
    ):
        tmp.replace(final)
        print(f"{role}: {src} -> ui/{final.name} @ {level_for(role, levels):g} LUFS")
    licences_path = UI_DIR / "LICENSES.md"
    kept = [
        line
        for line in (
            licences_path.read_text(encoding="utf-8").splitlines()
            if licences_path.is_file()
            else []
        )
        if not any(line.startswith(f"- {role}:") for role in mapping)
    ]
    header = "# UI sound licences" if not kept else ""
    new_lines = [line for lines in licence_lines.values() for line in lines]
    body = "\n".join(kept + ([header] if header else []) + new_lines)
    licences_path.write_text(body + "\n", encoding="utf-8")
    print(f"wrote {licences_path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="ui_sounds",
        description="Fetch CC0 UI sound packs, level them, import chosen files.",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    fetch_parser = sub.add_parser(
        "fetch", help="download packs into ui_candidates/raw/<pack>/ (skips present packs)"
    )
    fetch_parser.add_argument("--pack", choices=[s.name for s in SOURCES], default=None)
    sub.add_parser("prepare", help="level raw/<pack>/* to ui_candidates/<pack>/<stem>.ogg")
    import_parser = sub.add_parser(
        "import", help="copy mapped candidates into ui/<role>[-n].ogg at role loudness"
    )
    import_parser.add_argument("mapping", help="mapping JSON file {role: [pack/file.ogg]}")
    args = parser.parse_args(argv)

    if args.command == "fetch":
        sources = [s for s in SOURCES if args.pack in (None, s.name)]
        ok = [_fetch_one(s) for s in sources]
        skipped = [s.name for s, landed in zip(sources, ok, strict=True) if not landed]
        skipped_list = ", ".join(skipped)
        print("fetch summary: " + ("all packs OK" if not skipped else f"skipped {skipped_list}"))
        return 1 if args.pack is not None and not all(ok) else 0
    if args.command == "prepare":
        if not RAW_DIR.is_dir():
            print(f"no raw packs under {RAW_DIR} - run fetch first")
            return 1
        _require_ffmpeg()  # before any write
        candidate = level_for("_candidate")
        for pack_dir in sorted(p for p in RAW_DIR.iterdir() if p.is_dir()):
            _prepare_pack(pack_dir.name, candidate)
        return 0
    return _import_mapping(Path(args.mapping))


if __name__ == "__main__":
    sys.exit(main())
