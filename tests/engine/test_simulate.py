"""Simulation infrastructure (RULES.md 65.2): a private table and fair determinization.

Determinize must be playable and must not leak: it reads only the observation, keeps every hand
and deck size, never leaves a ``HIDDEN_CARD``, never duplicates a unique card, and two true
states that differ only in hidden cards/deck order give the same result for one seed.
"""

from __future__ import annotations

import random
from collections import Counter
from collections.abc import Callable, Sequence
from typing import Any

import pytest

from src.core import board_graph, elimination, promissory_play, reaction_window
from src.core import objectives as objectives_module
from src.core.game_state import ControlType, GameState, PendingOffer, PlayerState, ReactionPause
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.visibility import HIDDEN_CARD, project_counts, project_strict
from src.engine import actions as act
from src.engine import simulate
from src.engine.actions import Action
from src.engine.actions_tactical import ActionCardPlay
from src.engine.observation import Observation, observe
from src.engine.simulate import Policy, Table
from tests import test_card_hold
from tests.engine.driver import BotTable
from tests.engine.test_legal_choices import _voting_state
from tests.engine.test_passive_games import FOUR

_SEED = 7
_START_NOW = 1_000_000.0


def _in_order(pid: str, legal: Sequence[Action]) -> Sequence[Action]:
    """Play the generator's first candidate first (the safe default move)."""
    return legal


@pytest.fixture(scope="module")
def mid_game() -> simulate.Table:
    """A real game played two full rounds with ``playout`` (all four seats)."""
    bot_table = BotTable(StaticDataRegistry(), FOUR, seed=_SEED)
    ctx = bot_table.ctx()
    table = simulate.Table(
        state=bot_table.state.clone(),
        grid=HexGrid.from_placements(ctx.grid.to_placements()),
        registry=ctx.registry,
        now=_START_NOW,
    )
    steps = simulate.playout(
        table, _in_order, max_steps=3000, stop=lambda state: state.round_number >= 3
    )
    assert steps > 0
    assert table.state.round_number >= 3, steps
    return table


def _observation(table: simulate.Table, pid: str) -> Observation:
    return observe(table.state, table.context(), pid)


def _count_hidden(state: GameState) -> int:
    found = 0

    def walk(value: Any) -> None:
        nonlocal found
        if isinstance(value, str):
            found += value == HIDDEN_CARD
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)

    walk(state.model_dump(mode="json"))
    return found


def _deck_sizes(state: GameState) -> dict[str, int]:
    decks = state.decks
    sizes = {
        "action": len(decks.action_card_deck),
        "secret": len(decks.secret_objective_deck),
        "agenda": len(decks.agenda_deck),
        "relic": len(decks.relic_deck),
        "stage1": len(state.objectives.stage1_deck),
        "stage2": len(state.objectives.stage2_deck),
    }
    for deck, cards in decks.exploration_deck.items():
        sizes[f"explore:{deck}"] = len(cards)
    return sizes


def _card_places(state: GameState, registry: StaticDataRegistry) -> dict[str, list[str]]:
    """Card ids per category (ids are unique within a category, not across categories)."""
    places: dict[str, list[str]] = {
        "action": [],
        "secret": [],
        "promissory": [],
        "agenda": [],
        "relic": [],
        "stage1": [],
        "stage2": [],
        "explore": [],
    }
    for player in state.players.values():
        private = player.private
        places["action"] += private.action_cards
        places["action"] += player.skimmed_action_cards
        places["secret"] += private.secret_objectives
        places["secret"] += private.secret_candidates
        places["secret"] += player.scored_secrets
        places["promissory"] += private.promissory_notes
        places["promissory"] += player.promissory_notes_in_play
        places["relic"] += player.relics
        places["explore"] += player.relic_fragments
        places["explore"] += player.frontier_cards
    decks = state.decks
    places["action"] += decks.action_card_deck
    places["action"] += decks.action_card_discard
    places["secret"] += decks.secret_objective_deck
    places["agenda"] += decks.agenda_deck
    places["agenda"] += decks.agenda_discard
    places["agenda"] += list(decks.agenda_laws)
    places["relic"] += decks.relic_deck
    places["relic"] += decks.relic_discard
    for pile in decks.exploration_deck.values():
        places["explore"] += pile
    for pile in decks.exploration_discard.values():
        places["explore"] += pile
    for pile in state.planet_attachments.values():
        places["explore"] += pile
    objectives = state.objectives
    places["stage1"] += objectives.stage1_deck
    places["stage2"] += objectives.stage2_deck
    for objective in objectives.revealed:
        stage = objectives_module.objective_stage(registry, objective)
        if stage is not None:
            places[f"stage{stage}"].append(objective)
    # A scored public objective was revealed earlier, so it is already counted there.
    return places


