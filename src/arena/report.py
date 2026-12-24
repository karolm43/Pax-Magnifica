"""Arena report: who is better, by how much, and how sure that is (T-0010 step 4).

Everything is counted per SEAT: a contestant may hold several seats in one match (fewer
contestants than seats), and the tournament plays the line-ups that balance those seats. So
``seats`` = seats played, ``wins`` = winning seats (fractional when a round-cap tie is split
1/k), and the win rate is printed next to the fair share ``1/players``.

At a round cap, seats tied on VP share the average rank and the top tie shares the win; only a
real engine winner gets a full win. Per pair of contestants the report counts how often every
seat of A finished above every seat of B; a tie on the shared rank counts half for each side,
so two tied contestants are not both recorded as losing. Invalid matches are listed and count
for nobody.

The text says explicitly when the top two cannot be separated (their 95% intervals overlap).
"""

from __future__ import annotations

import json
import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.arena.config import ArenaConfig, config_to_dict
from src.arena.match import MatchResult, match_to_dict

Z_95 = 1.96
"""Two-sided 95% normal quantile."""


def wilson_interval(wins: float, games: int, z: float = Z_95) -> tuple[float, float]:
    """Wilson score interval for a proportion; ``wins`` may be fractional (shared wins)."""
    if games <= 0:
        return (0.0, 1.0)
    proportion = wins / games
    denominator = 1.0 + z * z / games
    centre = (proportion + z * z / (2 * games)) / denominator
    half = (
        z
        * math.sqrt(proportion * (1.0 - proportion) / games + z * z / (4.0 * games * games))
        / denominator
    )
    return (max(0.0, centre - half), min(1.0, centre + half))


def percentile(values: list[float], q: float) -> float:
    """Nearest-rank percentile (``q`` in 0..1); ``0.0`` for an empty sample."""
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, math.ceil(q * len(ordered)) - 1))
    return ordered[index]


@dataclass
class ContestantRow:
    """One line of the standings (every count is per seat)."""

    label: str
    algorithm: str
    seats: int
    wins: float
    win_rate: float
    fair_share: float
    ci_low: float
    ci_high: float
    avg_vp: float
    avg_rank: float
    decisions: int
    avg_seconds: float
    p95_seconds: float
    max_seconds: float
    fallbacks: int
    errors: int
    rejected_composed: int
    rejected_generated: int
    examples: list[str]
    planned_decisions: int = 0
    """Decisions that followed a plan (R65 65.11; 0 for algorithms without plans)."""
    voided_plans: int = 0
    """Plans that became void and were replanned (R65 65.11)."""


@dataclass
class ContentReport:
    """One content set's slice of the tournament: matches, endings and standings (T-0079)."""

    content_set: str
    matches: int
    valid: int
    invalid: int
    by_victory: int
    at_round_cap: int
    rows: list[ContestantRow]


@dataclass
class PairRow:
    """How often every seat of ``above`` finished ahead of every seat of ``below``.

    ``wins`` is fractional: a pair tied on the shared rank (a round-cap tie) counts 0.5 for
    each side instead of a loss for both.
    """

    above: str
    below: str
    pairs: int
    wins: float

    @property
    def rate(self) -> float:
        return self.wins / self.pairs if self.pairs else 0.0


@dataclass
class FactionRow:
    """A faction's record across all valid matches it was seated in."""

    faction: str
    seats: int
    wins: float
    avg_vp: float


@dataclass
class Report:
    """Everything the text and the JSON report contain."""

    config: ArenaConfig
    matches: list[MatchResult]
    rows: list[ContestantRow]
    pairs: list[PairRow]
    factions: list[FactionRow]
    invalid: list[MatchResult]
    top_two: tuple[str, str] | None
    top_two_separated: bool
    by_victory: int
    at_round_cap: int
    content_sets: list[ContentReport]


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _seat_vp(result: MatchResult, player_id: str) -> int:
    """A seat's VP; an eliminated seat holds none (RULES.md 66, T-0028)."""
    return int(result.seat_vps.get(player_id, 0))


