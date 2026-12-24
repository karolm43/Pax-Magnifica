"""PAX exploration cards (Black Spectrum): every point of
``docs/rules_pax/C_exploration_cards.md`` proven on the PAX content set (T-0373).

One test per in-force point, through the real ``core.exploration`` /
``core.production`` paths with ``variants.PAX``: the official handlers of the
replaced cards (Abandoned Warehouses aw1-aw4, Demilitarized Zone dmz,
Freelancers frln1-frln3) must never serve a PAX card (R67 §67.8).
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from src.core import damage, exploration, invasion, production, rules_hooks, variants
from src.core.game_state import (
    ExplorationState,
    ExploreCurrent,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import HexGrid
from src.core.hooks.factions import xxcha
from src.core.registry import StaticDataRegistry
from tests.test_exploration import _choice_card_id
from tests.test_pax_ruling_coverage import pax_ruling

_TILE = "107"
_CULT = "tiamat"  # cultural, 1 resource / 2 influence
_IND = "hercalor"  # industrial
_DUAL = "lazulrex"  # industrial + cultural
_PLAIN = "abaddon"  # cultural only
_STATION = "loststation"  # a space station, not a planet


@pytest.fixture(scope="module")
def pax() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


@pytest.fixture(autouse=True)
def _bound(pax: StaticDataRegistry) -> Iterator[None]:
    previous = rules_hooks.bound_registry()
    rules_hooks.bind_registry(pax)
    yield
    rules_hooks.bind_registry(previous)


def _grid() -> HexGrid:
    grid = HexGrid()
    grid.place_system("000", _TILE, anomalies=set())
    grid.build_edges()
    return grid


def _state(
    space: dict[str, int] | None = None,
    planets: dict[str, dict[str, dict[str, int]]] | None = None,
) -> GameState:
    """Active p1 in INVASION on tile 107 (tiamat + hercalor); ``planets`` keyed by owner."""
    system = SystemState(position="000", system_id=_TILE)
    if space:
        system.space_units["p1"] = dict(space)
    for planet, by_owner in (planets or {}).items():
        system.planet_units[planet] = {
            owner: dict(units) for owner, units in by_owner.items()
        }
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.INVASION,
        seating_order=["p1", "p2"],
        players={pid: PlayerState(player_id=pid, color=pid) for pid in ("p1", "p2")},
        systems={"000": system},
        rng_seed=7,
    )


def _with_card(
    state: GameState, registry: StaticDataRegistry, card_id: str, planet: str
) -> GameState:
    """State with ``card_id`` revealed for ``planet`` (its deck already seeded, card drawn)."""
    deck = (exploration.card_def(registry, card_id).type or "").lower()
    new_state = state.clone()
    exploration.seed_deck(new_state, registry, deck)
    new_state.decks.exploration_deck[deck].remove(card_id)
    new_state.exploration = ExplorationState(
        player_id="p1",
        position="000",
        current=ExploreCurrent(planet=planet, deck=deck, card_id=card_id),
    )
    return new_state


def _control(state: GameState, planet: str, owner: str = "p1") -> None:
    state.systems["000"].planet_owners[planet] = owner
    controlled = state.players[owner].controlled_planets
    if planet not in controlled:
        controlled.append(planet)


def _count(state: GameState, position: str, zone: str, owner: str, base_type: str) -> int:
    system = state.systems[position]
    units = (
        system.space_units.get(owner, {})
        if zone == "space"
        else system.planet_units.get(zone, {}).get(owner, {})
    )
    return units.get(base_type, 0)


# ---------------------------------------------------------------------------------- general


@pax_ruling("C_exploration_cards/exploration-cards/1")
def test_replaced_cards_resolve_with_pax_text_only(pax: StaticDataRegistry) -> None:
    """Each replaced card runs its PAX handler, never the official one of the same name."""
    # Abandoned Warehouses (all 4 copies): PAX gain-1-TG-then-industrial, no official
    # "gain 2 commodities / skip" options.
    for card_id in ("aw1", "aw2", "aw3", "aw4"):
        assert pax.variant_replaced[f"explores:{card_id}"] == "black_spectrum"
        card_text = exploration.card_def(pax, card_id).texts.get("text") or ""
        assert "convert 1 of your commodities" in card_text
        state = _state()
        _control(state, _IND)
        state.players["p1"].commodity_value = 4
        state = _with_card(state, pax, card_id, _IND)
        options = {o.id for o in exploration.options_for(state, pax)}
        assert options == {"resolve", "convert"}
        done = exploration.resolve(state, pax, "resolve")
        assert done.players["p1"].trade_goods == 1  # the official card gains no trade good
        assert done.players["p1"].commodities == 1  # 1 industrial planet controlled

    # Freelancers (all 3 copies): the PAX grant carries the -1 cost the official card lacks.
    for card_id in ("frln1", "frln2", "frln3"):
        assert pax.variant_replaced[f"explores:{card_id}"] == "black_spectrum"
        assert "cost reduced by 1" in (exploration.card_def(pax, card_id).texts.get("text") or "")
        state = _with_card(_state(), pax, card_id, _CULT)
        done = exploration.resolve(state, pax, "produce")
        grant = done.production_grant
        assert grant is not None and grant.cost_delta == -1.0

    # Demilitarized Zone: units move to another controlled planet (the official card instead
    # returns structures and sends ground forces to orbit).
    assert pax.variant_replaced["explores:dmz"] == "black_spectrum"
    assert "another planet you control" in (
        exploration.card_def(pax, "dmz").texts.get("text") or ""
    )
    state = _state(planets={_CULT: {"p1": {"infantry": 1, "pds": 1}}})
    _control(state, _IND)
    state = _with_card(state, pax, "dmz", _CULT)
    done = exploration.resolve(state, pax, "attach", param=_IND)
    assert _count(done, "000", _IND, "p1", "pds") == 1  # the structure travelled, not removed


@pax_ruling("C_exploration_cards/exploration-cards/2")
def test_instant_card_goes_to_discard_even_when_it_changes_nothing(
    pax: StaticDataRegistry,
) -> None:
    """A non-fragment, non-attachment card ends in its deck's discard pile after resolving."""
    # Freelancers declined: nothing produced, nothing gained - still discarded.
    skipped = exploration.resolve(_with_card(_state(), pax, "frln1", _CULT), pax, "skip")
    assert skipped.production_grant is None
    assert skipped.decks.exploration_discard["cultural"] == ["frln1"]
    assert skipped.exploration_outcomes[-1]["fate"] == "discarded"  # T-0906: self-finished
    assert "frln1" not in str(skipped.planet_attachments.values())

    # Abandoned Warehouses at the commodity cap (the industrial gain is 0): still discarded.
    state = _state()
    _control(state, _IND)
    state.players["p1"].commodity_value = 2
    state.players["p1"].commodities = 2
    done = exploration.resolve(_with_card(state, pax, "aw1", _IND), pax, "resolve")
    assert done.players["p1"].commodities == 2
    assert done.decks.exploration_discard["industrial"] == ["aw1"]
    assert done.exploration_outcomes[-1]["fate"] == "discarded"


