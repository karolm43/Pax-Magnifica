"""Prepare UI sound candidates, then import the chosen ones into the game.

Candidates come from free CC0 packs (see ``SOURCES``; every pack's licence is
verified on its page and recorded in ``raw/<pack>/SOURCE.txt``; a pack that is
not CC0, has no release, or whose page is gone is skipped and reported, and a
pack without a CC0 ``SOURCE.txt`` is never prepared) and from **local-only**
packs (Sonniss GDC bundles: royalty-free use inside a project, but the sounds
may not be supplied or distributed as sound effects - also modified - so in
this public repository they may live only in the git-ignored
``ui_candidates/`` folder, never in tracked ``assets/``; see ``local_only``).
``fetch`` downloads the raw files (Sonniss parts download resumably into the
ignored folder), ``prepare`` levels every raw file to the candidate loudness,
``build-sets`` renders the audition sets C1/C2/C3 from
``ui_candidates/sets.json`` into ``ui_candidates/set-c<N>/`` at per-role
loudness, and ``import`` copies the files the user picked (mapping
``{role: ["pack/file.ogg", ...]}``) into ``assets/extra/sfx/ui/`` at the role
loudness, writing ``ui/LICENSES.md`` - ``import`` refuses local-only packs
and built sets. The guards fail closed on records: only an explicit CC0
``SOURCE.txt`` counts as CC0, and a built set is never importable (its
``Built-Set:`` marker travels with the folder, whatever it is renamed to).
A hand-edited false CC0 record is out of reach of this script - the records
are the trust boundary. Loudness targets live in one table,
``frontend/src/shared/audio/uiSoundLevels.json``, shared with the frontend.

Usage: ``uv run python -m scripts.ui_sounds fetch [--pack NAME]``,
``... prepare``, ``... build-sets``, ``... import <mapping.json>``.
Stdlib only, plus ffmpeg.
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
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any, cast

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
    kind: str  # kenney | sfxmint | github-release | manual | sonniss
    page_url: str
    licence: str  # verified CC0 packs start with "CC0"; anything else is skipped
    detail: str = (
        ""  # sfxmint set id, GitHub "owner/repo", manual instructions, or Sonniss zip filename
    )
    local_only: bool = False  # may only live in git-ignored ui_candidates/; never importable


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
    # Sonniss #GameAudioGDC 2026 bundle (licence v2.0, effective 2026-08-27,
    # verified at https://sonniss.com/gdc-bundle-license/ on 2026-12-22):
    # royalty-free use in unlimited projects, no attribution, but the sounds
    # may NOT be distributed/supplied as sound effects, also modified. This
    # repository is public, so these packs are LOCAL ONLY: git-ignored
    # ui_candidates/ only, never committed, never imported into tracked assets.
    *(
        Source(
            f"sonniss-2026-part{part}",
            "sonniss",
            "https://gdc.sonniss.com",
            "LOCAL ONLY - Sonniss #GameAudioGDC bundle licence v2.0 "
            "(https://sonniss.com/gdc-bundle-license/): royalty-free use in a "
            "project, no attribution, but no supplying the sounds as sound "
            "effects (also modified); keep in git-ignored ui_candidates/, "
            "never commit or import into tracked assets",
            detail=f"Sonniss.com-GDC2026-GameAudioBundle{part}of5.zip",
            local_only=True,
        )
        for part in range(1, 6)
    ),
)

# Battle sound names, mirroring ``SoundName`` / ``BATTLE_SOUND_LABELS`` in
# ``frontend/src/domains/battle/battleSound.ts`` (guarded by
# ``tests/test_ui_sounds_script.py``, which parses that file).
BATTLE_SOUND_NAMES: tuple[str, ...] = (
    "fleetEnter", "warp", "arrive", "arriveHeavy", "dockForge", "laser", "plasma",
    "flak", "impact", "explosion", "explosionHeavy", "sustain", "warSunEnter",
    "sunfire", "missile", "assaultCannon", "retreatHorn", "retreat", "diceThrow",
    "diceClack", "rifle", "rifleShot", "mechCannon", "groundBlast", "bulletHit",
    "armorHit", "infantryDeath", "bodyFall", "mechPowerDown", "mechCollapse",
    "mechStep", "dropPod", "podLand",
)  # fmt: skip

SOUND_SET_IDS: tuple[str, ...] = ("c1", "c2", "c3")
# One loudness for every battle role in every set, so sets compare per role by
# character, not volume (ui roles use uiSoundLevels.json per role instead).
BATTLE_LUFS = -20.0
SETS_PATH = CANDIDATES_DIR / "sets.json"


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


def _extract_audio_zip(zip_path: Path, dest: Path) -> int:
    """Extract only audio files from an untrusted zip into ``dest``.

    ``dest`` must be a fresh folder (created here). Entries with backslash or
    colon separators, ``..`` parts, or a target resolving outside ``dest``
    are refused; non-audio entries are skipped entirely. Nothing from the
    archive is ever executed.
    """
    if dest.exists() and any(dest.iterdir()):
        raise ValueError(f"refusing to extract into non-empty folder: {dest}")
    dest.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest.resolve()
    written = 0
    with zipfile.ZipFile(zip_path) as archive:
        for info in archive.infolist():
            name = info.filename
            if info.is_dir() or not name or "\\" in name or ":" in name:
                continue
            if Path(name).suffix.lower() not in AUDIO_EXTENSIONS:
                continue
            parts = PurePosixPath(name).parts
            if not parts or ".." in parts:
                continue
            out = dest.joinpath(*parts)
            if not out.resolve().is_relative_to(dest_resolved):
                continue
            out.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as src, out.open("wb") as dst:
                shutil.copyfileobj(src, dst, length=1024 * 1024)
            written += 1
    return written


def _content_range_total(response: object) -> int | None:
    header = response.headers.get("Content-Range")  # type: ignore[attr-defined]
    if not header or "/" not in header:
        return None
    tail = header.rsplit("/", 1)[-1].strip()
    return int(tail) if tail.isdigit() else None


# Sonniss parts are <2 GB; cap is a sanity ceiling far above any real part.
MAX_SONNISS_DOWNLOAD_BYTES = 4 * 1024 * 1024 * 1024


def _validate_sonniss_url(url: str) -> None:
    """Only sonniss.com hosts are ever fetched by the Sonniss fetcher."""
    parsed = urllib.parse.urlparse(url)
    host = (parsed.hostname or "").lower()
    if parsed.scheme.lower() not in ("http", "https") or not (
        host == "sonniss.com" or host.endswith(".sonniss.com")
    ):
        raise ValueError(f"refusing non-Sonniss URL: {url!r}")


class _SonnissRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Redirects of a Sonniss download may only land on Sonniss hosts."""

    def redirect_request(
        self,
        req: urllib.request.Request,
        fp: Any,
        code: int,
        msg: str,
        headers: Any,
        newurl: str,
    ) -> urllib.request.Request | None:
        _validate_sonniss_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open_sonniss(request: urllib.request.Request, timeout: int) -> Any:
    opener = urllib.request.build_opener(_SonnissRedirectHandler())
    return opener.open(request, timeout=timeout)


