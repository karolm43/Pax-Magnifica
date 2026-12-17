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
    neighbors,
    objective_events,
    objective_payment,
    objective_progress,
    objectives,
    production,
    rules_hooks,
    triggers,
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
from src.core.hex_grid import Hex, HexGrid
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state
from src.engine.actions import ObjectiveClaim
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, bot_legal_moves, run_pax_case
from tests.test_agenda_effects import _state as _agenda_state
from tests.test_pax_ruling_coverage import pax_ruling

_COLORS = ("red", "blue", "green", "yellow")
_STATUS_IDS = (
    "ans", "btgk", "eh", "fc", "fwm", "gamf", "hrm", "lsc",
    "mlp", "mtm", "sai", "sb", "te", "pem", "dhw", "fsn",
)
_EVENT_IDS = ("btv", "dyp", "dp", "sar", "uf")
_CONDITIONAL = frozenset({"btgk", "fc", "dhw", "fsn"})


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


def _kit_pem() -> GameState:
    state = _state(
        [_system("101", planets={"jord": "p1"})],
        homes={"p1": "000"},
        techs=("sd2",),
    )
    state.systems["101"].planet_units = {"jord": {"p1": {"spacedock": 1}}}
    return state


def _kit_dhw() -> GameState:
    state = _state([_system("000")], homes={"p1": "000"})
    state.players["p1"].relic_fragments = ["crf1", "hrf1"]
    return state


def _kit_fsn() -> GameState:
    state = _state([_system("000")], homes={"p1": "000"})
    state.players["p1"].private.action_cards = ["a1", "a2", "a3", "a4", "a5"]
    return state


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
    "pem": _kit_pem,
    "dhw": _kit_dhw,
    "fsn": _kit_fsn,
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
    if objective_id in ("dhw", "fsn"):
        mechanisms = (*mechanisms, "objective-payment")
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
    if objective_id == "pem":
        return _kit_pem()
    if objective_id == "dhw":
        state = _state(
            [_system("101", planets={"centauri": "p1"})], homes={"p1": "000"}
        )
        state.players["p1"].relic_fragments = ["crf1", "hrf1"]
        return state
    if objective_id == "fsn":
        state = _state(
            [
                _system("000", system_id="18"),
                _system("101", _units("cruiser", 1)),
            ],
            homes={"p1": "501"},
        )
        state.players["p1"].private.action_cards = ["a1", "a2", "a3", "a4", "a5"]
        return state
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
    if objective_id == "pem":
        # abyz (3 resources) + PAX Space Dock II (+5) = 8, one short of 9.
        state = _state(
            [_system("101", planets={"abyz": "p1"})],
            homes={"p1": "000"},
            techs=("sd2",),
        )
        state.systems["101"].planet_units = {"abyz": {"p1": {"spacedock": 1}}}
        return state
    if objective_id == "dhw":
        state = _state([_system("000")], homes={"p1": "000"})
        state.players["p1"].relic_fragments = ["crf1", "hrf1"]  # no matching planet
        return state
    if objective_id == "fsn":
        state = _met("fsn")
        state.players["p1"].private.action_cards = ["a1", "a2", "a3", "a4"]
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
    if objective_id == "pem":
        return _state([_system("000")], homes={"p1": "000"})
    if objective_id == "dhw":
        return _state([_system("000")], homes={"p1": "000"})
    if objective_id == "fsn":
        state = _state([_system("000")], homes={"p1": "000"})
        state.players["p1"].private.action_cards = ["a1"]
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


# --- T-0378: C_objectives erect-a-monument ... mechanize-the-military (PAX points) --------------
# Every test below runs on the PAX content set through the real core path
# (``objective_progress`` / ``objectives.score_public`` / payments), not a reimplementation.


def _score_public(
    state: GameState, registry: StaticDataRegistry, objective_id: str
) -> GameState:
    state.objectives.revealed = [objective_id]
    return objectives.score_public(
        state, registry, grid_from_state(state, registry), "p1", objective_id
    )


