"""C_objectives rulings (``docs/rules_tirules/C_objectives.md``) not covered by the mechanism tests
(``test_objective_progress`` / ``test_objective_events``): status objectives computed from the
board (``core/objective_progress``) and event objectives (``core/objective_events``).
"""

from __future__ import annotations

import pytest

from src.api.routers.game import _OFF_BOARD_HEX
from src.core import (
    control,
    objective_events,
    objective_payment,
    objective_progress,
    production,
    reaction_cards,
    rules_hooks,
    unit_ops,
)
from src.core.game_state import (
    ActiveCombat,
    AgendaPhaseState,
    CombatStep,
    EliminatedPlayer,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
    TimingWindow,
    WindowType,
)
from src.core.hex_grid import Hex, HexGrid
from src.core.hooks import reactions_combat
from src.core.neutral import NEUTRAL_PLAYER_ID
from src.core.registry import StaticDataRegistry
from src.core.unit_ops import UnitCause
from tests.rulings import ruling


@pytest.fixture(scope="module", autouse=True)
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


def _ring_grid() -> HexGrid:
    """Center ``000`` (Mecatol Rex tile) and a ring ``100``-``105`` around it."""
    grid = HexGrid()
    grid.place_system("000", "18", hex_override=Hex(0, 0, 0))
    for index, neighbour in enumerate(Hex(0, 0, 0).neighbors()):
        grid.place_system(f"1{index:02d}", "19", hex_override=neighbour)
    grid.build_edges()
    return grid


def _state(*players: str, **systems: SystemState) -> GameState:
    ids = players or ("p1", "p2")
    colors = ("red", "blue", "green", "yellow")
    return GameState(
        phase=Phase.STATUS,
        active_player_id=ids[0],
        seating_order=list(ids),
        players={pid: PlayerState(player_id=pid, color=colors[i]) for i, pid in enumerate(ids)},
        systems=dict(systems),
    )


def _system(position: str, system_id: str = "19", **fields: object) -> SystemState:
    return SystemState(position=position, system_id=system_id, **fields)  # type: ignore[arg-type]


def _progress(
    state: GameState, registry: StaticDataRegistry, objective: str,
    grid: HexGrid | None = None, player: str = "p1",
) -> int | None:
    return objective_progress.progress(state, registry, grid or HexGrid(), player, objective)


def _scored(state: GameState, player: str = "p1") -> list[str]:
    """Event objectives OFFERED to the player (private claims - RULES.md 41.5: the engine never
    scores them; the holder clicks ``objective_events.claim``)."""
    return [c.objective for c in state.players[player].private.claimable_objectives]


def _hold(state: GameState, player: str, *secrets: str) -> None:
    state.players[player].private.secret_objectives = list(secrets)


def _combat(position: str, kind: str = "space", step: CombatStep = CombatStep.DONE,
            attacker: str = "p1", defender: str = "p2") -> ActiveCombat:
    return ActiveCombat(kind=kind, position=position, attacker=attacker, defender=defender,
                        step=step)


# ------------------------------------------------------------------ home systems


@ruling("C_objectives/achieve-supremacy/1", "C_objectives/conquer-the-weak/1",
        "C_objectives/threaten-enemies/2")
def test_eliminated_players_home_still_counts(registry: StaticDataRegistry) -> None:
    grid = _ring_grid()
    state = _state(
        **{
            "103": _system("103", planet_owners={"x3": "p1"},
                           space_units={"p1": {"flagship": 1}}),
            "000": _system("000", "18", space_units={"p1": {"destroyer": 1}}),
        }
    )
    state.eliminated_players = [EliminatedPlayer(player_id="p3", home_position="103")]
    assert _progress(state, registry, "supremacy", grid) == 1
    assert _progress(state, registry, "conquer", grid) == 1
    assert (_progress(state, registry, "te", grid) or 0) >= 1  # 000 and 103's ring neighbours


@ruling("C_objectives/rule-distant-lands/1", "C_objectives/rule-distant-lands/2",
        "C_objectives/rule-distant-lands/3")
def test_rule_distant_lands_needs_two_planets_for_two_homes(
    registry: StaticDataRegistry,
) -> None:
    grid = _ring_grid()
    state = _state("p1", "p2", "p3", **{"000": _system("000", "18", planet_owners={"a": "p1"})})
    state.players["p2"].home_position = "100"
    state.players["p3"].home_position = "103"
    # One planet adjacent to two home systems does not qualify on its own (3).
    assert _progress(state, registry, "distant_lands", grid) == 1
    state.systems["000"].planet_owners["b"] = "p1"
    assert _progress(state, registry, "distant_lands", grid) == 2  # one per selected home (1)
    # An eliminated player's home system can be one of them (2).
    state.players.pop("p3")
    state.seating_order.remove("p3")
    state.eliminated_players = [EliminatedPlayer(player_id="p3", home_position="103")]
    assert _progress(state, registry, "distant_lands", grid) == 2


