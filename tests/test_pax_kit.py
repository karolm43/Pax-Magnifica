"""Tests of the shared PAX card test kit (T-0101, R67 §67.8).

Worked examples: E-Res Siphons (official 4 trade goods, PAX 3; state-level and through a
real POST) and Centralize Galactic Trade (official cost 10, PAX 14). The negative case is a
replaced PAX secret objective with its declaration removed (``btv``): the kit refuses it as
inert. Probes pin the one registration predicate (leader unlock / window use variants) and the
real map / real label paths.
"""

from __future__ import annotations

import pytest

from src.core import (
    faction_components,
    leaders,
    objective_progress,
    objectives,
    rules_hooks,
    triggers,
    variants,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import (
    GameState,
    ObjectivesState,
    Phase,
    StatusPhaseState,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from tests.pax_kit import (
    PaxCardCase,
    PaxGame,
    PaxKitError,
    PaxRun,
    UnregisteredPaxCardError,
    bot_legal_moves,
    objective_value,
    paired_games,
    pax_registration,
    pending_offer_labels,
    playability,
    run_pax_case,
    web_data,
)

ERS = "technologies:ers"
CENTRALIZE = "public_objectives:centralize_trade"

# p1 holds E-Res Siphons and a ship in system 102; p2 activates that system.
ERS_BASE_TG = 3
ERS_OFFICIAL_GAIN = 4
ERS_PAX_GAIN = 3
ACTIVATE_102 = "tactical:activate:102"
SCORE_CENTRALIZE = "status:score:centralize_trade"


# --- Worked example 1: E-Res Siphons (a PAX hook) -------------------------------------------


def _ers_setup(state: GameState, _registry: StaticDataRegistry) -> None:
    state.players["p1"].technologies = [ERS.partition(":")[2]]
    state.players["p1"].trade_goods = ERS_BASE_TG
    state.systems["102"].space_units = {"p1": {"cruiser": 1}}


def _ers_act(game: PaxGame) -> None:
    triggers.fire(
        game.state,
        GameEvent.SYSTEM_ACTIVATED,
        Moment.AFTER,
        subject="p2",
        ctx={"player": "p2", "position": "102"},
    )


def _ers_case() -> PaxCardCase:
    """E-Res Siphons worked example (official 4 TG, PAX 3 TG)."""

    def expect_official(run: PaxRun) -> None:
        assert run.after.players["p1"].trade_goods == ERS_BASE_TG + ERS_OFFICIAL_GAIN
        assert run.label == ACTIVATE_102
        assert run.entry is not None
        assert (run.entry.kind, run.entry.action) == ("tactical", "tactical.activate")
        assert ("tg", "p1", ERS_OFFICIAL_GAIN) in _tg_facts(run)

    def expect_pax(run: PaxRun) -> None:
        assert run.after.players["p1"].trade_goods == ERS_BASE_TG + ERS_PAX_GAIN
        assert run.label == ACTIVATE_102
        assert run.entry is not None
        assert (run.entry.kind, run.entry.action) == ("tactical", "tactical.activate")
        assert ("tg", "p1", ERS_PAX_GAIN) in _tg_facts(run)

    return PaxCardCase(
        component_key=ERS,
        label=ACTIVATE_102,
        setup=_ers_setup,
        act=_ers_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=lambda run: run.after.players["p1"].trade_goods,
        mechanisms=("bot-legal-moves", "web-data"),
    )


def _tg_facts(run: PaxRun) -> set[tuple[str, str, int | None]]:
    return {
        (fact.type, fact.player_id or "", fact.delta)
        for fact in run.facts
        if fact.type == "tg"
    }


def test_e_res_siphons_passes_through_the_kit(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    result = run_pax_case(_ers_case(), official=registry, pax=pax_registry)
    assert result.pax.after.players["p1"].trade_goods == ERS_BASE_TG + ERS_PAX_GAIN
    assert result.official.after.players["p1"].trade_goods == ERS_BASE_TG + ERS_OFFICIAL_GAIN


def test_e_res_siphons_through_a_real_post(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Finding 2/4: the API act is read back and the server's own label/entry is used."""

    def act(game: PaxGame) -> None:
        response = game.client.post("/tactical/activate", json={"position": "102"})
        assert response.status_code == 200, response.text

    def expect_official(run: PaxRun) -> None:
        assert run.after.players["p1"].trade_goods == ERS_BASE_TG + ERS_OFFICIAL_GAIN
        assert run.label == ACTIVATE_102  # the endpoint's commit label
        assert run.entry is not None
        assert (run.entry.kind, run.entry.action) == ("tactical", "tactical.activate")
        assert run.entry.subject == "102"

    def expect_pax(run: PaxRun) -> None:
        assert run.after.players["p1"].trade_goods == ERS_BASE_TG + ERS_PAX_GAIN
        assert run.label == ACTIVATE_102
        assert run.entry is not None
        assert ("tg", "p1", ERS_PAX_GAIN) in _tg_facts(run)

    case = PaxCardCase(
        component_key=ERS,
        setup=_ers_setup,
        act=act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=lambda run: run.after.players["p1"].trade_goods,
    )
    result = run_pax_case(case, official=registry, pax=pax_registry, with_client=True)
    assert result.pax.after.players["p1"].trade_goods == ERS_BASE_TG + ERS_PAX_GAIN


def test_the_kit_restores_the_binding_without_an_official_fixture(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Finding 7: the default ``official=None`` path also restores the previous binding."""
    rules_hooks.bind_registry(registry)
    run_pax_case(_ers_case(), pax=pax_registry)  # official registry built inside
    assert rules_hooks.bound_registry() is registry


def test_pax_registration_is_off_in_an_official_game(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    assert pax_registration(pax_registry, ERS)
    assert not pax_registration(registry, ERS)


# --- Worked example 2: Centralize Galactic Trade (an objective declaration) ------------------


def _centralize_setup(state: GameState, _registry: StaticDataRegistry) -> GameState:
    state.phase = Phase.STATUS
    state.active_player_id = "p1"
    state.players["p1"].trade_goods = 14
    state.objectives = ObjectivesState(revealed=["centralize_trade"])
    state.status = StatusPhaseState()
    return state


def _centralize_act(game: PaxGame) -> GameState:
    return objectives.score_public(
        game.state, game.registry, HexGrid(), "p1", "centralize_trade"
    )


def _centralize_case() -> PaxCardCase:
    def expect_official(run: PaxRun) -> None:
        player = run.after.players["p1"]
        assert (player.trade_goods, player.victory_points) == (4, 2)  # 14 - 10, +2 VP
        assert run.entry is not None
        assert run.entry.action == "objective.score"

    def expect_pax(run: PaxRun) -> None:
        player = run.after.players["p1"]
        assert (player.trade_goods, player.victory_points) == (0, 2)  # 14 - 14, +2 VP
        assert run.entry is not None
        assert run.entry.action == "objective.score"

    return PaxCardCase(
        component_key=CENTRALIZE,
        label=SCORE_CENTRALIZE,
        setup=_centralize_setup,
        act=_centralize_act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        outcome=lambda run: (
            run.after.players["p1"].trade_goods,
            run.after.players["p1"].victory_points,
        ),
        mechanisms=(
            "objective-progress",
            "objective-score",
            "objective-payment",
            "objective-bot-value",
        ),
    )


def test_centralize_trade_passes_through_the_kit(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """The literal HexGrid() in the case act is fine: helpers use the game's real map."""
    result = run_pax_case(_centralize_case(), official=registry, pax=pax_registry)
    assert result.pax.after.players["p1"].trade_goods == 0
    assert result.pax.label == SCORE_CENTRALIZE


def test_mechanism_helpers_read_the_pax_version(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    with paired_games(_centralize_case(), official=registry, pax=pax_registry) as (off, px):
        assert objective_value(off, "p1", "centralize_trade") == (14, 10, True)
        assert objective_value(px, "p1", "centralize_trade") == (14, 14, True)
        doc = web_data(px)
        stage2 = doc["objectives"]["stage2Objectives"]
        entry = next(row for row in stage2 if row["key"] == "centralize_trade")
        assert entry["progressThreshold"] == 14
        assert any(action.kind == "status_score" for action in bot_legal_moves(off))
        assert pending_offer_labels(px) == []
        assert playability(px) == []


# --- Finding 1: the helpers use the game's real map -------------------------------------------


def _movement_state(state: GameState, _registry: StaticDataRegistry) -> GameState:
    """103 (Jord) and 104 (Moll Primus) are adjacent; p1 can move 104 -> 103."""
    state.phase = Phase.ACTION
    state.active_player_id = "p1"
    state.systems["103"] = SystemState(position="103", system_id="01")
    state.systems["104"] = SystemState(position="104", system_id="02")
    state.systems["104"].space_units = {"p1": {"cruiser": 1}}
    state.tactical_step = TacticalStep.MOVEMENT
    state.active_system = "103"
    state.turn_active_system = "103"
    return state


def test_a_map_dependent_case_uses_the_state_grid(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """A movement move exists only when the helper passes the game's grid (not ``HexGrid()``)."""

    def expect_moves(run: PaxRun) -> None:
        moves = [
            action
            for action in bot_legal_moves(run.game, "p1")
            if action.kind == "tactical_move"
        ]
        assert any(action.from_position == "104" for action in moves), moves

    case = PaxCardCase(
        component_key=ERS,
        setup=_movement_state,
        act=lambda _game: None,
        expect_official=expect_moves,
        expect_pax=expect_moves,
        mechanisms=("bot-legal-moves",),
        visible=False,
        same_in_both=True,
    )
    run_pax_case(case, official=registry, pax=pax_registry)


# --- Negative: an uncoded PAX card is refused ------------------------------------------------


def _no_op_case(
    *, visible: bool, same_in_both: bool = True, label: str | None = None
) -> PaxCardCase:
    """An E-Res case whose act changes nothing - exercises the kit's failure paths."""

    def expect_nothing(_run: PaxRun) -> None:
        return None

    return PaxCardCase(
        component_key=ERS,
        label=label,
        act=lambda _game: None,
        expect_official=expect_nothing,
        expect_pax=expect_nothing,
        visible=visible,
        same_in_both=same_in_both,
    )


def test_a_case_for_an_uncoded_card_fails_the_registration_check(
    registry: StaticDataRegistry,
    pax_registry: StaticDataRegistry,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def expect_nothing(_run: PaxRun) -> None:
        return None

    # T-0109 codes every replaced secret objective; remove btv's declaration to reproduce
    # the interim "replaced, not declared" state.
    monkeypatch.delitem(
        objective_progress._VARIANT_OBJECTIVES,  # noqa: SLF001
        ("black_spectrum", "secret_objectives:btv"),
    )
    case = PaxCardCase(
        component_key="secret_objectives:btv",  # replaced, not declared for PAX
        act=lambda _game: None,
        expect_official=expect_nothing,
        expect_pax=expect_nothing,
        visible=False,
        same_in_both=True,
    )
    with pytest.raises(UnregisteredPaxCardError, match="secret_objectives:btv"):
        run_pax_case(case, official=registry, pax=pax_registry)


def test_a_visible_action_without_an_activity_entry_fails(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """A real quiet label with no state change derives no entry (the server would store none)."""
    with pytest.raises(PaxKitError, match="no Activity entry"):
        run_pax_case(
            _no_op_case(visible=True, label="window:test"),
            official=registry,
            pax=pax_registry,
        )


def test_a_visible_state_act_needs_the_real_label(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Finding 4: a visible state-level act without the endpoint label is refused."""
    with pytest.raises(PaxKitError, match="real commit label"):
        run_pax_case(_no_op_case(visible=True), official=registry, pax=pax_registry)


def test_identical_outcomes_need_an_explicit_opt_out(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Finding 8: the official and PAX runs must differ unless ``same_in_both=True``."""
    with pytest.raises(PaxKitError, match="same Activity facts"):
        run_pax_case(
            _no_op_case(visible=False, same_in_both=False),
            official=registry,
            pax=pax_registry,
        )
    run_pax_case(
        _no_op_case(visible=False, same_in_both=True),
        official=registry,
        pax=pax_registry,
    )


# --- Finding 3: one predicate covers every variant-aware registry -----------------------------


def test_pax_registered_accepts_a_variant_leader_unlock(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    key = "leaders:test_pax_kit_leader"

    def predicate(_state: GameState, _registry: StaticDataRegistry, _player: str) -> bool:
        return True

    monkeypatch.setitem(pax_registry.variant_replaced, key, "black_spectrum")
    try:
        leaders.register_unlock("test_pax_kit_leader", variant="black_spectrum")(predicate)
        assert pax_registration(pax_registry, key)
        assert (
            variants.pax_component_status(pax_registry, key) == variants.PAX_STATUS_CODED
        )
    finally:
        leaders._VARIANT_UNLOCKS.pop(("black_spectrum", "test_pax_kit_leader"), None)  # noqa: SLF001


def test_pax_registered_accepts_a_variant_window_use(
    pax_registry: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    key = "leaders:test_pax_kit_window"

    def check(_state: GameState, _registry: StaticDataRegistry, _player: str) -> None:
        return None

    monkeypatch.setitem(pax_registry.variant_replaced, key, "black_spectrum")
    faction_components.window_use("leader", "test_pax_kit_window", variant="black_spectrum")(
        check
    )
    try:
        assert pax_registration(pax_registry, key)
        assert variants.pax_component_status(pax_registry, key) == variants.PAX_STATUS_CODED
    finally:
        faction_components._VARIANT_WINDOW_USES.pop(  # noqa: SLF001
            ("black_spectrum", key), None
        )


def test_no_pax_registration_for_an_official_only_key(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Finding 8: the official registry never reports a PAX registration."""
    assert not pax_registration(registry, ERS)
    assert not pax_registration(registry, CENTRALIZE)


# --- Case validation, mechanisms, the API client ----------------------------------------------


def test_an_unknown_mechanism_is_rejected() -> None:
    with pytest.raises(PaxKitError, match="Unknown"):
        PaxCardCase(
            component_key=ERS,
            act=lambda _game: None,
            expect_official=lambda _run: None,
            expect_pax=lambda _run: None,
            mechanisms=("plaiability",),  # typo
        )


def test_a_malformed_component_key_is_rejected() -> None:
    with pytest.raises(PaxKitError, match="category"):
        PaxCardCase(
            component_key="ers",
            act=lambda _game: None,
            expect_official=lambda _run: None,
            expect_pax=lambda _run: None,
        )


def test_an_objective_mechanism_needs_an_objective(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    def expect_nothing(_run: PaxRun) -> None:
        return None

    case = PaxCardCase(
        component_key=ERS,
        act=lambda _game: None,
        expect_official=expect_nothing,
        expect_pax=expect_nothing,
        mechanisms=("objective-progress",),
        visible=False,
        same_in_both=True,
    )
    with pytest.raises(PaxKitError, match="non-objective"):
        run_pax_case(case, official=registry, pax=pax_registry)


def test_the_pair_exposes_an_api_client_of_the_right_content_set(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    seen: dict[str, str] = {}

    def act(game: PaxGame) -> None:
        state = game.client.get("/state").json()["state"]
        seen[game.mode] = state["decks"]["content_set"]

    def expect_official(run: PaxRun) -> None:
        assert run.after.players["p1"].technologies == []

    def expect_pax(run: PaxRun) -> None:
        assert run.after.players["p1"].technologies == []

    case = PaxCardCase(
        component_key=ERS,
        act=act,
        expect_official=expect_official,
        expect_pax=expect_pax,
        visible=False,
        same_in_both=True,
    )
    run_pax_case(case, official=registry, pax=pax_registry, with_client=True)
    assert seen == {"official": "official", variants.PAX: variants.PAX}


def test_the_default_state_is_the_same_in_both_halves(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """Same seed + same setup => the same starting state apart from the content set."""

    def expect_official(run: PaxRun) -> None:
        assert run.before.players["p2"].player_id == "p2"

    def expect_pax(run: PaxRun) -> None:
        assert run.before.players["p2"].player_id == "p2"

    case = PaxCardCase(
        component_key=ERS,
        act=lambda _game: None,
        expect_official=expect_official,
        expect_pax=expect_pax,
        visible=False,
        same_in_both=True,
    )
    result = run_pax_case(case, official=registry, pax=pax_registry)
    official_state = result.official.before.model_copy(
        update={"decks": result.pax.before.decks}
    )
    assert official_state == result.pax.before
