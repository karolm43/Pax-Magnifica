"""The Clan of Saar — komplet komponentów frakcji (RULES.md 62.14) i rulingi F_saar.

Scenariusze przez prawdziwe API (ACTION, oferty, notka, setup): ``test_flows_saar.py``. Statusy
bez testu: ``tests/rulings_status.json``.
"""

from __future__ import annotations

from typing import Any

import pytest

from src.core import (
    faction_components,
    floating_structures,
    movement,
    objectives,
    offers,
    production,
    promissory_play,
    retreat,
    rules_hooks,
    tactical,
    triggers,
    unit_ops,
)
from src.core.combat import resolve_unit_variant
from src.core.fleet_pool import fleet_report
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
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
from src.core.hooks.factions import saar
from src.core.objective_progress import progress
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from src.core.strategy_cards.common import place_structure
from src.core.unit_ops import UnitCause
from tests import boosts
from tests.factions.completeness import missing_components
from tests.pax_kit import bound_registry
from tests.rulings import ruling

# Pierścień 1: 101 = dom Saar (11: Ragh, Lisisii), 102 = Vefutii (20), 103 = Thibah (21, p2),
# 104 = pole asteroid (44), 105 = Tarmann (22), 106 = gravity rift (41); 000 = Mecatol.
HOME, PLAIN, RIVAL, ASTEROID, FAR, RIFT = "101", "102", "103", "104", "105", "106"
RAGH, LISISII, VEFUTII, THIBAH, TARMANN = "ragh", "lisisii", "vefutii", "thibah", "tarmann"


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


@pytest.fixture(autouse=True)
def _bound(registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(registry)


def _state(other: str = "sol") -> GameState:
    """p1 = Saar (aktywny, dok pływający i transportowiec w domu), p2 = rywal z Thibah."""
    p1 = PlayerState(player_id="p1", color="red", faction="saar", home_position=HOME)
    p2 = PlayerState(player_id="p2", color="blue", faction=other, home_position=FAR)
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={"p1": p1, "p2": p2},
        systems={
            "000": SystemState(position="000", system_id="18"),
            HOME: SystemState(position=HOME, system_id="11",
                              planet_owners={RAGH: "p1", LISISII: "p1"},
                              space_units={"p1": {"carrier": 1, "spacedock": 1}}),
            PLAIN: SystemState(position=PLAIN, system_id="20"),
            RIVAL: SystemState(position=RIVAL, system_id="21", planet_owners={THIBAH: "p2"}),
            ASTEROID: SystemState(position=ASTEROID, system_id="44"),
            FAR: SystemState(position=FAR, system_id="22"),
            RIFT: SystemState(position=RIFT, system_id="41"),
        },
    )
    state.players["p1"].controlled_planets = [RAGH, LISISII]
    state.players["p2"].controlled_planets = [THIBAH]
    for p in state.players.values():
        p.cc_reinf = 8
        p.tactical_cc = 3
        p.fleet_cc = 3
    return state


def _offers(state: GameState, pid: str, label: str) -> list[Any]:
    return [o for o in triggers.offers_for(state, pid) if label in o.label]


def _accept(state: GameState, pid: str, label: str, params: dict[str, Any] | None = None
            ) -> GameState:
    offer = _offers(state, pid, label)[0]
    return triggers.accept_offer(state, pid, offer.id, params)


def _play(state: GameState, registry: StaticDataRegistry, kind: str, comp: str,
          params: dict[str, Any] | None = None, pid: str = "p1") -> GameState:
    after, _ = faction_components.play(state, registry, pid, kind, comp, params or {})
    return after


def _activate(state: GameState, registry: StaticDataRegistry, position: str,
              pid: str = "p1") -> GameState:
    state.active_player_id = pid
    return tactical.activate_system(state, grid_from_state(state, registry), position)


def test_saar_komplet(registry: StaticDataRegistry) -> None:
    assert missing_components(registry, "saar") == []


# ==================================================================== Floating Factory


@ruling("units:saar_spacedock#1")
def test_dok_stawiany_w_przestrzeni(registry: StaticDataRegistry) -> None:
    state = _state()
    system = state.systems[PLAIN]
    unit_ops.place_units(state, system, VEFUTII, "p1", "spacedock", 1)
    assert system.space_units["p1"] == {"spacedock": 1}
    assert not system.planet_units.get(VEFUTII, {}).get("p1")
    # Inni gracze stawiają dok na planecie jak zwykle.
    unit_ops.place_units(state, state.systems[RIVAL], THIBAH, "p2", "spacedock", 1)
    assert state.systems[RIVAL].planet_units[THIBAH]["p2"] == {"spacedock": 1}


@ruling("units:saar_spacedock#2", "F_saar/floating-factory/1")
def test_dok_rusza_sie_jak_statek_bez_puli_floty(registry: StaticDataRegistry) -> None:
    state = _activate(_state(), registry, PLAIN)
    grid = grid_from_state(state, registry)
    after = movement.move_fleet(state, grid, registry, HOME, {"spacedock": 1, "carrier": 1}, {},
                                "p1")
    assert after.systems[PLAIN].space_units["p1"] == {"spacedock": 1, "carrier": 1}
    assert fleet_report(after, PLAIN, "p1", registry).ships == {"carrier": 1}


@ruling("F_saar/floating-factory/6")
def test_dok_z_efektem_ruchu_statkow(registry: StaticDataRegistry) -> None:
    """Gravity Drive (+1 dla jednego statku) przenosi dok o 2 systemy."""
    state = _state()
    state.players["p1"].technologies = ["gd"]
    state.systems[HOME].space_units = {"p1": {"spacedock": 1}}
    state = _activate(state, registry, RIVAL)
    grid = grid_from_state(state, registry)
    with pytest.raises(ValueError):
        movement.move_fleet(state, grid, registry, HOME, {"spacedock": 1}, {}, "p1",
                            route=[HOME, PLAIN, RIVAL])
    after = movement.move_fleet(state, grid, registry, HOME, {"spacedock": 1}, {}, "p1",
                                gravity_drive=True, route=[HOME, PLAIN, RIVAL])
    assert after.systems[RIVAL].space_units["p1"] == {"spacedock": 1}


@ruling("F_saar/floating-factory/7")
def test_dok_rzuca_przy_wylocie_ze_szczeliny(registry: StaticDataRegistry) -> None:
    state = _state()
    state.systems[RIFT].space_units = {"p1": {"spacedock": 1}}
    state.systems[HOME].space_units = {}
    state = _activate(state, registry, FAR)
    grid = grid_from_state(state, registry)
    before = state.table_roll_seq
    after = movement.move_fleet(state, grid, registry, RIFT, {"spacedock": 1}, {}, "p1")
    assert after.table_roll_seq == before + 1  # rzut gravity rift dla doku


