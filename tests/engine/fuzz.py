"""Bot game fuzzer: hundreds of random games through the real API, hunting for crashes (B4/B5).

Every game: random factions (3-6 from the playable pool), random seed, random bot (``legal_actions``
candidates in the scenario policy's order, random order of the players asked - like the network).
After EVERY accepted action we check:

- the action catalog against HTTP (the ``BotTable`` driver),
- state invariants (``check_invariants`` + ``Invariants``: command token conservation, no negative
  units, a fleet pool excess only with an open window, action cards never multiply),
- every ``--web-data-every`` steps: the web-data document for every player must be valid JSON,
- every ``--roundtrip-every`` steps (default 1, independent of ``--web-data-every``): GameState
  JSON round-trip, projections, and every viewer's web-data identical before/after the round-trip
  inject,
- every ``--reload-every`` steps (default 0: off): write the state to a temp ``EventStore`` save,
  read it back through the migrations, inject it and require the GameState and every viewer's
  web-data unchanged (the game then continues from the reloaded state),
- with ``--illegal P``: with probability P we mutate a legal action (wrong actor, bad target, too
  small a payment, negative numbers). When the ``core`` referee rejects it, HTTP must answer 403/422
  and NOT change the state (and ``core`` must not mutate its input).

A failure = a JSON file in the report directory: seed, scenario, factions, last actions, traceback
and a state snapshot (to replay with ``BotTable.inject`` or God-Mode).

Scenarios (``--scenario``): ``mixed`` (default: bots and "humans", reaction cards, 50% agenda),
``combat`` (aggressive policy: activations, movement, fights, invasions), ``agenda`` (Custodians
removed, voting), ``cards`` (action cards and reactions, offers accepted), ``late`` (up to 10 VP /
12 rounds), ``random`` (the old fuzzer: random, no reaction cards).

Manual runs (large sample)::

    uv run python -m tests.engine.fuzz --games 300 --rounds 4 \\
        --web-data-every 10 --roundtrip-every 10 --jobs 8
    uv run python -m tests.engine.fuzz --games 10 --rounds 6 --require-kinds battle_roll,agenda_vote
    uv run python -m tests.engine.fuzz --games 40 --coverage-gate   # every ACTION_KINDS or a reason
    uv run python -m tests.engine.fuzz --replay 1234 --scenario combat   # one game from a seed
    uv run python -m tests.engine.fuzz --corpus      # every seed from fuzz_seeds.json
    uv run python -m tests.engine.fuzz --content pax --games 60 --rounds 4 --jobs 6  # PAX 1.0

``--content pax`` builds the PAX 1.0 registry (``arena.arena_registry``) and creates every game
with the PAX content set, so PAX decks, errata, relics, agendas, mechs and notes go through the
same invariants as the official set. Without it the official run is exactly the old one.

Two night-audit flags:

- ``--dump-windows DIR`` saves one loadable game (the format ``POST /saves/load`` reads) the
  first time each decision-window key appears in a game, at most two seeds per key, and writes
  ``DIR/<content>/index.json`` (key -> files, the seat that must decide, step, round, phase).
  The key is built from the web-data fields the frontend dispatches on (``pendingWindow``,
  ``reactionPause``, ``activeCombat``, ``pendingOffers``...), so T-0256 can open each window.
- ``--deal-rotation`` deals every seat a small slice of the action-card deck and one relic,
  rotated by the seed: over the run every action card and relic sits in some hand at least once.

Small set in pytest: ``tests/engine/test_fuzz_games.py``.
"""

from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import os
import random
import re
import shutil
import sys
import tempfile
import time
import traceback
import zlib
from collections import Counter, deque
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import FIRST_COMPLETED, Future, ProcessPoolExecutor, wait
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from src.arena.config import (
    DEFAULT_ITERATIONS,
    inside_saves,
    merge_seen_file,
    move_signatures,
    read_seen_file,
)
from src.arena.match import arena_registry
from src.core import (
    actor,
    capture,
    card_draw,
    command_tokens,
    economy,
    faction_support,
    limits,
    objectives,
    production,
    relics,
    rules_hooks,
    timing,
    variants,
    visibility,
)
from src.core import offers as offer_rules
from src.core.actor import ActorError
from src.core.custodians import SCORE_KEY as CUSTODIANS_KEY
from src.core.event_store import MAP_META_KEY, EventStore, SnapshotDraft
from src.core.game_state import ControlType, GameState, Phase, PlayerPrivateState, TacticalStep
from src.core.hex_grid import HexGrid
from src.core.map_string import random_map_string
from src.core.registry import StaticDataRegistry
from src.core.setup_service import variant_mentor
from src.core.unit_catalog import (
    ASYNC_ID_BY_BASE_TYPE,
    UNIT_CAP_BY_ASYNC_ID,
    is_space_unit,
)
from src.engine import actions as act
from src.engine import actions_tactical as tac
from src.engine import compute
from src.engine.actions import ACTION_KINDS, Action, apply_and_settle
from src.engine.contestants import Contestant, _starts_contestant, parse_contestants
from src.engine.legal import legal_actions
from src.engine.observation import observe
from src.engine.signature import action_signature
from tests.engine.driver import BotTable, Report, SeatPolicy

_HISTORY = 30
_TOKEN_UNITS = frozenset({"fighter", "infantry"})  # replacement tokens: no plastic limit
SEED_CORPUS = Path(__file__).with_name("fuzz_seeds.json")


class _UnsetSeen:
    """Sentinel: ``run_game`` was called without ``seen`` (fresh run auto-tracks greedy)."""


_UNSET_SEEN = _UnsetSeen()

# ``--content`` label -> content-set id (``core/variants.py``). The CLI says ``pax``; the state
# and the registry use the manifest id (``pax-1.1``).
CONTENT_LABELS: dict[str, str] = {"official": variants.OFFICIAL, "pax": variants.PAX}


def content_set_of(value: str | None, default: str = variants.OFFICIAL) -> str:
    """Content-set id of a ``--content`` label (``pax``), a stored id, or ``None`` (default)."""
    if not value:
        return default
    if value in CONTENT_LABELS:
        return CONTENT_LABELS[value]
    return variants.validate_content_set(value)


def content_label(content_set: str) -> str:
    """``--content``/corpus label of a content-set id (``pax-1.1`` -> ``pax``)."""
    return "pax" if content_set == variants.PAX else "official"


FUZZ_NOT_YET_COVERED: dict[str, str] = {
    # Covered by targeted tests in ``test_actions_parity`` (God-Mode states, hand limit).
    "phase_next": (
        "T-0276: the phase advances by itself (phase_flow auto-advance) and "
        "legal.py never emits PhaseNext"
    ),
    "phase_step": "only a status phase without steps (God-Mode state) - test_actions_parity",
    "round_next": "only an agenda without steps (God-Mode state) - test_actions_parity",
    "discard_excess": "hand limit 7 is rarely exceeded in a few rounds - test_actions_parity",
    # Manual openers of a step: core's ``auto_open_step`` opens it on ``TacticalNext``.
    "battle_start": "seen in --scenario siege; auto_open_step normally opens combat",
    "invasion_begin": "invasion opens on TacticalNext; the manual opener is for a blocked step",
    "exploration_draw": "the first card is drawn automatically; the action is the manual fallback",
    "exploration_choose": "needs several candidate cards (extra draw or a multi-trait planet)",
    # Rare board situations - a targeted scenario (units on the board) has to force them.
    "invasion_bombard": "seen in --scenario siege; needs BOMBARDMENT ships over a defended planet",
    "invasion_bombard_assign": "seen in --scenario siege (assignment after bombardment hits)",
    "invasion_defense_fire": "needs a PDS on the invaded planet (siege defends only home)",
    "invasion_defense_assign": "as invasion_defense_fire",
    "invasion_defense_pass": "as invasion_defense_fire",
    "invasion_custodians": "needs the Custodians token and a landing on Mecatol Rex",
    "space_cannon_pass": "the shooter passes instead of firing - rare (seen once in a 7-game run)",
    "held_pass": "nobody holds Sabotage, so the hold-play window usually lapses (held_release)",
    "agenda_discard": "speaker discards an unresolvable agenda (no legal outcome) - rare",
    "capacity_resolve": "capacity excess after a carrier dies / Space Cannon - rare in a sample",
    # B9 components (``tests/engine/test_parity_components.py`` has a crafted state for each):
    # a random game rarely owns the right relic/fragment/station/expedition at the right moment.
    "relic_forge": "needs 3 relic fragments of one type - a random game rarely purges enough",
    "frontier_card_play": "needs a frontier card kept in hand (Enigmatic Device) and 6 resources",
    "promissory_play": "reaction notes only (an ACTION note needs a matching window)",
    "technology_ability": "free tech abilities (Psychoarchaeology) need the tech and a target",
    "component_action": "ACTION technologies / legendary planets are rarely owned and legal",
    "station_convert": "a controlled, ready space station plus commodities - rare combination",
    "expedition_perform": "needs a free expedition slice affordable at the end of a turn",
    "thunders_edge_place": "the sixth expedition slice (Thunder's Edge) is rarely reached",
    "fracture_ingress": "The Fracture enters play (d10 roll 1/10) and its ingress waits for a pick",
    "capture_return_own": "needs own units captured by yourself (Vuil'raith/Devour)",
    "afb_extra_dice": "the AFB extra die source (Argent commander / Ambuscade) is rarely unlocked",
    "relic_reroll": "Crown of Thalnos plus combat rolls in the assign window",
    "relic_adjust": "Heart of Ixth plus combat rolls in the assign window",
    # Social actions of an AUTONOMOUS seat (RULES.md 65.9): the fuzzer plays passive bots, for
    # which the engine decides - ``tests/engine/test_parity_social.py`` covers each kind.
    "table_open": "autonomous seat only - test_parity_social",
    "table_side": "autonomous seat only - test_parity_social",
    "table_ready": "autonomous seat only - test_parity_social",
    "table_close": "autonomous seat only - test_parity_social",
    "debt_give": "autonomous seat only - test_parity_social",
    "debt_return": "autonomous seat only - test_parity_social",
    "boost_request": "autonomous seat only - test_parity_social",
    "boost_withdraw": "autonomous seat only - test_parity_social",
    "reaction_pause_pass": "autonomous seat only - test_parity_social",
    "epilogue_vote": "autonomous seat only - test_parity_social",
}
"""Kinds a random game practically never reaches - with a reason (``--coverage-gate``).

Covered by targeted tests in ``test_actions_parity``; the rest needs a targeted board scenario.
The list is meant to shrink."""


# --- Scenariusze -----------------------------------------------------------------------------

_COMBAT = frozenset({
    "tactical_activate", "tactical_move", "tactical_produce", "battle_start", "battle_roll",
    "battle_afb", "battle_assign", "battle_retreat", "space_cannon_fire", "space_cannon_assign",
    "invasion_begin", "invasion_bombard", "invasion_commit", "invasion_defense_fire",
    "invasion_custodians", "exploration_draw", "exploration_resolve",
})
_PASSIVE = frozenset({"turn_pass", "tactical_end", "space_cannon_pass", "invasion_defense_pass"})
_AGENDA = frozenset({"agenda_vote", "invasion_custodians", "agenda_decide"})
_CARDS = frozenset({"action_card_play", "offer_accept"})


@dataclass(frozen=True)
class Scenario:
    """Game preset: length, Custodians, reaction cards, "humans", policy preferences."""

    name: str
    rounds: int = 4
    until_vp: int | None = None
    custodians_removed: float = 0.5  # probability that the token is removed (agenda phase)
    reactions: bool = True
    humans: float = 0.0  # probability that a seat has control_type HUMAN
    favor: frozenset[str] = frozenset()  # kinds tried before others (with randomness)
    disfavor: frozenset[str] = frozenset()  # kinds tried last (with randomness)
    siege: bool = False  # give every player a bombardment fleet + a defended home planet


SCENARIOS: dict[str, Scenario] = {
    "random": Scenario("random", reactions=False),
    "mixed": Scenario(
        "mixed", humans=0.5, favor=_COMBAT | _AGENDA | _CARDS, disfavor=frozenset({"turn_pass"})
    ),
    "combat": Scenario("combat", rounds=6, favor=_COMBAT, disfavor=_PASSIVE),
    "agenda": Scenario(
        "agenda", custodians_removed=1.0, favor=_AGENDA | _COMBAT, disfavor=_PASSIVE
    ),
    "cards": Scenario("cards", favor=_CARDS | _COMBAT, disfavor=frozenset({"turn_pass"})),
    "siege": Scenario(
        "siege", rounds=6, custodians_removed=0.0, favor=_COMBAT, disfavor=_PASSIVE, siege=True
    ),
    "late": Scenario(
        "late", rounds=12, until_vp=10, custodians_removed=1.0, favor=_COMBAT | _AGENDA | _CARDS,
        disfavor=_PASSIVE,
    ),
}


def _hostile(state: GameState, position: str, pid: str) -> bool:
    """Whether a system holds another player's units or planets (a fight or an invasion target).

    Test-side policy only (the fuzzer sees the full state; the bot itself never does)."""
    system = state.systems.get(position)
    if system is None:
        return False
    if any(owner != pid for owner in system.planet_owners.values() if owner):
        return True
    zones = [system.space_units, *system.planet_units.values()]
    return any(
        other != pid and any(n > 0 for n in units.values())
        for zone in zones
        for other, units in zone.items()
    )


def _aggression(state: GameState | None, a: Action) -> float:
    """Extra weight for moves towards a fight: hostile activations, moves with cargo, landings on
    planets of other players (1.0 = neutral, lower = tried earlier)."""
    if state is None:
        return 1.0
    if isinstance(a, tac.TacticalActivate) and _hostile(state, a.position, a.player_id):
        return 0.1
    if isinstance(a, tac.TacticalMove) and a.cargo:
        return 0.5
    if isinstance(a, tac.InvasionCommit):
        position = state.invasion.position if state.invasion is not None else None
        system = state.systems.get(position or "")
        if system is not None and any(
            system.planet_owners.get(planet) not in (None, a.player_id) for planet in a.commits
        ):
            return 0.1
    return 1.0


def scenario_policy(
    scenario: Scenario,
    rng: random.Random,
    state_of: Callable[[], GameState | None] = lambda: None,
) -> Callable[[list[Action]], list[Action]]:
    """Random order with weights: ``favor`` usually first, ``disfavor`` usually last; scenarios
    that favor combat also prefer hostile targets (``_aggression``, needs ``state_of``)."""
    aggressive = "tactical_activate" in scenario.favor

    def weight(a: Action, state: GameState | None) -> float:
        base = 1.0
        if a.kind in scenario.favor:
            base = 0.2
        elif a.kind in scenario.disfavor:
            base = 5.0
        return base * (_aggression(state, a) if aggressive else 1.0)

    def policy(candidates: list[Action]) -> list[Action]:
        state = state_of() if aggressive else None
        keyed = [(rng.random() * weight(a, state), i, a) for i, a in enumerate(candidates)]
        return [a for _k, _i, a in sorted(keyed, key=lambda t: (t[0], t[1]))]

    return policy


# --- Per-seat policies (--seats) -------------------------------------------------------------

_CATALOG = "catalog"
"""Seat spec meaning today's scenario policy (the table-wide catalog order)."""


def _allowed_seat_params(algorithm: str, registry: StaticDataRegistry | None) -> set[str]:
    """Parameter keys one seat algorithm accepts (from its ``engine_config`` block)."""
    if algorithm == _CATALOG:
        return set()
    config = (registry or StaticDataRegistry()).engine_config.bot.algorithm_params
    return {key for key in config.get(algorithm, {}) if not key.startswith("_")}


