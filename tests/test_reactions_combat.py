"""Testy kart reakcji w walce (RULES.md 53.5.c): okna, zagrywalność i efekty na silniku."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.api.state_service import StateService
from src.core import (
    action_cards,
    active_effects,
    battle,
    board_graph,
    card_hold,
    command_tokens,
    damage,
    offers,
    reaction_cards,
    reaction_pause,
    reaction_window,
    rules_hooks,
    step_settle,
    triggers,
)
from src.core.event_store import EventStore
from src.core.game_events import GameEvent, Moment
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
from src.core.registry import StaticDataRegistry
from tests.rulings import ruling


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


@pytest.fixture(scope="module")
def grid() -> HexGrid:
    """000 = aktywny; sąsiedzi: 101 (zwykły), 102 (mgławica), 103 (asteroidy), 104 (supernowa)."""
    g = HexGrid()
    g.place_system("000", "18", anomalies=set())
    g.place_system("101", "20", anomalies=set())
    g.place_system("102", "21", anomalies={"NEBULA"})
    g.place_system("103", "22", anomalies={"ASTEROID_FIELD"})
    g.place_system("104", "23", anomalies={"SUPERNOVA"})
    g.build_edges()
    return g


@pytest.fixture(autouse=True)
def _bound_grid(grid: HexGrid) -> Iterator[None]:
    previous = board_graph.grid_provider()
    board_graph.bind_grid_provider(lambda: grid)
    yield
    board_graph.bind_grid_provider(previous)


def _state(
    p1: dict[str, int],
    p2: dict[str, int],
    *,
    hand1: list[str] | None = None,
    hand2: list[str] | None = None,
    presence: dict[str, dict[str, dict[str, int]]] | None = None,
    ground: tuple[dict[str, int], dict[str, int]] | None = None,
    seed: int = 1,
) -> GameState:
    """Układ do walki w 000 (p1 atakuje). ``ground`` = piechota na planecie ``pl``."""
    center = SystemState(position="000", system_id="18")
    if ground is None:
        center.space_units = {"p1": dict(p1), "p2": dict(p2)}
    else:
        center.planet_units = {"pl": {"p1": dict(ground[0]), "p2": dict(ground[1])}}
        center.planet_owners = {"pl": "p2"}
    systems = {"000": center}
    for pos, sid in (("101", "20"), ("102", "21"), ("103", "22"), ("104", "23")):
        system = SystemState(position=pos, system_id=sid)
        for pid, by_type in (presence or {}).get(pos, {}).items():
            system.space_units[pid] = dict(by_type)
        systems[pos] = system
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        active_system="000",
        tactical_step=TacticalStep.SPACE_COMBAT if ground is None else TacticalStep.INVASION,
        seating_order=["p1", "p2"],
        players={pid: PlayerState(player_id=pid, color=pid) for pid in ("p1", "p2")},
        systems=systems,
        rng_seed=seed,
    )
    state.players["p1"].private.action_cards = list(hand1 or [])
    state.players["p2"].private.action_cards = list(hand2 or [])
    return state


def _start(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, planet: str | None = None
) -> GameState:
    return battle.start_combat(state, grid, registry, planet)


def _row(state: GameState, registry: StaticDataRegistry, player: str, card: str) -> dict[str, Any]:
    rows = action_cards.playability(state, registry, player)
    return next(row for row in rows if row["card_id"] == card)


def _can(state: GameState, registry: StaticDataRegistry, player: str, card: str) -> bool:
    return bool(_row(state, registry, player, card)["playable"])


def _play(
    state: GameState,
    registry: StaticDataRegistry,
    player: str,
    card: str,
    params: dict[str, Any] | None = None,
) -> GameState:
    new, implemented = action_cards.play_action_card(state, registry, player, card, params)
    assert implemented
    assert card not in new.players[player].private.action_cards
    return new


def _destroy_all_required(
    state: GameState, grid: HexGrid, registry: StaticDataRegistry, pid: str
) -> GameState:
    """Przypisuje straty graczowi: niszczy nieuszkodzone jednostki, ile trzeba (bez Sustain)."""
    required = battle.required_hits(state, grid, registry, pid)
    destroy: dict[str, int] = {}
    for unit in battle.side_units(state, grid, registry, pid):
        take = min(unit.count - unit.damaged, required)
        if take > 0:
            destroy[unit.base_type] = take
            required -= take
    return battle.assign_combat_hits(
        state, grid, registry, pid, sustain={}, destroy=destroy, destroy_damaged={}
    )


def _assign_state(
    grid: HexGrid, registry: StaticDataRegistry, hand1: list[str], hand2: list[str]
) -> GameState:
    """Walka dreadnoughtów 5 na 5 w kroku ASSIGN, obaj mają trafienia do pokrycia."""
    for seed in range(1, 200):
        state = _state(
            {"dreadnought": 5}, {"dreadnought": 5}, hand1=hand1, hand2=hand2, seed=seed
        )
        state = _start(state, grid, registry)
        assert state.active_combat is not None and state.active_combat.step is CombatStep.ROLL
        state = battle.roll_round(state, grid, registry)
        combat = state.active_combat
        assert combat is not None
        if (
            combat.step is CombatStep.ASSIGN
            and combat.pending_hits.get("p1", 0) > 0
            and combat.pending_hits.get("p2", 0) > 0
        ):
            return state
    raise AssertionError("no seed produced hits on both sides")


# ------------------------------------------------------------------------- okna


@ruling("R_space_combat/rules-reference/2.1", "R_space_combat/rules-reference/8")
def test_okno_startu_rundy_na_pierwszym_kroku_rundy(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    """Start rundy = pierwszy krok rundy, otwarty dopóki krok nie zostanie podjęty (T-0311):
    AFB w rundzie 1, pierwsza odpowiedź Announce (bez AFB / rundy 2+), sam rzut, gdy kolejka
    odwrotów jest pusta; po decline'ach okno już nie wraca w kroku ROLL."""

    def round_start_open(s: GameState) -> bool:
        return any(
            w.event is GameEvent.COMBAT_ROUND and w.moment is Moment.START
            for w in reaction_cards.open_windows(s)
        )

    # Runda 1 z AFB: okno przed rzutem AFB, razem ze startem walki.
    afb_state = _start(_state({"destroyer": 1}, {"fighter": 1}), grid, registry)
    assert afb_state.active_combat is not None and afb_state.active_combat.step is CombatStep.AFB
    assert round_start_open(afb_state)
    assert any(
        w.event is GameEvent.COMBAT and w.moment is Moment.START
        for w in reaction_cards.open_windows(afb_state)
    )
    resolved = battle.resolve_afb(afb_state, grid, registry)
    assert not round_start_open(resolved)  # AFB rzucone: pierwszy krok podjęty
    # Runda 1 bez AFB i bez kolejki odwrotów: okno w kroku ROLL (do rzutu).
    state = _start(_state({"cruiser": 1}, {"cruiser": 1}), grid, registry)
    assert state.active_combat is not None and state.active_combat.step is CombatStep.ROLL
    assert round_start_open(state)
    # Runda 1 z kolejką odwrotów: okno przed pierwszą odpowiedzią Announce...
    announce_state = _start(
        _state({"cruiser": 1}, {"cruiser": 1}, presence={"101": {"p1": {"destroyer": 1}}}),
        grid, registry,
    )
    assert announce_state.active_combat is not None
    assert announce_state.active_combat.step is CombatStep.ANNOUNCE
    assert round_start_open(announce_state)
    # ...a po decline'ie (pierwszy krok podjęty) nie wraca w kroku ROLL.
    declined = battle.announce_retreat(announce_state, grid, "p1", announce=False)
    assert declined.active_combat is not None
    assert declined.active_combat.step is CombatStep.ROLL
    assert not round_start_open(declined)
    # Walka naziemna: okno przed rzutem.
    ground = _start(
        _state({}, {}, ground=({"infantry": 2}, {"infantry": 2})), grid, registry, planet="pl"
    )
    assert ground.active_combat is not None and ground.active_combat.step is CombatStep.ROLL
    assert round_start_open(ground)
    state.active_combat.step = CombatStep.DONE
    # Po ostatniej rundzie zostaje tylko „end of a combat round” (Emergency Repairs), nie start.
    assert not round_start_open(state)
    outside = reaction_cards.open_windows(_state({"cruiser": 1}, {"cruiser": 1}))
    assert not any(w.event in (GameEvent.COMBAT, GameEvent.COMBAT_ROUND) for w in outside)


# ------------------------------------------------------------------------- Morale Boost