@ruling("units:saar_spacedock#2")
def test_dok_wycofuje_sie_jak_statek(registry: StaticDataRegistry) -> None:
    state = _state()
    state.systems[PLAIN].space_units = {"p1": {"carrier": 1, "spacedock": 1},
                                        "p2": {"destroyer": 1}}
    state.systems[HOME].space_units = {}
    state.active_player_id = "p2"
    state.active_system = PLAIN
    grid = grid_from_state(state, registry)
    after, result = retreat.perform_retreat(state, grid, registry, PLAIN, "p1", HOME)
    assert result.moved.get("spacedock") == 1
    assert after.systems[HOME].space_units["p1"]["spacedock"] == 1


@ruling("F_saar/floating-factory/16")
def test_dok_wycofuje_sie_z_samymi_mysliwcami_i_skilled_retreat(
    registry: StaticDataRegistry,
) -> None:
    """Odwrót z samymi myśliwcami zabiera dok; ścieżka Skilled Retreat (``retreat_in_place`` z
    listą celów, żeton tylko z rezerwy) również przenosi dok razem ze statkami."""
    def fight() -> GameState:
        state = _state()
        state.systems[PLAIN].space_units = {"p1": {"fighter": 2, "spacedock": 1},
                                            "p2": {"destroyer": 1}}
        state.systems[HOME].space_units = {}
        state.active_player_id = "p2"
        state.active_system = PLAIN
        return state

    state = fight()
    grid = grid_from_state(state, registry)
    after, result = retreat.perform_retreat(state, grid, registry, PLAIN, "p1", HOME)
    assert result.moved.get("spacedock") == 1
    assert after.systems[HOME].space_units["p1"]["spacedock"] == 1
    assert not after.systems[PLAIN].space_units.get("p1")
    skilled = fight()
    moved = retreat.retreat_in_place(skilled, grid, registry, PLAIN, "p1", HOME,
                                     destinations=[HOME], token_pools=False)
    assert moved.moved.get("spacedock") == 1
    assert skilled.systems[HOME].space_units["p1"]["spacedock"] == 1


@ruling("units:saar_spacedock#3", "F_saar/floating-factory/11", "F_saar/floating-factory/11.1",
        "technologies:ffac2#5")
def test_dok_bez_statkow_niszczony_po_wlocie_wroga(registry: StaticDataRegistry) -> None:
    """Wrogie statki wlatują do systemu z samym dokiem: dok ginie od razu (przed SCO)."""
    state = _state()
    state.systems[PLAIN].space_units = {"p1": {"spacedock": 1}}
    state.systems[FAR].space_units = {"p2": {"cruiser": 1}}
    state = _activate(state, registry, PLAIN, pid="p2")
    grid = grid_from_state(state, registry)
    after = movement.move_fleet(state, grid, registry, FAR, {"cruiser": 1}, {}, "p2",
                                route=[FAR, "000", PLAIN])
    assert not after.systems[PLAIN].space_units.get("p1")
    assert after.tactical_step is TacticalStep.MOVEMENT  # jeszcze przed Space Cannon Offense


@ruling("F_saar/floating-factory/11.2", "F_saar/floating-factory/8")
def test_dok_nie_ginie_bez_przylotu_ani_przy_przelocie(registry: StaticDataRegistry) -> None:
    state = _state()
    state.systems[PLAIN].space_units = {"p1": {"spacedock": 1}}
    # Ruch zakończony, a w systemie doku nie ma statków wroga (zniszczone w szczelinie / przelot).
    triggers.fire(state, GameEvent.SHIPS_MOVED, Moment.AFTER, subject="p2",
                  ctx={"player": "p2", "position": RIVAL, "from": FAR, "ships": {"cruiser": 1},
                       "route": [FAR, PLAIN, RIVAL]})
    triggers.fire(state, GameEvent.SHIPS_MOVED, Moment.AFTER, subject="p2",
                  ctx={"player": "p2", "position": PLAIN, "from": FAR, "ships": {}})
    assert state.systems[PLAIN].space_units["p1"] == {"spacedock": 1}


@ruling("F_saar/floating-factory/15", "F_saar/floating-factory/14")
def test_dok_ginie_na_koniec_walki_bez_statkow(registry: StaticDataRegistry) -> None:
    """Saar bez statków po walce, przeciwnik ma same myśliwce: dok ginie przed usunięciem
    myśliwców za capacity (COMBAT/END idzie przed sprawdzeniem pojemności)."""
    state = _state()
    state.systems[PLAIN].space_units = {"p1": {"spacedock": 1}, "p2": {"fighter": 2}}
    triggers.fire(state, GameEvent.COMBAT, Moment.END,
                  ctx={"kind": "space", "position": PLAIN, "winner": "p2"})
    assert not state.systems[PLAIN].space_units.get("p1")


@ruling("F_saar/floating-factory/15.1")
def test_dok_zostaje_gdy_obie_strony_bez_statkow(registry: StaticDataRegistry) -> None:
    state = _state()
    state.systems[PLAIN].space_units = {"p1": {"spacedock": 1}}
    triggers.fire(state, GameEvent.COMBAT, Moment.END,
                  ctx={"kind": "space", "position": PLAIN, "winner": ""})
    assert state.systems[PLAIN].space_units["p1"] == {"spacedock": 1}


@ruling("F_saar/floating-factory/13")
def test_direct_hit_na_ostatni_statek_niszczy_dok(registry: StaticDataRegistry) -> None:
    state = _state()
    system = state.systems[PLAIN]
    system.space_units = {"p1": {"spacedock": 1, "dreadnought": 1}, "p2": {"cruiser": 1}}
    unit_ops.remove_units(state, system, "space", "p1", "dreadnought", 1, UnitCause.DESTROYED)
    assert not system.space_units.get("p1")


