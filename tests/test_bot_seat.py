"""Seat autonomy (RULES.md 65.9): the engine asks an autonomous BOT seat, and nothing changes off.

Two contracts:

* ``core.bot_seat.engine_decides`` is the ONE condition every core rule uses. With autonomy off
  every listed place answers exactly as before (a passive bot); with it on ``core`` asks.
* ``ControlType.BOT`` is read in ``core/`` only in an explicit allowlist of modules (the one
  decision point plus the two places that deliberately keep deciding for a bot).

The full-game test drives an all-autonomous table through ``engine.simulate.Table`` and checks it
does not stall - the passive ``first`` policy passes its reaction windows at once.
"""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from src import config as project_config
from src.core import (
    asks,
    bot_seat,
    cooperative,
    economy,
    epilogue,
    game_setup,
    new_game,
    reaction_window,
    rules_hooks,
    transaction,
    transaction_table,
)
from src.core.game_state import ControlType, GameState, Phase, PlayerState, TransactionTable
from src.core.hex_grid import HexGrid
from src.core.new_game import NewGameOptions
from src.core.registry import StaticDataRegistry
from src.core.rules_hooks import HookKind, HookSource
from src.core.transaction import TransactionSide
from src.engine import simulate
from src.engine.actions import Action, EngineContext, apply_and_settle
from src.engine.legal import legal_actions
from src.engine.observation import observe

BOT = ControlType.BOT
HUMAN = ControlType.HUMAN


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _player(pid: str, control: ControlType, autonomy: bool = False) -> PlayerState:
    return PlayerState(player_id=pid, control_type=control, bot_autonomy=autonomy)


def _table_state(*players: PlayerState) -> GameState:
    return GameState(
        players={p.player_id: p for p in players},
        seating_order=[p.player_id for p in players],
        round_number=1,
        phase=Phase.ACTION,
        active_player_id=players[0].player_id if players else None,
    )


# --- The one condition -------------------------------------------------------------------------


def test_engine_decides_only_for_a_passive_bot() -> None:
    assert bot_seat.engine_decides(None) is False
    assert bot_seat.engine_decides(_player("p1", HUMAN)) is False
    assert bot_seat.engine_decides(_player("p1", BOT)) is True
    assert bot_seat.engine_decides(_player("p1", BOT, autonomy=True)) is False

    assert bot_seat.autonomous(_player("p1", HUMAN)) is False
    assert bot_seat.autonomous(_player("p1", BOT)) is False
    assert bot_seat.autonomous(_player("p1", BOT, autonomy=True)) is True

    # ``is_bot_seat`` (T-0903): a BOT seat either way - Undo crosses both kinds of bot moves.
    assert bot_seat.is_bot_seat(None) is False
    assert bot_seat.is_bot_seat(_player("p1", HUMAN)) is False
    assert bot_seat.is_bot_seat(_player("p1", BOT)) is True
    assert bot_seat.is_bot_seat(_player("p1", BOT, autonomy=True)) is True


# --- Setup: the starting secret objective ------------------------------------------------------


def _game(registry: StaticDataRegistry, autonomy: bool) -> GameState:
    import random

    from src.api.schemas import NewGamePlayer

    seats = [
        NewGamePlayer(faction_id=faction, control_type="BOT", difficulty="EASY")
        for faction in ("sol", "letnev", "hacan")
    ]
    state, _grid = new_game.create_game(
        registry, NewGameOptions(players=seats, bot_autonomy=autonomy), random.Random(11)
    )
    return state


def test_setup_secret_is_drawn_for_a_passive_bot_only(registry: StaticDataRegistry) -> None:
    passive = _game(registry, autonomy=False)
    # Every passive bot is ready at creation: home defaults + random secret + auto finish.
    assert passive.setup is None
    assert all(len(p.private.secret_objectives) == 1 for p in passive.players.values())
    ctx = EngineContext(registry=registry, grid=HexGrid.from_placements([]))
    passive_offered = legal_actions(observe(passive, ctx, passive.seating_order[0]), ctx)
    assert not any(a.kind == "setup_secret" for a in passive_offered)  # setup over

    autonomous = _game(registry, autonomy=True)
    assert autonomous.setup is not None
    assert autonomous.setup.secrets_chosen == []
    assert game_setup.pending_choosers(autonomous) == list(autonomous.seating_order)
    assert game_setup.current_chooser(autonomous) == autonomous.seating_order[0]
    assert all(p.bot_autonomy for p in autonomous.players.values())
    # The autonomous seat is asked exactly like a person: its own two candidates + home setup.
    pid = autonomous.seating_order[0]
    offered = legal_actions(observe(autonomous, ctx, pid), ctx)
    assert [a.kind for a in offered] == ["setup_secret", "setup_secret", "setup_home"]