def _download_meta_path(dest: Path) -> Path:
    return Path(f"{dest}.meta.json")


def _read_download_meta(dest: Path) -> dict[str, object] | None:
    path = _download_meta_path(dest)
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _delete_download_artifacts(dest: Path) -> None:
    dest.unlink(missing_ok=True)
    _download_meta_path(dest).unlink(missing_ok=True)


def _download_resumable(url: str, dest: Path) -> int:
    """Stream ``url`` to ``dest``, resuming from a ``dest`` partial via Range.

    A generic User-Agent only (no personal data). The URL and every redirect
    must stay on sonniss.com hosts. A partial is resumed only when its
    recorded ETag/Last-Modified still matches the server's (a sidecar
    ``<dest>.meta.json``); a changed or unrecorded partial is discarded and
    restarted. Sizes over ``MAX_SONNISS_DOWNLOAD_BYTES`` are refused before
    writing, and an incomplete download deletes the bad partial. Raises
    before writing when free disk cannot hold the remainder.
    """
    _validate_sonniss_url(url)
    dest.parent.mkdir(parents=True, exist_ok=True)
    have = dest.stat().st_size if dest.is_file() else 0
    # Probe the total with a 1-byte range so a resume never trusts a stale size.
    probe_headers = {"User-Agent": USER_AGENT, "Referer": "https://gdc.sonniss.com/"}
    probe = urllib.request.Request(url, headers={**probe_headers, "Range": "bytes=0-0"})
    with _open_sonniss(probe, timeout=60) as response:
        total = _content_range_total(response)
        if total is None:
            # A 200 answer to the range probe carries the full size here.
            content_length = response.headers.get("Content-Length")
            total = int(content_length) if content_length and content_length.isdigit() else None
        etag = response.headers.get("ETag")
        last_modified = response.headers.get("Last-Modified")
    if total is not None and total > MAX_SONNISS_DOWNLOAD_BYTES:
        raise RuntimeError(
            f"refusing oversized download {url}: {total} bytes over the "
            f"{MAX_SONNISS_DOWNLOAD_BYTES}-byte cap"
        )
    meta = _read_download_meta(dest)
    validators_match = bool(
        meta
        and (
            (etag and meta.get("etag") == etag)
            or (not etag and last_modified and meta.get("last_modified") == last_modified)
        )
    )
    if have > 0 and not validators_match:
        _delete_download_artifacts(dest)  # changed file or unrecorded partial: restart
        have = 0
    if total is not None and have == total and have > 0:
        return total
    if total is not None and have > total:
        _delete_download_artifacts(dest)
        have = 0
    if total is not None:
        free = shutil.disk_usage(dest.parent).free
        if free < (total - have) + 100 * 1024 * 1024:
            raise RuntimeError(
                f"not enough free disk for {url}: need {total - have} more "
                f"bytes in {dest.parent}, have {free}"
            )
    # Validators land BEFORE the transfer starts, so a download interrupted
    # midway leaves a resumable partial whose sidecar already matches.
    _download_meta_path(dest).write_text(
        json.dumps({"etag": etag, "last_modified": last_modified, "total": total}),
        encoding="utf-8",
    )
    headers = dict(probe_headers)
    if have > 0:
        headers["Range"] = f"bytes={have}-"
    request = urllib.request.Request(url, headers=headers)
    oversized = False
    with _open_sonniss(request, timeout=120) as response:
        if have > 0 and getattr(response, "status", None) != 206:
            have = 0  # server ignored Range (200): restart from scratch
        mode = "ab" if have > 0 else "wb"
        seen = have
        with dest.open(mode) as out:
            while chunk := response.read(1024 * 1024):
                seen += len(chunk)
                if seen > MAX_SONNISS_DOWNLOAD_BYTES:
                    oversized = True
                    break
                out.write(chunk)
    if oversized:
        _delete_download_artifacts(dest)
        raise RuntimeError(
            f"refusing oversized download {url}: over {MAX_SONNISS_DOWNLOAD_BYTES} bytes"
        )
    size = dest.stat().st_size if dest.is_file() else 0
    if total is not None and size != total:
        _delete_download_artifacts(dest)
        raise RuntimeError(f"download incomplete for {url}: {size} of {total} bytes")
    if size > MAX_SONNISS_DOWNLOAD_BYTES:
        _delete_download_artifacts(dest)
        raise RuntimeError(f"refusing oversized download {url}: {size} bytes")
    return size