@ruling("F_saar/floating-factory/13.1")
def test_straty_rundy_i_brak_wroga_nie_niszcza_doku(registry: StaticDataRegistry) -> None:
    """Straty przypisywane w rundzie są równoczesne (okno przypisywania - bez blokady), a
    zniszczenie ostatniego statku bez wrogich statków w systemie nie blokuje doku."""
    state = _state()
    system = state.systems[PLAIN]
    system.space_units = {"p1": {"spacedock": 1, "dreadnought": 1}, "p2": {"cruiser": 1}}
    state.pending_window = TimingWindow(window_type=WindowType.COMBAT_ASSIGN_HITS,
                                         queue=["p1", "p2"])
    unit_ops.remove_units(state, system, "space", "p1", "dreadnought", 1, UnitCause.DESTROYED)
    assert system.space_units["p1"] == {"spacedock": 1}
    lone = _state()
    lone.systems[PLAIN].space_units = {"p1": {"spacedock": 1, "dreadnought": 1}}
    unit_ops.remove_units(lone, lone.systems[PLAIN], "space", "p1", "dreadnought", 1,
                          UnitCause.DESTROYED)
    assert lone.systems[PLAIN].space_units["p1"] == {"spacedock": 1}


@ruling("F_saar/floating-factory/3")
def test_dok_produkuje_sily_naziemne_w_przestrzen_albo_na_planete(
    registry: StaticDataRegistry,
) -> None:
    state = _state()
    zones = production.allowed_ground_zones(state, registry, "p1", HOME)
    assert set(zones) == {RAGH, LISISII, "space"}
    assert production.producers(state, registry, "p1", HOME)[0].value == 5


@ruling("F_saar/floating-factory/9")
def test_dok_nie_jest_statkiem_w_walce(registry: StaticDataRegistry) -> None:
    """Dok nie jest celem trafień (Space Cannon, walka): nie jest statkiem."""
    from src.core.battle import combat_units

    state = _state()
    units = combat_units(state, grid_from_state(state, registry), registry, kind="space",
                         position=HOME, planet=None, player_id="p1")
    assert {u.base_type for u in units} == {"carrier"}


@ruling("F_saar/floating-factory/5", "F_saar/floating-factory/5.1")
def test_construction_dok_w_przestrzeni_systemu_planety(registry: StaticDataRegistry) -> None:
    state = _state()
    state.systems[PLAIN].planet_owners = {VEFUTII: "p1"}
    state.players["p1"].controlled_planets.append(VEFUTII)
    place_structure(state, "p1", VEFUTII, "spacedock")
    assert state.systems[PLAIN].space_units["p1"] == {"spacedock": 1}
    state.planet_attachments[VEFUTII] = ["dmz"]
    with pytest.raises(ValueError):
        place_structure(state, "p1", VEFUTII, "spacedock")


@ruling("F_saar/floating-factory/17", "C_objectives/improve-infrastructure/3",
        "C_objectives/protect-the-border/3")
def test_dok_nie_liczy_sie_do_struktur_poza_domem(registry: StaticDataRegistry) -> None:
    state = _state()
    state.systems[PLAIN].planet_owners = {VEFUTII: "p1"}
    state.systems[PLAIN].space_units = {"p1": {"spacedock": 1}}
    state.players["p1"].controlled_planets.append(VEFUTII)
    grid = grid_from_state(state, registry)
    assert progress(state, registry, grid, "p1", "infrastructure") == 0
    assert progress(state, registry, grid, "p1", "protect_border") == 0


@ruling("F_saar/floating-factory/2")
def test_dok_bez_limitu_w_systemie(registry: StaticDataRegistry) -> None:
    """Limit struktur na planetę nie dotyczy doku w przestrzeni: dwa doki z jednej planety."""
    state = _state()
    state.systems[PLAIN].planet_owners = {VEFUTII: "p1"}
    state.players["p1"].controlled_planets.append(VEFUTII)
    place_structure(state, "p1", VEFUTII, "spacedock")
    place_structure(state, "p1", VEFUTII, "spacedock")
    assert state.systems[PLAIN].space_units["p1"] == {"spacedock": 2}


@ruling("F_saar/floating-factory/4")
def test_dok_wlatuje_i_produkuje_w_tej_samej_akcji(registry: StaticDataRegistry) -> None:
    state = _activate(_state(), registry, PLAIN)
    grid = grid_from_state(state, registry)
    assert not production.producers(state, registry, "p1", PLAIN)
    after = movement.move_fleet(state, grid, registry, HOME, {"spacedock": 1, "carrier": 1}, {},
                                "p1")
    assert after.active_system == PLAIN
    producers = production.producers(after, registry, "p1", PLAIN)
    assert producers and producers[0].value == 5


@ruling("F_saar/floating-factory/10")
def test_dok_ginie_przed_brother_milor(registry: StaticDataRegistry) -> None:
    """Ostatni statek Saar zniszczony w walce: dok blokowany i zniszczony od razu, zanim agent Yin
    postawi myśliwce - myśliwce nie ratują doku."""
    from src.core.game_state import ActiveCombat

    state = _state(other="yin")
    state.players["p2"].leader_states = {"yinagent": "unlocked"}
    system = state.systems[PLAIN]
    system.space_units = {"p1": {"spacedock": 1, "cruiser": 1}, "p2": {"cruiser": 1}}
    state.active_player_id = "p2"
    state.active_system = PLAIN
    state.active_combat = ActiveCombat(kind="space", position=PLAIN, attacker="p2",
                                       defender="p1")
    unit_ops.remove_units(state, system, "space", "p1", "cruiser", 1, UnitCause.DESTROYED)
    assert not system.space_units.get("p1")  # dok zniszczony natychmiast
    assert boosts.names(state, registry, "p1") == ["Brother Milor"]  # agent dopiero teraz
    after = _accept(boosts.request(state, registry, "p1", "Brother Milor"), "p2", "Brother Milor")
    assert after.systems[PLAIN].space_units["p1"] == {"fighter": 2}  # bez doku


@ruling("F_saar/floating-factory/12")
def test_dok_nie_ginie_gdy_wrog_tylko_przelatuje(registry: StaticDataRegistry) -> None:
    """Wrogi krążownik przelatuje (prawdziwy ruch) przez Mecatol z samym dokiem do 102: dok nie
    blokuje przelotu (nie jest statkiem) i zostaje; ginie dopiero, gdy wrogie statki KOŃCZĄ ruch
    w jego systemie."""
    state = _state()
    state.systems["000"].space_units = {"p1": {"spacedock": 1}}
    state.systems[FAR].space_units = {"p2": {"cruiser": 1}}
    state = _activate(state, registry, PLAIN, pid="p2")
    grid = grid_from_state(state, registry)
    after = movement.move_fleet(state, grid, registry, FAR, {"cruiser": 1}, {}, "p2",
                                route=[FAR, "000", PLAIN])
    assert after.systems[PLAIN].space_units["p2"] == {"cruiser": 1}
    assert after.systems["000"].space_units["p1"] == {"spacedock": 1}
    ended = _state()
    ended.systems["000"].space_units = {"p1": {"spacedock": 1}}
    ended.systems[FAR].space_units = {"p2": {"cruiser": 1}}
    ended = _activate(ended, registry, "000", pid="p2")
    landed = movement.move_fleet(ended, grid, registry, FAR, {"cruiser": 1}, {}, "p2")
    assert not landed.systems["000"].space_units.get("p1")