def _seat_win(result: MatchResult, player_id: str) -> float:
    """A seat's share of the win; an eliminated seat never wins."""
    return float(result.seat_wins.get(player_id, 0.0))


def _seat_rank(result: MatchResult, player_id: str) -> float:
    """A seat's finishing rank; a seat the result has no rank for comes last (eliminated)."""
    rank = result.seat_ranks.get(player_id)
    return float(rank) if rank is not None else float(len(result.seats))


def _contestant_rows(
    config: ArenaConfig, results: list[MatchResult]
) -> list[ContestantRow]:
    """Standings of one result slice (the whole run or one content set)."""
    fair_share = 1.0 / config.players
    rows: list[ContestantRow] = []
    for contestant in config.contestants:
        label = contestant.label
        played = [result for result in results if any(s.label == label for s in result.seats)]
        counted = [result for result in played if result.valid]
        seat_rows = [
            (result, seat)
            for result in counted
            for seat in result.seats
            if seat.label == label
        ]
        seats = len(seat_rows)
        wins = sum(_seat_win(result, seat.player_id) for result, seat in seat_rows)
        low, high = wilson_interval(wins, seats)
        stats = [result.stats[label] for result in played if label in result.stats]
        times = [seconds for entry in stats for seconds in entry.times]
        rows.append(
            ContestantRow(
                label=label,
                algorithm=contestant.algorithm,
                seats=seats,
                wins=wins,
                win_rate=wins / seats if seats else 0.0,
                fair_share=fair_share,
                ci_low=low,
                ci_high=high,
                avg_vp=_mean(
                    [float(_seat_vp(result, seat.player_id)) for result, seat in seat_rows]
                ),
                avg_rank=_mean(
                    [float(_seat_rank(result, seat.player_id)) for result, seat in seat_rows]
                ),
                decisions=sum(entry.decisions for entry in stats),
                avg_seconds=_mean(times),
                p95_seconds=percentile(times, 0.95),
                max_seconds=max(times) if times else 0.0,
                fallbacks=sum(entry.fallbacks for entry in stats),
                errors=sum(entry.errors for entry in stats),
                rejected_composed=sum(entry.rejected_composed for entry in stats),
                rejected_generated=sum(entry.rejected_generated for entry in stats),
                examples=[text for entry in stats for text in entry.examples][:5],
                planned_decisions=sum(entry.planned_decisions for entry in stats),
                voided_plans=sum(entry.voided_plans for entry in stats),
            )
        )
    return rows


def _content_reports(
    config: ArenaConfig, results: list[MatchResult]
) -> list[ContentReport]:
    """One slice per content set, in a stable (alphabetical) order."""
    groups: dict[str, list[MatchResult]] = {}
    for result in results:
        groups.setdefault(result.content_set, []).append(result)
    reports: list[ContentReport] = []
    for content_set in sorted(groups):
        group = groups[content_set]
        valid = [result for result in group if result.valid]
        reports.append(
            ContentReport(
                content_set=content_set,
                matches=len(group),
                valid=len(valid),
                invalid=len(group) - len(valid),
                by_victory=sum(1 for result in valid if result.reason == "winner"),
                at_round_cap=sum(1 for result in valid if result.reason == "max_rounds"),
                rows=_contestant_rows(config, group),
            )
        )
    return reports