def _fetch_sonniss(source: Source, pack_dir: Path) -> str:
    """Download one Sonniss part resumably and extract audio into ``pack_dir``.

    The zip lands in ``raw/<pack>.zip.part`` (resumable), extracts into a new
    staging folder (audio only), then renames to ``pack_dir``; the zip is
    deleted only after a successful extract.
    """
    if "/" in source.detail or "\\" in source.detail or not source.detail.lower().endswith(".zip"):
        raise ValueError(f"bad Sonniss zip filename: {source.detail!r}")
    url = f"https://downloads.sonniss.com/{urllib.parse.quote(source.detail)}"
    zip_path = RAW_DIR / f"{source.name}.zip.part"
    _download_resumable(url, zip_path)
    staging = RAW_DIR / f".{source.name}.extract"
    if staging.exists():
        shutil.rmtree(staging)
    try:
        written = _extract_audio_zip(zip_path, staging)
        if written == 0:
            raise ValueError("zero audio files in Sonniss zip")
        if pack_dir.exists() and any(pack_dir.iterdir()):
            raise ValueError(f"pack folder already exists and is not empty: {pack_dir}")
        pack_dir.mkdir(parents=True, exist_ok=True)
        for child in staging.iterdir():
            child.rename(pack_dir / child.name)
        staging.rmdir()
    except Exception:
        # A bad archive must not leave a resumable-looking .part behind.
        _delete_download_artifacts(zip_path)
        raise
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
    _delete_download_artifacts(zip_path)
    return f"{written} audio file(s) (local only)"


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
    "sonniss": _fetch_sonniss,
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


def _licence_is_local_only(pack_dir: Path) -> bool:
    """True when ``pack_dir/SOURCE.txt`` marks the pack LOCAL ONLY (never tracked assets)."""
    txt = pack_dir / "SOURCE.txt"
    if not txt.is_file():
        return False
    return any(
        line.upper().startswith("LICENCE: LOCAL ONLY")
        for line in txt.read_text(encoding="utf-8").splitlines()
    )


def _licence_allows_prepare(pack_dir: Path) -> bool:
    """CC0 packs and local-only packs may be prepared (into ignored candidates only)."""
    return _licence_is_cc0(pack_dir) or _licence_is_local_only(pack_dir)


def _is_built_set_pack(pack: str) -> bool:
    """True when ``pack`` is build-sets output (by name or by its marker).

    The ``Built-Set:`` line in the prepared pack's ``SOURCE.txt`` travels
    with a renamed/copied folder, so a copy under another name is still a
    built set - and built sets are never importable into tracked assets.
    """
    if pack in {f"set-{set_id}" for set_id in SOUND_SET_IDS}:
        return True
    for folder in (CANDIDATES_DIR / pack, RAW_DIR / pack):
        txt = folder / "SOURCE.txt"
        if txt.is_file() and any(
            line.upper().startswith("BUILT-SET:")
            for line in txt.read_text(encoding="utf-8").splitlines()
        ):
            return True
    return False


def _pack_is_local_only(pack: str) -> bool:
    """True when a prepared/raw pack must never reach tracked ``assets/``.

    Checks the known source registry, built-set markers, the raw
    ``SOURCE.txt`` and the prepared pack's own ``SOURCE.txt`` (built sets
    copy their origin licences there), so a local-only derivative is refused
    whoever built it.
    """
    if _is_built_set_pack(pack):
        return True
    known = next((s for s in SOURCES if s.name == pack), None)
    if known is not None and known.local_only:
        return True
    if _licence_is_local_only(RAW_DIR / pack):
        return True
    return _licence_is_local_only(CANDIDATES_DIR / pack)