def parse_seats(
    text: str, *, registry: StaticDataRegistry | None = None
) -> list[Contestant]:
    """Parses ``--seats`` into one contestant per seat, allowing repeated algorithms.

    The grammar is ``parse_contestants`` (``name``, ``label=name``, ``label=name:key=value,...``;
    ``;`` separates seats unambiguously). ``parse_contestants`` requires unique labels across a
    whole run, but seats repeat algorithms (``greedy:explore=0.3,greedy,random,catalog``), so
    each seat is split with the parser's own "starts a contestant" rule and parsed by it.
    Unknown algorithms and parameters are rejected (``catalog`` takes no parameters).
    """
    known = set(compute.algorithm_names()) | {_CATALOG}
    chunks: list[list[str]] = []
    for group in text.replace("\n", ";").split(";"):
        segments = [segment.strip() for segment in group.split(",") if segment.strip()]
        if not segments:
            continue
        chunks.append([segments[0]])
        for segment in segments[1:]:
            if _starts_contestant(segment, known):
                chunks.append([segment])
            else:
                chunks[-1].append(segment)
    if not chunks:
        raise ValueError("No seats given (try --seats greedy,random,catalog).")
    contestants: list[Contestant] = []
    for chunk in chunks:
        parsed = parse_contestants(",".join(chunk), known_algorithms=known)
        if len(parsed) != 1:
            raise ValueError(f"Expected one seat in {chunk!r}, got {len(parsed)}.")
        contestants.append(parsed[0])
    for contestant in contestants:
        if contestant.algorithm not in known:
            choices = ", ".join(sorted(known))
            raise ValueError(
                f"Unknown seat algorithm {contestant.algorithm!r}; registered: {choices}."
            )
        allowed = _allowed_seat_params(contestant.algorithm, registry)
        unknown = sorted(set(contestant.params) - allowed)
        if unknown:
            choices = ", ".join(sorted(allowed)) or "none"
            raise ValueError(
                f"Unknown parameter(s) for seat algorithm {contestant.algorithm!r}: {unknown}; "
                f"allowed: {choices}."
            )
    return contestants


def seat_lineup(contestants: list[Contestant], count: int) -> list[Contestant]:
    """One contestant per seat (``p1``..``pN``), cycling ``contestants`` when shorter."""
    if not contestants:
        raise ValueError("No seats given.")
    return [contestants[index % len(contestants)] for index in range(count)]


def _contestant_text(contestant: Contestant) -> str:
    """Readable ``[label=]algorithm[:key=value,...]`` for the summary/resolved bundle."""
    text = (
        contestant.algorithm
        if contestant.label == contestant.algorithm
        else f"{contestant.label}={contestant.algorithm}"
    )
    if contestant.params:
        text += ":" + ",".join(f"{key}={value}" for key, value in contestant.params.items())
    return text


def _decision_seed(game_seed: int, step: int, player_id: str) -> int:
    """Seeded from ``(game seed, per-seat decision ordinal, seat)`` like the arena recipe.

    Independent of ``PYTHONHASHSEED``; each seat owns its counter, so adding or changing
    another seat's line-up never shifts this seat's decision stream.
    """
    return zlib.crc32(f"{game_seed}:{step}:{player_id}".encode())


@dataclass
class SeatStats:
    """Fallbacks/errors of algorithm seats, keyed by contestant label (like arena stats)."""

    fallbacks: Counter[str] = field(default_factory=Counter)
    examples: list[str] = field(default_factory=list)


def seat_policies(
    lineup: list[Contestant],
    *,
    seed: int,
    iterations: int,
    table_ref: list[BotTable],
    stats: SeatStats | None = None,
    seen: set[str] | None = None,
) -> dict[str, SeatPolicy]:
    """Per-seat policies for every non-catalog seat (``p1``...); catalog seats fall back.

    Each seat builds its decision like the arena: ``observe(state, ctx, player_id)`` (strict
    projection, never the full state), ``DecisionRequest(algorithm, params, seed from
    (game seed, this seat's decision ordinal, seat), max_iterations=iterations, placements)``
    and ``compute.decide`` with ``DecisionContext(engine, Budget(max_iterations), Random(seed))``;
    an algorithm exception falls back to ``compute.default_result`` and is recorded in ``stats``.
    ``seen`` is the live prefixed seen set (T-0733): greedy seats receive its ``move:`` entries
    (prefix stripped) in ``params["seen"]``, so novelty searches the moves already reached.
    """
    stats = stats if stats is not None else SeatStats()
    policies: dict[str, SeatPolicy] = {}
    for index, contestant in enumerate(lineup):
        if contestant.algorithm == _CATALOG:
            continue
        policies[f"p{index + 1}"] = _algorithm_seat_policy(
            contestant,
            seed=seed,
            iterations=iterations,
            table_ref=table_ref,
            steps=itertools.count(),
            stats=stats,
            seen=seen,
        )
    return policies


def _first_accepted(state: GameState, ctx: Any, moves: list[Action]) -> Action | None:
    """The first move ``core`` accepts (the driver's own check; ``apply_and_settle`` is pure)."""
    for move in moves:
        try:
            apply_and_settle(state, ctx, move)
        except (ValueError, ActorError):
            continue
        return move
    return None


def _algorithm_seat_policy(
    contestant: Contestant,
    *,
    seed: int,
    iterations: int,
    table_ref: list[BotTable],
    steps: Iterator[int],
    stats: SeatStats,
    seen: set[str] | None = None,
) -> SeatPolicy:
    algorithm = contestant.algorithm
    params = dict(contestant.params)
    label = contestant.label

    def record(step: int, player_id: str, state: GameState, text: str) -> None:
        stats.fallbacks[label] += 1
        if len(stats.examples) < 10:
            stats.examples.append(
                f"step {step} {player_id} {label} (round {state.round_number}): {text}"
            )

    # One opaque memory per seat of this policy (R65 65.11), stored only when the move the
    # algorithm wanted first is the one the driver accepts (checked on a clone, like the
    # driver's own core check); another accepted move drops it. Algorithms without memory
    # (greedy) never enter the dict, so their path is unchanged.
    memories: dict[str, Any] = {}

    def policy(state: GameState, player_id: str, candidates: list[Action]) -> list[Action]:
        table = table_ref[0]
        ctx = table.ctx()
        step = next(steps)
        request_params = dict(params)
        if algorithm == "greedy" and seen is not None:
            request_params["seen"] = move_signatures(seen)
        request = compute.DecisionRequest(
            observation=observe(state, ctx, player_id),
            legal=tuple(candidates),
            algorithm=algorithm,
            params=request_params,
            seed=_decision_seed(seed, step, player_id),
            max_iterations=iterations,
            placements=tuple(ctx.grid.to_placements()),
            memory=memories.get(player_id),
        )
        try:
            decision = compute.decide(
                request,
                compute.DecisionContext(
                    engine=ctx,
                    budget=compute.Budget(max_iterations=iterations),
                    rng=random.Random(request.seed),
                ),
            )
        except Exception as exc:  # noqa: BLE001 - the arena falls back to the default move too
            error = f"{type(exc).__name__}: {exc}"
            decision = compute.default_result(request, error=error)
            record(step, player_id, state, error)
        else:
            if decision.fallback or decision.error is not None:
                record(
                    step,
                    player_id,
                    state,
                    f"fallback: {decision.error or 'no reason given'}",
                )
        moves = decision.moves(candidates)
        if decision.memory is not None or player_id in memories:
            compute.remember_memory(
                memories,
                player_id,
                decision.memory,
                _first_accepted(state, ctx, moves),
                moves[0] if moves else None,
            )
        return moves

    return policy


# --- Siege scenario / component usage counters -----------------------------------------------

_SIEGE_SPACE = {"dreadnought": 1, "carrier": 1, "fighter": 2}
_SIEGE_GROUND = {"infantry": 2, "pds": 1}


def _siege_state(state: GameState) -> GameState:
    """``--scenario siege``: every player gets a bombardment fleet and a defended home planet.

    Adds a dreadnought, a carrier and fighters to the home system plus infantry and a PDS on the
    home planet, and moves command tokens from reinforcements into the fleet pool so the home
    system stays legal. Bots then activate each other's systems and bombard/invade them.
    """
    for pid, player in state.players.items():
        home = player.home_position
        system = state.systems.get(home or "")
        if system is None:
            continue
        space = system.space_units.setdefault(pid, {})
        for base_type, count in _SIEGE_SPACE.items():
            space[base_type] = space.get(base_type, 0) + count
        planets = sorted(planet for planet, owner in system.planet_owners.items() if owner == pid)
        if planets:
            ground = system.planet_units.setdefault(planets[0], {}).setdefault(pid, {})
            for base_type, count in _SIEGE_GROUND.items():
                ground[base_type] = ground.get(base_type, 0) + count
        ships = sum(
            count
            for base_type, count in space.items()
            if base_type != "fighter" and is_space_unit(base_type)
        )
        deficit = max(0, ships - player.fleet_cc)
        if deficit:
            available = command_tokens.reinforcements(state, pid)
            if available:
                command_tokens.gain_from_reinforcements(
                    state, pid, {"fleet": min(deficit, available)}
                )
    return state


_USAGE: Counter[str] = Counter()
_USAGE_INSTALLED = False
_ORIGINAL_EFFECT_FOR: Any = None
_ORIGINAL_HOOK_FNS: list[tuple[Any, Any]] = []


def install_usage_counters() -> None:
    """``--components``: count every executed effect and every fired hook (test-only).

    ``effect_for`` returns a counting wrapper (callers that only compare with ``None`` stay
    free), and every ``Hook.fn`` is wrapped in place. The instrumentation patches MODULE state
    (``rules_hooks.effect_for``), so it must be undone with :func:`remove_usage_counters` or the
    next test in the same process (e.g. ``test_variants`` comparing the real function) sees the
    wrapper - the smoke-test modules do that in their module-scoped fixture.
    """
    global _USAGE_INSTALLED, _ORIGINAL_EFFECT_FOR
    if _USAGE_INSTALLED:
        return
    _USAGE_INSTALLED = True
    original = rules_hooks.effect_for
    _ORIGINAL_EFFECT_FOR = original

    def counted_effect(component_key: str) -> Any:
        fn = original(component_key)
        if fn is None:
            return None

        def wrapper(
            state: GameState, registry: Any, player_id: str, params: Any
        ) -> Any:
            _USAGE[f"effect:{component_key}"] += 1
            return fn(state, registry, player_id, params)

        return wrapper

    rules_hooks.effect_for = counted_effect
    for hook in rules_hooks.all_hooks():
        fn = hook.fn
        key = hook.covers or f"{hook.source.kind}:{hook.source.component_id}"

        def wrapped(state: GameState, *args: Any, _fn: Any = fn, _key: str = key) -> Any:
            _USAGE[f"hook:{_key}"] += 1
            return _fn(state, *args)

        _ORIGINAL_HOOK_FNS.append((hook, fn))
        object.__setattr__(hook, "fn", wrapped)  # frozen dataclass; test-only instrumentation


def remove_usage_counters() -> None:
    """Restores ``rules_hooks.effect_for`` and every wrapped ``Hook.fn`` (test isolation)."""
    global _USAGE_INSTALLED, _ORIGINAL_EFFECT_FOR
    if not _USAGE_INSTALLED:
        return
    if _ORIGINAL_EFFECT_FOR is not None:
        rules_hooks.effect_for = _ORIGINAL_EFFECT_FOR
    for hook, fn in _ORIGINAL_HOOK_FNS:
        object.__setattr__(hook, "fn", fn)
    _ORIGINAL_HOOK_FNS.clear()
    _ORIGINAL_EFFECT_FOR = None
    _USAGE_INSTALLED = False


def implemented_components() -> list[str]:
    """Every component with an effect or a hook (``--components`` denominator)."""
    rules_hooks.ensure_loaded()
    return sorted(set(rules_hooks.all_input_keys()) | set(rules_hooks.covered_components()))


# --- Wynik -----------------------------------------------------------------------------------


@dataclass
class GameResult:
    """Result of one fuzzer game."""

    seed: int
    factions: list[str]
    scenario: str = "mixed"
    content_set: str = variants.OFFICIAL
    map_string: str | None = None
    steps: int = 0
    rounds: int = 0
    kinds: Counter[str] = field(default_factory=Counter)
    illegal: Counter[str] = field(default_factory=Counter)
    # Kinds whose DEFAULT candidate (generator order, first = "safe move") the referee rejected:
    # the generator offered something core always refuses (generator quality, audit H9).
    first_rejected: Counter[str] = field(default_factory=Counter)
    first_rejected_examples: list[str] = field(default_factory=list)
    # Algorithm seats whose decision raised or returned the fallback move (label -> count) and
    # the first examples (like arena contestant stats); the game still plays the default move.
    algorithm_fallbacks: Counter[str] = field(default_factory=Counter)
    algorithm_fallback_examples: list[str] = field(default_factory=list)
    rejections: int = 0  # every rejected candidate (the random policy tries several per step)
    # How to replay the game: the arguments exactly as passed (``params``) and what they resolved
    # to (``resolved``: rounds, VP target, step budget, Custodians, seat control).
    params: dict[str, Any] = field(default_factory=dict)
    resolved: dict[str, Any] = field(default_factory=dict)
    usage: list[str] = field(default_factory=list)  # components used in this game (--components)
    # ``--dump-windows``: key -> the saved-game entry (see ``WindowDump``); ``--deal-rotation``:
    # what the rotation dealt, so a test (and the report) can prove the coverage.
    windows: dict[str, dict[str, Any]] = field(default_factory=dict)
    dealt_cards: dict[str, list[str]] = field(default_factory=dict)
    dealt_relics: dict[str, list[str]] = field(default_factory=dict)
    failure: str | None = None
    failure_file: str | None = None
    from_save: str | None = None  # --from-saves: the save that started the game
    from_seq: int | None = None  # the chosen snapshot seq in that save
    # T-0733 novelty feed: prefixed entries reached in this game (union with its seen input).
    seen: list[str] = field(default_factory=list)
    # Entries this game added that were not already in the run's merged set (parent sets it;
    # direct ``run_game`` calls count against their own ``seen`` input).
    new_seen: int = 0
    seconds: float = 0.0


# --- Decision windows (--dump-windows) -------------------------------------------------------

# Every web-data field that opens a decision window in the frontend. The window KEY is the primary
# surface of a state (the window the player faces first) plus the open timing ``WindowType`` and
# the kind of an active reaction pause, so two states that show the same window share a key.
# ``GameMapPage`` mounts one overlay per entry; ``DecisionCenter``/``OffersModal`` dispatch the
# offer forms on their inputs and deal.
WINDOW_SURFACES: tuple[str, ...] = (
    "setup",  # GameSetupOverlay (secret objectives, Custodians)
    "heldPlay",  # HeldPlayBanner: a played card waits for Sabotage
    "reactionPause",  # ReactionPauseBanner: fixed-length pause in a key reaction window
    "pendingWindow",  # TimingWindowPanel / SecondaryDecisionModal / battle + capacity modals
    "activeCombat",  # BattleOverlay (AFB, roll, assign, retreat, close)
    "activeInvasion",  # InvasionOverlay (bombard, commit, defense, establish)
    "activeExploration",  # ExplorationOverlay
    "productionGrant",  # ProductionOverlay, opened by a card outside the production step
    "tacticalStep",  # ProductionOverlay on the production step of a tactical action
    "pendingStrategy",  # StrategyPrimaryStepModal (multi-step primary ability)
    "pendingOffers",  # DecisionCenter offers (research overlay, deal, pools, hyperlane, form)
    "status",  # status phase steps (score objectives, redistribute)
    "agendaPhase",  # AgendaOverlay (reveal, vote, tiebreak, counted, resolved)
    "thundersEdge",  # The Fracture ingress / Thunder's Edge placement
    "transactionTables",  # TransactionOfferPrompt (a table invite)
    # Picking a strategy card: the frontend dispatches on ``gameState.phase`` ("strategy") plus
    # ``strategyPickCount`` (``frontend/src/domains/tutorial/gameNeed.ts``), not on a field of
    # its own; the key names the web-data field ``phase``.
    "phase",
)
"""Web-data decision surfaces, in the order the night report lists them (``--dump-windows``)."""

