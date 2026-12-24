"""One arena match: a complete deterministic game between contestants (T-0010 step 2).

A match is one base seed, one line-up start and one rotation of the contestants over the seats.
Every base seed fixes the map, factions and decks (``core.new_game.create_game`` with
``Random(seed)``), and is played once per seat assignment, so the luck of a map, a faction or a
seat cancels out. With fewer contestants than seats the line-up repeats round-robin; the
tournament also plays the line-ups that start from each next contestant, so every contestant
holds the same number of seats in total (``config.ArenaConfig.lineup_starts``).

Each decision gets only an ``Observation`` (``engine.observation.observe``) and a seed derived
from ``(match seed, step, player)``; the algorithm runs inline (the match itself already runs in
an arena worker) and its try order is ``DecisionResult.moves(legal)``. Rejected candidates,
fallbacks and algorithm errors are counted per contestant — an algorithm that raises is
reported and the game continues with the safe default move.

Every match carries the content set of the run (``official`` or ``pax-1.1``, T-0079); the match
builds the matching registry, creates the game on that set and the report splits statistics by
it, so an official number can never quietly mix with a PAX one.

The match ends with the engine's winner (the VP target is ``state.vps_to_win``) or at
``max_rounds``. At the cap, seats tied on VP share the average rank and the top tie shares the
win; there is no fake winner by initiative. ``stalled`` / ``error`` / ``step_limit`` make the
match INVALID: it counts for nobody and leaves a failure file with the state before the
failing step. A seat repeating the same action 20 times without changing the state is a stall
(the pass-loop guard), not 5000 wasted moves.
"""

from __future__ import annotations

import json
import random
import sys
import time
import traceback
import zlib
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import asdict, dataclass, field, replace
from pathlib import Path
from typing import Any, cast

from src.arena.config import (
    ArenaConfig,
    Contestant,
    config_to_dict,
    merge_seen_file,
    move_signatures,
    read_seen_file,
)
from src.core import actor, variants
from src.core.actor import ActorError
from src.core.event_store import MAP_META_KEY, EventStore, SnapshotDraft
from src.core.game_state import GameState
from src.core.hex_grid import HexGrid
from src.core.new_game import NewGameOptions, create_game
from src.core.registry import StaticDataRegistry
from src.core.setup_service import PlayerSetupInput
from src.core.sources import AGENDA_STANDARD
from src.engine import compute, simulate
from src.engine.actions import Action
from src.engine.observation import observe
from src.engine.signature import action_signature

VALID_REASONS = frozenset({"winner", "max_rounds"})
"""Match endings that count (every other reason makes the match invalid)."""

REPEAT_LIMIT = 20
"""Same seat + action + unchanged state this many times = a loop, not a game (point 5)."""

_HISTORY = 30
"""Actions kept for a failure file (the last accepted moves before the failure)."""
_EXAMPLES = 5
"""Error/rejection texts kept per contestant in one match."""

_REGISTRIES: dict[str, StaticDataRegistry] = {}


def arena_registry(content_set: str = variants.OFFICIAL) -> StaticDataRegistry:
    """One registry per content set per process (``official`` or ``pax-1.1``)."""
    content_set = variants.validate_content_set(content_set)
    registry = _REGISTRIES.get(content_set)
    if registry is None:
        registry = StaticDataRegistry(content_set=content_set)
        _REGISTRIES[content_set] = registry
    return registry


def arena_variants(content_set: str = variants.OFFICIAL) -> tuple[list[str], str]:
    """Legacy ``(variant ids, agenda variant)`` shape of a content set.

    The eight variant modules are gone (T-0075); callers that still pass module ids only need
    PAX for the non-official set. Kept for the engine tests that build a game by hand.
    """
    return ([variants.PAX] if content_set == variants.PAX else []), AGENDA_STANDARD


@dataclass(frozen=True)
class Seat:
    """A player seat exactly as ``core.new_game.create_game`` takes it (structural protocol).

    ``core.setup_service.PlayerSetupInput`` is a protocol, so the arena feeds it without
    importing the API DTO (the arena must not import ``src.api``).
    """

    control_type: str = "BOT"
    faction_id: str | None = None
    player_id: str | None = None
    name: str | None = None
    color: str | None = None
    difficulty: str | None = "EASY"
    personality: str | None = None
    home_position: str | None = None
    starting_tech: list[str] | None = None