def build_report(config: ArenaConfig, results: list[MatchResult]) -> Report:
    """Aggregates match results per seat; invalid matches count for nobody."""
    valid = [result for result in results if result.valid]
    labels = [contestant.label for contestant in config.contestants]
    rows = _contestant_rows(config, results)

    pairs: list[PairRow] = []
    for first_index in range(len(labels)):
        for second_index in range(first_index + 1, len(labels)):
            above, below = labels[first_index], labels[second_index]
            total = 0
            wins = 0.0
            for result in valid:
                above_seats = [seat for seat in result.seats if seat.label == above]
                below_seats = [seat for seat in result.seats if seat.label == below]
                for above_seat in above_seats:
                    for below_seat in below_seats:
                        total += 1
                        above_rank = _seat_rank(result, above_seat.player_id)
                        below_rank = _seat_rank(result, below_seat.player_id)
                        if above_rank < below_rank:
                            wins += 1.0
                        elif above_rank == below_rank:
                            wins += 0.5  # a round-cap tie is not a loss for either side
            pairs.append(PairRow(above=above, below=below, pairs=total, wins=wins))

    faction_seats: dict[str, int] = {}
    faction_wins: dict[str, float] = {}
    faction_vp: dict[str, list[float]] = {}
    for result in valid:
        for seat in result.seats:
            faction_seats[seat.faction] = faction_seats.get(seat.faction, 0) + 1
            faction_wins[seat.faction] = faction_wins.get(seat.faction, 0.0) + _seat_win(
                result, seat.player_id
            )
            faction_vp.setdefault(seat.faction, []).append(
                float(_seat_vp(result, seat.player_id))
            )
    factions = [
        FactionRow(
            faction=faction,
            seats=faction_seats[faction],
            wins=faction_wins.get(faction, 0.0),
            avg_vp=_mean(faction_vp[faction]),
        )
        for faction in sorted(faction_seats)
    ]

    ranked = sorted(rows, key=lambda row: (-row.win_rate, -row.seats, row.label))
    top_two: tuple[str, str] | None = None
    separated = True
    if len(ranked) >= 2:
        leader, runner_up = ranked[0], ranked[1]
        top_two = (leader.label, runner_up.label)
        separated = not (
            leader.ci_low <= runner_up.ci_high
            and runner_up.ci_low <= leader.ci_high
        )

    return Report(
        config=config,
        matches=results,
        rows=rows,
        pairs=pairs,
        factions=factions,
        invalid=[result for result in results if not result.valid],
        top_two=top_two,
        top_two_separated=separated,
        by_victory=sum(1 for result in valid if result.reason == "winner"),
        at_round_cap=sum(1 for result in valid if result.reason == "max_rounds"),
        content_sets=_content_reports(config, results),
    )


def _ms(seconds: float) -> str:
    return f"{seconds * 1000.0:.1f}"