def _foreign_hands(state: GameState, viewer: str) -> dict[str, list[str]]:
    return {
        pid: [
            *player.private.action_cards,
            *player.private.secret_objectives,
            *player.private.secret_candidates,
            *player.private.promissory_notes,
        ]
        for pid, player in state.players.items()
        if pid != viewer
    }


def test_determinize_keeps_sizes_and_places_real_cards(mid_game: simulate.Table) -> None:
    ctx = mid_game.context()
    for pid in mid_game.state.seating_order:
        observation = _observation(mid_game, pid)
        result = simulate.determinize(observation, ctx, random.Random(5))

        assert _count_hidden(result) == 0
        assert _deck_sizes(result) == _deck_sizes(observation.view)
        for other, player in result.players.items():
            expected = observation.view.players[other].hidden_card_counts
            if not expected:
                expected = project_counts(observation.view.players[other].private)
            assert project_counts(player.private) == expected
        duplicates = {
            kind: [card for card, count in Counter(cards).items() if count > 1]
            for kind, cards in _card_places(result, mid_game.registry).items()
        }
        assert {kind: found for kind, found in duplicates.items() if found} == {}


def test_determinize_keeps_everything_the_observer_sees(mid_game: simulate.Table) -> None:
    ctx = mid_game.context()
    for pid in mid_game.state.seating_order:
        observation = _observation(mid_game, pid)
        result = simulate.determinize(observation, ctx, random.Random(5))

        shown = project_strict(result, pid).model_dump(mode="json")
        assert shown == observation.view.model_dump(mode="json")
        assert result.rng_seed != 0


def test_determinize_is_seeded_and_never_mutates_the_observation(
    mid_game: simulate.Table,
) -> None:
    ctx = mid_game.context()
    pid = mid_game.state.seating_order[0]
    observation = _observation(mid_game, pid)
    before = observation.model_dump(mode="json")

    first = simulate.determinize(observation, ctx, random.Random(9))
    second = simulate.determinize(observation, ctx, random.Random(9))
    other = simulate.determinize(observation, ctx, random.Random(10))

    assert observation.model_dump(mode="json") == before
    assert first.model_dump(mode="json") == second.model_dump(mode="json")
    assert _foreign_hands(first, pid) != _foreign_hands(other, pid)


def test_determinize_ignores_the_true_hidden_state(mid_game: simulate.Table) -> None:
    """Two true states differing only in hidden cards/deck order determinize identically."""
    ctx = mid_game.context()
    pid = mid_game.state.seating_order[0]
    truth = mid_game.state
    first_observation = observe(truth, ctx, pid)

    tampered = truth.clone()
    tampered.decks.action_card_deck.reverse()
    tampered.decks.secret_objective_deck.reverse()
    tampered.objectives.stage1_deck.reverse()
    tampered.objectives.stage2_deck.reverse()
    tampered.rng_seed = truth.rng_seed + 1
    for other in tampered.seating_order:
        if other == pid:
            continue
        hand = tampered.players[other].private.action_cards
        if hand and tampered.decks.action_card_deck:
            hand[0], tampered.decks.action_card_deck[0] = (
                tampered.decks.action_card_deck[0],
                hand[0],
            )
        tampered.players[other].private.secret_objectives.reverse()
    second_observation = observe(tampered, ctx, pid)

    assert (
        first_observation.view.model_dump(mode="json")
        == second_observation.view.model_dump(mode="json")
    )
    assert simulate.determinize(
        first_observation, ctx, random.Random(4)
    ).model_dump(mode="json") == simulate.determinize(
        second_observation, ctx, random.Random(4)
    ).model_dump(mode="json")