@dataclass(frozen=True)
class Match:
    """One game: base seed, line-up start, rotation, factions and contestants by seat.

    ``content_set`` is ``official`` or ``pax-1.1`` — one base seed plays exactly one content
    set, and the match list records it so a report can split statistics (T-0079).
    """

    seed: int
    start: int
    rotation: int
    factions: tuple[str, ...]
    contestants: tuple[Contestant, ...]
    content_set: str = variants.OFFICIAL

    @property
    def name(self) -> str:
        return f"seed{self.seed}-s{self.start}-r{self.rotation}"

    @property
    def player_ids(self) -> tuple[str, ...]:
        return tuple(f"p{index + 1}" for index in range(len(self.contestants)))


@dataclass(frozen=True)
class SeatRecord:
    """The competitor sitting in one seat of a finished match (report and failure file)."""

    player_id: str
    label: str
    algorithm: str
    params: dict[str, Any]
    faction: str


@dataclass
class ContestantStats:
    """What one contestant did in one match (merged per contestant by the report)."""

    decisions: int = 0
    errors: int = 0
    fallbacks: int = 0
    rejected_composed: int = 0
    rejected_generated: int = 0
    planned_decisions: int = 0
    """Decisions that followed a plan (``DecisionResult.reason``, R65 65.11)."""
    voided_plans: int = 0
    """Plans that became void and were replanned (``DecisionResult.reason``)."""
    times: list[float] = field(default_factory=list)
    examples: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    """The last few decision reasons (failure file only, never a player answer)."""


@dataclass
class MatchResult:
    """Verdict of one match, per SEAT (picklable, no state).

    ``seat_vps``/``seat_ranks``/``seat_wins`` are keyed by player id: every statistic in the
    report is per seat, because a contestant may hold several seats in one match. ``winner``
    is only the engine's winner label (``None`` at the round cap, where ties share the win).
    A seat eliminated during the match keeps its row (0 VP, the shared last rank, no win):
    the report must never lose a whole tournament to a missing key (T-0028).
    """

    seed: int
    start: int
    rotation: int
    factions: list[str]
    seats: list[SeatRecord]
    valid: bool
    reason: str
    detail: str
    winner: str | None
    winner_player: str | None
    rounds: int
    steps: int
    seat_vps: dict[str, int]
    seat_ranks: dict[str, float]
    seat_wins: dict[str, float]
    stats: dict[str, ContestantStats]
    seconds: float
    failure_file: str | None = None
    save_file: str | None = None
    content_set: str = variants.OFFICIAL
    seen: list[str] = field(default_factory=list)

    @property
    def match(self) -> Match:
        return Match(
            seed=self.seed,
            start=self.start,
            rotation=self.rotation,
            factions=tuple(self.factions),
            contestants=tuple(
                Contestant(label=seat.label, algorithm=seat.algorithm, params=dict(seat.params))
                for seat in self.seats
            ),
            content_set=self.content_set,
        )

    def outcome(self) -> dict[str, Any]:
        """The deterministic part of the result (per seat) for cross-run comparisons."""
        return {
            "seed": self.seed,
            "start": self.start,
            "rotation": self.rotation,
            "content_set": self.content_set,
            "valid": self.valid,
            "reason": self.reason,
            "winner": self.winner,
            "winner_player": self.winner_player,
            "rounds": self.rounds,
            "steps": self.steps,
            "seat_vps": dict(self.seat_vps),
            "seat_ranks": dict(self.seat_ranks),
            "seat_wins": dict(self.seat_wins),
        }