@ruling("technologies:ffac2#1", "technologies:ffac2#2", "technologies:ffac2#3",
        "technologies:ffac2#4")
def test_floating_factory_2_dane_i_ruch(registry: StaticDataRegistry) -> None:
    unit = resolve_unit_variant(registry, "saar", ["ffac2"], "spacedock")
    assert unit is not None and unit.id == "saar_spacedock2"
    assert (unit.move_value, unit.capacity_value, unit.production_value) == (2, 5, 7)
    state = _state()
    state.players["p1"].technologies = ["ffac2"]
    assert floating_structures.floats(state, "p1", "spacedock")
    state = _activate(state, registry, RIVAL)
    after = movement.move_fleet(state, grid_from_state(state, registry), registry, HOME,
                                {"spacedock": 1}, {}, "p1", route=[HOME, PLAIN, RIVAL])
    assert after.systems[RIVAL].space_units["p1"]["spacedock"] == 1


# ============================================================================ Scavenge


def _invasion(state: GameState, position: str) -> None:
    state.invasion = InvasionState(position=position, attacker="p1",
                                   phase=InvasionPhase.ESTABLISH)


@ruling("abilities:scavenge#1", "F_saar/scavenge/1")
def test_scavenge_tg_za_kazda_planete(registry: StaticDataRegistry) -> None:
    from src.core import control

    state = _state()
    state.players["p1"].trade_goods = 0
    control.set_planet_control(state, RIVAL, THIBAH, "p1", registry)
    assert state.players["p1"].trade_goods == 1


@ruling("F_saar/scavenge/2", "F_saar/scavenge/2.1")
def test_scavenge_po_eksploracji_planety_niczyjej(registry: StaticDataRegistry) -> None:
    from src.core import control

    state = _state()
    state.players["p1"].trade_goods = 0
    _invasion(state, PLAIN)
    control.set_planet_control(state, PLAIN, VEFUTII, "p1", registry)
    assert state.players["p1"].trade_goods == 0  # najpierw eksploracja
    assert state.ability_notes == []  # T-0926: nothing gained yet, so no use to tell
    triggers.fire(state, GameEvent.PLANET_EXPLORED, Moment.AFTER, subject="p1",
                  ctx={"player": "p1", "planet": VEFUTII})
    assert state.players["p1"].trade_goods == 1
    assert [n["component"] for n in state.ability_notes] == ["abilities:scavenge"]


@ruling("F_saar/scavenge/3")
def test_scavenge_bez_tg_za_dom_na_starcie(registry: StaticDataRegistry) -> None:
    """Setup daje planety domowe (bez „zdobycia kontroli”) - Scavenge nic nie daje."""
    from src.core.faction_setup import apply_setup_to_state

    state = apply_setup_to_state(GameState(), player_id="p1", color="red",
                                 faction=registry.factions["saar"], home_position=HOME)
    assert set(state.systems[HOME].planet_owners) == {RAGH, LISISII}
    assert state.players["p1"].trade_goods == 0
    assert not _offers(state, "p1", "Scavenge")


# ============================================================================= Nomadic


@ruling("abilities:nomadic#1")
def test_nomadic_cele_bez_planet_domowych(registry: StaticDataRegistry) -> None:
    state = _state()
    state.systems[HOME].planet_owners = {RAGH: "p2", LISISII: "p2"}
    assert objectives.controls_home_planets(state, registry, "p1")
    rival = _state()
    rival.systems[FAR].planet_owners = {}
    rival.players["p2"].faction = "sol"
    assert not objectives.controls_home_planets(rival, registry, "p2")


# ======================================================================= Chaos Mapping


@ruling("technologies:cm#1", "F_saar/chaos-mapping/6")
def test_chaos_mapping_blokuje_aktywacje_pola_asteroid(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].technologies = ["cm"]
    state.systems[ASTEROID].space_units = {"p1": {"cruiser": 1}}
    with pytest.raises(ValueError, match="prevents"):
        _activate(state, registry, ASTEROID, pid="p2")
    # Sam Saar może; same jednostki niebędące statkami nie blokują (dok pływający).
    _activate(_state(), registry, ASTEROID)
    docks = _state()
    docks.players["p1"].technologies = ["cm"]
    docks.systems[ASTEROID].space_units = {"p1": {"spacedock": 1}}
    after = _activate(docks, registry, ASTEROID, pid="p2")
    assert after.active_system == ASTEROID


@ruling("F_saar/chaos-mapping/5")
def test_chaos_mapping_nie_chroni_przed_kartami(registry: StaticDataRegistry) -> None:
    """Zdolność zabrania tylko AKTYWACJI - jednostki w polu asteroid pozostają celem efektów."""
    state = _state()
    state.players["p1"].technologies = ["cm"]
    state.systems[ASTEROID].space_units = {"p1": {"cruiser": 1}}
    assert not rules_hooks.permits(rules_hooks.POINT_TACTICAL_ACTIVATION_BLOCKED, state, "p1",
                                   {"activator": "p2", "position": PLAIN})


@ruling("technologies:cm#2", "F_saar/chaos-mapping/2", "F_saar/chaos-mapping/1")
def test_chaos_mapping_produkcja_na_starcie_tury(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].technologies = ["cm"]
    triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1", ctx={"player": "p1"})
    after = _accept(state, "p1", "Chaos Mapping", {"position": HOME})
    grant = after.production_grant
    assert grant is not None and grant.units == 1 and grant.position == HOME
    assert "cm" not in after.players["p1"].exhausted_technologies  # bez wyczerpania