@ruling("C_objectives/expand-borders/1", "C_objectives/subdue-the-galaxy/1")
def test_planets_in_any_home_system_do_not_count(registry: StaticDataRegistry) -> None:
    state = _state(
        **{
            "100": _system("100", planet_owners={"own": "p1"}),
            "101": _system("101", planet_owners={"theirs": "p1"}),
            "102": _system("102", planet_owners={"free": "p1"}),
        }
    )
    state.players["p1"].home_position = "100"
    state.players["p2"].home_position = "101"
    assert _progress(state, registry, "expand_borders") == 1
    assert _progress(state, registry, "subdue") == 1


# ------------------------------------------------------------------ spending objectives


@ruling(
    "C_objectives/amass-wealth/1", "C_objectives/amass-wealth/2",
    "C_objectives/hold-vast-reserves/1", "C_objectives/hold-vast-reserves/2",
    "C_objectives/erect-a-monument/1", "C_objectives/erect-a-monument/2",
    "C_objectives/found-a-golden-age/1", "C_objectives/found-a-golden-age/2",
    "C_objectives/sway-the-council/1", "C_objectives/sway-the-council/2",
    "C_objectives/manipulate-galactic-law/1", "C_objectives/manipulate-galactic-law/2",
    "C_objectives/negotiate-trade-routes/1", "C_objectives/centralize-galactic-trade/1",
    "C_objectives/lead-from-the-front/1", "C_objectives/galvanize-the-people/1",
    "C_objectives/form-a-spy-network/1",
)
def test_spend_objectives_spend_at_scoring_and_take_trade_goods(
    registry: StaticDataRegistry,
) -> None:
    """Only what the player has at scoring counts (exhausted planets, spent trade goods, tokens
    or discarded cards from the action phase do not), and trade goods stand in for resources
    and influence."""
    state = _state(a=_system("a", "38", planet_owners={"abyz": "p1", "mr": "p1"}))
    player = state.players["p1"]
    player.trade_goods = 2
    player.exhausted_planets = ["mr"]  # spent earlier - no effect now
    assert _progress(state, registry, "monument") == 3 + 2
    assert _progress(state, registry, "golden_age") == 3 + 2
    assert _progress(state, registry, "sway_council") == 0 + 2
    assert _progress(state, registry, "manipulate_law") == 0 + 2
    assert _progress(state, registry, "trade_routes") == 2
    assert _progress(state, registry, "centralize_trade") == 2
    player.tactical_cc, player.strategic_cc = 1, 1
    assert _progress(state, registry, "lead") == 2
    assert _progress(state, registry, "galvanize") == 2
    player.private.action_cards = ["a", "b"]
    assert _progress(state, registry, "fsn") == 2
    # Trade goods pay both the influence and the resource part.
    player.exhausted_planets = ["abyz", "mr"]
    player.trade_goods = 9
    assert objective_progress.evaluate(state, registry, HexGrid(), "p1", "amass_wealth")[2]
    player.trade_goods = 18
    assert objective_progress.evaluate(state, registry, HexGrid(), "p1", "vast_reserves")[2]
    # The spending happens when the objective is scored, in the status phase.
    player.trade_goods = 5
    paid = objective_payment.pay_for_objective(state, registry, HexGrid(), "p1", "trade_routes")
    assert paid.players["p1"].trade_goods == 0


@ruling("C_objectives/destroy-heretical-works/1", "C_objectives/destroy-heretical-works/2")
def test_destroy_heretical_works_gains_no_relic(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].relic_fragments = ["crf1", "crf2"]  # the same type is fine
    paid = objective_payment.pay_for_objective(state, registry, HexGrid(), "p1", "dhw")
    assert paid.players["p1"].relic_fragments == []
    assert paid.players["p1"].relics == []


@ruling("C_objectives/establish-hegemony/1", "C_objectives/hoard-raw-materials/1",
        "C_objectives/establish-hegemony/2", "C_objectives/hoard-raw-materials/2")
def test_control_value_objectives_use_attachments_not_archons_gift(
    registry: StaticDataRegistry,
) -> None:
    state = _state(a=_system("a", "38", planet_owners={"abyz": "p1"}))
    assert _progress(state, registry, "hrm") == 3
    state.planet_attachments["abyz"] = ["terraform"]  # +1 resource, +1 influence
    assert _progress(state, registry, "hrm") == 4
    assert _progress(state, registry, "eh") == 1
    # Archon's Gift changes only SPENDING: controlled values stay (2).
    player = state.players["p1"]
    player.faction = "xxcha"
    player.breakthrough_unlocked = True
    assert _progress(state, registry, "eh") == 1
    assert _progress(state, registry, "sway_council") == 4  # spending: the larger value