@dataclass
class LoopGuard:
    """The pass-loop guard: one seat repeating a no-op action is a stall, not a game.

    Cheap check first: the same player, action kind and parameters as the previous accepted
    move. Only then the states are compared (``==``), so an action that changes the state is
    progress even when it repeats.
    """

    limit: int = REPEAT_LIMIT
    _signature: tuple[str, str, str] | None = field(default=None, init=False)
    _count: int = field(default=0, init=False)

    def record(
        self, player_id: str, action: Action, before: GameState, after: GameState
    ) -> bool:
        """Counts one accepted action; ``True`` = the match is looping and must stop."""
        signature = (player_id, action.kind, action.model_dump_json())
        if signature == self._signature and before == after:
            self._count += 1
        else:
            self._signature = signature
            self._count = 1
        return self._count >= self.limit


def _decision_seed(match_seed: int, step: int, player_id: str) -> int:
    """Seeded from ``(match seed, step, player)`` — independent of ``PYTHONHASHSEED``."""
    return zlib.crc32(f"{match_seed}:{step}:{player_id}".encode())


def match_rng_seed(seed: int) -> int:
    """A non-zero ``state.rng_seed`` derived from the base seed (never ``secrets``).

    ``core.dice`` and ``core.reaction_window`` replace a zero ``rng_seed`` with a fresh
    ``secrets`` seed, which makes a dice roll or a bluff auto-pass differ in every process.
    Pinning it from the base seed keeps the arena reproducible and gives every rotation of a
    base seed the same luck (the deck order is shared too).
    """
    return seed % (2**31 - 2) + 1


def _example(stats: ContestantStats, text: str) -> None:
    if len(stats.examples) < _EXAMPLES:
        stats.examples.append(text)


def wants_seen(params: Mapping[str, Any]) -> bool:
    """Whether contestant params ask for novelty memory (``novelty > 0``)."""
    try:
        return float(params.get("novelty", 0.0)) > 0.0
    except (TypeError, ValueError):
        return False


def rank_seats(
    state: GameState, *, extra_seats: Sequence[str] = ()
) -> dict[str, float]:
    """Ranks by VP; seats tied on VP share the average rank (1..N, fractions allowed).

    A round cap with everyone on 0-1 VP must not crown the first player in initiative order:
    three players on the same score all get rank 2.0, two at the top get 1.5 each.

    An eliminated seat is no longer in ``state.players`` (RULES.md 66.3), so it counts as played
    with 0 VP and shares the last rank (``extra_seats`` names seats missing from the state
    entirely - the arena passes every seat of the match, so a report never has a hole).
    """
    groups: dict[int, list[str]] = {}
    for player_id, player in state.players.items():
        groups.setdefault(player.victory_points, []).append(player_id)
    gone = {record.player_id for record in state.eliminated_players} | set(extra_seats)
    for player_id in sorted(gone - set(state.players)):
        groups.setdefault(0, []).append(player_id)
    ranks: dict[str, float] = {}
    position = 1
    for victory_points in sorted(groups, reverse=True):
        members = groups[victory_points]
        average = position + (len(members) - 1) / 2
        for player_id in members:
            ranks[player_id] = average
        position += len(members)
    return ranks


def shared_wins(state: GameState) -> dict[str, float]:
    """Win share per seat: the engine winner gets 1.0, a top tie at the cap gets 1/k each."""
    if not state.players:
        return {}
    if state.winner_id is not None:
        return {
            player_id: 1.0 if player_id == state.winner_id else 0.0
            for player_id in state.players
        }
    best = max(player.victory_points for player in state.players.values())
    leaders = [
        player_id
        for player_id, player in state.players.items()
        if player.victory_points == best
    ]
    share = 1.0 / len(leaders)
    return {
        player_id: share if player_id in leaders else 0.0
        for player_id in state.players
    }


def _waits(state: GameState, registry: StaticDataRegistry) -> tuple[list[dict[str, Any]], str]:
    """Machine-readable and text wait reasons; diagnostics never break the failure writer."""
    try:
        entries = [asdict(reason) for reason in actor.describe_wait_reasons(state, registry)]
    except Exception as exc:  # noqa: BLE001 - the broken state may break its own diagnosis
        entries = [{"error": repr(exc)}]
    try:
        text = actor.format_wait_reasons(state, registry)
    except Exception as exc:  # noqa: BLE001
        text = f"wait reasons unavailable ({exc!r})"
    return entries, text