# -------------------------------------------------------------------------- Abandoned Warehouses


@pax_ruling("C_exploration_cards/abandoned-warehouses/1")
def test_warehouse_gain_stops_at_the_commodity_value(pax: StaticDataRegistry) -> None:
    """A player cannot hold more commodities than their commodity value."""
    state = _state()
    _control(state, _IND)
    _control(state, _DUAL)  # 2 industrial planets: without the cap this would gain 2
    player = state.players["p1"]
    player.commodity_value, player.commodities = 3, 2
    done = exploration.resolve(_with_card(state, pax, "aw1", _IND), pax, "resolve")
    assert done.players["p1"].commodities == 3  # stopped at the value, not 4
    assert done.players["p1"].trade_goods == 1


@pax_ruling("C_exploration_cards/abandoned-warehouses/2")
def test_warehouse_trade_good_and_conversion_come_before_the_industrial_gain(
    pax: StaticDataRegistry,
) -> None:
    """TG + optional conversion first, industrial planets counted after: a converted
    commodity leaves room the later gain refills (at a full commodity hold)."""
    state = _state()
    _control(state, _IND)
    _control(state, _DUAL)  # 2 industrial planets
    state.players["p1"].commodity_value = 2
    state.players["p1"].commodities = 2  # at the cap before the card

    plain = exploration.resolve(
        _with_card(state.clone(), pax, "aw1", _IND), pax, "resolve"
    )
    assert (plain.players["p1"].commodities, plain.players["p1"].trade_goods) == (2, 1)

    converted = exploration.resolve(
        _with_card(state.clone(), pax, "aw1", _IND), pax, "convert"
    )
    # Convert first (2 -> 1 commodity, TG +2 total), then +2 industrial capped at 2: the
    # converted slot is refilled. Industrial-first would end at 1 commodity.
    assert (converted.players["p1"].commodities, converted.players["p1"].trade_goods) == (2, 2)
    assert "converted 1 commodity" in converted.exploration_outcomes[-1]["summary"]