def render_text(report: Report) -> str:
    """The report as one ASCII table plus short sections (safe on a cp1250 console)."""
    config = report.config
    lineups = len(config.lineup_starts())
    matches = config.games * config.matches_per_seed()
    budget = (
        f"{config.iterations} iteration(s) per decision (reproducible)"
        if config.time_limit is None
        else f"time limit {config.time_limit}s per decision (NOT reproducible)"
    )
    factions = (
        "random per base seed (implemented, one per family)"
        if config.factions is None
        else ", ".join(config.factions)
    )
    fair = 100.0 / config.players
    lines = [
        f"Arena: {config.games} base seed(s) x {lineups} line-up(s) x {config.players} "
        f"rotations = {matches} match(es), {config.players} players, seed {config.seed}, "
        f"jobs {config.jobs}",
        f"Content: {config.content} (every match; --content official|pax)",
        f"Budget: {budget}; max rounds {config.max_rounds}, VP target {config.vp} "
        f"(the game's vps_to_win), step limit {config.step_limit}",
        f"Factions: {factions}",
        f"Fair share per seat: {fair:.1f}% (a tie at the round cap splits the win 1/k).",
        "",
        f"{'contestant':<16} {'algorithm':<10} {'seats':>5} {'wins':>5} {'win%':>6} "
        f"{'fair%':>6} {'95% CI':<15} {'avgVP':>6} {'rank':>5} {'dec.':>6} {'plan%':>6} "
        f"{'void':>5} {'avg ms':>8} {'p95 ms':>8} {'max ms':>8} {'fall':>5} {'err':>4} {'rej':>5}",
    ]
    for row in report.rows:
        lines.append(
            f"{row.label:<16} {row.algorithm:<10} {row.seats:>5} {row.wins:>5.1f} "
            f"{row.win_rate * 100:>5.1f}% {row.fair_share * 100:>5.1f}% "
            f"{row.ci_low:.2f}..{row.ci_high:.2f}      "
            f"{row.avg_vp:>6.2f} {row.avg_rank:>5.2f} {row.decisions:>6} "
            f"{(100.0 * row.planned_decisions / row.decisions if row.decisions else 0.0):>5.1f}% "
            f"{row.voided_plans:>5} {_ms(row.avg_seconds):>8} {_ms(row.p95_seconds):>8} "
            f"{_ms(row.max_seconds):>8} {row.fallbacks:>5} {row.errors:>4} "
            f"{row.rejected_composed:>5}"
        )
    lines.append("")
    lines.append(
        f"Ended by victory: {report.by_victory}, at the round cap: {report.at_round_cap}, "
        f"invalid: {len(report.invalid)} (invalid matches count for nobody)"
    )
    lines.append("Per content set (standings from that set's valid matches):")
    for section in report.content_sets:
        lines.append(
            f"  {section.content_set}: {section.matches} match(es), {section.valid} valid, "
            f"{section.invalid} invalid, {section.by_victory} by victory, "
            f"{section.at_round_cap} at the round cap"
        )
        for row in section.rows:
            lines.append(
                f"    {row.label:<16} {row.algorithm:<10} seats {row.seats:>4} "
                f"wins {row.wins:>5.1f} ({row.win_rate * 100:>5.1f}%) "
                f"avgVP {row.avg_vp:>5.2f} fall {row.fallbacks:>4} err {row.errors:>3}"
            )
    if report.top_two is not None:
        first, second = report.top_two
        verdict = (
            "the sample is too small to separate them (their 95% intervals overlap)"
            if not report.top_two_separated
            else "their 95% intervals do not overlap"
        )
        lines.append(f"Top two: {first} vs {second} - {verdict}.")
    if report.pairs:
        lines.append("Pairwise (every seat of the first above every seat of the second):")
        for pair in report.pairs:
            lines.append(
                f"  {pair.above} over {pair.below}: {pair.wins:g}/{pair.pairs} seat pairs "
                f"({pair.rate * 100:.1f}%)"
            )
    if report.factions:
        lines.append("Factions:")
        for faction in report.factions:
            lines.append(
                f"  {faction.faction}: seats {faction.seats}, wins {faction.wins:.1f}, "
                f"avg VP {faction.avg_vp:.2f}"
            )
    if report.invalid:
        lines.append(f"Invalid matches: {len(report.invalid)}")
        for result in report.invalid:
            lines.append(
                f"  seed {result.seed} line-up {result.start} rotation {result.rotation}: "
                f"{result.reason} - {result.detail}"
                + (f" [failure: {result.failure_file}]" if result.failure_file else "")
            )
    else:
        lines.append("Invalid matches: 0")
    examples = [f"  {row.label}: {text}" for row in report.rows for text in row.examples[:2]]
    if examples:
        lines.append("Algorithm problems:")
        lines.extend(examples)
    return "\n".join(lines)


def _contestant_dict(row: ContestantRow) -> dict[str, Any]:
    """One standings row as JSON (shared by the whole run and each content set)."""
    return {
        "label": row.label,
        "algorithm": row.algorithm,
        "seats": row.seats,
        "wins": row.wins,
        "win_rate": row.win_rate,
        "fair_share": row.fair_share,
        "ci95": [row.ci_low, row.ci_high],
        "avg_vp": row.avg_vp,
        "avg_rank": row.avg_rank,
        "decisions": row.decisions,
        "avg_seconds": row.avg_seconds,
        "p95_seconds": row.p95_seconds,
        "max_seconds": row.max_seconds,
        "fallbacks": row.fallbacks,
        "errors": row.errors,
        "rejected_composed": row.rejected_composed,
        "rejected_generated": row.rejected_generated,
        "examples": row.examples,
        "planned_decisions": row.planned_decisions,
        "voided_plans": row.voided_plans,
    }