def _random_policy(seed: int) -> Policy:
    rng = random.Random(seed)

    def policy(pid: str, legal: Sequence[Action]) -> Sequence[Action]:
        order = list(legal)
        rng.shuffle(order)
        return order

    return policy


def _hand(player: PlayerState) -> list[str]:
    private = player.private
    return [
        *private.action_cards,
        *private.secret_objectives,
        *private.secret_candidates,
        *private.promissory_notes,
    ]


def test_a_redacted_offer_with_a_keyerror_hook_is_dropped(
    mid_game: simulate.Table, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A hook reading a redacted ``ctx`` raises KeyError - treated like ValueError (drop)."""
    from types import SimpleNamespace

    from src.core import rules_hooks
    from src.core.game_state import PendingOffer

    def needs_planet(
        *args: Any, **kwargs: Any
    ) -> list[dict[str, Any]]:
        raise KeyError("planet")

    hook = SimpleNamespace(covers="technologies:test", inputs=needs_planet)
    monkeypatch.setattr(rules_hooks, "hook_by_seq", lambda seq: hook)
    state = mid_game.state.clone()
    state.pending_offers = [
        PendingOffer(
            id="redacted-keyerror",
            player_id="p2",
            event="agenda_revealed",
            moment="when",
            hook_seq=123,
            label="Secret",
            ctx={"planet": "mr"},
        )
    ]
    ctx = mid_game.context()
    observation = observe(state, ctx, "p1")
    assert observation.view.pending_offers[0].ctx == {}  # hidden context is redacted

    result = simulate.determinize(observation, ctx, random.Random(5))

    assert all(offer.id != "redacted-keyerror" for offer in result.pending_offers)


def test_determinize_settles_waiting_riders_after_a_foreign_optional_offer() -> None:
    """A declined foreign optional outcome offer can close the agenda's last decision: the
    waiting rider settles in determinize, so the playout is not stalled."""
    from src.core import agenda_phase
    from src.engine.action_base import EngineContext
    from tests.pax_kit import bound_registry
    from tests.rulings_general.test_rulings_fix_riders import _resolve_electing
    from tests.test_reactions_agenda import _play, _revealed

    registry = StaticDataRegistry()
    with bound_registry(registry):
        state = _revealed(registry, ["grant_reallocation"], {"p2": ["imp_rider"]})
        state = _play(state, registry, "p2", "imp_rider", outcome="p1")
        state = _resolve_electing(registry, state)
        # The elected player's mandatory research offer becomes a foreign optional offer; the
        # viewer (p2) sees it redacted, so determinize declines it.
        assert state.pending_offers[0].player_id == "p1"
        state.pending_offers[0].mandatory = False
        ctx = EngineContext(registry=registry, grid=HexGrid(), now=0.0)
        observation = observe(state, ctx, "p2")
        result = simulate.determinize(observation, ctx, random.Random(5))
        assert result.agenda is not None and result.agenda.resolved_outcome == "p1"
        assert not result.pending_offers
        assert not result.agenda.pending_riders
        assert result.players["p2"].victory_points == 1
        # The speaker can move on (no soft-lock on "Resolve the remaining successful riders").
        agenda_phase.continue_agenda(result.clone(), registry, "p2")


def test_declining_a_redacted_offer_settles_on_the_filled_state(
    mid_game: simulate.Table,
) -> None:
    """The decline resumes a combat that ends and draws a card: it must run after the fill.

    A test hook (registered only for this test) draws on ``COMBAT_WON``; the decline of the
    redacted offer resumes the parked combat. Before the fix this ran on the projection - the
    draw moved a ``HIDDEN_CARD`` placeholder / shuffled with seed 0 and ``fill_hidden`` raised.
    """
    from src.core import card_draw, rules_hooks
    from src.core.game_events import GameEvent, Moment, event_point

    def draw_for_winner(state: GameState, player_id: str, ctx: Any) -> None:
        del ctx
        card_draw.draw_action_card(state, player_id)

    with rules_hooks.temporary_hooks():
        rules_hooks.register(
            event_point(GameEvent.COMBAT_WON, Moment.AFTER),
            rules_hooks.HookSource(rules_hooks.SOURCE_FACTION, "sol"),
            rules_hooks.HookKind.TRIGGER,
            covers="technologies:test",
        )(draw_for_winner)
        _declining_offer_body(mid_game)


def _declining_offer_body(mid_game: simulate.Table) -> None:
    """Body of the redacted-offer test, run inside ``temporary_hooks``."""
    from src.core.game_state import ActiveCombat, CombatStep, PendingOffer

    base = mid_game.state.clone()
    position = base.players["p1"].home_position
    assert position is not None and position in base.systems
    base.systems[position].space_units = {"p1": {"destroyer": 1}}
    base.active_combat = ActiveCombat(
        kind="space",
        position=position,
        attacker="p1",
        defender="p2",
        step=CombatStep.TRIGGERS,
        resume="start",
    )
    base.pending_offers = [
        PendingOffer(
            id="resume-flow",
            player_id="p2",
            event="combat_start",
            moment="when",
            hook_seq=10**6 + 1,
            label="Secret",
            ctx={"position": position},
        )
    ]
    base.pending_window = None
    base.declined_offers = []
    ctx = mid_game.context()
    observation = observe(base, ctx, "p1")
    assert observation.view.pending_offers[0].ctx == {}  # hidden context is redacted

    first = simulate.determinize(observation, ctx, random.Random(31))
    second = simulate.determinize(observation, ctx, random.Random(31))

    assert first.model_dump(mode="json") == second.model_dump(mode="json")
    assert _count_hidden(first) == 0
    assert first.active_combat is not None
    assert first.active_combat.step is CombatStep.DONE  # the decline resumed the combat
    assert len(first.players["p1"].private.action_cards) == (
        len(observation.view.players["p1"].private.action_cards) + 1
    )


def _check_determinized(table: Table, pid: str, *, seed: int) -> None:
    """Sizes, placeholders, duplicates and hand contents; then a random playout on the copy."""
    ctx = table.context()
    observation = observe(table.state, ctx, pid)
    result = simulate.determinize(observation, ctx, random.Random(seed))

    assert _count_hidden(result) == 0
    assert _deck_sizes(result) == _deck_sizes(observation.view)
    for other, player in result.players.items():
        expected = observation.view.players[other].hidden_card_counts
        if not expected:
            expected = project_counts(observation.view.players[other].private)
        assert project_counts(player.private) == expected
        assert "" not in _hand(player)
    duplicates = {
        kind: [card for card, count in Counter(cards).items() if count > 1]
        for kind, cards in _card_places(result, table.registry).items()
    }
    assert {kind: found for kind, found in duplicates.items() if found} == {}

    copy = Table(
        state=result, grid=table.grid, registry=table.registry, now=table.now
    )
    simulate.playout(copy, _random_policy(seed + 1), max_steps=15)


def test_foreign_promissory_notes_are_dealt_to_this_game(mid_game: simulate.Table) -> None:
    ctx = mid_game.context()
    for pid in mid_game.state.seating_order:
        observation = observe(mid_game.state, ctx, pid)
        result = simulate.determinize(observation, ctx, random.Random(5))
        for other, player in result.players.items():
            if other == pid:
                continue
            for note in player.private.promissory_notes:
                template, owner = promissory_play.resolve(result, mid_game.registry, note)
                assert template
                assert owner in result.players


# Measured at -n4: 246.74s / 264.03s; timeouts ~2.5x (T-0700 A3).
@pytest.mark.parametrize(
    ("factions", "game_seed"),
    [
        pytest.param(
            FOUR, 21, marks=pytest.mark.timeout(625), id="sol-letnev-hacan-jolnar"
        ),
        pytest.param(
            ["hacan", "jolnar", "arborec", "mentak"],
            22,
            marks=pytest.mark.timeout(675),
            id="other-four",
        ),
    ],
)
def test_random_games_determinize_and_play_safely(
    factions: list[str], game_seed: int
) -> None:
    """A random game to ~round 3; at every checkpoint every seat determinizes and plays on."""
    registry = StaticDataRegistry()
    bot_table = BotTable(registry, factions, seed=game_seed)
    ctx = bot_table.ctx()
    table = Table(
        state=bot_table.state.clone(),
        grid=HexGrid.from_placements(ctx.grid.to_placements()),
        registry=ctx.registry,
        now=_START_NOW,
    )
    policy = _random_policy(game_seed)
    steps = 0
    for chunk in range(40):
        if table.state.round_number >= 3 or table.finished:
            break
        played = simulate.playout(table, policy, max_steps=20)
        steps += played
        if played == 0:
            break
        for offset, pid in enumerate(table.state.seating_order):
            _check_determinized(table, pid, seed=game_seed * 1000 + chunk * 10 + offset)
    assert table.state.round_number >= 3, (game_seed, steps)


def test_a_determinized_state_plays_on(mid_game: simulate.Table) -> None:
    ctx = mid_game.context()
    pid = mid_game.state.seating_order[0]
    result = simulate.determinize(_observation(mid_game, pid), ctx, random.Random(3))
    table = simulate.Table(
        state=result, grid=mid_game.grid, registry=mid_game.registry, now=mid_game.now
    )

    steps = simulate.playout(table, _in_order, max_steps=100)

    assert steps >= 1


def test_table_closes_a_fixed_length_window_by_its_real_end(mid_game: simulate.Table) -> None:
    state = mid_game.state.clone()
    state.reaction_pause = ReactionPause(
        key="test",
        event="play_strategy_card",
        moment="after",
        label="Play Strategy Card",
        opened_at=100.0,
        seconds=20.0,
        eligible=[state.seating_order[0]],  # a bot that has not answered: the safety net applies
        closes_after=20.0,
    )
    table = simulate.Table(
        state=state, grid=mid_game.grid, registry=mid_game.registry, now=100.0
    )

    assert table.advance_clock()
    assert 120.0 < table.now <= 121.0
    assert not table.advance_clock()  # nothing else is a fixed-length window


def test_a_clock_jump_lapses_an_expired_boost_request(mid_game: simulate.Table) -> None:
    """A simulated clock jump lapses unanswered boosts, as the server middleware does (54.15).

    Without it the table kept an offer that no longer exists: the bot was still offered
    accept/decline, both refused, and the match stalled (arena seed 1).
    """
    state = mid_game.state.clone()
    state.reaction_pause = ReactionPause(
        key="test",
        event="play_strategy_card",
        moment="after",
        label="Play Strategy Card",
        opened_at=100.0,
        seconds=20.0,
        closes_after=20.0,
    )
    # Network (two human seats): a boost lapses after 20 s; with fewer, it never lapses (54.15).
    for pid in list(state.players)[:2]:
        state.players[pid].control_type = ControlType.HUMAN
    owner, requester = list(state.players)[:2]
    state.pending_offers = [
        *state.pending_offers,
        PendingOffer(
            id="of-test",
            player_id=owner,
            event="boost",
            moment="request",
            hook_seq=-1,
            label="Carth of Golden Sands",
            ctx={
                "decider": owner,
                "__deal": {
                    "boost": "w:test:leaders:hacanagent",
                    "requester": requester,
                    "owner": owner,
                    "source": "leaders:hacanagent",
                    "trade_goods": 0,
                    "commodities": 0,
                    "debt_tokens": 0,
                    "accepted": False,
                    "at": 0.0,
                },
            },
        ),
    ]
    table = simulate.Table(
        state=state, grid=mid_game.grid, registry=mid_game.registry, now=100.0
    )

    assert table.advance_clock()

    assert all(offer.id != "of-test" for offer in table.state.pending_offers)


# --- T-0899: every open window passes inside a simulation ----------------------------------------

_SEATS = pytest.mark.parametrize(
    "bots", [("p1", "p3"), ("p1",), ()], ids=["one human", "two humans", "three humans"]
)
"""One human seat = windows without a time limit: only that person's own pass closes them."""


def _windows_table(state: GameState, bots: Sequence[str]) -> simulate.Table:
    for pid in bots:
        state.players[pid].control_type = ControlType.BOT
    grid = HexGrid()
    grid.place_system("101", "1")
    grid.build_edges()
    return simulate.Table(
        state=state, grid=grid, registry=StaticDataRegistry(), now=_START_NOW
    )


def _after_the_speakers_vote(bots: Sequence[str]) -> simulate.Table:
    """The speaker p2 cast the last vote and could still react to it (Distinguished Councilor),
    so core opened a real protective pause that p2 has not answered."""
    state = _voting_state(StaticDataRegistry(), {"p1": [6], "p2": [2], "p3": [5]}, p3_votes=True)
    hands = {"p1": ["salvage"], "p2": ["sabo1", "distinguished"], "p3": ["bribery"]}
    for pid, hand in hands.items():
        state.players[pid].private.action_cards = hand
        state.players[pid].trade_goods = 3
    p2_planet = next(p for p, o in state.systems["101"].planet_owners.items() if o == "p2")
    table = _windows_table(state, bots)
    table.apply(act.AgendaAbstain(player_id="p1"))
    simulate.pass_open_windows(table)
    table.apply(act.AgendaVote(player_id="p2", outcome="p2", planets=[p2_planet]))
    pause = table.state.reaction_pause
    assert pause is not None and "p2" not in pause.passed
    return table


@_SEATS
def test_pass_open_windows_closes_a_pause(bots: tuple[str, ...]) -> None:
    table = _after_the_speakers_vote(bots)
    live = table.state
    before = live.model_dump(mode="json")

    assert simulate.pass_open_windows(table)

    assert table.state.reaction_pause is None
    assert table.state.players["p2"].private.action_cards == ["sabo1", "distinguished"]
    assert live.model_dump(mode="json") == before  # only the table moved on, never its input
    assert not simulate.pass_open_windows(table)  # nothing left to close


@_SEATS
def test_pass_open_windows_resolves_a_card_waiting_for_sabotage(bots: tuple[str, ...]) -> None:
    """Nobody cancels: the held card takes effect and the Sabotage stays in hand."""
    registry = StaticDataRegistry()
    card, planets = test_card_hold._industrial(registry)
    state = test_card_hold._state([card], ["sabo1"])
    test_card_hold._own(state, planets)
    state.players["p3"].private.action_cards = ["sabo2"]
    table = _windows_table(state, bots)
    table.apply(ActionCardPlay(player_id="p1", card_id=card))
    assert table.state.held_play is not None

    assert simulate.pass_open_windows(table)

    assert table.state.held_play is None
    assert table.state.players["p1"].trade_goods == 3  # 1 + one per industrial planet
    assert table.state.players["p2"].private.action_cards == ["sabo1"]


def test_pass_open_windows_closes_the_window_the_first_one_opens() -> None:
    """Bribery queued in the pause resolves when it closes, and core asks p2 again."""
    table = _after_the_speakers_vote(())
    table.apply(ActionCardPlay(player_id="p3", card_id="bribery", params={"trade_goods": 1}))
    assert table.state.queued_plays and table.state.reaction_pause is not None
    first_key = table.state.reaction_pause.key
    one = simulate.Table(
        state=table.state.clone(), grid=table.grid, registry=table.registry, now=table.now
    )
    one.advance_clock()
    one.apply(act.ReactionPauseRelease(player_id="p1"))
    assert one.state.reaction_pause is not None  # closing the first opened a second one
    assert not one.state.queued_plays and first_key

    assert simulate.pass_open_windows(table)

    assert table.state.reaction_pause is None and table.state.held_play is None


def _pause_after_the_vote() -> simulate.Table:
    return _after_the_speakers_vote(("p1",))


def _sabotage_hold() -> simulate.Table:
    registry = StaticDataRegistry()
    card, planets = test_card_hold._industrial(registry)
    state = test_card_hold._state([card], ["sabo1"])
    test_card_hold._own(state, planets)
    state.players["p3"].private.action_cards = ["sabo2"]
    table = _windows_table(state, ("p1",))
    table.apply(ActionCardPlay(player_id="p1", card_id=card))
    assert table.state.held_play is not None
    return table


@pytest.mark.parametrize(
    "build", [_pause_after_the_vote, _sabotage_hold], ids=["pause", "sabotage hold"]
)
def test_pass_open_windows_skips_an_eliminated_player(
    build: Callable[[], simulate.Table],
) -> None:
    """Elimination takes a player out of ``players`` but not out of an open window. The one
    human left makes the window wait for a person, and the eliminated one is listed first."""
    table = build()
    table.state = table.state.clone()
    elimination.eliminate(table.state, table.registry, "p2")
    window = table.state.held_play or table.state.reaction_pause
    assert window is not None and "p2" not in table.state.players
    assert [pid for pid in window.eligible if pid not in window.passed] == ["p2", "p3"]
    assert reaction_window.ends_at(table.state, window) is None

    assert simulate.pass_open_windows(table)

    assert table.state.reaction_pause is None and table.state.held_play is None


# --- T-0028: padded private dicts keep their value type; the table map follows the state -----


def test_a_padded_private_dict_keeps_its_value_type(mid_game: simulate.Table) -> None:
    """``_pad_private`` wrote the neutral string into ``revealed_secrets`` - a dict of LISTS
    (T-0028), so every worker's determinized state failed the JSON round-trip."""
    ctx = mid_game.context()
    state = mid_game.state.clone()
    viewer = state.seating_order[0]
    other = next(pid for pid in state.players if pid != viewer)
    state.players[other].private.revealed_secrets = {"enemy": ["s1"]}
    observation = observe(state, ctx, viewer)
    counts = observation.view.players[other].hidden_card_counts
    assert counts["revealed_secrets"] == 1

    filled = simulate.determinize(observation, ctx, random.Random(5))

    revealed = filled.players[other].private.revealed_secrets
    assert len(revealed) == 1  # the observable size is kept
    assert all(isinstance(objectives, list) for objectives in revealed.values())
    GameState.model_validate(filled.model_dump(mode="json"))  # a "" here was a ValidationError


def test_table_map_follows_the_state(mid_game: simulate.Table) -> None:
    """T-0028: the arena/playout grid is re-synchronised after every move, like the server's
    ``current_grid`` - otherwise the simulation moved on the map of the first step."""
    table = simulate.Table(
        state=mid_game.state.clone(),
        grid=mid_game.grid.copy(),
        registry=mid_game.registry,
        now=mid_game.now,
    )
    position = next(
        pos for pos in sorted(table.state.systems)
        if "GAMMA" not in table.grid.wormhole_positions("GAMMA")
    )
    state = table.state.clone()
    state.systems[position].wormhole_tokens = ["GAMMA"]
    table.state = state
    pid, legal = table.seats_to_move()[0]

    table.apply(legal[0])

    assert position in table.grid.wormhole_positions("GAMMA")


def test_the_bound_grid_is_a_copy_not_the_state_cache() -> None:
    """T-0028: ``cabal._grid`` syncs a Dimensional Tear onto the grid it is handed; the shared
    map cache must not change under the catalog and HTTP paths."""
    bot_table = BotTable(StaticDataRegistry(), FOUR, seed=_SEED)
    app_grid = bot_table.app.state.ctx.current_grid
    first = board_graph.bound_grid()
    second = board_graph.bound_grid()
    assert first is not None and second is not None and app_grid is not None
    assert first is not second and first is not app_grid  # a copy per call, not the cache
    position = next(pos for pos in sorted(first.positions) if not first.anomalies_at(pos))

    first.sync_extra_anomalies({position: {"GRAVITY_RIFT"}})

    assert "GRAVITY_RIFT" not in bot_table.app.state.ctx.current_grid.anomalies_at(position)