WINDOW_COPIES = 2
"""How many seeds per decision-window key the run keeps (the first two, by seed)."""

_OFFER_RESEARCH = "research"
_OFFER_DEAL = "deal"
_OFFER_POOLS = "pools"
_OFFER_HYPERLANE = "hyperlane"
_OFFER_GENERIC = "generic"
_HYPERLANE_LAW = "agendas:absol_hyperlane"  # frontend ``HyperlaneConsent.HYPERLANE_LAW``
# Predictive Intelligence: the VALUES of ``OffersModal.POOL_KEYS`` (t -> "tactical", ...); the
# offer inputs are keyed that way by ``technologies_actions.predictive_intelligence_inputs``.
_POOL_INPUT_KEYS = frozenset({"tactical", "fleet", "strategic"})


def _offer_kinds(state: GameState, registry: StaticDataRegistry) -> list[str]:
    """Decision-card kinds the frontend would show for the pending offers.

    Mirrors ``OffersModal.OfferCard``: a research input replaces the form with the full research
    overlay; otherwise the same dock renders a deal subtitle, the token-pool layout or the
    hyperlane consent hint; everything else is the plain form.
    """
    # No try/except here: ``offer_view`` is exactly what ``GET /offers`` calls, so an exception
    # is a real engine/API crash (the endpoint would 500) and MUST fail the game as a finding -
    # swallowing it would silently mis-key the window instead.
    kinds: set[str] = set()
    for offer in state.pending_offers:
        view = offer_rules.offer_view(state, registry, offer)
        inputs = [entry for entry in view.get("inputs", []) if isinstance(entry, dict)]
        if any(entry.get("kind") == "research" for entry in inputs):
            kinds.add(_OFFER_RESEARCH)
            continue
        own: set[str] = set()
        if view.get("deal"):
            own.add(_OFFER_DEAL)
        if _POOL_INPUT_KEYS <= {
            str(entry.get("key")) for entry in inputs if entry.get("kind") == "number"
        }:
            own.add(_OFFER_POOLS)
        if view.get("source") == _HYPERLANE_LAW and view.get("systems"):
            own.add(_OFFER_HYPERLANE)
        kinds.update(own or {_OFFER_GENERIC})
    return sorted(kinds)


def _primary_surface(
    state: GameState, registry: StaticDataRegistry | None
) -> str | None:
    """The window the player faces FIRST in this state (the engine's urgency order).

    Follows the ``core.actor.describe_wait_reasons`` chain: setup, the fixed-length windows
    (Sabotage, protective pause), a one-shot production grant, the timing window, the offers,
    combat, exploration, invasion, the strategy primary; then the phase/turn the actor names last
    (tactical production step, status, agenda) and the surfaces ``actor`` has no reason for
    (Thunder's Edge, transaction table, strategy pick).
    """
    if state.setup is not None:
        return f"setup={state.setup.stage.value}"
    if state.held_play is not None:
        return "heldPlay"
    if state.reaction_pause is not None:
        pause = state.reaction_pause
        return f"reactionPause={pause.event}.{pause.moment}"
    # ``core.actor.describe_wait_reasons`` asks about a one-shot production grant BEFORE the
    # window / offers / combat chain (actor.py:277-278): the grantee must produce first.
    if state.production_grant is not None:
        return "productionGrant"
    if state.pending_window is not None:
        return f"pendingWindow={state.pending_window.window_type.value}"
    if state.pending_offers:
        kinds = _offer_kinds(state, registry) if registry is not None else [_OFFER_GENERIC]
        return f"pendingOffers={'+'.join(kinds)}"
    if state.active_combat is not None:
        combat = state.active_combat
        return f"activeCombat={combat.kind}.{combat.step.value}"
    # Exploration before invasion, exactly the elif chain in actor.py:284-289.
    if state.exploration is not None:
        return "activeExploration"
    if state.invasion is not None:
        return f"activeInvasion={state.invasion.phase.value}"
    if state.pending_strategy is not None:
        return f"pendingStrategy={state.pending_strategy.step}"
    # The rest are not separate waits in ``actor``: they are the phase/turn the actor names
    # last (``_phase_waits``), so they come after every explicit blocker above.
    if state.tactical_step is TacticalStep.PRODUCTION:
        return "tacticalStep=PRODUCTION"
    if state.status is not None:
        return f"status={state.status.step.value}"
    if state.agenda is not None:
        return f"agendaPhase={state.agenda.step.value}"
    if state.fracture.pending:
        return "thundersEdge=ingress"
    if state.expeditions.pending_placement is not None:
        return "thundersEdge=placement"
    if state.transaction_tables:
        return "transactionTables"
    if state.phase is Phase.STRATEGY:
        # Picking a strategy card: web-data ``gameState.phase`` is "strategy" and
        # ``strategyPickCount`` says how many picks are owed (``gameNeed.ts``); there is no
        # dedicated field, so the key names ``phase``.
        return "phase=strategy"
    return None


def _window_segments(
    state: GameState, registry: StaticDataRegistry | None
) -> list[str]:
    """``field=value`` segments naming the decision window this state shows (sorted, stable).

    The key is the SORTED join of the PRIMARY surface (the window the player faces first) plus,
    when they are open, the timing ``WindowType`` and the kind of the protective reaction pause -
    the two extra discriminators the frontend uses on top of the surface (T-0252). Combining
    every surface of a state would make a new key out of the same window on a different
    background (e.g. an offer while production is open). A pending offer that is not the primary
    surface (a deal or the token pools behind its REACTION window) keeps the OFFER CLASS as one
    more segment, so the sweep can photograph the deal / pools card, not just the timing window;
    a plain form offer adds nothing, which keeps the old keys stable (T-0308).
    """
    primary = _primary_surface(state, registry)
    if primary is None:
        return []
    segments = {primary}
    if state.pending_window is not None:
        segments.add(f"pendingWindow={state.pending_window.window_type.value}")
    if state.reaction_pause is not None:
        pause = state.reaction_pause
        segments.add(f"reactionPause={pause.event}.{pause.moment}")
    if state.held_play is not None:
        segments.add("heldPlay")
    if state.pending_offers and not primary.startswith("pendingOffers="):
        kinds = _offer_kinds(state, registry) if registry is not None else [_OFFER_GENERIC]
        if any(kind != _OFFER_GENERIC for kind in kinds):
            segments.add(f"pendingOffers={'+'.join(kinds)}")
    return sorted(segments)


@dataclass(frozen=True)
class DecisionWindow:
    """One decision a player faces now: the window key and who the game waits on."""

    key: str
    seats: tuple[str, ...]
    segment: dict[str, str] = field(default_factory=dict)


def decision_window(
    state: GameState, registry: StaticDataRegistry | None = None
) -> DecisionWindow | None:
    """The open decision window of ``state`` (``None`` = nothing to decide, or game over).

    The key is the SORTED, ``|``-joined list of ``_window_segments``: the primary
    ``WINDOW_SURFACES`` discriminator of the state - the same one the frontend dispatches on -
    plus, when open, the ``WindowType``, the kind of the reaction pause and the class of a
    pending offer that is not the primary surface (deal / pools; plain form offers add nothing).
    ``seats`` = the players the game is blocked on (``core.actor``); the first one is the seat
    T-0256 should open the table as.
    """
    if state.winner_id is not None:
        return None
    segments = _window_segments(state, registry)
    if not segments:
        return None
    reasons = actor.describe_wait_reasons(state, registry)
    seats = [r.player_id for r in reasons if r.blocking] or [r.player_id for r in reasons]
    if not seats:
        fallback = state.active_player_id or state.speaker_id
        seats = [fallback] if fallback else []
    return DecisionWindow(
        key="|".join(segments),
        seats=tuple(seats),
        segment={
            entry.partition("=")[0]: entry.partition("=")[2] for entry in segments
        },
    )


def window_stem(key: str) -> str:
    """Filename stem for a window key: readable slug + short digest (keys are not file names).

    The digest keeps two keys that differ only in characters a filesystem rejects apart.
    """
    slug = re.sub(r"[^A-Za-z0-9._-]+", "-", key).strip("-")[:80] or "window"
    digest = hashlib.sha1(key.encode("utf-8")).hexdigest()[:8]
    return f"{slug}-{digest}"


