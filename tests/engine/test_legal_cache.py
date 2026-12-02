"""The hook memo and the movement search shortcuts must not change ONE candidate (T-0017).

Two independent promises are proven here:

* the memo scope of ``rules_hooks`` (``memoize_hooks(state)`` plus ``share_hooks`` for copies)
  is a pure optimisation - ``legal_actions(obs, ctx)`` returns the SAME list, in the same order,
  as ``legal_actions(obs, ctx, cache=False)`` on positions of seeded random games;
* the shortcuts in ``legal_tactical._targets`` (one shared probe, the move-range skip) return
  exactly what the plain "a fresh copy per system + ``legal_move_sources``" loop returns, for
  EVERY system of positions with a gravity rift, Crucible, wormholes, Lost Star Chart and
  D.W.S. Luminous (the movement layer's own oddities).

A stale cache hit is a silently wrong move list, so the last tests hammer the scope directly:
a state that was not declared read-only is never cached, and a mutated clone never sees the
hook list of the state it was copied from.

Positions come from the REAL factory (``core.new_game.create_game`` + the arena's registry), so
the tests run on the same maps, factions and decks a game does.
"""

from __future__ import annotations

import gc
import random
import weakref
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, cast

import pytest

from src.arena.match import Seat, arena_registry, arena_variants
from src.core import active_effects, movement, rules_hooks
from src.core.game_events import Duration
from src.core.game_state import GameState, Phase, PlayerState
from src.core.new_game import NewGameOptions, create_game
from src.core.registry import StaticDataRegistry
from src.core.setup_service import PlayerSetupInput
from src.engine import legal_tactical, simulate
from src.engine.actions import EngineContext
from src.engine.legal import legal_actions
from src.engine.observation import observe

THREE: tuple[str, ...] = ("sol", "letnev", "hacan")
SIX: tuple[str, ...] = ("sol", "letnev", "hacan", "jolnar", "arborec", "mentak")

WANTED = 60
"""Positions compared with and without the memo (the ticket asks for at least 60)."""

ROUND_CAP = 2
"""Played rounds per seed; later rounds take longer to reach and hit the same code paths."""

PASSIVE: simulate.Policy = lambda _player_id, legal: legal  # noqa: E731 - the passive bot


@dataclass(frozen=True)
class Position:
    """One decision point: the full state, the context and the seat that has to move."""

    state: GameState
    ctx: EngineContext
    player_id: str
    label: str

    def view(self) -> GameState:
        """The strict projection the generator works on (``obs.view``)."""
        return observe(self.state, self.ctx, self.player_id).view


def table(
    factions: tuple[str, ...], seed: int, map_string: str | None = None
) -> simulate.Table:
    """A ready game from the real factory (the seed fixes map, factions and decks)."""
    registry = arena_registry()
    variant_ids, agenda_variant = arena_variants()
    seats = [
        Seat(player_id=f"p{index + 1}", faction_id=faction, name=f"cache-{index + 1}")
        for index, faction in enumerate(factions)
    ]
    options = NewGameOptions(
        players=cast("Sequence[PlayerSetupInput]", seats),
        random_map=map_string is None,
        map_string=map_string,
        variant_ids=variant_ids,
        agenda_variant=agenda_variant,
    )
    state, grid = create_game(registry, options, random.Random(seed))
    state.rng_seed = seed + 1  # reproducible dice inside a playout
    state.rng_counter = 0
    return simulate.Table(state=state, grid=grid, registry=registry)


def _play_one(played: simulate.Table) -> bool:
    """Plays the generator's default candidate for the first seat that has one."""
    for _pid, legal in played.iter_seats():
        played.apply(legal[0])
        return True
    return False


def _dumps(actions: Sequence[Any]) -> list[dict[str, Any]]:
    return [action.model_dump(mode="json") for action in actions]


def _collect(factions: tuple[str, ...], seed: int, wanted: int) -> list[Position]:
    """Decision points of one seeded game, up to ``wanted`` (the seat that has to move)."""
    played = table(factions, seed)
    found: list[Position] = []
    steps = 0
    while len(found) < wanted and steps < 800:
        state = played.state
        if state.round_number > ROUND_CAP or state.winner_id is not None:
            break
        pid = state.active_player_id
        if pid is not None and pid in state.players:
            ctx = played.context()
            if legal_actions(observe(state, ctx, pid), ctx):
                found.append(Position(state, ctx, pid, f"{len(factions)}p/s{seed}"))
                _play_one(played)
                steps += 1
                continue
        if not _play_one(played):
            if played.advance_clock():
                continue
            break
        steps += 1
    return found


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return arena_registry()