def play_match(
    config: ArenaConfig,
    match: Match,
    *,
    clock: Callable[[], float] | None = None,
) -> MatchResult:
    """Plays one complete game; deterministic for ``(seed, iteration limit)``.

    ``clock`` is injected only so tests can freeze the decision timer; it is never read inside
    a rule (``src/engine`` bans ``time``).
    """
    config.validate()
    now = clock if clock is not None else time.perf_counter
    started = now()
    registry = arena_registry(match.content_set)

    supply_seen = not config.disable_seen
    track_seen = supply_seen and any(
        wants_seen(contestant.params) for contestant in match.contestants
    )
    novelty_seats = (
        {
            f"p{index + 1}"
            for index, contestant in enumerate(match.contestants)
            if wants_seen(contestant.params)
        }
        if supply_seen
        else set()
    )
    if not supply_seen:
        seen_input = []
    elif config.seen_input is not None:
        seen_input = sorted(set(str(entry) for entry in config.seen_input))
    elif config.seen_file is not None:
        seen_input, seen_warning = read_seen_file(config.seen_file)
        if seen_warning is not None:
            print(f"arena: {seen_warning}", file=sys.stderr, flush=True)
    else:
        seen_input = []
    match_seen: set[str] = set(seen_input)

    if len(match.contestants) != len(match.factions):
        raise ValueError(
            f"Match {match.name} has {len(match.contestants)} contestants "
            f"but {len(match.factions)} factions."
        )
    seats = [
        # The display name must be unique per seat (the setup rejects duplicates); the report
        # identifies a competitor by its contestant label, not by this name.
        Seat(
            player_id=f"p{index + 1}",
            faction_id=faction,
            name=f"{contestant.label}-{index + 1}",
        )
        for index, (contestant, faction) in enumerate(
            zip(match.contestants, match.factions, strict=True)
        )
    ]
    options = NewGameOptions(
        # ``Seat`` is a frozen dataclass; the protocol only needs readable attributes.
        players=cast("Sequence[PlayerSetupInput]", seats),
        random_map=True,
        content_set=match.content_set,
        # Arena contestants are autonomous seats by default (``--no-autonomy`` opts out).
        bot_autonomy=config.autonomy,
    )
    state, grid = create_game(registry, options, random.Random(match.seed))
    # ``--vp`` is the game's real target: the engine ends the game itself (apply_victory), so
    # the algorithms see the same threshold a human game would have.
    state.vps_to_win = config.vp
    # No ``secrets`` in a seeded game: dice and bluff windows must be reproducible (see
    # ``match_rng_seed``). The input state is fresh, so setting the field is safe.
    state.rng_seed = match_rng_seed(match.seed)
    state.rng_counter = 0
    table = simulate.Table(state=state, grid=grid, registry=registry)
    placements = tuple(grid.to_placements())
    records = [
        SeatRecord(
            player_id=seat.player_id or "",
            label=contestant.label,
            algorithm=contestant.algorithm,
            params=dict(contestant.params),
            faction=faction,
        )
        for seat, contestant, faction in zip(seats, match.contestants, match.factions, strict=True)
    ]
    by_player = {record.player_id: record for record in records}
    stats = {record.label: ContestantStats() for record in records}
    history: deque[dict[str, Any]] = deque(maxlen=_HISTORY)
    snapshots: list[tuple[GameState, str]] = [(state, "game:new")] if config.save_games else []
    guard = LoopGuard()
    # One opaque algorithm memory per seat (R65 65.11): handed to the seat's next decision,
    # stored only when the move the algorithm wanted first was accepted.
    memories: dict[str, Any] = {}

    steps = 0
    reason = "step_limit"
    detail = f"{config.step_limit} moves"
    pre_state = table.state
    failure_traceback: str | None = None
    try:
        for step in range(config.step_limit):
            current = table.state
            if current.winner_id is not None:
                reason = "winner"
                detail = f"{current.winner_id} won ({current.end_reason})"
                break
            if current.round_number > config.max_rounds:
                reason = "max_rounds"
                detail = f"round {current.round_number} > {config.max_rounds}; ranked by VP"
                break
            pre_state = current
            moved = False
            looped = False
            # ``Table.iter_seats`` is lazy: seats after the accepted move are never computed.
            for player_id, legal in table.iter_seats():
                record = by_player[player_id]
                contestant_stats = stats[record.label]
                request_params = dict(record.params)
                if track_seen and player_id in novelty_seats:
                    request_params["seen"] = move_signatures(match_seen)
                request = compute.DecisionRequest(
                    observation=observe(table.state, table.context(), player_id),
                    legal=tuple(legal),
                    algorithm=record.algorithm,
                    params=request_params,
                    seed=_decision_seed(match.seed, step, player_id),
                    max_iterations=config.iterations,
                    deadline_s=config.time_limit,
                    placements=placements,
                    memory=memories.get(player_id),
                )
                decision_started = now()
                try:
                    # Inline on purpose: the arena needs the error text, not a silent default.
                    decision = compute.decide(
                        request,
                        compute.DecisionContext(
                            engine=table.context(),
                            budget=compute.Budget(
                                max_iterations=config.iterations,
                                deadline_s=config.time_limit,
                                clock=now,
                            ),
                            rng=random.Random(request.seed),
                        ),
                    )
                except Exception as exc:  # noqa: BLE001 - every failed decision is reported
                    contestant_stats.errors += 1
                    contestant_stats.fallbacks += 1
                    contestant_stats.times.append(now() - decision_started)
                    contestant_stats.decisions += 1
                    _example(
                        contestant_stats,
                        f"{type(exc).__name__}: {exc} (round {current.round_number})",
                    )
                    decision = compute.default_result(
                        request, error=f"{type(exc).__name__}: {exc}"
                    )
                else:
                    contestant_stats.times.append(now() - decision_started)
                    contestant_stats.decisions += 1
                    if decision.fallback or decision.error is not None:
                        contestant_stats.fallbacks += 1
                        _example(
                            contestant_stats,
                            f"fallback: {decision.error or 'no reason given'}",
                        )
                reason_text = decision.reason or ""
                if reason_text.startswith("followed plan"):
                    contestant_stats.planned_decisions += 1
                if reason_text.startswith("plan void"):
                    contestant_stats.voided_plans += 1
                if reason_text:
                    contestant_stats.reasons.append(reason_text)
                    del contestant_stats.reasons[:-_EXAMPLES]
                composed = list(decision.actions)
                moves_try = decision.moves(legal)
                for action in moves_try:
                    before_action = table.state
                    try:
                        table.apply(action)
                    except (ValueError, ActorError) as exc:
                        if any(action == candidate for candidate in composed):
                            contestant_stats.rejected_composed += 1
                            kind = "composed"
                        else:
                            contestant_stats.rejected_generated += 1
                            kind = "generated"
                        _example(contestant_stats, f"rejected {kind} {action.kind}: {exc}")
                        continue
                    # Only the accepted first move stores the new memory (R65 65.11).
                    compute.remember_memory(
                        memories,
                        player_id,
                        decision.memory,
                        action,
                        moves_try[0] if moves_try else None,
                    )
                    history.append(action.model_dump(mode="json"))
                    if track_seen:
                        match_seen.add("move:" + action_signature(action, request.observation))
                    if config.save_games:
                        snapshots.append((table.state, action.kind))
                    moved = True
                    if guard.record(player_id, action, before_action, table.state):
                        reason = "stalled"
                        detail = (
                            f"{player_id} ({record.label}) repeated {action.kind} "
                            f"{REPEAT_LIMIT} times without changing the state "
                            f"(round {table.state.round_number}); the rules are looping"
                        )
                        looped = True
                    break
                if moved:
                    break
            if looped:
                steps += 1
                break
            if moved:
                steps += 1
                continue
            if table.advance_clock():
                continue
            reason = "stalled"
            waits_text = _waits(table.state, registry)[1]
            detail = (
                f"round {table.state.round_number}, phase {table.state.phase.value}, "
                f"active {table.state.active_player_id}; {waits_text}"
            )
            break
    except Exception as exc:  # noqa: BLE001 - a crash is an invalid match, with a report
        reason = "error"
        detail = f"{type(exc).__name__}: {exc}"
        failure_traceback = traceback.format_exc()

    final = table.state
    seat_ids = [record.player_id for record in records]
    # Every seat is reported, also one eliminated during the game (RULES.md 66): it counts as
    # played with 0 VP and the shared last rank, and never wins (``wins`` has no entry for it).
    # Before T-0028 the seat was simply missing and the whole report died on a ``KeyError``.
    ranks = rank_seats(final, extra_seats=seat_ids)
    wins = shared_wins(final)
    seat_vps = {
        record.player_id: (
            final.players[record.player_id].victory_points
            if record.player_id in final.players
            else 0
        )
        for record in records
    }
    valid = reason in VALID_REASONS
    winner_player = final.winner_id
    winner = (
        by_player[winner_player].label
        if valid and winner_player is not None and winner_player in by_player
        else None
    )
    result = MatchResult(
        seed=match.seed,
        start=match.start,
        rotation=match.rotation,
        factions=list(match.factions),
        seats=records,
        valid=valid,
        reason=reason,
        detail=detail,
        winner=winner,
        winner_player=winner_player if valid else None,
        rounds=final.round_number,
        steps=steps,
        seat_vps=seat_vps,
        seat_ranks={player_id: ranks[player_id] for player_id in seat_vps},
        seat_wins={player_id: wins.get(player_id, 0.0) for player_id in seat_vps},
        stats=stats,
        seconds=now() - started,
        content_set=match.content_set,
        seen=sorted(match_seen) if track_seen else [],
    )
    if track_seen and config.seen_file is not None:
        try:
            _merged, seen_warning = merge_seen_file(config.seen_file, match_seen)
            if seen_warning is not None:
                print(f"arena: {seen_warning}", file=sys.stderr, flush=True)
        except Exception as exc:  # noqa: BLE001 - a broken path is reported, not a crash
            print(
                f"arena: could not write seen file {config.seen_file}: {exc}",
                file=sys.stderr,
                flush=True,
            )
    if not valid:
        result.failure_file = str(
            _write_failure(
                config,
                result,
                match,
                grid,
                pre_state=pre_state,
                final=final,
                history=list(history),
                traceback_text=failure_traceback,
                registry=registry,
                seen_input=sorted(seen_input),
            )
        )
    if config.save_games:
        result.save_file = str(_write_save(config, match, grid, snapshots))
    return result