# ------------------------------------------------------------------ systems with units


@ruling(
    "C_objectives/become-a-legend/1", "C_objectives/become-a-legend/2",
    "C_objectives/become-a-legend/2.1", "C_objectives/become-a-legend/2.2",
    "C_objectives/become-a-legend/3", "C_objectives/become-a-legend/4",
    "C_objectives/become-a-legend/4.1",
    "C_objectives/make-history/1", "C_objectives/make-history/2",
    "C_objectives/make-history/2.1", "C_objectives/make-history/2.2",
    "C_objectives/make-history/3", "C_objectives/make-history/4",
    "C_objectives/make-history/4.1",
)
def test_legendary_mecatol_and_anomaly_systems(registry: StaticDataRegistry) -> None:
    grid = _ring_grid()
    # Dimensional Tear makes 100 an anomaly; 101 is an anomaly AND holds a legendary planet.
    grid.sync_extra_anomalies({"100": {"GRAVITY_RIFT"}, "101": {"NEBULA", "GRAVITY_RIFT"}})
    state = _state(
        **{
            # p1 has ships at Mecatol Rex without controlling it; p2 a ground force there.
            "000": _system("000", "18", planet_owners={"mr": "p2"},
                           space_units={"p1": {"cruiser": 5}},
                           planet_units={"mr": {"p2": {"infantry": 1}}}),
            "100": _system("100", planet_units={"x": {"p1": {"pds": 1}}}),  # a structure
            "101": _system("101", "65", space_units={"p1": {"infantry": 1}}),  # Primor
        }
    )
    for objective in ("make_history", "become_legend"):
        assert _progress(state, registry, objective, grid) == 3  # 101 counts ONCE
        assert _progress(state, registry, objective, grid, "p2") == 1


@ruling(
    "C_objectives/control-the-borderlands/1", "C_objectives/control-the-borderlands/2",
    "C_objectives/control-the-borderlands/2.1", "C_objectives/control-the-borderlands/3",
    "C_objectives/control-the-borderlands/4", "C_objectives/control-the-borderlands/5",
    "C_objectives/control-the-borderlands/6", "C_objectives/control-the-borderlands/6.1",
    "C_objectives/populate-the-outer-rim/1", "C_objectives/populate-the-outer-rim/2",
    "C_objectives/populate-the-outer-rim/2.1", "C_objectives/populate-the-outer-rim/3",
    "C_objectives/populate-the-outer-rim/4", "C_objectives/populate-the-outer-rim/5",
    "C_objectives/populate-the-outer-rim/6", "C_objectives/populate-the-outer-rim/6.1",
)
def test_edge_of_the_board(registry: StaticDataRegistry) -> None:
    grid = HexGrid()
    grid.place_system("000", "18", hex_override=Hex(0, 0, 0))
    ring = Hex(0, 0, 0).neighbors()
    for index, neighbour in enumerate(ring):
        grid.place_system(f"1{index:02d}", "19", hex_override=neighbour)
    # Hyperlane tiles touching every outer side of 100: it is not on the edge (6, 6.1).
    occupied = {Hex(0, 0, 0), *ring}
    for index, outer in enumerate(h for h in ring[0].neighbors() if h not in occupied):
        grid.place_system(f"hl{index}", "83A", hex_override=outer)
    grid.place_system("tr", "51", hex_override=_OFF_BOARD_HEX["tr"])  # Creuss home
    grid.place_system("tl", "82b", hex_override=_OFF_BOARD_HEX["tl"])  # Wormhole Nexus
    grid.build_edges()
    assert not grid.is_edge("100") and grid.is_edge("tr") and grid.is_edge("tl")  # (5)
    state = _state(
        "p1", "p2", "p3",
        **{
            "100": _system("100", space_units={"p1": {"carrier": 1}}),
            "101": _system("101", space_units={"p1": {"cruiser": 1}}),  # p2's home (3)
            "102": _system("102", "17", space_units={"p3": {"destroyer": 1}}),  # Creuss Gate
            "103": _system("103", planet_units={"x": {"p1": {"pds": 1}}}),
            "104": _system("104", space_units={"p1": {"fighter": 2}},
                           planet_units={"y": {"p2": {"infantry": 1}}}),
            "tr": _system("tr", "51", space_units={"p1": {"destroyer": 1},
                                                   "p3": {"cruiser": 1}}),
            "tl": _system("tl", "82b", space_units={"p1": {"destroyer": 1}}),
        },
    )
    state.players["p2"].home_position = "101"
    state.players["p3"].faction = "ghost"
    state.players["p3"].home_position = "102"  # the slot holds the Creuss Gate
    for objective in ("control_borderlands", "outer_rim"):
        assert _progress(state, registry, objective, grid) == 5  # 101, 103, 104, tr, tl
        assert _progress(state, registry, objective, grid, "p2") == 1  # 104 (2.1)
        # The Creuss Gate is not a home system (4); the Creuss home is (own: excluded).
        assert _progress(state, registry, objective, grid, "p3") == 1