def write_window_save(
    path: Path,
    state: GameState,
    table: BotTable,
    *,
    label: str,
    meta: dict[str, str] | None = None,
) -> Path:
    """Writes ``state`` as a normal save (``EventStore``) that ``POST /saves/load`` reads.

    One snapshot + the game's map and seat meta (``AppContext.map_meta``) is enough to open the
    table in the UI; the Undo history of the fuzz game is not needed for a screenshot. ``meta``
    lets the caller reuse an already computed ``map_meta`` chunk.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    store = EventStore(path)
    try:
        store.commit_many(
            [SnapshotDraft(state, label)],
            meta=meta if meta is not None else dict(table.app.state.ctx.map_meta()),
        )
    finally:
        store.close()
    return path


def _claim_slot(folder: Path, stem: str) -> Path | None:
    """Claims one of the :data:`WINDOW_COPIES` slots of a key atomically (``O_EXCL``).

    ``os.open`` with ``O_CREAT|O_EXCL`` is atomic on every supported filesystem, so two workers
    can never both take the same slot and a key never grows past two files. The claim file is
    removed after the save is renamed into place (or by the merge).
    """
    for slot in range(1, WINDOW_COPIES + 1):
        claim = folder / f"{stem}.slot{slot}.claim"
        try:
            handle = os.open(claim, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            continue
        os.close(handle)
        return claim
    return None


@dataclass
class WindowDump:
    """``--dump-windows``: one loadable save per decision-window key (at most two seeds).

    A worker writes its own files (``<dir>/<content>/<stem>__seed<N>.db``) and keeps the index
    entries in the ``GameResult``; :func:`write_window_index` (the parent process) merges them,
    keeps the first :data:`WINDOW_COPIES` verified saves per key and deletes the rest.
    """

    directory: Path
    content: str
    seed: int
    scenario: str
    factions: list[str]
    entries: dict[str, dict[str, Any]] = field(default_factory=dict)

    def maybe(self, state: GameState, table: BotTable, step: int) -> None:
        """Saves the game the first time ``state`` shows a new decision-window key."""
        window = decision_window(state, table.registry)
        if window is None or window.key in self.entries:
            return
        folder = self.directory / self.content
        folder.mkdir(parents=True, exist_ok=True)
        stem = window_stem(window.key)
        claim = _claim_slot(folder, stem)
        if claim is None:
            return  # two seeds already own this key (another worker, or an earlier game)
        # Content and scenario are part of the name: the corpus holds the same seed number in
        # several scenarios and content sets (11 mixed + 11 agenda, a PAX seed 11), so
        # ``<stem>__seed<N>`` alone would collide.
        name = f"{stem}__{self.content}-{self.scenario}-seed{self.seed}.db"
        staged = folder / f".{name}.{os.getpid()}.tmp"
        try:
            meta = dict(table.app.state.ctx.map_meta())
            write_window_save(
                staged, state, table, label=f"fuzz:window:{window.key}", meta=meta
            )
            os.replace(staged, folder / name)  # atomic: a reader never sees a partial save
        finally:
            staged.unlink(missing_ok=True)
            claim.unlink(missing_ok=True)
        self.entries[window.key] = {
            "file": name,
            "content": self.content,
            "seed": self.seed,
            "scenario": self.scenario,
            "factions": list(self.factions),
            "seat": window.seats[0] if window.seats else None,
            "seats": list(window.seats),
            "step": step,
            "round": state.round_number,
            "phase": state.phase.value,
            "segments": window.segment,
        }


def save_opens(path: Path) -> bool:
    """Whether ``path`` is a save ``POST /saves/load`` can read (``EventStore.current()``)."""
    try:
        store = EventStore(path)
        try:
            return store.current() is not None
        finally:
            store.close()
    except Exception:  # noqa: BLE001 - a broken file is a missing snapshot, never a crash
        return False


def _write_one_index(folder: Path, content: str, found: dict[str, list[dict[str, Any]]]) -> Path:
    """Writes one content folder's ``index.json`` from its entries (keeps 2 verified saves)."""
    keys: dict[str, Any] = {}
    for key in sorted(found):
        unique: dict[str, dict[str, Any]] = {}
        for entry in found[key]:
            unique.setdefault(str(entry["file"]), entry)
        ordered = sorted(unique.values(), key=lambda e: (int(e["seed"]), str(e["file"])))
        verified = [
            entry for entry in ordered
            if (folder / str(entry["file"])).is_file()
            and save_opens(folder / str(entry["file"]))
        ]
        kept = verified[:WINDOW_COPIES]
        for entry in ordered:
            if entry not in kept:
                (folder / str(entry["file"])).unlink(missing_ok=True)
        if not kept:
            continue
        first = kept[0]
        keys[key] = {
            "files": [entry["file"] for entry in kept],
            "seat": first.get("seat"),
            "seats": first.get("seats", []),
            "step": first.get("step"),
            "round": first.get("round"),
            "phase": first.get("phase"),
            "segments": first.get("segments", {}),
            "variants": kept,
        }
    for claim in folder.glob("*.claim"):
        claim.unlink(missing_ok=True)
    path = folder / "index.json"
    path.write_text(
        json.dumps(
            {
                "_comment": "One saved game per decision-window key (tests/engine/fuzz.py "
                            "--dump-windows); load with POST /saves/load.",
                "content": content,
                "keys": keys,
            },
            ensure_ascii=False,
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )
    return path


def write_window_index(
    directory: Path, content: str, results: Iterable[GameResult]
) -> Path:
    """Merges the workers' window entries into one ``index.json`` per content folder written.

    A ``--replay-file`` game can belong to a different content set than the command line, so the
    entries (each carrying its own ``content``) are grouped by the folder they were actually
    written to; ``content`` is only the default and the index the caller always gets back (even
    when it stayed empty). For every key the first :data:`WINDOW_COPIES` seeds whose file is a
    readable save are kept; every other file and every ``*.claim`` is removed.
    """
    folder = directory / content
    folder.mkdir(parents=True, exist_ok=True)
    grouped: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for result in results:
        for key, entry in result.windows.items():
            entry_content = str(entry.get("content") or content)
            grouped.setdefault(entry_content, {}).setdefault(key, []).append(entry)
    grouped.setdefault(content, {})
    written: dict[str, Path] = {}
    for entry_content, found in grouped.items():
        entry_folder = directory / entry_content
        entry_folder.mkdir(parents=True, exist_ok=True)
        written[entry_content] = _write_one_index(entry_folder, entry_content, found)
    return written[content]


# --- Deal rotation (--deal-rotation) ---------------------------------------------------------

DEAL_SLICE = 3
"""Action cards dealt to every seat per game with ``--deal-rotation`` (rotated with the seed).

Three keeps a starting hand under the hand limit (7) and covers the ~80-card deck in
``ceil(deck / 3)`` consecutive seeds: seed ``N`` starts its deal at card ``(N - 1) * 3``.
"""


_RELIC_SOURCE = "fuzz:deal-rotation"
_ROTATION_WAIT_SECONDS = 10.0  # the same clock jump as ``tests/engine/driver.py`` waits for
_ROTATION_MAX_STEPS = 400


def _pending_decision(state: GameState) -> bool:
    """Whether some player is still expected to answer (offer, timing window, fixed window)."""
    return bool(
        state.pending_offers
        or state.pending_window is not None
        or state.reaction_pause is not None
        or state.held_play is not None
    )


def _resolve_dealt_windows(table: BotTable, report: Report) -> None:
    """Lets the bots answer the offers/windows a dealt relic opened, through the normal API.

    A relic gain fires ``COMPONENT_GAINED`` and can open an offer (Naalu's Iconoclast: DEPLOY)
    or a reaction window. A real game resolves that before the next gain; batching the gains
    used to open five offers while the mech supply was still full - a state no real game can
    reach. ``BotTable.step`` is the normal path (catalog, HTTP, after-step probe).
    """
    for _ in range(_ROTATION_MAX_STEPS):
        state = table.state
        if not _pending_decision(state):
            return
        if table.step(report):
            continue
        if state.reaction_pause is not None or state.held_play is not None:
            table.clock[0] += _ROTATION_WAIT_SECONDS
            continue
        raise RuntimeError(
            "deal rotation: the window opened by a dealt relic cannot be resolved: "
            + actor.format_wait_reasons(state, table.registry)
        )
    raise RuntimeError("deal rotation: the window opened by a dealt relic did not close")


def _rotate_relic_deck(state: GameState, offset: int) -> None:
    """Rotates the relic deck, keeping ``decks.relic_copy_queue`` aligned with the slots.

    ``core.relics.ensure_relic_deck`` numbers the copies of a repeated relic in DECK order and
    ``_take_copy_number`` pops them in draw order, so reordering the list alone would give a
    deck slot the wrong physical copy number (PAX Shard of the Throne, T-0245). No core function
    exposes a rotation, so the queue is rotated with the deck here.
    """
    decks = state.decks
    deck = list(decks.relic_deck)
    if not deck:
        return
    offset %= len(deck)
    if offset == 0:
        return
    cursors: dict[str, int] = {}
    numbers: list[int | None] = []
    for card in deck:
        queue = decks.relic_copy_queue.get(card)
        index = cursors.get(card, 0)
        if queue is not None and index < len(queue):
            numbers.append(queue[index])
            cursors[card] = index + 1
        else:
            numbers.append(None)
    order = list(range(offset, len(deck))) + list(range(offset))
    rotated: list[str] = []
    queues: dict[str, list[int]] = {}
    for index in order:
        card = deck[index]
        rotated.append(card)
        number = numbers[index]
        if number is not None:
            queues.setdefault(card, []).append(number)
    decks.relic_deck = rotated
    decks.relic_copy_queue = queues


def rotate_deals(
    table: BotTable, registry: StaticDataRegistry, seed: int, report: Report
) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    """Deals every seat a slice of the action-card deck and one relic, rotated by ``seed``.

    A random game uses only a few cards, so most components never sit in a hand. Cards: the
    deck is re-ordered through ``core.card_draw.seed_action_deck`` (the setup writer) and drawn
    with ``core.card_draw.draw_action_cards``. Relics: the deck is rotated with
    :func:`_rotate_relic_deck`, then ONE relic per seat is gained with ``core.relics.draw_relic``
    and its offers/windows are resolved through the driver (:func:`_resolve_dealt_windows`)
    before the next gain, so the game never sees two batched gains. Nothing is written to a
    hand directly, so card conservation keeps holding. Mutates the server state via ``table``;
    returns what was dealt ``(cards, relics)`` per player.
    """
    players = [pid for pid in table.state.seating_order if pid in table.state.players]
    players = players or list(table.state.players)
    dealt_cards: dict[str, list[str]] = {}
    state = table.state.clone()
    if players and state.decks.action_card_deck:
        deck = sorted(state.decks.action_card_deck)
        offset = ((seed - 1) * DEAL_SLICE) % len(deck)
        card_draw.seed_action_deck(state, deck[offset:] + deck[:offset])
        for pid in players:
            before = len(state.players[pid].private.action_cards)
            card_draw.draw_action_cards(state, pid, DEAL_SLICE)
            dealt_cards[pid] = list(state.players[pid].private.action_cards[before:])
        table.inject(state)
    dealt_relics: dict[str, list[str]] = {}
    state = table.state.clone()
    if players and state.decks.relic_deck:
        # Slide by one relic per seed (each seat draws the next top card): after ``len(deck)``
        # games every relic sat in some hand, even when the seat count changes per game.
        _rotate_relic_deck(state, (seed - 1) % len(state.decks.relic_deck))
        table.inject(state)
    for pid in players:
        state = table.state.clone()
        if not state.decks.relic_deck:
            break
        relic = relics.draw_relic(state, registry, pid, source=_RELIC_SOURCE)
        table.inject(state)
        _resolve_dealt_windows(table, report)
        dealt_relics[pid] = [relic] if relic else []
    return dealt_cards, dealt_relics


def playable_factions(registry: StaticDataRegistry) -> list[str]:
    """Frakcje z puli wyboru setupu (te same, co w kreatorze)."""
    return sorted(fid for fid, f in registry.factions.items() if f.is_playable)


def _mentor_safe(
    registry: StaticDataRegistry, factions: list[str], pool: list[str]
) -> list[str]:
    """Swap Keleres variants whose mentor (Mentak/Xxcha/Argent) is also seated.

    The setup rejects such a lineup (The Tribunii, RULES.md 62.25); the fuzzer builds its own
    faction list, so it has to apply the same rule. A sibling Keleres variant with an unused
    mentor is preferred; otherwise the seat gets a faction from a new family.
    """
    result = list(factions)
    for _ in range(len(result) * 2 + 1):
        used = set(result)
        conflict = next(
            (
                (index, fid)
                for index, fid in enumerate(result)
                if (variant_mentor(registry, fid) or "") in used
            ),
            None,
        )
        if conflict is None:
            return result
        index, fid = conflict
        family = registry.faction_family(registry.factions[fid])
        others = used - {fid}
        sibling = next(
            (
                candidate
                for candidate in sorted(pool)
                if candidate not in used
                and registry.faction_family(registry.factions[candidate]) == family
                and (variant_mentor(registry, candidate) or "") not in others
            ),
            None,
        )
        if sibling is not None:
            result[index] = sibling
            continue
        used_families = {
            registry.faction_family(registry.factions[member])
            for member in used
            if member != fid
        }
        replacement = next(
            (
                candidate
                for candidate in sorted(pool)
                if candidate not in used
                and registry.faction_family(registry.factions[candidate]) not in used_families
                and (variant_mentor(registry, candidate) or "") not in others
            ),
            None,
        )
        if replacement is None:
            raise ValueError("No mentor-safe faction left for the fuzzer lineup.")
        result[index] = replacement
    raise ValueError("Could not build a mentor-safe faction lineup.")


def sample_factions(
    registry: StaticDataRegistry, rng: random.Random, count: int, *, implemented: bool = True
) -> list[str]:
    """``count`` frakcji, najwyżej jeden wariant z rodziny (Keleres) - jak wymaga setup.

    ``implemented=True`` = tylko frakcje zrobione (``core/faction_support``) - te testujemy.
    """
    families: dict[str, list[str]] = {}
    pool: list[str] = []
    for fid in playable_factions(registry):
        if implemented and not faction_support.is_implemented(fid):
            continue
        pool.append(fid)
        family = registry.faction_family(registry.factions[fid])
        families.setdefault(family, []).append(fid)
    chosen = rng.sample(sorted(families), count)
    picked = [rng.choice(families[family]) for family in chosen]
    return _mentor_safe(registry, picked, pool)


# --- Niezmienniki ----------------------------------------------------------------------------


def check_invariants(state: GameState, *, round_trip: bool = True) -> list[str]:
    """Properties that must hold in EVERY game state (a violation = an engine bug).

    Stateless: non-negative numbers, units, the active player, a fleet pool excess without a
    window, the JSON round-trip (``round_trip``). Token and card conservation need the starting
    state: ``Invariants``.
    """
    problems: list[str] = []
    for pid, p in state.players.items():
        for name in (
            "trade_goods",
            "commodities",
            "victory_points",
            "tactical_cc",
            "fleet_cc",
            "strategic_cc",
            "cc_reinf",
        ):
            value = getattr(p, name)
            if value < 0:
                problems.append(f"{pid}.{name} = {value} < 0")
        # The effective value, not the raw sheet field: space stations (and Dynamis Core) are
        # MODIFY hooks on ``economy.commodity_value`` - the field alone is the base value.
        value = economy.commodity_value(state, pid)
        if p.commodities > value:
            problems.append(f"{pid}.commodities {p.commodities} > value {value}")
    if state.setup is None and state.phase == Phase.ACTION and state.active_player_id is None:
        problems.append("action phase without active player")
    if state.active_player_id is not None and state.active_player_id not in state.players:
        problems.append(f"active player {state.active_player_id!r} is not a player")
    problems.extend(_unit_problems(state))
    problems.extend(_fleet_pool_problems(state))
    if round_trip:
        dumped = state.model_dump(mode="json")
        again = GameState.model_validate(dumped).model_dump(mode="json")
        if again != dumped:
            diff = sorted(k for k in set(dumped) | set(again) if dumped.get(k) != again.get(k))
            problems.append(f"JSON round-trip changes fields {diff}")
    return problems


def _unit_problems(state: GameState) -> list[str]:
    problems: list[str] = []
    for position, system in state.systems.items():
        zones = [("space", system.space_units)]
        zones += [(planet, units) for planet, units in system.planet_units.items()]
        for zone, by_player in zones:
            for pid, units in by_player.items():
                for bt, n in units.items():
                    if not isinstance(n, int) or n < 0:
                        problems.append(f"{position}/{zone}: {pid}.{bt} = {n!r}")
        tokens = Counter(system.command_tokens)
        doubled = sorted(pid for pid, n in tokens.items() if n > 1)
        if doubled:
            problems.append(f"{position}: more than one command token of {doubled}")
    return problems


def _fleet_pool_problems(state: GameState) -> list[str]:
    """A fleet pool excess must have an open window (``core/limits.enforce_limits`` after commit).

    The same conditions as ``enforce_limits``: phases with limits, no status phase, no deferring
    offers (we only check states without pending offers), the limit window is not open.
    """
    if state.setup is not None or state.status is not None or state.pending_offers:
        return []
    enforced = state.phase in (Phase.ACTION, Phase.AGENDA) or (
        state.phase is Phase.STRATEGY and state.round_number > 1
    )
    if not enforced:
        return []
    window = state.pending_window
    if window is not None and window.window_type in timing.LIMIT_WINDOWS:
        return []
    excess = limits.fleet_pool_excess(state)
    if excess is None:
        return []
    position, players = excess
    return [f"fleet pool excess in {position} for {players} without a FLEET_POOL window"]


def command_token_totals(state: GameState) -> dict[str, int]:
    """A player's command tokens everywhere: sheet + reinforcements + board + foreign fleet pool
    (Edict)."""
    totals: dict[str, int] = {}
    # Status phase: tokens gained in "gain and redistribute" wait here until placed.
    unassigned = state.status.unassigned_cc if state.status is not None else {}
    for pid, p in state.players.items():
        on_board = sum(1 for s in state.systems.values() if pid in s.command_tokens)
        foreign = sum(o.foreign_fleet_tokens.count(pid) for o in state.players.values())
        sheet = p.tactical_cc + p.fleet_cc + p.strategic_cc
        totals[pid] = sheet + p.cc_reinf + on_board + foreign + unassigned.get(pid, 0)
    return totals


def action_card_counts(state: GameState) -> Counter[str]:
    """Copies of every card id in the action card piles: deck, discard, hands, Data Skimmer and
    the cards lying on legendary planet cards (Salvage Yard; other ids there are ignored by
    ``Invariants``, which only compares ids present in the starting deck)."""
    counts: Counter[str] = Counter(state.decks.action_card_deck)
    counts.update(state.decks.action_card_discard)
    for p in state.players.values():
        counts.update(p.private.action_cards)
        counts.update(p.skimmed_action_cards)
    for cards in state.legendary_cards.values():
        counts.update(cards)
    held = state.held_play
    if held is not None:  # a played card waiting for a possible Sabotage is on the table
        counts[held.card_id] += 1
        if held.counter is not None:
            counts[held.counter.card_id] += 1
    return counts


def supply_problems(state: GameState) -> list[str]:
    """Plastic unit supply: units on the board + captured + on a hero card never exceed the
    component limit (``production.reinforcements_left`` clamps at 0, so it cannot show this)."""
    problems: list[str] = []
    for pid, player in state.players.items():
        for base_type, async_id in ASYNC_ID_BY_BASE_TYPE.items():
            cap = UNIT_CAP_BY_ASYNC_ID.get(async_id)
            if cap is None or base_type in _TOKEN_UNITS:
                continue
            used = (
                production.deployed_count(state, pid, base_type)
                + capture.captured_from(state, pid, base_type)
                + player.hero_ships.get(base_type, 0)
            )
            if used > cap:
                problems.append(f"{pid} has {used} {base_type} in play, limit {cap}")
    return problems


def recomputed_vp(state: GameState, registry: StaticDataRegistry) -> dict[str, int]:
    """Victory points rebuilt from the recorded sources only: public objectives (``scored``),
    secrets (``scored_secrets``), the Custodians token and the non-card ledger
    (``point_sources``). ``award_points`` is the single writer of ``victory_points``."""
    totals = dict.fromkeys(state.players, 0)
    objs = state.objectives
    plot_scored = objs.plot_scored
    for objective_id, scorers in objs.scored.items():
        if objective_id == CUSTODIANS_KEY:
            worth = objs.custom_points.get(CUSTODIANS_KEY, 1)
        else:
            definition = objectives.objective_def(registry, objective_id)
            worth = (definition.points if definition is not None else 0) or 1
        # A Firmament control token on another player's scored secret records a scorer WITHOUT a
        # point (RULES.md 62.30, C_agendas classified-document-leaks 8): the same entry is also
        # in ``plot_scored``. Counting it reported a phantom VP (fuzz cards seed 1819).
        plotted = set(plot_scored.get(objective_id, ()))
        for pid in scorers:
            if pid in totals and pid not in plotted:
                totals[pid] += worth
    for pid, player in state.players.items():
        for objective_id in player.scored_secrets:
            definition = objectives.objective_def(registry, objective_id)
            totals[pid] += (definition.points if definition is not None else 0) or 1
    for source, ledger in objs.point_sources.items():
        if source == objectives.SOURCE_CUSTODIANS:
            # The Custodians token scores through ``scored`` AND is mirrored into the points
            # ledger for the panel (core/custodians.py); count it once, exactly like
            # ``src/api/web_points.py::_ledger``.
            continue
        for pid, net in ledger.items():
            if pid in totals:
                totals[pid] += net
    return totals


def vp_problems(state: GameState, registry: StaticDataRegistry) -> list[str]:
    totals = recomputed_vp(state, registry)
    return [
        f"{pid}.victory_points {player.victory_points} != recomputed {totals[pid]}"
        for pid, player in state.players.items()
        if player.victory_points != totals[pid]
    ]


def _leaves(node: Any, found: set[str]) -> None:
    """Every string in a JSON document, dict keys included."""
    if isinstance(node, str):
        found.add(node)
    elif isinstance(node, dict):
        for key, value in node.items():
            found.add(str(key))
            _leaves(value, found)
    elif isinstance(node, list):
        for item in node:
            _leaves(item, found)


def projection_problems(state: GameState) -> list[str]:
    """What ``visibility.project_strict`` shows each seat (the only view a bot decides on):
    no foreign private data, hidden decks, no RNG seed. A leak here is a fairness bug."""
    problems: list[str] = []
    empty_private = PlayerPrivateState().model_dump(mode="json")
    for viewer in state.players:
        try:
            view = visibility.project_strict(state, viewer)
            # Baseline: the same state with every foreign secret removed. A secret id that shows
            # up in the real view but not in the baseline was leaked (ids shared with other
            # namespaces - a technology "sar" - are in both and do not count).
            stripped = state.clone()
            for other, player in stripped.players.items():
                if other != viewer:
                    player.private.secret_objectives = []
            baseline = visibility.project_strict(stripped, viewer)
        except Exception as exc:  # noqa: BLE001
            problems.append(f"project_strict({viewer}) raised {type(exc).__name__}: {exc}")
            continue
        base_seen: set[str] = set()
        _leaves(baseline.model_dump(mode="json"), base_seen)
        if view.rng_seed != 0:
            problems.append(f"projection for {viewer} exposes rng_seed")
        for name in ("action_card_deck", "secret_objective_deck", "agenda_deck", "relic_deck"):
            if any(card != visibility.HIDDEN_CARD for card in getattr(view.decks, name)):
                problems.append(f"projection for {viewer} shows cards of decks.{name}")
        seen: set[str] = set()
        _leaves(view.model_dump(mode="json"), seen)
        for other, player in state.players.items():
            if other == viewer:
                continue
            if view.players[other].private.model_dump(mode="json") != empty_private:
                problems.append(f"projection for {viewer} shows private data of {other}")
            leaked = sorted(set(player.private.secret_objectives) & (seen - base_seen))
            if leaked:
                problems.append(f"projection for {viewer} leaks {other}'s secrets {leaked}")
    return problems


class Invariants:
    """Invariants relative to the starting state: each player's command tokens are conserved
    (counted from the start, not a hard-coded 16), no action card exists in more copies than at
    the start and none disappears (nothing purges action cards), the plastic supply limits hold,
    ``victory_points`` equals its recorded sources and the strict projection leaks nothing."""

    def __init__(self, start: GameState, registry: StaticDataRegistry | None = None) -> None:
        self.registry = registry
        self.tokens = command_token_totals(start)
        self.cards = action_card_counts(start)
        # Cards that sat on Dok 'N Pic's Salvage Yard: playing one PURGES it by rule
        # (``card_draw.discard_specific_action_cards``), so it may leave the piles for good.
        self.purgeable: set[str] = set()

    def check(self, state: GameState, *, heavy: bool = True) -> list[str]:
        problems: list[str] = []
        for pid, total in command_token_totals(state).items():
            if pid in self.tokens and total != self.tokens[pid]:
                problems.append(f"{pid} command tokens {total} != {self.tokens[pid]} at start")
        for cards in state.legendary_cards.values():
            self.purgeable.update(cards)
        for cards in state.salvage_yard_borrowed.values():
            self.purgeable.update(cards)
        now = action_card_counts(state)
        for card, start in self.cards.items():
            n = now.get(card, 0)
            if n > start:
                problems.append(f"action card {card} x{n} (start x{start})")
            elif n < start and card not in self.purgeable:
                problems.append(f"action card {card} lost (x{n}, start x{start})")
        problems.extend(supply_problems(state))
        if self.registry is not None:
            problems.extend(vp_problems(state, self.registry))
        if heavy:
            problems.extend(projection_problems(state))
        return problems


# --- Nielegalne akcje ------------------------------------------------------------------------

_BOGUS = "__fuzz_bogus__"
_TARGET_FIELDS = (
    "position", "from_position", "destination", "planet", "card_id", "offer_id",
    "objective_id", "outcome", "target", "card", "option",
)
_REJECTED = frozenset({403, 422})


def _mutants(action: Action, players: list[str]) -> list[tuple[str, Action]]:
    """Mutations that are USUALLY illegal (the referee still decides: legal = skipped)."""
    result: list[tuple[str, Action]] = []
    others = [p for p in players if p != action.player_id]
    if others:
        result.append(("wrong_actor", action.model_copy(update={"player_id": others[0]})))
    for name in _TARGET_FIELDS:
        if isinstance(getattr(action, name, None), str):
            result.append((f"bad_{name}", action.model_copy(update={name: _BOGUS})))
    if isinstance(action, act.AgendaVote):
        result.append(("bad_vote_planet", action.model_copy(update={"planets": [_BOGUS]})))
    payload = getattr(action, "payload", None)
    if isinstance(payload, dict) and ("trade_goods" in payload or "planets" in payload):
        cheap = {**payload, "trade_goods": 0, "planets": []}
        result.append(("underpay", action.model_copy(update={"payload": cheap})))
    if isinstance(action, act.StatusRedistribute):
        result.append(("negative_tokens", action.model_copy(update={"tactical": -1})))
    for name in ("ships", "destroy", "sustain", "remove"):
        units = getattr(action, name, None)
        if isinstance(units, dict) and units:
            bt = sorted(units)[0]
            result.append((f"overcount_{name}", action.model_copy(update={name: {bt: 99}})))
            result.append((f"negative_{name}", action.model_copy(update={name: {bt: -1}})))
    if isinstance(action, tac.TacticalProduce) and action.orders:
        big = tuple(o.model_copy(update={"count": 99}) for o in action.orders)
        result.append(("overproduce", action.model_copy(update={"orders": big})))
    return result


def _paths(before: Any, after: Any, prefix: str = "", depth: int = 3) -> list[str]:
    """Dotted paths where two JSON documents differ (at most ``depth`` levels, 8 paths)."""
    if before == after:
        return []
    if depth == 0 or not isinstance(before, dict) or not isinstance(after, dict):
        return [prefix or "<root>"]
    result: list[str] = []
    for key in sorted(set(before) | set(after), key=str):
        result.extend(_paths(before.get(key), after.get(key), f"{prefix}{key}.", depth - 1))
    return [p.rstrip(".") for p in result][:8]


def probe_illegal(table: BotTable, rng: random.Random, stats: Counter[str]) -> list[str]:
    """One illegal action attempt on the current state; returns violations (empty = OK)."""
    state = table.state
    ctx = table.ctx()
    players = list(state.seating_order)
    rng.shuffle(players)
    # Only the player who has a move has candidates (active player, offer owner, window), so try
    # the shuffled players instead of wasting the probe on a random one with nothing to do.
    candidates: list[Action] = []
    for pid in players:
        candidates = legal_actions(observe(state, ctx, pid), ctx, reactions=table.reactions)
        if candidates:
            break
    if not candidates:
        stats["no_candidate"] += 1
        return []
    mutants = _mutants(rng.choice(candidates), players)
    if not mutants:
        stats["no_mutation"] += 1
        return []
    name, mutant = rng.choice(mutants)
    before = state.model_dump(mode="json")
    try:
        apply_and_settle(state, ctx, mutant)
    except (ValueError, ActorError):
        pass
    except Exception as exc:  # noqa: BLE001 - an illegal move must raise ValueError, not crash
        return [f"illegal {name} ({mutant.kind}): core raised {type(exc).__name__}: {exc}"]
    else:
        stats["mutant_legal"] += 1
        return []
    if state.model_dump(mode="json") != before:
        return [f"illegal {name} ({mutant.kind}): core mutated its input state"]
    # A rejected request commits nothing at all (H10): no presence snapshot, no state change.
    expected = before
    seq = table.app.state.ctx.service.current_seq()
    resp = table._post(mutant)
    problems: list[str] = []
    if resp.status_code not in _REJECTED:
        problems.append(
            f"illegal {name} ({mutant.kind}): core rejected, HTTP {resp.status_code} "
            f"{resp.text[:200]}"
        )
    after = table.state.model_dump(mode="json")
    seq_moved = table.app.state.ctx.service.current_seq() != seq
    if after != expected or seq_moved:
        problems.append(
            f"illegal {name} ({mutant.kind}): rejected request changed {_paths(expected, after)}"
        )
    stats[f"rejected_{resp.status_code}"] += 1
    stats[f"mutation_{name.split('_')[0]}"] += 1
    return problems


# --- Sonda po kroku --------------------------------------------------------------------------


WEB_DATA_VOLATILE_PATHS: tuple[str, ...] = (
    # The chess clock is rendered from the injected server clock at fetch time, so its remaining
    # milliseconds can differ between two fetches of the SAME state (timestamps from ``now``).
    "chessClock",
    # Wall-clock turn start (None until a clock feature sets it) - a timestamp, never game state.
    "gameState.turnStartedAt",
)
"""Web-data paths allowed to differ across a reload, with the reason above each one.

The document has no connection/presence fields today; if one is added, list it here with a
comment rather than ignoring it silently. Everything else must be byte-identical.
"""


def _strip_volatile_web_data(document: dict[str, Any]) -> dict[str, Any]:
    """Copy of a web-data document without :data:`WEB_DATA_VOLATILE_PATHS` (never mutates input)."""
    result: dict[str, Any] = deepcopy(document)
    for path in WEB_DATA_VOLATILE_PATHS:
        node: Any = result
        parts = path.split(".")
        for part in parts[:-1]:
            if not isinstance(node, dict):
                node = None
                break
            node = node.get(part)
        if isinstance(node, dict):
            node.pop(parts[-1], None)
    return result


def json_diff_paths(before: Any, after: Any, *, limit: int = 8) -> list[str]:
    """First differing JSON paths between two documents (dicts and lists), at most ``limit``."""
    found: list[str] = []

    def walk(left: Any, right: Any, path: str) -> None:
        if len(found) >= limit or left == right:
            return
        if isinstance(left, dict) and isinstance(right, dict):
            for key in sorted(set(left) | set(right), key=str):
                child = f"{path}.{key}" if path else str(key)
                if key not in left or key not in right:
                    found.append(child)
                else:
                    walk(left[key], right[key], child)
                if len(found) >= limit:
                    return
            return
        if isinstance(left, list) and isinstance(right, list):
            if len(left) != len(right):
                found.append(f"{path}.length" if path else "length")
            for index, (one, other) in enumerate(zip(left, right, strict=False)):
                walk(one, other, f"{path}[{index}]")
                if len(found) >= limit:
                    return
            return
        found.append(path or "<root>")

    walk(before, after, "")
    return found[:limit]


def fetch_web_data(
    table: BotTable, viewer: str
) -> tuple[dict[str, Any] | None, str | None]:
    """GET web-data for one viewer: ``(document, None)`` or ``(None, problem)`` (valid JSON)."""
    resp = table.client.get(
        "/api/public/game/fuzz/web-data", params={"viewing_player": viewer}
    )
    if resp.status_code != 200:
        return None, f"web-data[{viewer}] HTTP {resp.status_code}: {resp.text[:300]}"
    try:
        document = resp.json()
    except ValueError as exc:
        return None, f"web-data[{viewer}] body is not valid JSON: {exc}"
    if not isinstance(document, dict):
        return None, f"web-data[{viewer}] JSON body is {type(document).__name__}, not an object"
    return document, None


def fetch_all_web_data(
    table: BotTable, viewers: Iterable[str], problems: list[str]
) -> dict[str, dict[str, Any]]:
    """Fetches web-data for every viewer; HTTP/JSON problems are appended to ``problems``."""
    documents: dict[str, dict[str, Any]] = {}
    for viewer in viewers:
        document, error = fetch_web_data(table, viewer)
        if error is not None:
            problems.append(error)
        elif document is not None:
            documents[viewer] = document
    return documents


def web_data_differences(
    label: str,
    before: dict[str, dict[str, Any]],
    after: dict[str, dict[str, Any]],
) -> list[str]:
    """Problems for each viewer whose web-data changed across ``label`` (volatile excluded)."""
    problems: list[str] = []
    for viewer in sorted(set(before) | set(after)):
        if viewer not in before:
            problems.append(f"web-data[{viewer}] missing before {label}")
            continue
        if viewer not in after:
            problems.append(f"web-data[{viewer}] missing after {label}")
            continue
        clean_before = _strip_volatile_web_data(before[viewer])
        clean_after = _strip_volatile_web_data(after[viewer])
        if clean_before != clean_after:
            paths = json_diff_paths(clean_before, clean_after)
            problems.append(
                f"web-data[{viewer}] differs after {label}: {', '.join(paths)}"
            )
    return problems


def roundtrip_state(state: GameState) -> GameState:
    """The GameState JSON round-trip (JSON-mode dump validated back into a fresh state)."""
    return GameState.model_validate(state.model_dump(mode="json"))


def inject_state(table: BotTable, state: GameState, *, grid: HexGrid | None = None) -> None:
    """Replaces the server state like a loaded save: raw (no post-step settle), optional grid.

    ``StateService.replace_state(..., settle=False)`` commits the state exactly as given; the
    full ``settle=True`` path would run step rules (e.g. pruning cooperative boosts) on a state
    that already passed them, which is not what ``AppContext.load_state_file`` does on load.
    """
    ctx = table.app.state.ctx
    if grid is not None:
        ctx.current_grid = grid
    ctx.service.replace_state(state, label="replace", settle=False)


def save_load_roundtrip(table: BotTable, state: GameState) -> tuple[GameState, HexGrid]:
    """Writes ``state`` to a temp EventStore save and reads it back the way the app loads saves.

    The file carries the map/seat meta (like a real save) and is read through
    ``EventStore.current()`` -> ``save_migrations.load_state`` (via :func:`load_snapshot`), so
    schema migrations run exactly as for ``POST /saves/load`` / ``load_state_file``.
    """
    with tempfile.TemporaryDirectory(prefix="fuzz-reload-") as folder:
        path = Path(folder) / "reload.db"
        store = EventStore(path)
        try:
            store.commit_many(
                [SnapshotDraft(state, "fuzz:reload")],
                meta=dict(table.app.state.ctx.map_meta()),
            )
        finally:
            store.close()
        _seq, reloaded, grid = load_snapshot(path)
        return reloaded, grid


class _Probe:
    """After-step hook: invariants, web-data / round-trip / save-load oracles, illegal probes."""

    def __init__(
        self,
        table_ref: list[BotTable],
        *,
        web_data_every: int = 1,
        roundtrip_every: int | None = None,
        reload_every: int = 0,
        illegal: float = 0.0,
        rng: random.Random | None = None,
        windows: WindowDump | None = None,
        seen: set[str] | None = None,
    ) -> None:
        self.table_ref = table_ref
        self.history: deque[dict[str, Any]] = deque(maxlen=_HISTORY)
        self.web_data_every = max(1, web_data_every)
        # Own default (1), independent of web_data_every (T-0763); absent in legacy bundles;
        # resolves to 1.
        self.roundtrip_every = max(1, 1 if roundtrip_every is None else roundtrip_every)
        self.reload_every = max(0, reload_every)
        self.illegal = illegal
        self.rng = rng or random.Random(0)
        self.steps = 0
        self.invariants: Invariants | None = None
        self.illegal_stats: Counter[str] = Counter()
        self.start_state: GameState | None = None
        self.windows = windows
        self.seen = seen  # live per-game seen set (T-0733); None = tracking off

    def _add_window(self, state: GameState) -> None:
        if self.seen is None or not self.table_ref:
            return
        window = decision_window(state, self.table_ref[0].registry)
        if window is not None:
            self.seen.add(f"window:{window.key}")

    def start(self, state: GameState) -> None:
        self.start_state = state
        self.invariants = Invariants(state, self.table_ref[0].registry)
        if self.windows is not None and self.table_ref:
            self.windows.maybe(state, self.table_ref[0], 0)
        self._add_window(state)

    def __call__(self, action: Action) -> None:
        table = self.table_ref[0]
        self.history.append(action.model_dump(mode="json"))
        self.steps += 1
        if self.seen is not None:
            decision_state = table.pre_state if table.pre_state is not None else table.state
            observation = observe(decision_state, table.ctx(), action.player_id)
            self.seen.add("move:" + action_signature(action, observation))
            self._add_window(table.state)
        web_data_step = self.steps % self.web_data_every == 0
        roundtrip_step = self.steps % self.roundtrip_every == 0
        reload_step = self.reload_every > 0 and self.steps % self.reload_every == 0
        state = table.state
        problems = check_invariants(state, round_trip=roundtrip_step)
        if self.invariants is not None:
            problems.extend(self.invariants.check(state, heavy=roundtrip_step))
        documents: dict[str, dict[str, Any]] | None = None
        if web_data_step or roundtrip_step or reload_step:
            documents = fetch_all_web_data(table, state.players, problems)
        if roundtrip_step:
            reloaded = roundtrip_state(table.state)
            inject_state(table, reloaded)
            after = fetch_all_web_data(table, table.state.players, problems)
            problems.extend(
                web_data_differences("JSON round-trip", documents or {}, after)
            )
            documents = after
        if reload_step:
            current = table.state
            original = current.model_dump(mode="json")
            reloaded, grid = save_load_roundtrip(table, current)
            reloaded_dump = reloaded.model_dump(mode="json")
            if reloaded_dump != original:
                paths = json_diff_paths(original, reloaded_dump)
                problems.append(
                    f"save/load changes GameState fields: {', '.join(paths) or '<root>'}"
                )
            inject_state(table, reloaded, grid=grid)
            after = fetch_all_web_data(table, table.state.players, problems)
            problems.extend(
                web_data_differences("save/load", documents or {}, after)
            )
        if self.illegal > 0 and self.rng.random() < self.illegal:
            problems.extend(probe_illegal(table, self.rng, self.illegal_stats))
        if problems:
            raise AssertionError("; ".join(problems))
        # Only green states are worth screenshotting; a broken one is a failure bundle instead.
        if self.windows is not None:
            self.windows.maybe(table.state, table, self.steps)


# --- Partia ----------------------------------------------------------------------------------


class _StateCache:
    """Server state for the policy, parsed once per committed step (``table.state`` re-reads the
    snapshot JSON on every access)."""

    def __init__(self, table_ref: list[BotTable]) -> None:
        self.table_ref = table_ref
        self.seq: int | None = None
        self.state: GameState | None = None

    def __call__(self) -> GameState | None:
        if not self.table_ref:
            return None
        table = self.table_ref[0]
        seq = table.app.state.ctx.service.current_seq()
        if self.state is None or seq != self.seq:
            self.seq, self.state = seq, table.state
        return self.state


def from_save_files(path: Path) -> list[Path]:
    """The saved games named by ``--from-saves``: the file itself or ``*.db`` recursively.

    Directory results are sorted by their relative POSIX path, so a run visits saves in a
    stable order on every platform.
    """
    if path.is_file():
        return [path]
    if path.is_dir():
        return sorted(
            (found for found in path.rglob("*.db") if found.is_file()),
            key=lambda found: found.relative_to(path).as_posix(),
        )
    return []


def _snapshot_grid(store: EventStore) -> HexGrid:
    """The map stored beside a save's snapshots (``MAP_META_KEY``); a required part of a save."""
    raw = store.get_meta(MAP_META_KEY)
    if not raw:
        raise ValueError("save has no map metadata (MAP_META_KEY)")
    try:
        grid = HexGrid.from_placements(json.loads(raw))
    except (ValueError, KeyError, TypeError) as exc:
        raise ValueError(f"save has broken map metadata (MAP_META_KEY): {exc}") from exc
    if not grid.positions:
        raise ValueError("save has empty map metadata (MAP_META_KEY)")
    return grid


def load_snapshot(
    path: Path,
    *,
    seq: int | None = None,
    round_number: int | None = None,
) -> tuple[int, GameState, HexGrid]:
    """Reads one snapshot from a save without touching the original file.

    The save is copied to a temporary file first: ``EventStore`` initialises/migrates the SQLite
    schema in place (ALTER TABLE on old saves), so opening the source directly could rewrite it
    (and a missing path used to create a new database). The temporary copy is cleaned up.

    Precedence: ``seq`` (an exact snapshot), else ``round_number`` = the first snapshot in
    chronological history whose round is at least that value (the last snapshot when the save
    never reached it), else the save's current snapshot. Old saves migrate through the
    ``EventStore`` parser (``core.save_migrations.load_state``). Raises on a broken file, a
    missing path or unusable map metadata.
    """
    if not path.is_file():
        raise FileNotFoundError(f"save file not found: {path}")
    with tempfile.TemporaryDirectory(prefix="fuzz-save-") as temp_dir:
        copy = Path(temp_dir) / "save.db"
        shutil.copyfile(path, copy)
        store = EventStore(copy)
        try:
            history = store.history()
            if not history:
                raise ValueError("save has no snapshots")
            chosen: int
            state: GameState | None = None
            if seq is not None:
                chosen = seq
                state = store.load(seq)
                if state is None:
                    raise KeyError(f"snapshot seq={seq} not found")
            elif round_number is not None:
                chosen = history[-1][0]
                for candidate_seq, _label, _is_current in history:
                    candidate = store.load(candidate_seq)
                    if candidate is not None and candidate.round_number >= round_number:
                        chosen, state = candidate_seq, candidate
                        break
                if state is None:
                    chosen = history[-1][0]
                    state = store.load(chosen)
                    if state is None:
                        raise KeyError(f"snapshot seq={chosen} not found")
            else:
                current = store.current_seq()
                chosen = current if current is not None else history[-1][0]
                state = store.load(chosen)
                if state is None:
                    raise KeyError(f"snapshot seq={chosen} not found")
            if not state.players:
                raise ValueError("snapshot has no players")
            return chosen, state, _snapshot_grid(store)
        finally:
            store.close()


def snapshot_factions(state: GameState) -> list[str]:
    """The snapshot's factions in seat order (``p1``, ``p2``, ...), for the scaffold table."""

    def seat_key(player_id: str) -> tuple[int, str]:
        suffix = player_id[1:] if player_id.startswith("p") else ""
        return (int(suffix), player_id) if suffix.isdigit() else (1 << 30, player_id)

    return [
        state.players[player_id].faction or "sol"
        for player_id in sorted(state.players, key=seat_key)
    ]


def prepare_snapshot_state(state: GameState, seed: int) -> None:
    """Reseeds the snapshot's RNG with the fuzz seed and makes every seat a BOT (in place).

    The save keeps its own ``rng_seed``; reseeding before the inject lets several seeds from one
    snapshot diverge through dice and bluff windows too. Every seat becomes the fuzzer's passive
    BOT (``control_type=BOT``, ``bot_autonomy=False`` - an arena save's autonomous seats included).
    """
    state.rng_seed = seed
    state.rng_counter = 0
    for player in state.players.values():
        player.control_type = ControlType.BOT
        player.bot_autonomy = False


def run_game(
    registry: StaticDataRegistry,
    seed: int,
    *,
    rounds: int | None = None,
    max_steps: int | None = None,
    out_dir: Path | None = None,
    factions: list[str] | None = None,
    all_factions: bool = False,
    scenario: str = "mixed",
    content_set: str = variants.OFFICIAL,
    until_vp: int | None = None,
    web_data_every: int = 1,
    roundtrip_every: int | None = None,
    reload_every: int = 0,
    illegal: float = 0.0,
    faction: str | None = None,
    components: bool = False,
    dump_windows: Path | None = None,
    deal_rotation: bool = False,
    seats: str | None = None,
    iterations: int | None = None,
    from_save: str | Path | None = None,
    from_round: int | None = None,
    from_seq: int | None = None,
    seen: Iterable[str] | None | _UnsetSeen = _UNSET_SEEN,
) -> GameResult:
    """One random game; every exception/mismatch/stall is stored as ``failure``.

    ``faction`` forces one seat (faction fuzzing), ``components`` counts which registered effects
    and hooks fired (``--components``). ``content_set`` selects the registry the game is created
    on: the caller's ``registry`` must be the one for that content set (``arena_registry``).
    ``dump_windows`` saves the game the first time a decision-window key appears (T-0252);
    ``deal_rotation`` deals every seat action cards and a relic so the whole deck is used over the
    run (both are test-side only, never bot logic). ``seats`` is a ``--seats`` spec (one contestant
    per seat, cycled; ``catalog`` = today's scenario policy) and ``iterations`` is the algorithm
    seat budget (default: the arena default). ``from_save`` starts from a saved game snapshot
    (``from_seq`` or the first snapshot with round >= ``from_round``; absent = its current
    snapshot): the state keeps its own factions, map and content set, reseeded with ``seed`` and
    with every seat set to BOT. ``--rounds``/``until_vp`` count from that snapshot."""
    preset = SCENARIOS[scenario]
    # The arguments as passed: replaying with them (same seed) draws the same random stream.
    params: dict[str, Any] = {
        "scenario": scenario, "rounds": rounds, "until_vp": until_vp, "max_steps": max_steps,
        "factions": factions, "all_factions": all_factions, "web_data_every": web_data_every,
        "roundtrip_every": roundtrip_every, "reload_every": reload_every,
        "illegal": illegal, "faction": faction, "components": components,
        "deal_rotation": deal_rotation, "seats": seats, "iterations": iterations,
    }
    if from_save is not None:
        params["from_save"] = str(from_save)
        params["from_round"] = from_round
        params["from_seq"] = from_seq
    seen_input: list[str] = []
    if isinstance(seen, _UnsetSeen):
        seen_supplied = False
        auto_track_seen = True
    elif seen is None:
        # Legacy replay (an old failure bundle without "seen"): no params["seen"] at all,
        # so greedy novelty stays off exactly as before T-0733.
        seen_supplied = False
        auto_track_seen = False
    else:
        seen_supplied = True
        auto_track_seen = False
        seen_input = sorted({str(entry) for entry in seen})
        params["seen"] = seen_input
    if rounds is not None and rounds < 1:
        raise ValueError(f"rounds must be >= 1 (got {rounds}): 0 would end the game instantly")
    if iterations is not None and iterations < 1:
        raise ValueError(f"iterations must be >= 1 (got {iterations})")
    resolved_iterations = iterations if iterations is not None else DEFAULT_ITERATIONS
    rounds = rounds if rounds is not None else preset.rounds
    until_vp = until_vp if until_vp is not None else preset.until_vp
    max_steps = max_steps if max_steps is not None else 1000 * max(rounds, 4)
    snapshot_state: GameState | None = None
    snapshot_grid: HexGrid | None = None
    snapshot_seq: int | None = None
    if from_save is not None:
        try:
            snapshot_seq, snapshot_state, snapshot_grid = load_snapshot(
                Path(from_save), seq=from_seq, round_number=from_round
            )
        except Exception as exc:  # noqa: BLE001 - a broken save is reported, the run continues
            result = GameResult(
                seed=seed, factions=[], scenario=scenario, content_set=content_set,
                params=params,
                resolved={
                    "rounds": rounds, "until_vp": until_vp, "max_steps": max_steps,
                    "from_save": str(from_save),
                    "from_seq": from_seq,
                },
                failure=f"load failure: {from_save}: {type(exc).__name__}: {exc}",
                from_save=str(from_save),
                from_seq=from_seq,
            )
            if out_dir is not None:
                result.failure_file = str(
                    _dump_failure(
                        out_dir,
                        result,
                        _Probe(
                            [],
                            web_data_every=web_data_every,
                            roundtrip_every=roundtrip_every,
                            reload_every=reload_every,
                        ),
                        [],
                    )
                )
            return result
        content_set = snapshot_state.decks.content_set
        registry = _registry_for(content_set, registry)
        params["from_seq"] = snapshot_seq
    rng = random.Random(seed)
    if snapshot_state is not None:
        factions = snapshot_factions(snapshot_state)
    elif factions is None:
        factions = sample_factions(
            registry, rng, rng.randint(3, 6), implemented=not all_factions
        )
    if snapshot_state is None and faction is not None:
        family = registry.faction_family(registry.factions[faction])
        count = len(factions)
        # The forced seat must not clash with a Keleres variant or its mentor (The Tribunii).
        mentor = variant_mentor(registry, faction)
        forbidden = {faction, *([mentor] if mentor else [])}
        forbidden.update(
            fid for fid in playable_factions(registry) if variant_mentor(registry, fid) == faction
        )
        rest = [
            fid
            for fid in factions
            if registry.faction_family(registry.factions[fid]) != family
            and fid not in forbidden
        ]
        used_families = {family, *(registry.faction_family(registry.factions[f]) for f in rest)}
        pool = [
            fid
            for fid in playable_factions(registry)
            if all_factions or faction_support.is_implemented(fid)
        ]
        for candidate in sorted(pool):
            if len(rest) >= count - 1:
                break
            candidate_family = registry.faction_family(registry.factions[candidate])
            if (
                candidate in rest
                or candidate in forbidden
                or candidate_family in used_families
            ):
                continue
            rest.append(candidate)
            used_families.add(candidate_family)
        factions = _mentor_safe(registry, [faction, *rest][:count], pool)
    lineup = (
        seat_lineup(parse_seats(seats, registry=registry), len(factions))
        if seats is not None
        else []
    )
    seat_texts = [_contestant_text(contestant) for contestant in lineup]
    # Track the per-game seen set when a seen input is supplied, or on a fresh run (no explicit
    # seen argument) with a greedy seat that can use novelty; an explicit seen=None replay keeps
    # the pre-T-0733 behaviour and the default catalog path stays untouched.
    track_seen = seen_supplied or (
        auto_track_seen and any(contestant.algorithm == "greedy" for contestant in lineup)
    )
    seen_set: set[str] | None = set(seen_input) if track_seen else None
    if components:
        install_usage_counters()
    used_before = set(_USAGE)
    map_str = random_map_string(registry, rng)
    result = GameResult(
        seed=seed, factions=factions, scenario=scenario, content_set=content_set,
        map_string=map_str, params=params or {},
        from_save=str(from_save) if from_save is not None else None,
        from_seq=snapshot_seq,
    )
    started = time.perf_counter()
    table_ref: list[BotTable] = []
    dump = (
        WindowDump(
            directory=dump_windows, content=content_label(content_set), seed=seed,
            scenario=scenario, factions=factions,
        )
        if dump_windows is not None
        else None
    )
    probe = _Probe(
        table_ref,
        web_data_every=web_data_every,
        roundtrip_every=roundtrip_every,
        reload_every=reload_every,
        illegal=illegal,
        rng=random.Random(seed * 7919 + 1),
        windows=dump,
        seen=seen_set,
    )
    policy = scenario_policy(preset, rng, _StateCache(table_ref))
    seat_stats = SeatStats()
    seat_policy_map = (
        seat_policies(
            lineup,
            seed=seed,
            iterations=resolved_iterations,
            table_ref=table_ref,
            stats=seat_stats,
            seen=seen_set,
        )
        if lineup
        else {}
    )

    def seat_order(order: list[str]) -> list[str]:
        rng.shuffle(order)
        return order

    def stop(state: GameState) -> bool:
        if until_vp is None:
            return False
        return any(p.victory_points >= until_vp for p in state.players.values())

    custodians = rng.random() < preset.custodians_removed
    if snapshot_state is not None:
        controls = ["BOT"] * len(factions)
    else:
        controls = ["HUMAN" if rng.random() < preset.humans else "BOT" for _ in factions]
    start_round = snapshot_state.round_number if snapshot_state is not None else 1
    until_round = start_round + rounds if snapshot_state is not None else rounds
    result.resolved = {
        "rounds": rounds, "until_vp": until_vp, "max_steps": max_steps,
        "custodians_removed": custodians, "controls": controls,
        "seats": seat_texts, "iterations": resolved_iterations,
    }
    if snapshot_state is not None:
        result.resolved.update({
            "from_save": str(from_save), "from_seq": snapshot_seq,
            "start_round": start_round, "until_round": until_round,
        })
        prepare_snapshot_state(snapshot_state, seed)
    report = Report()
    try:
        table = BotTable(
            registry,
            factions,
            seed=seed,
            patch={"custodians_removed": True} if custodians else None,
            policy=policy,
            policies=seat_policy_map,
            seat_order=seat_order,
            after_step=probe,
            map_string=map_str,
            controls=controls,
            reactions=preset.reactions,
            pax=content_set == variants.PAX,
        )
        table_ref.append(table)
        if snapshot_state is not None:
            table.inject(snapshot_state, grid=snapshot_grid)
        probe.start(table.state)
        if deal_rotation:
            # The rotation deals through the table and resolves each gain's offers/windows, so
            # the game never sees batched gains a real game cannot reach.
            result.dealt_cards, result.dealt_relics = rotate_deals(
                table, registry, seed, report
            )
            # A dealt relic is not a component that "fired": baseline the usage counters after
            # the harness deal (and the steps that resolved it).
            used_before = set(_USAGE)
        if preset.siege and snapshot_state is None:
            # Play setup first (starting fleets, tokens, objectives), then place the siege board.
            table.run(
                until_round=rounds,
                max_steps=max_steps,
                stop=lambda s: s.setup is None,
                report=report,
            )
            table.inject(_siege_state(table.state.clone()))
        table.run(until_round=until_round, max_steps=max_steps, stop=stop, report=report)
        if report.mismatches:
            result.failure = "mismatch: " + " | ".join(report.mismatches[:3])
        elif report.stalled is not None:
            result.failure = "stalled: " + report.stalled
    except Exception as exc:  # noqa: BLE001 - the fuzzer collects EVERY crash
        result.failure = f"{type(exc).__name__}: {exc}\n{traceback.format_exc()}"
    result.steps = report.steps
    result.kinds = report.kinds
    result.illegal = probe.illegal_stats
    result.first_rejected = report.first_rejected
    result.first_rejected_examples = report.first_rejected_examples
    result.algorithm_fallbacks = seat_stats.fallbacks
    result.algorithm_fallback_examples = seat_stats.examples
    result.rejections = len(report.rejections)
    result.usage = sorted(set(_USAGE) - used_before)
    if seen_set is not None:
        for usage_key in result.usage:
            seen_set.add("component:" + usage_key.split(":", 1)[-1])
        result.seen = sorted(seen_set)
        result.new_seen = len(_novelty_entries(set(result.seen) - set(seen_input)))
    if dump is not None:
        result.windows = dump.entries
    if table_ref:
        result.rounds = table_ref[0].state.round_number
        if result.failure is not None:
            # Appended after the first line, so failures still group by signature.
            result.failure += "\nwaiting: " + _safe_waits(table_ref[0].state, registry)
    result.seconds = time.perf_counter() - started
    if result.failure is not None and out_dir is not None:
        result.failure_file = str(_dump_failure(out_dir, result, probe, table_ref))
    return result


def _safe_waits(state: GameState, registry: StaticDataRegistry) -> str:
    """The state that broke the game may break the diagnostics too - keep the original failure."""
    try:
        return actor.format_wait_reasons(state, registry)
    except Exception as exc:  # noqa: BLE001
        return f"wait reasons unavailable ({exc!r})"


def _wait_entries(state: GameState) -> list[dict[str, Any]]:
    try:
        return [asdict(r) for r in actor.describe_wait_reasons(state)]
    except Exception as exc:  # noqa: BLE001
        return [{"error": repr(exc)}]


def _dump_failure(
    out_dir: Path, result: GameResult, probe: _Probe, table_ref: list[BotTable]
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"fuzz_{result.scenario}_seed{result.seed}.json"
    table = table_ref[0] if table_ref else None
    attempt = table.attempt if table is not None else None
    doc = {
        "seed": result.seed,
        "scenario": result.scenario,
        "content_set": result.content_set,
        "factions": result.factions,
        "map": result.map_string,
        "steps": result.steps,
        "failure": result.failure,
        # Replay: ``--replay-file THIS.json`` re-runs the game from ``params`` and the seed.
        "params": result.params,
        "resolved": result.resolved,
        "first_rejected": dict(result.first_rejected),
        "first_rejected_examples": result.first_rejected_examples,
        "algorithm_fallbacks": dict(result.algorithm_fallbacks),
        "algorithm_fallback_examples": result.algorithm_fallback_examples,
        "wait_reasons": _wait_entries(table.state) if table is not None else [],
        "last_actions": list(probe.history),
        # One-step repro: ``BotTable.inject(pre_state)`` then apply ``attempt`` (the action under
        # attempt when the step raised, or the last accepted one when an invariant failed).
        "attempt": attempt.model_dump(mode="json") if attempt is not None else None,
        "pre_state": (
            table.pre_state.model_dump(mode="json")
            if table is not None and table.pre_state is not None else None
        ),
        "start_state": (
            probe.start_state.model_dump(mode="json") if probe.start_state is not None else None
        ),
        "state": table.state.model_dump(mode="json") if table is not None else None,
    }
    if result.from_save is not None:
        doc["from_save"] = result.from_save
        doc["from_seq"] = result.from_seq
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


def _signature(failure: str) -> str:
    """Grupowanie błędów: pierwsza linia bez liczb zmiennych (seed, id)."""
    first = failure.splitlines()[0]
    return first[:160]


# --- Bramki pokrycia i korpus ziaren ---------------------------------------------------------


def missing_kinds(kinds: Counter[str], required: Iterable[str]) -> list[str]:
    """Required action kinds that never appeared (an unknown kind counts as missing too)."""
    return sorted(k for k in set(required) if kinds.get(k, 0) == 0)


def coverage_gaps(kinds: Counter[str]) -> list[str]:
    """``ACTION_KINDS`` never seen and without a reason in ``FUZZ_NOT_YET_COVERED``."""
    return sorted(ACTION_KINDS - set(FUZZ_NOT_YET_COVERED) - {k for k, n in kinds.items() if n})


def load_corpus(path: Path = SEED_CORPUS) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return list(data.get("seeds", []))


def record_failures(
    results: list[GameResult], rounds: int | None = None, path: Path = SEED_CORPUS
) -> int:
    """Appends the seeds of new failures to the corpus (no duplicate seed+scenario+content).

    The entry keeps the RESOLVED round count (a game run without ``--rounds`` used to be stored
    as 0, so every corpus replay ended instantly as "OK") and the replay arguments. A PAX game
    carries ``"content": "pax"`` so ``--corpus`` replays it on the same content set.
    """
    entries = load_corpus(path)
    known = {
        (e["seed"], e.get("scenario", "mixed"), content_set_of(e.get("content")))
        for e in entries
    }
    added = 0
    for res in results:
        key = (res.seed, res.scenario, res.content_set)
        if res.failure is None or key in known:
            continue
        entry: dict[str, Any] = {
            "seed": res.seed, "scenario": res.scenario,
            "rounds": res.resolved.get("rounds") or rounds or SCENARIOS[res.scenario].rounds,
            "note": _signature(res.failure),
        }
        if res.content_set != variants.OFFICIAL:
            entry["content"] = content_label(res.content_set)
        replay = {
            k: v for k, v in res.params.items()
            if k in _REPLAY_KEYS and v not in (None, False, 0, 0.0)
        }
        if replay:
            entry["params"] = replay
        entries.append(entry)
        known.add(key)
        added += 1
    if added:
        doc = {"_comment": "Fuzzer seeds to replay: python -m tests.engine.fuzz --corpus",
               "seeds": entries}
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return added


# --- Uruchomienie ----------------------------------------------------------------------------

_WORKER_REGISTRY: StaticDataRegistry | None = None
# ``run_game`` arguments that change the random stream or the rules of a game (stored in the
# corpus and in failure bundles; ``rounds`` is stored separately, resolved).
_REPLAY_KEYS = (
    "until_vp", "all_factions", "faction", "illegal", "max_steps", "deal_rotation",
    "seats", "iterations", "from_save", "from_round", "from_seq",
)

_SEEN_PREFIXES = ("move:", "window:", "component:")


def _novelty_entries(entries: Iterable[str]) -> set[str]:
    """Seen-file entries that count for the saturation stop (moves, windows, components)."""
    return {entry for entry in entries if entry.startswith(_SEEN_PREFIXES)}


def _worker_init(content_set: str) -> None:
    global _WORKER_REGISTRY
    _WORKER_REGISTRY = arena_registry(content_set)


def _registry_for(
    content_set: str, fallback: StaticDataRegistry | None = None
) -> StaticDataRegistry:
    """The registry of ``content_set``; ``fallback`` when it already is that content set.

    A corpus or replay bundle can name its own content set, so the registry a worker (or the
    sequential run) was initialised with is only reused when it matches.
    """
    if fallback is not None and fallback.content_set == content_set:
        return fallback
    return arena_registry(content_set)


def _worker_run(job: tuple[int, dict[str, Any]]) -> GameResult:
    seed, kwargs = job
    assert _WORKER_REGISTRY is not None
    registry = _registry_for(str(kwargs.get("content_set", _WORKER_REGISTRY.content_set)),
                             _WORKER_REGISTRY)
    return run_game(registry, seed, **kwargs)


def _jobs(args: argparse.Namespace) -> list[tuple[int, dict[str, Any]]]:
    content_set = content_set_of(args.content)
    common: dict[str, Any] = {
        "out_dir": args.out, "all_factions": args.all_factions,
        "web_data_every": args.web_data_every,
        "roundtrip_every": args.roundtrip_every,
        "reload_every": args.reload_every,
        "illegal": args.illegal,
        "until_vp": args.until_vp, "components": args.components,
        "content_set": content_set, "dump_windows": args.dump_windows,
        "deal_rotation": args.deal_rotation, "seats": args.seats,
        "iterations": args.iterations,
    }
    if args.replay_file is not None:
        doc = json.loads(args.replay_file.read_text(encoding="utf-8"))
        params = dict(doc.get("params") or {})
        if doc.get("from_save") is not None:
            params["from_save"] = str(doc["from_save"])
            params["from_seq"] = doc.get("from_seq")
        # The bundle stores the arguments as passed; the resolved round count makes a bundle
        # written without --rounds replay for as long as the original game ran.
        rounds = (doc.get("resolved") or {}).get("rounds") or params.get("rounds")
        job: dict[str, Any] = {
            **common,
            **params,
            "content_set": content_set_of(doc.get("content_set"), content_set),
            "rounds": rounds,
            "scenario": doc.get("scenario", "mixed"),
        }
        # A bundle written before T-0733 has no "seen" key: pass seen=None explicitly so the
        # replay keeps the old greedy behaviour instead of the engine's fresh-run default.
        job.setdefault("seen", None)
        return [(int(doc["seed"]), job)]
    if args.from_saves is not None:
        files = from_save_files(Path(args.from_saves))
        scenarios = list(SCENARIOS) if args.scenario == "all" else [args.scenario]
        return [
            (args.seed + index, {
                **common,
                "scenario": scenarios[index % len(scenarios)],
                "rounds": args.rounds, "faction": None,
                "from_save": str(files[index % len(files)]),
                "from_round": args.from_round,
            })
            for index in range(args.games)
        ]
    if args.corpus:
        # A corpus entry without a usable round count (old entries stored 0) falls back to the
        # scenario default instead of ending the game at once. ``content`` in the entry wins.
        return [
            (int(e["seed"]), {**common, "scenario": e.get("scenario", "mixed"),
                              "rounds": e.get("rounds") or args.rounds, "faction": None,
                              "content_set": content_set_of(e.get("content"), content_set),
                              **(e.get("params") or {})})
            for e in load_corpus()
        ]
    seeds = [args.replay] if args.replay is not None else range(args.seed, args.seed + args.games)
    scenarios = list(SCENARIOS) if args.scenario == "all" else [args.scenario]
    implemented: list[str] = []
    if args.faction == "all":
        registry = arena_registry(content_set)
        implemented = sorted(
            fid
            for fid in faction_support.implemented_factions()
            if fid in registry.factions and registry.factions[fid].is_playable
        )

    def faction_for(index: int) -> str | None:
        if args.faction == "all":
            return implemented[index % len(implemented)] if implemented else None
        return args.faction or None

    return [
        (seed, {**common, "scenario": scenarios[i % len(scenarios)], "rounds": args.rounds,
                "faction": faction_for(i)})
        for i, seed in enumerate(seeds)
    ]


def _run_tracks_seen(
    args: argparse.Namespace, jobs: list[tuple[int, dict[str, Any]]]
) -> bool:
    """Whether this run keeps and feeds the shared seen set (T-0733)."""
    if getattr(args, "seen_file", None) is not None:
        return True
    if getattr(args, "stop_when_stale", None) is not None:
        return True
    for _seed, kwargs in jobs:
        if kwargs.get("seen") is not None:
            return True
        seats = kwargs.get("seats")
        if isinstance(seats, str) and "greedy" in seats:
            return True
    return False


def _run_all(
    args: argparse.Namespace, jobs: list[tuple[int, dict[str, Any]]]
) -> Iterable[GameResult]:
    content_set = content_set_of(args.content)
    seen_file: Path | None = getattr(args, "seen_file", None)
    stop_k: int | None = getattr(args, "stop_when_stale", None)
    deterministic = bool(getattr(args, "deterministic_seen", False))
    track = _run_tracks_seen(args, jobs)
    initial_seen: list[str] = []
    if track and seen_file is not None:
        initial_seen, warning = read_seen_file(seen_file)
        if warning is not None:
            print(f"[seen] {warning}", file=sys.stderr, flush=True)
    global_seen: set[str] = set(initial_seen)
    fixed_seen: set[str] = set(initial_seen)
    stale = 0
    stopped = False

    def prepare(seed: int, kwargs: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        job_kwargs = dict(kwargs)
        if track and "seen" not in job_kwargs:
            base = fixed_seen if deterministic else global_seen
            job_kwargs["seen"] = sorted(base)
        return seed, job_kwargs

    def record(result: GameResult) -> None:
        nonlocal stale, stopped
        if not track:
            return
        # Even with --deterministic-seen (each game starts only from the file content), novelty
        # is measured against the run's merged set: an entry another game already discovered
        # counts as stale for this game and increments --stop-when-stale.
        new_all = set(result.seen) - global_seen
        global_seen.update(result.seen)
        new_novelty = _novelty_entries(new_all)
        result.new_seen = len(new_novelty)
        if new_novelty:
            stale = 0
        else:
            stale += 1
        if stop_k is not None and not stopped and stale >= stop_k:
            stopped = True
            print(
                f"[seen] stopping: {stale} finished game(s) in a row added nothing new "
                f"(--stop-when-stale {stop_k})",
                flush=True,
            )

    def flush_seen() -> None:
        if track and seen_file is not None:
            try:
                _merged, warning = merge_seen_file(seen_file, global_seen)
                if warning is not None:
                    print(f"[seen] {warning}", file=sys.stderr, flush=True)
            except Exception as exc:  # noqa: BLE001 - a bad path is reported, not a crash
                print(
                    f"[seen] could not write seen file {seen_file}: {exc}",
                    file=sys.stderr,
                    flush=True,
                )

    try:
        if getattr(args, "jobs", 1) > 1 and len(jobs) > 1:
            with ProcessPoolExecutor(
                max_workers=args.jobs, initializer=_worker_init, initargs=(content_set,)
            ) as pool:
                pending: dict[Future[GameResult], int] = {}
                next_index = 0
                while True:
                    while (
                        next_index < len(jobs)
                        and not stopped
                        and len(pending) < args.jobs
                    ):
                        seed, kwargs = jobs[next_index]
                        next_index += 1
                        job_seed, job_kwargs = prepare(seed, kwargs)
                        pending[pool.submit(_worker_run, (job_seed, job_kwargs))] = (
                            next_index - 1
                        )
                    if not pending:
                        break
                    done, _ = wait(set(pending), return_when=FIRST_COMPLETED)
                    for future in done:
                        pending.pop(future)
                        result = future.result()
                        record(result)
                        yield result
            return
        registry = arena_registry(content_set)
        for seed, kwargs in jobs:
            if stop_k is not None and stale >= stop_k:
                break
            job_seed, job_kwargs = prepare(seed, kwargs)
            result = run_game(
                _registry_for(str(job_kwargs.get("content_set", content_set)), registry),
                job_seed,
                **job_kwargs,
            )
            record(result)
            yield result
    finally:
        flush_seen()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Bot game fuzzer (random games through the API).")
    parser.add_argument("--games", type=int, default=50)
    parser.add_argument("--seed", type=int, default=1, help="first seed (next ones +1)")
    parser.add_argument(
        "--rounds", "--max-rounds", type=int, default=None,
        help="play until the start of this round (default: from the scenario)",
    )
    parser.add_argument("--until-vp", type=int, default=None, help="stop when someone has this VP")
    parser.add_argument(
        "--scenario", choices=[*SCENARIOS, "all"], default="mixed",
        help="game preset; 'all' = consecutive seeds rotate through the scenarios",
    )
    parser.add_argument(
        "--content", choices=sorted(CONTENT_LABELS), default="official",
        help="content set: 'official' (default) or 'pax' (PAX 1.0 cards, decks and errata)",
    )
    parser.add_argument("--replay", type=int, default=None, help="only the game with this seed")
    parser.add_argument(
        "--replay-file", type=Path, default=None,
        help="re-run the game of a failure bundle (seed + arguments stored in the JSON)",
    )
    parser.add_argument(
        "--from-saves", type=Path, default=None, metavar="PATH",
        help="start games from saved snapshots: a .db file or a directory searched "
             "recursively for *.db",
    )
    parser.add_argument(
        "--from-round", type=int, default=None, metavar="R",
        help="snapshot start: the first snapshot whose round is >= R "
             "(default: the save's current snapshot)",
    )
    parser.add_argument(
        "--max-first-rejected", type=int, default=None,
        help="fail when the generator's default candidate was rejected more often than this "
             "(0 = the generator must never offer something core refuses as its first move); "
             "counts every seat, whatever policy orders its candidates",
    )
    parser.add_argument(
        "--seats", default=None,
        help="comma list of contestants, one per seat in seat order, cycled when shorter "
             "(grammar of parse_contestants, e.g. 'greedy:explore=0.3,greedy,random,catalog'); "
             "'catalog' = today's behaviour; default: every seat catalog",
    )
    parser.add_argument(
        "--iterations", type=int, default=None,
        help=f"iteration budget of algorithm seats (default: arena {DEFAULT_ITERATIONS})",
    )
    parser.add_argument(
        "--seen-file", type=Path, default=None, metavar="FILE",
        help="shared novelty seen file (versioned JSON): read at start, union written at end",
    )
    parser.add_argument(
        "--deterministic-seen", action="store_true",
        help="each game starts with only the --seen-file content (reproducible across --jobs); "
             "--stop-when-stale still counts entries new to the merged run as novelty",
    )
    parser.add_argument(
        "--stop-when-stale", type=int, default=None, metavar="K",
        help="stop scheduling new games after K finished games in a row add no new seen entry",
    )
    parser.add_argument("--corpus", action="store_true", help="seeds from fuzz_seeds.json")
    parser.add_argument("--record", action="store_true", help="append failure seeds to the corpus")
    parser.add_argument("--out", type=Path, default=Path("fuzz_reports"))
    parser.add_argument(
        "--all-factions", action="store_true", help="every playable faction, not only implemented"
    )
    parser.add_argument(
        "--faction", default="",
        help="force one seat to this faction ('all' = rotate every implemented faction)",
    )
    parser.add_argument(
        "--components", action="store_true",
        help="count executed effects and fired hooks; report components never used",
    )
    parser.add_argument(
        "--web-data-every", type=int, default=1,
        help="every N steps: web-data fetch + JSON parse for every viewer (large runs: 5-10); "
             "does not change --roundtrip-every",
    )
    parser.add_argument(
        "--roundtrip-every", type=int, default=1,
        help="every N steps: GameState JSON round-trip + projections and web-data unchanged "
             "across the round-trip inject (default: 1, independent of --web-data-every)",
    )
    parser.add_argument(
        "--reload-every", type=int, default=0,
        help="every N steps: save/load the state through a temp EventStore and require "
             "GameState + web-data unchanged, then continue from the reloaded state (0 = off)",
    )
    parser.add_argument(
        "--illegal", type=float, default=0.0,
        help="probability of an illegal action attempt after a step (e.g. 0.2)",
    )
    parser.add_argument("--jobs", type=int, default=1, help="parallel processes")
    parser.add_argument(
        "--require-kinds", default="",
        help="comma-separated action kinds that must appear; 'all' = the coverage gate",
    )
    parser.add_argument(
        "--coverage-gate", action="store_true",
        help="every ACTION_KINDS must appear or be listed in FUZZ_NOT_YET_COVERED",
    )
    parser.add_argument(
        "--dump-windows", type=Path, default=None, metavar="DIR",
        help="save one loadable game per decision-window key (at most 2 seeds) into "
             "DIR/<content>/ plus index.json",
    )
    parser.add_argument(
        "--deal-rotation", action="store_true",
        help="deal every seat a slice of the action-card deck and one relic, rotated by the seed",
    )
    parser.add_argument(
        "--clear-windows", action="store_true",
        help="replace the snapshot files already in DIR/<content> (refused otherwise)",
    )
    args = parser.parse_args(argv)
    if args.from_saves is not None:
        save_path = Path(args.from_saves)
        if not save_path.exists():
            parser.error(f"--from-saves path does not exist: {save_path}")
        if not from_save_files(save_path):
            parser.error(f"no .db saves found under: {save_path}")
    if args.from_round is not None:
        if args.from_round < 1:
            parser.error(f"--from-round must be >= 1 (got {args.from_round})")
        if args.from_saves is None and args.replay_file is None:
            parser.error("--from-round requires --from-saves")
    if args.dump_windows is not None:
        # A stale file that no index points at would still be copied by a consumer; refuse
        # instead of silently mixing two runs, unless the caller says to replace the folder.
        target = Path(args.dump_windows) / content_label(content_set_of(args.content))
        stale = (
            sorted([*target.glob("*.db"), *target.glob("*.claim"), *target.glob("index.json")])
            if target.is_dir()
            else []
        )
        if stale and not args.clear_windows:
            parser.error(
                f"--dump-windows target {target} already holds {len(stale)} file(s) from an "
                "earlier run; pass --clear-windows to replace that content folder"
            )
        for path in stale:
            path.unlink()
    if args.faction and args.faction != "all":
        if args.faction not in faction_support.implemented_factions():
            parser.error(f"unknown or unimplemented faction: {args.faction}")
        registry = arena_registry(content_set_of(args.content))
        known = registry.factions.get(args.faction)
        if known is None or not known.is_playable:
            parser.error(f"faction is not playable: {args.faction}")
    if args.iterations is not None and args.iterations < 1:
        parser.error(f"--iterations must be >= 1 (got {args.iterations})")
    if args.roundtrip_every < 1:
        parser.error(f"--roundtrip-every must be >= 1 (got {args.roundtrip_every})")
    if args.reload_every < 0:
        parser.error(f"--reload-every must be >= 0 (got {args.reload_every})")
    if args.stop_when_stale is not None and args.stop_when_stale < 1:
        parser.error(f"--stop-when-stale must be >= 1 (got {args.stop_when_stale})")
    if args.seen_file is not None and inside_saves(args.seen_file):
        parser.error(f"--seen-file must not be inside saves/ (got {args.seen_file})")
    if args.seats is not None:
        try:
            parse_seats(
                args.seats, registry=arena_registry(content_set_of(args.content))
            )
        except ValueError as exc:
            parser.error(str(exc))

    jobs = _jobs(args)
    failures: dict[str, list[GameResult]] = {}
    results: list[GameResult] = []
    kinds: Counter[str] = Counter()
    illegal: Counter[str] = Counter()
    total_steps = 0
    for res in _run_all(args, jobs):
        results.append(res)
        kinds.update(res.kinds)
        illegal.update(res.illegal)
        total_steps += res.steps
        mark = "OK " if res.failure is None else "ERR"
        lineup_text = (
            f" seats={'/'.join(str(seat) for seat in res.resolved['seats'])}"
            if res.resolved.get("seats")
            else ""
        )
        novelty_text = (
            f" novelty=+{res.new_seen}"
            if args.seen_file is not None or args.stop_when_stale is not None
            else ""
        )
        print(
            f"{mark} seed={res.seed:<6} {res.scenario:<7} players={len(res.factions)} "
            f"round={res.rounds} steps={res.steps:<5} {res.seconds:5.1f}s"
            f"{lineup_text}{novelty_text}",
            flush=True,
        )
        if res.failure is not None:
            failures.setdefault(_signature(res.failure), []).append(res)
            if args.replay is not None or args.replay_file is not None:
                print(res.failure)

    failed = sum(map(len, failures.values()))
    print(f"\n{len(jobs)} games, {total_steps} steps, {failed} failed")
    lineup = next(
        (res.resolved["seats"] for res in results if res.resolved.get("seats")), None
    )
    if lineup:
        print(
            "seat line-up:",
            ", ".join(f"p{index + 1}={seat}" for index, seat in enumerate(lineup)),
        )
    print("action kinds:", dict(kinds.most_common()))
    print("never seen:", sorted(ACTION_KINDS - set(kinds)))
    if args.seen_file is not None or args.stop_when_stale is not None:
        counts = ", ".join(f"seed {res.seed}: +{res.new_seen}" for res in results)
        print(f"novelty per game: {counts or 'none'}")
    if illegal:
        print("illegal probes:", dict(illegal.most_common()))
    first_rejected: Counter[str] = Counter()
    for res in results:
        first_rejected.update(res.first_rejected)
    print(
        f"rejected candidates: {sum(r.rejections for r in results)} "
        f"(default candidate rejected: {dict(first_rejected.most_common())})"
    )
    for res in results:
        for example in res.first_rejected_examples[:3]:
            print(f"   seed {res.seed}/{res.scenario}: {example[:300]}")
    fallbacks: Counter[str] = Counter()
    for res in results:
        fallbacks.update(res.algorithm_fallbacks)
    if fallbacks:
        print(f"algorithm fallbacks: {dict(fallbacks.most_common())}")
        for res in results:
            for example in res.algorithm_fallback_examples[:3]:
                print(f"   seed {res.seed}/{res.scenario}: {example[:300]}")
    if args.components:
        used = set().union(*(set(r.usage) for r in results)) if results else set()
        seen = {key.split(":", 1)[-1] for key in used}
        components = implemented_components()
        never = [key for key in components if key not in seen]
        print(
            f"\ncomponents fired: {len(components) - len(never)}/{len(components)} "
            f"(hooks fired: {sum(1 for key in used if key.startswith('hook:'))})"
        )
        if never:
            shown = ", ".join(never[:40])
            more = f" ... (+{len(never) - 40})" if len(never) > 40 else ""
            print(f"never fired ({len(never)}): {shown}{more}")
            # Full list for the per-faction debt review (T-0040 step 4); the console keeps the
            # readable 40. Written next to the failure dumps, not into the repo's report dir.
            path = Path(args.out) / "components_never.txt"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("\n".join(never) + "\n", encoding="utf-8")
            print(f"full list: {path}")
    for sig, items in sorted(failures.items(), key=lambda kv: -len(kv[1])):
        seeds_txt = ", ".join(f"{r.seed}/{r.scenario}" for r in items[:8])
        print(f"\n[{len(items)}x] {sig}\n   seeds: {seeds_txt}\n   file: {items[0].failure_file}")
        print(f"   first: {items[0].failure.splitlines()[-1] if items[0].failure else ''}")
    if args.dump_windows is not None:
        content = content_label(content_set_of(args.content))
        index = write_window_index(args.dump_windows, content, results)
        saved = sum(len(entry["files"]) for entry in json.loads(
            index.read_text(encoding="utf-8"))["keys"].values())
        print(f"\nwindows: {saved} saved game(s) -> {index}")
        # A replay-file game can belong to another content set: report only the indexes THIS
        # merge wrote (never another run's folder, e.g. the flow scenarios' ``flows``).
        written = {
            content,
            *(
                str(entry.get("content") or content)
                for res in results
                for entry in res.windows.values()
            ),
        }
        for other_content in sorted(written - {content}):
            other = Path(args.dump_windows) / other_content / "index.json"
            if not other.is_file():
                continue
            count = sum(len(entry["files"]) for entry in json.loads(
                other.read_text(encoding="utf-8"))["keys"].values())
            print(f"windows: {count} saved game(s) -> {other}")
    if args.record:
        added = record_failures(results, args.rounds)
        print(f"\nrecorded {added} new seed(s) in {SEED_CORPUS}")

    gate_failed = False
    rejected_total = sum(first_rejected.values())
    if args.max_first_rejected is not None and rejected_total > args.max_first_rejected:
        gate_failed = True
        print(
            f"\nFIRST-REJECTED GATE FAILED - {rejected_total} default candidates "
            f"rejected (limit {args.max_first_rejected}): {dict(first_rejected.most_common())}"
        )
    required = [k.strip() for k in args.require_kinds.split(",") if k.strip()]
    if required == ["all"] or args.coverage_gate:
        gaps = coverage_gaps(kinds)
        if gaps:
            gate_failed = True
            print(f"\nCOVERAGE GATE FAILED - never seen and not listed: {gaps}")
        required = [k for k in required if k != "all"]
    if required:
        unknown = sorted(set(required) - ACTION_KINDS)
        missing = missing_kinds(kinds, required)
        if unknown or missing:
            gate_failed = True
            print(f"\nREQUIRED KINDS FAILED - missing: {missing}, unknown: {unknown}")
    return 1 if failures or gate_failed else 0


if __name__ == "__main__":
    sys.exit(main())