@pytest.fixture(scope="module")
def positions(registry: StaticDataRegistry) -> list[Position]:
    """Positions of four seeded games (3 and 6 players, different factions)."""
    found: list[Position] = []
    for factions, seed in ((THREE, 11), (SIX, 12), (THREE, 21), (SIX, 22)):
        found.extend(_collect(factions, seed, WANTED - len(found)))
        if len(found) >= WANTED:
            break
    assert len(found) >= WANTED, f"only {len(found)} positions collected"
    return found[:WANTED]


# --- 1. The memo does not change a single candidate ------------------------------------------


def test_candidates_are_identical_with_and_without_the_memo(
    positions: list[Position], monkeypatch: pytest.MonkeyPatch
) -> None:
    """``legal_actions`` with the memo == without it: same list, same order, 60 positions."""
    uncached_reads = 0
    real = rules_hooks._hooks_at_uncached

    def counted(point: str, state: GameState, player_id: str) -> list[rules_hooks.Hook]:
        nonlocal uncached_reads
        uncached_reads += 1
        return real(point, state, player_id)

    monkeypatch.setattr(rules_hooks, "_hooks_at_uncached", counted)
    non_empty = 0
    warm_reads = 0
    cold_reads = 0
    for position in positions:
        observation = observe(position.state, position.ctx, position.player_id)
        before = uncached_reads
        warm = legal_actions(observation, position.ctx)
        warm_reads += uncached_reads - before
        before = uncached_reads
        cold = legal_actions(observation, position.ctx, cache=False)
        cold_reads += uncached_reads - before
        assert _dumps(warm) == _dumps(cold), (
            f"{position.label} round {position.state.round_number} "
            f"{position.state.phase.value} seat {position.player_id}: "
            f"{len(warm)} vs {len(cold)} candidates"
        )
        non_empty += 1 if warm else 0
    assert non_empty >= WANTED // 2, f"only {non_empty} of {len(positions)} positions had moves"
    # The comparison is only meaningful if the memo really answered from its cache.
    assert warm_reads * 10 < cold_reads, (
        f"the memo did not help: {warm_reads} uncached reads with the memo, "
        f"{cold_reads} without it"
    )


# --- 2. The search shortcuts match the plain loop on every system ----------------------------


def _plain_targets(s: GameState, ctx: EngineContext, pid: str) -> list[str]:
    """``legal_tactical._targets`` BEFORE T-0017: a fresh copy per system, no skip."""
    result: list[str] = []
    for position in sorted(ctx.grid.positions):
        system = s.systems.get(position)
        if system is not None and pid in system.command_tokens:
            continue
        if ctx.grid.is_impassable(position):
            continue
        own = system is not None and (
            any(n > 0 for n in system.space_units.get(pid, {}).values())
            or any(
                any(n > 0 for n in by_player.get(pid, {}).values())
                for by_player in system.planet_units.values()
            )
        )
        if own:
            result.append(position)
            continue
        probe = s.model_copy(update={"active_system": position})
        if movement.legal_move_sources(probe, ctx.grid, ctx.registry, pid):
            result.append(position)
    return result


def _cached_targets(s: GameState, ctx: EngineContext, pid: str) -> list[str]:
    """``_targets`` exactly as ``legal_actions`` calls it: inside the memo scope."""
    with rules_hooks.memoize_hooks(s):
        return legal_tactical._targets(s, ctx, pid)


def _assert_same_targets(position: Position) -> None:
    view = position.view()
    plain = _plain_targets(view, position.ctx, position.player_id)
    cached = _cached_targets(view, position.ctx, position.player_id)
    assert cached == plain, (
        f"{position.label} round {position.state.round_number} "
        f"{position.state.phase.value}: systems only on one side "
        f"{sorted(set(cached) ^ set(plain))}"
    )


def test_targets_match_the_plain_loop_in_seeded_games(positions: list[Position]) -> None:
    action_positions = [p for p in positions if p.state.phase is Phase.ACTION]
    assert action_positions, "no action-phase position collected"
    for position in action_positions[:6]:
        _assert_same_targets(position)


DEFAULT_MAP = (
    "23 49 77 66 71 39 64 31 35 76 50 37 73 46 34 75 47 65 "
    "0 59 79 0 25 28 0 26 42 0 40 41 0 45 69 0 62 44"
)
"""The 6-player standard board (``core.new_game.DEFAULT_MAP_STRING``, rift tile 41 included)."""


def _first_action_position(factions: tuple[str, ...], seed: int) -> Position:
    for position in _collect(factions, seed, 400):
        if position.state.phase is Phase.ACTION:
            return position
    raise AssertionError("no action-phase position")


