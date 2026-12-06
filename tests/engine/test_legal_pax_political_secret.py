"""PAX Absol's Political Secret and the bot's vote candidates (T-0124 review).

The holder's ballot lists the giver's planets; the referee allows at most 3 planets of EACH
giver. Every candidate ``legal_actions`` generates must be accepted by ``core`` - including
"vote with everything" when the ballot carries two givers' planets (3 + 3).
"""

from __future__ import annotations

from collections import Counter

from src.core import active_effects, agenda_phase, state_grid, variants
from src.core.game_events import Duration
from src.core.game_state import GameState
from src.core.planet_stats import influence_of
from src.core.registry import StaticDataRegistry
from src.engine import actions as act
from tests.pax_kit import PaxGame, bot_legal_moves
from tests.test_pax_agendas_0 import _agenda_state, _planet_of


def _state(registry: StaticDataRegistry) -> GameState:
    state = _agenda_state(registry, card="minister_antiquities", owners={})
    empty = GameState()
    planets = [
        planet
        for planet in sorted(registry.planets)
        if influence_of(empty, registry, planet) > 0
    ][:7]
    system = state.systems["101"]
    system.planet_owners = {
        **{planet: "p2" for planet in planets[:4]},
        **{planet: "p3" for planet in planets[4:7]},
    }
    for giver in ("p2", "p3"):
        active_effects.add_effect(
            state,
            agenda_phase.PAX_POLITICAL_SECRET,
            Duration.AGENDA,
            owner="p1",
            data={"giver": giver},
        )
    state = agenda_phase.reveal_agenda(state, registry, "p2")
    return agenda_phase.abstain(state, registry, "p3")  # p1 votes next


def _game(registry: StaticDataRegistry) -> PaxGame:
    state = _state(registry)
    return PaxGame(
        variants.PAX,
        registry,
        state,
        state_grid.grid_from_state(state, registry),
    )


def test_bot_votes_respect_the_political_secret_cap(pax_registry: StaticDataRegistry) -> None:
    game = _game(pax_registry)
    moves = [
        move
        for move in bot_legal_moves(game, "p1")
        if isinstance(move, act.AgendaVote)
    ]
    assert moves, "the bot must see agenda votes for the current voter"
    foreign = {
        planet: owner
        for planet, owner in game.state.systems["101"].planet_owners.items()
        if owner in ("p2", "p3")
    }
    for move in moves:
        counts = Counter(foreign[p] for p in move.planets if p in foreign)
        assert all(count <= 3 for count in counts.values()), move.planets
        # Every candidate is legal for the referee (no rejected default / overflow).
        agenda_phase.cast_vote(
            game.state.clone(),
            pax_registry,
            "p1",
            move.outcome,
            move.planets,
            use_predictive=move.use_predictive,
            trade_goods=move.trade_goods,
        )
    assert any(
        sum(1 for p in move.planets if foreign.get(p) == "p2") == 3
        and sum(1 for p in move.planets if foreign.get(p) == "p3") == 3
        for move in moves
    ), "the bot must be able to use 3 planets of each giver"


def test_the_holder_can_still_pick_a_planet_from_one_giver(
    pax_registry: StaticDataRegistry,
) -> None:
    game = _game(pax_registry)
    giver = _planet_of(game.state, "p2")
    voted = agenda_phase.cast_vote(
        game.state.clone(), pax_registry, "p1", "p2", [giver]
    )
    assert voted.agenda is not None
    assert voted.agenda.votes["p1"].votes > 0