@ruling("C_objectives/defy-space-and-time/1", "C_objectives/defy-space-and-time/2",
        "C_objectives/defy-space-and-time/2.1")
def test_defy_space_and_time_any_unit_in_the_nexus(registry: StaticDataRegistry) -> None:
    state = _state(tl=_system("tl", "82b", space_units={"p2": {"destroyer": 1}},
                              planet_units={"mallice": {"p1": {"infantry": 1}}}))
    assert _progress(state, registry, "dfat") == 1
    assert _progress(state, registry, "dfat", player="p2") == 1


@ruling("C_objectives/explore-deep-space/1", "C_objectives/explore-deep-space/2",
        "C_objectives/patrol-vast-territories/1", "C_objectives/patrol-vast-territories/2")
def test_systems_without_planets_include_stellar_converted_ones(
    registry: StaticDataRegistry,
) -> None:
    state = _state(
        a=_system("a", "38", space_units={"p1": {"fighter": 1}}),  # Abyz, Fria
        b=_system("b", "41", space_units={"p1": {"dreadnought": 3}}),  # no planets
    )
    assert _progress(state, registry, "deep_space") == 1
    state.systems["a"].destroyed_planets = ["abyz"]
    assert _progress(state, registry, "deep_space") == 1  # Fria is still there
    state.systems["a"].destroyed_planets = ["abyz", "fria"]
    assert _progress(state, registry, "deep_space") == 2
    assert _progress(state, registry, "vast_territories") == 2


@ruling("C_objectives/learn-the-secrets-of-the-cosmos/1",
        "C_objectives/learn-the-secrets-of-the-cosmos/2",
        "C_objectives/learn-the-secrets-of-the-cosmos/3",
        "C_objectives/learn-the-secrets-of-the-cosmos/4")
def test_learn_the_secrets_of_the_cosmos(registry: StaticDataRegistry) -> None:
    grid = _ring_grid()
    grid.sync_extra_anomalies({"000": {"GRAVITY_RIFT"}})  # Dimensional Tear (4)
    state = _state(
        **{
            "000": _system("000", "18", space_units={"p1": {"cruiser": 1}}),  # in it (2)
            "100": _system("100", space_units={"p1": {"destroyer": 1}}),
            "101": _system("101", space_units={"p1": {"destroyer": 1}}),
            "102": _system("102", space_units={"p1": {"fighter": 1}}),
            "103": _system("103", planet_units={"x": {"p1": {"mech": 2}}}),  # ground (3)
        }
    )
    assert _progress(state, registry, "lsc", grid) == 3  # all next to one anomaly (1)


@ruling("C_objectives/threaten-enemies/1", "C_objectives/threaten-enemies/3")
def test_threaten_enemies_only_ships_next_to_the_home(registry: StaticDataRegistry) -> None:
    grid = _ring_grid()
    state = _state(
        **{
            "100": _system("100", space_units={"p1": {"dreadnought": 2}}),  # IN p2's home
            "000": _system("000", "18", planet_units={"mr": {"p1": {"infantry": 3}}}),
        }
    )
    state.players["p2"].home_position = "100"
    assert _progress(state, registry, "te", grid) == 0
    state.systems["000"].space_units = {"p1": {"destroyer": 1}}
    assert _progress(state, registry, "te", grid) == 1


@ruling("C_objectives/become-the-gatekeeper/1", "C_objectives/become-the-gatekeeper/3")
def test_gatekeeper_with_both_wormholes(registry: StaticDataRegistry) -> None:
    state = _state(
        "p1", "p2",
        tl=_system("tl", "82b", space_units={"p1": {"destroyer": 1}}),  # alpha + beta
        a=_system("a", "26", space_units={"p2": {"destroyer": 1}}),  # alpha only
    )
    state.players["p2"].faction = "ghost"  # Quantum Entanglement does not put ships anywhere
    assert _progress(state, registry, "btgk") == 2
    assert _progress(state, registry, "btgk", player="p2") == 1