@ruling("F_saar/chaos-mapping/1.1", "F_saar/chaos-mapping/3")
def test_chaos_mapping_w_turze_pasu_i_ruch_po_produkcji(registry: StaticDataRegistry) -> None:
    """Oferta zależy tylko od startu tury (także tej, w której gracz spasuje); wyprodukowana
    jednostka stoi na planszy jak każda inna (może ruszyć w akcji taktycznej tej tury)."""
    state = _state()
    state.players["p1"].technologies = ["cm"]
    triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1", ctx={"player": "p1"})
    assert _offers(state, "p1", "Chaos Mapping")
    state = _state()
    state.systems[HOME].space_units["p1"]["cruiser"] = 1  # jednostka z Chaos Mapping
    after = _activate(state, registry, PLAIN)
    # Aktywacja otwiera okno „after you activate" (Captain Mendosa, RULES.md 29.2) — gracz
    # pasuje, zanim ruszy statki; bez tego ruch byłby poza kolejnością okien.
    for offer in list(after.pending_offers):
        after = triggers.decline_offer(after, offer.player_id, offer.id)
    assert after.pending_window is None
    moved = movement.move_fleet(after, grid_from_state(after, registry), registry, HOME,
                                {"cruiser": 1}, {}, "p1")
    assert moved.systems[PLAIN].space_units["p1"] == {"cruiser": 1}


@ruling("F_saar/chaos-mapping/4")
def test_chaos_mapping_bez_sarween_tools(registry: StaticDataRegistry) -> None:
    """Produkcja z Chaos Mapping nie jest użyciem PRODUCTION - Sarween Tools nie obniża kosztu."""
    state = _state()
    state.players["p1"].technologies = ["cm", "st"]
    triggers.fire(state, GameEvent.TURN, Moment.START, subject="p1", ctx={"player": "p1"})
    after = _accept(state, "p1", "Chaos Mapping", {"position": HOME})
    assert after.production_grant is not None and not after.production_grant.standalone
    assert rules_hooks.modify(rules_hooks.POINT_PRODUCTION_COST, after, "p1", 0, {}) == 0
    tactical_state = _activate(_state(), registry, HOME)  # zwykłe PRODUCTION doku: zniżka
    tactical_state.players["p1"].technologies = ["st"]
    assert rules_hooks.modify(rules_hooks.POINT_PRODUCTION_COST, tactical_state, "p1", 0, {}) == -1


# ===================================================================== Captain Mendosa


def _mendosa_state() -> GameState:
    """p2 aktywuje 102; jego niszczyciel (ruch 2) w 104, war sun Muaat... ruch 3 - krążownik
    Saar II? Najwyższy ruch na planszy daje statek p1 (Floating Factory się nie liczy)."""
    state = _state()
    state.players["p1"].leader_states = {"saaragent": "unlocked"}
    state.players["p1"].technologies = ["cr2"]  # Cruiser II: ruch 3
    state.systems[HOME].space_units = {"p1": {"cruiser": 1, "spacedock": 1}}
    state.systems[RIVAL].space_units = {"p2": {"dreadnought": 1}}
    return state


@ruling("leaders:saaragent#1", "F_saar/captain-mendosa/1")
def test_mendosa_podnosi_ruch_jednego_statku(registry: StaticDataRegistry) -> None:
    state = _activate(_mendosa_state(), registry, FAR, pid="p2")
    assert not _offers(state, "p1", "Captain Mendosa")  # cooperative: requested (54.15)
    state = boosts.request(state, registry, "p2", "Captain Mendosa")
    offer = _offers(state, "p1", "Captain Mendosa")[0]
    ship = saar.mendosa_inputs(state, registry, "p1", offer.ctx)[0]["options"][0]["value"]
    assert ship == f"{RIVAL}|dreadnought"
    state = _accept(state, "p1", "Captain Mendosa", {"ship": ship})
    assert state.players["p1"].leader_states["saaragent"] == "exhausted"
    grid = grid_from_state(state, registry)
    # Pancernik (ruch 1) leci o 3 systemy: 103 -> 102 -> 101 ... -> 105 przez Mecatol = 2.
    after = movement.move_fleet(state, grid, registry, RIVAL, {"dreadnought": 1}, {}, "p2",
                                route=[RIVAL, "000", FAR])
    assert after.systems[FAR].space_units["p2"] == {"dreadnought": 1}


@ruling("F_saar/captain-mendosa/1.1", "F_saar/captain-mendosa/1.2")
def test_mendosa_wartosc_bez_premii_po_aktywacji(registry: StaticDataRegistry) -> None:
    state = _mendosa_state()
    state.players["p1"].technologies = ["cr2", "gd"]  # Gravity Drive nie wchodzi do wartości
    assert saar.highest_move_value(state, registry) == 3


@ruling("F_saar/captain-mendosa/2")
def test_mendosa_nadpisuje_mglawice(registry: StaticDataRegistry) -> None:
    state = _mendosa_state()
    state.systems["106"] = SystemState(position="106", system_id="42")  # mgławica
    state.systems["106"].space_units = {"p2": {"carrier": 1}}
    state = _activate(state, registry, PLAIN, pid="p2")
    state = boosts.request(state, registry, "p2", "Captain Mendosa")
    state = _accept(state, "p1", "Captain Mendosa", {"ship": "106|carrier"})
    grid = grid_from_state(state, registry)
    value = movement._effective_move_value(state, grid, registry, "106", "carrier", "p2",
                                           boost=False, tempesta=False)
    assert value == 3


def test_mendosa_tylko_jeden_statek(registry: StaticDataRegistry) -> None:
    state = _mendosa_state()
    state.systems[RIVAL].space_units = {"p2": {"dreadnought": 2}}
    state = _activate(state, registry, FAR, pid="p2")
    state = boosts.request(state, registry, "p2", "Captain Mendosa")
    state = _accept(state, "p1", "Captain Mendosa", {"ship": f"{RIVAL}|dreadnought"})
    grid = grid_from_state(state, registry)
    with pytest.raises(ValueError, match="only 1 ship"):
        movement.move_fleet(state, grid, registry, RIVAL, {"dreadnought": 2}, {}, "p2",
                            route=[RIVAL, "000", FAR])
    after = movement.move_fleet(state, grid, registry, RIVAL, {"dreadnought": 1}, {}, "p2",
                                route=[RIVAL, "000", FAR])
    with pytest.raises(ValueError):  # premia zużyta - drugi pancernik już nie doleci
        movement.move_fleet(after, grid, registry, RIVAL, {"dreadnought": 1}, {}, "p2",
                            route=[RIVAL, "000", FAR])


# ===================================================================== Rowl Sarrig


@ruling("leaders:saarcommander#unlock")
def test_rowl_sarrig_odblokowanie_3_doki(registry: StaticDataRegistry) -> None:
    from src.core import leaders

    unlock = leaders.unlock_predicate(registry, "saarcommander")
    assert unlock is not None
    state = _state()
    state.systems[PLAIN].space_units = {"p1": {"spacedock": 1}}
    assert not unlock(state, registry, "p1")
    state.systems[FAR].space_units = {"p1": {"spacedock": 1}}
    assert unlock(state, registry, "p1")


