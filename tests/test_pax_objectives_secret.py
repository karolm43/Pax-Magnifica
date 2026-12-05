"""The 18 Black Spectrum secret objectives (T-0109, R67 §67.8).

In a PAX game every replaced secret objective scores by its PAX text; an official game keeps
the official secret exactly as today. The kit proves the two versions differ and that the card
is registered/raised through the same gate as the bot. The met / almost / not-met boards pin
the PAX evaluator, the event tests pin the private offer at the moment the condition happens.

Card texts: ``assets/data/secret_objectives/black_spectrum.json``. Rules: ``docs/rules/R41.md``
(PAX note), ``docs/rules/R67.md`` §67.8.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator

import pytest

from src.core import (
    agenda_phase,
    objective_events,
    objective_progress,
    objectives,
    rules_hooks,
)
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    EliminatedPlayer,
    GameState,
    ObjectivesState,
    Phase,
    PlayerState,
    StatusPhaseState,
    SystemState,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from src.engine.actions import ObjectiveClaim
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, bot_legal_moves, run_pax_case
from tests.test_agenda_effects import _state as _agenda_state

_COLORS = ("red", "blue", "green", "yellow")
_STATUS_IDS = (
    "ans", "btgk", "eh", "fc", "fwm", "gamf", "hrm", "lsc",
    "mlp", "mtm", "sai", "sb", "te",
)
_EVENT_IDS = ("btv", "dyp", "dp", "sar", "uf")
_CONDITIONAL = frozenset({"btgk", "fc"})


# --- state helpers ---------------------------------------------------------------------------


def _units(base: str, count: int) -> dict[str, dict[str, int]]:
    return {"p1": {base: count}}


def _system(
    position: str,
    units: dict[str, dict[str, int]] | None = None,
    *,
    system_id: str = "19",
    planets: dict[str, str] | None = None,
    mechs: dict[str, str] | None = None,
    wormholes: tuple[str, ...] = (),
) -> SystemState:
    planet_units = (
        {planet: {"p1": {"mech": 1}} for planet in mechs} if mechs else {}
    )
    return SystemState(
        position=position,
        system_id=system_id,
        space_units=dict(units or {}),
        planet_owners=dict(planets or {}),
        planet_units=planet_units,
        wormhole_tokens=list(wormholes),
    )


def _state(
    systems: list[SystemState],
    *,
    players: tuple[str, ...] = ("p1", "p2"),
    homes: dict[str, str] | None = None,
    techs: tuple[str, ...] = (),
    notes: tuple[str, ...] = (),
    phase: Phase = Phase.STATUS,
    secret: str | None = None,
) -> GameState:
    player_map = {
        pid: PlayerState(player_id=pid, color=_COLORS[index])
        for index, pid in enumerate(players)
    }
    for pid, position in (homes or {}).items():
        player_map[pid].home_position = position
    player_map["p1"].technologies = list(techs)
    player_map["p1"].promissory_notes_in_play = list(notes)
    if secret is not None:
        player_map["p1"].private.secret_objectives = [secret]
    return GameState(
        phase=phase,
        active_player_id="p1",
        seating_order=list(players),
        players=player_map,
        systems={system.position: system for system in systems},
        objectives=ObjectivesState(),
        status=StatusPhaseState() if phase is Phase.STATUS else None,
    )


def _progress(state: GameState, registry: StaticDataRegistry, objective_id: str) -> int:
    grid = grid_from_state(state, registry)
    value = objective_progress.progress(state, registry, grid, "p1", objective_id)
    assert value is not None
    return value


# --- kit boards: both versions can score, the PAX result differs ------------------------------


def _kit_ans() -> GameState:
    return _state(
        [
            _system("101", planets={"faunus": "p1"}),
            _system("102", planets={"tinnes": "p1"}),
        ],
        homes={"p1": "000"},
        techs=("bio", "pfa", "pm"),  # three BIOTIC faction technologies
    )


def _kit_btgk() -> GameState:
    # Both wormholes in ONE system: official 2, PAX 1 (the PAX text needs a different system).
    return _state(
        [_system("101", _units("cruiser", 1), wormholes=("ALPHA", "BETA"))],
        homes={"p1": "000"},
    )


def _kit_eh() -> GameState:
    return _state(
        [
            _system("101", planets={"meer": "p1"}),  # 4 influence, home
            _system(
                "102",
                planets={
                    "faunus": "p1", "archonvail": "p1", "vorhal": "p1",
                    "tinnes": "p1", "cealdri": "p1", "wellon": "p1",
                },  # 13 influence outside home
            ),
        ],
        homes={"p1": "101"},
    )


def _kit_fc() -> GameState:
    # All three players in one system: p2/p3 are neighbours of each other, so no pair.
    return _state(
        [_system("101", {"p1": {"infantry": 1}, "p2": {"infantry": 1},
                         "p3": {"infantry": 1}})],
        players=("p1", "p2", "p3"),
        homes={"p1": "000"},
    )


def _kit_fwm() -> GameState:
    return _state(
        [
            _system("101", _units("spacedock", 1)),
            _system("102", _units("spacedock", 1)),
            _system("103", _units("spacedock", 1)),
            _system("105", _units("spacedock", 1)),
        ],
        homes={"p1": "000"},
    )


def _kit_gamf() -> GameState:
    return _state(
        [
            _system("101", _units("dreadnought", 2)),
            _system("102", _units("dreadnought", 1)),
            _system("103", _units("dreadnought", 1)),
            _system("104", _units("dreadnought", 1)),
            _system("105", _units("dreadnought", 1)),
        ],
        homes={"p1": "000"},
    )


def _kit_hrm() -> GameState:
    return _state(
        [
            _system("101", planets={"ang": "p1"}),  # 2 resources, home
            _system(
                "102",
                planets={
                    "semlore": "p1", "tinnes": "p1", "velnor": "p1",
                    "meharxull": "p1", "thibah": "p1", "gral": "p1",
                    "andeara": "p1", "industrex": "p1",
                },  # 13 resources outside home
            ),
        ],
        homes={"p1": "101"},
    )


def _kit_lsc() -> GameState:
    return _state(
        [
            _system("101", system_id="42"),  # anomaly
            _system("102", system_id="42"),
            _system("103", system_id="42"),
            _system("000", _units("cruiser", 1)),
            _system("201", _units("cruiser", 1)),
            _system("202", _units("cruiser", 1)),
            _system("203", _units("cruiser", 1)),
        ],
        homes={"p1": "301"},
    )


def _kit_mlp() -> GameState:
    return _state(
        [_system("101", planets={"wellon": "p1"})],  # CYBERNETIC specialty
        homes={"p1": "000"},
        techs=("ah", "asn", "ic", "l4", "qdn"),  # five CYBERNETIC technologies
    )


def _kit_mtm() -> GameState:
    return _state(
        [
            _system("101", mechs={"faunus": "p1"}),
            _system("102", mechs={"tinnes": "p1"}),
            _system("103", mechs={"vorhal": "p1"}),
            _system("104", mechs={"neutera": "p1"}),
            _system("000", mechs={"newalbion": "p1"}),  # home system
        ],
        homes={"p1": "000"},
    )


def _kit_sai() -> GameState:
    return _state(
        [
            _system("101", planets={"faunus": "p1"}),
            _system("102", planets={"emelpar": "p1"}),
            _system("103", planets={"primor": "p1"}),
        ],
        homes={"p1": "000"},
    )


def _kit_sb() -> GameState:
    return _state(
        [SystemState(position="000", system_id="19")],
        players=("p1", "p2", "p3"),
        homes={"p1": "000"},
        notes=("blue_an", "green_an", "blue_sftt"),
    )


def _kit_te() -> GameState:
    return _state(
        [
            _system("000", _units("cruiser", 3)),
            _system("101"),
            _system("102"),
            _system("203"),
        ],
        players=("p1", "p2", "p3"),
        homes={"p1": "203", "p2": "101", "p3": "102"},
    )


_KIT_BOARDS: dict[str, Callable[[], GameState]] = {
    "ans": _kit_ans,
    "btgk": _kit_btgk,
    "eh": _kit_eh,
    "fc": _kit_fc,
    "fwm": _kit_fwm,
    "gamf": _kit_gamf,
    "hrm": _kit_hrm,
    "lsc": _kit_lsc,
    "mlp": _kit_mlp,
    "mtm": _kit_mtm,
    "sai": _kit_sai,
    "sb": _kit_sb,
    "te": _kit_te,
}


def _combat(kind: str = "space", position: str = "000") -> ActiveCombat:
    return ActiveCombat(
        kind=kind, position=position, attacker="p1", defender="p2", step=CombatStep.ROLL
    )


def _event_board(objective_id: str) -> GameState:
    """One official-vs-PAX difference board per event secret (PAX is stricter)."""
    if objective_id == "btv":
        # Official: any combat in an anomaly. PAX: SPACE combat + 3 ground forces in space.
        return _state([_system("000", system_id="42")], phase=Phase.ACTION, secret="btv")
    if objective_id == "dyp":
        # Official: 3 ships at combat end, no win needed. PAX: win + 5 ships.
        state = _state([_system("000")], phase=Phase.ACTION, secret="dyp")
        state.players["p1"].private.secret_objectives = []
        state.players["p2"].private.secret_objectives = ["dyp"]
        state.systems["000"].space_units["p2"] = {"cruiser": 3}
        return state
    if objective_id == "sar":
        state = _state([_system("000")], phase=Phase.ACTION, secret="sar")
        state.players["p1"].victory_points = 3
        state.players["p2"].victory_points = 3
        return state
    if objective_id == "uf":
        # Official: flagship alone. PAX: flagship + 3 fighters.
        state = _state([_system("000")], phase=Phase.ACTION, secret="uf")
        state.systems["000"].space_units["p1"] = {"flagship": 1}
        return state
    if objective_id == "dp":
        state = _state([SystemState(position="000", system_id="19")],
                       phase=Phase.ACTION, secret="dp")
        state.decks.agenda_laws = {"a": "for", "b": "for", "c": "for"}
        return state
    raise AssertionError(objective_id)


def _kit_btv() -> GameState:
    return _event_board("btv")


def _kit_dyp() -> GameState:
    return _event_board("dyp")


def _kit_dp() -> GameState:
    return _event_board("dp")


def _kit_sar() -> GameState:
    return _event_board("sar")


def _kit_uf() -> GameState:
    return _event_board("uf")


_KIT_BOARDS.update(
    {
        "btv": _kit_btv,
        "dyp": _kit_dyp,
        "dp": _kit_dp,
        "sar": _kit_sar,
        "uf": _kit_uf,
    }
)


def _claims(state: GameState, player_id: str = "p1") -> list[str]:
    return [c.objective for c in state.players[player_id].private.claimable_objectives]


def _event_act(game: PaxGame, objective_id: str) -> None:
    if objective_id == "dp":
        objective_events.on_laws_changed(game.state)  # agenda start: official only
        return
    objective_events.on_combat_end(
        game.state,
        game.grid,
        _combat("ground" if objective_id == "btv" else "space"),
        "p1",
    )


def _kit_case(objective_id: str) -> PaxCardCase:
    def setup(state: GameState, _registry: StaticDataRegistry) -> GameState:
        prepared = _KIT_BOARDS[objective_id]()
        prepared.decks.content_set = state.decks.content_set  # keep the content set
        if objective_id in _EVENT_IDS:
            prepared.phase = Phase.ACTION
            prepared.status = None
        else:
            prepared.players["p1"].private.secret_objectives = [objective_id]
        return prepared

    def act(game: PaxGame) -> GameState | None:
        if objective_id in _EVENT_IDS:
            _event_act(game, objective_id)
            return None
        grid = game.grid
        if game.is_pax and objective_id in _CONDITIONAL:
            if not objective_progress.evaluate(
                game.state, game.registry, grid, "p1", objective_id
            )[2]:
                return game.state
        return objectives.score_secret(
            game.state, game.registry, grid, "p1", objective_id
        )

    def expect_official(run: PaxRun) -> None:
        if objective_id in _EVENT_IDS:
            assert objective_id in _claims(run.after, "p2" if objective_id == "dyp" else "p1")
            return
        assert objective_id in run.after.players["p1"].scored_secrets
        assert run.after.players["p1"].victory_points == 1
        assert run.entry is not None

    def expect_pax(run: PaxRun) -> None:
        if objective_id in _EVENT_IDS:
            assert objective_id not in _claims(
                run.after, "p2" if objective_id == "dyp" else "p1"
            )
            return
        if objective_id in _CONDITIONAL:
            assert objective_id not in run.after.players["p1"].scored_secrets
            assert run.after.players["p1"].victory_points == 0
            return
        assert objective_id in run.after.players["p1"].scored_secrets
        assert run.after.players["p1"].victory_points == 1
        assert run.entry is not None

    def outcome(run: PaxRun) -> object:
        if objective_id in _EVENT_IDS:
            return _claims(run.after, "p2" if objective_id == "dyp" else "p1")
        return objective_progress.evaluate(
            run.before, run.registry, run.game.grid, "p1", objective_id
        )

    status_like = objective_id not in _EVENT_IDS
    mechanisms: tuple[str, ...] = (
        ("objective-progress", "objective-score", "objective-bot-value")
        if status_like
        else ("objective-score", "objective-bot-value")
    )
    return PaxCardCase(
        component_key=f"secret_objectives:{objective_id}",
        label=f"status:score:{objective_id}" if status_like else None,
        setup=setup,
        act=act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=outcome,
        mechanisms=mechanisms,
        visible=status_like,
    )


@pytest.mark.parametrize("objective_id", sorted((*_STATUS_IDS, *_EVENT_IDS)))
def test_card_through_the_pax_kit(
    objective_id: str,
    registry: StaticDataRegistry,
    pax_registry: StaticDataRegistry,
) -> None:
    result = run_pax_case(
        _kit_case(objective_id), official=registry, pax=pax_registry
    )
    assert result.official.after != result.pax.after or objective_id in _EVENT_IDS


# --- met / almost-met / not-met boards over the PAX evaluator --------------------------------


def _met(objective_id: str) -> GameState:
    if objective_id == "ans":
        return _kit_ans()
    if objective_id == "btgk":
        return _state(
            [
                _system("101", _units("cruiser", 1), wormholes=("ALPHA",)),
                _system("102", _units("cruiser", 1), wormholes=("BETA",)),
            ],
            homes={"p1": "000"},
        )
    if objective_id == "eh":
        return _kit_eh()
    if objective_id == "fc":
        return _state(
            [
                _system("000", _units("infantry", 1)),
                _system("101", {"p2": {"infantry": 1}}),
                _system("103", {"p3": {"infantry": 1}}),
            ],
            players=("p1", "p2", "p3"),
            homes={"p1": "000"},
        )
    if objective_id == "fwm":
        return _kit_fwm()
    if objective_id == "gamf":
        return _kit_gamf()
    if objective_id == "hrm":
        return _kit_hrm()
    if objective_id == "lsc":
        return _kit_lsc()
    if objective_id == "mlp":
        return _kit_mlp()
    if objective_id == "mtm":
        return _kit_mtm()
    if objective_id == "sai":
        return _kit_sai()
    if objective_id == "sb":
        return _kit_sb()
    if objective_id == "te":
        return _kit_te()
    raise AssertionError(objective_id)


def _almost(objective_id: str) -> GameState:
    if objective_id == "ans":
        return _state(
            [_system("101", planets={"faunus": "p1"})],
            homes={"p1": "000"},
            techs=("bio", "pfa"),
        )
    if objective_id == "btgk":
        return _kit_btgk()  # both wormholes in one system: 1
    if objective_id == "eh":
        return _state(
            [
                _system("101", planets={"meer": "p1"}),
                _system(
                    "102",
                    planets={
                        "faunus": "p1", "archonvail": "p1", "vorhal": "p1",
                        "tinnes": "p1", "cealdri": "p1",
                    },
                ),  # 11 influence outside home
            ],
            homes={"p1": "101"},
        )
    if objective_id == "fc":
        return _kit_fc()  # all neighbours, but no non-adjacent pair: 1
    if objective_id == "fwm":
        return _state(
            [
                _system("101", _units("spacedock", 1)),
                _system("102", _units("spacedock", 1)),
                _system("105", _units("spacedock", 1)),
            ],
            homes={"p1": "000"},
        )
    if objective_id == "gamf":
        return _state(
            [_system(pos, _units("dreadnought", 1)) for pos in ("101", "102", "103", "104")],
            homes={"p1": "000"},
        )
    if objective_id == "hrm":
        return _state(
            [
                _system("101", planets={"ang": "p1"}),
                _system(
                    "102",
                    planets={
                        "semlore": "p1", "tinnes": "p1", "velnor": "p1",
                        "meharxull": "p1", "thibah": "p1", "gral": "p1",
                        "andeara": "p1",
                    },
                ),  # 11 resources outside home
            ],
            homes={"p1": "101"},
        )
    if objective_id == "lsc":
        return _state(
            [
                _system("101", system_id="42"),
                _system("102", system_id="42"),
                _system("201", _units("cruiser", 1)),
                _system("202", _units("cruiser", 1)),
            ],
            homes={"p1": "301"},
        )
    if objective_id == "mlp":
        return _state(
            [SystemState(position="000", system_id="19")],
            homes={"p1": "000"},
            techs=("ah", "asn", "ic", "l4"),  # four of a colour, no specialty planet
        )
    if objective_id == "mtm":
        return _state(
            [
                _system("101", mechs={"faunus": "p1"}),
                _system("102", mechs={"tinnes": "p1"}),
                _system("103", mechs={"vorhal": "p1"}),
            ],
            homes={"p1": "000"},
        )
    if objective_id == "sai":
        return _state(
            [_system("101", planets={"faunus": "p1"})], homes={"p1": "000"}
        )
    if objective_id == "sb":
        return _state(
            [SystemState(position="000", system_id="19")],
            players=("p1", "p2"),
            homes={"p1": "000"},
            notes=("blue_an", "blue_sftt"),
        )
    if objective_id == "te":
        state = _kit_te()
        state.systems["000"].space_units["p1"] = {"cruiser": 2}
        return state
    raise AssertionError(objective_id)


def _not_met(objective_id: str) -> GameState:
    if objective_id == "ans":
        return _state(
            [SystemState(position="000", system_id="19")],
            homes={"p1": "000"},
            techs=("bio",),
        )
    if objective_id == "btgk":
        return _state([SystemState(position="000", system_id="19")], homes={"p1": "000"})
    if objective_id == "eh":
        return _state(
            [_system("102", planets={"faunus": "p1", "archonvail": "p1",
                                     "vorhal": "p1", "tinnes": "p1"})],
            homes={"p1": "000"},
        )  # 9
    if objective_id == "fc":
        return _state([SystemState(position="000", system_id="19")], homes={"p1": "000"})
    if objective_id == "fwm":
        return _state(
            [
                _system("101", _units("spacedock", 1)),
                _system("102", _units("spacedock", 1)),
            ],
            homes={"p1": "000"},
        )
    if objective_id == "gamf":
        return _state(
            [_system(pos, _units("dreadnought", 1)) for pos in ("101", "102", "103")],
            homes={"p1": "000"},
        )
    if objective_id == "hrm":
        return _state(
            [_system("102", planets={"semlore": "p1", "tinnes": "p1",
                                     "velnor": "p1", "meharxull": "p1",
                                     "thibah": "p1", "gral": "p1"})],
            homes={"p1": "000"},
        )  # 10
    if objective_id == "lsc":
        return _state(
            [
                _system("101", system_id="42"),
                _system("201", _units("cruiser", 1)),
                _system("202", _units("cruiser", 1)),
            ],
            homes={"p1": "301"},
        )  # both systems can only reach anomaly 101
    if objective_id == "mlp":
        return _state(
            [SystemState(position="000", system_id="19")],
            homes={"p1": "000"},
            techs=("ah", "asn"),
        )
    if objective_id == "mtm":
        return _state(
            [
                _system("101", mechs={"faunus": "p1"}),
                _system("102", mechs={"tinnes": "p1"}),
            ],
            homes={"p1": "000"},
        )
    if objective_id == "sai":
        return _state(
            [_system("000", planets={"faunus": "p1"})], homes={"p1": "000"}
        )  # legendary, but in the home system
    if objective_id == "sb":
        return _state([SystemState(position="000", system_id="19")], homes={"p1": "000"})
    if objective_id == "te":
        state = _kit_te()
        state.systems["000"].space_units["p1"] = {"cruiser": 1}
        return state
    raise AssertionError(objective_id)


@pytest.mark.parametrize("objective_id", _STATUS_IDS)
def test_met_board_scores(objective_id: str, pax_registry: StaticDataRegistry) -> None:
    state = _met(objective_id)
    assert _progress(state, pax_registry, objective_id) >= objective_progress.threshold(
        objective_id, state, pax_registry
    )


@pytest.mark.parametrize("objective_id", _STATUS_IDS)
def test_almost_met_board_is_one_short(
    objective_id: str, pax_registry: StaticDataRegistry
) -> None:
    state = _almost(objective_id)
    goal = objective_progress.threshold(objective_id, state, pax_registry)
    assert _progress(state, pax_registry, objective_id) == goal - 1


@pytest.mark.parametrize("objective_id", _STATUS_IDS)
def test_not_met_board_is_below(objective_id: str, pax_registry: StaticDataRegistry) -> None:
    state = _not_met(objective_id)
    goal = objective_progress.threshold(objective_id, state, pax_registry)
    assert _progress(state, pax_registry, objective_id) < goal


# --- event secrets: the private offer at the moment the condition happens --------------------


@pytest.fixture
def bound_pax(pax_registry: StaticDataRegistry) -> Iterator[StaticDataRegistry]:
    previous = rules_hooks.bound_registry()
    rules_hooks.bind_registry(pax_registry)
    yield pax_registry
    rules_hooks.bind_registry(previous)


def _anomaly_grid() -> HexGrid:
    grid = HexGrid()
    grid.place_system("000", "18", anomalies={"NEBULA"})
    return grid


def test_btv_met_needs_space_combat_and_three_ground_forces(
    bound_pax: StaticDataRegistry,
) -> None:
    state = _state([_system("000")], phase=Phase.ACTION, secret="btv")
    state.systems["000"].space_units["p1"] = {"infantry": 3}
    objective_events.on_combat_end(state, _anomaly_grid(), _combat(), "p1")
    assert _claims(state) == ["btv"]


def test_btv_almost_met_has_two_ground_forces(bound_pax: StaticDataRegistry) -> None:
    state = _state([_system("000")], phase=Phase.ACTION, secret="btv")
    state.systems["000"].space_units["p1"] = {"infantry": 2}
    objective_events.on_combat_end(state, _anomaly_grid(), _combat(), "p1")
    assert _claims(state) == []


def test_btv_not_met_is_a_ground_combat(bound_pax: StaticDataRegistry) -> None:
    state = _state([_system("000")], phase=Phase.ACTION, secret="btv")
    state.systems["000"].space_units["p1"] = {"infantry": 3}
    objective_events.on_combat_end(state, _anomaly_grid(), _combat("ground"), "p1")
    assert _claims(state) == []


def test_dyp_met_needs_a_win_and_five_non_fighter_ships(
    bound_pax: StaticDataRegistry,
) -> None:
    state = _state([_system("000")], phase=Phase.ACTION, secret="dyp")
    state.systems["000"].space_units["p1"] = {"cruiser": 5}
    objective_events.on_combat_end(state, HexGrid(), _combat(), "p1")
    assert _claims(state) == ["dyp"]


def test_dyp_almost_met_has_four_ships(bound_pax: StaticDataRegistry) -> None:
    state = _state([_system("000")], phase=Phase.ACTION, secret="dyp")
    state.systems["000"].space_units["p1"] = {"cruiser": 4}
    objective_events.on_combat_end(state, HexGrid(), _combat(), "p1")
    assert _claims(state) == []


def test_dyp_not_met_without_the_win(bound_pax: StaticDataRegistry) -> None:
    state = _state([_system("000")], phase=Phase.ACTION, secret="dyp")
    state.systems["000"].space_units["p1"] = {"cruiser": 5}
    objective_events.on_combat_end(state, HexGrid(), _combat(), "p2")
    assert _claims(state) == []


def test_sar_met_needs_an_opponent_strictly_ahead(bound_pax: StaticDataRegistry) -> None:
    state = _state([_system("000")], phase=Phase.ACTION, secret="sar")
    state.players["p1"].victory_points = 3
    state.players["p2"].victory_points = 5
    objective_events.on_combat_end(state, HexGrid(), _combat(), "p1")
    assert _claims(state) == ["sar"]


def test_sar_almost_met_is_a_tie(bound_pax: StaticDataRegistry) -> None:
    state = _state([_system("000")], phase=Phase.ACTION, secret="sar")
    state.players["p1"].victory_points = 5
    state.players["p2"].victory_points = 5
    objective_events.on_combat_end(state, HexGrid(), _combat(), "p1")
    assert _claims(state) == []


def test_sar_not_met_opponent_is_behind(bound_pax: StaticDataRegistry) -> None:
    state = _state([_system("000")], phase=Phase.ACTION, secret="sar")
    state.players["p1"].victory_points = 5
    state.players["p2"].victory_points = 3
    objective_events.on_combat_end(state, HexGrid(), _combat(), "p1")
    assert _claims(state) == []


def test_uf_met_needs_flagship_and_three_fighters(bound_pax: StaticDataRegistry) -> None:
    state = _state([_system("000")], phase=Phase.ACTION, secret="uf")
    state.systems["000"].space_units["p1"] = {"flagship": 1, "fighter": 3}
    objective_events.on_combat_end(state, HexGrid(), _combat(), "p1")
    assert _claims(state) == ["uf"]


def test_uf_almost_met_has_two_fighters(bound_pax: StaticDataRegistry) -> None:
    state = _state([_system("000")], phase=Phase.ACTION, secret="uf")
    state.systems["000"].space_units["p1"] = {"flagship": 1, "fighter": 2}
    objective_events.on_combat_end(state, HexGrid(), _combat(), "p1")
    assert _claims(state) == []


def test_uf_not_met_without_the_flagship(bound_pax: StaticDataRegistry) -> None:
    state = _state([_system("000")], phase=Phase.ACTION, secret="uf")
    state.systems["000"].space_units["p1"] = {"cruiser": 1, "fighter": 3}
    objective_events.on_combat_end(state, HexGrid(), _combat(), "p1")
    assert _claims(state) == []


def test_dp_met_after_a_for_outcome_of_the_third_law(
    bound_pax: StaticDataRegistry,
) -> None:
    state = _state([SystemState(position="000", system_id="19")],
                   phase=Phase.ACTION, secret="dp")
    state.decks.agenda_laws = {"a": "for", "b": "for", "c": "for"}
    objective_events.on_laws_changed(state, for_outcome=True)
    assert _claims(state) == ["dp"]


def test_dp_almost_met_is_an_against_outcome(bound_pax: StaticDataRegistry) -> None:
    state = _state([SystemState(position="000", system_id="19")],
                   phase=Phase.ACTION, secret="dp")
    state.decks.agenda_laws = {"a": "for", "b": "for", "c": "for"}
    objective_events.on_laws_changed(state, for_outcome=False)
    assert _claims(state) == []


def test_dp_not_met_has_only_two_laws(bound_pax: StaticDataRegistry) -> None:
    state = _state([SystemState(position="000", system_id="19")],
                   phase=Phase.ACTION, secret="dp")
    state.decks.agenda_laws = {"a": "for", "b": "for"}
    objective_events.on_laws_changed(state, for_outcome=True)
    assert _claims(state) == []


def test_dp_pax_has_no_agenda_start_offer(bound_pax: StaticDataRegistry) -> None:
    state = _state([SystemState(position="000", system_id="19")],
                   phase=Phase.ACTION, secret="dp")
    state.decks.agenda_laws = {"a": "for", "b": "for", "c": "for"}
    objective_events.on_laws_changed(state)  # agenda start
    assert _claims(state) == []


# --- official games never read the PAX declarations -----------------------------------------


def test_official_secret_cards_keep_their_own_evaluators(
    registry: StaticDataRegistry,
) -> None:
    assert _progress(_kit_btgk(), registry, "btgk") == 2  # both in one system still counts
    assert _progress(_kit_fwm(), registry, "fwm") == 4  # every dock, adjacency ignored
    assert _progress(_kit_sb(), registry, "sb") == 3  # every note, owners ignored
    assert _progress(_kit_sai(), registry, "sai") == 3  # one legendary is enough


def test_pax_threaten_enemies_counts_an_eliminated_players_home(
    pax_registry: StaticDataRegistry,
) -> None:
    """R_elimination notes/35-36: "another player's home system" includes an eliminated one."""
    state = _state(
        [_system("101", _units("cruiser", 3)), _system("102")],
        homes={"p1": "000"},
    )
    state.eliminated_players = [EliminatedPlayer(player_id="p9", home_position="102")]
    assert grid_from_state(state, pax_registry).are_adjacent("101", "102")
    assert _progress(state, pax_registry, "te") == 3


def test_pax_establish_hegemony_counts_other_players_home_planets(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX "outside of your home system": only p1's own home is excluded (user decision)."""
    state = _state(
        [
            _system("101"),
            _system(
                "102",
                planets={
                    "faunus": "p1", "archonvail": "p1", "vorhal": "p1",
                    "tinnes": "p1", "cealdri": "p1", "wellon": "p1",
                },
            ),
        ],
        homes={"p1": "101", "p2": "102"},
    )
    assert _progress(state, pax_registry, "eh") == 13