@ruling("C_objectives/produce-en-masse/1")
def test_produce_en_masse_sums_production_in_one_system(registry: StaticDataRegistry) -> None:
    grid = HexGrid()
    grid.place_system("a", "38", hex_override=Hex(0, 0, 0))
    state = _state(a=_system("a", "38", planet_owners={"abyz": "p1"},
                             planet_units={"abyz": {"p1": {"spacedock": 1}}}))
    value = production.system_production_value(state, grid, registry, "p1", "a")
    assert value > 0 and _progress(state, registry, "pem", grid) == value


# ------------------------------------------------------------------ planets


@ruling("C_objectives/discover-lost-outposts/1", "C_objectives/reclaim-ancient-monuments/1")
def test_attachment_count_on_a_planet_is_irrelevant(registry: StaticDataRegistry) -> None:
    state = _state(a=_system("a", "38", planet_owners={"abyz": "p1", "fria": "p1"}))
    state.planet_attachments = {"abyz": ["terraform", "dmz"]}
    assert _progress(state, registry, "lost_outposts") == 1
    assert _progress(state, registry, "ancient_monuments") == 1


@ruling("C_objectives/form-galactic-brain-trust/1", "C_objectives/found-research-outposts/1")
def test_technology_specialty_planets_counted_once(registry: StaticDataRegistry) -> None:
    specialty = [p for p, d in registry.planets.items() if d.tech_specialties][:2]
    state = _state(a=_system("a", planet_owners=dict.fromkeys([*specialty, "abyz"], "p1")))
    state.planet_attachments = {specialty[0]: ["terraform"]}
    assert _progress(state, registry, "research_outposts") == 2
    assert _progress(state, registry, "brain_trust") == 2


@ruling("C_objectives/improve-infrastructure/1", "C_objectives/improve-infrastructure/2",
        "C_objectives/protect-the-border/1", "C_objectives/protect-the-border/2")
def test_structures_outside_own_home(registry: StaticDataRegistry) -> None:
    state = _state(
        **{
            "100": _system("100", planet_owners={"own": "p1"},
                           planet_units={"own": {"p1": {"pds": 2}}}),
            "101": _system("101", planet_owners={"theirs": "p1", "more": "p1"},
                           planet_units={"theirs": {"p1": {"pds": 2, "spacedock": 1}}}),
        }
    )
    state.players["p1"].home_position = "100"
    state.players["p2"].home_position = "101"  # another player's home counts (2)
    assert _progress(state, registry, "infrastructure") == 1  # 3 structures, 1 planet (1)
    assert _progress(state, registry, "protect_border") == 1


@ruling("C_objectives/occupy-the-fringe/1")
def test_occupy_the_fringe_floating_factory_is_never_on_a_planet(
    registry: StaticDataRegistry,
) -> None:
    state = _state(a=_system("a", space_units={"p1": {"spacedock": 1}},
                             planet_units={"x": {"p1": {"infantry": 9}}}))
    assert _progress(state, registry, "otf") == 9


@ruling("C_objectives/stake-your-claim/1", "C_objectives/stake-your-claim/2",
        "C_objectives/stake-your-claim/3")
def test_stake_your_claim_and_coexistence(registry: StaticDataRegistry) -> None:
    # p2 controls the only planet; p1 coexists on it.
    state = _state(a=_system("a", "38", planet_owners={"abyz": "p2"},
                             planet_units={"abyz": {"p1": {"infantry": 1},
                                                    "p2": {"infantry": 1}}}))
    assert _progress(state, registry, "syc") == 1  # coexisting player (1)
    assert _progress(state, registry, "syc", player="p2") == 0  # the controller (2)
    # Neutral infantry does not make a planet controlled by another player (3).
    neutral = _state(a=_system("a", "38", planet_owners={"abyz": "p1"},
                               planet_units={"fria": {NEUTRAL_PLAYER_ID: {"infantry": 2}}}))
    assert _progress(neutral, registry, "syc") == 0


# ------------------------------------------------------------------ promissory notes


@ruling("C_objectives/betray-a-friend/1", "C_objectives/betray-a-friend/2",
        "C_objectives/strengthen-bonds/1", "C_objectives/strengthen-bonds/2")
def test_play_area_notes_trade_agreement_and_terraform(registry: StaticDataRegistry) -> None:
    state = _state("p1", "p2", "p3", a=_system("a", "38", planet_owners={"abyz": "p1"}))
    state.phase = Phase.ACTION
    state.players["p2"].faction = "titans"
    state.players["p1"].private.promissory_notes = ["green_ta"]  # Trade Agreement: not there
    objective_events.snapshot_tactical_start(state)
    assert state.tactical_pn_owners == []
    assert _progress(state, registry, "sb") == 0
    # Terraform attached to p1's planet counts as being in p1's play area.
    state.planet_attachments = {"abyz": ["terraform"]}
    objective_events.snapshot_tactical_start(state)
    assert state.tactical_pn_owners == ["p2"]
    assert _progress(state, registry, "sb") == 1
    assert _progress(state, registry, "sb", player="p2") == 0  # its own note