@ruling("leaders:saarcommander#1")
def test_rowl_sarrig_mysliwce_do_innego_doku(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].leader_states = {"saarcommander": "unlocked"}
    state.systems[HOME].space_units["p1"]["fighter"] = 2
    state.systems[PLAIN].space_units = {"p1": {"spacedock": 1, "carrier": 1}}
    state.systems[RIVAL].space_units = {"p1": {"spacedock": 1}, "p2": {"cruiser": 1}}
    triggers.fire(state, GameEvent.UNITS_PRODUCED, Moment.AFTER, subject="p1",
                  ctx={"player": "p1", "position": HOME, "units": {"fighter": 2},
                       "zones": {"space": {"fighter": 2}}})
    offer = _offers(state, "p1", "Rowl Sarrig")[0]
    inputs = saar.rowl_inputs(state, registry, "p1", offer.ctx)
    dests = {o["meta"]["move"]["to"] for o in inputs[0]["options"]}
    assert dests == {PLAIN}  # dok w 103 jest zablokowany
    after = _accept(state, "p1", "Rowl Sarrig", {"moves": [f"space|fighter|0>{PLAIN}"]})
    assert after.systems[PLAIN].space_units["p1"]["fighter"] == 1
    assert after.systems[HOME].space_units["p1"]["fighter"] == 1