def report_dict(report: Report) -> dict[str, Any]:
    """The machine-readable report (matches are the reproducible part: no timings)."""
    return {
        "kind": "arena_report",
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "config": config_to_dict(report.config),
        "summary": {
            "matches": len(report.matches),
            "valid": len(report.matches) - len(report.invalid),
            "invalid": len(report.invalid),
            "by_victory": report.by_victory,
            "at_round_cap": report.at_round_cap,
            "players": report.config.players,
            "base_seeds": report.config.games,
            "lineups": len(report.config.lineup_starts()),
            "content": report.config.content,
            "content_sets": {
                section.content_set: section.matches for section in report.content_sets
            },
        },
        "contestants": [_contestant_dict(row) for row in report.rows],
        "content_sets": [
            {
                "content_set": section.content_set,
                "matches": section.matches,
                "valid": section.valid,
                "invalid": section.invalid,
                "by_victory": section.by_victory,
                "at_round_cap": section.at_round_cap,
                "contestants": [_contestant_dict(row) for row in section.rows],
            }
            for section in report.content_sets
        ],
        "pairs": [
            {
                "above": pair.above,
                "below": pair.below,
                "pairs": pair.pairs,
                "wins": pair.wins,
                "rate": pair.rate,
            }
            for pair in report.pairs
        ],
        "factions": [
            {
                "faction": row.faction,
                "seats": row.seats,
                "wins": row.wins,
                "avg_vp": row.avg_vp,
            }
            for row in report.factions
        ],
        "top_two": None
        if report.top_two is None
        else {
            "first": report.top_two[0],
            "second": report.top_two[1],
            "separated": report.top_two_separated,
        },
        "invalid": [
            {
                "match": match_to_dict(result.match),
                "reason": result.reason,
                "detail": result.detail,
                "failure_file": result.failure_file,
            }
            for result in report.invalid
        ],
        "matches": [
            {"match": match_to_dict(result.match), **result.outcome()}
            for result in report.matches
        ],
    }


def raw_results_dict(config: ArenaConfig, results: list[MatchResult]) -> dict[str, Any]:
    """The bare match results, before any aggregation (recovery copy, T-0028).

    ``--replay`` accepts this document too (it has ``config`` + ``matches`` with ``match``).
    """
    return {
        "kind": "arena_raw_results",
        "generated": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "config": config_to_dict(config),
        "matches": [
            {
                "match": match_to_dict(result.match),
                "seats": [
                    {
                        "player_id": seat.player_id,
                        "label": seat.label,
                        "algorithm": seat.algorithm,
                        "faction": seat.faction,
                        "params": dict(seat.params),
                    }
                    for seat in result.seats
                ],
                **result.outcome(),
                "detail": result.detail,
                "failure_file": result.failure_file,
                "save_file": result.save_file,
                "seconds": result.seconds,
            }
            for result in results
        ],
    }


def write_raw_results(
    config: ArenaConfig, results: list[MatchResult], path: Path
) -> Path:
    """Writes every match result before the report is aggregated; returns the path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(raw_results_dict(config, results), ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )
    return path


def write_json(report: Report, path: Path) -> Path:
    """Writes the JSON report (``--replay`` accepts it) and returns the path."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(report_dict(report), ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )
    return path


__all__ = [
    "ContentReport",
    "ContestantRow",
    "FactionRow",
    "PairRow",
    "Report",
    "build_report",
    "percentile",
    "raw_results_dict",
    "render_text",
    "report_dict",
    "wilson_interval",
    "write_json",
    "write_raw_results",
]