# ------------------------------------------------------------------ neighbours


@ruling("C_objectives/foster-cohesion/1")
def test_guild_ships_do_not_make_neighbours(registry: StaticDataRegistry) -> None:
    grid = HexGrid()
    grid.place_system("a", "19", hex_override=Hex(0, 0, 0))
    grid.place_system("b", "19", hex_override=Hex(5, -5, 0))
    grid.build_edges()
    state = _state(a=_system("a", space_units={"p1": {"carrier": 1}}),
                   b=_system("b", space_units={"p2": {"carrier": 1}}))
    state.players["p1"].faction = "hacan"
    assert _progress(state, registry, "fc", grid) == 0


# ------------------------------------------------------------------ events: Become a Martyr


def _martyr_state() -> GameState:
    state = _state(
        **{
            "101": _system("101", "18", planet_owners={"mr": "p1"}),
            "102": _system("102", "18"),
            "103": _system("103", planet_units={"x": {"p1": {"infantry": 1}}}),
        }
    )
    state.phase = Phase.ACTION
    state.players["p1"].home_position = "101"
    state.players["p2"].home_position = "102"
    _hold(state, "p1", "bam")
    return state


@ruling("C_objectives/become-a-martyr/1", "C_objectives/become-a-martyr/1.1")
def test_become_a_martyr_in_any_home_even_an_eliminated_one() -> None:
    other = _martyr_state()
    other.systems["102"].planet_owners["mr"] = "p1"
    other.systems["101"].planet_owners = {}
    control.set_planet_control(other, "102", "mr", "p2")
    assert _scored(other) == ["bam"]  # another player's home (1)
    gone = _martyr_state()
    gone.systems["101"].planet_owners = {}
    gone.systems["105"] = _system("105", "18", planet_owners={"mr": "p1"})
    gone.eliminated_players = [EliminatedPlayer(player_id="p3", home_position="105")]
    control.set_planet_control(gone, "105", "mr", "p2")
    assert _scored(gone) == ["bam"]  # an eliminated player's home (1.1)


@ruling("C_objectives/become-a-martyr/2")
def test_become_a_martyr_not_when_the_loss_eliminates_the_player() -> None:
    state = _martyr_state()
    state.systems["103"].planet_units = {}  # the home planet was all p1 had
    control.set_planet_control(state, "101", "mr", "p2")
    assert _scored(state) == []


@ruling("C_objectives/become-a-martyr/3")
def test_shard_of_the_throne_passes_before_become_a_martyr(registry: StaticDataRegistry) -> None:
    state = _martyr_state()
    state.players["p1"].relics = ["shard"]
    state.players["p1"].victory_points = 1
    control.set_planet_control(state, "101", "mr", "p2")
    assert state.players["p2"].relics == ["shard"]
    assert state.players["p1"].victory_points == 0  # -1 (Shard) first...
    assert _scored(state) == ["bam"]
    scored = objective_events.claim(state, registry, "p1", "bam")  # ...then +1 (Become a Martyr)
    assert scored.players["p1"].victory_points == 1


@ruling("C_objectives/become-a-martyr/4")
def test_silver_flame_home_loss_scores_become_a_martyr(registry: StaticDataRegistry) -> None:
    from src.core.hooks import relics_actions

    for seed in range(1, 40):
        state = _martyr_state()
        state.players["p1"].relics = ["thesilverflame"]
        state.rng_seed = seed
        relics_actions.the_silver_flame(state, registry, "p1", {})
        if "101" in state.purged_systems:
            break
    assert "101" in state.purged_systems
    assert _scored(state) == ["bam"]


@ruling("C_objectives/become-a-martyr/5")
def test_attacker_scores_before_the_defender_becomes_a_martyr() -> None:
    state = _martyr_state()
    _hold(state, "p2", "dts")
    # p2 invades p1's home: wins the ground combat (Darken the Skies), then takes the planet.
    combat = _combat("101", kind="ground", attacker="p2", defender="p1")
    objective_events.on_combat_end(state, None, combat, "p2")
    control.set_planet_control(state, "101", "mr", "p2")
    assert _scored(state, "p2") == ["dts"] and _scored(state) == ["bam"]


# ------------------------------------------------------------------ events: combat