def test_morale_boost_dodaje_jeden_do_rzutow_i_wygasa(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _start(
        _state({"cruiser": 2}, {"cruiser": 2}, hand1=["mb1", "mb2"], hand2=["mb3"]), grid, registry
    )
    assert _can(state, registry, "p1", "mb1") and _can(state, registry, "p2", "mb3")
    new = _play(state, registry, "p1", "mb1")
    assert not _can(new, registry, "p1", "mb2")  # druga kopia nie daje +2
    mine = battle.side_units(new, grid, registry, "p1")[0]
    theirs = battle.side_units(new, grid, registry, "p2")[0]
    assert mine.modifier == 1 and mine.hits_on == mine.base_hits_on - 1
    assert theirs.modifier == 0
    rolled = battle.roll_round(new, grid, registry)
    assert rolled.active_combat is not None
    assert rolled.active_combat.rolls["p1"][0]["modifier"] == 1
    triggers.fire(new, GameEvent.COMBAT_ROUND, Moment.END)
    assert battle.side_units(new, grid, registry, "p1")[0].modifier == 0


def test_morale_boost_nie_dziala_na_afb_i_poza_walka(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _start(_state({"destroyer": 1}, {"fighter": 1}, hand1=["mb1"]), grid, registry)
    assert state.active_combat is not None and state.active_combat.step is CombatStep.AFB
    # Krok AFB to pierwszy krok rundy 1: okno startu rundy jest otwarte PRZED rzutem AFB
    # (T-0311) - sama karta nadal nie działa na rzuty AFB (poniżej i morale-boost/3).
    assert _can(state, registry, "p1", "mb1")
    outside = _state({"cruiser": 1}, {"cruiser": 1}, hand1=["mb1"])
    assert not _can(outside, registry, "p1", "mb1")
    with pytest.raises(ValueError, match="no open window"):
        action_cards.play_action_card(outside, registry, "p1", "mb1")


@ruling("R_space_combat/rules-reference/2.1", "C_action_cards/morale-boost/3")
def test_morale_boost_zagrany_przed_afb_dziala_na_rzuty_rundy(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    """Morale Boost zagrane w oknie przed AFB (T-0311): rzutów AFB nie zmienia (morale-boost/3),
    ale +1 obowiązuje rzuty tej rundy (efekt przeżywa koniec kroku AFB)."""
    state = _afb_state(grid, registry, ["mb1"])
    assert state.active_combat is not None and state.active_combat.step is CombatStep.AFB
    played = _play(state, registry, "p1", "mb1")
    plain_afb = battle.resolve_afb(state, grid, registry)
    boosted_afb = battle.resolve_afb(played, grid, registry)
    plain_combat, boosted_combat = plain_afb.active_combat, boosted_afb.active_combat
    assert plain_combat is not None and boosted_combat is not None
    assert boosted_combat.log[0]["hits"] == plain_combat.log[0]["hits"]  # AFB bez zmian
    assert boosted_combat.log[0]["rolls"] == plain_combat.log[0]["rolls"]
    # Zwykłe AFB: trafienia tylko w myśliwce (p2 ma 1) - przypisuje je właściciel.
    need = battle.required_hits(boosted_afb, grid, registry, "p2")
    assigned = battle.assign_combat_hits(
        boosted_afb, grid, registry, "p2", sustain={}, destroy={"fighter": need},
        destroy_damaged={},
    )
    combat = assigned.active_combat
    assert combat is not None and combat.step is CombatStep.ROLL
    assert battle.side_units(assigned, grid, registry, "p1")[0].modifier == 1
    rolled = battle.roll_round(assigned, grid, registry)
    rolled_combat = rolled.active_combat
    assert rolled_combat is not None
    assert all(e["modifier"] == 1 for e in rolled_combat.rolls["p1"])


# ------------------------------------------------------------------------- Fighter Prototype


def test_fighter_prototype_daje_plus_dwa_tylko_myśliwcom_w_pierwszej_rundzie(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _start(
        _state({"fighter": 2, "cruiser": 1}, {"cruiser": 1}, hand1=["f_prototype"]), grid, registry
    )
    new = _play(state, registry, "p1", "f_prototype")
    by_type = {u.base_type: u for u in battle.side_units(new, grid, registry, "p1")}
    assert by_type["fighter"].modifier == 2
    assert by_type["cruiser"].modifier == 0
    # Druga runda: karta niezagrywalna („the FIRST round").
    assert state.active_combat is not None
    state.active_combat.round = 2
    assert not _can(state, registry, "p1", "f_prototype")


def test_fighter_prototype_wymaga_myśliwców(grid: HexGrid, registry: StaticDataRegistry) -> None:
    state = _start(_state({"cruiser": 1}, {"cruiser": 1}, hand1=["f_prototype"]), grid, registry)
    assert not _can(state, registry, "p1", "f_prototype")


@ruling("R_space_combat/rules-reference/2.1")
def test_fighter_prototype_zagrany_przed_afb_dziala_po_afb(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    """Fighter Prototype zagrane przed AFB (T-0311) nie ginie z myśliwcami: AFB p2 (niszczyciele)
    faktycznie zabija myśliwce p1, a +2 obowiązuje te, które przeżyły, w rzutach rundy."""
    state: GameState | None = None
    for seed in range(1, 200):
        probe_state = _start(
            _state(
                {"fighter": 4, "cruiser": 1}, {"destroyer": 2, "cruiser": 1},
                hand1=["f_prototype"], seed=seed,
            ),
            grid, registry,
        )
        assert probe_state.active_combat is not None
        assert probe_state.active_combat.step is CombatStep.AFB
        probe = battle.resolve_afb(probe_state, grid, registry)
        probe_combat = probe.active_combat
        # AFB p2 trafia w myśliwce p1: ginie 1-3 z 4 (przynajmniej jeden przeżywa rundę).
        if probe_combat is not None and 1 <= probe_combat.pending_hits.get("p1", 0) <= 3:
            state = probe_state
            break
    assert state is not None
    played = _play(state, registry, "p1", "f_prototype")
    resolved = battle.resolve_afb(played, grid, registry)
    need = battle.required_hits(resolved, grid, registry, "p1")  # AFB trafia tylko w myśliwce
    assert 1 <= need <= 3
    assigned = battle.assign_combat_hits(
        resolved, grid, registry, "p1", sustain={}, destroy={"fighter": need},
        destroy_damaged={},
    )
    combat = assigned.active_combat
    assert combat is not None and combat.step is CombatStep.ROLL
    by_type = {u.base_type: u for u in battle.side_units(assigned, grid, registry, "p1")}
    assert by_type["fighter"].count == 4 - need > 0  # AFB faktycznie zabrał myśliwce
    assert by_type["fighter"].modifier == 2  # a bonus działa na ocalałe
    rolled = battle.roll_round(assigned, grid, registry)
    rolled_combat = rolled.active_combat
    assert rolled_combat is not None
    fighter_rolls = [e for e in rolled_combat.rolls["p1"] if e["baseType"] == "fighter"]
    assert fighter_rolls and all(e["modifier"] == 2 for e in fighter_rolls)


@ruling("R_space_combat/rules-reference/3.1", "C_action_cards/morale-boost/3")
def test_morale_boost_i_fighter_prototype_wygasaja_gdy_afb_konczy_walke(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    """Gdy krok AFB kończy walkę (T-0311 attempt 2), efekty rundy zagrane przed AFB wygasają na
    końcu walki - nie wyciekają do następnej (druga kopia Morale Boost znów jest zagrywalna)."""
    state: GameState | None = None
    for seed in range(1, 200):
        probe_state = _start(
            _state(
                {"destroyer": 2, "carrier": 1, "fighter": 2}, {"fighter": 2},
                hand1=["mb1", "mb2", "f_prototype"], seed=seed,
            ),
            grid, registry,
        )
        assert probe_state.active_combat is not None
        assert probe_state.active_combat.step is CombatStep.AFB
        probe = battle.resolve_afb(probe_state, grid, registry)
        probe_combat = probe.active_combat
        if probe_combat is not None and probe_combat.log[0]["hits"].get("p1", 0) >= 2:
            state = probe_state
            break
    assert state is not None
    played = _play(_play(state, registry, "p1", "mb1"), registry, "p1", "f_prototype")
    resolved = battle.resolve_afb(played, grid, registry)
    need = battle.required_hits(resolved, grid, registry, "p2")  # oba myśliwce p2 giną od AFB
    assert need == 2
    done = battle.assign_combat_hits(
        resolved, grid, registry, "p2", sustain={}, destroy={"fighter": need},
        destroy_damaged={},
    )
    combat = done.active_combat
    assert combat is not None and combat.step is CombatStep.DONE and combat.winner == "p1"
    assert not active_effects.has_effect(done, "p1", "action_cards:mb1")
    assert not active_effects.has_effect(done, "p1", "action_cards:f_prototype")
    # Następna walka: druga kopia Morale Boost jest znów zagrywalna, bez przecieku +1/+2.
    done.systems["000"].space_units["p2"] = {"cruiser": 1}
    following = _start(done, grid, registry)
    assert _can(following, registry, "p1", "mb2")
    by_type = {u.base_type: u for u in battle.side_units(following, grid, registry, "p1")}
    assert by_type["destroyer"].modifier == 0 and by_type["fighter"].modifier == 0


# ------------------------------------------------------------------------- Emergency Repairs


def test_emergency_repairs_naprawia_wszystkie_jednostki(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _state({"dreadnought": 3}, {"cruiser": 1}, hand1=["emergency"], hand2=["emergency"])
    damage.set_damaged(state.systems["000"], "space", "p1", "dreadnought", 2)
    state = _start(state, grid, registry)
    assert _can(state, registry, "p1", "emergency")
    assert not _can(state, registry, "p2", "emergency")  # p2 nie ma uszkodzeń
    new = _play(state, registry, "p1", "emergency")
    assert damage.damaged_count(new.systems["000"], "space", "p1", "dreadnought") == 0
    assert battle.side_units(new, grid, registry, "p1")[0].damaged == 0
    assert damage.damaged_count(state.systems["000"], "space", "p1", "dreadnought") == 2


def test_emergency_repairs_na_koniec_ostatniej_rundy(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    """„At the start or END of a combat round”: po ostatniej rundzie (krok DONE) też wolno."""
    state = _state({"dreadnought": 2}, {"cruiser": 1}, hand1=["emergency"])
    state = _start(state, grid, registry)
    assert state.active_combat is not None
    state.active_combat.step = CombatStep.DONE
    state.active_combat.winner = "p1"
    state.active_combat.outcome = "winner"
    damage.set_damaged(state.systems["000"], "space", "p1", "dreadnought", 1)
    assert _can(state, registry, "p1", "emergency")
    new = _play(state, registry, "p1", "emergency")
    assert damage.damaged_count(new.systems["000"], "space", "p1", "dreadnought") == 0


# ------------------------------------------------------------------------- Skilled Retreat


def test_skilled_retreat_przenosi_statki_konczy_walke_remisem(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _start(
        _state({"cruiser": 2}, {"cruiser": 1}, hand1=["s_retreat1"], hand2=["s_retreat2"]),
        grid, registry,
    )
    assert _can(state, registry, "p1", "s_retreat1")
    implemented, inputs = action_cards.card_inputs(state, registry, "p1", "s_retreat1")
    assert implemented
    # Supernowa i asteroidy odpadają; mgławica (102) dozwolona - R_nebula notes/2.
    assert [o["value"] for o in inputs[0]["options"]] == ["101", "102"]
    reinforcements = command_tokens.reinforcements(state, "p1")
    new = _play(state, registry, "p1", "s_retreat1", {"destination": "101"})
    combat = new.active_combat
    assert combat is not None
    assert combat.step is CombatStep.DONE and combat.outcome == "draw" and combat.winner is None
    assert new.systems["000"].space_units.get("p1", {}) == {}
    assert new.systems["101"].space_units["p1"] == {"cruiser": 2}
    assert "p1" in new.systems["101"].command_tokens
    assert new.systems["000"].space_units["p2"] == {"cruiser": 1}
    assert state.systems["000"].space_units["p1"] == {"cruiser": 2}  # wejściowy stan nietknięty
    assert command_tokens.reinforcements(new, "p1") == reinforcements - 1  # żeton z rezerwy
    assert new.chronicle.battles and new.chronicle.battles[-1]["winner"] is None


def test_skilled_retreat_bledy_i_blokady(grid: HexGrid, registry: StaticDataRegistry) -> None:
    state = _start(
        _state(
            {"cruiser": 1}, {"cruiser": 1}, hand1=["s_retreat1"],
            presence={"101": {"p2": {"cruiser": 1}}, "102": {"p2": {"cruiser": 1}}},
        ),
        grid, registry,
    )
    # Jedyne legalne cele (101, mgławica 102) zajmują statki przeciwnika - niezagrywalna.
    row = _row(state, registry, "p1", "s_retreat1")
    assert not row["playable"]
    open_state = _start(
        _state({"cruiser": 1}, {"cruiser": 1}, hand1=["s_retreat1"]), grid, registry
    )
    with pytest.raises(ValueError, match="cannot move to system"):
        action_cards.play_action_card(
            open_state, registry, "p1", "s_retreat1", {"destination": "104"}  # supernowa
        )
    with pytest.raises(ValueError, match="Choose an adjacent system"):
        action_cards.play_action_card(open_state, registry, "p1", "s_retreat1", {})


@ruling("R_space_combat/rules-reference/8", "R_space_combat/rules-reference/4")
def test_skilled_retreat_i_morale_w_rundzie_2_przed_announce_retreats(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    """Rundy 2+ zaczynają się od Announce Retreats (R_space_combat 8): okno startu rundy jest
    otwarte przed pierwszą odpowiedzią, więc Skilled Retreat i Morale Boost da się zagrać
    w rundzie 2, zanim ktoś ogłosi odwrót (T-0311)."""
    state: GameState | None = None
    for seed in range(1, 200):
        current = _start(
            _state(
                {"cruiser": 2}, {"cruiser": 2}, hand1=["mb1", "s_retreat1"],
                presence={"101": {"p1": {"destroyer": 1}}}, seed=seed,
            ),
            grid, registry,
        )
        combat = current.active_combat
        assert combat is not None and combat.step is CombatStep.ANNOUNCE
        current = battle.announce_retreat(current, grid, "p1", announce=False)
        current = battle.roll_round(current, grid, registry)
        for pid in ("p2", "p1"):
            combat = current.active_combat
            if combat is not None and combat.step is CombatStep.ASSIGN and (
                combat.pending_hits.get(pid, 0) > 0
            ):
                current = _destroy_all_required(current, grid, registry, pid)
        combat = current.active_combat
        if combat is not None and combat.round == 2 and combat.step is CombatStep.ANNOUNCE:
            state = current
            break
    assert state is not None
    assert _can(state, registry, "p1", "s_retreat1")
    assert _can(state, registry, "p1", "mb1")
    new = _play(state, registry, "p1", "s_retreat1", {"destination": "101"})
    combat = new.active_combat
    assert combat is not None and combat.step is CombatStep.DONE and combat.outcome == "draw"


@ruling("C_action_cards/skilled-retreat/1", "C_action_cards/skilled-retreat/2")
def test_morale_boost_wygasa_przy_remisie_skilled_retreat(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    """Skilled Retreat kończy walkę remisem bez fazy końca rundy (T-0311 attempt 2): efekty
    Duration.COMBAT_ROUND sedzącej strony wygasają w ``end_combat_as_draw``, bez przecieku."""
    state = _start(
        _state({"cruiser": 1}, {"cruiser": 1}, hand1=["s_retreat1"], hand2=["mb3"]),
        grid, registry,
    )
    boosted = _play(state, registry, "p2", "mb3")
    assert active_effects.has_effect(boosted, "p2", "action_cards:mb3")
    drawn = _play(boosted, registry, "p1", "s_retreat1", {"destination": "101"})
    combat = drawn.active_combat
    assert combat is not None and combat.step is CombatStep.DONE and combat.outcome == "draw"
    assert not active_effects.has_effect(drawn, "p2", "action_cards:mb3")


# ------------------------------------------------------------------------- Reveal Prototype


def test_reveal_prototype_wydaje_zasoby_i_bada_ulepszenie(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _state(
        {"carrier": 1, "cruiser": 1}, {"cruiser": 1}, hand1=["reveal_prototype"],
        hand2=["reveal_prototype"],
    )
    state.players["p1"].technologies = ["amd", "gd"]  # dwa niebieskie symbole dla Carrier II
    state.players["p1"].trade_goods = 4
    state = _start(state, grid, registry)
    assert _can(state, registry, "p1", "reveal_prototype")
    assert not _can(state, registry, "p2", "reveal_prototype")  # brak zasobów i technologii
    implemented, inputs = action_cards.card_inputs(state, registry, "p1", "reveal_prototype")
    assert implemented
    assert [o["value"] for o in inputs[0]["options"]] == ["cv2"]  # tylko typ z walki (carrier)
    assert inputs[0]["kind"] == "info"
    played = _play(state, registry, "p1", "reveal_prototype", {})
    # Technologię i zapłatę wybiera się po zagraniu, w oknie badania (tylko pasujące ulepszenia).
    offer = next(o for o in played.pending_offers if "research_cost" in o.ctx)
    view = offers.offer_view(played, registry, offer)["inputs"][0]["research"]
    statuses = {row["id"]: row["status"] for row in view["tree"]}
    assert statuses["dd2"] == "locked" and view["cost"] == 4

    def answer(tech: str, trade_goods: int) -> GameState:
        payload = {"tech": tech, "skips": [], "planets": [], "trade_goods": trade_goods}
        return triggers.accept_offer(played, "p1", offer.id, {"research": payload})

    with pytest.raises(ValueError, match="Spend at least 4"):
        answer("cv2", 3)
    with pytest.raises(ValueError, match="cannot be researched"):
        answer("dd2", 4)
    new = answer("cv2", 4)
    assert "cv2" in new.players["p1"].technologies
    assert new.players["p1"].trade_goods == 0
    # Carrier II jest teraz używanym wariantem w walce.
    assert any(u.unit_id == "carrier2" for u in battle.side_units(new, grid, registry, "p1"))


def test_reveal_prototype_niezagrywalna_bez_czterech_zasobow(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _state({"carrier": 1}, {"cruiser": 1}, hand1=["reveal_prototype"])
    state.players["p1"].technologies = ["amd", "gd"]
    state.players["p1"].trade_goods = 3
    state = _start(state, grid, registry)
    assert not _can(state, registry, "p1", "reveal_prototype")


# ------------------------------------------------------------------------- Rout


def test_rout_wymusza_odwrot_atakujacego(grid: HexGrid, registry: StaticDataRegistry) -> None:
    state = _start(
        _state(
            {"cruiser": 1}, {"cruiser": 1}, hand1=["rout"], hand2=["rout"],
            presence={"101": {"p1": {"destroyer": 1}}},
        ),
        grid, registry,
    )
    combat = state.active_combat
    assert combat is not None and combat.step is CombatStep.ANNOUNCE
    assert _can(state, registry, "p2", "rout")  # obrońca
    assert not _can(state, registry, "p1", "rout")  # „if you are the defender"
    new = _play(state, registry, "p2", "rout")
    assert new.active_combat is not None
    assert new.active_combat.retreating == ["p1"]
    assert new.active_combat.step is CombatStep.ROLL and new.pending_window is None
    rolled = battle.roll_round(new, grid, registry)  # walka toczy się dalej
    assert rolled.active_combat is not None and rolled.active_combat.rolls


def test_rout_bez_celu_odwrotu_niezagrywalny(grid: HexGrid, registry: StaticDataRegistry) -> None:
    # Atakujący nie ma obecności w sąsiednich systemach - nie ma gdzie się wycofać.
    state = _start(
        _state(
            {"cruiser": 1}, {"cruiser": 1}, hand2=["rout"],
            presence={"101": {"p2": {"destroyer": 1}}},
        ),
        grid, registry,
    )
    assert not _can(state, registry, "p2", "rout")


# ------------------------------------------------------------------------- Intercept


def test_intercept_anuluje_ogloszony_odwrot(grid: HexGrid, registry: StaticDataRegistry) -> None:
    state = _start(
        _state(
            {"cruiser": 1}, {"cruiser": 1}, hand1=["intercept"], hand2=["intercept"],
            presence={"101": {"p1": {"destroyer": 1}}},
        ),
        grid, registry,
    )
    assert not _can(state, registry, "p2", "intercept")  # nikt jeszcze nie ogłosił odwrotu
    announced = battle.announce_retreat(state, grid, "p1", announce=True)
    combat = announced.active_combat
    assert combat is not None and combat.retreating == ["p1"] and combat.step is CombatStep.ROLL
    assert _can(announced, registry, "p2", "intercept")
    assert not _can(announced, registry, "p1", "intercept")  # „your opponent declares"
    new = _play(announced, registry, "p2", "intercept")
    assert new.active_combat is not None and new.active_combat.retreating == []
    assert not any(
        w.event is GameEvent.RETREAT_DECLARED for w in reaction_cards.open_windows(new)
    )


def test_intercept_w_kroku_wykonania_odwrotu_zaczyna_kolejna_runde(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _start(
        _state(
            {"cruiser": 1}, {"cruiser": 1}, hand2=["intercept"],
            presence={"101": {"p1": {"destroyer": 1}}},
        ),
        grid, registry,
    )
    state = battle.announce_retreat(state, grid, "p1", announce=True)
    state = battle.roll_round(state, grid, registry)
    combat = state.active_combat
    assert combat is not None
    # Obaj mogą mieć 0 trafień; wymuszamy sytuację „odwrót czeka na wykonanie".
    combat.step = CombatStep.RETREAT
    combat.pending_hits = {}
    state.pending_window = None
    assert _can(state, registry, "p2", "intercept")
    new = _play(state, registry, "p2", "intercept")
    assert new.active_combat is not None
    assert new.active_combat.retreating == []
    assert new.active_combat.round == combat.round + 1
    assert new.active_combat.step in (CombatStep.ANNOUNCE, CombatStep.ROLL)


def test_odwrot_emituje_zdarzenie_retreat_declared(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    from src.core.game_events import EVENT_INFO

    assert EVENT_INFO[GameEvent.RETREAT_DECLARED].emitted_by == "battle.announce_retreat"


# ------------------------------------------------------------------------- Shields Holding


@ruling("C_action_cards/shields-holding/1")
def test_shields_holding_anuluje_do_dwoch_trafien(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _assign_state(grid, registry, ["sh1"], ["sh2"])
    combat = state.active_combat
    assert combat is not None
    before = combat.pending_hits["p2"]
    assert _can(state, registry, "p2", "sh2") and _can(state, registry, "p1", "sh1")
    new = _play(state, registry, "p2", "sh2", {"count": 2})
    assert new.active_combat is not None
    assert new.active_combat.pending_hits["p2"] == max(0, before - 2)
    assert new.active_combat.pending_hits["p1"] == combat.pending_hits["p1"]
    with pytest.raises(ValueError, match="at most 2"):
        action_cards.play_action_card(state, registry, "p2", "sh2", {"count": 3})
    # Prawdziwe przypisanie: tyle trafień do pokrycia, ile zostało.
    required = battle.required_hits(new, grid, registry, "p2")
    assert required == max(0, before - 2)
    assigned = _destroy_all_required(new, grid, registry, "p2")
    assert assigned.active_combat is not None
    assert assigned.active_combat.pending_hits["p2"] == 0


@ruling("C_action_cards/shields-holding/6")
def test_shields_holding_tylko_przed_przypisaniem(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _assign_state(grid, registry, ["sh1"], ["sh2"])
    state = _destroy_all_required(state, grid, registry, "p2")  # p2 już przypisał
    assert not _can(state, registry, "p2", "sh2")
    ground = _start(
        _state({}, {}, hand1=["sh1"], ground=({"infantry": 3}, {"infantry": 3})),
        grid, registry, "pl",
    )
    assert not _can(ground, registry, "p1", "sh1")  # nie w walce naziemnej


# ------------------------------------------------------------------------- Courageous to the End


def _courageous_played(grid: HexGrid, registry: StaticDataRegistry) -> GameState:
    state = _start(
        _state(
            {"cruiser": 1},
            {"cruiser": 1, "carrier": 1, "dreadnought": 1},
            hand1=["courageous"],
        ),
        grid, registry,
    )
    assert not _can(state, registry, "p1", "courageous")  # none of p1's ships was destroyed
    combat = state.active_combat
    assert combat is not None
    combat.destroyed_ships = [{"player": "p1", "base_type": "cruiser", "hits_on": 1}]
    assert _can(state, registry, "p1", "courageous")
    implemented, inputs = action_cards.card_inputs(state, registry, "p1", "courageous")
    assert implemented and [o["value"] for o in inputs[0]["options"]] == ["cruiser"]
    return _play(state, registry, "p1", "courageous", {"ship": "cruiser"})


def test_courageous_przeciwnik_wybiera_niszczone_statki(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    new = _courageous_played(grid, registry)  # combat value 1: both dice hit
    assert new.table_roll is not None and new.table_roll["kind"] == "courageous"
    assert len(new.table_roll["dice"]) == 2
    assert new.active_combat is not None and new.active_combat.destroyed_ships == []
    # Nothing is destroyed yet: the opponent has a mandatory choice and combat waits for it.
    assert new.systems["000"].space_units["p2"] == {"cruiser": 1, "carrier": 1, "dreadnought": 1}
    offer = next(o for o in new.pending_offers if o.player_id == "p2")
    assert offer.mandatory and offer.ctx["hits"] == 2
    with pytest.raises(ValueError):
        battle.roll_round(new, grid, registry)
    done = triggers.accept_offer(new, "p2", offer.id, {"ships": ["dreadnought#0", "cruiser#0"]})
    assert done.systems["000"].space_units["p2"] == {"carrier": 1}
    resumed = battle.resume_after_triggers(done, grid, registry)
    assert resumed.active_combat is not None and resumed.active_combat.step is CombatStep.ROLL


def test_courageous_auto_niszczy_najtansze_statki(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    new = _courageous_played(grid, registry)
    offer = next(o for o in new.pending_offers if o.player_id == "p2")
    done = triggers.accept_offer(new, "p2", offer.id, {})  # omitted = "Auto"
    assert done.systems["000"].space_units["p2"] == {"dreadnought": 1}


def test_courageous_slad_zniszczenia_powstaje_w_prawdziwej_rundzie(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _assign_state(grid, registry, ["courageous"], [])
    assert not _can(state, registry, "p1", "courageous")
    state = _destroy_all_required(state, grid, registry, "p2")  # obrońca traci statki
    combat = state.active_combat
    assert combat is not None
    lost = [e for e in combat.destroyed_ships if e["player"] == "p2"]
    assert lost and lost[0]["hits_on"] == 5 and lost[0]["base_type"] == "dreadnought"
    # p2 stracił statki, ale to p1 ma kartę - Courageous dotyczy WŁASNYCH strat (SELF).
    assert not _can(state, registry, "p1", "courageous")


# ------------------------------------------------------------------------- Direct Hit


def _sustain_state(
    grid: HexGrid, registry: StaticDataRegistry, hand1: list[str], hand2: list[str]
) -> GameState:
    """Obrońca (p2) przypisał trafienia Sustain Damage; atakujący (p1) jeszcze przypisuje."""
    state = _assign_state(grid, registry, hand1, hand2)
    sustain = min(battle.required_hits(state, grid, registry, "p2"), 5)
    state = battle.assign_combat_hits(
        state, grid, registry, "p2", sustain={"dreadnought": sustain}, destroy={},
        destroy_damaged={},
    )
    assert state.active_combat is not None
    assert state.active_combat.step is CombatStep.ASSIGN
    return state


def test_direct_hit_niszczy_statek_ktory_uzyl_sustain(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _sustain_state(grid, registry, ["dh1"], [])
    combat = state.active_combat
    assert combat is not None and combat.sustained_ships
    used = int(combat.sustained_ships[0]["count"])
    count_before = state.systems["000"].space_units["p2"]["dreadnought"]
    damaged_before = damage.damaged_count(state.systems["000"], "space", "p2", "dreadnought")
    assert damaged_before == used
    assert _can(state, registry, "p1", "dh1")
    new = _play(state, registry, "p1", "dh1", {"ship": "dreadnought"})
    assert new.systems["000"].space_units["p2"]["dreadnought"] == count_before - 1
    assert damage.damaged_count(new.systems["000"], "space", "p2", "dreadnought") == (
        damaged_before - 1
    )
    assert new.active_combat is not None
    remaining = sum(int(e["count"]) for e in new.active_combat.sustained_ships)
    assert remaining == used - 1
    with pytest.raises(ValueError, match="no open window|did not use"):
        action_cards.play_action_card(
            _state({"cruiser": 1}, {"cruiser": 1}, hand1=["dh1"]), registry, "p1", "dh1",
            {"ship": "cruiser"},
        )


def test_direct_hit_niezagrywalny_na_wlasny_sustain(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _sustain_state(grid, registry, [], ["dh2"])
    assert not _can(state, registry, "p2", "dh2")  # „another player's ship"


# ------------------------------------------------------------------------- Reflective Shielding


def test_reflective_shielding_dodaje_dwa_trafienia_przeciwnikowi(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _sustain_state(grid, registry, [], ["reflective"])
    combat = state.active_combat
    assert combat is not None
    before = combat.pending_hits["p1"]
    assert _can(state, registry, "p2", "reflective")
    new = _play(state, registry, "p2", "reflective", {})
    assert new.active_combat is not None
    assert new.active_combat.pending_hits["p1"] == before + 2
    required = battle.required_hits(new, grid, registry, "p1")
    assert required == min(before + 2, 5)
    assigned = _destroy_all_required(new, grid, registry, "p1")  # prawdziwe przypisanie
    assert assigned.active_combat is not None
    assert assigned.active_combat.pending_hits.get("p1", 0) == 0


def test_reflective_niezagrywalny_gdy_przeciwnik_juz_przypisal(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _sustain_state(grid, registry, ["reflective"], [])
    assert not _can(state, registry, "p1", "reflective")  # p1 nie używał Sustain Damage


def _last_sustains(
    grid: HexGrid, registry: StaticDataRegistry, hand1: list[str], hand2: list[str]
) -> GameState:
    """Obrońca (p2) niszczy statki (część zostaje), atakujący (p1) - OSTATNI - pokrywa trafienia
    Sustain Damage."""
    for seed in range(1, 200):
        state = _start(
            _state({"dreadnought": 5}, {"dreadnought": 5}, hand1=hand1, hand2=hand2, seed=seed),
            grid, registry,
        )
        state = battle.roll_round(state, grid, registry)
        hits = state.active_combat.pending_hits if state.active_combat is not None else {}
        if 0 < hits.get("p2", 0) < 5 and 0 < hits.get("p1", 0) <= 5:
            break
    else:
        raise AssertionError("no seed left p2 with ships")
    state = _destroy_all_required(state, grid, registry, "p2")
    sustain = min(battle.required_hits(state, grid, registry, "p1"), 5)
    return battle.assign_combat_hits(
        state, grid, registry, "p1", sustain={"dreadnought": sustain}, destroy={},
        destroy_damaged={},
    )


def test_sustain_ostatniej_strony_wstrzymuje_walke_dla_direct_hit(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    """Sustain Damage ostatniej strony: walka czeka w ASSIGN (pauza ochronna), Direct Hit
    przeciwnika jest zagrywalny, potem walka idzie dalej (C_action_cards, F_mentak 4.1)."""
    state = _last_sustains(grid, registry, [], ["dh1"])
    combat = state.active_combat
    assert combat is not None and combat.sustain_hold
    assert combat.step is CombatStep.ASSIGN and state.pending_window is None
    assert _can(state, registry, "p2", "dh1")
    played = _play(state, registry, "p2", "dh1", {"ship": "dreadnought"})
    resumed = battle.release_sustain_hold(played, registry)
    assert resumed.active_combat is not None
    assert not resumed.active_combat.sustain_hold
    assert resumed.active_combat.step is not CombatStep.ASSIGN


def test_sustain_ostatniej_strony_reflective_otwiera_przypisanie(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _last_sustains(grid, registry, ["reflective"], [])
    assert _can(state, registry, "p1", "reflective")
    played = _play(state, registry, "p1", "reflective", {})
    combat = played.active_combat
    assert combat is not None and not combat.sustain_hold
    window = played.pending_window
    assert window is not None and window.queue == ["p2"]
    assert combat.pending_hits["p2"] == 2
    assert battle.release_sustain_hold(played, registry) is played  # okno trwa - bez wznowienia


@ruling("C_action_cards/reflective-shielding/1.1", "C_action_cards/reflective-shielding/1")
def test_reflective_naprawiony_statek_nie_anuluje_ponownie(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    """p2 cancels both hits with SUSTAIN DAMAGE, both ships are repaired (as by the Dynamo);
    p1's Reflective Shielding hits join that Roll Dice step's hits - the repaired ships cannot
    SUSTAIN DAMAGE again against them."""
    for seed in range(1, 400):
        state = _start(
            _state({"dreadnought": 5}, {"dreadnought": 2}, hand1=["reflective"], seed=seed),
            grid, registry,
        )
        state = battle.roll_round(state, grid, registry)
        hits = state.active_combat.pending_hits if state.active_combat is not None else {}
        if hits.get("p2", 0) == 2 and hits.get("p1", 0) > 0:
            break
    else:
        raise AssertionError("no seed gave p2 exactly 2 hits")
    state = battle.assign_combat_hits(state, grid, registry, "p2", sustain={"dreadnought": 2},
                                      destroy={}, destroy_damaged={})
    assert damage.repair_after_sustain(state, "000", "space", "p2", "dreadnought", 2) == 2
    sustain = battle.required_hits(state, grid, registry, "p1")
    state = battle.assign_combat_hits(state, grid, registry, "p1",
                                      sustain={"dreadnought": sustain}, destroy={},
                                      destroy_damaged={})
    assert _can(state, registry, "p1", "reflective")
    played = _play(state, registry, "p1", "reflective", {})
    assert played.pending_window is not None and played.pending_window.queue == ["p2"]
    dread = next(u for u in battle.side_units(played, grid, registry, "p2"))
    assert (dread.count, dread.damaged, dread.sustainable) == (2, 0, 0)
    assert battle.required_hits(played, grid, registry, "p2") == 2
    with pytest.raises(ValueError, match="can use Sustain Damage"):
        battle.assign_combat_hits(played, grid, registry, "p2", sustain={"dreadnought": 1},
                                  destroy={"dreadnought": 1}, destroy_damaged={})
    done = battle.assign_combat_hits(played, grid, registry, "p2", sustain={},
                                     destroy={"dreadnought": 2}, destroy_damaged={})
    assert done.systems["000"].space_units.get("p2", {}).get("dreadnought", 0) == 0


def test_sustain_ostatniej_strony_bez_kart_bez_wstrzymania(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _last_sustains(grid, registry, [], [])
    assert state.active_combat is not None
    assert not state.active_combat.sustain_hold
    assert state.active_combat.step is not CombatStep.ASSIGN


# ------------------------------------------------------------------------- Fire Team


def _ground_assign(
    grid: HexGrid, registry: StaticDataRegistry, hand1: list[str], hand2: list[str]
) -> GameState:
    for seed in range(1, 200):
        state = _state(
            {}, {}, hand1=hand1, hand2=hand2, ground=({"infantry": 6}, {"infantry": 6}),
            seed=seed,
        )
        state = _start(state, grid, registry, "pl")
        state = battle.roll_round(state, grid, registry)
        combat = state.active_combat
        if combat is not None and combat.step is CombatStep.ASSIGN and all(
            combat.pending_hits.get(p, 0) > 0 for p in ("p1", "p2")
        ):
            return state
    raise AssertionError("no seed produced ground hits")


def test_fire_team_przerzuca_kosci_i_przelicza_trafienia(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _ground_assign(grid, registry, ["fire_team"], ["fire_team"])
    combat = state.active_combat
    assert combat is not None
    assert _can(state, registry, "p1", "fire_team")
    implemented, inputs = action_cards.card_inputs(state, registry, "p1", "fire_team")
    assert implemented and len(inputs[0]["options"]) == 6
    all_dice = [o["value"] for o in inputs[0]["options"]]
    new = _play(state, registry, "p1", "fire_team", {"dice": all_dice})
    after = new.active_combat
    assert after is not None
    hits = sum(int(e["hits"]) for e in after.rolls["p1"])
    assert after.pending_hits["p2"] == hits
    assert after.log[-1]["hits"]["p1"] == hits
    assert after.rolls["p2"] == combat.rolls["p2"]  # kości przeciwnika nietknięte
    assert new.table_roll is not None and new.table_roll["kind"] == "fire_team"
    with pytest.raises(ValueError, match="Unknown die"):
        action_cards.play_action_card(state, registry, "p1", "fire_team", {"dice": ["9:9"]})
    # Prawdziwe przypisanie po przerzucie: p2 pokrywa tyle trafień, ile wypadło.
    assigned = _destroy_all_required(new, grid, registry, "p2")
    assert assigned.active_combat is not None


def test_fire_team_zablokowany_gdy_przeciwnik_przypisal_i_poza_ziemia(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _ground_assign(grid, registry, ["fire_team"], ["fire_team"])
    state = _destroy_all_required(state, grid, registry, "p2")
    assert not _can(state, registry, "p1", "fire_team")  # p2 już przypisał straty
    space = _assign_state(grid, registry, ["fire_team"], [])
    assert not _can(space, registry, "p1", "fire_team")


# ------------------------------------------------------------------------- Salvage


def test_salvage_zabiera_commodities_zwyciezcy(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _start(
        _state({"dreadnought": 8}, {"cruiser": 1}, hand1=["salvage"], hand2=["salvage"]),
        grid, registry,
    )
    state.players["p2"].commodities = 3
    state.players["p1"].trade_goods = 1
    assert not _can(state, registry, "p1", "salvage")  # walka jeszcze trwa
    for seed in range(1, 100):
        state.rng_seed = seed
        rolled = battle.roll_round(state, grid, registry)
        combat = rolled.active_combat
        assert combat is not None
        if combat.step is CombatStep.ASSIGN and combat.pending_hits.get("p2", 0) > 0:
            current = rolled
            while current.active_combat is not None and (
                current.active_combat.step is CombatStep.ASSIGN
            ):
                responder = current.pending_window.current_responder  # type: ignore[union-attr]
                assert responder is not None
                current = _destroy_all_required(current, grid, registry, responder)
            if current.active_combat is not None and current.active_combat.winner == "p1":
                state = current
                break
    assert state.active_combat is not None and state.active_combat.step is CombatStep.DONE
    assert _can(state, registry, "p1", "salvage")
    assert not _can(state, registry, "p2", "salvage")
    new = _play(state, registry, "p1", "salvage")
    assert new.players["p2"].commodities == 0
    assert new.players["p1"].trade_goods == 4  # oddane commodities stają się trade goods


def test_salvage_niezagrywalny_bez_commodities(grid: HexGrid, registry: StaticDataRegistry) -> None:
    state = _start(_state({"cruiser": 1}, {"cruiser": 1}, hand1=["salvage"]), grid, registry)
    assert state.active_combat is not None
    state.active_combat.step = CombatStep.DONE
    state.active_combat.winner = "p1"
    state.active_combat.outcome = "winner"
    assert not _can(state, registry, "p1", "salvage")  # przeciwnik ma 0 commodities
    state.players["p2"].commodities = 2
    assert _can(state, registry, "p1", "salvage")


# ------------------------------------------------------------------------- Waylay


def _afb_state(grid: HexGrid, registry: StaticDataRegistry, hand1: list[str]) -> GameState:
    for seed in range(1, 200):
        state = _state(
            {"destroyer": 8},
            {"dreadnought": 6, "fighter": 1},
            hand1=hand1,
            seed=seed,
        )
        state = _start(state, grid, registry)
        assert state.active_combat is not None and state.active_combat.step is CombatStep.AFB
        probe = battle.resolve_afb(state, grid, registry)
        if probe.active_combat is not None and probe.active_combat.log[0]["hits"]["p1"] >= 2:
            return state
    raise AssertionError("no seed gave AFB hits")


def test_waylay_kieruje_trafienia_afb_przeciw_wszystkim_statkom(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _afb_state(grid, registry, ["waylay"])
    assert _can(state, registry, "p1", "waylay")
    new = _play(state, registry, "p1", "waylay")
    resolved = battle.resolve_afb(new, grid, registry)
    combat = resolved.active_combat
    assert combat is not None
    hits = combat.log[0]["hits"]["p1"]
    # Myśliwiec NIE ginie automatycznie - przeciwnik przypisuje trafienia w kroku ASSIGN.
    assert combat.step is CombatStep.ASSIGN and combat.afb_assign
    assert combat.pending_hits["p2"] == hits
    assert resolved.systems["000"].space_units["p2"].get("fighter") == 1
    assigned = _destroy_all_required(resolved, grid, registry, "p2")
    after = assigned.active_combat
    assert after is not None
    assert not after.afb_assign
    assert after.round == 1 and after.step in (CombatStep.ANNOUNCE, CombatStep.ROLL)
    left = assigned.systems["000"].space_units["p2"]
    assert sum(left.values()) == 7 - min(hits, 7)
    # Efekt wygasł wraz z krokiem AFB.
    assert not rules_hooks.permits(rules_hooks.POINT_COMBAT_AFB_ALL_SHIPS, assigned, "p1")


def test_bez_waylay_afb_niszczy_tylko_mysliwce_i_waylay_poza_afb_niezagrywalny(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _afb_state(grid, registry, ["waylay"])
    plain = battle.resolve_afb(state, grid, registry)
    assert plain.active_combat is not None
    # Zwykłe AFB: właściciel myśliwców przypisuje trafienia (tylko myśliwce) w kroku ASSIGN.
    assert plain.active_combat.step is CombatStep.ASSIGN and plain.active_combat.afb_assign
    assert plain.active_combat.hit_targets["p2"]["types"] == ["fighter"]
    need = battle.required_hits(plain, grid, registry, "p2")
    with pytest.raises(ValueError, match="Anti-Fighter Barrage"):
        battle.assign_combat_hits(plain, grid, registry, "p2", sustain={},
                                  destroy={"dreadnought": need}, destroy_damaged={})
    plain = battle.assign_combat_hits(plain, grid, registry, "p2", sustain={},
                                      destroy={"fighter": need}, destroy_damaged={})
    assert plain.active_combat is not None
    assert plain.systems["000"].space_units["p2"].get("fighter", 0) == 0
    assert plain.systems["000"].space_units["p2"]["dreadnought"] == 6
    assert plain.active_combat.destroyed_ships == [
        {"player": "p2", "base_type": "fighter", "hits_on": 9}
    ]
    assert not _can(plain, registry, "p1", "waylay")


def test_waylay_po_stronie_bez_afb_niezagrywalny(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    state = _start(
        _state({"cruiser": 1}, {"destroyer": 1}, hand1=["waylay"], hand2=["waylay"]),
        grid, registry,
    )
    assert state.active_combat is not None and state.active_combat.step is CombatStep.AFB
    assert not _can(state, registry, "p1", "waylay")  # p1 nie ma AFB


# ------------------------------------------------- Scramble Frequency: ANTI-FIGHTER BARRAGE


def _afb_rolled(
    grid: HexGrid,
    registry: StaticDataRegistry,
    seed: int,
    *,
    fighters: int,
    hand1: list[str] | None = None,
    hand2: list[str] | None = None,
    waylay: bool = False,
) -> GameState:
    """p1's AFB roll resolved; p2 owns ``fighters`` fighters that take the still-unassigned hits."""
    state = _state(
        {"destroyer": 8}, {"dreadnought": 6, "fighter": 1},
        hand1=hand1 or [], hand2=hand2 or [], seed=seed,
    )
    state.systems["000"].space_units["p2"]["fighter"] = fighters
    state = _start(state, grid, registry)
    assert state.active_combat is not None and state.active_combat.step is CombatStep.AFB
    if waylay:
        state = _play(state, registry, "p1", "waylay")
    return battle.resolve_afb(state, grid, registry)


def _seek_seed(
    make: Callable[[int], GameState], ok: Callable[[GameState], bool], limit: int = 400
) -> GameState:
    """First seed whose resolved run satisfies ``ok`` (the dice are deterministic per seed)."""
    for seed in range(1, limit):
        try:
            state = make(seed)
        except ValueError:
            continue
        if ok(state):
            return state
    raise AssertionError("no seed produced the expected AFB outcome")


def _seek_afb(
    grid: HexGrid,
    registry: StaticDataRegistry,
    ok: Callable[[GameState], bool],
    *,
    fighters: int = 4,
    hand1: list[str] | None = None,
    hand2: list[str] | None = None,
    waylay: bool = False,
    limit: int = 400,
) -> GameState:
    """First seed whose AFB run satisfies ``ok`` (the dice are deterministic per seed)."""
    return _seek_seed(
        lambda seed: _afb_rolled(
            grid, registry, seed,
            fighters=fighters, hand1=hand1, hand2=hand2, waylay=waylay,
        ),
        ok,
        limit,
    )


def _afb_hits(state: GameState) -> int:
    combat = state.active_combat
    assert combat is not None
    return sum(int(entry.get("hits", 0)) for entry in combat.afb.get("p1", []))


def test_scramble_przerzuca_afb_przed_przypisaniem(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    def has_hits(state: GameState) -> bool:
        combat = state.active_combat
        return (
            combat is not None
            and combat.afb_assign
            and combat.pending_hits.get("p2", 0) > 0
        )

    state = _seek_afb(grid, registry, has_hits, hand1=["scramble"], hand2=["scramble"])
    combat = state.active_combat
    assert combat is not None
    dice_before = [d for entry in combat.afb["p1"] for d in entry["dice"]]
    assert _can(state, registry, "p2", "scramble")  # „another player makes … a roll”
    assert not _can(state, registry, "p1", "scramble")  # the roller cannot play it
    new = _play(state, registry, "p2", "scramble")
    assert new.rng_counter == state.rng_counter + 1  # one reroll from the same RNG
    assert new.table_roll_seq == state.table_roll_seq + 1
    assert new.table_roll is not None and new.table_roll["kind"] == "scramble_frequency"
    after = new.active_combat
    assert after is not None
    log = after.log[-1]
    assert log["phase"] == "AFB" and log["rerolled"] is True
    fresh = [d for entry in after.afb["p1"] for d in entry["dice"]]
    assert len(fresh) == len(dice_before)
    assert new.table_roll["dice"] == fresh  # the reroll is the physical d10 on the stage
    hits = _afb_hits(new)
    assert log["hits"]["p1"] == hits
    assert after.pending_hits.get("p2", 0) == min(hits, 4)
    if hits:
        assert after.hit_targets["p2"]["count"] == min(hits, 4)
    else:
        assert not after.afb_assign  # nothing left to assign: the AFB step went on


def test_scramble_bez_trafien_afb_nie_ma_okna(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    def no_hits(state: GameState) -> bool:
        combat = state.active_combat
        return combat is not None and not combat.afb_assign and _afb_hits(state) == 0

    state = _seek_afb(grid, registry, no_hits, hand2=["scramble"])
    row = _row(state, registry, "p2", "scramble")
    assert not row["playable"]
    assert "no open window" in str(row["reason"]).lower()


def test_scramble_afb_bez_trafien_po_przerzucie_konczy_przypisanie(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    def zero_after_play(state: GameState) -> bool:
        try:
            new = _play(state, registry, "p2", "scramble")
        except ValueError:
            return False
        return _afb_hits(new) == 0

    state = _seek_afb(grid, registry, zero_after_play, hand2=["scramble"])
    combat = state.active_combat
    assert combat is not None and combat.pending_hits.get("p2", 0) > 0
    new = _play(state, registry, "p2", "scramble")
    after = new.active_combat
    assert after is not None
    assert after.pending_hits.get("p2", 0) == 0
    assert not after.afb_assign
    assert after.step in (CombatStep.ANNOUNCE, CombatStep.ROLL)
    assert new.pending_window is None or (
        new.pending_window.window_type is not WindowType.COMBAT_ASSIGN_HITS
    )


def test_scramble_afb_waylay_kieruje_przerzut_na_wszystkie_statki(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    def has_hits(state: GameState) -> bool:
        combat = state.active_combat
        return combat is not None and combat.pending_hits.get("p2", 0) > 0

    state = _seek_afb(
        grid, registry, has_hits, fighters=4, hand1=["waylay"], hand2=["scramble"],
        waylay=True,
    )
    combat = state.active_combat
    assert combat is not None
    hits_before = _afb_hits(state)
    assert combat.pending_hits["p2"] == hits_before  # Waylay: every ship, not only fighters
    assert "p2" not in combat.hit_targets
    assert combat.card_hits["p2"] == hits_before
    new = _play(state, registry, "p2", "scramble")
    after = new.active_combat
    assert after is not None
    hits = _afb_hits(new)
    assert after.pending_hits.get("p2", 0) == hits
    assert after.card_hits.get("p2", 0) == hits
    assert "p2" not in after.hit_targets


# ------------------------------------- Strike Wing Alpha II: the FINAL dice decide the infantry


def _swa_rolled(
    grid: HexGrid,
    registry: StaticDataRegistry,
    seed: int,
    *,
    hand1: list[str] | None = None,
    hand2: list[str] | None = None,
) -> GameState:
    """Argent p1 (Strike Wing Alpha II) rolls AFB against p2's fighter and 3 space infantry."""
    state = _state(
        {"destroyer": 1}, {"carrier": 1, "fighter": 1, "infantry": 3},
        hand1=hand1 or [], hand2=hand2 or [], seed=seed,
    )
    state.players["p1"].faction = "argent"
    state.players["p1"].technologies = ["swa2"]
    state = _start(state, grid, registry)
    assert state.active_combat is not None and state.active_combat.step is CombatStep.AFB
    return battle.resolve_afb(state, grid, registry)


def _afb_infantry_dice_kills(state: GameState) -> int:
    """Infantry the FINAL AFB dice destroy (F_argent strike-wing-alpha: each result of 9-10)."""
    combat = state.active_combat
    assert combat is not None
    return sum(
        battle._afb_infantry_kills(state, pid, combat.afb.get(pid, []))
        for pid in (combat.attacker, combat.defender)
    )


def test_scramble_afb_przelicza_piechote_strike_wing(
    grid: HexGrid, registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A Scramble reroll sets how many infantry Strike Wing Alpha II destroys (F_argent),
    and the losses are on the board when the Assign Hits action starts (F_nekro 6.2)."""
    def changes_kills(state: GameState) -> bool:
        combat = state.active_combat
        if (
            combat is None
            or not combat.afb_assign
            or combat.pending_hits.get("p2", 0) <= 0
        ):
            return False
        before = _afb_infantry_dice_kills(state)
        try:
            new = _play(state, registry, "p2", "scramble")
        except ValueError:
            return False
        after = new.active_combat
        fresh_kills = _afb_infantry_dice_kills(new)
        return (
            after is not None
            and after.afb_assign  # hits still to assign, so the step did not end yet
            and fresh_kills != before
            and fresh_kills > 0  # the new dice destroy infantry: the order is observable
        )

    state = _seek_seed(
        lambda seed: _swa_rolled(
            grid, registry, seed, hand1=["scramble"], hand2=["scramble"]
        ),
        changes_kills,
    )
    combat = state.active_combat
    assert combat is not None
    dice_before = [d for entry in combat.afb["p1"] for d in entry["dice"]]
    new = _play(state, registry, "p2", "scramble")
    after = new.active_combat
    assert after is not None
    fresh = [d for entry in after.afb["p1"] for d in entry["dice"]]
    assert fresh != dice_before
    expected = _afb_infantry_dice_kills(new)
    assert expected != _afb_infantry_dice_kills(state)
    # Still in the reaction window: the infantry wait for the (now final) dice.
    assert new.systems["000"].space_units["p2"]["infantry"] == 3

    # ORDER: when the assigner starts assigning, the SWA2 losses are already on the board.
    seen: list[int] = []
    real_sustain = battle.apply_sustain

    def spy(state_arg: GameState, *args: Any, **kwargs: Any) -> Any:
        seen.append(state_arg.systems["000"].space_units["p2"].get("infantry", 0))
        return real_sustain(state_arg, *args, **kwargs)

    monkeypatch.setattr(battle, "apply_sustain", spy)
    required = battle.required_hits(new, grid, registry, "p2")
    done = battle.assign_combat_hits(
        new, grid, registry, "p2", sustain={}, destroy={"fighter": required}, destroy_damaged={}
    )
    assert seen and seen[0] == 3 - expected  # settled before the assigned losses
    assert done.systems["000"].space_units["p2"].get("infantry", 0) == 3 - expected
    if expected:
        log = done.active_combat.log[-1]  # type: ignore[union-attr]
        assert log["losses"]["p2"]["infantry"] == expected
        assert log["losses"]["p2"]["fighter"] == required  # one AFB entry, both losses
        note = next(n for n in done.ability_notes if n["component"] == "technologies:swa2")
        assert note["detail"] == f"destroyed {expected} infantry"  # Activity feed


def test_scramble_afb_anulowanie_trafien_nie_cofa_piechoty(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    """Cancelling AFB hits (Shields Holding) cannot bring Strike Wing infantry back (F_argent)."""
    def has_kills(state: GameState) -> bool:
        combat = state.active_combat
        return (
            combat is not None
            and combat.afb_assign
            and _afb_infantry_dice_kills(state) > 0
        )

    state = _seek_seed(
        lambda seed: _swa_rolled(grid, registry, seed, hand2=["sh2"]), has_kills
    )
    killed = _afb_infantry_dice_kills(state)
    assert _can(state, registry, "p2", "sh2")
    new = _play(state, registry, "p2", "sh2", {"count": 1})
    assert new.active_combat is not None and new.active_combat.pending_hits["p2"] == 0
    done = battle.assign_combat_hits(
        new, grid, registry, "p2", sustain={}, destroy={}, destroy_damaged={}
    )
    assert done.systems["000"].space_units["p2"].get("infantry", 0) == 3 - killed
    assert done.systems["000"].space_units["p2"]["fighter"] == 1  # the hit was cancelled


# ------------------------------------------------- Shields Holding: rulingi C_action_cards


def _afb_assign(grid: HexGrid, registry: StaticDataRegistry, hand2: list[str]) -> GameState:
    """AFB rozstrzygnięte: p2 ma przypisać trafienia w swojego myśliwca (krok ASSIGN)."""
    state = _afb_state(grid, registry, [])
    state.players["p2"].private.action_cards = list(hand2)
    out = battle.resolve_afb(state, grid, registry)
    assert out.active_combat is not None and out.active_combat.step is CombatStep.ASSIGN
    assert out.active_combat.pending_hits["p2"] == 1  # 1 myśliwiec, nadwyżka przepada
    return out


@ruling("C_action_cards/shields-holding/1.1")
def test_shields_holding_anuluje_trafienie_afb(grid: HexGrid, registry: StaticDataRegistry) -> None:
    state = _afb_assign(grid, registry, ["sh2"])
    assert _can(state, registry, "p2", "sh2")
    new = _play(state, registry, "p2", "sh2", {"count": 1})
    assert new.active_combat is not None and new.active_combat.pending_hits["p2"] == 0
    assert battle.required_hits(new, grid, registry, "p2") == 0
    after = battle.assign_combat_hits(new, grid, registry, "p2", sustain={}, destroy={},
                                      destroy_damaged={})
    assert after.systems["000"].space_units["p2"]["fighter"] == 1  # myśliwiec przeżył


@ruling("C_action_cards/shields-holding/3")
def test_shields_holding_raz_na_ten_sam_rzut(grid: HexGrid, registry: StaticDataRegistry) -> None:
    state = _assign_state(grid, registry, [], ["sh2", "sh3"])
    assert state.active_combat is not None
    state.active_combat.pending_hits["p2"] = 4  # zostaną trafienia po pierwszej karcie
    new = _play(state, registry, "p2", "sh2", {"count": 2})
    assert new.active_combat is not None and new.active_combat.pending_hits["p2"] == 2
    assert not _can(new, registry, "p2", "sh3")
    # Następny rzut (nowa runda) - znowu wolno.
    new.active_combat.round += 1
    assert _can(new, registry, "p2", "sh3")


@ruling("C_action_cards/shields-holding/4", "C_action_cards/shields-holding/5")
def test_shields_holding_bez_space_cannon_i_bez_zniszczen_wprost(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    from src.core.hooks import reactions_combat

    state = _assign_state(grid, registry, [], ["sh2"])
    window = reaction_cards.OpenWindow(
        GameEvent.HITS_ASSIGNED, Moment.BEFORE,
        {"ability": "space_cannon", "target": "p2", "hits": 1},
    )
    # Space Cannon Offense: trafienia poza walką (brak walki) - karta nie pasuje do okna.
    no_combat = state.clone()
    no_combat.active_combat = None
    assert not reactions_combat._shields_condition(no_combat, registry, "p2", window)
    # Efekt niszczący bez trafienia (Direct Hit) - nie ma trafień do anulowania.
    destroyed = state.clone()
    assert destroyed.active_combat is not None
    destroyed.active_combat.pending_hits["p2"] = 0
    assert not _can(destroyed, registry, "p2", "sh2")


# ------------------------------------------------------------------------- a window per sustain


def _sustain_game(
    grid: HexGrid, registry: StaticDataRegistry
) -> tuple[TestClient, StateService, list[float]]:
    """Network game: p2 (assigns first) has at least 2 hits to cover, p1 holds two Direct Hits."""
    for seed in range(1, 400):
        state = _start(
            _state({"dreadnought": 5}, {"dreadnought": 5}, hand1=["dh1", "dh2"], seed=seed),
            grid, registry,
        )
        state = battle.roll_round(state, grid, registry)
        combat = state.active_combat
        if combat is not None and combat.pending_hits.get("p2", 0) >= 2:
            break
    else:
        raise AssertionError("no seed gave p2 two hits")
    for pid in ("p1", "p2"):
        state.players[pid].fleet_cc = 9  # five dreadnoughts each: inside the fleet pool
    clock = [1000.0]
    app = create_app(
        registry=registry, store=EventStore(":memory:"), initial_state=GameState(),
        now=lambda: clock[0],
    )
    app.state.ctx.current_grid = grid.copy()
    service: StateService = app.state.service
    service.replace_state(state, label="combat:roll")
    client = TestClient(app)
    _wait_out(client, service, clock)  # "After the combat roll"
    return client, service, clock


def _wait_out(client: TestClient, service: StateService, clock: list[float]) -> None:
    """The time of every open window runs out."""
    for _ in range(6):
        if service.current_state().reaction_pause is None:
            return
        clock[0] += reaction_window.MAX_SECONDS + 1
        client.post("/reaction-pause/release", json={"actor_id": "p1"})
    raise AssertionError("the window never closed")


def _sustain_now(client: TestClient, service: StateService) -> str:
    """p2 clicks "Sustain now"; returns the key of the window it opened."""
    answer = client.post(
        "/tactical/battle/sustain",
        json={"faction": "p2", "baseType": "dreadnought"},
    )
    assert answer.status_code == 200, answer.text
    pause = service.current_state().reaction_pause
    assert pause is not None and pause.event == GameEvent.UNIT_SUSTAIN_DAMAGE.value
    assert "p1" in pause.eligible and "p1" not in pause.passed
    return pause.key


@ruling("C_action_cards/direct-hit/1", "C_action_cards/direct-hit/3")
def test_every_sustain_now_opens_its_own_window(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    """The second "Sustain now" of a round used to open nothing: its key was already seen."""
    client, service, clock = _sustain_game(grid, registry)
    first = _sustain_now(client, service)
    _wait_out(client, service, clock)  # p1 declines
    second = _sustain_now(client, service)
    assert second != first
    assert _can(service.current_state(), registry, "p1", "dh1")


@ruling("C_action_cards/direct-hit/1", "C_action_cards/direct-hit/3")
def test_direct_hit_answers_each_sustain_now(grid: HexGrid, registry: StaticDataRegistry) -> None:
    client, service, clock = _sustain_game(grid, registry)
    for left, card in ((4, "dh1"), (3, "dh2")):
        _sustain_now(client, service)
        played = client.post(
            "/action-card/play",
            json={"actor_id": "p1", "player_id": "p1", "card_id": card,
                  "params": {"ship": "dreadnought"}},
        )
        assert played.status_code == 200, played.text
        _wait_out(client, service, clock)
        assert service.current_state().systems["000"].space_units["p2"]["dreadnought"] == left


# --- several ships sustained at once (54.10a): a window after each Direct Hit ---------------------


def _two_last_sustains(
    grid: HexGrid, registry: StaticDataRegistry, hand1: list[str], hand2: list[str]
) -> GameState:
    """p1 (assigns last) covers 2 hits with Sustain Damage of two dreadnoughts in ONE assignment."""
    for seed in range(1, 400):
        state = _start(
            _state({"dreadnought": 5}, {"dreadnought": 5}, hand1=hand1, hand2=hand2, seed=seed),
            grid, registry,
        )
        state = battle.roll_round(state, grid, registry)
        hits = state.active_combat.pending_hits if state.active_combat is not None else {}
        if not (0 < hits.get("p2", 0) < 5 and hits.get("p1", 0) >= 2):
            continue
        state = _destroy_all_required(state, grid, registry, "p2")
        if battle.required_hits(state, grid, registry, "p1") == 2:
            break
    else:
        raise AssertionError("no seed gave p1 exactly two hits to sustain")
    for pid in ("p1", "p2"):
        state.players[pid].fleet_cc = 9  # five dreadnoughts each: inside the fleet pool
    state.decks.action_card_deck = ["dh1", "dh2", "sabo1"]  # a Sabotage window can open (53.6)
    return battle.assign_combat_hits(
        state, grid, registry, "p1", sustain={"dreadnought": 2}, destroy={}, destroy_damaged={},
    )


def _end_pause(state: GameState, registry: StaticDataRegistry, now: float) -> GameState:
    """Let the open pause elapse and run the real settle path, like the release commit."""
    before = state
    if state.reaction_pause is not None:
        state = reaction_pause.release(state, now=now)
    return step_settle.settle_step(
        state, registry, now, "reaction-pause:release", before=before
    )


@ruling("C_action_cards/direct-hit/1")
def test_window_after_each_direct_hit_on_simultaneous_sustains(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    """Two ships sustained in one assignment share the first window; after each Direct Hit a new
    window opens while another sustained ship is left, and none once both are gone (54.10a)."""
    state = _two_last_sustains(grid, registry, [], ["dh1", "dh2"])
    combat = state.active_combat
    assert combat is not None and combat.sustain_hold
    assert sum(int(e.get("count", 1)) for e in combat.sustained_ships) == 2
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and "p2" in pause.eligible

    state, _ = action_cards.play_action_card(
        state, registry, "p2", "dh1", {"ship": "dreadnought"}, now=101.0
    )
    state = _end_pause(state, registry, now=200.0)
    assert state.systems["000"].space_units["p1"]["dreadnought"] == 4  # the first hit landed
    pause = state.reaction_pause
    assert pause is not None  # a window for the ship still left
    assert _can(state, registry, "p2", "dh2")

    state, _ = action_cards.play_action_card(
        state, registry, "p2", "dh2", {"ship": "dreadnought"}, now=201.0
    )
    state = _end_pause(state, registry, now=400.0)
    assert state.systems["000"].space_units["p1"]["dreadnought"] == 3
    assert state.reaction_pause is None  # no sustained ship left: no window
    combat = state.active_combat
    assert combat is None or not combat.sustain_hold


@ruling("C_action_cards/direct-hit/1")
def test_round_end_window_key_names_what_is_left_to_hit(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    """Round-end assignment (Devotion hits): the window key carries how many sustained ships are
    left, so a Direct Hit played outside a pause still leaves the next ship its own window, and
    the last one leaves none (54.10a)."""
    state = _two_last_sustains(grid, registry, [], ["dh1", "dh2"])
    combat = state.active_combat
    assert combat is not None
    combat.round_end_assign = True
    reaction_pause.sync(state, registry, now=100.0)
    pause = state.reaction_pause
    assert pause is not None and "round_end2-1" in pause.key
    state.reaction_pause = None  # the window passed without an answer; the ship record stands

    state = _play(state, registry, "p2", "dh1", {"ship": "dreadnought"})  # resolves at once
    reaction_pause.sync(state, registry, now=200.0)
    pause = state.reaction_pause
    assert pause is not None and "round_end1-1" in pause.key  # one ship left to hit

    state.reaction_pause = None
    state = _play(state, registry, "p2", "dh2", {"ship": "dreadnought"})
    reaction_pause.sync(state, registry, now=300.0)
    assert state.reaction_pause is None  # nothing left to hit: no window


@ruling("C_action_cards/direct-hit/1")
def test_window_after_a_direct_hit_that_waited_for_sabotage(
    grid: HexGrid, registry: StaticDataRegistry
) -> None:
    """The first Direct Hit waits in its Sabotage window: no pause opens during the hold, and the
    next window opens only once the effect lands and a sustained ship is still left (54.10a)."""
    state = _two_last_sustains(grid, registry, ["sabo1"], ["dh1", "dh2"])
    reaction_pause.sync(state, registry, now=100.0)
    assert state.reaction_pause is not None

    state, _ = action_cards.play_action_card(
        state, registry, "p2", "dh1", {"ship": "dreadnought"}, now=101.0
    )
    state = _end_pause(state, registry, now=200.0)
    assert state.held_play is not None and state.held_play.card_id == "dh1"  # waits for Sabotage
    assert state.reaction_pause is None  # no window while the hold stands
    combat = state.active_combat
    assert combat is not None and combat.sustain_hold  # the combat still waits

    released = card_hold.release(state, registry, "p2", now=400.0)
    state = step_settle.settle_step(
        released, registry, 400.0, "action-card:held-release", before=state
    )
    assert state.systems["000"].space_units["p1"]["dreadnought"] == 4  # the effect landed
    assert state.reaction_pause is not None  # and only now the next window opens
    assert _can(state, registry, "p2", "dh2")