@pax_ruling("C_objectives/erect-a-monument/1")
def test_erect_a_monument_spends_resources_in_status_tg_may_pay(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX text is 12 resources (official 8); TG pay as resources, ready planets pay too.

    Resources spent earlier (planets exhausted in the action phase) no longer count: the
    progress reads only what can still be spent at scoring in the status phase.
    """
    state = _state(
        [_system("101", planets={"abyz": "p1", "centauri": "p1"})],
        homes={"p1": "000"},
    )
    state.players["p1"].trade_goods = 8
    assert _progress(state, pax_registry, "monument") == 12  # 3 + 1 resources + 8 TG
    assert objective_progress.threshold("monument", state, pax_registry) == 12
    one_short = state.clone()
    one_short.players["p1"].trade_goods = 7
    assert objective_progress.evaluate(
        one_short, pax_registry, grid_from_state(one_short, pax_registry), "p1", "monument"
    ) == (11, 12, False)
    assert objective_progress.evaluate(
        state, pax_registry, grid_from_state(state, pax_registry), "p1", "monument"
    ) == (12, 12, True)
    spent_early = state.clone()
    spent_early.players["p1"].exhausted_planets = ["abyz", "centauri"]
    assert _progress(spent_early, pax_registry, "monument") == 8  # only the TG remain
    after = _score_public(state, pax_registry, "monument")
    assert after.players["p1"].trade_goods == 0
    assert set(after.players["p1"].exhausted_planets) == {"abyz", "centauri"}
    assert "p1" in after.objectives.scored["monument"]
    assert after.players["p1"].victory_points == 1


@pax_ruling("C_objectives/found-a-golden-age/1")
def test_found_a_golden_age_spends_resources_in_status_tg_may_pay(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state([_system("101", planets={"abyz": "p1"})], homes={"p1": "000"})
    state.players["p1"].trade_goods = 21
    # PAX goal is 24 resources: the ready planet (3) plus trade goods paying as resources.
    assert _progress(state, pax_registry, "golden_age") == 24
    assert objective_progress.threshold("golden_age", state, pax_registry) == 24
    state.players["p1"].exhausted_planets = ["abyz"]  # spent in the action phase: no effect
    assert _progress(state, pax_registry, "golden_age") == 21
    state.players["p1"].exhausted_planets = []
    after = _score_public(state, pax_registry, "golden_age")
    assert after.players["p1"].trade_goods == 0
    assert "abyz" in after.players["p1"].exhausted_planets
    assert after.players["p1"].victory_points == 2


@pax_ruling("C_objectives/hold-vast-reserves/1")
def test_hold_vast_reserves_pax_spend_tg_pays_as_both(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX: 10 influence + 10 resources + 10 TG in the status phase; TG may pay as either."""
    state = _state(
        [_system("101", planets={"abyz": "p1", "centauri": "p1", "meer": "p1"})],
        homes={"p1": "000"},
    )
    state.players["p1"].trade_goods = 30
    # One planet pays resources OR influence (abyz 3res, centauri inf, meer inf);
    # trade goods backfill both shortfalls on top of the 10-TG component.
    assert objective_progress.threshold("vast_reserves", state, pax_registry) == 30
    assert _progress(state, pax_registry, "vast_reserves") == 30
    poor = state.clone()
    poor.players["p1"].trade_goods = 0
    assert _progress(poor, pax_registry, "vast_reserves") < 30
    after = _score_public(state, pax_registry, "vast_reserves")
    assert "p1" in after.objectives.scored["vast_reserves"]
    assert after.players["p1"].trade_goods < 30  # the mixed payment was actually spent


@pax_ruling("C_objectives/manipulate-galactic-law/1")
def test_manipulate_galactic_law_spends_influence_in_status_tg_may_pay(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state([_system("101", planets={"meer": "p1"})], homes={"p1": "000"})
    state.players["p1"].trade_goods = 20
    # PAX goal is 24 influence: meer (4) exhausts for influence, TG pay the rest.
    assert _progress(state, pax_registry, "manipulate_law") == 24
    assert objective_progress.threshold("manipulate_law", state, pax_registry) == 24
    state.players["p1"].exhausted_planets = ["meer"]  # spent earlier: only TG can pay now
    assert _progress(state, pax_registry, "manipulate_law") == 20
    state.players["p1"].exhausted_planets = []
    after = _score_public(state, pax_registry, "manipulate_law")
    assert "meer" in after.players["p1"].exhausted_planets
    assert after.players["p1"].trade_goods == 0
    assert after.players["p1"].victory_points == 2


def _magmus_token_state(objective_id: str, tactical: int, strategic: int) -> GameState:
    """A Muaat player with Magmus unlocked, home planet controlled, tokens in both pools."""
    state = _state(
        [_system("000", planets={"wellon": "p1", "muaat": "p1"})],
        homes={"p1": "000"},
    )
    state.objectives.revealed = [objective_id]
    player = state.players["p1"]
    player.faction = "muaat"
    player.leader_states["muaatcommander"] = "unlocked"
    player.tactical_cc = tactical
    player.strategic_cc = strategic
    return state


@pax_ruling("C_objectives/galvanize-the-people/1", "C_objectives/galvanize-the-people/2")
def test_galvanize_pax_nine_tokens_magmus_per_strategy_token(
    bound_pax: StaticDataRegistry,
) -> None:
    pax_registry = bound_pax
    """PAX count is 9 tokens spent in the status phase.

    Each of the 3 strategy-pool tokens among the 9 raises its own Magmus offer (one trade
    good each, accepted after scoring); the 6 tactical tokens raise none.
    """
    state = _magmus_token_state("galvanize", tactical=6, strategic=3)
    assert _progress(state, pax_registry, "galvanize") == 9
    assert objective_progress.threshold("galvanize", state, pax_registry) == 9
    # Tokens spent in the action phase do not accumulate toward the goal: pools only.
    early = state.clone()
    early.players["p1"].strategic_cc = 0
    assert _progress(early, pax_registry, "galvanize") == 6
    after = _score_public(state, pax_registry, "galvanize")
    player = after.players["p1"]
    assert (player.tactical_cc, player.strategic_cc) == (0, 0)
    offers = [o for o in triggers.offers_for(after, "p1") if "Magmus" in o.label]
    assert len(offers) == 3
    for offer in offers:
        after = triggers.accept_offer(after, "p1", offer.id, None)
    assert after.players["p1"].trade_goods == 3


@pax_ruling("C_objectives/lead-from-the-front/1", "C_objectives/lead-from-the-front/2")
def test_lead_from_the_front_pax_five_tokens_magmus_per_strategy_token(
    registry: StaticDataRegistry, bound_pax: StaticDataRegistry
) -> None:
    pax_registry = bound_pax
    """PAX count is 5 tokens (official 3); spent in the status phase, Magmus fires per token."""
    state = _magmus_token_state("lead", tactical=3, strategic=2)
    assert _progress(state, pax_registry, "lead") == 5
    assert objective_progress.threshold("lead", state, pax_registry) == 5
    assert objective_progress.threshold("lead", state, registry) == 3
    early = state.clone()
    early.players["p1"].tactical_cc = 0  # spent in the action phase: gone from the pools
    assert _progress(early, pax_registry, "lead") == 2
    after = _score_public(state, pax_registry, "lead")
    offers = [o for o in triggers.offers_for(after, "p1") if "Magmus" in o.label]
    assert len(offers) == 2  # one per strategy-pool token, none for the tactical ones


@pax_ruling("C_objectives/establish-hegemony/1")
def test_establish_hegemony_single_planet_with_attachments(
    pax_registry: StaticDataRegistry,
) -> None:
    """Arcturus (4 influence) with its attachments alone reaches the PAX 12 outside home."""
    state = _state([_system("101", planets={"arcturus": "p1"})], homes={"p1": "000"})
    assert _progress(state, pax_registry, "eh") == 4
    state.planet_attachments = {
        "arcturus": ["nanoforge", "ds", "pw", "toe", "ls", "terraform"]
    }
    assert _progress(state, pax_registry, "eh") == 13
    assert _progress(state, pax_registry, "eh") >= objective_progress.threshold(
        "eh", state, pax_registry
    )


@pax_ruling("C_objectives/establish-hegemony/2")
def test_establish_hegemony_archons_gift_does_not_apply(
    pax_registry: StaticDataRegistry,
) -> None:
    """Xxcha Archon's Gift flexes SPENDING only; Hegemony reads raw influence values.

    Abyz is 3 resources / 0 influence: with the breakthrough unlocked the spend progress
    (sway_council) uses the larger value, the control progress stays at the influence.
    """
    state = _state([_system("101", planets={"abyz": "p1"})], homes={"p1": "000"})
    player = state.players["p1"]
    player.faction = "xxcha"
    player.breakthrough_unlocked = True
    assert _progress(state, pax_registry, "eh") == 0
    assert _progress(state, pax_registry, "sway_council") == 3  # flex active for spending


@pax_ruling("C_objectives/establish-hegemony/3")
def test_establish_hegemony_other_players_home_counts(
    pax_registry: StaticDataRegistry,
) -> None:
    """Only p1's own home is excluded: planets in p2's home system count (13 influence)."""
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


@pax_ruling("C_objectives/hoard-raw-materials/1")
def test_hoard_raw_materials_single_planet_with_attachments(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state([_system("101", planets={"arcturus": "p1"})], homes={"p1": "000"})
    assert _progress(state, pax_registry, "hrm") == 4
    state.planet_attachments = {
        "arcturus": ["nanoforge", "ds", "mw", "rw", "ls", "terraform"]
    }
    assert _progress(state, pax_registry, "hrm") == 13


@pax_ruling("C_objectives/hoard-raw-materials/2")
def test_hoard_raw_materials_archons_gift_does_not_apply(
    pax_registry: StaticDataRegistry,
) -> None:
    """Centauri is 1 resource / 3 influence: Archon's Gift must not raise the control value."""
    state = _state([_system("101", planets={"centauri": "p1"})], homes={"p1": "000"})
    player = state.players["p1"]
    player.faction = "xxcha"
    player.breakthrough_unlocked = True
    assert _progress(state, pax_registry, "hrm") == 1
    assert _progress(state, pax_registry, "monument") == 3  # flex active for spending


@pax_ruling("C_objectives/hoard-raw-materials/3")
def test_hoard_raw_materials_other_players_home_counts(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state(
        [
            _system("101"),
            _system(
                "102",
                planets={
                    "semlore": "p1", "tinnes": "p1", "velnor": "p1", "meharxull": "p1",
                    "thibah": "p1", "gral": "p1", "andeara": "p1", "industrex": "p1",
                },
            ),
        ],
        homes={"p1": "101", "p2": "102"},
    )
    assert _progress(state, pax_registry, "hrm") == 13


@pax_ruling("C_objectives/gather-a-mighty-fleet/1")
def test_gather_a_mighty_fleet_other_home_counts_own_home_excluded(
    pax_registry: StaticDataRegistry,
) -> None:
    """A dreadnought in another player's home counts; one in p1's own home does not."""
    state = _state(
        [
            _system("000", _units("dreadnought", 1)),  # p1 home: excluded
            _system("102", _units("dreadnought", 1)),  # p2 home: counts
            _system("101", _units("dreadnought", 1)),
            _system("103", _units("dreadnought", 1)),
            _system("201", _units("dreadnought", 1)),
            _system("202", _units("dreadnought", 1)),
        ],
        homes={"p1": "000", "p2": "102"},
    )
    assert _progress(state, pax_registry, "gamf") == 5


@pax_ruling("C_objectives/mechanize-the-military/1")
def test_mechanize_the_military_planet_mechs_other_home_counts(
    pax_registry: StaticDataRegistry,
) -> None:
    """Only mechs ON PLANETS count, and only p1's own home system is excluded."""
    state = _state(
        [
            _system("000", mechs={"faunus": "p1"}),  # own home: excluded
            _system("102", mechs={"tinnes": "p1"}),  # p2 home planet: counts
            _system("101", mechs={"vorhal": "p1"}),
            _system("103", mechs={"neutera": "p1"}),
            _system("201", {"p1": {"mech": 1}}),  # a mech in SPACE: not on a planet
        ],
        homes={"p1": "000", "p2": "102"},
    )
    assert _progress(state, pax_registry, "mtm") == 3


@pax_ruling("C_objectives/fuel-the-war-machine/1")
def test_fuel_the_war_machine_pairwise_nonadjacent_systems(
    pax_registry: StaticDataRegistry,
) -> None:
    """A second dock in one system adds nothing; the three systems must be pairwise apart."""
    adjacent = _state(
        [
            _system("101", {"p1": {"spacedock": 2}}),
            _system("102", _units("spacedock", 1)),
            _system("103", _units("spacedock", 1)),
        ],
        homes={"p1": "000"},
    )
    # 101-102 and 102-103 are adjacent, 101-103 are not: a non-adjacent pair, no triple.
    assert _progress(adjacent, pax_registry, "fwm") == 2
    doubled = adjacent.clone()
    doubled.systems["101"].space_units["p1"]["spacedock"] = 1
    assert _progress(doubled, pax_registry, "fwm") == 2  # one dock per system counts
    spread = _state(
        [
            _system("101", _units("spacedock", 1)),
            _system("103", _units("spacedock", 1)),
            _system("105", _units("spacedock", 1)),
        ],
        homes={"p1": "000"},
    )
    assert _progress(spread, pax_registry, "fwm") >= 3


@pax_ruling("C_objectives/foster-cohesion/1")
def test_foster_cohesion_guild_ships_make_no_neighbours(
    pax_registry: StaticDataRegistry,
) -> None:
    """The Hacan Guild Ships ability does not make a player neighbours with everyone."""
    state = _state(
        [
            _system("101", _units("carrier", 1)),
            _system("501", {"p2": {"carrier": 1}}),
        ],
        homes={"p1": "000"},
    )
    state.players["p1"].faction = "hacan"
    grid = grid_from_state(state, pax_registry)
    assert neighbors.neighbors_by_player(state, grid)["p1"] == set()
    assert objective_progress.progress(state, pax_registry, grid, "p1", "fc") == 0


@pax_ruling("C_objectives/foster-cohesion/2")
def test_foster_cohesion_alpha_beta_wormhole_neighbours(
    pax_registry: StaticDataRegistry, bound_pax: StaticDataRegistry
) -> None:
    """Units/planet in an alpha system neighbour the Creuss player's beta-system presence."""
    by_units = _state(
        [
            _system("101", _units("cruiser", 1), system_id="26"),  # alpha tile
            _system("501", {"p2": {"cruiser": 1}}, system_id="25"),  # beta tile
        ],
        homes={"p1": "000"},
    )
    by_units.players["p2"].faction = "ghost"  # Creuss: Quantum Entanglement links alpha-beta
    grid = grid_from_state(by_units, bound_pax)
    assert neighbors.neighbors_by_player(by_units, grid)["p1"] == {"p2"}
    by_planet = _state(
        [
            _system("101", planets={"lodor": "p1"}, system_id="26"),
            _system("501", {"p2": {"cruiser": 1}}, system_id="25"),
        ],
        homes={"p1": "000"},
    )
    by_planet.players["p2"].faction = "ghost"
    grid = grid_from_state(by_planet, bound_pax)
    assert neighbors.neighbors_by_player(by_planet, grid)["p1"] == {"p2"}


@pax_ruling("C_objectives/foster-cohesion/3")
def test_foster_cohesion_eliminated_players_are_not_others(
    pax_registry: StaticDataRegistry,
) -> None:
    """"All other players" excludes eliminated ones: the goal drops to the active count."""
    state = _state(
        [SystemState(position="000", system_id="19")],
        players=("p1", "p2", "p3"),
        homes={"p1": "000"},
    )
    state.eliminated_players = [EliminatedPlayer(player_id="p3", home_position="102")]
    assert objective_progress.threshold("fc", state, pax_registry) == 1


@pax_ruling("C_objectives/foster-cohesion/4")
def test_foster_cohesion_required_pair_must_not_be_neighbours(
    pax_registry: StaticDataRegistry,
) -> None:
    """All neighbours in ONE system: no pair of them is non-neighbouring, so progress < goal."""
    together = _state(
        [_system("101", {"p1": {"infantry": 1}, "p2": {"infantry": 1}, "p3": {"infantry": 1}})],
        players=("p1", "p2", "p3"),
        homes={"p1": "000"},
    )
    assert _progress(together, pax_registry, "fc") == 1  # capped below the goal of 2
    assert _progress(together, pax_registry, "fc") < objective_progress.threshold(
        "fc", together, pax_registry
    )
    split = _met("fc")  # p2 and p3 sit in non-adjacent systems: the pair exists
    assert _progress(split, pax_registry, "fc") >= objective_progress.threshold(
        "fc", split, pax_registry
    )


@pax_ruling("C_objectives/expand-borders/1")
def test_expand_borders_other_home_counts_fracture_and_own_home_do_not(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX text: 7 planets outside The Fracture and YOUR home system (only your own)."""
    state = _state(
        [
            _system("000", planets={"wellon": "p1"}),  # own home: excluded
            _system("101", planets={"faunus": "p1", "tinnes": "p1", "vorhal": "p1"}),
            _system("102", planets={"meer": "p1", "primor": "p1"}),  # p2 home: counts
            _system("103", planets={"neutera": "p1"}),
            _system("frac1", planets={"industrex": "p1"}),  # The Fracture: excluded
        ],
        homes={"p1": "000", "p2": "102"},
    )
    assert _progress(state, pax_registry, "expand_borders") == 6
    assert objective_progress.threshold("expand_borders", state, pax_registry) == 7


@pax_ruling("C_objectives/expand-borders/2")
def test_expand_borders_offboard_custodia_vigilia_counts(
    pax_registry: StaticDataRegistry,
) -> None:
    """A planet card with no board position is in no system: outside Fracture and home."""
    state = _state([_system("101", planets={"faunus": "p1"})], homes={"p1": "000"})
    assert _progress(state, pax_registry, "expand_borders") == 1
    state.offboard_planets = {"custodiavigilia": "p1"}
    assert _progress(state, pax_registry, "expand_borders") == 2


@pax_ruling("C_objectives/explore-deep-space/1")
def test_explore_deep_space_one_unit_and_stellar_converter(
    pax_registry: StaticDataRegistry,
) -> None:
    """One unit is enough; a system whose only planets were destroyed has no planets."""
    state = _state(
        [_system("101", _units("fighter", 1), system_id="38")], homes={"p1": "000"}
    )
    assert _progress(state, pax_registry, "deep_space") == 0  # abyz+fria still there
    state.systems["101"].destroyed_planets = ["abyz"]
    assert _progress(state, pax_registry, "deep_space") == 0  # fria remains
    state.systems["101"].destroyed_planets = ["abyz", "fria"]
    assert _progress(state, pax_registry, "deep_space") == 1  # the single fighter qualifies


@pax_ruling("C_objectives/explore-deep-space/2")
def test_explore_deep_space_fracture_system_does_not_count(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state(
        [
            _system("101", _units("cruiser", 1), system_id="43"),
            _system("102", _units("cruiser", 1), system_id="43"),
            _system("frac1", _units("cruiser", 1), system_id="43"),
        ],
        homes={"p1": "000"},
    )
    assert _progress(state, pax_registry, "deep_space") == 2


@pax_ruling("C_objectives/intimidate-council/1")
def test_intimidate_council_mecatol_ships_and_ground_do_not_count(
    pax_registry: StaticDataRegistry,
) -> None:
    """Only SHIPS adjacent to Mecatol Rex count; its own system and ground forces do not."""
    mecatol = _system("000", _units("cruiser", 3), system_id="18")
    beside = _system("101", {"p1": {"infantry": 1}}, planets={"wellon": "p1"})
    beside.planet_units = {"wellon": {"p1": {"pds": 1}}}
    state = _state([mecatol, beside], homes={"p1": "102"})
    assert _progress(state, pax_registry, "intimidate") == 0
    state.systems["101"].space_units["p1"] = {"cruiser": 1}
    assert _progress(state, pax_registry, "intimidate") == 1
    two = _state(
        [
            _system("000", _units("cruiser", 3), system_id="18"),
            _system("101", _units("cruiser", 1)),
            _system("102", _units("cruiser", 1)),
        ],
        homes={"p1": "102"},
    )
    assert objective_progress.evaluate(
        two, pax_registry, grid_from_state(two, pax_registry), "p1", "intimidate"
    ) == (2, 3, False)
    three = _state(
        [
            _system("000", _units("cruiser", 3), system_id="18"),
            _system("101", _units("cruiser", 1)),
            _system("102", _units("cruiser", 1)),
            _system("103", _units("cruiser", 1)),
        ],
        homes={"p1": "102"},
    )
    assert objective_progress.evaluate(
        three, pax_registry, grid_from_state(three, pax_registry), "p1", "intimidate"
    ) == (3, 3, True)


@pax_ruling("C_objectives/intimidate-council/2")
def test_intimidate_council_fracture_system_does_not_count(
    pax_registry: StaticDataRegistry,
) -> None:
    """A Fracture system adjacent to Mecatol Rex is excluded even with ships (custom grid
    puts frac1 next to Mecatol geometrically, so only the Fracture rule can exclude it)."""
    state = _state(
        [
            _system("000", system_id="18"),
            _system("101", _units("cruiser", 1)),
            _system("frac1", _units("cruiser", 1)),
        ],
        homes={"p1": "102"},
    )
    grid = HexGrid()
    grid.place_system("000", "18", hex_override=Hex(0, 0, 0))
    grid.place_system("101", "19", hex_override=Hex(1, 0, -1))
    grid.place_system("frac1", "19", hex_override=Hex(0, 1, -1))
    grid.build_edges()
    assert "frac1" in grid.neighbors("000")
    assert objective_progress.progress(state, pax_registry, grid, "p1", "intimidate") == 1


@pax_ruling("C_objectives/intimidate-council/3")
def test_intimidate_council_needs_three_non_fracture_systems(
    pax_registry: StaticDataRegistry,
) -> None:
    """The card asks for ships in 3 non-Fracture systems adjacent to Mecatol Rex."""
    grid = HexGrid()
    grid.place_system("000", "18", hex_override=Hex(0, 0, 0))
    grid.place_system("101", "19", hex_override=Hex(1, 0, -1))
    grid.place_system("102", "20", hex_override=Hex(0, 1, -1))
    grid.place_system("103", "21", hex_override=Hex(-1, 0, 1))
    grid.place_system("frac1", "19", hex_override=Hex(-1, 1, 0))
    grid.build_edges()
    assert {"101", "102", "103", "frac1"} <= set(grid.neighbors("000"))
    two_non_fracture = _state(
        [
            _system("000", system_id="18"),
            _system("101", _units("cruiser", 1)),
            _system("102", _units("cruiser", 1)),
            _system("103"),
            _system("frac1", _units("cruiser", 1)),
        ],
        homes={"p1": "102"},
    )
    assert objective_progress.progress(
        two_non_fracture, pax_registry, grid, "p1", "intimidate"
    ) == 2
    three_non_fracture = _state(
        [
            _system("000", system_id="18"),
            _system("101", _units("cruiser", 1)),
            _system("102", _units("cruiser", 1)),
            _system("103", _units("cruiser", 1)),
            _system("frac1", _units("cruiser", 1)),
        ],
        homes={"p1": "102"},
    )
    assert objective_progress.evaluate(
        three_non_fracture, pax_registry, grid, "p1", "intimidate"
    ) == (3, 3, True)


@pax_ruling("C_objectives/make-history/1", "C_objectives/make-history/6")
def test_make_history_any_unit_kind_and_shared_system(
    pax_registry: StaticDataRegistry,
) -> None:
    """One unit suffices (ship, ground force, structure); PAX 1.1 (P20): another player's unit
    in the system disqualifies it for both players."""
    shared = _system(
        "101", {"p1": {"cruiser": 1}, "p2": {"infantry": 1}},
        system_id="97", planets={"faunus": "p3"},
    )
    grid_state = _state([shared])
    grid = grid_from_state(grid_state, pax_registry)
    assert objective_progress.progress(grid_state, pax_registry, grid, "p1", "make_history") == 0
    assert objective_progress.progress(grid_state, pax_registry, grid, "p2", "make_history") == 0
    ship = _state([_system("101", _units("cruiser", 1), system_id="43")])
    assert _progress(ship, pax_registry, "make_history") == 1
    structure = _state(
        [_system("101", system_id="97", planets={"faunus": "p1"})]
    )
    structure.systems["101"].planet_units = {"faunus": {"p1": {"pds": 1}}}
    assert _progress(structure, pax_registry, "make_history") == 1
    ground = _state([_system("101", {"p1": {"infantry": 1}}, system_id="43")])
    assert _progress(ground, pax_registry, "make_history") == 1


@pax_ruling("C_objectives/make-history/2")
def test_make_history_legendary_plus_anomaly_counts_once(
    pax_registry: StaticDataRegistry,
) -> None:
    """Mirage in an anomaly, or Nano-Forge in one, makes that ONE system count once."""
    mirage = _system("101", _units("cruiser", 1), system_id="43")  # supernova tile
    mirage.added_planets = ["mirage"]
    assert _progress(_state([mirage]), pax_registry, "make_history") == 1
    nano = _system("101", _units("cruiser", 1), system_id="43")
    nano.added_planets = ["wellon"]
    state = _state([nano])
    state.planet_attachments = {"wellon": ["nanoforge"]}
    assert _progress(state, pax_registry, "make_history") == 1


@pax_ruling("C_objectives/make-history/3")
def test_make_history_dimensional_tear_is_an_anomaly(
    bound_pax: StaticDataRegistry,
) -> None:
    """A Vuil'raith Dimensional Tear (its dock) makes the system an anomaly for the card."""
    state = _state(
        [_system("101", {"p1": {"cruiser": 1, "spacedock": 1}})],
        homes={"p1": "000"},
    )
    state.players["p1"].faction = "cabal"
    grid = grid_from_state(state, bound_pax)
    assert grid.anomalies_at("101")
    assert _progress(state, bound_pax, "make_history") == 1
    bare = _state(
        [_system("101", {"p1": {"cruiser": 1, "spacedock": 1}})],
        homes={"p1": "000"},
    )
    assert _progress(bare, bound_pax, "make_history") == 0


@pax_ruling("C_objectives/make-history/4")
def test_make_history_mecatol_and_home_systems_excluded_three_needed(
    pax_registry: StaticDataRegistry,
) -> None:
    """PAX: 3 systems outside EVERY home; Mecatol Rex itself never counts."""
    state = _state(
        [
            _system("000", _units("cruiser", 1), system_id="18"),
            _system("101", _units("cruiser", 1), system_id="43"),
            _system("102", _units("cruiser", 1), system_id="43"),
            _system("103", _units("cruiser", 1), system_id="43"),
            _system("104", _units("cruiser", 1), system_id="43"),
        ],
        homes={"p1": "101", "p2": "102"},
    )
    state.eliminated_players = [EliminatedPlayer(player_id="p9", home_position="103")]
    # Only 104 qualifies: Mecatol is out, and 101/102/103 are home systems (incl. eliminated).
    assert _progress(state, pax_registry, "make_history") == 1
    assert objective_progress.threshold("make_history", state, pax_registry) == 3


@pax_ruling("C_objectives/make-history/5")
def test_make_history_mecatol_counts_while_affirmation_is_for(
    bound_pax: StaticDataRegistry,
) -> None:
    """While Affirmation of Divine Right is For, Mecatol Rex is legendary and counts --
    but the non-home requirement still applies to it."""
    systems = [_system("000", _units("cruiser", 1), system_id="18")]
    assert _progress(_state(systems), bound_pax, "make_history") == 0
    for_law = _state(systems)
    for_law.decks.agenda_laws = {"absol_affirmation": "for"}
    assert _progress(for_law, bound_pax, "make_history") == 1
    home = _state(systems, homes={"p2": "000"})
    home.decks.agenda_laws = {"absol_affirmation": "for"}
    assert _progress(home, bound_pax, "make_history") == 0


@pax_ruling("C_objectives/learn-the-secrets-of-the-cosmos/1")
def test_learn_secrets_around_one_system_or_apart_ground_ignored(
    pax_registry: StaticDataRegistry,
) -> None:
    """Three ship systems may sit around one central system or apart; ground forces do
    not count (a mech-only system next to an anomaly earns nothing)."""
    # Apart, on the real map: 201/202/203 ships against anomalies 101/102/103.
    assert _progress(_met("lsc"), pax_registry, "lsc") == 3
    # Around one system (custom grid): ship systems 101/102/103 ring the centre 000 and
    # each touches its OWN anomaly (201/202/203) placed just beyond it.
    grid = HexGrid()
    grid.place_system("000", "19", hex_override=Hex(0, 0, 0))
    grid.place_system("101", "19", hex_override=Hex(1, 0, -1))
    grid.place_system("102", "19", hex_override=Hex(0, 1, -1))
    grid.place_system("103", "19", hex_override=Hex(-1, 1, 0))
    grid.place_system("201", "42", anomalies={"NEBULA"}, hex_override=Hex(2, 0, -2))
    grid.place_system("202", "42", anomalies={"NEBULA"}, hex_override=Hex(0, 2, -2))
    grid.place_system("203", "42", anomalies={"NEBULA"}, hex_override=Hex(-2, 2, 0))
    grid.build_edges()
    state = _state(
        [
            _system("000", system_id="19"),
            _system("101", _units("cruiser", 1)),
            _system("102", _units("cruiser", 1)),
            _system("103", _units("cruiser", 1)),
            _system("201", system_id="42"),
            _system("202", system_id="42"),
            _system("203", system_id="42"),
        ],
        homes={"p1": "000"},
    )
    for ship, anomaly in (("101", "201"), ("102", "202"), ("103", "203")):
        assert grid.are_adjacent("000", ship)  # around the one central system
        assert grid.anomalies_at(anomaly) and grid.are_adjacent(ship, anomaly)
    around = objective_progress.progress(state, pax_registry, grid, "p1", "lsc")
    assert around == 3
    ground_only = state.clone()
    ground_only.systems["101"].space_units = {}
    ground_only.systems["101"].planet_units = {"wellon": {"p1": {"mech": 2}}}
    assert objective_progress.progress(
        ground_only, pax_registry, grid, "p1", "lsc"
    ) == around - 1


@pax_ruling("C_objectives/learn-the-secrets-of-the-cosmos/2")
def test_learn_secrets_ships_inside_an_anomaly_irrelevant(
    pax_registry: StaticDataRegistry,
) -> None:
    """Ships IN an anomaly do not count unless that system also borders another anomaly."""
    state = _state(
        [
            _system("101", _units("cruiser", 1), system_id="42"),
            _system("000", system_id="19"),
            _system("201", system_id="19"),
        ],
        homes={"p1": "000"},
    )
    assert _progress(state, pax_registry, "lsc") == 0
    state.systems["102"] = _system("102", system_id="42")  # a second, neighbouring anomaly
    assert _progress(state, pax_registry, "lsc") == 1


@pax_ruling("C_objectives/learn-the-secrets-of-the-cosmos/3")
def test_learn_secrets_dimensional_tear_is_an_anomaly(
    bound_pax: StaticDataRegistry,
) -> None:
    """A ship system next to a Dimensional Tear matches it as its anomaly."""
    state = _state(
        [
            _system("101", {"p2": {"spacedock": 1}}),
            _system("102", _units("cruiser", 1)),
        ],
        homes={"p1": "000"},
    )
    state.players["p2"].faction = "cabal"
    grid = grid_from_state(state, bound_pax)
    assert grid.anomalies_at("101")  # the tear itself is the anomaly
    assert _progress(state, bound_pax, "lsc") == 1
    bare = _state(
        [_system("101", {"p2": {"spacedock": 1}}), _system("102", _units("cruiser", 1))],
        homes={"p1": "000"},
    )
    assert _progress(bare, bound_pax, "lsc") == 0


@pax_ruling("C_objectives/learn-the-secrets-of-the-cosmos/4")
def test_learn_secrets_three_different_anomalies_matched(
    pax_registry: StaticDataRegistry,
) -> None:
    """Three ship systems against ONE anomaly match only once; distinct anomalies give 3."""
    one = _state(
        [
            _system("101", system_id="42"),
            _system("000", _units("cruiser", 1)),
            _system("201", _units("cruiser", 1)),
            _system("202", _units("cruiser", 1)),
        ],
        homes={"p1": "000"},
    )
    assert _progress(one, pax_registry, "lsc") == 1
    assert _progress(_met("lsc"), pax_registry, "lsc") == 3


@pax_ruling("C_objectives/master-the-laws-of-physics/1")
def test_master_laws_planet_must_match_colour_and_be_controlled(
    pax_registry: StaticDataRegistry,
) -> None:
    """Four CYBERNETIC technologies plus a controlled CYBERNETIC-specialty planet."""
    cyber = ("ah", "asn", "ic", "l4")
    met = _state(
        [_system("101", planets={"wellon": "p1"})], homes={"p1": "000"}, techs=cyber
    )
    assert _progress(met, pax_registry, "mlp") == 4
    wrong_colour = _state(
        [_system("101", planets={"meer": "p1"})], homes={"p1": "000"}, techs=cyber
    )
    assert _progress(wrong_colour, pax_registry, "mlp") == 3  # meer is WARFARE specialty
    uncontrolled = _state(
        [_system("101", planets={"wellon": "p2"})],
        homes={"p1": "000"},
        techs=cyber,
    )
    assert _progress(uncontrolled, pax_registry, "mlp") == 3
    short = _state(
        [_system("101", planets={"wellon": "p1"})],
        homes={"p1": "000"},
        techs=("ah", "asn", "ic"),
    )
    assert _progress(short, pax_registry, "mlp") == 3


@pax_ruling("C_objectives/master-the-laws-of-physics/2")
def test_master_laws_quantumcore_fills_either_colour_once(
    pax_registry: StaticDataRegistry,
) -> None:
    """Quantumcore is CYBERNETIC+WARFARE: it fills a place in either colour, as ONE tech."""
    cyber = _state(
        [_system("101", planets={"wellon": "p1"})],
        homes={"p1": "000"},
        techs=("ah", "asn", "ic", "absol_techquantumcore"),
    )
    assert len(cyber.players["p1"].technologies) == 4
    assert _progress(cyber, pax_registry, "mlp") == 4  # 3 cyber + Quantumcore, wellon matches
    warfare = _state(
        [_system("101", planets={"meer": "p1"})],
        homes={"p1": "000"},
        techs=("ps", "md_base", "md", "absol_techquantumcore"),
    )
    assert len(warfare.players["p1"].technologies) == 4
    assert _progress(warfare, pax_registry, "mlp") == 4  # 3 warfare + Quantumcore, meer matches
    # The same four technologies do NOT also satisfy a biotic-specialty planet: the
    # Quantumcore counts toward its two colours only, and stays a single technology.
    both = _state(
        [_system("101", planets={"faunus": "p1"})],
        homes={"p1": "000"},
        techs=("ah", "asn", "ic", "absol_techquantumcore"),
    )
    assert _progress(both, pax_registry, "mlp") == 3


@pax_ruling("C_objectives/master-the-sciences/1")
def test_master_the_sciences_readied_planets_vs_two_neighbours(
    pax_registry: StaticDataRegistry,
) -> None:
    """More readied planets than the two neighbours COMBINED; exhausted planets are not
    readied -- neither an exhausted own planet nor exhausted neighbour planets count."""
    def board(p1_exhausted: list[str], p2_exhausted: list[str]) -> GameState:
        state = _state(
            [
                _system("000", planets={
                    "faunus": "p1", "tinnes": "p1", "vorhal": "p1", "neutera": "p1",
                }),
                _system("101", planets={"meer": "p2", "primor": "p2", "arbor": "p2"}),
                _system("103", planets={"tarman": "p3"}),
            ],
            players=("p1", "p2", "p3"),
            homes={"p1": "000"},
        )
        state.players["p1"].exhausted_planets = list(p1_exhausted)
        state.players["p2"].exhausted_planets = list(p2_exhausted)
        return state

    # p1 readied 4; neighbours p2 readied 1 (2 exhausted), p3 readied 1: 4 - (1+1) = 2.
    state = board([], ["primor", "arbor"])
    grid = grid_from_state(state, pax_registry)
    assert neighbors.neighbors_by_player(state, grid)["p1"] == {"p2", "p3"}
    assert objective_progress.progress(state, pax_registry, grid, "p1", "master_science") == 2
    tired = board(["neutera"], ["primor", "arbor"])
    grid = grid_from_state(tired, pax_registry)
    assert objective_progress.progress(tired, pax_registry, grid, "p1", "master_science") == 1
    tied = board(["neutera", "vorhal"], [])
    grid = grid_from_state(tied, pax_registry)
    # p1 readied 2 vs p2 3 + p3 1 combined: not more, progress 0.
    assert objective_progress.progress(tied, pax_registry, grid, "p1", "master_science") == 0


@pax_ruling("C_objectives/master-the-sciences/2")
def test_master_the_sciences_coexistence_counts_ocean_and_relic_do_not(
    pax_registry: StaticDataRegistry,
) -> None:
    """A coexisting player counts the planet as controlled; ocean cards and relic
    pseudo-planets (The Triad) never count as readied planets for this card."""
    state = _state(
        [
            _system("000", planets={
                "faunus": "p1", "tinnes": "p1", "vorhal": "p1", "neutera": "p1",
            }),
            _system("101", planets={"meer": "p2"}),
            _system("103", planets={"primor": "p3"}),
        ],
        players=("p1", "p2", "p3"),
        homes={"p1": "000"},
    )
    state.systems["101"].planet_units = {
        "meer": {"p1": {"infantry": 1}, "p2": {"infantry": 1}}
    }
    state.players["p1"].ocean_cards = ["abyz", "fria", "jord"]
    state.players["p1"].relics = ["thetriad"]
    assert objective_progress.controlled_ready_planets(
        state, pax_registry, "p1", include_coexistence=True
    ) == ["faunus", "meer", "neutera", "tinnes", "vorhal"]
    # p1: 5 (incl. coexisting meer) vs p2 1 + p3 1 combined = 2 -> progress 3.
    # Ocean cards / the Triad pseudo-planet would inflate p1 further if they counted.
    assert _progress(state, pax_registry, "master_science") == 3
    without = state.clone()
    without.systems["101"].planet_units = {"meer": {"p2": {"infantry": 1}}}
    assert objective_progress.controlled_ready_planets(
        without, pax_registry, "p1", include_coexistence=True
    ) == ["faunus", "neutera", "tinnes", "vorhal"]
    assert _progress(without, pax_registry, "master_science") == 2


# --- T-0650: PAX 1.1 secrets Produce en Masse, Destroy Heretical Works, Form a Spy Network ---


@pax_ruling("C_objectives/produce-en-masse/1")
def test_pax_produce_en_masse_needs_nine_unit_production_in_one_non_home_system(
    pax_registry: StaticDataRegistry,
) -> None:
    met = _met("pem")
    assert _progress(met, pax_registry, "pem") == 9
    assert objective_progress.threshold("pem", met, pax_registry) == 9
    assert objective_progress.evaluate(
        met, pax_registry, grid_from_state(met, pax_registry), "p1", "pem"
    ) == (9, 9, True)
    almost = _almost("pem")
    assert _progress(almost, pax_registry, "pem") == 8
    # Non-home means no player's home system: p1's own home and p2's home both exclude it.
    own_home = met.clone()
    own_home.players["p1"].home_position = "101"
    assert _progress(own_home, pax_registry, "pem") == 0
    other_home = met.clone()
    other_home.players["p2"].home_position = "101"
    assert _progress(other_home, pax_registry, "pem") == 0


@pax_ruling("C_objectives/produce-en-masse/2")
def test_pax_produce_en_masse_ignores_planet_production(
    bound_pax: StaticDataRegistry,
) -> None:
    """Aerie Hololattice's planet PRODUCTION is not a unit and does not count (P24)."""
    state = _state(
        [_system("101", planets={"centauri": "p1"})],
        homes={"p1": "000"},
        techs=("ah",),
    )
    state.players["p1"].faction = "argent"
    state.systems["101"].planet_units = {"centauri": {"p1": {"pds": 1}}}
    grid = grid_from_state(state, bound_pax)
    assert production.system_production_value(state, grid, bound_pax, "p1", "101") == 1
    assert objective_progress.progress(state, bound_pax, grid, "p1", "pem") == 0


@pax_ruling("C_objectives/destroy-heretical-works/1")
def test_pax_destroy_heretical_works_payment_and_exhausted_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state(
        [_system("101", planets={"centauri": "p1"})],
        homes={"p1": "000"},
        secret="dhw",
    )
    state.players["p1"].relic_fragments = ["crf1", "hrf1"]
    grid = grid_from_state(state, pax_registry)
    # Progress shows both parts: 2 fragments + 1 matching planet = 3.
    assert objective_progress.progress(state, pax_registry, grid, "p1", "dhw") == 3
    assert objective_progress.threshold("dhw", state, pax_registry) == 3
    assert objective_progress.evaluate(state, pax_registry, grid, "p1", "dhw") == (
        3, 3, True,
    )
    after = objectives.score_secret(state, pax_registry, grid, "p1", "dhw")
    assert "dhw" in after.players["p1"].scored_secrets
    assert after.players["p1"].victory_points == 1
    assert after.players["p1"].relic_fragments == []
    assert after.players["p1"].exhausted_planets == ["centauri"]
    assert after.players["p1"].relics == []  # no relic is gained

    # Unknown Relic Fragment matches any trait; explicit payment is honoured.
    unknown = _state(
        [_system("101", planets={"wellon": "p1"})],
        homes={"p1": "000"},
        secret="dhw",
    )
    unknown.players["p1"].relic_fragments = ["urf1", "crf1"]
    payment = objective_payment.ObjectivePayment(
        fragments=["urf1", "crf1"], planets=["wellon"]
    )
    paid = objective_payment.pay_for_objective(
        unknown, pax_registry, grid_from_state(unknown, pax_registry),
        "p1", "dhw", payment,
    )
    assert paid.players["p1"].relic_fragments == []
    assert paid.players["p1"].exhausted_planets == ["wellon"]


@pax_ruling("C_objectives/destroy-heretical-works/1")
def test_pax_destroy_heretical_works_refuses_an_illegal_planet(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _state(
        [_system("101", planets={"wellon": "p1"})],  # industrial planet
        homes={"p1": "000"},
        secret="dhw",
    )
    state.players["p1"].relic_fragments = ["crf1", "hrf1"]  # cultural + hazardous
    grid = grid_from_state(state, pax_registry)
    with pytest.raises(ValueError, match="does not match"):
        objective_payment.pay_for_objective(
            state, pax_registry, grid, "p1", "dhw",
            objective_payment.ObjectivePayment(
                fragments=["crf1", "hrf1"], planets=["wellon"]
            ),
        )
    with pytest.raises(ValueError, match="exactly 1 planet"):
        objective_payment.pay_for_objective(
            state, pax_registry, grid, "p1", "dhw",
            objective_payment.ObjectivePayment(fragments=["crf1", "hrf1"]),
        )
    exhausted = state.clone()
    exhausted.players["p1"].exhausted_planets = ["wellon"]
    with pytest.raises(ValueError, match="already exhausted"):
        objective_payment.pay_for_objective(
            exhausted, pax_registry, grid, "p1", "dhw",
            objective_payment.ObjectivePayment(
                fragments=["crf1", "hrf1"], planets=["wellon"]
            ),
        )
    # Without a matching ready planet the auto payment cannot cover the objective.
    no_match = _state(
        [_system("101", planets={"centauri": "p1"})],
        homes={"p1": "000"},
        secret="dhw",
    )
    no_match.players["p1"].relic_fragments = ["hrf1", "irf1"]
    assert objective_progress.evaluate(
        no_match, pax_registry, grid_from_state(no_match, pax_registry), "p1", "dhw"
    ) == (2, 3, False)
    with pytest.raises(ValueError, match="cannot afford"):
        objective_payment.pay_for_objective(
            no_match, pax_registry, grid_from_state(no_match, pax_registry), "p1", "dhw"
        )


@pax_ruling("C_objectives/form-a-spy-network/1")
def test_pax_form_a_spy_network_cards_and_adjacent_ships(
    pax_registry: StaticDataRegistry,
) -> None:
    met = _met("fsn")
    assert _progress(met, pax_registry, "fsn") == 5
    assert objective_progress.threshold("fsn", met, pax_registry) == 5
    # 4 cards with the ship, or 5 cards without the ship, are one short.
    assert _progress(_almost("fsn"), pax_registry, "fsn") == 4
    no_ship = _met("fsn")
    no_ship.systems["101"].space_units = {}
    assert _progress(no_ship, pax_registry, "fsn") == 4
    # Ground forces and structures are not ships.
    ground = _met("fsn")
    ground.systems["101"].space_units = {}
    ground.systems["101"].planet_units = {"centauri": {"p1": {"infantry": 3}}}
    assert _progress(ground, pax_registry, "fsn") == 4
    # Another player's home planet is a target; p1's own home is not.
    other_home = _state(
        [
            _system("101", _units("cruiser", 1)),
            _system("102", system_id="27"),
        ],
        homes={"p1": "501", "p2": "102"},
    )
    other_home.players["p1"].private.action_cards = ["a1", "a2", "a3", "a4", "a5"]
    assert _progress(other_home, pax_registry, "fsn") == 5
    own_home = _state(
        [_system("101", _units("cruiser", 1))],
        homes={"p1": "102"},
    )
    own_home.players["p1"].private.action_cards = ["a1", "a2", "a3", "a4", "a5"]
    assert _progress(own_home, pax_registry, "fsn") == 4
    # Scoring discards the 5 action cards in the status phase.
    scoring = _met("fsn")
    scoring.players["p1"].private.secret_objectives = ["fsn"]
    after = objectives.score_secret(
        scoring, pax_registry, grid_from_state(scoring, pax_registry), "p1", "fsn"
    )
    assert "fsn" in after.players["p1"].scored_secrets
    assert after.players["p1"].private.action_cards == []