# --- Reaction windows -------------------------------------------------------------------------


def test_reaction_window_is_not_passed_for_being_a_bot_when_autonomous(
    registry: StaticDataRegistry,
) -> None:
    state = _game(registry, autonomy=True)
    pid = state.seating_order[0]
    assert reaction_window.skips_automatically(state, pid) is False
    # Nothing playable in hand: the engine still passes at once (no window held open for nothing).
    assert reaction_window.auto_passers(state, registry, [pid]) == [pid]

    state.players[pid].bot_autonomy = False
    assert reaction_window.skips_automatically(state, pid) is True
    assert reaction_window.auto_passers(state, registry, [pid]) == [pid]


# --- Transaction table ------------------------------------------------------------------------


def test_table_ready_is_decided_by_the_engine_only_for_a_passive_bot() -> None:
    grid = HexGrid.from_placements([])
    passive = _table_state(_player("p1", HUMAN), _player("p2", BOT))
    passive = transaction_table.open_table(passive, "p1", "p2")

    # The passive partner answers at once; on an empty table two Readies would execute and
    # ``core`` refuses an empty exchange - the engine tried to decide for the seat.
    with pytest.raises(ValueError, match="empty"):
        transaction_table.set_ready(passive, grid, "p1", "p2", True)

    asked = _table_state(_player("p1", HUMAN), _player("p2", BOT, autonomy=True))
    asked = transaction_table.open_table(asked, "p1", "p2")
    after = transaction_table.set_ready(asked, grid, "p1", "p2", True)
    table = transaction_table.find_table(after, "p1", "p2")
    assert table is not None
    assert table.ready == ["p1"]  # waiting for the autonomous seat's own answer


# --- Cooperative boosts -----------------------------------------------------------------------


def test_passive_bot_side_drops_requested_components_it_lacks(
    registry: StaticDataRegistry,
) -> None:
    """T-0864: a passive bot cleans an impossible side through the shared core helper."""
    rules_hooks.bind_registry(registry)
    grid = HexGrid.from_placements([])
    state = _table_state(_player("p1", HUMAN), _player("p2", BOT))
    state.players["p1"].trade_goods = 2
    transaction.grant_pair(state, "p1", "p2")  # no board needed in this unit test
    state.transaction_tables = [
        TransactionTable(
            opener="p1",
            partner="p2",
            sides={
                "p1": TransactionSide(trade_goods=1).to_dict(),
                "p2": TransactionSide(
                    promissory_note="blue_ps",
                    action_cards=("spy",),
                    secret_objectives=("t1",),
                    relic_fragments=("crf1",),
                    relics=("emelpar",),
                    captured_units=("fighter",),
                    planets=("mr>jord",),
                ).to_dict(),
            },
        )
    ]
    # First human Ready: the passive bot's impossible side is dropped and both Ready clear.
    after = transaction_table.set_ready(state, grid, "p1", "p2", True)
    table = transaction_table.find_table(after, "p1", "p2")
    assert table is not None and table.ready == []
    assert transaction_table.side_of(table, "p2").is_empty()
    # Second human Ready completes the ordinary trade instead of withdrawing Ready forever.
    done = transaction_table.set_ready(after, grid, "p1", "p2", True)
    assert done.transaction_tables == []
    assert done.players["p2"].trade_goods == 1


def test_watching_is_never_on_for_a_passive_bot() -> None:
    passive = _table_state(_player("p1", BOT))
    passive = cooperative.set_watch(passive, "p1", "turn")
    assert cooperative.watching(passive, "p1") is False

    asked = _table_state(_player("p1", BOT, autonomy=True))
    asked = cooperative.set_watch(asked, "p1", "turn")
    assert cooperative.watching(asked, "p1") is True


