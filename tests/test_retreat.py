"""Testy odwrotów w walce kosmicznej (RULES.md 39.5): ogłoszenie, cele, wykonanie, żeton, API."""

from __future__ import annotations

from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import battle, damage, retreat
from src.core.event_store import EventStore
from src.core.game_state import (
    CombatStep,
    GameState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
    WindowType,
)
from src.core.hex_grid import HexGrid
from src.core.movement import CargoPickup
from src.core.registry import StaticDataRegistry
from tests.rulings import ruling


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _grid() -> HexGrid:
    """000 = aktywny; sąsiedzi: 101 (zwykły), 102 (mgławica), 103 (asteroidy), 104 (supernowa)."""
    grid = HexGrid()
    grid.place_system("000", "18", anomalies=set())
    grid.place_system("101", "20", anomalies=set())
    grid.place_system("102", "21", anomalies={"NEBULA"})
    grid.place_system("103", "22", anomalies={"ASTEROID_FIELD"})
    grid.place_system("104", "23", anomalies={"SUPERNOVA"})
    grid.build_edges()
    return grid


def _state(
    space: dict[str, dict[str, int]],
    *,
    presence: dict[str, dict[str, dict[str, int]]] | None = None,
    planet: dict[str, dict[str, int]] | None = None,
    owners: dict[str, str] | None = None,
) -> GameState:
    """Walka w 000 (p1 atakuje). ``presence`` = przestrzeń sąsiednich systemów {pos: {pid: ..}}."""
    center = SystemState(position="000", system_id="18")
    for pid, by_type in space.items():
        center.space_units[pid] = dict(by_type)
    for pid, by_type in (planet or {}).items():
        center.planet_units.setdefault("pl", {})[pid] = dict(by_type)
    center.planet_owners = dict(owners or {})
    systems = {"000": center}
    for pos, sid in (("101", "20"), ("102", "21"), ("103", "22"), ("104", "23")):
        system = SystemState(position=pos, system_id=sid)
        for pid, by_type in (presence or {}).get(pos, {}).items():
            system.space_units[pid] = dict(by_type)
        systems[pos] = system
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.SPACE_COMBAT,
        seating_order=["p1", "p2"],
        players={pid: PlayerState(player_id=pid, color=pid) for pid in ("p1", "p2")},
        systems=systems,
        rng_seed=1,
    )


def _everywhere(pid: str, unit: str = "destroyer") -> dict[str, dict[str, dict[str, int]]]:
    """Jednostka gracza w KAŻDYM sąsiednim systemie (żeby sprawdzić filtr anomalii)."""
    return {pos: {pid: {unit: 1}} for pos in ("101", "102", "103", "104")}


# --------------------------------------------------------------------- cele odwrotu


@ruling("R_nebula/notes/3", "R_supernova/rules-reference/1", "R_asteroid_field/rules-reference/1")
def test_destinations_need_presence_and_skip_anomalies() -> None:
    grid = _grid()
    state = _state({"p1": {"cruiser": 1}, "p2": {"cruiser": 1}}, presence=_everywhere("p2"))
    # Supernowa i asteroidy (bez Antimass) odpadają; do mgławicy wolno się wycofać (R_nebula
    # notes/3, decyzja użytkownika 2026-11-24).
    assert retreat.retreat_destinations(state, grid, "000", "p2") == ["101", "102"]
    assert retreat.retreat_destinations(state, grid, "000", "p1") == []  # brak obecności
    state.players["p2"].technologies = ["amd"]  # Antimass Deflectors (alias z danych)
    assert retreat.retreat_destinations(state, grid, "000", "p2") == ["101", "102", "103"]


def test_destination_with_enemy_ships_or_controlled_planet() -> None:
    grid = _grid()
    state = _state(
        {"p1": {"cruiser": 1}, "p2": {"cruiser": 1}},
        presence={"101": {"p2": {"destroyer": 1}, "p1": {"fighter": 1}}},
    )
    assert retreat.retreat_destinations(state, grid, "000", "p2") == []  # obcy statek w 101
    state.systems["101"].space_units.pop("p1")
    assert retreat.retreat_destinations(state, grid, "000", "p2") == ["101"]
    # Sama kontrolowana planeta też wystarcza.
    state2 = _state({"p1": {"cruiser": 1}, "p2": {"cruiser": 1}})
    state2.systems["101"].planet_owners = {"x": "p1"}
    assert retreat.retreat_destinations(state2, grid, "000", "p1") == ["101"]


