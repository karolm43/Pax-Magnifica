"""Arena configuration: contestants, budget and match limits (T-0010 step 1).

The contestant grammar (``name``, ``label=name``, ``label=name:key=value,...``) lives in
``engine/contestants`` - the live server's ``--bot`` reads the same parser. ``Contestant`` and
``parse_contestants`` are re-exported here because every arena module and test imports them
from this module.
"""

from __future__ import annotations

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.core import variants
from src.engine.contestants import Contestant, parse_contestants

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

    def content_set(self) -> str:
        """The state/registry content set of this run (``official`` or ``pax-1.0``)."""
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
    "config_from_dict",
    "config_to_dict",
    "parse_contestants",
]