@pax_ruling("C_exploration_cards/abandoned-warehouses/3")
def test_warehouse_counts_the_industrial_trait_from_planet_or_attachment(
    pax: StaticDataRegistry,
) -> None:
    """Every controlled industrial-trait planet counts, native trait or from an attachment."""
    state = _state()
    _control(state, _IND)  # industrial by itself
    _control(state, _CULT)  # cultural by itself
    _control(state, _PLAIN)  # cultural, no attachment
    _control(state, _DUAL, owner="p2")  # industrial, but another player's
    state.players["p1"].commodity_value = 9
    bare = exploration.resolve(_with_card(state.clone(), pax, "aw1", _IND), pax, "resolve")
    assert bare.players["p1"].commodities == 1  # only hercalor

    state.planet_attachments = {_CULT: ["terraform"]}  # it is treated as having all 3 traits
    assert "industrial" in exploration.planet_traits(pax, _CULT, state)
    with_tf = exploration.resolve(_with_card(state.clone(), pax, "aw1", _IND), pax, "resolve")
    assert with_tf.players["p1"].commodities == 2  # hercalor + tiamat via the attachment


# ---------------------------------------------------------------------------------- DMZ


@pax_ruling("C_exploration_cards/demilitarized-zone/1")
def test_peace_accords_may_take_a_demilitarized_planet(pax: StaticDataRegistry) -> None:
    """Xxcha Peace Accords may gain control of a planet with Demilitarized Zone attached."""
    mine = pax.systems["20"].planets[0]
    free = pax.systems["21"].planets[0]
    p1 = PlayerState(player_id="p1", color="green", faction="xxcha", strategic_cc=2)
    p2 = PlayerState(player_id="p2", color="blue", faction="sol", strategic_cc=2)
    p1.controlled_planets = [mine]
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={"p1": p1, "p2": p2},
        systems={
            "000": SystemState(position="000", system_id="18"),
            "101": SystemState(position="101", system_id="20", planet_owners={mine: "p1"}),
            "102": SystemState(position="102", system_id="21"),
            "104": SystemState(position="104", system_id="25"),
        },
    )
    state.planet_attachments[free] = ["dmz"]
    # The planet is explored too: a card with a choice stays open instead of attaching itself.
    state.decks.exploration_deck["industrial"] = [_choice_card_id(pax, "industrial")]
    assert ("102", free) in xxcha.peace_targets(state, "p1")
    xxcha.peace_accords(state, "p1", {"params": {"planet": f"102|{free}"}})
    assert state.systems["102"].planet_owners[free] == "p1"
    assert state.planet_attachments[free] == ["dmz"]  # the attachment stays with the planet