# ------------------------------------------------------------------- przebieg walki


def test_no_destinations_skips_announce(registry: StaticDataRegistry) -> None:
    started = battle.start_combat(
        _state({"p1": {"cruiser": 1}, "p2": {"carrier": 1}}), _grid(), registry
    )
    assert started.active_combat is not None
    assert started.active_combat.step is CombatStep.ROLL
    assert started.pending_window is None


def test_announce_window_defender_first(registry: StaticDataRegistry) -> None:
    state = _state(
        {"p1": {"cruiser": 1}, "p2": {"carrier": 1}},
        presence={"101": {"p1": {"fighter": 1}}, "103": {"p2": {"fighter": 1}}},
    )
    state.players["p2"].technologies = ["amd"]
    started = battle.start_combat(state, _grid(), registry)
    combat = started.active_combat
    window = started.pending_window
    assert combat is not None and combat.step is CombatStep.ANNOUNCE
    assert window is not None and window.window_type is WindowType.COMBAT_RETREAT
    assert window.queue == ["p2", "p1"]
    with pytest.raises(ValueError, match="turn"):
        battle.announce_retreat(started, _grid(), "p1", announce=True)
    # Obrońca ogłasza odwrót → atakujący nie może już ogłosić (okno zamknięte), dalej rzuty.
    announced = battle.announce_retreat(started, _grid(), "p2", announce=True)
    assert announced.pending_window is None
    assert announced.active_combat is not None
    assert announced.active_combat.step is CombatStep.ROLL
    assert announced.active_combat.retreating == ["p2"]


def test_attacker_may_announce_when_defender_stays(registry: StaticDataRegistry) -> None:
    state = _state(
        {"p1": {"cruiser": 1}, "p2": {"carrier": 1}},
        presence={"101": {"p1": {"fighter": 1}}, "103": {"p2": {"fighter": 1}}},
    )
    state.players["p2"].technologies = ["amd"]
    grid = _grid()
    started = battle.start_combat(state, grid, registry)
    stayed = battle.announce_retreat(started, grid, "p2", announce=False)
    assert stayed.pending_window is not None  # teraz kolej atakującego
    attacked = battle.announce_retreat(stayed, grid, "p1", announce=True)
    assert attacked.pending_window is None
    assert attacked.active_combat is not None
    assert attacked.active_combat.retreating == ["p1"]


def _announced_and_rolled(
    registry: StaticDataRegistry, state: GameState, grid: HexGrid, pid: str
) -> GameState:
    """Ogłasza odwrót ``pid`` i rzuca tak, by NIKT nie miał trafień (prosto do kroku Retreat)."""
    started = battle.start_combat(state, grid, registry)
    window = started.pending_window
    assert window is not None
    current = started
    while current.pending_window is not None:
        responder = current.pending_window.current_responder
        assert responder is not None
        current = battle.announce_retreat(current, grid, responder, announce=responder == pid)
    for seed in range(1, 600):
        candidate = current.clone()
        candidate.rng_seed = seed
        rolled = battle.roll_round(candidate, grid, registry)
        if rolled.pending_window is None:
            return rolled
    raise AssertionError("no seed without hits")