def _with_special(special: str, position: Position) -> Position:
    """Puts one movement oddity into a copy of a real position."""
    state = position.state.clone()
    pid = position.player_id
    if special == "lost_star":
        active_effects.add_effect(
            state, "action_cards:lost_star", Duration.TACTICAL_ACTION, owner=pid
        )
    elif special == "crucible":
        active_effects.add_effect(
            state, "promissory_notes:crucible", Duration.TACTICAL_ACTION, owner=pid
        )
    elif special == "wormholes":
        pass  # the standard board already carries alpha and beta wormholes
    elif special == "luminous":
        # D.W.S. Luminous is a flagship ability: give the seat the faction (and the ship) whose
        # route-bonus hook may accept a longer route through a rift.
        state.players[pid].faction = "deepwrought"
        if not any("flagship" in s.space_units.get(pid, {}) for s in state.systems.values()):
            home = next(
                (pos for pos, s in state.systems.items() if s.command_tokens),
                next(iter(state.systems)),
            )
            state.systems[home].space_units.setdefault(pid, {})["flagship"] = 1
    else:  # pragma: no cover - a typo in the parametrisation
        raise AssertionError(special)
    return Position(state, position.ctx, pid, f"{position.label}/{special}")


@pytest.mark.parametrize(
    "special", ["rift", "crucible", "wormholes", "lost_star", "luminous"]
)
def test_targets_match_the_plain_loop_with_map_oddities(
    registry: StaticDataRegistry, special: str
) -> None:
    """A rift, Crucible, wormholes, Lost Star Chart and Luminous change no target."""
    if special == "rift":
        # The standard board carries the gravity rift tile 41 - the rift search's trigger.
        played = table(SIX, 12, map_string=DEFAULT_MAP)
        assert any(
            movement.is_gravity_rift(played.grid, pos) for pos in played.grid.positions
        ), "the test board has no gravity rift"
        simulate.playout(
            played,
            PASSIVE,
            max_steps=4000,
            stop=lambda state: state.phase is Phase.ACTION,
        )
        pid = played.state.active_player_id or "p1"
        _assert_same_targets(Position(played.state, played.context(), pid, "rift"))
        return
    base = _first_action_position(SIX, 12)
    if special == "wormholes":
        wormholes = {
            kind
            for kind in ("ALPHA", "BETA")
            if base.ctx.grid.wormhole_positions(kind)
        }
        assert wormholes, "the test position has no wormhole"
    _assert_same_targets(_with_special(special, base))


# --- 3. The scope is safe by construction ---------------------------------------------------


def test_an_undeclared_state_is_never_cached(registry: StaticDataRegistry) -> None:
    """Only DECLARED states are cached: a copy made inside the scope is computed fresh."""
    base = _first_action_position(THREE, 11)
    pid = base.player_id
    point = rules_hooks.POINT_MOVEMENT_MOVE_VALUE
    with rules_hooks.memoize_hooks(base.state):
        scope = rules_hooks._hook_memo.get()
        assert scope is not None
        copy = base.state.model_copy(update={"active_system": "101"})
        first = rules_hooks.hooks_at(point, copy, pid)
        assert rules_hooks.hooks_at(point, copy, pid) == first
        assert ("h", id(copy), pid, point) not in scope, "a copy must never be cached"
        # ... while the declared state IS cached under its own id.
        rules_hooks.hooks_at(point, base.state, pid)
        assert ("h", id(base.state), pid, point) in scope


def test_a_mutated_clone_never_sees_a_stale_hook_list(registry: StaticDataRegistry) -> None:
    """A clone mutated inside the scope is answered from ITS OWN fields, not the original's."""
    base = _first_action_position(THREE, 11)
    pid = base.player_id
    state = base.state
    assert state.players[pid].technologies, "the seat owns no technology to remove"
    with rules_hooks.memoize_hooks(state):
        before = rules_hooks.owned_sources(state, pid)
        assert before
        clone = state.clone()
        clone.players[pid].technologies = []
        mutated = rules_hooks.owned_sources(clone, pid)
        assert mutated != before
        assert mutated == rules_hooks._owned_sources_uncached(clone, pid)
        # The declared state keeps its own answer.
        assert rules_hooks.owned_sources(state, pid) is before


def test_share_registers_only_copies_of_a_declared_state(registry: StaticDataRegistry) -> None:
    """``share_hooks`` serves the hook LISTS of the declared state; ``False`` = nothing cached."""
    base = _first_action_position(THREE, 11)
    pid = base.player_id
    state = base.state
    probe = state.model_copy(update={"active_system": "101"})
    assert rules_hooks.share_hooks(probe, state) is False  # outside any scope
    with rules_hooks.memoize_hooks(state):
        assert rules_hooks.share_hooks(probe, state) is True
        # The copy gets the DECLARED state's cached answer, object for object.
        assert rules_hooks.owned_sources(probe, pid) is rules_hooks.owned_sources(state, pid)
        stranger = state.clone()
        assert rules_hooks.share_hooks(stranger, stranger) is False  # not declared
        assert rules_hooks.owned_sources(stranger, pid) is not rules_hooks.owned_sources(
            state, pid
        )