@pax_ruling("C_exploration_cards/demilitarized-zone/2")
def test_ground_forces_cannot_be_committed_to_a_demilitarized_planet(
    pax: StaticDataRegistry,
) -> None:
    """Ground forces cannot be committed to a planet with Demilitarized Zone attached."""

    def invasion_state(with_dmz: bool) -> GameState:
        state = _state(space={"infantry": 2})
        if with_dmz:
            state.planet_attachments = {_CULT: ["dmz"]}
        state.invasion = InvasionState(
            position="000", attacker="p1", phase=InvasionPhase.COMMIT
        )
        return state

    assert _CULT in invasion.deploy_planets(invasion_state(False), pax)  # contrast: legal without
    with_dmz = invasion_state(True)
    assert _CULT not in invasion.deploy_planets(with_dmz, pax)
    with pytest.raises(ValueError, match="Demilitarized Zone"):
        invasion.commit_ground_forces(with_dmz, pax, {_CULT: {"infantry": 1}})


@pax_ruling("C_exploration_cards/demilitarized-zone/3")
def test_dmz_removes_every_players_units_keeping_their_owner(pax: StaticDataRegistry) -> None:
    """The units of every player leave the planet, each keeping its owner on the new planet."""
    state = _state(
        planets={
            _CULT: {
                "p1": {"infantry": 2, "pds": 1},
                "p2": {"infantry": 1, "mech": 1},
            }
        }
    )
    _control(state, _IND)
    done = exploration.resolve(_with_card(state, pax, "dmz", _CULT), pax, "attach", param=_IND)
    assert done.systems["000"].planet_units.get(_CULT, {}) == {}
    assert _count(done, "000", _IND, "p1", "infantry") == 2
    assert _count(done, "000", _IND, "p1", "pds") == 1
    assert _count(done, "000", _IND, "p2", "infantry") == 1
    assert _count(done, "000", _IND, "p2", "mech") == 1


@pax_ruling("C_exploration_cards/demilitarized-zone/4")
def test_dmz_destination_is_a_controlled_non_dmz_planet_not_a_station(
    pax: StaticDataRegistry,
) -> None:
    """A moved unit goes to a planet the explorer controls - never a DMZ planet, never a
    space station (and never the explored planet itself)."""
    state = _state(planets={_CULT: {"p1": {"infantry": 1}}})
    _control(state, _IND)  # the one legal destination
    _control(state, _DUAL)  # controlled, but has a DMZ attached
    _control(state, _STATION)  # controlled, but a space station
    _control(state, _PLAIN, owner="p2")  # a planet the explorer does not control
    state.planet_attachments = {_DUAL: ["dmz"]}
    state = _with_card(state, pax, "dmz", _CULT)
    attach = next(o for o in exploration.options_for(state, pax) if o.id == "attach")
    destinations = {value for value, _label in attach.params}
    assert destinations == {_IND}  # not _CULT itself, not _DUAL (DMZ), not the station, not p2's
    with pytest.raises(ValueError, match="Choose a value"):
        exploration.resolve(state, pax, "attach", param=_DUAL)


@pax_ruling("C_exploration_cards/demilitarized-zone/5")
def test_dmz_ground_forces_may_always_go_to_space(pax: StaticDataRegistry) -> None:
    """Ground forces may always go to the space area instead of another planet."""
    # Another planet available: the space option is still offered and works.
    state = _state(space={"carrier": 1}, planets={_CULT: {"p1": {"infantry": 2, "pds": 1}}})
    _control(state, _IND)
    state = _with_card(state, pax, "dmz", _CULT)
    assert "attach_space" in {o.id for o in exploration.options_for(state, pax)}
    done = exploration.resolve(state, pax, "attach_space", param=_IND)
    assert _count(done, "000", "space", "p1", "infantry") == 2
    assert _count(done, "000", _IND, "p1", "pds") == 1

    # No other controlled planet: space is always offered (no destination needed).
    state = _state(space={"carrier": 1}, planets={_CULT: {"p1": {"infantry": 2, "pds": 1}}})
    state = _with_card(state, pax, "dmz", _CULT)
    options = {o.id: o for o in exploration.options_for(state, pax)}
    assert set(options) == {"attach_space"} and options["attach_space"].params == ()
    done = exploration.resolve(state, pax, "attach_space")
    assert done.systems["000"].planet_units.get(_CULT, {}) == {}
    assert _count(done, "000", "space", "p1", "infantry") == 2  # never stranded on the planet