def test_pax_hoard_raw_materials_counts_other_players_home_planets(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state(
        [
            _system("101"),
            _system(
                "102",
                planets={
                    "semlore": "p1", "tinnes": "p1", "velnor": "p1",
                    "meharxull": "p1", "thibah": "p1", "gral": "p1",
                    "andeara": "p1", "industrex": "p1",
                },
            ),
        ],
        homes={"p1": "101", "p2": "102"},
    )
    assert _progress(state, pax_registry, "hrm") == 13


# --- Review fixes (T-0109) -------------------------------------------------------------------


def test_fc_threshold_ignores_eliminated_players(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """R_elimination: an eliminated player is no longer part of the game (both versions)."""
    state = _state(
        [SystemState(position="000", system_id="19")],
        players=("p1", "p2", "p3"),
        homes={"p1": "000"},
    )
    state.eliminated_players = [EliminatedPlayer(player_id="p3", home_position="102")]
    assert objective_progress.threshold("fc", state, registry) == 1
    assert objective_progress.threshold("fc", state, pax_registry) == 1


def test_fwm_second_dock_in_one_system_adds_no_qualifying_system(
    pax_registry: StaticDataRegistry,
) -> None:
    """The PAX text asks for 3 space docks in SYSTEMS not adjacent; one dock per system."""
    state = _state(
        [
            _system("101", {"p1": {"spacedock": 2}}),
            _system("102", _units("spacedock", 1)),
        ],
        homes={"p1": "000"},
    )
    assert _progress(state, pax_registry, "fwm") == 1


def test_sai_counts_an_offboard_legendary_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    """Custodia Vigilia has no board position, so it is not in any home system."""
    state = _state([_system("101", planets={"emelpar": "p1"})], homes={"p1": "000"})
    state.offboard_planets = {"custodiavigilia": "p1"}
    assert _progress(state, pax_registry, "sai") == 2


def _claimable_event_state(
    objective_id: str, registry: StaticDataRegistry
) -> tuple[GameState, HexGrid]:
    """A PAX event secret whose claim is open, with ``active_combat`` as at a real combat end."""
    if objective_id == "dp":
        state = _state(
            [SystemState(position="000", system_id="19")],
            phase=Phase.ACTION,
            secret="dp",
        )
        state.decks.agenda_laws = {"a": "for", "b": "for", "c": "for"}
        objective_events.on_laws_changed(state, for_outcome=True)
        return state, grid_from_state(state, registry)

    state = _state([_system("000", system_id="42" if objective_id == "btv" else "19")],
                   phase=Phase.ACTION, secret=objective_id)
    if objective_id == "btv":
        state.systems["000"].space_units["p1"] = {"infantry": 3}
    elif objective_id == "dyp":
        state.systems["000"].space_units["p1"] = {"cruiser": 5}
    elif objective_id == "sar":
        state.players["p1"].victory_points = 3
        state.players["p2"].victory_points = 5
    elif objective_id == "uf":
        state.systems["000"].space_units["p1"] = {"flagship": 1, "fighter": 3}
    combat = _combat()
    state.active_combat = combat
    grid = grid_from_state(state, registry)
    objective_events.on_combat_end(state, grid, combat, "p1")
    return state, grid


@pytest.mark.parametrize("objective_id", _EVENT_IDS)
def test_event_offer_is_claimable_and_seen_by_the_bot(
    objective_id: str, bound_pax: StaticDataRegistry
) -> None:
    state, grid = _claimable_event_state(objective_id, bound_pax)
    assert objective_id in objective_events.claimable(state, bound_pax, "p1")
    moves = bot_legal_moves(PaxGame("pax", bound_pax, state, grid), "p1")
    assert any(
        isinstance(move, ObjectiveClaim) and move.objective_id == objective_id
        for move in moves
    ), moves


def _dp_agenda_state(registry: StaticDataRegistry) -> GameState:
    state = _agenda_state(registry, ["conventions"])
    state.players["p1"].private.secret_objectives = ["dp"]
    state.decks.agenda_laws = {"a": "for", "b": "for"}
    return agenda_phase.reveal_agenda(state, registry, "p2")


def test_dp_for_outcome_through_agenda_resolve(
    bound_pax: StaticDataRegistry,
) -> None:
    state = _dp_agenda_state(bound_pax)
    work = state.clone()
    agenda_phase._resolve(work, bound_pax, "for", by_speaker=True)  # noqa: SLF001
    assert objective_events.claimable(work, bound_pax, "p1") == ["dp"]


def test_dp_against_outcome_through_agenda_resolve(
    bound_pax: StaticDataRegistry,
) -> None:
    state = _dp_agenda_state(bound_pax)
    work = state.clone()
    agenda_phase._resolve(work, bound_pax, "against", by_speaker=True)  # noqa: SLF001
    assert "conventions" not in work.decks.agenda_laws
    assert objective_events.claimable(work, bound_pax, "p1") == []