def _write_failure(
    config: ArenaConfig,
    result: MatchResult,
    match: Match,
    grid: HexGrid,
    *,
    pre_state: GameState,
    final: GameState,
    history: list[dict[str, Any]],
    traceback_text: str | None,
    registry: StaticDataRegistry,
    seen_input: Sequence[str] = (),
) -> Path:
    """Writes everything needed to reproduce an invalid match (T-0010 step 6)."""
    waits, waits_text = _waits(final, registry)
    path = config.out / "failures" / f"match_{match.name}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    document = {
        "kind": "arena_failure",
        "reason": result.reason,
        "detail": result.detail,
        "waits": waits,
        "waits_text": waits_text,
        "traceback": traceback_text,
        "config": config_to_dict(config),
        "match": match_to_dict(match),
        "seen": list(seen_input),
        "seats": [asdict(seat) for seat in result.seats],
        # Per-contestant counters and the last decision reasons (R65 65.11): the memory
        # itself is never written — it is not part of the game and must not be replayed.
        "contestant_stats": {
            label: {
                "decisions": entry.decisions,
                "errors": entry.errors,
                "fallbacks": entry.fallbacks,
                "rejected_composed": entry.rejected_composed,
                "rejected_generated": entry.rejected_generated,
                "planned_decisions": entry.planned_decisions,
                "voided_plans": entry.voided_plans,
                "reasons": list(entry.reasons),
                "examples": list(entry.examples),
            }
            for label, entry in result.stats.items()
        },
        "last_actions": history,
        "pre_state": pre_state.model_dump(mode="json"),
        "state": final.model_dump(mode="json"),
        "map": grid.to_placements(),
    }
    path.write_text(json.dumps(document, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def _write_save(
    config: ArenaConfig,
    match: Match,
    grid: HexGrid,
    snapshots: Sequence[tuple[GameState, str]],
) -> Path:
    """Writes the game as a normal save: one history entry per accepted step (step 7)."""
    path = config.out / "games" / f"match_{match.name}.db"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)  # a replay of the same match replaces its save
    store = EventStore(path)
    try:
        drafts = [SnapshotDraft(state, label) for state, label in snapshots]
        store.commit_many(drafts, meta={MAP_META_KEY: json.dumps(grid.to_placements())})
    finally:
        store.close()
    return path


def match_to_dict(match: Match) -> dict[str, Any]:
    """JSON-safe match (the report, a failure file and ``--replay`` share it)."""
    return {
        "seed": match.seed,
        "start": match.start,
        "rotation": match.rotation,
        "content_set": match.content_set,
        "factions": list(match.factions),
        "contestants": [
            {"label": c.label, "algorithm": c.algorithm, "params": c.params}
            for c in match.contestants
        ],
    }


def match_from_dict(doc: Mapping[str, Any]) -> Match:
    """Rebuilds a match written by :func:`match_to_dict`."""
    raw = doc.get("contestants") or []
    if not isinstance(raw, list) or not raw:
        raise ValueError("The file has no usable 'contestants' list for the match.")
    contestants = tuple(
        Contestant(
            label=str(entry["label"]),
            algorithm=str(entry["algorithm"]),
            params=dict(entry.get("params") or {}),
        )
        for entry in raw
    )
    factions = doc.get("factions") or []
    if not isinstance(factions, list):
        raise ValueError("The file has no usable 'factions' list for the match.")
    return Match(
        seed=int(doc["seed"]),
        start=int(doc.get("start", 0)),
        rotation=int(doc.get("rotation", 0)),
        factions=tuple(str(f) for f in factions),
        contestants=contestants,
        content_set=str(doc.get("content_set", variants.OFFICIAL)),
    )


def replay_document(path: Path) -> tuple[ArenaConfig, Match]:
    """Reads a failure file or a report and returns the one match to repeat (``--replay``).

    A failure file names exactly one match. A report repeats its first invalid match; with
    every match valid it repeats the first one (the report's matches are in a stable order).
    """
    from src.arena.config import config_from_dict

    document = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(document, dict):
        raise ValueError(f"{path} is not an arena report or failure file.")
    if "match" in document:
        match_doc = document["match"]
    else:
        matches = document.get("matches") or []
        if not isinstance(matches, list) or not matches:
            raise ValueError(f"{path} lists no matches to replay.")
        rows = [entry["match"] for entry in matches if isinstance(entry, dict) and "match" in entry]
        invalid = [
            entry["match"]
            for entry in matches
            if isinstance(entry, dict) and entry.get("valid") is False and "match" in entry
        ]
        match_doc = (invalid or rows)[0]
    config_doc = document.get("config")
    if not isinstance(config_doc, dict):
        raise ValueError(f"{path} has no 'config' section.")
    config = config_from_dict(config_doc)
    seen = document.get("seen")
    if isinstance(seen, list):
        # Keep the persisted disable_seen (T-0758): a replay of a legacy replay still writes
        # "seen": [], and must not turn novelty back on. Old files without the key default False.
        config = replace(config, seen_input=tuple(str(entry) for entry in seen))
    elif "match" in document:
        # A failure file written before T-0733 has no "seen" key: replay the old behaviour
        # (no params["seen"], so greedy novelty stays off even with novelty > 0).
        config = replace(config, seen_input=None, disable_seen=True)
    return config, match_from_dict(match_doc)


__all__ = [
    "ContestantStats",
    "LoopGuard",
    "Match",
    "MatchResult",
    "REPEAT_LIMIT",
    "Seat",
    "SeatRecord",
    "VALID_REASONS",
    "arena_registry",
    "arena_variants",
    "match_from_dict",
    "match_to_dict",
    "move_signatures",
    "play_match",
    "rank_seats",
    "replay_document",
    "shared_wins",
    "wants_seen",
]