def _require_importable_pack(pack: str) -> None:
    """Fail-closed import gate for one pack (runs before any raw lookup).

    Only an explicit CC0 record in ``raw/<pack>/SOURCE.txt`` counts as CC0;
    a missing, unknown or local-only record is refused, and a built sound
    set is refused outright however it was renamed or copied.
    """
    if _is_built_set_pack(pack):
        raise ValueError(
            f"refusing to import built sound set pack {pack!r} into tracked "
            "assets (build-sets output is audition-only, whatever the folder "
            "is named; the repository is public)"
        )
    if _pack_is_local_only(pack):
        raise ValueError(
            f"refusing to import local-only pack {pack!r} into tracked "
            "assets (its licence forbids supplying the sounds as sound "
            "effects, also modified; the repository is public)"
        )
    if not _licence_is_cc0(RAW_DIR / pack):
        raise ValueError(
            f"refusing to import pack {pack!r}: no explicit CC0 record in "
            f"raw/{pack}/SOURCE.txt (fail closed: missing or unknown "
            "licence is never treated as free)"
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
            print(
                f"{source.name}: OK (manual files with CC0 SOURCE.txt already in raw/) - "
                f"{len(_audio_files(pack_dir))} audio file(s)"
            )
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
            print(
                f"{source.name}: SKIPPED - manual files present but licence is not "
                f"verified CC0 ({source.licence}); pack not accepted"
            )
            return False
        _write_source_txt(source, pack_dir)
        print(
            f"{source.name}: OK (manual files already in raw/) - "
            f"{len(_audio_files(pack_dir))} audio file(s)"
        )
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
    # Licence gate: never prepare a pack without a recorded CC0 or LOCAL ONLY
    # licence. Prepared output always lands in git-ignored ui_candidates/.
    if not _licence_allows_prepare(raw_pack):
        print(
            f"{pack}: SKIPPED - no CC0/LOCAL ONLY SOURCE.txt in raw/ "
            "(licence unverified); not prepared"
        )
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


def _parse_layer(obj: object, where: str) -> dict[str, object]:
    """Normalise one set layer (``"raw/<file>"`` shorthand or an object)."""
    if isinstance(obj, str):
        obj = {"src": obj}
    if not isinstance(obj, dict):
        raise ValueError(f"{where}: layer must be a path string or an object")
    unknown = set(obj) - {"src", "delay_ms", "gain_db", "start_ms", "duration_ms"}
    if unknown:
        raise ValueError(f"{where}: unknown layer keys {sorted(unknown)}")
    src = obj.get("src")
    if not isinstance(src, str) or not src or "\\" in src:
        raise ValueError(f"{where}: layer src must be a '/' relative path under raw/")
    path = PurePosixPath(src)
    parts = path.parts
    if (
        path.is_absolute()
        or len(parts) < 2
        or ".." in parts
        or path.suffix.lower() not in AUDIO_EXTENSIONS
    ):
        raise ValueError(f"{where}: layer src escapes raw/ or is not audio: {src!r}")

    def _num(key: str, default: float, lo: float, hi: float) -> float:
        value = obj.get(key, default)
        if (
            isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not math.isfinite(value)
        ):
            raise ValueError(f"{where}: layer {key} must be a number")
        if not lo <= value <= hi:
            raise ValueError(f"{where}: layer {key}={value} outside [{lo:g}, {hi:g}]")
        return float(value)

    duration = obj.get("duration_ms")
    if duration is not None and (
        isinstance(duration, bool)
        or not isinstance(duration, (int, float))
        or not math.isfinite(duration)
        or duration <= 0
    ):
        raise ValueError(f"{where}: layer duration_ms must be a positive number or null")
    return {
        "src": path.as_posix(),
        "delay_ms": _num("delay_ms", 0, 0, 5000),
        "gain_db": _num("gain_db", 0, -24, 24),
        "start_ms": _num("start_ms", 0, 0, 600000),
        "duration_ms": float(duration) if duration is not None else None,
    }


def parse_set_definition(
    obj: object, ui_roles: set[str], battle_names: set[str] | None = None
) -> dict[str, dict[str, dict[str, list[list[dict[str, object]]]]]]:
    """Validate a ``sets.json`` definition (pure).

    Shape: ``{set_id: {"ui": {role: [variant, ...]}, "battle": {name: [...]}}}``
    where a variant is one layer or a list of layers (see ``_parse_layer``).
    Every set may omit roles - a missing role is a gap the frontend falls
    back from, never a silent substitution.
    """
    battles = battle_names if battle_names is not None else set(BATTLE_SOUND_NAMES)
    if not isinstance(obj, dict) or not obj:
        raise ValueError("sets definition must be a non-empty JSON object {set: {...}}")
    out: dict[str, dict[str, dict[str, list[list[dict[str, object]]]]]] = {}
    for set_id, sections in obj.items():
        if set_id not in SOUND_SET_IDS:
            raise ValueError(
                f"unknown sound set: {set_id!r} (want one of {', '.join(SOUND_SET_IDS)})"
            )
        if not isinstance(sections, dict) or not sections:
            raise ValueError(f"set {set_id!r} must be an object with ui/battle sections")
        unknown_sections = set(sections) - {"ui", "battle"}
        if unknown_sections:
            raise ValueError(f"set {set_id!r}: unknown sections {sorted(unknown_sections)}")
        parsed_sections: dict[str, dict[str, list[list[dict[str, object]]]]] = {}
        for kind, known in (("ui", ui_roles), ("battle", battles)):
            roles = sections.get(kind, {})
            if not isinstance(roles, dict):
                raise ValueError(f"set {set_id!r} {kind}: must be an object {{role: [variants]}}")
            parsed_roles: dict[str, list[list[dict[str, object]]]] = {}
            for role, variants in roles.items():
                if role not in known:
                    raise ValueError(f"set {set_id!r} {kind}: unknown role {role!r}")
                if not isinstance(variants, list) or not variants:
                    raise ValueError(
                        f"set {set_id!r} {kind}.{role}: non-empty variant list required"
                    )
                parsed_variants: list[list[dict[str, object]]] = []
                for index, variant in enumerate(variants):
                    where = f"set {set_id!r} {kind}.{role} variant {index + 1}"
                    layers = variant if isinstance(variant, list) else [variant]
                    if not layers:
                        raise ValueError(f"{where}: variant needs at least one layer")
                    parsed_variants.append([_parse_layer(layer, where) for layer in layers])
                parsed_roles[role] = parsed_variants
            parsed_sections[kind] = parsed_roles
        out[set_id] = parsed_sections
    return out


def _loudnorm_filter(lufs: float, measured: dict[str, str] | None = None) -> str:
    """One-pass loudnorm, or a measured (second-pass) loudnorm when given."""
    level = f"{lufs:g}"
    if measured is None:
        return f"loudnorm=I={level}:TP=-1.5:LRA=11"
    return (
        f"loudnorm=I={level}:TP=-1.5:LRA=11:measured_I={measured['input_i']}"
        f":measured_TP={measured['input_tp']}:measured_LRA={measured['input_lra']}"
        f":measured_thresh={measured['input_thresh']}:offset={measured['target_offset']}"
        ":linear=false"
    )


def set_ffmpeg_args(
    sources: list[Path],
    layers: list[dict[str, object]],
    dst: Path,
    lufs: float,
    measured: dict[str, str] | None = None,
    extra_gain_db: float = 0.0,
    limiter: bool = False,
) -> list[str]:
    """ffmpeg argv rendering one set variant: per-layer trim/delay/gain, mix,
    loudnorm to ``lufs``, short fades, mono 48 kHz ogg."""
    if not sources or len(sources) != len(layers):
        raise ValueError("sources and layers must be non-empty and aligned")
    gain_filter = f"volume={extra_gain_db:g}dB," if extra_gain_db else ""
    # level=false: no auto makeup gain after limiting (it would undo the cap).
    limiter_filter = "alimiter=limit=0.891:attack=5:release=100:level=false," if limiter else ""
    post = (
        f"{_loudnorm_filter(lufs, measured)},{gain_filter}{limiter_filter}"
        "afade=t=in:st=0:d=0.005,areverse,afade=t=in:st=0:d=0.03,areverse"
    )
    chains: list[str] = []
    labels: list[str] = []
    for index, layer in enumerate(layers):
        filters = [
            "aresample=48000",
            "silenceremove=start_periods=1:start_threshold=-50dB:start_silence=0.05",
        ]
        start = float(layer["start_ms"])  # type: ignore[arg-type]
        duration = layer["duration_ms"]
        if start > 0 or duration is not None:
            start_s = start / 1000
            if duration is not None:
                filters.append(f"atrim=start={start_s:g}:end={start_s + float(duration) / 1000:g}")  # type: ignore[arg-type]
            else:
                filters.append(f"atrim=start={start_s:g}")
        filters.append("asetpts=PTS-STARTPTS")
        delay = float(layer["delay_ms"])  # type: ignore[arg-type]
        if delay > 0:
            filters.append(f"adelay={delay:g}:all=1")
        gain_db = float(layer["gain_db"])  # type: ignore[arg-type]
        if gain_db != 0:
            filters.append(f"volume={gain_db:g}dB")
        label = f"a{index}"
        chains.append(f"[{index}:a]{','.join(filters)}[{label}]")
        labels.append(f"[{label}]")
    if len(layers) == 1:
        mix = f"{chains[0].rsplit('[a0]', 1)[0]},{post}[aout]"
        filter_complex = mix
    else:
        joined = "".join(labels)
        filter_complex = (
            ";".join(chains) + f";{joined}amix=inputs={len(layers)}:normalize=0,{post}[aout]"
        )
    args = ["ffmpeg", "-y"]
    for src in sources:
        args += ["-i", str(src)]
    args += [
        "-filter_complex",
        filter_complex,
        "-map",
        "[aout]",
        "-ac",
        "1",
        "-ar",
        "48000",
        "-c:a",
        "libvorbis",
        "-f",
        "ogg",
        str(dst),
    ]
    return args


def _run_ffmpeg_args(args: list[str]) -> None:
    result = subprocess.run(args, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed:\n{result.stderr[-2000:]}")


def _probe_duration(path: Path) -> float:
    """Duration in seconds via ffprobe (0.0 when unprobeable)."""
    try:
        result = subprocess.run(
            [
                "ffprobe",
                "-v",
                "quiet",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                str(path),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        return float(result.stdout.strip())
    except (OSError, subprocess.SubprocessError, ValueError):
        return 0.0


def _measure_loudnorm(path: Path) -> dict[str, str] | None:
    """Measured loudnorm stats for ``path`` (None only when unmeasurable).

    One method for every file, including very short ones (<400 ms, whose
    single-play integrated loudness gates to -inf): files shorter than 3 s
    are looped to at least 3.2 s before measuring, so integrated loudness
    is always finite and comparable across files and roles.
    """
    args = ["ffmpeg", "-hide_banner"]
    if _probe_duration(path) < 3.0:
        args += ["-stream_loop", "100", "-i", str(path), "-t", "3.2"]
    else:
        args += ["-i", str(path)]
    args += ["-af", "loudnorm=print_format=json", "-f", "null", "-"]
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    match = re.search(r"\{\s*\"input_i\".*?\}", result.stderr, re.S)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except ValueError:
        return None
    if not isinstance(data, dict) or data.get("input_i") in (None, "-inf"):
        return None
    return {str(k): str(v) for k, v in data.items()}


def _write_set_source_txt(pack_dir: Path, set_id: str, packs: set[str], local: bool) -> None:
    """Write a built set's SOURCE.txt (Built-Set marker first, always)."""
    pack_dir.mkdir(parents=True, exist_ok=True)
    lines = [
        f"Pack: set-{set_id}",
        "Source: built by scripts/ui_sounds.py build-sets from sets.json",
        "Built-Set: true - audition-only build-sets output; never importable "
        "into tracked assets, whatever folder it is renamed or copied to",
    ]
    if local:
        lines.append(
            "Licence: LOCAL ONLY - built from a local-only pack (see raw/ "
            "SOURCE.txt); the licence forbids supplying the sounds as "
            "sound effects, also modified; never commit or import"
        )
    else:
        lines.append("Licence: CC0 1.0 - built only from CC0 packs (see raw/ SOURCE.txt)")
    for pack in sorted(packs):
        url, licence = _source_info(pack)
        lines.append(f"Origin: {pack} - {url} - {licence}")
    (pack_dir / "SOURCE.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def _limiting_needed_db(lufs: float, peak_db: float, target: float) -> float:
    """Peak limiting (dB) needed to bring a file from ``lufs`` to ``target``.

    Gaining by ``target - lufs`` pushes the peak to ``peak_db + gain``; what
    exceeds the -1.5 dB ceiling must be held back by the limiter.
    """
    return max(0.0, peak_db + (target - lufs) + 1.5)


def _measure_peak(path: Path) -> float | None:
    """Sample peak (max_volume, dBFS) via volumedetect; None if unmeasurable."""
    try:
        result = subprocess.run(
            ["ffmpeg", "-hide_banner", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
            capture_output=True,
            text=True,
            timeout=120,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    match = re.search(r"max_volume:\s*(-inf|-?[\d.]+) dB", result.stderr)
    if not match or match.group(1) == "-inf":
        return None
    return float(match.group(1))


def _measure_file_levels(path: Path) -> tuple[float | None, float | None, str]:
    """(integrated LUFS, peak dB, peak kind) for a rendered file.

    The peak kind labels loudnorm's true-peak reading as ``"true peak"`` and
    the volumedetect fallback (used only when loudnorm has no reading) as
    ``"sample peak"`` - the two are not the same number.
    """
    measured = _measure_loudnorm(path)
    if measured is None:
        return None, _measure_peak(path), "sample peak"
    try:
        return float(measured["input_i"]), float(measured["input_tp"]), "true peak"
    except (KeyError, ValueError):
        return None, _measure_peak(path), "sample peak"


def _level_set_loudness(entries: list[dict[str, object]]) -> dict[str, object]:
    """Bring every variant to its role target (current sound's level, or the
    levels-table default where no current file exists).

    Every file is measured with the loop-to-3 s integrated method
    (``_measure_file_levels``) - no gated exceptions. A variant that misses
    its target is re-rendered with the exact gain correction plus a gentle
    peak limiter on the transients that would clip (``_limiting_needed_db``
    estimates how much limiting that takes; >8 dB is reported as an
    exception for replacement instead of being silently crushed). Roles are
    never turned down to fit their sparsest variant. Mutates files in place.
    """
    for entry in entries:
        lufs, peak, peak_kind = _measure_file_levels(Path(str(entry["dst"])))
        entry["lufs"] = lufs
        entry["peak_db"] = peak
        entry["peak_kind"] = peak_kind
        entry["limiting_db"] = 0.0
    by_role: dict[tuple[str, str], list[dict[str, object]]] = {}
    for entry in entries:
        by_role.setdefault((str(entry["kind"]), str(entry["role"])), []).append(entry)
    role_reports: list[dict[str, object]] = []
    exceptions: list[str] = []
    for (kind, role), group in sorted(by_role.items()):
        target = float(group[0]["target"])  # type: ignore[arg-type]
        for entry in group:
            # Gains accumulate across passes: every pass re-renders from the
            # raw sources, so the correction must be the total applied gain,
            # not just this pass's increment.
            applied_gain = 0.0
            for _pass in range(5):
                if entry["lufs"] is None or entry["peak_db"] is None:
                    break
                gain = target - float(entry["lufs"])  # type: ignore[arg-type]
                if abs(gain) <= 0.5:
                    break
                limiting = _limiting_needed_db(
                    float(str(entry["lufs"])),
                    float(str(entry["peak_db"])),
                    target,
                )
                entry["limiting_db"] = max(float(entry["limiting_db"]), limiting)  # type: ignore[arg-type]
                applied_gain += gain
                _run_ffmpeg_args(
                    set_ffmpeg_args(
                        cast(list[Path], entry["sources"]),
                        cast(list[dict[str, object]], entry["layers"]),
                        Path(str(entry["dst"])),
                        target,
                        extra_gain_db=applied_gain,
                        limiter=limiting > 0,
                    )
                )
                lufs, peak, peak_kind = _measure_file_levels(Path(str(entry["dst"])))
                entry["lufs"] = lufs
                entry["peak_db"] = peak
                entry["peak_kind"] = peak_kind
        for entry in group:
            label = f"{kind}.{role} set-{entry['set_id']}/{entry['target_name']}"
            if entry["lufs"] is None:
                exceptions.append(
                    f"{label}: unmeasurable integrated LUFS "
                    f"({entry['peak_kind']} {entry['peak_db']} dB), not levelled"
                )
                continue
            delta = float(entry["lufs"]) - target  # type: ignore[arg-type]
            if float(entry["limiting_db"]) > 8.0:  # type: ignore[arg-type]
                exceptions.append(
                    f"{label}: needs ~{float(entry['limiting_db']):.1f} dB limiting "  # type: ignore[arg-type]
                    f"(final {float(str(entry['lufs'])):.1f} LUFS vs target {target:g}; "
                    f"{entry['peak_kind']} {entry['peak_db']} dB) - replace source or accept"
                )
            elif abs(delta) > 3.0:
                exceptions.append(
                    f"{label}: final {float(entry['lufs']):.1f} LUFS is {delta:+.1f} LU "  # type: ignore[arg-type]
                    f"from target {target:g} after limiting "
                    f"~{float(str(entry['limiting_db'])):.1f} dB "
                    f"({entry['peak_kind']} {entry['peak_db']} dB)"
                )
        per_set: dict[str, list[float]] = {}
        all_lufs: list[float] = []
        for entry in group:
            if entry["lufs"] is not None:
                value = float(entry["lufs"])  # type: ignore[arg-type]
                per_set.setdefault(str(entry["set_id"]), []).append(value)
                all_lufs.append(value)
        means = {sid: round(sum(v) / len(v), 2) for sid, v in sorted(per_set.items())}
        spread = round(max(all_lufs) - min(all_lufs), 2) if len(all_lufs) > 1 else 0.0
        max_delta = round(max(abs(v - target) for v in all_lufs), 2) if all_lufs else None
        if spread > 2.0:
            exceptions.append(f"{kind}.{role}: variant spread {spread} LU after levelling {means}")
        role_reports.append(
            {
                "kind": kind,
                "role": role,
                "target_lufs": target,
                "target_source": str(group[0].get("target_source", "levels")),
                "per_set_mean_lufs": means,
                "spread_lu": spread,
                "max_delta_from_target_lu": max_delta,
            }
        )
    return {"roles": role_reports, "exceptions": exceptions}


def _measure_current_sounds() -> dict[str, dict[str, float]]:
    """Mean integrated LUFS per role of the shipped UI/battle samples."""
    out: dict[str, dict[str, float]] = {"ui": {}, "battle": {}}
    folders = {"ui": UI_DIR, "battle": UI_DIR.parent / "battle"}
    for kind, folder in folders.items():
        if not folder.is_dir():
            continue
        by_role: dict[str, list[float]] = {}
        for path in sorted(folder.glob("*.ogg")):
            measured = _measure_loudnorm(path)
            if measured is None:
                continue
            role = re.sub(r"-\d+$", "", path.stem)
            by_role.setdefault(role, []).append(float(measured["input_i"]))
        out[kind] = {role: round(sum(v) / len(v), 2) for role, v in sorted(by_role.items())}
    return out


def _restore_interrupted_swap() -> None:
    """Undo a swap interrupted mid-rename, before anything else in a build.

    Backups live in ``.sets-old-tmp/``: a backed-up set whose live folder is
    missing (interrupted between backup and placement) is restored; a backup
    whose live folder exists (placement finished, cleanup never ran) is
    simply deleted.
    """
    old_root = CANDIDATES_DIR / ".sets-old-tmp"
    if not old_root.is_dir():
        return
    for backup in sorted(old_root.iterdir()):
        if not backup.is_dir():
            continue
        live = CANDIDATES_DIR / backup.name
        if live.exists():
            shutil.rmtree(backup, ignore_errors=True)
        else:
            backup.rename(live)
    shutil.rmtree(old_root, ignore_errors=True)


def _swap_sets(staging_root: Path, definition: Mapping[str, object]) -> None:
    """Swap staged sets into place, rolling back on any rename failure.

    Phase 1 backs up every live set pack (including packs for sets no longer
    in the definition, which are then dropped); phase 2 renames the staged
    sets in. If a rename fails, newly placed sets are removed and every
    backup is restored - a working set is never lost. Backups are deleted
    only after the whole swap has succeeded.
    """
    old_root = CANDIDATES_DIR / ".sets-old-tmp"
    staged_ids = [
        set_id for set_id in sorted(definition) if (staging_root / f"set-{set_id}").is_dir()
    ]
    drop_ids = [
        set_id
        for set_id in SOUND_SET_IDS
        if set_id not in definition and (CANDIDATES_DIR / f"set-{set_id}").exists()
    ]
    backups: dict[str, Path] = {}
    placed: list[str] = []
    try:
        for set_id in [*staged_ids, *drop_ids]:
            live = CANDIDATES_DIR / f"set-{set_id}"
            if not live.exists():
                continue
            old_root.mkdir(parents=True, exist_ok=True)
            backup = old_root / f"set-{set_id}"
            if backup.exists():
                shutil.rmtree(backup)
            live.rename(backup)
            backups[set_id] = backup
        for set_id in staged_ids:
            (staging_root / f"set-{set_id}").rename(CANDIDATES_DIR / f"set-{set_id}")
            placed.append(set_id)
    except Exception:
        for set_id in placed:
            shutil.rmtree(CANDIDATES_DIR / f"set-{set_id}", ignore_errors=True)
        for set_id, backup in backups.items():
            live = CANDIDATES_DIR / f"set-{set_id}"
            if live.exists():
                shutil.rmtree(live, ignore_errors=True)
            if backup.exists():
                backup.rename(live)
        shutil.rmtree(old_root, ignore_errors=True)
        raise
    shutil.rmtree(old_root, ignore_errors=True)
    shutil.rmtree(staging_root, ignore_errors=True)


def _build_sets(definition_path: Path = SETS_PATH) -> int:
    """Render every set in ``sets.json`` into ``ui_candidates/set-<id>/``.

    Sequential ffmpeg (never more than one process). UI files level to their
    role LUFS, battle files to ``BATTLE_LUFS``; afterwards every role is
    levelled across sets to the common level all sets can reach (see
    ``_level_set_loudness``) and a report is written to
    ``ui_candidates/set-loudness.json``. Missing roles are printed as gaps.

    Fail-closed licence handling: every origin pack must carry an explicit
    CC0 or LOCAL ONLY record in ``raw/<pack>/SOURCE.txt`` or the whole build
    is refused before anything is written. Rendering happens in a staging
    folder (each set's SOURCE.txt - with the Built-Set marker - is written
    there before any audio), and a finished set is swapped into place, so a
    running `/dev/sounds` keeps the old set until the new one is complete
    and files dropped from the definition disappear with the swap.
    """
    _require_ffmpeg()  # before any write
    _restore_interrupted_swap()  # before anything else: undo a crashed swap
    if not definition_path.is_file():
        raise ValueError(f"sets definition missing: {definition_path} (see Result of T-0870)")
    levels = load_levels()
    definition = parse_set_definition(
        json.loads(definition_path.read_text(encoding="utf-8")), set(levels) - {"_candidate"}
    )
    # Validate every source before any write.
    plan: list[tuple[str, str, str, list[Path], list[dict[str, object]], str]] = []
    origin_packs: dict[str, set[str]] = {}
    for set_id, sections in definition.items():
        for kind, roles in sections.items():
            for role, variants in roles.items():
                targets = target_names(role, len(variants))
                for variant, target in zip(variants, targets, strict=True):
                    sources: list[Path] = []
                    for layer in variant:
                        src_rel = str(layer["src"])
                        pack = PurePosixPath(src_rel).parts[0]
                        origin_packs.setdefault(set_id, set()).add(pack)
                        resolved = RAW_DIR.joinpath(*PurePosixPath(src_rel).parts)
                        if not resolved.is_file():
                            raise ValueError(f"set source missing: raw/{src_rel}")
                        sources.append(resolved)
                    plan.append((set_id, kind, role, sources, variant, target))
    # Fail closed on origins: an explicit CC0 or LOCAL ONLY record is required.
    for packs in origin_packs.values():
        for pack in sorted(packs):
            raw_pack = RAW_DIR / pack
            if _is_built_set_pack(pack):
                raise ValueError(f"origin pack {pack!r} is a built sound set; refusing")
            if not _licence_allows_prepare(raw_pack):
                raise ValueError(
                    f"origin pack {pack!r} has no explicit CC0 or LOCAL ONLY "
                    f"record in raw/{pack}/SOURCE.txt; refusing to build "
                    "(fail closed: missing or unknown licence is never "
                    "treated as free)"
                )
    local_by_set = {
        set_id: any(_licence_is_local_only(RAW_DIR / p) for p in packs)
        for set_id, packs in origin_packs.items()
    }
    staging_root = CANDIDATES_DIR / ".sets-build-tmp"
    if staging_root.exists():
        shutil.rmtree(staging_root)
    # SOURCE.txt (with the Built-Set marker) lands before any audio, so even
    # an interrupted build can never be mistaken for an importable pack.
    for set_id, packs in sorted(origin_packs.items()):
        _write_set_source_txt(staging_root / f"set-{set_id}", set_id, packs, local_by_set[set_id])
    # Role targets measured once: the current shipped sound's level where a
    # current file exists, otherwise the levels-table default (battle roles
    # without a shipped sample use BATTLE_LUFS). The shipped library is
    # measured here exactly once and reused for the report.
    current = _measure_current_sounds()

    def role_target(kind: str, role: str) -> tuple[float, str]:
        current_level = current.get(kind, {}).get(role)
        if current_level is not None:
            return current_level, "current"
        return (level_for(role, levels) if kind == "ui" else BATTLE_LUFS), "levels"

    entries: list[dict[str, object]] = []
    for set_id, kind, role, sources, layers, target in plan:
        lufs, target_source = role_target(kind, role)
        dst = staging_root / f"set-{set_id}" / target
        dst.parent.mkdir(parents=True, exist_ok=True)
        _run_ffmpeg_args(set_ffmpeg_args(sources, layers, dst, lufs))
        entries.append(
            {
                "set_id": set_id,
                "kind": kind,
                "role": role,
                "target_name": target,
                "sources": sources,
                "layers": layers,
                "dst": dst,
                "target": lufs,
                "target_source": target_source,
            }
        )
        print(
            f"set-{set_id} {kind}.{role}: {[s.name for s in sources]} -> {target} @ {lufs:g} LUFS"
        )
    loudness_report = _level_set_loudness(entries)
    role_reports: list[dict[str, object]] = cast(list[dict[str, object]], loudness_report["roles"])
    for role_report in role_reports:
        cur = current.get(str(role_report["kind"]), {}).get(str(role_report["role"]))
        role_report["current_lufs"] = cur
        role_report["delta_from_target_lu"] = role_report["max_delta_from_target_lu"]
    loudness_report["current"] = current
    (CANDIDATES_DIR / "set-loudness.json").write_text(
        json.dumps(loudness_report, indent=1), encoding="utf-8"
    )
    for role_report in role_reports:
        print(
            f"loudness {role_report['kind']}.{role_report['role']}: "
            f"target {role_report['target_lufs']} LUFS ({role_report['target_source']}), "
            f"per-set {role_report['per_set_mean_lufs']}, spread {role_report['spread_lu']} LU, "
            f"max delta {role_report['max_delta_from_target_lu']} LU, "
            f"current {role_report['current_lufs']}"
        )
    for exception in cast(list[str], loudness_report["exceptions"]):
        print(f"loudness exception: {exception}")
    _swap_sets(staging_root, definition)
    for set_id in sorted(definition):
        for kind, known in (
            ("ui", set(levels) - {"_candidate"}),
            ("battle", set(BATTLE_SOUND_NAMES)),
        ):
            missing = sorted(known - set(definition[set_id][kind]))
            have = len(definition[set_id][kind])
            suffix = f"; GAPS (fallback to current): {', '.join(missing)}" if missing else ""
            print(f"set-{set_id} {kind}: {have}/{len(known)} roles{suffix}")
    return 0


def _import_mapping(mapping_path: Path) -> int:
    _require_ffmpeg()  # before any write or delete
    levels = load_levels()
    known_roles = set(levels) - {"_candidate"}
    mapping = parse_mapping(json.loads(mapping_path.read_text(encoding="utf-8")), known_roles)
    # Hard licence guard first (before any raw-file lookup or write): only
    # packs with an explicit CC0 record may be imported at all.
    for pack in sorted(
        {PurePosixPath(rel).parts[0] for files in mapping.values() for rel in files}
    ):
        _require_importable_pack(pack)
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
    for (tmp, final), (role, _target, src, _rel) in zip(rendered, plan, strict=True):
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
    sets_parser = sub.add_parser(
        "build-sets",
        help="render sets.json (ui_candidates/) into ui_candidates/set-c<N>/ at role loudness",
    )
    sets_parser.add_argument(
        "--definition",
        default=str(SETS_PATH),
        help="sets.json path (default: ui_candidates/sets.json)",
    )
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
    if args.command == "build-sets":
        return _build_sets(Path(args.definition))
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