def test_rowl_sarrig_moves_a_fighter_placed_in_an_adjacent_system(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """T-0804: a fighter sent next door by PAX IE moves from where it is, without duplication."""
    state = _state()
    state.players["p1"].technologies = ["ie"]
    state.players["p1"].leader_states = {"saarcommander": "unlocked"}
    state.players["p1"].trade_goods = 5
    state.systems[HOME].space_units["p1"]["fighter"] = 1  # older fighter stays put
    # Second dock adjacent to the home system: structure for the Integrated Economy allowance
    # and a Rowl Sarrig destination outside the producing system.
    state.systems[PLAIN].space_units = {"p1": {"spacedock": 1}}
    state.active_player_id = "p1"
    state.active_system = HOME
    state.tactical_step = TacticalStep.PRODUCTION
    grid = grid_from_state(state, pax_registry)
    with bound_registry(pax_registry):
        assert production.integrated_economy_allowance(state, pax_registry, "p1") == 1
        produced = production.produce(
            state, grid, pax_registry, "p1",
            [production.ProductionOrder("fighter", 1)],
            adjacent=[production.AdjacentPlacement(PLAIN, "fighter", 1)],
        )
    assert produced.systems[PLAIN].space_units["p1"]["fighter"] == 1
    assert produced.systems[HOME].space_units["p1"]["fighter"] == 1
    assert _offers(produced, "p1", "Rowl Sarrig")
    done = _accept(produced, "p1", "Rowl Sarrig",
                   {"moves": [f"{PLAIN}@space|fighter|0>{HOME}"]})
    assert done.systems[PLAIN].space_units["p1"] == {"spacedock": 1}
    assert done.systems[HOME].space_units["p1"]["fighter"] == 2


@ruling("F_saar/rowl-sarrig/1")
def test_rowl_sarrig_nie_omija_blokady_produkcji(registry: StaticDataRegistry) -> None:
    """Commander przenosi tylko już wyprodukowane jednostki - produkcja w zablokowanym doku
    rządzi się zwykłymi regułami (statków nie wolno)."""
    state = _state()
    state.systems[HOME].space_units["p2"] = {"cruiser": 1}
    state.systems[HOME].space_units["p1"] = {"spacedock": 1}
    assert production.is_blockaded(state, "p1", HOME)


# =========================================================== Gurno Aggero (hero)


@ruling("leaders:saarhero#1", "leaders:saarhero#2", "leaders:saarhero#3",
        "F_saar/gurno-aggero-armageddon-relay/1")
def test_armageddon_relay(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].leader_states = {"saarhero": "unlocked"}
    state.systems[PLAIN].space_units = {"p2": {"fighter": 2, "cruiser": 1, "infantry": 1}}
    state.systems[PLAIN].planet_units = {VEFUTII: {"p2": {"infantry": 2, "mech": 1}}}
    assert HOME not in saar.armageddon_systems(state, "p1")  # dok nie sąsiaduje ze swoim
    after = _play(state, registry, "leader", "saarhero", {"position": PLAIN})
    system = after.systems[PLAIN]
    assert system.space_units["p2"] == {"cruiser": 1}
    assert system.planet_units[VEFUTII]["p2"] == {"mech": 1}
    assert after.players["p1"].leader_states["saarhero"] == "purged"
    note = after.ability_notes[-1]
    assert note["position"] == PLAIN
    assert note["victim"] == "p2"
    assert note["lost"] == {"fighter": 2, "infantry": 3}


def _armageddon_x89_state() -> GameState:
    """p2 owns X-89 and holds Vefutii with 2 infantry plus 2 fighters in space."""
    state = _state()
    state.players["p1"].leader_states = {"saarhero": "unlocked"}
    state.systems[PLAIN].space_units = {"p2": {"fighter": 2}}
    state.systems[PLAIN].planet_units = {VEFUTII: {"p2": {"infantry": 2}}}
    state.players["p2"].technologies = ["x89c4"]
    return state


def test_armageddon_relay_asks_x89_for_planet_infantry(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """T-0240: the hero's planet infantry asks the point; the fighters go directly.

    Accepting keeps ceil(2 / 2) infantry; the note names the real losses. Declining destroys both.
    """
    from src.core import offers

    for decline in (False, True):
        state = _armageddon_x89_state()
        grid = grid_from_state(state, pax_registry)
        with bound_registry(pax_registry):
            work = _play(state, pax_registry, "leader", "saarhero", {"position": PLAIN})
            offer = _offers(work, "p2", "X-89")[0]
            (form,) = offers.offer_view(work, pax_registry, offer)["inputs"]
            assert (form["min"], form["max"]) == (1, 1)
            if decline:
                done = offers.decline(work, grid, pax_registry, "p2", offer.id)
            else:
                done = offers.accept(
                    work, grid, pax_registry, "p2", offer.id,
                    {"survivors": [form["options"][0]["value"]]},
                )
        assert done.pending_destruction is None
        system = done.systems[PLAIN]
        assert system.space_units.get("p2", {}).get("fighter", 0) == 0  # fighters never ask
        if decline:
            assert system.planet_units[VEFUTII].get("p2", {}).get("infantry", 0) == 0
            assert done.ability_notes[-1]["lost"] == {"fighter": 2, "infantry": 2}
        else:
            assert system.planet_units[VEFUTII]["p2"]["infantry"] == 1
            assert done.ability_notes[-1]["lost"] == {"fighter": 2, "infantry": 1}


@ruling("leaders:saarhero#unlock")
def test_bohater_odblokowanie_3_cele(registry: StaticDataRegistry) -> None:
    from src.core import leaders

    unlock = leaders.unlock_predicate(registry, "saarhero")
    assert unlock is not None
    state = _state()
    assert not unlock(state, registry, "p1")


# ======================================================== Scavenger Zeta (mech)


@ruling("units:saar_mech#1", "F_saar/scavenger-zeta/1", "F_saar/scavenger-zeta/3")
def test_scavenger_zeta_deploy_za_tg_ze_scavenge(registry: StaticDataRegistry) -> None:
    from src.core import control

    state = _state()
    state.players["p1"].trade_goods = 0
    state.systems[RIVAL].planet_units = {THIBAH: {"p1": {"infantry": 1}}}
    control.set_planet_control(state, RIVAL, THIBAH, "p1", registry)
    assert state.players["p1"].trade_goods == 1  # Scavenge opłaca DEPLOY
    after = _accept(state, "p1", "Scavenger Zeta")
    assert after.systems[RIVAL].planet_units[THIBAH]["p1"] == {"infantry": 1, "mech": 1}
    assert after.players["p1"].trade_goods == 0


@ruling("F_saar/scavenger-zeta/2")
def test_scavenger_zeta_po_eksploracji(registry: StaticDataRegistry) -> None:
    from src.core import control

    state = _state()
    state.players["p1"].trade_goods = 2
    _invasion(state, PLAIN)
    control.set_planet_control(state, PLAIN, VEFUTII, "p1", registry)
    assert not _offers(state, "p1", "Scavenger Zeta")
    triggers.fire(state, GameEvent.PLANET_EXPLORED, Moment.AFTER, subject="p1",
                  ctx={"player": "p1", "planet": VEFUTII})
    assert _offers(state, "p1", "Scavenger Zeta")


# ======================================================================= Ragh's Call


def _ragh_state() -> GameState:
    """p2 ląduje na Thibah, którą trzyma Saar (piechota + uszkodzony mech)."""
    state = _state()
    state.systems[RIVAL].planet_owners = {THIBAH: "p1"}
    state.players["p1"].controlled_planets.append(THIBAH)
    state.players["p2"].controlled_planets = []
    state.systems[RIVAL].planet_units = {
        THIBAH: {"p1": {"infantry": 2, "mech": 1}, "p2": {"infantry": 3}},
    }
    state.systems[RIVAL].damaged_units = {THIBAH: {"p1": {"mech": 1}}}
    state.invasion = InvasionState(position=RIVAL, attacker="p2", phase=InvasionPhase.COMMIT,
                                   last_commit={THIBAH: {"infantry": 3}})
    state.active_player_id = "p2"
    state.active_system = RIVAL
    state.players["p2"].private.promissory_notes = ["ragh"]
    return state


@ruling("promissory_notes:ragh#1", "promissory_notes:ragh#2", "F_saar/raghs-call/1",
        "F_saar/raghs-call/3")
def test_raghs_call_zabiera_sily_saar(registry: StaticDataRegistry) -> None:
    state = _ragh_state()
    after, _ = promissory_play.play(state, registry, "p2", "ragh",
                                    {"planet": THIBAH, "destination": RAGH})
    assert after.systems[RIVAL].planet_units[THIBAH].get("p1", {}) == {}
    assert after.systems[HOME].planet_units[RAGH]["p1"] == {"infantry": 2, "mech": 1}
    assert after.systems[HOME].damaged_units[RAGH]["p1"] == {"mech": 1}
    assert "ragh" in after.players["p1"].private.promissory_notes  # wraca do Saar


@ruling("F_saar/raghs-call/2")
def test_raghs_call_pds_zostaje(registry: StaticDataRegistry) -> None:
    state = _ragh_state()
    state.systems[RIVAL].planet_units[THIBAH]["p1"]["pds"] = 1
    after, _ = promissory_play.play(state, registry, "p2", "ragh",
                                    {"planet": THIBAH, "destination": RAGH})
    assert after.systems[RIVAL].planet_units[THIBAH]["p1"] == {"pds": 1}


# ==================================================================== Deorbit Barrage


def _deorbit_state() -> GameState:
    """Statek Saar w polu asteroid 104; cel: Thibah (103, odległość 1) z siłami p2."""
    state = _state()
    state.players["p1"].breakthrough_unlocked = True
    state.players["p1"].trade_goods = 6
    state.systems[ASTEROID].space_units = {"p1": {"cruiser": 1}}
    state.systems[RIVAL].planet_units = {THIBAH: {"p2": {"infantry": 3, "mech": 1}}}
    state.rng_seed = 3
    return state


@ruling("breakthroughs:saarbt#1", "breakthroughs:saarbt#2", "F_saar/deorbit-barrage/1",
        "F_saar/deorbit-barrage/2", "F_saar/deorbit-barrage/3.1")
def test_deorbit_barrage_saar_przypisuje_trafienia(registry: StaticDataRegistry) -> None:
    state = _deorbit_state()
    assert THIBAH in saar.deorbit_planets(state, "p1")
    after = _play(state, registry, "breakthrough", "saarbt",
                  {"planet": THIBAH, "planets": [], "trade_goods": 6})
    assert after.players["p1"].trade_goods == 0
    assert after.players["p1"].breakthrough_exhausted
    offers = _offers(after, "p1", "Deorbit Barrage: assign hits")
    assert offers, "ziarno 3 daje trafienia"
    hits = len(saar.deorbit_assign_inputs(after, registry, "p1", offers[0].ctx))
    assert 0 < hits <= 6
    params = {f"hit{i + 1}": "p2|infantry" for i in range(hits)}
    done = _accept(after, "p1", "Deorbit Barrage: assign hits", params)
    left = done.systems[RIVAL].planet_units[THIBAH]["p2"].get("infantry", 0)
    assert left == max(0, 3 - hits)
    # T-0926: the play noted itself; assigning its hits is the same use, not a second one.
    notes = [n["detail"] for n in done.ability_notes if n["component"] == "breakthroughs:saarbt"]
    assert len(notes) == 1 and notes[0]


@ruling("F_saar/deorbit-barrage/3")
def test_deorbit_barrage_sustain_damage_wlasciciela(registry: StaticDataRegistry) -> None:
    state = _deorbit_state()
    state.active_effects = []
    from src.core import active_effects
    from src.core.game_events import Duration

    active_effects.add_effect(state, saar.DEORBIT_KEY, Duration.TURN, owner="p1",
                              data={"planet": THIBAH, "hits": 2})
    faction_components.ability_used(state, "p1", saar.DEORBIT_ASSIGN, "p1")
    state = _accept(state, "p1", "Deorbit Barrage: assign hits",
                    {"hit1": "p2|mech", "hit2": "p2|mech"})
    offer = _offers(state, "p2", "SUSTAIN DAMAGE")[0]
    inputs = saar.deorbit_sustain_inputs(state, registry, "p2", offer.ctx)
    assert inputs[0]["max"] == 1  # 1 nieuszkodzony mech
    after = _accept(state, "p2", "SUSTAIN DAMAGE", {"mech": 1})
    # 1 trafienie anulowane Sustain Damage, drugie niszczy (już uszkodzonego) mecha.
    assert after.systems[RIVAL].planet_units[THIBAH]["p2"].get("mech", 0) == 0


def _deorbit_hits(state: GameState, hits: int) -> GameState:
    """The state with a waiting Deorbit Barrage of ``hits`` on Thibah and the Saar to assign."""
    from src.core import active_effects
    from src.core.game_events import Duration

    state.active_effects = []
    active_effects.add_effect(state, saar.DEORBIT_KEY, Duration.TURN, owner="p1",
                              data={"planet": THIBAH, "hits": hits})
    faction_components.ability_used(state, "p1", saar.DEORBIT_ASSIGN, "p1")
    return state


def test_deorbit_barrage_asks_x89_for_the_assigned_ground_forces(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """T-0240: the assigned hits destroy p2's infantry; an X-89 owner keeps ceil(2 / 2) of them."""

    state = _deorbit_state()
    state.players["p2"].technologies = ["x89c4"]
    state = _deorbit_hits(state, 2)
    grid = grid_from_state(state, pax_registry)
    with bound_registry(pax_registry):
        work = _accept(state, "p1", "Deorbit Barrage: assign hits",
                       {"hit1": "p2|infantry", "hit2": "p2|infantry"})
        offer = _offers(work, "p2", "X-89")[0]
        (form,) = offers.offer_view(work, pax_registry, offer)["inputs"]
        assert (form["min"], form["max"]) == (1, 1)
        declined = offers.decline(work, grid, pax_registry, "p2", offer.id)
    assert declined.systems[RIVAL].planet_units[THIBAH]["p2"] == {"infantry": 1, "mech": 1}
    assert declined.pending_destruction is None

    kept = _deorbit_state()
    kept.players["p2"].technologies = ["x89c4"]
    kept = _deorbit_hits(kept, 2)
    with bound_registry(pax_registry):
        work = _accept(kept, "p1", "Deorbit Barrage: assign hits",
                       {"hit1": "p2|infantry", "hit2": "p2|infantry"})
        offer = _offers(work, "p2", "X-89")[0]
        (form,) = offers.offer_view(work, pax_registry, offer)["inputs"]
        done = offers.accept(work, grid, pax_registry, "p2", offer.id,
                             {"survivors": [o["value"] for o in form["options"]][:form["min"]]})
    assert done.pending_destruction is None
    assert done.systems[RIVAL].planet_units[THIBAH]["p2"] == {"infantry": 2, "mech": 1}


def test_deorbit_barrage_sustain_step_asks_x89_for_the_damaged_mech(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """T-0240: the mech uses SUSTAIN DAMAGE, the last hit asks X-89 and the mech survives."""

    state = _deorbit_state()
    state.players["p2"].technologies = ["x89c4"]
    state = _deorbit_hits(state, 2)
    grid = grid_from_state(state, pax_registry)
    with bound_registry(pax_registry):
        work = _accept(state, "p1", "Deorbit Barrage: assign hits",
                       {"hit1": "p2|mech", "hit2": "p2|mech"})
        offer = _offers(work, "p2", "SUSTAIN DAMAGE")[0]
        work = _accept(work, "p2", "SUSTAIN DAMAGE", {"mech": 1})
        offer = _offers(work, "p2", "X-89")[0]
        (form,) = offers.offer_view(work, pax_registry, offer)["inputs"]
        assert (form["min"], form["max"]) == (1, 1)
        done = offers.accept(work, grid, pax_registry, "p2", offer.id,
                             {"survivors": [o["value"] for o in form["options"]][:form["min"]]})
    assert done.pending_destruction is None
    assert done.systems[RIVAL].planet_units[THIBAH]["p2"].get("mech") == 1
    assert done.systems[RIVAL].damaged_units[THIBAH]["p2"]["mech"] == 1


def test_deorbit_barrage_poza_zasiegiem(registry: StaticDataRegistry) -> None:
    state = _deorbit_state()
    state.systems[ASTEROID].space_units = {}
    reason = faction_components.block_reason(state, registry, "p1", "breakthrough", "saarbt")
    assert reason is not None and "asteroid" in reason


# ============================================================ rulingi krzyżowe (C_technology)


@ruling("C_technology/dark-energy-tap/5")
def test_dok_nie_bada_zetonu_frontier(registry: StaticDataRegistry) -> None:
    from src.core.exploration_frontier import can_explore_frontier

    state = _state()
    state.systems[PLAIN].frontier_token = True
    state.systems[PLAIN].space_units = {"p1": {"spacedock": 1}}
    assert not can_explore_frontier(state, "p1", PLAIN)
    state.systems[PLAIN].space_units["p1"]["destroyer"] = 1  # statek z kroku Production
    assert can_explore_frontier(state, "p1", PLAIN)


@ruling("C_technology/magen-defense-grid-omega-omega/6.1")
def test_magen_piechota_przy_doku_w_przestrzeni(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].technologies = ["md"]  # Magen Defense Grid ΩΩ
    state.systems[HOME].planet_units = {RAGH: {"p1": {"pds": 1}}}
    after = _activate(state, registry, HOME, pid="p2")
    assert after.systems[HOME].space_units["p1"]["infantry"] == 1  # przy Floating Factory
    assert after.systems[HOME].planet_units[RAGH]["p1"]["infantry"] == 1  # przy PDS
