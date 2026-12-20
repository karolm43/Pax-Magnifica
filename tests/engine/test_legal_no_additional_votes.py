"""PAX Representative Government "For" and the bot's vote candidates (T-0770 review).

Predictive Intelligence adds additional votes, which the law forbids; ``legal_actions`` must
not generate a ``use_predictive`` candidate under the planet-count law - ``cast_vote`` always
refuses it. Every other candidate it generates is accepted by ``core``.
"""

from __future__ import annotations

from src.core import agenda_phase, state_grid, variants
from src.core.game_state import GameState
from src.core.registry import StaticDataRegistry
from src.engine import actions as act
from tests.pax_kit import PaxGame, bot_legal_moves, bound_registry
from tests.test_pax_agendas_0 import _agenda_state, _by_planet, _three_planets


def _state(registry: StaticDataRegistry) -> GameState:
    state = _agenda_state(
        registry,
        card="minister_antiquities",
        owners=_by_planet(_three_planets(registry)),
    )
    state.decks.agenda_laws = {"rep_govt": "for"}
    state.players["p1"].technologies = ["pi"]
    state.systems["101"].space_units["p1"] = {"pds": 1}  # Predictive Intelligence: 1 structure
    revealed = agenda_phase.reveal_agenda(state, registry, "p2")
    return agenda_phase.abstain(revealed, registry, "p3")  # p1 votes next


def _game(registry: StaticDataRegistry) -> PaxGame:
    with bound_registry(registry):
        state = _state(registry)
    return PaxGame(
        variants.PAX,
        registry,
        state,
        state_grid.grid_from_state(state, registry),
    )


def test_bot_never_offers_predictive_votes_without_an_ordinary_vote(
    pax_registry: StaticDataRegistry,
) -> None:
    """Predictive Intelligence adds votes only on top of ordinary votes (R57, user decision
    2026-12-19): a voter with no planets and no trade goods gets no Predictive vote move."""
    with bound_registry(pax_registry):
        state = _agenda_state(
            pax_registry,
            card="minister_antiquities",
            owners=_by_planet(_three_planets(pax_registry)),
        )
        state.players["p1"].technologies = ["pi"]
        state.systems["101"].space_units["p1"] = {"pds": 1}  # Predictive Intelligence: 1 structure
        state.players["p1"].exhausted_planets = [
            str(row["planet"])
            for row in agenda_phase.voting_planets(state, pax_registry, "p1")
        ]
        revealed = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        revealed = agenda_phase.abstain(revealed, pax_registry, "p3")  # p1 votes next
    game = PaxGame(
        variants.PAX,
        pax_registry,
        revealed,
        state_grid.grid_from_state(revealed, pax_registry),
    )
    moves = bot_legal_moves(game, "p1")
    assert any(isinstance(move, act.AgendaAbstain) for move in moves)
    votes = [move for move in moves if isinstance(move, act.AgendaVote)]
    assert not any(move.use_predictive for move in votes)


def test_bot_offers_predictive_votes_on_top_of_executive_trade_goods(
    pax_registry: StaticDataRegistry,
) -> None:
    """Executive Order: TG spent as votes are an ordinary vote, so the bot offers PI on top of
    them - including when the only ready planet row is a 0-influence ocean card (R57)."""
    tg = 2
    with bound_registry(pax_registry):
        state = _agenda_state(
            pax_registry,
            card="minister_antiquities",
            owners=_by_planet(_three_planets(pax_registry)),
        )
        state.players["p1"].technologies = ["pi"]
        state.systems["101"].space_units["p1"] = {"pds": 1}  # Predictive Intelligence: 1 structure
        state.players["p1"].exhausted_planets = [
            str(row["planet"])
            for row in agenda_phase.voting_planets(state, pax_registry, "p1")
        ]
        state.players["p1"].ocean_cards = ["ocean0"]  # 0-influence ready ocean row
        state.players["p1"].trade_goods = tg
        revealed = agenda_phase.reveal_agenda(state, pax_registry, "p2")
        assert revealed.agenda is not None
        revealed.agenda.executive = "p1"
        revealed = agenda_phase.abstain(revealed, pax_registry, "p3")  # p1 votes next
    game = PaxGame(
        variants.PAX,
        pax_registry,
        revealed,
        state_grid.grid_from_state(revealed, pax_registry),
    )
    moves = bot_legal_moves(game, "p1")
    pi_moves = [
        move
        for move in moves
        if isinstance(move, act.AgendaVote) and move.use_predictive
    ]
    assert pi_moves, "the bot must offer PI on top of trade goods spent as votes"
    assert all(move.trade_goods == tg for move in pi_moves)
    with bound_registry(pax_registry):
        for move in pi_moves:
            agenda_phase.cast_vote(
                game.state.clone(),
                pax_registry,
                "p1",
                move.outcome,
                move.planets,
                use_predictive=move.use_predictive,
                trade_goods=move.trade_goods,
            )


def test_bot_never_offers_predictive_votes_under_pax_representative_government(
    pax_registry: StaticDataRegistry,
) -> None:
    game = _game(pax_registry)
    with bound_registry(pax_registry):
        assert agenda_phase.votes_by_planet_count(game.state, "p1")
        assert agenda_phase.predictive_ready(game.state, "p1", pax_registry)
    moves = [
        move for move in bot_legal_moves(game, "p1") if isinstance(move, act.AgendaVote)
    ]
    assert moves, "the bot must see agenda votes for the current voter"
    assert not any(move.use_predictive for move in moves)
    with bound_registry(pax_registry):
        for move in moves:
            agenda_phase.cast_vote(
                game.state.clone(),
                pax_registry,
                "p1",
                move.outcome,
                move.planets,
                use_predictive=move.use_predictive,
                trade_goods=move.trade_goods,
            )