@ruling("C_objectives/brave-the-void/1")
def test_dimensional_tear_is_an_anomaly_for_brave_the_void() -> None:
    grid = HexGrid()
    grid.place_system("000", "19")
    grid.sync_extra_anomalies({"000": {"GRAVITY_RIFT"}})
    state = _state(**{"000": _system("000")})
    _hold(state, "p1", "btv")
    objective_events.on_combat_end(state, grid, _combat("000"), "p1")
    assert _scored(state) == ["btv"]


@ruling("C_objectives/darken-the-skies/1")
def test_darken_the_skies_in_an_eliminated_players_home() -> None:
    state = _state(**{"105": _system("105")})
    state.eliminated_players = [EliminatedPlayer(player_id="p3", home_position="105")]
    _hold(state, "p1", "dts")
    objective_events.on_combat_end(state, HexGrid(), _combat("105"), "p1")
    assert _scored(state) == ["dts"]


@ruling("C_objectives/spark-a-rebellion/2", "C_objectives/spark-a-rebellion/2.1")
def test_spark_a_rebellion_ties_and_zero_points() -> None:
    state = _state("p1", "p2", "p3", **{"000": _system("000")})
    _hold(state, "p1", "sar")
    objective_events.on_combat_end(state, HexGrid(), _combat("000"), "p1")  # all at 0 (2.1)
    assert _scored(state) == ["sar"]
    tied = _state("p1", "p2", "p3", **{"000": _system("000")})
    tied.players["p2"].victory_points = tied.players["p3"].victory_points = 4
    _hold(tied, "p1", "sar")
    objective_events.on_combat_end(tied, HexGrid(), _combat("000"), "p1")  # tied for most (2)
    assert _scored(tied) == ["sar"]


# ------------------------------------------------------------------ events: destruction


def _bombardment(state: GameState, position: str = "000") -> None:
    state.invasion = InvasionState(position=position, attacker="p1",
                                   phase=InvasionPhase.BOMBARDMENT)


@ruling("C_objectives/make-an-example-of-their-world/2",
        "C_objectives/make-an-example-of-their-world-omega/2",
        "C_objectives/make-an-example-of-their-world/3",
        "C_objectives/make-an-example-of-their-world-omega/3",
        "C_objectives/make-an-example-of-their-world-omega/1")
def test_make_an_example_is_outside_the_ground_combat_limit() -> None:
    state = _state(**{"102": _system("102", planet_units={"pl": {"p2": {"infantry": 2}}})})
    state.phase = Phase.ACTION
    state.players["p2"].home_position = "102"
    _hold(state, "p1", "mew", "dts")
    _bombardment(state, "102")
    system = state.systems["102"]
    # Both infantry destroyed in the Bombardment step (X-89 Bacterial Weapon Ω included).
    unit_ops.remove_units(state, system, "pl", "p2", "infantry", 2, UnitCause.DESTROYED)
    assert _scored(state) == ["mew"]
    # Ground forces placed back later do not undo it (3).
    system.planet_units["pl"]["p2"] = {"infantry": 1}
    # The Bombardment step is outside combat: a ground combat objective still scores (2).
    objective_events.on_combat_end(state, None, _combat("102", kind="ground"), "p1")
    assert _scored(state) == ["mew", "dts"]


@ruling("C_objectives/make-an-example-of-their-world-omega/4")
def test_make_an_example_not_for_neutral_infantry() -> None:
    state = _state(**{"000": _system("000", planet_units={"pl": {NEUTRAL_PLAYER_ID:
                                                                  {"infantry": 1}}})})
    _hold(state, "p1", "mew")
    _bombardment(state)
    system = state.systems["000"]
    unit_ops.remove_units(state, system, "pl", NEUTRAL_PLAYER_ID, "infantry", 1,
                          UnitCause.DESTROYED)
    assert _scored(state) == []


@ruling("C_objectives/make-an-example-of-their-world/4",
        "C_objectives/make-an-example-of-their-world/4.1")
def test_harrow_scores_make_an_example_as_the_combat_objective(
    registry: StaticDataRegistry,
) -> None:
    from src.core import battle

    state = _state(**{"000": _system("000", planet_units={"pl": {"p2": {"infantry": 1},
                                                                 "p1": {"infantry": 1}}})})
    state.phase = Phase.ACTION
    _hold(state, "p1", "mew", "btv")
    state.invasion = InvasionState(position="000", attacker="p1",
                                   phase=InvasionPhase.GROUND_COMBAT)
    state.active_combat = ActiveCombat(kind="ground", position="000", planet="pl",
                                       attacker="p1", defender="p2", step=CombatStep.ROLL)
    battle.add_round_end_hits(state, "p2", 1, only=["infantry"], label="Harrow",
                              bombardment=True)
    combat = state.active_combat
    combat.round_end_assign = True
    system = state.systems["000"]
    unit_ops.remove_units(state, system, "pl", "p2", "infantry", 1, UnitCause.DESTROYED)
    assert _scored(state) == ["mew"]
    state = objective_events.claim(state, registry, "p1", "mew")
    # It was this combat's one objective (4.1).
    grid = HexGrid()
    grid.place_system("000", "41", anomalies={"GRAVITY_RIFT"})
    after = state.active_combat
    assert after is not None
    after.step = CombatStep.DONE
    objective_events.on_combat_end(state, grid, after, "p1")
    assert _scored(state) == [] and objective_events.claimable(state, registry, "p1") == []