@pax_ruling("C_exploration_cards/demilitarized-zone/6")
def test_dmz_structure_without_a_destination_returns_to_reinforcements(
    pax: StaticDataRegistry,
) -> None:
    """A structure cannot sit in space, so with no other planet it returns to its owner's
    reinforcements (for every owner)."""
    state = _state(
        space={"carrier": 1},
        planets={_CULT: {"p1": {"infantry": 2, "pds": 1}, "p2": {"pds": 1}}},
    )
    assert production.reinforcements_left(state, "p1", "pds") == 5
    assert production.reinforcements_left(state, "p2", "pds") == 5
    done = exploration.resolve(
        _with_card(state, pax, "dmz", _CULT), pax, "attach_space"
    )
    system = done.systems["000"]
    on_board = [
        count
        for by_owner in system.planet_units.values()
        for units in by_owner.values()
        for count in units.values()
    ]
    assert on_board == []  # the planet is empty ...
    assert not any("pds" in units for units in system.space_units.values())  # ... nor in space
    assert production.reinforcements_left(done, "p1", "pds") == 6  # back in reinforcements
    assert production.reinforcements_left(done, "p2", "pds") == 6
    assert _count(done, "000", "space", "p1", "infantry") == 2  # ground forces went to orbit


# ---------------------------------------------------------------------------------- Freelancers


@pax_ruling("C_exploration_cards/freelancers/1")
def test_freelancers_cannot_place_on_a_planet_still_waiting_for_exploration(
    pax: StaticDataRegistry,
) -> None:
    """Planets are gained and explored one at a time (in the player's chosen order), so the
    Freelancers unit cannot be placed on a planet not yet gained."""
    state = _state(planets={_CULT: {"p1": {"infantry": 1}}})
    _control(state, _CULT)
    _control(state, _IND)
    state = _with_card(state, pax, "frln1", _CULT)
    assert state.exploration is not None
    state.exploration.queue = [_IND]  # second planet still waiting for its exploration
    opened = exploration.resolve(state, pax, "produce")
    zones = production.allowed_ground_zones(opened, pax, "p1", "000")
    assert _CULT in zones and _IND not in zones


@pax_ruling("C_exploration_cards/freelancers/2")
def test_freelancers_with_empty_reinforcements_takes_a_unit_from_the_board(
    pax: StaticDataRegistry,
) -> None:
    """With no unit of that type left in reinforcements, the player may take one from a
    system holding no command token of theirs and place it undamaged."""
    state = _state(planets={_CULT: {"p1": {"infantry": 1}}})
    _control(state, _CULT)
    far = SystemState(position="101", system_id="19")
    far.planet_units = {"wellon": {"p1": {"mech": 4}}}  # the whole mech cap is deployed there
    state.systems["101"] = far
    damage.set_damaged(far, "wellon", "p1", "mech", 4)
    opened = exploration.resolve(_with_card(state, pax, "frln1", _CULT), pax, "produce")
    assert production.reinforcements_left(opened, "p1", "mech") == 0

    with pytest.raises(ValueError, match="Not enough mech in reinforcements"):
        production.produce(
            opened, _grid(), pax, "p1",
            [production.ProductionOrder("mech", 1, _CULT)],
            production.Spend(planets=(_CULT,), trade_goods=0),
        )

    done = production.produce(
        opened, _grid(), pax, "p1",
        [production.ProductionOrder("mech", 1, _CULT, sources=("101|wellon",))],
        production.Spend(planets=(_CULT,), trade_goods=0),
    )
    assert _count(done, "000", _CULT, "p1", "mech") == 1
    assert damage.damaged_count(done.systems["000"], _CULT, "p1", "mech") == 0  # undamaged
    assert _count(done, "101", "wellon", "p1", "mech") == 3

    # A system holding the player's command token is not a legal source.
    tokened = opened.clone()
    tokened.systems["101"].command_tokens = ["p1"]
    with pytest.raises(ValueError, match="without your command token"):
        production.produce(
            tokened, _grid(), pax, "p1",
            [production.ProductionOrder("mech", 1, _CULT, sources=("101|wellon",))],
            production.Spend(planets=(_CULT,), trade_goods=0),
        )


