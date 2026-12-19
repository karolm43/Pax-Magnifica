"""Arena configuration: contestants, budget and match limits (T-0010 step 1).

The contestant grammar (``name``, ``label=name``, ``label=name:key=value,...``) lives in
``engine/contestants`` - the live server's ``--bot`` reads the same parser. ``Contestant`` and
``parse_contestants`` are re-exported here because every arena module and test imports them
from this module.
"""

from __future__ import annotations

import json
import os
import tempfile
import time
from collections.abc import Collection, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.core import variants
from src.engine.contestants import Contestant, parse_contestants

SEEN_FILE_VERSION = 1
"""Version of the shared novelty seen file (versioned JSON, atomic, never inside saves/)."""

_SEEN_LOCK_SECONDS = 30.0
"""How long a seen-file lock may live before it is considered orphaned (and the wait cap)."""

_SEEN_LOCK_GRACE_SECONDS = 0.25
"""Grace period for a lock file whose pid/timestamp payload is not readable yet."""

_SEEN_LOCK_POLL_SECONDS = 0.05
"""Sleep between seen-file lock acquisition attempts."""


def move_signatures(entries: Iterable[str]) -> list[str]:
    """Raw move signatures for greedy ``params['seen']`` (``move:`` prefix stripped, sorted)."""
    return sorted({entry[len("move:"):] for entry in entries if entry.startswith("move:")})


def inside_saves(path: Path) -> bool:
    """Whether ``path`` resolves inside a ``saves/`` directory (the seen file must never)."""
    resolved = path.expanduser().resolve(strict=False)
    return any(part.lower() == "saves" for part in resolved.parts)


def read_seen_file(path: Path) -> tuple[list[str], str | None]:
    """Reads a versioned seen file: ``(sorted entries, warning)``.

    A missing file is an empty set; a corrupt or older-version file is REPORTED (warning
    string, never an exception) and treated as empty so a long run continues.
    """
    if not path.exists():
        return [], None
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return [], f"cannot read seen file {path}: {exc}"
    try:
        document = json.loads(text)
    except ValueError as exc:
        return [], f"seen file {path} is not valid JSON ({exc}); starting with an empty set"
    if not isinstance(document, dict):
        return [], (
            f"seen file {path} is not a JSON object (got {type(document).__name__}); "
            "starting with an empty set"
        )
    version = document.get("version")
    if version != SEEN_FILE_VERSION:
        return [], (
            f"seen file {path} has unsupported version {version!r} "
            f"(expected {SEEN_FILE_VERSION}); starting with an empty set"
        )
    raw = document.get("entries")
    if not isinstance(raw, list) or any(not isinstance(item, str) for item in raw):
        return [], f"seen file {path} has no usable 'entries' list; starting with an empty set"
    return sorted(set(raw)), None