def test_targets_shares_its_one_probe_with_the_view(registry: StaticDataRegistry) -> None:
    """``_targets`` registers its probe (a copy differing only in ``active_system``)."""
    base = _first_action_position(THREE, 11)
    view = base.view()
    with rules_hooks.memoize_hooks(view):
        legal_tactical._targets(view, base.ctx, base.player_id)
        scope = rules_hooks._hook_memo.get()
        assert scope is not None
        assert any(key[0] == "h" and key[1] == id(view) for key in scope)


# --- 4. A copy registered with ``share_hooks`` cannot be answered after its id is reused ------


def test_a_freed_shared_copy_never_answers_a_new_state_with_the_same_address() -> None:
    """The reviewer's reproduction of the stale-id bug (T-0017): 0 stale answers, not ~7%."""
    base = GameState(players={"p1": PlayerState(player_id="p1")})
    state = base
    declared = len(rules_hooks.owned_sources(state, "p1"))
    stale = 0
    with rules_hooks.memoize_hooks(state):
        for _ in range(300):
            probe = state.model_copy(update={"active_system": "1"})
            assert rules_hooks.share_hooks(probe, state)
            probe_id = id(probe)
            del probe  # the scope must hold it: its address may not go to the next copy
            other = state.model_copy(
                update={
                    "players": {
                        "p1": PlayerState(player_id="p1", technologies=["amd", "gd"])
                    }
                }
            )
            assert len(rules_hooks.owned_sources(other, "p1")) == declared + 2
            if id(other) == probe_id:
                # The address WAS reused - only possible if the scope dropped the reference.
                assert len(rules_hooks.owned_sources(other, "p1")) != declared
            stale += len(rules_hooks.owned_sources(other, "p1")) == declared
            del other
    assert stale == 0, f"{stale} of 300 copies were answered with another state's sources"


def test_a_registered_copy_stays_alive_for_the_whole_scope() -> None:
    """A shared copy is strongly referenced, so its id cannot be handed to a later clone."""
    state = GameState(players={"p1": PlayerState(player_id="p1")})
    with rules_hooks.memoize_hooks(state):
        probe = state.model_copy(update={"active_system": "1"})
        assert rules_hooks.share_hooks(probe, state)
        probe_id = id(probe)
        reference = weakref.ref(probe)
        del probe
        gc.collect()
        assert reference() is not None, "the scope dropped a registered copy"
        clone = state.model_copy(update={"active_system": "2"})
        assert id(clone) != probe_id
        # An object that is NOT registered is answered from its own fields, never from the memo.
        assert rules_hooks.owned_sources(clone, "p1") == rules_hooks.owned_sources(state, "p1")


def test_owned_sources_of_a_shared_copy_equal_the_fresh_answer(
    positions: list[Position],
) -> None:
    """``share_hooks`` is only sound if a copy's sources equal a fresh computation (both kinds).

    Two kinds of copy are registered in production: ``_targets``' probe (differs only in
    ``active_system``) and the web-data projection (differs in REDACTED private hands). Every
    provider ``owned_sources`` runs reads the state directly, so this compares the shared answer
    with an uncached one for each of them on the seeded positions.
    """
    for position in positions[:12]:
        fresh_state = position.state
        pid = position.player_id
        view = position.view()
        probe = view.model_copy(update={"active_system": "101"})
        for copy, label in ((probe, "probe"), (view, "projection")):
            uncached = rules_hooks.owned_sources(copy, pid)  # outside any scope
            with rules_hooks.memoize_hooks(fresh_state):
                assert rules_hooks.share_hooks(copy, fresh_state) is True
                shared = rules_hooks.owned_sources(copy, pid)
            assert shared == uncached, f"{label} {position.label}: sources differ"
            assert rules_hooks.owned_sources(copy, pid) == uncached  # scope closed


def test_targets_survive_a_clone_storm_inside_one_scope(registry: StaticDataRegistry) -> None:
    """The scope outlives ``_targets``: clones made after it cannot change the answer."""
    base = _first_action_position(SIX, 12)
    view = base.view()
    plain = _plain_targets(view, base.ctx, base.player_id)
    with rules_hooks.memoize_hooks(view):
        first = legal_tactical._targets(view, base.ctx, base.player_id)
        for index in range(300):  # dry runs of cards/components make and drop clones too
            clone = view.clone()
            clone.active_system = f"{index}"
            rules_hooks.owned_sources(clone, base.player_id)
            del clone
        gc.collect()
        second = legal_tactical._targets(view, base.ctx, base.player_id)
    assert first == second == plain