def test_retreat_moves_ships_cargo_and_places_token(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = _state(
        {"p1": {"cruiser": 2}, "p2": {"carrier": 1, "fighter": 2, "infantry": 1, "cruiser": 1}},
        presence={"101": {"p2": {"fighter": 1}}},
    )
    rolled = _announced_and_rolled(registry, state, grid, "p2")
    combat = rolled.active_combat
    assert combat is not None and combat.step is CombatStep.RETREAT
    reinf = rolled.players["p2"].cc_reinf
    with pytest.raises(ValueError, match="cannot retreat"):
        battle.retreat_from_combat(rolled, grid, registry, "p2", "102")
    done = battle.retreat_from_combat(rolled, grid, registry, "p2", "101")
    # Carrier (capacity z danych) zabiera ładunek; w 000 nie zostaje nic z p2.
    assert done.systems["000"].space_units.get("p2") is None
    moved = done.systems["101"].space_units["p2"]
    assert moved["carrier"] == 1 and moved["cruiser"] == 1
    assert "p2" in done.systems["101"].command_tokens
    assert done.players["p2"].cc_reinf == reinf - 1
    final = done.active_combat
    assert final is not None and final.step is CombatStep.DONE
    assert final.winner == "p1"
    assert final.retreated == {"p2": "101"}
    assert final.log[-1]["phase"] == "RETREAT"


def test_cargo_without_capacity_is_removed(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = _state(
        {"p1": {"cruiser": 2}, "p2": {"cruiser": 1, "fighter": 2}},
        presence={"101": {"p2": {"destroyer": 1}}},
    )
    rolled = _announced_and_rolled(registry, state, grid, "p2")
    done = battle.retreat_from_combat(rolled, grid, registry, "p2", "101")
    assert done.systems["101"].space_units["p2"] == {"destroyer": 1, "cruiser": 1}
    entry = done.active_combat.log[-1] if done.active_combat else {}
    assert entry["losses"]["p2"] == {"fighter": 2}


def test_retreat_carries_damage(registry: StaticDataRegistry) -> None:
    grid = _grid()
    state = _state(
        {"p1": {"cruiser": 2}, "p2": {"dreadnought": 1}},
        presence={"101": {"p2": {"destroyer": 1}}},
    )
    damage.set_damaged(state.systems["000"], "space", "p2", "dreadnought", 1)
    rolled = _announced_and_rolled(registry, state, grid, "p2")
    done = battle.retreat_from_combat(rolled, grid, registry, "p2", "101")
    assert damage.damaged_count(done.systems["101"], "space", "p2", "dreadnought") == 1


def test_explicit_cargo_cannot_leave_units_with_free_capacity(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid()
    state = _state(
        {"p1": {"cruiser": 2}, "p2": {"carrier": 1, "fighter": 1}},
        presence={"101": {"p2": {"destroyer": 1}}},
    )
    rolled = _announced_and_rolled(registry, state, grid, "p2")
    with pytest.raises(ValueError, match="free capacity"):
        battle.retreat_from_combat(rolled, grid, registry, "p2", "101", cargo=[])
    with pytest.raises(ValueError, match="Not enough"):
        battle.retreat_from_combat(
            rolled, grid, registry, "p2", "101", cargo=[CargoPickup("fighter", 3)]
        )


def test_token_not_duplicated_and_pool_used_when_reinforcements_empty(
    registry: StaticDataRegistry,
) -> None:
    grid = _grid()
    state = _state(
        {"p1": {"cruiser": 2}, "p2": {"cruiser": 1}},
        presence={"101": {"p2": {"destroyer": 1}}},
    )
    state.players["p2"].cc_reinf = 0
    rolled = _announced_and_rolled(registry, state, grid, "p2")
    tactic = rolled.players["p2"].tactical_cc
    done = battle.retreat_from_combat(rolled, grid, registry, "p2", "101", token_pool="tactic")
    assert done.players["p2"].tactical_cc == tactic - 1
    # User decision 2026-11-30: manual pick or "Auto" (tactic -> fleet -> strategy).
    fleet = rolled.players["p2"].fleet_cc
    picked = battle.retreat_from_combat(rolled, grid, registry, "p2", "101", token_pool="fleet")
    assert picked.players["p2"].fleet_cc == fleet - 1
    auto = battle.retreat_from_combat(
        rolled, grid, registry, "p2", "101", token_pool=retreat.AUTO_POOL
    )
    assert auto.players["p2"].tactical_cc == tactic - 1
    retreat.require_choices(rolled, registry, "000", "p2", "101", None, retreat.AUTO_POOL)
    # Żeton już leży w 101 — drugi odwrót tam nie kładzie kolejnego.
    state2 = _state(
        {"p1": {"cruiser": 2}, "p2": {"cruiser": 1}},
        presence={"101": {"p2": {"destroyer": 1}}},
    )
    state2.systems["101"].command_tokens = ["p2"]
    rolled2 = _announced_and_rolled(registry, state2, grid, "p2")
    reinf = rolled2.players["p2"].cc_reinf
    done2 = battle.retreat_from_combat(rolled2, grid, registry, "p2", "101")
    assert done2.systems["101"].command_tokens == ["p2"]
    assert done2.players["p2"].cc_reinf == reinf


def test_retreat_does_not_happen_when_opponent_destroyed(
    registry: StaticDataRegistry,
) -> None:
    """O3: ogłoszony odwrót, ale przeciwnik stracił statki → walka kończy się bez odwrotu."""
    grid = _grid()
    state = _state(
        {"p1": {"fighter": 1}, "p2": {"dreadnought": 3}},
        presence={"101": {"p2": {"destroyer": 1}}},
    )
    started = battle.start_combat(state, grid, registry)
    announced = battle.announce_retreat(started, grid, "p2", announce=True)
    for seed in range(1, 600):
        candidate = announced.clone()
        candidate.rng_seed = seed
        rolled = battle.roll_round(candidate, grid, registry)
        combat = rolled.active_combat
        assert combat is not None
        if combat.pending_hits.get("p1", 0) >= 1 and combat.pending_hits.get("p2", 0) == 0:
            break
    else:
        raise AssertionError("no seed")
    after = battle.assign_combat_hits(
        rolled, grid, registry, "p1", sustain={}, destroy={"fighter": 1}, destroy_damaged={}
    )
    combat = after.active_combat
    assert combat is not None and combat.step is CombatStep.DONE
    assert combat.winner == "p2" and combat.retreated == {}
    assert after.systems["000"].space_units["p2"] == {"dreadnought": 3}


def test_ground_combat_has_no_announce(registry: StaticDataRegistry) -> None:
    state = _state(
        {},
        planet={"p1": {"infantry": 1}, "p2": {"infantry": 1}},
        presence={"101": {"p2": {"destroyer": 1}}},
    )
    state.tactical_step = TacticalStep.INVASION
    started = battle.start_combat(state, _grid(), registry, planet="pl")
    assert started.active_combat is not None
    assert started.active_combat.step is CombatStep.ROLL


# --------------------------------------------------------------------------- API


def test_api_retreat_flow(registry: StaticDataRegistry) -> None:
    state = _state(
        {"p1": {"cruiser": 1}, "p2": {"carrier": 1}},
        presence={"101": {"p2": {"destroyer": 1}}},
    )
    app = create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
    client = TestClient(app)
    assert client.post("/tactical/battle/start", json={}).status_code == 200
    view: dict[str, Any] = client.get("/tactical/battle").json()
    assert view["step"] == "ANNOUNCE"
    assert view["announcing"] == "p2"
    assert [o["position"] for o in view["retreatOptions"]["p2"]] == ["101"]
    assert view["retreatOptions"]["p1"] == []
    bad = client.post("/tactical/battle/announce-retreat", json={"faction": "p1"})
    assert bad.status_code == 422
    ok = client.post("/tactical/battle/announce-retreat", json={"faction": "p2"})
    assert ok.status_code == 200
    after: dict[str, Any] = client.get("/tactical/battle").json()
    assert after["step"] == "ROLL" and after["retreating"] == ["p2"]
    assert client.post(
        "/tactical/battle/retreat", json={"faction": "p2", "destination": "101"}
    ).status_code == 422  # jeszcze nie krok Retreat


def _full_load_state() -> GameState:
    """p2: one carrier (capacity 4) with 3 fighters and 3 infantry in space, empty reserve."""
    return _state(
        {"p1": {"cruiser": 2}, "p2": {"carrier": 1, "fighter": 3, "infantry": 3}},
        presence={"101": {"p2": {"destroyer": 1}}},
    )


@ruling("R_space_combat/notes/5.10", "R_space_combat/notes/5.11")
def test_api_retreat_requires_a_cargo_choice(registry: StaticDataRegistry) -> None:
    """User decision 2026-11-30: no auto-picked cargo when there is a real choice."""
    grid = _grid()
    rolled = _announced_and_rolled(registry, _full_load_state(), grid, "p2")
    with pytest.raises(ValueError, match="Choose which units"):
        retreat.require_choices(rolled, registry, "000", "p2", "101", None, None)
    load = retreat.retreat_load(rolled, registry, "000", "p2")
    assert load.capacity == 4 and not load.space_forced
    assert {i.base_type: i.count for i in load.items} == {"fighter": 3, "infantry": 3}
    chosen = [CargoPickup("infantry", 3), CargoPickup("fighter", 1)]
    retreat.require_choices(rolled, registry, "000", "p2", "101", chosen, None)
    done = battle.retreat_from_combat(rolled, grid, registry, "p2", "101", cargo=chosen)
    moved = done.systems["101"].space_units["p2"]
    assert moved["infantry"] == 3 and moved["fighter"] == 1


def test_default_cargo_is_a_legal_explicit_answer(registry: StaticDataRegistry) -> None:
    """The bot catalog sends the engine default as an explicit cargo list (HTTP parity)."""
    grid = _grid()
    rolled = _announced_and_rolled(registry, _full_load_state(), grid, "p2")
    cargo = retreat.default_cargo(rolled, registry, "000", "p2")

    assert {item.base_type: item.count for item in cargo} == {"infantry": 3, "fighter": 1}
    retreat.require_choices(rolled, registry, "000", "p2", "101", list(cargo), None)
    done = battle.retreat_from_combat(rolled, grid, registry, "p2", "101", cargo=list(cargo))
    moved = done.systems["101"].space_units["p2"]
    assert moved["infantry"] == 3 and moved["fighter"] == 1


def test_forced_cargo_needs_no_choice(registry: StaticDataRegistry) -> None:
    state = _state(
        {"p1": {"cruiser": 2}, "p2": {"carrier": 1, "fighter": 3}},
        presence={"101": {"p2": {"destroyer": 1}}},
    )
    retreat.require_choices(state, registry, "000", "p2", "101", None, None)


@ruling("R_space_combat/rules-reference/7.4")
def test_empty_reinforcements_player_chooses_the_pool(registry: StaticDataRegistry) -> None:
    state = _state(
        {"p1": {"cruiser": 2}, "p2": {"cruiser": 1}},
        presence={"101": {"p2": {"destroyer": 1}}},
    )
    state.players["p2"].cc_reinf = 0
    assert len(retreat.token_pool_choices(state, "101", "p2")) > 1
    with pytest.raises(ValueError, match="choose the pool"):
        retreat.require_choices(state, registry, "000", "p2", "101", None, None)
    retreat.require_choices(state, registry, "000", "p2", "101", None, "fleet")
    # The destination already holds the token: nothing to choose.
    state.systems["101"].command_tokens = ["p2"]
    assert retreat.token_pool_choices(state, "101", "p2") == []


def test_api_retreat_rejects_a_missing_pool_choice(registry: StaticDataRegistry) -> None:
    for seed in range(1, 60):
        state = _state(
            {"p1": {"cruiser": 1}, "p2": {"carrier": 1}},
            presence={"101": {"p2": {"destroyer": 1}}},
        )
        state.players["p2"].cc_reinf = 0
        state.rng_seed = seed
        app = create_app(registry=registry, store=EventStore(":memory:"), initial_state=state)
        client = TestClient(app)
        assert client.post("/tactical/battle/start", json={}).status_code == 200
        assert client.post(
            "/tactical/battle/announce-retreat", json={"faction": "p2"}
        ).status_code == 200
        view: dict[str, Any] = client.get("/tactical/battle").json()
        assert view["retreatOptions"]["p2"][0]["tokenPools"] == ["tactic", "fleet", "strategy"]
        for side in ("p1", "p2"):
            client.post("/tactical/battle/roll", json={"faction": side})
        view = client.get("/tactical/battle").json()
        if view["step"] == "RETREAT":
            break
    else:
        raise AssertionError("no seed without hits")
    assert view["retreatLoad"]["faction"] == "p2"
    body = {"faction": "p2", "destination": "101"}
    refused = client.post("/tactical/battle/retreat", json=body)
    assert refused.status_code == 422 and "choose the pool" in refused.text
    ok = client.post("/tactical/battle/retreat", json={**body, "tokenPool": "fleet"})
    assert ok.status_code == 200


def test_surviving_ship_with_an_empty_named_pool_is_a_retreat_refusal(
    registry: StaticDataRegistry,
) -> None:
    """The late pool refusal of ``retreat_in_place`` (at token placement) has the same type
    and text as the one of ``validate_retreat``; the route answers 422 with that text."""
    grid = _grid()
    state = _state(
        {"p1": {"cruiser": 2}, "p2": {"cruiser": 1}},
        presence={"101": {"p2": {"destroyer": 1}}},
    )
    rolled = _announced_and_rolled(registry, state, grid, "p2")
    player = rolled.players["p2"]
    player.cc_reinf = 0
    player.tactical_cc, player.fleet_cc = 1, 0  # the named "fleet" pool is empty
    text = "Your fleet pool has no command token."
    with pytest.raises(retreat.RetreatRefusedError) as early:
        retreat.validate_retreat(rolled, grid, registry, "000", "p2", "101", token_pool="fleet")
    with pytest.raises(retreat.RetreatRefusedError) as late:
        retreat.retreat_in_place(
            rolled.clone(), grid, registry, "000", "p2", "101", token_pool="fleet"
        )
    assert str(early.value) == str(late.value) == text
    app = create_app(registry=registry, store=EventStore(":memory:"), initial_state=rolled)
    refused = TestClient(app).post(
        "/tactical/battle/retreat",
        json={"faction": "p2", "destination": "101", "tokenPool": "fleet"},
    )
    assert refused.status_code == 422 and refused.json()["detail"] == text


def test_retreat_lost_to_a_gravity_rift_with_an_empty_named_pool_succeeds(
    registry: StaticDataRegistry,
) -> None:
    """``retreat_in_place`` checks the named pool only at token placement: when a gravity
    rift at the combat system destroys every retreating ship, no token is placed, so
    naming an empty pool is not refused (``validate_retreat`` is stricter)."""
    grid = HexGrid()
    grid.place_system("000", "18", anomalies={"GRAVITY_RIFT"})
    grid.place_system("101", "20", anomalies=set())
    grid.place_system("102", "21", anomalies=set())
    grid.build_edges()
    state = _state(
        {"p1": {"cruiser": 2}, "p2": {"cruiser": 1}},
        presence={"101": {"p2": {"destroyer": 1}}},
    )
    rolled = _announced_and_rolled(registry, state, grid, "p2")
    player = rolled.players["p2"]
    player.cc_reinf = 0
    player.tactical_cc, player.fleet_cc = 1, 0  # the named "fleet" pool is empty
    # The read-only check is strict here (it does not roll the rift)...
    with pytest.raises(retreat.RetreatRefusedError, match="fleet pool has no command token"):
        retreat.validate_retreat(rolled, grid, registry, "000", "p2", "101", token_pool="fleet")
    # ...while execution succeeds on a seed where the rift takes the cruiser.
    done = None
    for seed in range(1, 600):
        candidate = rolled.clone()
        candidate.rng_seed = seed
        try:
            attempt = battle.retreat_from_combat(
                candidate, grid, registry, "p2", "101", token_pool="fleet"
            )
        except ValueError:
            continue  # the cruiser survived the rift: the empty pool really is refused
        if "cruiser" not in attempt.systems["101"].space_units.get("p2", {}):
            done = attempt
            break
    assert done is not None, "no seed where the rift destroys the retreating cruiser"
    assert "p2" not in done.systems["101"].command_tokens  # nothing arrived: no token placed
    assert done.players["p2"].fleet_cc == 0