def write_seen_file(path: Path, entries: Iterable[str]) -> Path:
    """Writes a versioned JSON seen file atomically (same-directory temp file + replace)."""
    if inside_saves(path):
        raise ValueError(f"refusing to write the seen file inside saves/: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    document = {
        "version": SEEN_FILE_VERSION,
        "entries": sorted({str(entry) for entry in entries}),
    }
    text = json.dumps(document, ensure_ascii=False, indent=1) + "\n"
    fd, temp_name = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    temp_path = Path(temp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(text)
        os.replace(temp_path, path)
    except BaseException:
        temp_path.unlink(missing_ok=True)
        raise
    return path


def _load_lock_payload(lock: Path) -> dict[str, Any] | None:
    """The ``{"pid", "created"}`` payload of a lock file, or ``None`` when unreadable."""
    try:
        text = lock.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    if not text:
        return None
    try:
        document = json.loads(text)
    except ValueError:
        return None
    return document if isinstance(document, dict) else None


def _pid_alive(pid: int) -> bool:
    """Whether ``pid`` names a running process (never sends a terminating signal)."""
    if pid <= 0:
        return False
    if pid == os.getpid():
        return True
    if os.name == "nt":
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        handle = kernel32.OpenProcess(0x1000, False, pid)  # QUERY_LIMITED_INFORMATION
        if not handle:
            return bool(ctypes.get_last_error() == 5)  # ACCESS_DENIED: probably alive
        try:
            exit_code = ctypes.c_ulong()
            if not kernel32.GetExitCodeProcess(handle, ctypes.byref(exit_code)):
                return True
            return bool(exit_code.value == 259)  # STILL_ACTIVE
        finally:
            kernel32.CloseHandle(handle)
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except (PermissionError, OSError):
        return True
    return True


def _break_stale_lock(lock: Path) -> bool:
    """Removes an orphaned lock (dead pid or older than the timeout): True = retry acquire."""
    try:
        stat = lock.stat()
    except FileNotFoundError:
        return True
    except OSError:
        return False
    now = time.time()
    payload = _load_lock_payload(lock)
    if payload is not None:
        pid = payload.get("pid")
        created = payload.get("created")
        if isinstance(pid, int) and pid > 0 and not _pid_alive(pid):
            stale = True
        elif isinstance(created, (int, float)) and now - float(created) > _SEEN_LOCK_SECONDS:
            stale = True
        else:
            stale = now - stat.st_mtime > _SEEN_LOCK_SECONDS
    else:
        # A writer creates the file then writes its payload immediately; only an unreadable
        # payload older than the grace period is an orphan.
        stale = now - stat.st_mtime > _SEEN_LOCK_GRACE_SECONDS
    if not stale:
        return False
    try:
        lock.unlink(missing_ok=True)
    except OSError:
        return False
    return True


@contextmanager
def _seen_lock(path: Path) -> Iterator[None]:
    """Cross-process lock next to the seen file (O_EXCL lock file, stale locks broken).

    The lock records ``{"pid", "created"}``. A lock whose process is dead or that is older
    than :data:`_SEEN_LOCK_SECONDS` is broken and re-acquired; the critical section never
    runs without the lock - if acquisition still fails after the timeout it raises.
    """
    lock = path.with_name(f"{path.name}.lock")
    deadline = time.monotonic() + _SEEN_LOCK_SECONDS + 1.0
    while True:
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            if _break_stale_lock(lock):
                continue
            if time.monotonic() >= deadline:
                raise TimeoutError(
                    f"could not acquire seen file lock {lock} within "
                    f"{_SEEN_LOCK_SECONDS:.0f}s"
                ) from None
            time.sleep(_SEEN_LOCK_POLL_SECONDS)
            continue
        try:
            payload = json.dumps({"pid": os.getpid(), "created": time.time()}) + "\n"
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
        except BaseException:
            lock.unlink(missing_ok=True)
            raise
        break
    try:
        yield
    finally:
        lock.unlink(missing_ok=True)


def merge_seen_file(path: Path, entries: Iterable[str]) -> tuple[list[str], str | None]:
    """Union of the file's entries and ``entries``, written back atomically under a lock.

    Returns ``(merged sorted entries, warning about an unreadable existing file)``. No
    exceptions for a corrupt existing file: it is reported and replaced by the new union.
    An orphaned lock (dead pid, or older than the timeout) is broken and re-acquired; the
    merge never writes without holding the lock.
    """
    if inside_saves(path):
        raise ValueError(f"refusing to write the seen file inside saves/: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    warning: str | None = None
    with _seen_lock(path):
        existing, warning = read_seen_file(path)
        merged = sorted(set(existing) | {str(entry) for entry in entries})
        write_seen_file(path, merged)
    return merged, warning

DEFAULT_OUT = Path("arena_reports")
"""Default output directory (git-ignored): reports, failure files and saved games."""

DEFAULT_GAMES = 10
"""Base seeds of a run (every base seed is played once per seat rotation)."""

CONTENT_CHOICES: tuple[str, ...] = ("official", "pax")
"""``--content`` values: the official game or PAX 1.0 (T-0079)."""

DEFAULT_MAX_ROUNDS = 10
"""Safety cap; a normal game ends earlier by victory points."""

DEFAULT_ITERATIONS = 200
"""Decision budget per decision. A search algorithm needs room; ``first``/``random`` ignore it."""

DEFAULT_STEP_LIMIT = 5000
"""Safety cap on accepted moves; a match that hits it is invalid and reported."""


@dataclass(frozen=True)
class ArenaConfig:
    """Everything a run needs: who plays, how many games and every budget or limit.

    ``factions`` is ``None`` for a random line-up sampled per base seed (implemented factions,
    one per family) or a fixed tuple of faction ids, one per seat. ``iterations`` is the
    reproducible budget (default 200; the trivial algorithms ignore it); ``time_limit`` is a
    soft deadline for an algorithm that honours the ``Budget`` (a wall-clock budget never gives
    the same decision twice).
    """

    contestants: tuple[Contestant, ...]
    games: int = DEFAULT_GAMES
    seed: int = 1
    players: int = 3
    factions: tuple[str, ...] | None = None
    max_rounds: int = DEFAULT_MAX_ROUNDS
    vp: int = 10
    iterations: int | None = DEFAULT_ITERATIONS
    time_limit: float | None = None
    step_limit: int = DEFAULT_STEP_LIMIT
    jobs: int = 1
    out: Path = DEFAULT_OUT
    save_games: bool = False
    # RULES.md 65.9: contestants play as autonomous seats by default (``--no-autonomy`` opts out).
    autonomy: bool = True
    # Content set of the whole run (T-0079): official or pax.
    content: str = "official"
    # Shared novelty seen file (T-0733): read at match start, union written back at match end.
    seen_file: Path | None = None
    # Replay-only: the exact seen entries the original match started with (from a failure file).
    seen_input: tuple[str, ...] | None = None
    # Legacy replay (a pre-T-0733 failure file with no "seen" key): supply no params["seen"].
    disable_seen: bool = False

    def content_set(self) -> str:
        """The state/registry content set of this run (``official`` or ``pax-1.1``)."""
        return variants.PAX if self.content == "pax" else variants.OFFICIAL

    def validate(self, known_algorithms: Collection[str] | None = None) -> None:
        """Rejects an unusable run with a message for the user (``ValueError``).

        ``known_algorithms`` defaults to the registered algorithms; tests pass a small set
        so they do not have to load the bot package.
        """
        known = _known(known_algorithms)
        if self.content not in CONTENT_CHOICES:
            raise ValueError(
                f"--content must be one of {', '.join(CONTENT_CHOICES)} (got {self.content!r})."
            )
        if not 3 <= self.players <= 6:
            raise ValueError(f"--players must be 3..6 (got {self.players}).")
        if not self.contestants:
            raise ValueError("--bots is required (try --list).")
        if len(self.contestants) > self.players:
            raise ValueError(
                f"{len(self.contestants)} contestants cannot sit in {self.players} seats; "
                "use at most one contestant per seat."
            )
        labels = [contestant.label for contestant in self.contestants]
        duplicates = sorted({label for label in labels if labels.count(label) > 1})
        if duplicates:
            raise ValueError(f"Contestant labels must be unique; repeated: {duplicates}.")
        for contestant in self.contestants:
            if not contestant.label:
                raise ValueError("A contestant needs a non-empty label.")
            if contestant.algorithm not in known:
                choices = ", ".join(sorted(known)) or "none"
                raise ValueError(
                    f"Unknown algorithm {contestant.algorithm!r}; registered: {choices}."
                )
        if self.games < 1:
            raise ValueError(f"--games must be >= 1 (got {self.games}).")
        if self.max_rounds < 1:
            raise ValueError(f"--max-rounds must be >= 1 (got {self.max_rounds}).")
        if self.vp < 1:
            raise ValueError(f"--vp must be >= 1 (got {self.vp}).")
        if self.step_limit < 1:
            raise ValueError(f"step_limit must be >= 1 (got {self.step_limit}).")
        if self.jobs < 1:
            raise ValueError(f"--jobs must be >= 1 (got {self.jobs}).")
        if self.iterations is None and self.time_limit is None:
            raise ValueError("Set an iteration limit or a time limit (otherwise nothing stops).")
        if self.iterations is not None and self.iterations < 1:
            raise ValueError(f"--iterations must be >= 1 (got {self.iterations}).")
        if self.time_limit is not None and self.time_limit <= 0:
            raise ValueError(f"--time-limit must be > 0 (got {self.time_limit}).")
        if self.seen_file is not None and inside_saves(self.seen_file):
            raise ValueError(f"--seen-file must not be inside saves/ (got {self.seen_file}).")
        if self.factions is not None:
            if len(self.factions) != self.players:
                raise ValueError(
                    f"--factions needs exactly {self.players} ids (got {len(self.factions)})."
                )
            repeated = sorted({f for f in self.factions if self.factions.count(f) > 1})
            if repeated:
                raise ValueError(f"--factions repeats {repeated}; every seat needs its own.")

    def lineup_starts(self) -> list[int]:
        """Which line-ups a base seed plays, so every contestant holds the same seats in total.

        When ``players`` is a multiple of the contestant count, one round-robin line-up is
        balanced. Otherwise every line-up that starts from a different contestant is played
        (2 bots over 3 seats: ``A,B,A`` and ``B,A,B``), which equalises both the total seats and
        each seat index: a pure 2-of-3 seat advantage cannot fake a win rate.
        """
        count = len(self.contestants)
        if count == 0:
            return [0]
        return [0] if self.players % count == 0 else list(range(count))

    def matches_per_seed(self) -> int:
        """Matches played for one base seed: line-ups x seat rotations."""
        return len(self.lineup_starts()) * self.players


def _known(known_algorithms: Collection[str] | None) -> Collection[str]:
    if known_algorithms is not None:
        return known_algorithms
    from src.engine.compute import algorithm_names

    return algorithm_names()


def config_to_dict(config: ArenaConfig) -> dict[str, Any]:
    """JSON-safe form (the report, a failure file and ``--replay`` share it)."""
    return {
        "contestants": [
            {"label": c.label, "algorithm": c.algorithm, "params": c.params}
            for c in config.contestants
        ],
        "games": config.games,
        "seed": config.seed,
        "players": config.players,
        "factions": list(config.factions) if config.factions is not None else None,
        "max_rounds": config.max_rounds,
        "vp": config.vp,
        "iterations": config.iterations,
        "time_limit": config.time_limit,
        "step_limit": config.step_limit,
        "jobs": config.jobs,
        "out": str(config.out),
        "save_games": config.save_games,
        "autonomy": config.autonomy,
        "content": config.content,
        "seen_file": str(config.seen_file) if config.seen_file is not None else None,
        "disable_seen": config.disable_seen,
    }


def config_from_dict(doc: Mapping[str, Any]) -> ArenaConfig:
    """Rebuilds a config written by :func:`config_to_dict` (``--replay``)."""
    raw_contestants = doc.get("contestants") or []
    if not isinstance(raw_contestants, list):
        raise ValueError("The file has no usable 'contestants' list.")
    contestants = tuple(
        Contestant(
            label=str(entry["label"]),
            algorithm=str(entry["algorithm"]),
            params=dict(entry.get("params") or {}),
        )
        for entry in raw_contestants
    )
    factions = doc.get("factions")
    seen_file = doc.get("seen_file")
    return ArenaConfig(
        contestants=contestants,
        games=int(doc.get("games", DEFAULT_GAMES)),
        seed=int(doc.get("seed", 1)),
        players=int(doc.get("players", 3)),
        factions=None if factions is None else tuple(str(f) for f in factions),
        max_rounds=int(doc.get("max_rounds", DEFAULT_MAX_ROUNDS)),
        vp=int(doc.get("vp", 10)),
        iterations=None if doc.get("iterations") is None else int(doc["iterations"]),
        time_limit=None if doc.get("time_limit") is None else float(doc["time_limit"]),
        step_limit=int(doc.get("step_limit", DEFAULT_STEP_LIMIT)),
        jobs=int(doc.get("jobs", 1)),
        out=Path(str(doc.get("out", DEFAULT_OUT))),
        save_games=bool(doc.get("save_games", False)),
        autonomy=bool(doc.get("autonomy", True)),
        content=str(doc.get("content", "official")),
        seen_file=None if seen_file is None else Path(str(seen_file)),
        disable_seen=bool(doc.get("disable_seen", False)),
    )


__all__ = [
    "ArenaConfig",
    "CONTENT_CHOICES",
    "Contestant",
    "DEFAULT_GAMES",
    "DEFAULT_ITERATIONS",
    "DEFAULT_MAX_ROUNDS",
    "DEFAULT_OUT",
    "DEFAULT_STEP_LIMIT",
    "SEEN_FILE_VERSION",
    "config_from_dict",
    "config_to_dict",
    "inside_saves",
    "merge_seen_file",
    "move_signatures",
    "parse_contestants",
    "read_seen_file",
    "write_seen_file",
]