@pax_ruling("C_exploration_cards/freelancers/3")
def test_freelancers_produces_in_the_explored_system_even_off_turn(
    pax: StaticDataRegistry,
) -> None:
    """The unit is produced in the explored planet's system, even when that system is not
    the active one (exploration on another player's turn)."""
    state = _state(planets={_CULT: {"p1": {"infantry": 1}}})
    _control(state, _CULT)
    state = _with_card(state, pax, "frln1", _CULT)
    state.active_player_id = "p2"
    state.active_system = "999"  # somewhere else entirely
    opened = exploration.resolve(state, pax, "produce")
    grant = opened.production_grant
    assert grant is not None and grant.free and grant.position == "000"
    assert production.production_system(opened) == "000"
    assert production.production_player(opened) == "p1"
    done = production.produce(
        opened, _grid(), pax, "p1",
        [production.ProductionOrder("cruiser", 1, "space")],
        production.Spend(planets=(_CULT,), trade_goods=0),
    )
    assert _count(done, "000", "space", "p1", "cruiser") == 1
    assert _CULT in done.players["p1"].exhausted_planets


@pax_ruling("C_exploration_cards/freelancers/4")
def test_freelancers_discount_applies_to_the_one_unit_and_floors_at_zero(
    pax: StaticDataRegistry,
) -> None:
    """The discount of 1 applies to the one unit the card produces; its cost never drops
    below 0."""
    state = _state(planets={_CULT: {"p1": {"infantry": 1}}})
    _control(state, _CULT)
    opened = exploration.resolve(_with_card(state, pax, "frln1", _CULT), pax, "produce")
    grant = opened.production_grant
    assert grant is not None and grant.units == 1 and grant.cost_delta == -1.0
    # Printed costs 1 / 2 / 3 become 0 / 1 / 2: exactly -1, and infantry floors at 0, not -1.
    infantry = [production.ProductionOrder("infantry", 1)]
    cruiser = [production.ProductionOrder("cruiser", 1)]
    carrier = [production.ProductionOrder("carrier", 1)]
    assert production.order_cost(opened, pax, "p1", infantry) == 0.0
    assert production.order_cost(opened, pax, "p1", cruiser) == 1.0
    assert production.order_cost(opened, pax, "p1", carrier) == 2.0
    # The grant covers ONE unit: producing two is over the card's limit.
    opened.players["p1"].trade_goods = 5
    with pytest.raises(ValueError, match="limit exceeded"):
        production.produce(
            opened, _grid(), pax, "p1",
            [production.ProductionOrder("infantry", 2, _CULT)],
            production.Spend(planets=(), trade_goods=5),
        )


@pax_ruling("C_exploration_cards/freelancers/5")
def test_freelancers_may_spend_influence_as_resources(pax: StaticDataRegistry) -> None:
    """Influence may be spent as resources for the Freelancers unit."""
    planet = pax.planets[_CULT]  # tiamat: 1 resource, 2 influence
    assert (planet.resources, planet.influence) == (1, 2)
    state = _state(planets={_CULT: {"p1": {"infantry": 1}}})
    _control(state, _CULT)
    opened = exploration.resolve(_with_card(state, pax, "frln1", _CULT), pax, "produce")
    grant = opened.production_grant
    assert grant is not None and grant.influence_as_resources
    assert production.pay_value(opened, pax, _CULT, "p1") == 2  # max(resources, influence)
    # A carrier costs 3 printed, 2 after the discount: tiamat's 1 resource alone cannot pay,
    # its 2 influence can - and nothing else is spent.
    done = production.produce(
        opened, _grid(), pax, "p1",
        [production.ProductionOrder("carrier", 1, "space")],
        production.Spend(planets=(_CULT,), trade_goods=0),
    )
    assert _count(done, "000", "space", "p1", "carrier") == 1
    assert _CULT in done.players["p1"].exhausted_planets
    assert done.players["p1"].trade_goods == 0