def _space_cannon(state: GameState, roller: str = "p2") -> None:
    state.phase = Phase.ACTION
    state.tactical_step = TacticalStep.SPACE_CANNON
    state.active_system = "000"
    state.pending_window = TimingWindow(window_type=WindowType.SPACE_CANNON,
                                        context={"roller": roller})


@ruling("C_objectives/turn-their-fleets-to-dust/4",
        "C_objectives/turn-their-fleets-to-dust-omega/4",
        "C_objectives/turn-their-fleets-to-dust-omega/5")
def test_turn_their_fleets_to_dust_omega_fighters() -> None:
    state = _state(**{"000": _system("000", space_units={"p1": {"cruiser": 1, "fighter": 2}})})
    _hold(state, "p2", "ttfd")
    _space_cannon(state)
    system = state.systems["000"]
    unit_ops.remove_units(state, system, "space", "p1", "cruiser", 1, UnitCause.DESTROYED)
    assert _scored(state, "p2") == ["ttfd"]  # fighters left over (Ω 4)
    system.space_units["p1"]["cruiser"] = 1  # placed back by an ability later (4)
    only = _state(**{"000": _system("000", space_units={"p1": {"fighter": 2}})})
    _hold(only, "p2", "ttfd")
    _space_cannon(only)
    unit_ops.remove_units(only, only.systems["000"], "space", "p1", "fighter", 2,
                          UnitCause.DESTROYED)
    assert _scored(only, "p2") == []  # only fighters (Ω 5)


@ruling("C_objectives/turn-their-fleets-to-dust-omega/2.1")
def test_van_hauge_scores_turn_their_fleets_to_dust_for_the_yin() -> None:
    from src.core.hooks.factions import yin

    state = _state(**{"000": _system("000", space_units={"p1": {"flagship": 1},
                                                         "p2": {"cruiser": 2}})})
    state.players["p1"].faction = "yin"
    _hold(state, "p1", "ttfd")
    _space_cannon(state, roller="p2")  # p2's Space Cannon Offense destroys the Van Hauge
    system = state.systems["000"]
    unit_ops.remove_units(state, system, "space", "p1", "flagship", 1, UnitCause.DESTROYED)
    if system.space_units.get("p2", {}).get("cruiser"):
        yin.van_hauge(state, "p1", {"position": "000"})  # hooks not bound: run it directly
    assert not system.space_units.get("p2", {}).get("cruiser")
    assert _scored(state) == ["ttfd"]


@ruling("C_objectives/turn-their-fleets-to-dust-omega/3")
def test_direct_hit_against_space_cannon_scores_turn_their_fleets_to_dust(
    registry: StaticDataRegistry,
) -> None:
    state = _state(**{"000": _system("000", space_units={"p1": {"dreadnought": 1}},
                                     damaged_units={"space": {"p1": {"dreadnought": 1}}})})
    _hold(state, "p2", "ttfd")
    _space_cannon(state, roller="p2")
    state.pending_window = None  # Direct Hit is played in its own reaction window
    state.sustain_trace = [{"player": "p1", "base_type": "dreadnought", "count": 1, "by": "p2"}]
    params = {reaction_cards.WINDOW_KEY: {"ctx": {"player": "p1"}}}
    reactions_combat._direct_hit_outside_combat(state, registry, "p2", params, "dreadnought")
    assert not state.systems["000"].space_units.get("p1", {}).get("dreadnought")
    assert _scored(state, "p2") == ["ttfd"]


# ------------------------------------------------------------------ events: agenda


@ruling("C_objectives/dictate-policy/1")
def test_dictate_policy_at_the_start_of_the_agenda_phase() -> None:
    state = _state()
    state.phase = Phase.AGENDA
    state.agenda = AgendaPhaseState()
    state.decks.agenda_laws = {"a": "for", "b": "for", "c": "for"}
    _hold(state, "p1", "dp")
    objective_events.on_laws_changed(state)
    assert _scored(state) == ["dp"]