def test_boost_request_asks_an_autonomous_owner_instead_of_accepting(
    registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    row = {
        "id": "bo1", "owner": "p2", "source": "leaders:x", "name": "X", "text": "",
        "kind": "leader", "mode": "ask", "price": None, "free": False,
        "payable": False, "pending": None,
    }
    monkeypatch.setattr(cooperative, "_find", lambda *args, **kwargs: row)
    grid = HexGrid.from_placements([])

    passive = _table_state(_player("p1", HUMAN), _player("p2", BOT))
    with pytest.raises(ValueError, match="declines"):
        cooperative.request(
            passive, registry=registry, grid=grid, requester="p1", boost_id="bo1", now=0.0
        )

    asked = _table_state(_player("p1", HUMAN), _player("p2", BOT, autonomy=True))
    after = cooperative.request(
        asked, registry=registry, grid=grid, requester="p1", boost_id="bo1", now=0.0
    )
    deals = cooperative.deals(after)
    assert len(deals) == 1
    offer, deal = deals[0]
    assert offer.player_id == "p2"  # the autonomous owner is asked
    assert deal["accepted"] is False


def test_commodity_lending_is_offered_only_to_an_autonomous_seat(
    registry: StaticDataRegistry,
) -> None:
    sol = HookSource(rules_hooks.SOURCE_FACTION, "sol")
    passive = _table_state(_player("p1", BOT))
    passive.players["p1"].faction = "sol"  # the registered hook's source must be owned
    passive.players["p1"].commodities = 2
    autonomous = _table_state(_player("p1", BOT, autonomy=True))
    autonomous.players["p1"].faction = "sol"
    autonomous.players["p1"].commodities = 2

    with rules_hooks.temporary_hooks():
        rules_hooks.register(
            rules_hooks.POINT_PAYMENT_COMMODITIES_AS_TG, sol, HookKind.PERMIT
        )(lambda _s, _p, _c: True)
        assert economy.lendable_commodities(passive, "p1") == 0
        assert economy.lendable_commodities(autonomous, "p1") == 2


# --- Epilogue ---------------------------------------------------------------------------------


def test_epilogue_vote_is_cast_for_a_passive_bot_only() -> None:
    passive = _table_state(_player("p1", HUMAN), _player("p2", BOT), _player("p3", BOT))
    passive.winner_id = "p1"
    passive = epilogue.open_vote(passive)
    assert passive.epilogue is not None
    assert sorted(passive.epilogue.votes) == ["p2", "p3"]

    asked = _table_state(
        _player("p1", HUMAN), _player("p2", BOT, autonomy=True), _player("p3", BOT)
    )
    asked.winner_id = "p1"
    asked = epilogue.open_vote(asked)
    assert asked.epilogue is not None
    assert set(asked.epilogue.votes) == {"p3"}  # p2 is asked, not decided for
    assert asked.epilogue.result is None

    asked = epilogue.cast_vote(asked, "p2", epilogue.HONORABLE)
    assert asked.epilogue is not None
    assert set(asked.epilogue.votes) == {"p2", "p3"}
    assert asked.epilogue.result is not None


# --- Engine side: the autonomous seat gets the questions ---------------------------------------


def test_legal_actions_ask_an_autonomous_seat_about_its_epilogue_vote() -> None:
    state = _table_state(
        _player("p1", HUMAN), _player("p2", BOT, autonomy=True)
    )
    state.winner_id = "p1"
    ctx = EngineContext(registry=StaticDataRegistry(), grid=HexGrid.from_placements([]))
    candidates = legal_actions(observe(state, ctx, "p2"), ctx)
    assert [a.kind for a in candidates][:2] == ["epilogue_vote", "epilogue_vote"]

    state.players["p2"].bot_autonomy = False
    assert legal_actions(observe(state, ctx, "p2"), ctx) == []


# --- Guard: where core may read ControlType.BOT -----------------------------------------------

_BOT_ALLOWED = frozenset(
    {
        "core/bot_seat.py",  # the ONE decision point (RULES.md 65.9)
        # Deliberately unchanged: a bot needs neither of these (a person's auto-assignment is a
        # UI convenience, AFK strikes only time out a human seat).
        "core/combat_auto_assign.py",
        "core/reaction_prefs.py",
    }
)


def test_core_reads_bot_control_only_in_the_allowlist() -> None:
    root = project_config.PROJECT_ROOT / "src"
    offenders: dict[str, int] = {}
    for path in sorted((root / "core").rglob("*.py")):
        text = path.read_text(encoding="utf-8")
        if "ControlType.BOT" not in text:
            continue
        relative = path.relative_to(root).as_posix()
        if relative not in _BOT_ALLOWED:
            offenders[relative] = text.count("ControlType.BOT")
    assert offenders == {}  # use core.bot_seat.engine_decides instead


# --- Round-scoped request record (RULES.md 65.9) -----------------------------------------------


def test_driver_bounds_a_simulated_human_seat_ask_too() -> None:
    """The fuzz driver also plays HUMAN seats; like a bot, it must not repeat a free ask.

    Rules allow a person to ask forever, and the generator deliberately never filters people; the
    driver's simulated person is bounded by ``core.asks`` so a random game does not spend its step
    budget asking the same question (fuzz mixed seed 6).
    """
    from src.engine import actions_components as cmp
    from src.engine.legal_social import recorded_ask
    from tests.engine.driver import without_repeated_asks

    table, titans = _titans_table()
    table.state.setup = None
    table.state.phase = Phase.ACTION
    table.state.active_player_id = titans
    table.state.players[titans].control_type = ControlType.HUMAN
    ctx = table.context()
    offered = [
        a for a in legal_actions(observe(table.state, ctx, titans), ctx)
        if isinstance(a, cmp.FactionComponentPlay) and a.component_id == "titansbt"
    ]
    assert offered
    table.apply(offered[0])
    ask = offered[0]
    assert recorded_ask(table.state, titans, ask)
    assert without_repeated_asks(table.state, titans, [ask]) == []
    # A different request family is untouched.
    assert without_repeated_asks(table.state, titans, [a for a in offered[1:]]) == offered[1:]


def test_ask_record_is_round_scoped_and_survives_json() -> None:
    state = _table_state(_player("p1", BOT, autonomy=True), _player("p2", BOT))
    asks.record(state, "p1", asks.TABLE_OPEN, target="p2", subject="p2")
    assert asks.recorded(state, "p1", asks.TABLE_OPEN, target="p2") is True
    assert asks.recorded(state, "p1", asks.TABLE_OPEN, subject="p2") is True
    assert asks.recorded(state, "p2", asks.TABLE_OPEN, target="p2") is False

    restored = GameState.model_validate(state.model_dump(mode="json"))
    assert restored.asks == state.asks
    assert asks.recorded(restored, "p1", asks.TABLE_OPEN, target="p2") is True

    # A record belongs to its round: next round it no longer bounds the generator, and the
    # start-of-round settle drops it.
    restored.round_number = 2
    assert asks.recorded(restored, "p1", asks.TABLE_OPEN, target="p2") is False
    asks.clear_round(restored)
    assert restored.asks == []


def _action_game(registry: StaticDataRegistry, autonomy: bool = True) -> GameState:
    """A deal-ready action phase: no setup, p1 active, two seats trading."""

    state = _game(registry, autonomy=autonomy)
    state.setup = None
    state.phase = Phase.ACTION
    state.active_player_id = "p1"
    return state


def test_a_table_is_proposed_to_the_same_partner_once_per_round(
    registry: StaticDataRegistry,
) -> None:
    state = _action_game(registry)
    state.players["p1"].commodities = 2
    state.players["p2"].commodities = 2
    transaction.grant_pair(state, "p1", "p2")  # a granted transaction, no neighbours needed
    table = simulate.Table(state=state, grid=HexGrid.from_placements([]), registry=registry)
    ctx = table.context()

    def kinds(pid: str) -> list[str]:
        return [a.kind for a in legal_actions(observe(table.state, ctx, pid), ctx)]

    opened = [
        a for a in legal_actions(observe(table.state, ctx, "p1"), ctx)
        if a.kind == "table_open" and a.partner_id == "p2"
    ]
    assert opened  # something to offer: commodities for commodities
    table.apply(opened[0])
    assert asks.recorded(table.state, "p1", asks.TABLE_OPEN, target="p2") is True

    table.state = transaction_table.close_table(table.state, "p1", "p2")  # closed, nothing made
    assert not [
        a for a in legal_actions(observe(table.state, ctx, "p1"), ctx)
        if a.kind == "table_open" and a.partner_id == "p2"
    ], "a partner already asked this round is not asked again"
    assert "table_open" not in kinds("p1")

    # A new round lifts the limit (the start-of-round settle also drops old records).
    table.state.round_number += 1
    again = [
        a for a in legal_actions(observe(table.state, ctx, "p1"), ctx)
        if a.kind == "table_open" and a.partner_id == "p2"
    ]
    assert again


def _table_actions(table: simulate.Table, pid: str) -> list[Action]:
    ctx = table.context()
    return [
        a for a in legal_actions(observe(table.state, ctx, pid), ctx)
        if a.kind.startswith("table_")
    ]


def test_partner_ready_on_an_empty_side_is_never_a_free_gift(
    registry: StaticDataRegistry,
) -> None:
    state = _action_game(registry)
    state.players["p1"].commodities = 2
    state.transaction_tables = [
        TransactionTable(
            opener="p1", partner="p2",
            sides={"p1": TransactionSide(commodities=2).to_dict()},
            ready=["p2"],  # the partner readied without putting anything on the table
        )
    ]
    table = simulate.Table(state=state, grid=HexGrid.from_placements([]), registry=registry)

    candidates = _table_actions(table, "p1")
    assert candidates and candidates[0].kind == "table_close"  # giving more than getting

    after = apply_and_settle(table.state, table.context(), candidates[0])
    assert after.transaction_tables == []
    assert after.players["p1"].commodities == 2  # nothing was transferred
    assert after.players["p2"].commodities == 0


def test_two_autonomous_seats_complete_a_fair_commodity_swap(
    registry: StaticDataRegistry,
) -> None:
    state = _action_game(registry)
    state.players["p1"].commodities = 2
    state.players["p2"].commodities = 2
    transaction.grant_pair(state, "p1", "p2")  # a granted transaction, no neighbours needed
    table = simulate.Table(state=state, grid=HexGrid.from_placements([]), registry=registry)

    def play(pid: str) -> str:
        candidates = _table_actions(table, pid)
        assert candidates, f"{pid} has no table decision"
        action = candidates[0]
        table.apply(action)
        return action.kind

    # Both sides are built from the generated candidates alone (defaults of each seat).
    assert play("p1") == "table_open"
    assert play("p1") == "table_side"  # the opener fills its own table (2 commodities)
    assert play("p2") == "table_side"  # the responder counters with 2 commodities
    assert play("p1") == "table_ready"
    assert play("p2") == "table_ready"  # both ready: the exchange happens

    assert table.state.transaction_tables == []
    for pid in ("p1", "p2"):
        assert table.state.players[pid].commodities == 0
        assert table.state.players[pid].trade_goods == 2  # received commodities arrive as TG


def test_a_gift_opened_by_a_person_is_accepted(registry: StaticDataRegistry) -> None:
    state = _action_game(registry)
    state.players["p1"].control_type = HUMAN  # a person opened the table
    state.players["p1"].bot_autonomy = False
    state.players["p1"].trade_goods = 2
    state.players["p2"].trade_goods = 0
    state.players["p2"].commodities = 0  # nothing to counter with: the gift is simply taken
    transaction.grant_pair(state, "p1", "p2")
    state.active_player_id = "p1"
    state.transaction_tables = [
        TransactionTable(
            opener="p1", partner="p2",
            sides={"p1": TransactionSide(trade_goods=2).to_dict()},
            ready=["p1"],
        )
    ]
    table = simulate.Table(state=state, grid=HexGrid.from_placements([]), registry=registry)

    candidates = _table_actions(table, "p2")
    assert candidates and candidates[0].kind == "table_ready"  # judgement: a net gift

    table.apply(candidates[0])
    assert table.state.transaction_tables == []
    assert table.state.players["p2"].trade_goods == 2


def _titans_table(seed: int = 1) -> tuple[simulate.Table, str]:
    """A game with the Titans holding Slumberstate Computing and a planet to ask about."""
    import random

    from src.api.schemas import NewGamePlayer

    registry = StaticDataRegistry()
    seats = [
        NewGamePlayer(faction_id=faction, control_type="BOT", difficulty="EASY")
        for faction in ("titans", "sol", "hacan", "jolnar")
    ]
    state, grid = new_game.create_game(
        registry,
        NewGameOptions(players=seats, random_map=True, bot_autonomy=True),
        random.Random(seed),
    )
    state.rng_seed = seed
    titans = next(pid for pid, p in state.players.items() if p.faction == "titans")
    state.players[titans].breakthrough_unlocked = True
    return simulate.Table(state=state, grid=grid, registry=registry), titans


def test_free_window_ask_is_offered_once_per_round() -> None:
    """Slumberstate Computing: ask a planet's controller, get refused, don't ask again."""
    from src.engine import actions_components as cmp

    table, titans = _titans_table()
    # A clean action phase (the full-game test below plays the real setup).
    table.state.setup = None
    table.state.phase = Phase.ACTION
    table.state.active_player_id = titans
    ctx = table.context()

    def slumber(pid: str) -> list[cmp.FactionComponentPlay]:
        return [
            a for a in legal_actions(observe(table.state, ctx, pid), ctx)
            if isinstance(a, cmp.FactionComponentPlay) and a.component_id == "titansbt"
        ]

    offered = slumber(titans)
    assert offered, "the breakthrough window use must be offered"
    table.apply(offered[0])
    record = asks.recorded(
        table.state, titans, asks.FACTION_COMPONENT, subject="breakthroughs:titansbt"
    )
    assert record

    # The planet's controller refuses; the ask must not come back for the rest of the round.
    window = table.state.pending_window
    assert window is not None and window.current_responder is not None
    responder = window.current_responder
    refuse = [
        a for a in legal_actions(observe(table.state, ctx, responder), ctx)
        if a.kind == "offer_accept" and a.params.get("answer") == "refuse"
    ]
    table.apply(refuse[0])

    def planet_owner(planet: str) -> str | None:
        for system in table.state.systems.values():
            owner = system.planet_owners.get(planet)
            if owner:
                return owner
        return None

    remaining = slumber(titans)
    # The round record is per ASKED PLAYER (the planet's controller), so this controller is not
    # asked again, while planets of the other players are still fair game (RULES.md 65.9).
    assert remaining
    assert not any(planet_owner(a.params.get("planet", "")) == responder for a in remaining)

    table.state.round_number += 1  # a new round starts
    assert any(planet_owner(a.params.get("planet", "")) == responder for a in slumber(titans))


def test_all_random_autonomous_titans_game_does_not_stall() -> None:
    """The worst case that used to loop: the Slumberstate ask is always taken when offered."""
    import random

    from src.engine import actions_components as cmp

    table, _titans = _titans_table(seed=5)
    rng = random.Random(5)

    def policy(_pid: str, legal: Sequence[Action]) -> list[Action]:
        slumber = [
            a for a in legal
            if isinstance(a, cmp.FactionComponentPlay) and a.component_id == "titansbt"
        ]
        rest = [a for a in legal if a not in slumber]
        rng.shuffle(rest)
        return [*slumber, *rest]

    steps = simulate.playout(
        table, policy, max_steps=1200,
        stop=lambda s: s.round_number >= 3 or s.winner_id is not None,
    )

    assert steps > 0
    assert table.state.round_number >= 3 or table.state.winner_id is not None, (
        f"stalled at round {table.state.round_number}, phase {table.state.phase}, "
        f"active {table.state.active_player_id}, window {table.state.pending_window}"
    )


# --- Full game --------------------------------------------------------------------------------


def test_all_autonomous_bots_play_three_rounds_without_stalling() -> None:
    import random

    from src.api.schemas import NewGamePlayer

    registry = StaticDataRegistry()
    seats = [
        NewGamePlayer(faction_id=faction, control_type="BOT", difficulty="EASY")
        for faction in ("sol", "letnev", "hacan", "jolnar")
    ]
    state, grid = new_game.create_game(
        registry,
        NewGameOptions(players=seats, random_map=True, bot_autonomy=True),
        random.Random(5),
    )
    state.rng_seed = 5
    table = simulate.Table(state=state, grid=grid, registry=registry)

    steps = simulate.playout(
        table,
        lambda _pid, legal: legal[:1],
        max_steps=6000,
        stop=lambda s: s.round_number >= 3 or s.winner_id is not None,
    )

    assert steps > 0
    assert table.state.round_number >= 3 or table.state.winner_id is not None, (
        f"stalled at round {table.state.round_number}, phase {table.state.phase}, "
        f"active {table.state.active_player_id}, window {table.state.pending_window}, "
        f"held {table.state.held_play}, pause {table.state.reaction_pause}"
    )
