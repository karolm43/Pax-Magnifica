"""PAX (Black Spectrum) promissory notes (T-0119, R67 Â§67.8).

Every note gets a ``PaxCardCase`` that runs the same setup and act in an official game and in a
PAX game, plus direct tests of the mechanic the engine has no "play" window for (Fires of the
Gashlai, Gift of Prescience, Support for the Throne are hook-driven). Texts:
``assets/data/promissory_notes/black_spectrum.json``; timing/return:
``core/promissory_play.py``; PAX code: ``core/hooks/promissory_pax.py``.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any

import pytest

from src.core import (
    action_cards,
    active_effects,
    agenda_phase,
    card_amounts,
    initiative_zero,
    production,
    promissory_notes,
    promissory_play,
    rules_hooks,
    transaction,
    triggers,
    variants,
)
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    GameState,
    InvasionPhase,
    InvasionState,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
)
from src.core.hex_grid import HexGrid
from src.core.registry import StaticDataRegistry
from tests.pax_kit import PaxCardCase, PaxGame, PaxRun, run_pax_case
from tests.test_pax_agendas_0 import _agenda_state, _planet_by_influence
from tests.test_pax_ruling_coverage import pax_ruling

SOURCE = variants.BLACK_SPECTRUM
PAX = variants.PAX
KEY = "promissory_notes:{}"


# --- Helpers -----------------------------------------------------------------------------------


def _state() -> GameState:
    """p1 red (Sol) and p2 blue (Sardakk): the note's holder is p1 unless the note is p1's own."""
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="sol", commodity_value=4),
            "p2": PlayerState(player_id="p2", color="blue", faction="sardakk"),
        },
        systems={
            "101": SystemState(position="101", system_id="19"),
            "102": SystemState(position="102", system_id="115"),
        },
        rng_seed=2026,
    )
    state.systems["102"].planet_units = {"planetA": {"p1": {"infantry": 1}}}
    state.systems["102"].planet_owners = {"planetA": "p1"}
    return state


def _faction(state: GameState, faction: str) -> None:
    state.players["p2"].faction = faction


def _hold(state: GameState, note_id: str, player_id: str = "p1") -> None:
    state.players[player_id].private.promissory_notes.append(note_id)


def _playable(state: GameState, registry: StaticDataRegistry, note_id: str) -> bool:
    rows = {row["note_id"]: row for row in promissory_play.playability(state, registry, "p1")}
    assert note_id in rows, rows
    return bool(rows[note_id]["playable"])


def _combat(
    state: GameState, kind: str = "space", step: CombatStep = CombatStep.ROLL
) -> ActiveCombat:
    combat = ActiveCombat(position="102", attacker="p1", defender="p2", kind=kind, step=step)
    state.active_combat = combat
    return combat


def _effect(note_id: str) -> Any:
    effect = rules_hooks.effect_for(KEY.format(note_id))
    assert effect is not None, note_id
    return effect


def _note_in_hand(state: GameState, note_id: str) -> bool:
    return note_id in state.players["p1"].private.promissory_notes


# --- The notes' registrations ------------------------------------------------------------------


def test_all_notes_are_coded_in_pax(pax_registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(pax_registry)
    for note in (
        "antivirus",
        "iff",
        "fires",
        "gift",
        "malevolency",
        "ms",
        "favor",
        "pop",
        "ragh",
        "spynet",
        "ambuscade",
        "<color>_sftt",
        "tekklar",
        "convoys",
        "war_funding",
    ):
        assert (
            variants.pax_component_status(pax_registry, KEY.format(note))
            == variants.PAX_STATUS_CODED
        ), note


def test_official_game_has_no_pax_registration(registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(registry)
    for note in (
        "antivirus",
        "iff",
        "fires",
        "gift",
        "malevolency",
        "ms",
        "favor",
        "pop",
        "ragh",
        "spynet",
        "ambuscade",
        "<color>_sftt",
        "tekklar",
        "convoys",
        "war_funding",
    ):
        assert not variants.pax_registered(registry, KEY.format(note)), note


# --- Per-note kit cases -------------------------------------------------------------------------


def _run(
    note_id: str,
    setup: Callable[[GameState, StaticDataRegistry], None],
    params: Callable[[PaxGame], Mapping[str, Any]] | Mapping[str, Any] | None = None,
    outcome: Callable[[PaxRun], object] | None = None,
    label: str = "tactical:activate:102",
    same_in_both: bool = False,
) -> Any:
    def act(game: PaxGame) -> GameState:
        effect = rules_hooks.effect_for(KEY.format(note_id))
        if effect is not None:
            values = params(game) if callable(params) else dict(params or {})
            try:
                effect(game.state, game.registry, "p1", values)
            except (ValueError, KeyError):
                if game.is_pax:
                    raise  # a PAX effect must accept the PAX state - only the official half differs
        return game.state

    return run_pax_case(
        PaxCardCase(
            component_key=KEY.format(note_id),
            setup=setup,
            act=act,
            expect_official=lambda run: None,
            expect_pax=lambda run: None,
            label=label,
            outcome=outcome or (lambda run: run.after.players["p1"].victory_points),
            mechanisms=("playability", "bot-legal-moves"),
            same_in_both=same_in_both,
        ),
        official=_official(),
        pax=_pax(),
    )


_OFFICIAL: StaticDataRegistry | None = None
_PAX: StaticDataRegistry | None = None


@pytest.fixture(autouse=True)
def _registries(registry: StaticDataRegistry, pax_registry: StaticDataRegistry) -> None:
    """One official and one PAX registry per test (session fixtures: loading is expensive)."""
    global _OFFICIAL, _PAX
    _OFFICIAL, _PAX = registry, pax_registry


def _official() -> StaticDataRegistry:
    global _OFFICIAL
    if _OFFICIAL is None:
        _OFFICIAL = StaticDataRegistry()
    return _OFFICIAL


def _pax() -> StaticDataRegistry:
    global _PAX
    if _PAX is None:
        _PAX = StaticDataRegistry(content_set=PAX)
    return _PAX


def test_antivirus(pax_registry: StaticDataRegistry) -> None:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _faction(state, "nekro")
        _hold(state, "antivirus")
        state.players["p3"] = PlayerState(player_id="p3", color="green", faction="arborec")
        state.seating_order = ["p1", "p2", "p3"]
        state.active_combat = ActiveCombat(
            position="102", attacker="p1", defender="p3", kind="space", step=CombatStep.ROLL
        )

    def outcome(run: PaxRun) -> object:
        return [
            effect.key
            for effect in run.after.active_effects
            if effect.key.endswith("antivirus:ban")
        ]

    _run("antivirus", setup, lambda game: {"__owner": "p2", "__note": "antivirus"}, outcome=outcome)
    rules_hooks.bind_registry(pax_registry)
    assert rules_hooks.effect_for(KEY.format("antivirus")) is not None


def test_malevolency_ignores_a_leaked_bound_grid(
    pax_registry: StaticDataRegistry,
) -> None:
    """Regression (xdist): a map provider left bound by another test must not decide neighbors.

    The kit binds the case's own ``game.grid`` for the act; without that, a leaked empty grid
    made the Malevolency give clause fail with "Choose one of your neighbors".
    """
    from src.core import board_graph

    board_graph.bind_grid_provider(lambda: HexGrid())
    try:
        test_malevolency(pax_registry)
    finally:
        board_graph.bind_grid_provider(None)


def test_iff(pax_registry: StaticDataRegistry) -> None:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _faction(state, "ghost")
        _hold(state, "iff")
        state.active_player_id = "p1"
        state.active_system = "102"
        state.tactical_step = TacticalStep.MOVEMENT

    def outcome(run: PaxRun) -> object:
        return [effect.key for effect in run.after.active_effects if "iff:active" in effect.key]

    _run("iff", setup, lambda game: {"__owner": "p2", "__note": "iff"}, outcome=outcome)


def test_obsidian_note_belongs_to_the_firmament_player(
    pax_registry: StaticDataRegistry,
) -> None:
    """The Obsidian is the Firmament's late-game form (faction module variants, 62.30)."""
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.players["p1"].faction = "firmament"
    state.players["p2"].faction = "sol"
    assert promissory_play.resolve(state, pax_registry, "malevolency")[1] == "p1"


def test_malevolency(pax_registry: StaticDataRegistry) -> None:
    """The give clause is the official one (same function); the status clause is new."""

    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _faction(state, "firmament")
        _hold(state, "malevolency")
        state.systems["101"] = SystemState(position="101", system_id="19")  # a neighbor
        state.systems["101"].space_units["p2"] = {"destroyer": 1}
        state.systems["102"].planet_units.setdefault("planetA", {})["p1"] = {"infantry": 1}
        state.systems["102"].planet_owners["planetA"] = "p1"
        state.systems["102"].planet_owners["alioprima"] = "p1"  # 1 influence to pay

    def outcome(run: PaxRun) -> object:
        return (
            "malevolency" in run.after.players["p2"].private.promissory_notes,
            "malevolency" in run.after.players["p1"].private.promissory_notes,
        )

    _run(
        "malevolency",
        setup,
        {
            "__owner": "p2",
            "__note": "malevolency",
            "player": "p2",
            "planets": ["alioprima"],
            "trade_goods": 0,
        },
        outcome=outcome,
        same_in_both=True,
    )
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "firmament")
    _hold(state, "malevolency")
    state.players["p1"].fleet_cc = 2
    state.phase = Phase.STATUS
    triggers.fire(state, GameEvent.PHASE, Moment.END, ctx={"phase": "status"})
    assert state.players["p1"].fleet_cc == 1
    assert "malevolency" in state.players["p1"].private.promissory_notes  # back to the hand


@pax_ruling("C_promissory_notes/malevolency/6")
def test_pax_malevolency_condition_rejects_another_players_tactical_action(
    pax_registry: StaticDataRegistry,
) -> None:
    """P19: the note's condition refuses a timing window whose subject is another player."""
    from src.core.hooks import promissory_pax
    from src.core.reaction_cards import OpenWindow

    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "firmament")
    window = OpenWindow(GameEvent.TACTICAL_ACTION, Moment.END, {"player": "p2"})
    reason = promissory_pax._malevolency_condition_pax(  # noqa: SLF001
        state, pax_registry, "p1", window
    )
    assert reason == "Malevolency is played at the end of your own tactical action."


def test_military_support(pax_registry: StaticDataRegistry) -> None:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _hold(state, "ms")
        state.systems["102"].planet_units.setdefault("planetA", {})["p1"] = {"infantry": 1}
        state.systems["102"].planet_owners["planetA"] = "p1"

    def outcome(run: PaxRun) -> object:
        return run.after.systems["102"].planet_units["planetA"]["p1"].get("infantry", 0)

    _run("ms", setup, {"planet": "planetA", "__owner": "p2", "__note": "ms"}, outcome=outcome)


def test_promise_of_protection(pax_registry: StaticDataRegistry) -> None:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _faction(state, "mentak")
        _hold(state, "pop")
        state.players["p3"] = PlayerState(player_id="p3", color="green", faction="argent")
        state.seating_order = ["p1", "p2", "p3"]
        state.active_combat = ActiveCombat(
            position="102", attacker="p1", defender="p3", kind="space", step=CombatStep.ROLL
        )
        state.systems["101"] = SystemState(position="101", system_id="19")
        state.systems["101"].space_units["p2"] = {"cruiser": 1}

    def outcome(run: PaxRun) -> object:
        return (
            run.after.systems["101"].space_units.get("p2", {}).get("cruiser", 0),
            run.after.systems["102"].space_units.get("p1", {}).get("cruiser", 0),
        )

    _run(
        "pop",
        setup,
        lambda game: {"ship": "101|space|cruiser", "__owner": "p2", "__note": "pop"},
        outcome=outcome,
    )


def test_ragh(pax_registry: StaticDataRegistry) -> None:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _faction(state, "saar")
        _hold(state, "ragh")
        state.systems["101"] = SystemState(position="101", system_id="19")
        state.systems["101"].planet_units = {"planetB": {"p1": {"spacedock": 1}}}
        state.systems["101"].planet_owners["planetB"] = "p1"
        state.systems["102"].planet_units.setdefault("planetA", {})["p1"] = {"infantry": 1}
        state.systems["102"].planet_owners["planetA"] = "p1"
        triggers.fire(
            state,
            GameEvent.PLANET_CONTROL_GAINED,
            Moment.AFTER,
            subject="p1",
            ctx={"player": "p1", "planet": "planetA", "position": "102", "previous": "p2"},
        )

    def outcome(run: PaxRun) -> object:
        return (
            run.after.systems["102"]
            .planet_units.get("planetA", {})
            .get("p1", {})
            .get("spacedock", 0),
            run.after.systems["101"]
            .planet_units.get("planetB", {})
            .get("p1", {})
            .get("spacedock", 0),
        )

    _run(
        "ragh",
        setup,
        lambda game: {
            "dock": "planetB",
            "__owner": "p2",
            "__note": "ragh",
            "__window": {"ctx": {"planet": "planetA", "position": "102"}},
        },
        outcome=outcome,
    )


def test_spy_net(pax_registry: StaticDataRegistry) -> None:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _faction(state, "yssaril")
        _hold(state, "spynet")
        state.players["p2"].private.action_cards = ["sabotage", "bribery", "salvage"]

    def outcome(run: PaxRun) -> object:
        return [effect.key for effect in run.after.active_effects if "spynet" in effect.key]

    _run("spynet", setup, lambda game: {"__owner": "p2", "__note": "spynet"}, outcome=outcome)


def test_ambuscade(pax_registry: StaticDataRegistry) -> None:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _faction(state, "argent")
        _hold(state, "ambuscade")

    def outcome(run: PaxRun) -> object:
        return [effect.key for effect in run.after.active_effects if "ambuscade" in effect.key]

    _run(
        "ambuscade",
        setup,
        lambda game: {"__owner": "p2", "__note": "ambuscade"},
        outcome=outcome,
        same_in_both=True,
    )


def test_tekklar(pax_registry: StaticDataRegistry) -> None:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _faction(state, "sardakk")
        _hold(state, "tekklar")
        _combat(state, kind="ground")

    def outcome(run: PaxRun) -> object:
        return len([e for e in run.after.active_effects if "tekklar:bonus" in e.key])

    _run("tekklar", setup, lambda game: {"__owner": "p2", "__note": "tekklar"}, outcome=outcome)


def test_convoys(pax_registry: StaticDataRegistry) -> None:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _hold(state, "convoys")
        state.players["p1"].commodity_value = 4
        state.systems["102"].planet_units.setdefault("planetA", {})["p1"] = {"spacedock": 1}
        state.systems["102"].planet_owners["planetA"] = "p1"
        state.active_system = "102"
        state.active_player_id = "p1"
        state.tactical_step = TacticalStep.PRODUCTION

    def outcome(run: PaxRun) -> object:
        return run.after.players["p1"].commodities

    _run("convoys", setup, {"reduce": 2, "__owner": "p2", "__note": "convoys"}, outcome=outcome)


def test_war_funding(pax_registry: StaticDataRegistry) -> None:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _faction(state, "letnev")
        _hold(state, "war_funding")
        _combat(state, step=CombatStep.ASSIGN)

    def outcome(run: PaxRun) -> object:
        return [
            effect.key
            for effect in run.after.active_effects
            if "war_funding" in effect.key or "WAR_FUNDING" in effect.key
        ]

    _run(
        "war_funding",
        setup,
        lambda game: {"__owner": "p2", "__note": "war_funding"},
        outcome=outcome,
        same_in_both=True,
    )


def test_spy_net_pick_takes_one_and_discards_the_other(
    pax_registry: StaticDataRegistry,
) -> None:
    """The Yssaril shows exactly 2 cards; the holder takes 1 and the other is discarded."""
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "yssaril")
    _hold(state, "spynet")
    state.players["p2"].private.action_cards = ["sabotage", "bribery", "salvage"]
    _effect("spynet")(state, pax_registry, "p1", {"__owner": "p2", "__note": "spynet"})
    show = next((o for o in state.pending_offers if "show 2" in o.label), None)
    assert show is not None, [o.label for o in state.pending_offers]
    shown = ["sabotage", "bribery"]
    show_hook = rules_hooks.hook_by_seq(show.hook_seq)
    assert show_hook is not None
    show_hook.fn(
        state,
        show.owner_id or show.player_id,
        {**show.ctx, "params": {"cards": shown}},
    )
    pick = next((o for o in state.pending_offers if "take 1" in o.label), None)
    assert pick is not None, [o.label for o in state.pending_offers]
    assert [str(c) for c in pick.ctx.get("cards") or ()] == shown
    taken = shown[0]
    pick_hook = rules_hooks.hook_by_seq(pick.hook_seq)
    assert pick_hook is not None
    pick_hook.fn(state, pick.owner_id or pick.player_id, {**pick.ctx, "params": {"card": taken}})
    assert taken in state.players["p1"].private.action_cards
    assert shown[1] not in state.players["p2"].private.action_cards
    assert len(state.players["p2"].private.action_cards) == 1


def test_favor_correct_prediction_opens_production(
    pax_registry: StaticDataRegistry,
) -> None:
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.systems["102"].planet_units.setdefault("planetA", {})["p1"] = {"spacedock": 1}
    state.systems["102"].planet_owners["planetA"] = "p1"
    active_effects.add_effect(
        state,
        "promissory_notes:bsp_favor:prediction",
        Duration.AGENDA,
        owner="p1",
        data={"outcome": "for"},
    )
    triggers.fire(
        state,
        GameEvent.AGENDA_OUTCOME_RESOLVED,
        Moment.DURING,
        ctx={"agenda": "x", "outcome": "for", "kind": "for_against"},
    )
    offer = next((o for o in state.pending_offers if "Political Favor" in o.label), None)
    assert offer is not None, [o.label for o in state.pending_offers]
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None
    hook.fn(
        state,
        offer.owner_id or offer.player_id,
        {**offer.ctx, "params": {"position": "102"}},
    )
    assert state.production_grant is not None
    assert state.production_grant.position == "102"
    assert state.production_grant.units == 1


def test_ms_secondary_window_is_pax_only(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    from src.core.game_state import TimingWindow, WindowType
    from src.core.hooks import promissory_pax

    state = _state()
    state.pending_window = TimingWindow(
        window_type=WindowType.STRATEGY_SECONDARY, queue=["p2"], context={"initiative": 3}
    )
    rules_hooks.bind_registry(registry)
    assert promissory_pax.ms_secondary_window(state) == []
    rules_hooks.bind_registry(pax_registry)
    assert len(promissory_pax.ms_secondary_window(state)) == 1


def test_military_support_secondary_window(pax_registry: StaticDataRegistry) -> None:
    """The note pops up while the Sol player resolves the secondary of a strategy card."""
    from src.core.game_state import TimingWindow, WindowType

    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.players["p1"].faction = "arborec"
    _faction(state, "sol")
    _hold(state, "ms")
    state.pending_window = TimingWindow(
        window_type=WindowType.STRATEGY_SECONDARY, queue=["p2"], context={"initiative": 3}
    )
    assert _playable(state, pax_registry, "ms")


# --- The real path: playability + play + disposal/return ---------------------------------------


def test_antivirus_real_play_returns_the_card_and_blocks_the_opponent(
    pax_registry: StaticDataRegistry,
) -> None:
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "nekro")
    _hold(state, "antivirus")
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="arborec")
    state.seating_order = ["p1", "p2", "p3"]
    state.active_combat = ActiveCombat(
        position="102", attacker="p1", defender="p3", kind="space", step=CombatStep.ROLL
    )
    assert _playable(state, pax_registry, "antivirus")
    new_state, implemented = promissory_play.play(state, pax_registry, "p1", "antivirus")
    assert implemented
    assert "antivirus" in new_state.players["p2"].private.promissory_notes
    assert "antivirus" not in new_state.players["p1"].private.promissory_notes
    assert active_effects.has_effect(new_state, "p3", "promissory_notes:bsp_antivirus:ban")
    assert action_cards.forbidden_reason(new_state, "p3") is not None
    assert action_cards.forbidden_reason(new_state, "p1") is None


def test_convoys_real_play_drops_the_limit_and_ends_with_the_production(
    pax_registry: StaticDataRegistry,
) -> None:
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "hacan")
    _hold(state, "convoys")
    planet = next(p for p in pax_registry.planets.values() if (p.resources or 0) >= 2)
    state.systems["102"].planet_units.setdefault(planet.id, {})["p1"] = {"spacedock": 1}
    state.systems["102"].planet_owners[planet.id] = "p1"
    state.active_system = "102"
    state.tactical_step = TacticalStep.PRODUCTION
    state.active_player_id = "p1"
    state.players["p1"].commodities = 0
    assert _playable(state, pax_registry, "convoys")
    before = production.production_limit(state, None, pax_registry, "p1")
    state.players["p1"].trade_goods = 10
    new_state, _ = promissory_play.play(state, pax_registry, "p1", "convoys", {"reduce": 2})
    reduced = before - 2
    assert production.production_limit(new_state, None, pax_registry, "p1") == reduced
    assert new_state.players["p1"].commodities == 2
    assert "convoys" in new_state.players["p2"].private.promissory_notes
    # A split order in the SAME production step: the capacity stays consumed, not refunded.
    for _ in range(2):
        new_state = production.produce(
            new_state,
            HexGrid(),
            pax_registry,
            "p1",
            [production.ProductionOrder("infantry", 1, planet.id)],
        )
        assert production.production_limit(new_state, None, pax_registry, "p1") == reduced
        assert active_effects.has_effect(new_state, "p1", "promissory_notes:bsp_convoys:reduce")
    # The action ends: the reduction must not reach a later production.
    active_effects.expire(new_state, Duration.TACTICAL_ACTION)
    assert not active_effects.has_effect(new_state, "p1", "promissory_notes:bsp_convoys:reduce")
    assert production.production_limit(new_state, None, pax_registry, "p1") == before


def test_convoys_granted_production_ends_on_finish(
    pax_registry: StaticDataRegistry,
) -> None:
    """A card-granted production ends the reduction at "finish" even with no unit produced."""
    from src.core.game_state import ProductionGrant

    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "hacan")
    _hold(state, "convoys")
    planet = next(p for p in pax_registry.planets.values() if (p.resources or 0) >= 2)
    state.systems["102"].planet_units.setdefault(planet.id, {})["p1"] = {"spacedock": 1}
    state.systems["102"].planet_owners[planet.id] = "p1"
    state.active_player_id = "p1"
    state.production_grant = ProductionGrant(
        player_id="p1", position="102", standalone=True, source="test grant"
    )
    new_state, _ = promissory_play.play(state, pax_registry, "p1", "convoys", {"reduce": 1})
    assert active_effects.has_effect(new_state, "p1", "promissory_notes:bsp_convoys:reduce")
    finished = production.skip_grant(new_state)
    assert not active_effects.has_effect(finished, "p1", "promissory_notes:bsp_convoys:reduce")


def test_convoys_does_not_leak_when_nothing_is_produced(
    pax_registry: StaticDataRegistry,
) -> None:
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "hacan")
    _hold(state, "convoys")
    planet = next(p for p in pax_registry.planets.values() if (p.resources or 0) >= 2)
    state.systems["102"].planet_units.setdefault(planet.id, {})["p1"] = {"spacedock": 1}
    state.systems["102"].planet_owners[planet.id] = "p1"
    state.active_system = "102"
    state.tactical_step = TacticalStep.PRODUCTION
    before = production.production_limit(state, None, pax_registry, "p1")
    new_state, _ = promissory_play.play(state, pax_registry, "p1", "convoys", {"reduce": 2})
    assert production.production_limit(new_state, None, pax_registry, "p1") == before - 2
    # No unit was produced; the action ends and the later production sees the full limit.
    active_effects.expire(new_state, Duration.TACTICAL_ACTION)
    assert production.production_limit(new_state, None, pax_registry, "p1") == before


@pytest.mark.parametrize(("active", "expected"), [("p2", 1), ("p1", 2)])
def test_tekklar_real_play_applies_the_roll_modifier(
    pax_registry: StaticDataRegistry, active: str, expected: int
) -> None:
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "sardakk")
    _hold(state, "tekklar")
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="sol")
    state.seating_order = ["p1", "p2", "p3"]
    state.active_player_id = active
    state.active_combat = ActiveCombat(
        position="102", attacker="p1", defender="p3", kind="ground", step=CombatStep.ROLL
    )
    assert _playable(state, pax_registry, "tekklar")
    new_state, _ = promissory_play.play(state, pax_registry, "p1", "tekklar")
    assert (
        rules_hooks.modify(
            rules_hooks.POINT_COMBAT_ROLL_MODIFIER, new_state, "p1", 0, {"kind": "ground"}
        )
        == expected
    )
    assert "tekklar" in new_state.players["p2"].private.promissory_notes


def test_ambuscade_restriction_and_real_play(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core.hooks.factions import argent

    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "argent")
    _hold(state, "ambuscade")
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="sol")
    state.seating_order = ["p1", "p2", "p3"]
    state.active_system = "102"
    state.systems["102"].planet_units.setdefault("planetA", {})["p2"] = {"infantry": 1}
    state.systems["102"].planet_owners["planetA"] = "p2"
    state.invasion = InvasionState(position="102", attacker="p1", phase=InvasionPhase.BOMBARDMENT)
    # The Argent player controls the target: the note may not be played.
    assert not _playable(state, pax_registry, "ambuscade")
    state.systems["102"].planet_owners["planetA"] = "p3"
    assert _playable(state, pax_registry, "ambuscade")
    new_state, _ = promissory_play.play(state, pax_registry, "p1", "ambuscade")
    assert active_effects.has_effect(new_state, "p1", argent.AMBUSCADE_DIE)
    assert "ambuscade" in new_state.players["p2"].private.promissory_notes


def test_war_funding_inputs_have_no_opponent_reroll(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    key = KEY.format("war_funding")
    state = _state()
    rules_hooks.bind_registry(pax_registry)
    pax_inputs = rules_hooks.inputs_for(key)
    assert pax_inputs is not None
    assert [item["key"] for item in pax_inputs(state, pax_registry, "p1")] == ["dice"]
    rules_hooks.bind_registry(registry)
    official_inputs = rules_hooks.inputs_for(key)
    assert official_inputs is not None
    assert [item["key"] for item in official_inputs(state, registry, "p1")] == ["opponent", "dice"]


# --- Hook-driven notes (no play window) --------------------------------------------------------


def test_gift_received_in_the_action_phase_places_the_token_at_once(
    pax_registry: StaticDataRegistry,
) -> None:
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "naalu")
    state.players["p2"].private.promissory_notes.append("gift")
    promissory_notes.transfer(state, "p2", "p1", "gift")
    assert "gift" in state.players["p1"].promissory_notes_in_play
    assert initiative_zero.holder(state) == "p1"


def test_iff_makes_wormhole_systems_adjacent_across_types(
    pax_registry: StaticDataRegistry,
) -> None:
    from src.core import action_adjacency

    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "ghost")
    _hold(state, "iff")
    state.active_player_id = "p1"
    state.active_system = "101"
    state.tactical_step = TacticalStep.MOVEMENT
    state.systems["101"].wormhole_tokens = ["ALPHA"]
    state.systems["102"].wormhole_tokens = ["BETA"]
    state.systems["103"] = SystemState(position="103", system_id="19")
    state.systems["103"].wormhole_tokens = ["DELTA"]
    state.systems["104"] = SystemState(position="104", system_id="19")
    assert _playable(state, pax_registry, "iff")
    new_state, _ = promissory_play.play(state, pax_registry, "p1", "iff")
    adjacent = action_adjacency.extra_adjacent(new_state, "101")
    assert "102" in adjacent  # alpha <-> beta (different types)
    assert "103" not in adjacent  # the delta wormhole does not count
    assert "104" not in adjacent  # no wormhole at all


def test_fires_ignores_prerequisites_and_returns(
    pax_registry: StaticDataRegistry,
) -> None:
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "muaat")
    _hold(state, "fires")
    from src.core import technology

    tech = pax_registry.technologies["pws2"]
    assert technology.upgraded_base_type(tech) == "warsun"
    missing = technology.missing_prerequisites(state, pax_registry, "p1", tech)
    assert sum(missing.values()) > 0
    ignores = rules_hooks.modify(
        rules_hooks.POINT_TECHNOLOGY_FREE_IGNORES,
        state,
        "p1",
        0,
        {"technology": "pws2", "unit_upgrade": "true"},
    )
    assert ignores == sum(missing.values())
    triggers.fire(
        state,
        GameEvent.TECHNOLOGY_RESEARCH,
        Moment.AFTER,
        subject="p1",
        ctx={"player": "p1", "technology": "pws2"},
    )
    assert "fires" in state.players["p2"].private.promissory_notes
    assert "fires" not in state.players["p1"].private.promissory_notes


def test_gaining_the_war_sun_upgrade_does_not_use_fires(
    pax_registry: StaticDataRegistry,
) -> None:
    """C_promissory_notes/fires-of-the-gashlai/1: only a real research uses the note."""
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "muaat")
    _hold(state, "fires")
    from src.core import technology

    technology.grant_technology(state, "p1", "ws")  # a gain, not a research (F_jol_nar: no RA)
    assert "ws" in state.players["p1"].technologies
    assert "fires" in state.players["p1"].private.promissory_notes  # still held


def test_gift_places_in_play_and_the_token(pax_registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "naalu")
    state.players["p2"].private.promissory_notes.append("gift")
    promissory_notes.transfer(state, "p2", "p1", "gift")
    assert "gift" in state.players["p1"].promissory_notes_in_play
    state.phase = Phase.STRATEGY
    state.players["p1"].strategy_cards = [3]
    triggers.fire(state, GameEvent.PHASE, Moment.END, ctx={"phase": "strategy"})
    assert initiative_zero.holder(state) == "p1"
    state.phase = Phase.STATUS
    triggers.fire(state, GameEvent.PHASE, Moment.END, ctx={"phase": "status"})
    assert "gift" in state.players["p2"].private.promissory_notes


@pax_ruling("C_promissory_notes/support-for-the-throne/13")
def test_support_extra_token_ignores_tokens_of_other_promissory_notes(
    pax_registry: StaticDataRegistry,
) -> None:
    """Only another Support for the Throne copy with a token blocks the extra token."""
    rules_hooks.bind_registry(pax_registry)
    state = _support_state()
    state.promissory_tokens = {"blue_ac": ["p3"]}
    _support_tokens(state)
    assert state.promissory_tokens["red_sftt"] == ["p2", "p2"]


@pax_ruling("C_promissory_notes/support-for-the-throne/14")
def test_support_for_the_throne_tokens_and_loss(pax_registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.players["p1"].private.promissory_notes.append("red_sftt")
    promissory_notes.transfer(state, "p1", "p2", "red_sftt")
    assert state.players["p2"].victory_points == 0  # no VP on receipt (D1)
    triggers.fire(
        state,
        GameEvent.STATUS_STEP,
        Moment.WHEN,
        ctx={"step": "reveal_public_objective", "number": 2},
    )
    assert state.promissory_tokens["red_sftt"] == ["p2", "p2"]
    assert state.players["p2"].victory_points == 2
    # A VP lost to an agenda never touches the tokens (user decision 2026-12-06).
    from src.core import objectives

    objectives.award_points(state, "p2", -1, source=objectives.SOURCE_SFTT)
    assert state.promissory_tokens["red_sftt"] == ["p2", "p2"]
    state.systems["101"].space_units["p1"] = {"cruiser": 1}
    triggers.fire(
        state,
        GameEvent.SYSTEM_ACTIVATED,
        Moment.AFTER,
        subject="p2",
        ctx={"player": "p2", "position": "101"},
    )
    assert state.promissory_tokens == {}
    assert state.players["p2"].victory_points == -1  # the agenda's loss stays
    assert "red_sftt" in state.players["p1"].private.promissory_notes


def test_support_elimination_settles_through_elimination(
    pax_registry: StaticDataRegistry,
) -> None:
    """The real elimination path (``elimination._settle_notes``) clears the tokens and the VPs."""
    from src.core import elimination

    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.players["p1"].private.promissory_notes.append("red_sftt")
    promissory_notes.transfer(state, "p1", "p2", "red_sftt")
    triggers.fire(
        state,
        GameEvent.STATUS_STEP,
        Moment.WHEN,
        ctx={"step": "reveal_public_objective", "number": 2},
    )
    assert state.players["p2"].victory_points == 2
    elimination.eliminate(state, pax_registry, "p1")
    assert state.promissory_tokens == {}
    assert state.players["p2"].victory_points == 0
    assert "red_sftt" not in state.players["p2"].promissory_notes_in_play


def test_web_data_exposes_promissory_tokens(pax_registry: StaticDataRegistry) -> None:
    """The viewer can render the control tokens on Support for the Throne."""
    from src.api.web_data import build_web_data
    from src.core import state_grid

    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.players["p1"].private.promissory_notes.append("red_sftt")
    promissory_notes.transfer(state, "p1", "p2", "red_sftt")
    triggers.fire(
        state,
        GameEvent.STATUS_STEP,
        Moment.WHEN,
        ctx={"step": "reveal_public_objective", "number": 2},
    )
    grid = state_grid.grid_from_state(state, pax_registry)
    data = build_web_data(grid, pax_registry, state, game_name="pax", now=1.0)
    p2 = next(row for row in data["playerData"] if row["discordId"] == "p2")
    assert p2["promissoryTokens"] == {"red_sftt": ["p2", "p2"]}


def test_support_tokens_blocked_by_mutual_exchange(pax_registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.players["p1"].private.promissory_notes.append("red_sftt")
    state.players["p2"].private.promissory_notes.append("blue_sftt")
    promissory_notes.transfer(state, "p1", "p2", "red_sftt")
    promissory_notes.transfer(state, "p2", "p1", "blue_sftt")
    triggers.fire(
        state,
        GameEvent.STATUS_STEP,
        Moment.WHEN,
        ctx={"step": "reveal_public_objective", "number": 2},
    )
    assert state.promissory_tokens == {}
    assert state.players["p2"].victory_points == 0


# --- Ruling fixes (T-0203) ----------------------------------------------------------------------


def test_spy_net_counts_two_copies_of_one_card(pax_registry: StaticDataRegistry) -> None:
    """Two copies in the Yssaril hand are two showable cards, not one (C_notes: Spy Net)."""
    from src.core.game_state import TurnEndWindow

    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "yssaril")
    _hold(state, "spynet")
    state.players["p2"].private.action_cards = ["sabotage", "sabotage"]
    state.turn_end_window = TurnEndWindow(next_player="p1")  # "at the start of your turn"
    assert _playable(state, pax_registry, "spynet")
    _effect("spynet")(state, pax_registry, "p1", {"__owner": "p2", "__note": "spynet"})
    # Two identical cards leave the Yssaril one legal answer, so the show resolves directly.
    pick = next((o for o in state.pending_offers if "take 1" in o.label), None)
    assert pick is not None, [o.label for o in state.pending_offers]
    pick_hook = rules_hooks.hook_by_seq(pick.hook_seq)
    assert pick_hook is not None
    pick_hook.fn(
        state, pick.owner_id or pick.player_id, {**pick.ctx, "params": {"card": "sabotage"}}
    )
    assert state.players["p1"].private.action_cards == ["sabotage"]
    assert state.players["p2"].private.action_cards == []
    assert state.decks.action_card_discard == ["sabotage"]  # the other copy is discarded


def _pop_state(pax_registry: StaticDataRegistry) -> GameState:
    """A space combat p1 (holder) vs p3, the Mentak p2 with one cruiser, at 102."""
    from src.core.unit_catalog import ASYNC_ID_BY_BASE_TYPE, UNIT_CAP_BY_ASYNC_ID

    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "mentak")
    _hold(state, "pop")
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="argent")
    state.seating_order = ["p1", "p2", "p3"]
    state.active_player_id = "p1"
    state.active_combat = ActiveCombat(
        position="102", attacker="p1", defender="p3", kind="space", step=CombatStep.ROLL
    )
    state.systems["101"] = SystemState(position="101", system_id="19")
    state.systems["101"].space_units["p2"] = {"cruiser": 1}
    state.systems["103"] = SystemState(position="103", system_id="19")
    cap = UNIT_CAP_BY_ASYNC_ID[ASYNC_ID_BY_BASE_TYPE["cruiser"]]
    state.systems["103"].space_units["p1"] = {"cruiser": cap}
    assert production.reinforcements_left(state, "p1", "cruiser") == 0
    return state


def test_promise_of_protection_explains_why_it_is_not_playable(
    pax_registry: StaticDataRegistry,
) -> None:
    """Two different refusals: the Mentak has no ship, or the holder cannot place that type."""
    state = _pop_state(pax_registry)
    state.systems["103"].command_tokens = ["p1"]  # the only cruiser source is illegal
    rows = {row["note_id"]: row for row in promissory_play.playability(state, pax_registry, "p1")}
    assert not rows["pop"]["playable"]
    assert "cannot place a cruiser or destroyer" in str(rows["pop"]["reason"])

    state_missing = _pop_state(pax_registry)
    state_missing.systems["101"].space_units.pop("p2", None)
    rows = {
        row["note_id"]: row
        for row in promissory_play.playability(state_missing, pax_registry, "p1")
    }
    assert "no cruiser or destroyer on the board" in str(rows["pop"]["reason"])


def test_promise_of_protection_refuses_an_illegal_board_source(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _pop_state(pax_registry)
    with pytest.raises(ValueError, match="Do not place it"):
        _effect("pop")(
            state,
            pax_registry,
            "p1",
            {
                "ship": "101|space|cruiser",
                "source_cruiser": "999|space",
                "__owner": "p2",
                "__note": "pop",
            },
        )


def test_promise_of_protection_takes_the_ship_from_the_board(
    pax_registry: StaticDataRegistry,
) -> None:
    """An empty cruiser pool: the holder moves one of their own cruisers from the board."""
    from src.core.unit_catalog import ASYNC_ID_BY_BASE_TYPE, UNIT_CAP_BY_ASYNC_ID

    state = _pop_state(pax_registry)
    cap = UNIT_CAP_BY_ASYNC_ID[ASYNC_ID_BY_BASE_TYPE["cruiser"]]
    assert _playable(state, pax_registry, "pop")
    _effect("pop")(
        state,
        pax_registry,
        "p1",
        {
            "ship": "101|space|cruiser",
            "source_cruiser": "103|space",
            "__owner": "p2",
            "__note": "pop",
        },
    )
    assert state.systems["103"].space_units["p1"]["cruiser"] == cap - 1
    assert state.systems["102"].space_units["p1"]["cruiser"] == 1
    assert state.systems["101"].space_units.get("p2", {}) == {}  # the Mentak cruiser is gone
    assert "pop" in state.players["p2"].private.promissory_notes
    note = state.ability_notes[-1]
    assert note["position"] == "103"  # the system the unit left
    assert note["units"] == {"cruiser": 1}
    assert note["lost"] == {"cruiser": 1}


def test_promise_of_protection_can_decline_the_board_swap(
    pax_registry: StaticDataRegistry,
) -> None:
    """R_component_limitations: the board swap is the holder's choice; declining still resolves."""
    from src.core.unit_catalog import ASYNC_ID_BY_BASE_TYPE, UNIT_CAP_BY_ASYNC_ID

    state = _pop_state(pax_registry)
    cap = UNIT_CAP_BY_ASYNC_ID[ASYNC_ID_BY_BASE_TYPE["cruiser"]]
    new_state, _ = promissory_play.play(
        state,
        pax_registry,
        "p1",
        "pop",
        {
            "ship": "101|space|cruiser",
            "source_cruiser": "none",
        },
    )
    assert new_state.systems["101"].space_units.get("p2", {}) == {}  # the Mentak ship is gone
    assert new_state.systems["102"].space_units.get("p1", {}).get("cruiser", 0) == 0
    assert new_state.systems["103"].space_units["p1"]["cruiser"] == cap  # nothing left the board
    assert "pop" in new_state.players["p2"].private.promissory_notes
    note = new_state.ability_notes[-1]
    assert note["position"] == "101"  # the system the removed unit left
    assert note["units"] == {}


def test_promise_of_protection_source_is_scoped_to_the_chosen_type(
    pax_registry: StaticDataRegistry,
) -> None:
    """The board-source field applies only to the ship type whose pool is short."""
    state = _pop_state(pax_registry)
    state.systems["101"].space_units["p2"]["destroyer"] = 1  # the Mentak has both types
    inputs = rules_hooks.inputs_for(KEY.format("pop"))
    assert inputs is not None
    fields = {item["key"]: item for item in inputs(state, pax_registry, "p1")}
    assert "source_cruiser" in fields
    assert "source_destroyer" not in fields  # the destroyer pool is full
    cruiser_values = {
        str(o["value"]) for o in fields["ship"]["options"] if str(o["value"]).endswith("|cruiser")
    }
    assert set(fields["source_cruiser"]["when"]["in"]) == cruiser_values
    destroyer = next(
        str(o["value"]) for o in fields["ship"]["options"] if str(o["value"]).endswith("|destroyer")
    )
    new_state, _ = promissory_play.play(state, pax_registry, "p1", "pop", {"ship": destroyer})
    assert new_state.systems["102"].space_units["p1"]["destroyer"] == 1


def test_gift_highest_turn_is_placed_once(pax_registry: StaticDataRegistry) -> None:
    """After the highest-initiative player's turn: the token goes first, no repeated note."""
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "naalu")
    state.players["p1"].promissory_notes_in_play.append("gift")
    state.players["p1"].strategy_cards = [1]
    state.players["p2"].strategy_cards = [5]
    for _ in range(2):
        triggers.fire(state, GameEvent.TURN, Moment.END, subject="p1", ctx={"player": "p1"})
    assert initiative_zero.holder(state) == "p1"
    notes = [
        entry
        for entry in state.ability_notes
        if "is first in the initiative order" in str(entry.get("detail"))
    ]
    assert len(notes) == 1


def test_gift_moves_the_zero_token_from_the_naalu_holder(
    pax_registry: StaticDataRegistry,
) -> None:
    """The single "0" token moves to the Gift's holder even when the Naalu placed it first."""
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "naalu")
    initiative_zero.place(state, "p2")  # placed with Telepathic this round
    state.players["p2"].private.promissory_notes.append("gift")
    promissory_notes.transfer(state, "p2", "p1", "gift")  # received in the action phase
    assert initiative_zero.holder(state) == "p1"


def test_gift_phase_end_moves_the_telepathic_token(pax_registry: StaticDataRegistry) -> None:
    """At the end of the strategy phase the Gift also takes a token Telepathic placed."""
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "naalu")
    state.phase = Phase.STRATEGY
    state.players["p1"].strategy_cards = [3]
    initiative_zero.place(state, "p2")
    state.players["p2"].private.promissory_notes.append("gift")
    promissory_notes.transfer(state, "p2", "p1", "gift")
    triggers.fire(state, GameEvent.PHASE, Moment.END, ctx={"phase": "strategy"})
    assert initiative_zero.holder(state) == "p1"


@pax_ruling("C_promissory_notes/support-for-the-throne/13")
def test_support_extra_token_counts_every_copy_including_the_same_holders(
    pax_registry: StaticDataRegistry,
) -> None:
    """P18: every Support copy counts, including other copies in the holder's own play area."""
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="arborec")
    state.seating_order = ["p1", "p2", "p3"]
    state.players["p1"].private.promissory_notes.append("red_sftt")
    state.players["p3"].private.promissory_notes.append("green_sftt")
    promissory_notes.transfer(state, "p1", "p2", "red_sftt")
    promissory_notes.transfer(state, "p3", "p2", "green_sftt")
    triggers.fire(
        state,
        GameEvent.STATUS_STEP,
        Moment.WHEN,
        ctx={"step": "reveal_public_objective", "number": 2},
    )
    assert state.promissory_tokens["red_sftt"] == ["p2", "p2"]  # no other copy had a token
    assert state.promissory_tokens["green_sftt"] == ["p2"]  # p2's other copy already has one
    assert state.players["p2"].victory_points == 3


def test_support_extra_token_needs_another_players_token(
    pax_registry: StaticDataRegistry,
) -> None:
    """Another player's token still blocks the extra one (unchanged)."""
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="arborec")
    state.seating_order = ["p1", "p2", "p3"]
    state.players["p1"].private.promissory_notes.append("red_sftt")
    state.players["p3"].private.promissory_notes.append("green_sftt")
    promissory_notes.transfer(state, "p1", "p3", "red_sftt")
    triggers.fire(
        state,
        GameEvent.STATUS_STEP,
        Moment.WHEN,
        ctx={"step": "reveal_public_objective", "number": 2},
    )
    promissory_notes.transfer(state, "p3", "p2", "green_sftt")
    triggers.fire(
        state,
        GameEvent.STATUS_STEP,
        Moment.WHEN,
        ctx={"step": "reveal_public_objective", "number": 3},
    )
    assert state.promissory_tokens["red_sftt"] == ["p3", "p3"]
    assert state.promissory_tokens["green_sftt"] == ["p2"]  # p3 already holds tokens
    assert state.players["p2"].victory_points == 1


def test_trade_convoys_accepts_a_zero_reduction(pax_registry: StaticDataRegistry) -> None:
    """A 0 reduction is legal: no commodities, no PRODUCTION change, the card returns."""
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "hacan")
    _hold(state, "convoys")
    planet = next(p for p in pax_registry.planets.values() if (p.resources or 0) >= 2)
    state.systems["102"].planet_units.setdefault(planet.id, {})["p1"] = {"spacedock": 1}
    state.systems["102"].planet_owners[planet.id] = "p1"
    state.active_system = "102"
    state.tactical_step = TacticalStep.PRODUCTION
    state.active_player_id = "p1"
    state.players["p1"].commodities = 0
    assert _playable(state, pax_registry, "convoys")
    before = production.production_limit(state, None, pax_registry, "p1")
    new_state, _ = promissory_play.play(state, pax_registry, "p1", "convoys", {"reduce": 0})
    assert new_state.players["p1"].commodities == 0
    assert production.production_limit(new_state, None, pax_registry, "p1") == before
    assert active_effects.has_effect(new_state, "p1", "promissory_notes:bsp_convoys:reduce")
    assert "convoys" in new_state.players["p2"].private.promissory_notes


# --- PAX rulings W3-PN-1 (T-0380): promissory-notes ... antivirus ---------------------------------
#
# Every test below body-checks one point of ``docs/rules_pax/C_promissory_notes.md`` in the
# PAX content set (the point text is quoted in the docstring); several clauses of a point get
# a fresh state each so a clause cannot pass on another clause's side effect.


def _antivirus_state(
    step: CombatStep = CombatStep.ROLL, defender: str = "p3", round_number: int = 1
) -> GameState:
    """p1 (red Sol) holds the Nekro p2's Antivirus; p3 (green Arborec) completes the table."""
    state = _state()
    _faction(state, "nekro")
    _hold(state, "antivirus")
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="arborec")
    state.seating_order = ["p1", "p2", "p3"]
    state.active_combat = ActiveCombat(
        position="102",
        attacker="p1",
        defender=defender,
        kind="space",
        step=step,
        round=round_number,
    )
    return state


def _support_state() -> GameState:
    """p1 holds red Support for the Throne and gives it to p2 (the note lands faceup)."""
    state = _state()
    state.players["p1"].private.promissory_notes.append("red_sftt")
    promissory_notes.transfer(state, "p1", "p2", "red_sftt")
    return state


def _support_tokens(state: GameState, number: int = 2) -> None:
    triggers.fire(
        state,
        GameEvent.STATUS_STEP,
        Moment.WHEN,
        ctx={"step": "reveal_public_objective", "number": number},
    )


@pax_ruling("C_promissory_notes/promissory-notes/1")
def test_pax_general_cannot_play_own_colour_or_faction_note(
    pax_registry: StaticDataRegistry,
) -> None:
    """A player cannot play their own colour's or faction's note (both halves)."""
    rules_hooks.bind_registry(pax_registry)
    own_colour = _state()
    own_colour.players["p1"].private.promissory_notes.append("red_cf")
    rows = {
        row["note_id"]: row for row in promissory_play.playability(own_colour, pax_registry, "p1")
    }
    assert not rows["red_cf"]["playable"]
    assert "cannot play your own" in str(rows["red_cf"]["reason"])

    own_faction = _antivirus_state()
    own_faction.players["p1"].faction = "nekro"  # the Antivirus is now p1's own faction note
    rows = {
        row["note_id"]: row for row in promissory_play.playability(own_faction, pax_registry, "p1")
    }
    assert not rows["antivirus"]["playable"]
    assert "cannot play your own" in str(rows["antivirus"]["reason"])
    with pytest.raises(ValueError, match="cannot play your own"):
        promissory_play.play(own_faction, pax_registry, "p1", "antivirus")


@pax_ruling("C_promissory_notes/promissory-notes/2")
def test_pax_general_note_returns_after_resolution_and_can_be_given_again(
    pax_registry: StaticDataRegistry,
) -> None:
    """Returns to its owner after the ability resolves, and may be given again later."""
    rules_hooks.bind_registry(pax_registry)
    state = _antivirus_state()
    new_state, implemented = promissory_play.play(state, pax_registry, "p1", "antivirus")
    assert implemented
    assert active_effects.has_effect(
        new_state, "p3", "promissory_notes:bsp_antivirus:ban"
    )  # the ability resolved before the return: the ban is in place
    assert "antivirus" in new_state.players["p2"].private.promissory_notes
    assert "antivirus" not in new_state.players["p1"].private.promissory_notes
    promissory_notes.transfer(new_state, "p2", "p3", "antivirus")  # the owner gives it again
    assert "antivirus" in new_state.players["p3"].private.promissory_notes
    assert "antivirus" not in new_state.players["p2"].private.promissory_notes


@pax_ruling("C_promissory_notes/promissory-notes/3")
def test_pax_general_unrevealed_note_ignores_the_return_condition(
    pax_registry: StaticDataRegistry,
) -> None:
    """An unrevealed note is not subject to a return condition; it reads only a note in play."""
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.players["p2"].private.promissory_notes.append("red_sftt")  # in hand, never faced up
    state.systems["101"].space_units["p1"] = {"cruiser": 1}  # the owner's units are here
    triggers.fire(
        state,
        GameEvent.SYSTEM_ACTIVATED,
        Moment.AFTER,
        subject="p2",
        ctx={"player": "p2", "position": "101"},
    )
    assert "red_sftt" in state.players["p2"].private.promissory_notes  # still his, untouched
    assert "red_sftt" not in state.players["p1"].private.promissory_notes
    assert state.players["p2"].victory_points == 0


@pax_ruling("C_promissory_notes/promissory-notes/4")
def test_pax_general_one_note_per_transaction_and_play_area_note_cannot_be_traded(
    pax_registry: StaticDataRegistry,
) -> None:
    """One transaction carries at most one note (per side); a play-area note cannot be traded."""
    from src.core.game_state import AgendaPhaseState

    rules_hooks.bind_registry(pax_registry)
    state = _agenda_state(pax_registry, card="minister_antiquities", owners={})
    state.players["p2"].faction = "nekro"
    state.players["p1"].private.promissory_notes = ["blue_cf", "antivirus"]
    revealed = agenda_phase.reveal_agenda(state, pax_registry, "p2")
    # The side carries a single note: the second held note stays behind.
    moved = transaction.resolve_transaction(
        revealed,
        HexGrid(),
        "p2",
        transaction.TransactionSide(promissory_note="blue_cf"),
        transaction.TransactionSide(),
        player_id="p1",
    )
    assert "blue_cf" in moved.players["p2"].private.promissory_notes
    assert "antivirus" in moved.players["p1"].private.promissory_notes
    # The side's note field is a single note id, so a second note cannot ride along.
    assert isinstance(transaction.TransactionSide(promissory_note="blue_cf").promissory_note, str)
    # A note in the play area cannot be traded (it is not in the hand).
    state.players["p1"].promissory_notes_in_play.append("red_sftt")
    with pytest.raises(ValueError, match="play area cannot be traded"):
        transaction.validate_own_side(
            state, "p1", transaction.TransactionSide(promissory_note="red_sftt"), "You"
        )
    assert isinstance(revealed.agenda, AgendaPhaseState)


@pax_ruling("C_promissory_notes/promissory-notes/5")
def test_pax_general_received_during_its_window_may_be_played_at_once(
    pax_registry: StaticDataRegistry,
) -> None:
    """A player who receives a note during its timing window may play it at once."""
    rules_hooks.bind_registry(pax_registry)
    state = _antivirus_state()
    state.players["p1"].private.promissory_notes.remove("antivirus")
    state.players["p2"].private.promissory_notes.append("antivirus")
    promissory_notes.transfer(state, "p2", "p1", "antivirus")  # received mid-combat, in the window
    assert _playable(state, pax_registry, "antivirus")
    new_state, implemented = promissory_play.play(state, pax_registry, "p1", "antivirus")
    assert implemented
    assert active_effects.has_effect(new_state, "p3", "promissory_notes:bsp_antivirus:ban")


@pax_ruling("C_promissory_notes/promissory-notes/6")
def test_pax_general_return_is_not_a_transaction_and_needs_no_neighbours(
    pax_registry: StaticDataRegistry,
) -> None:
    """Returning a note is not a transaction, so the two players need not be neighbours."""
    from src.core import neighbors

    rules_hooks.bind_registry(pax_registry)
    state = _antivirus_state()
    grid = HexGrid()
    assert "p2" not in neighbors.neighbors_of("p1", state, grid)
    assert not transaction.can_transact_with(state, grid, "p1", "p2")
    new_state, _implemented = promissory_play.play(state, pax_registry, "p1", "antivirus")
    assert "antivirus" in new_state.players["p2"].private.promissory_notes


@pax_ruling("C_promissory_notes/promissory-notes/7")
def test_pax_general_elimination_boxes_own_notes_and_returns_the_others(
    pax_registry: StaticDataRegistry,
) -> None:
    """On elimination the player's colour/faction notes go to the box; others' notes return."""
    from src.core import elimination

    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.players["p1"].faction = "nekro"
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="arborec")
    state.seating_order = ["p1", "p2", "p3"]
    state.players["p1"].private.promissory_notes = ["blue_cf"]  # p2's note, held by the eliminated
    state.players["p2"].private.promissory_notes = ["red_cf"]  # p1's colour note
    state.players["p3"].private.promissory_notes = ["antivirus"]  # p1's faction note (Nekro)
    elimination.eliminate(state, pax_registry, "p1")
    assert "blue_cf" in state.players["p2"].private.promissory_notes  # returned to its owner
    assert "red_cf" not in state.players["p2"].private.promissory_notes  # boxed
    assert "antivirus" not in state.players["p3"].private.promissory_notes  # boxed
    held = [
        note
        for player in state.players.values()
        for note in [*player.private.promissory_notes, *player.promissory_notes_in_play]
    ]
    assert "red_cf" not in held and "antivirus" not in held


@pax_ruling("C_promissory_notes/promissory-notes/8")
def test_pax_general_notes_are_optional_unless_they_say_mandatory(
    pax_registry: StaticDataRegistry,
) -> None:
    """Not mandatory unless its text says so; Support and Malevolency are the exceptions."""
    rules_hooks.bind_registry(pax_registry)
    # Optional: Antivirus simply sits in the hand outside its window - nothing forces a play.
    state = _state()
    _faction(state, "nekro")
    state.players["p2"].private.promissory_notes.append("antivirus")
    promissory_notes.transfer(state, "p2", "p1", "antivirus")
    assert "antivirus" in state.players["p1"].private.promissory_notes
    assert "antivirus" not in state.players["p1"].promissory_notes_in_play
    assert not _playable(state, pax_registry, "antivirus")
    assert "antivirus" in state.players["p1"].private.promissory_notes  # still held, unforced
    # Exception 1: Support for the Throne must be faced up the moment it is received.
    supported = _support_state()
    assert "red_sftt" in supported.players["p2"].promissory_notes_in_play
    # Exception 2: Malevolency is mandatory at the end of the status phase (fleet token).
    malevolent = _state()
    _faction(malevolent, "firmament")
    malevolent.players["p2"].private.promissory_notes.append("malevolency")
    promissory_notes.transfer(malevolent, "p2", "p1", "malevolency")
    malevolent.players["p1"].fleet_cc = 2
    malevolent.phase = Phase.STATUS
    triggers.fire(malevolent, GameEvent.PHASE, Moment.END, ctx={"phase": "status"})
    assert malevolent.players["p1"].fleet_cc == 1
    assert "malevolency" in malevolent.players["p1"].private.promissory_notes


@pax_ruling("C_promissory_notes/promissory-notes/9")
def test_pax_general_play_area_note_is_public_hand_note_stays_hidden(
    pax_registry: StaticDataRegistry,
) -> None:
    """A note faceup in a play area is public; a note in a hand stays hidden (count only)."""
    import json

    from src.api.web_data import build_web_data
    from src.core import state_grid

    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="nekro")
    state.seating_order = ["p1", "p2", "p3"]
    state.players["p1"].private.promissory_notes.append("antivirus")  # p3's note, in p1's hand
    state.players["p1"].private.promissory_notes.append("red_sftt")
    promissory_notes.transfer(state, "p1", "p2", "red_sftt")  # p2 holds it faceup in play
    grid = state_grid.grid_from_state(state, pax_registry)
    data = build_web_data(grid, pax_registry, state, game_name="pax", now=1.0)
    rows = {row["discordId"]: row for row in data["playerData"]}
    assert rows["p2"]["promissoryNotesInPlayArea"] == ["red_sftt"]
    assert rows["p1"]["promissoryNotesInPlayArea"] == []
    assert rows["p1"]["pnCount"] == 1  # the hand shows as a count...
    assert "antivirus" not in json.dumps(rows["p1"])  # ...never the hidden note itself


@pax_ruling("C_promissory_notes/promissory-notes/10")
def test_pax_replaced_note_is_served_only_by_its_pax_registration(
    registry: StaticDataRegistry, pax_registry: StaticDataRegistry
) -> None:
    """A replaced PAX note runs only its PAX registration; no official evaluator runs under it."""
    from src.core.hooks import promissory_pax
    from src.core.hooks.factions import nekro

    rules_hooks.bind_registry(pax_registry)
    for note in (
        "antivirus",
        "iff",
        "fires",
        "gift",
        "malevolency",
        "ms",
        "favor",
        "pop",
        "ragh",
        "spynet",
        "ambuscade",
        "<color>_sftt",
        "tekklar",
        "convoys",
        "war_funding",
    ):
        key = KEY.format(note)
        assert variants.pax_component_status(pax_registry, key) == variants.PAX_STATUS_CODED, note
        assert not promissory_play.inert(pax_registry, note), note
        assert not variants.pax_registered(registry, key), note  # official game: nothing PAX
    pax_effect = rules_hooks.effect_for(KEY.format("antivirus"))
    assert pax_effect is not None and pax_effect is not nekro.antivirus
    assert getattr(pax_effect, "__wrapped__", None) is promissory_pax.antivirus or (
        getattr(pax_effect, "__module__", "") == promissory_pax.antivirus.__module__
    )
    rules_hooks.bind_registry(registry)
    official_effect = rules_hooks.effect_for(KEY.format("antivirus"))
    assert official_effect is not None and official_effect is not pax_effect
    rules_hooks.bind_registry(pax_registry)
    # Behavioural divergence: under PAX the Antivirus bans and returns at once (the official
    # card would stay faceup in the play area shielding from Technological Singularity).
    state = _antivirus_state()
    new_state, _implemented = promissory_play.play(state, pax_registry, "p1", "antivirus")
    assert "antivirus" not in new_state.players["p1"].promissory_notes_in_play
    assert "antivirus" in new_state.players["p2"].private.promissory_notes
    assert active_effects.has_effect(new_state, "p3", "promissory_notes:bsp_antivirus:ban")


# --- Political Secret (Absol, played in the vote window) ------------------------------------------


def _ps_at_vote(pax_registry: StaticDataRegistry) -> tuple[GameState, str]:
    """Giver p2 owns one 3-influence planet; p3 has abstained, p1 casts the next vote."""
    giver_planet = _planet_by_influence(pax_registry, 3, set())
    out = _agenda_state(pax_registry, card="minister_antiquities", owners={giver_planet: "p2"})
    out.players["p1"].private.promissory_notes = ["p2_ps"]
    revealed = agenda_phase.reveal_agenda(out, pax_registry, "p2")
    return agenda_phase.abstain(revealed, pax_registry, "p3"), giver_planet


@pax_ruling("C_promissory_notes/political-secret/1")
def test_pax_political_secret_is_played_in_the_vote_window_not_at_the_reveal(
    pax_registry: StaticDataRegistry,
) -> None:
    """Played when the holder casts votes, not when the agenda is revealed."""
    rules_hooks.bind_registry(pax_registry)
    giver_planet = _planet_by_influence(pax_registry, 3, set())
    out = _agenda_state(pax_registry, card="minister_antiquities", owners={giver_planet: "p2"})
    out.players["p1"].private.promissory_notes = ["p2_ps"]
    revealed = agenda_phase.reveal_agenda(out, pax_registry, "p2")
    rows = {
        row["note_id"]: row for row in promissory_play.playability(revealed, pax_registry, "p1")
    }
    assert not rows["p2_ps"]["playable"]  # no vote window for p1 yet (p3 votes first)
    at_vote = agenda_phase.abstain(revealed, pax_registry, "p3")
    rows = {row["note_id"]: row for row in promissory_play.playability(at_vote, pax_registry, "p1")}
    assert rows["p2_ps"]["playable"]  # playable now that p1 is to cast votes


@pax_ruling("C_promissory_notes/political-secret/2")
def test_pax_political_secret_votes_with_the_givers_planets(
    pax_registry: StaticDataRegistry,
) -> None:
    """Exhaust up to 3 of the giver's planets; the influence counts as the holder's votes."""
    rules_hooks.bind_registry(pax_registry)
    state, giver_planet = _ps_at_vote(pax_registry)
    state, _implemented = promissory_play.play(state, pax_registry, "p1", "p2_ps")
    voted = agenda_phase.cast_vote(state, pax_registry, "p1", "p2", [giver_planet])
    assert voted.agenda is not None and voted.agenda.votes["p1"].votes == 3
    assert giver_planet in voted.players["p2"].exhausted_planets  # exhausted as the giver's
    assert giver_planet not in voted.players["p1"].exhausted_planets


@pax_ruling("C_promissory_notes/political-secret/3")
def test_pax_political_secret_holder_chooses_planets_cap_per_giver(
    pax_registry: StaticDataRegistry,
) -> None:
    """The holder chooses the planets; two givers each allow 3 planets in the same vote."""
    from src.core.planet_stats import influence_of

    rules_hooks.bind_registry(pax_registry)
    planets = [
        planet
        for planet in sorted(pax_registry.planets)
        if influence_of(GameState(), pax_registry, planet) > 0
    ][:7]
    out = _agenda_state(pax_registry, card="minister_antiquities", owners={})
    out.systems["101"].planet_owners = {
        **{planet: "p2" for planet in planets[:4]},
        **{planet: "p3" for planet in planets[4:7]},
    }
    out.players["p1"].private.promissory_notes = ["p2_ps", "p3_ps"]
    state = agenda_phase.reveal_agenda(out, pax_registry, "p2")
    state = agenda_phase.abstain(state, pax_registry, "p3")
    state, _ = promissory_play.play(state, pax_registry, "p1", "p2_ps")
    state, _ = promissory_play.play(state, pax_registry, "p1", "p3_ps")
    rows = agenda_phase.voting_planets(state, pax_registry, "p1")
    p2_planets = [row["planet"] for row in rows if row.get("owner") == "p2"]
    p3_planets = [row["planet"] for row in rows if row.get("owner") == "p3"]
    assert len(p2_planets) == 4 and len(p3_planets) == 3
    with pytest.raises(ValueError, match="at most 3"):
        agenda_phase.cast_vote(state, pax_registry, "p1", "p2", p2_planets[:4])
    voted = agenda_phase.cast_vote(
        state, pax_registry, "p1", "p2", [*p2_planets[:3], *p3_planets[:3]]
    )
    assert sorted(voted.players["p2"].exhausted_planets) == sorted(p2_planets[:3])
    assert sorted(voted.players["p3"].exhausted_planets) == sorted(p3_planets)


@pax_ruling("C_promissory_notes/political-secret/4")
def test_pax_political_secret_cap_comes_from_the_card_text(
    pax_registry: StaticDataRegistry,
) -> None:
    """The cap is read from the card text, not hardcoded."""
    import re

    from src.core.components import ComponentCategory

    rules_hooks.bind_registry(pax_registry)
    card = pax_registry.catalog.get(ComponentCategory.PROMISSORY_NOTE, "<color>_ps")
    assert card is not None
    match = re.search(r"up to (\d+)", " ".join(card.texts.values()))
    assert match is not None
    printed = int(match.group(1))
    assert printed == agenda_phase.pax_political_secret_cap(pax_registry)
    assert printed == card_amounts.political_secret_planets(pax_registry, "<color>_ps")


@pax_ruling("C_promissory_notes/political-secret/5")
def test_pax_political_secret_returns_to_the_giver_after_play(
    pax_registry: StaticDataRegistry,
) -> None:
    """The note returns to the giver after the holder plays it."""
    rules_hooks.bind_registry(pax_registry)
    state, _giver_planet = _ps_at_vote(pax_registry)
    state, _implemented = promissory_play.play(state, pax_registry, "p1", "p2_ps")
    assert "p2_ps" in state.players["p2"].private.promissory_notes
    assert "p2_ps" not in state.players["p1"].private.promissory_notes


@pax_ruling("C_promissory_notes/political-secret/6")
def test_pax_political_secret_marker_is_spent_by_vote_or_abstention(
    pax_registry: StaticDataRegistry,
) -> None:
    """The marker is spent by the holder's vote or abstention (both branches)."""
    rules_hooks.bind_registry(pax_registry)
    state, giver_planet = _ps_at_vote(pax_registry)
    state, _ = promissory_play.play(state, pax_registry, "p1", "p2_ps")
    assert agenda_phase.pax_political_secret_givers(state, "p1") == ["p2"]
    voted = agenda_phase.cast_vote(state, pax_registry, "p1", "p2", [giver_planet])
    assert agenda_phase.pax_political_secret_giver(voted, "p1") is None

    fresh, _planet = _ps_at_vote(pax_registry)
    fresh, _ = promissory_play.play(fresh, pax_registry, "p1", "p2_ps")
    abstained = agenda_phase.abstain(fresh, pax_registry, "p1")
    assert agenda_phase.pax_political_secret_giver(abstained, "p1") is None


@pax_ruling("C_promissory_notes/political-secret/7")
def test_pax_political_secret_giver_still_votes_with_the_remaining_planets(
    pax_registry: StaticDataRegistry,
) -> None:
    """The giver casts their own vote with the planets the holder did not exhaust."""
    rules_hooks.bind_registry(pax_registry)
    used: set[str] = set()
    first = _planet_by_influence(pax_registry, 2, used)
    second = _planet_by_influence(pax_registry, 1, used)
    third = _planet_by_influence(pax_registry, 1, used)
    out = _agenda_state(
        pax_registry,
        card="minister_antiquities",
        owners={first: "p2", second: "p2", third: "p3"},
    )
    out.players["p1"].private.promissory_notes = ["p2_ps"]
    state = agenda_phase.reveal_agenda(out, pax_registry, "p2")
    state = agenda_phase.abstain(state, pax_registry, "p3")
    state, _ = promissory_play.play(state, pax_registry, "p1", "p2_ps")
    state = agenda_phase.cast_vote(state, pax_registry, "p1", "p2", [first])
    state = agenda_phase.cast_vote(state, pax_registry, "p2", "p2", [second])
    assert state.agenda is not None
    assert state.agenda.votes["p2"].votes == 1  # the untouched planet still votes for its owner
    assert state.players["p2"].exhausted_planets == [first, second] or set(
        state.players["p2"].exhausted_planets
    ) == {first, second}


# --- Support for the Throne (PAX tokens) ----------------------------------------------------------


@pax_ruling("C_promissory_notes/support-for-the-throne/1")
def test_pax_support_must_be_played_on_receipt_and_cannot_be_traded_on(
    pax_registry: StaticDataRegistry,
) -> None:
    """Must be played on receipt; cannot be kept secret or traded on by the active player."""
    rules_hooks.bind_registry(pax_registry)
    state = _support_state()  # p1 is the active player who gave it during their turn
    assert "red_sftt" in state.players["p2"].promissory_notes_in_play  # faced up at once
    assert "red_sftt" not in state.players["p2"].private.promissory_notes
    with pytest.raises(ValueError, match="play area cannot be traded"):
        transaction.validate_own_side(
            state, "p2", transaction.TransactionSide(promissory_note="red_sftt"), "You"
        )
    with pytest.raises(ValueError, match="does not hold"):
        promissory_notes.transfer(state, "p2", "p1", "red_sftt")


@pax_ruling("C_promissory_notes/support-for-the-throne/2")
def test_pax_support_returns_on_activation_even_for_structures_only(
    pax_registry: StaticDataRegistry,
) -> None:
    """Returns on activation; a system with only the owner's structures still returns it."""
    rules_hooks.bind_registry(pax_registry)
    # Hostile-free activation: a lone owner cruiser in the activated system.
    state = _support_state()
    _support_tokens(state)
    state.systems["101"].space_units["p1"] = {"cruiser": 1}
    triggers.fire(
        state,
        GameEvent.SYSTEM_ACTIVATED,
        Moment.AFTER,
        subject="p2",
        ctx={"player": "p2", "position": "101"},
    )
    assert "red_sftt" in state.players["p1"].private.promissory_notes
    # Structures only: an owner space dock on a planet, no ships at all.
    structures = _support_state()
    _support_tokens(structures)
    structures.systems["101"].planet_units["planetA"] = {"p1": {"spacedock": 1}}
    triggers.fire(
        structures,
        GameEvent.SYSTEM_ACTIVATED,
        Moment.AFTER,
        subject="p2",
        ctx={"player": "p2", "position": "101"},
    )
    assert "red_sftt" in structures.players["p1"].private.promissory_notes


@pax_ruling("C_promissory_notes/support-for-the-throne/3")
def test_pax_support_other_players_control_tokens_do_not_return_it(
    pax_registry: StaticDataRegistry,
) -> None:
    """Activating a system with only another player's control tokens does not return it."""
    rules_hooks.bind_registry(pax_registry)
    state = _support_state()
    _support_tokens(state)
    state.systems["101"].command_tokens = ["p1"]  # owner's token only - tokens are not units
    triggers.fire(
        state,
        GameEvent.SYSTEM_ACTIVATED,
        Moment.AFTER,
        subject="p2",
        ctx={"player": "p2", "position": "101"},
    )
    assert "red_sftt" in state.players["p2"].promissory_notes_in_play
    assert state.promissory_tokens["red_sftt"] == ["p2", "p2"]
    assert state.players["p2"].victory_points == 2


@pax_ruling("C_promissory_notes/support-for-the-throne/4")
def test_pax_support_effect_placed_command_token_does_not_return_it(
    pax_registry: StaticDataRegistry,
) -> None:
    """A command token placed by an effect other than a tactical action does not return it."""
    from src.core import command_tokens

    rules_hooks.bind_registry(pax_registry)
    state = _support_state()
    _support_tokens(state)
    state.systems["101"].space_units["p1"] = {"cruiser": 1}
    command_tokens.place_token(state, state.systems["101"], "p2")  # effect placement, no activation
    assert state.systems["101"].command_tokens == ["p2"]
    assert "red_sftt" in state.players["p2"].promissory_notes_in_play
    assert state.promissory_tokens["red_sftt"] == ["p2", "p2"]


@pax_ruling("C_promissory_notes/support-for-the-throne/5")
def test_pax_support_giver_may_activate_the_holders_systems_without_penalty(
    pax_registry: StaticDataRegistry,
) -> None:
    """A player who gave it away may activate systems containing the holder's units freely."""
    rules_hooks.bind_registry(pax_registry)
    state = _support_state()
    _support_tokens(state)
    state.systems["101"].space_units["p2"] = {"cruiser": 1}
    triggers.fire(
        state,
        GameEvent.SYSTEM_ACTIVATED,
        Moment.AFTER,
        subject="p1",
        ctx={"player": "p1", "position": "101"},
    )
    assert state.players["p1"].victory_points == 0
    assert "red_sftt" in state.players["p2"].promissory_notes_in_play
    assert state.promissory_tokens["red_sftt"] == ["p2", "p2"]
    assert state.players["p2"].victory_points == 2


@pax_ruling("C_promissory_notes/support-for-the-throne/6")
def test_pax_support_may_be_given_even_when_it_gives_the_recipient_the_win(
    pax_registry: StaticDataRegistry,
) -> None:
    """A player may give it away even when that gives the other player the needed victory point."""
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.players["p1"].private.promissory_notes.append("red_sftt")
    state.players["p2"].victory_points = state.vps_to_win - 1  # one token short of winning
    promissory_notes.transfer(state, "p1", "p2", "red_sftt")  # must not be refused
    _support_tokens(state)
    assert state.players["p2"].victory_points >= state.vps_to_win


@pax_ruling("C_promissory_notes/support-for-the-throne/7")
def test_pax_support_received_by_non_owner_goes_to_play_area_without_vp(
    pax_registry: StaticDataRegistry,
) -> None:
    """Received by a non-owner, it goes to the play area with no victory point."""
    rules_hooks.bind_registry(pax_registry)
    state = _support_state()
    assert "red_sftt" in state.players["p2"].promissory_notes_in_play
    assert state.players["p2"].victory_points == 0


@pax_ruling("C_promissory_notes/support-for-the-throne/8")
def test_pax_support_tokens_after_score_step_and_the_second_token_rule(
    pax_registry: StaticDataRegistry,
) -> None:
    """After Score Objectives: token if none, second only if no other player has one, 1 VP each."""
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="arborec")
    state.seating_order = ["p1", "p2", "p3"]
    state.players["p1"].private.promissory_notes.append("red_sftt")
    promissory_notes.transfer(state, "p1", "p3", "red_sftt")
    _support_tokens(state, 2)
    assert state.promissory_tokens["red_sftt"] == ["p3", "p3"]  # first + second (nobody else)
    assert state.players["p3"].victory_points == 2
    _support_tokens(state, 3)  # already tokened: nothing more is placed
    assert state.promissory_tokens["red_sftt"] == ["p3", "p3"]
    assert state.players["p3"].victory_points == 2
    state.players["p3"].private.promissory_notes.append("green_sftt")
    promissory_notes.transfer(state, "p3", "p2", "green_sftt")
    _support_tokens(state, 4)
    assert state.promissory_tokens["green_sftt"] == ["p2"]  # p3's tokens block the second
    assert state.players["p2"].victory_points == 1


@pax_ruling("C_promissory_notes/support-for-the-throne/9")
def test_pax_support_activation_loses_the_tokens_and_returns_the_card(
    pax_registry: StaticDataRegistry,
) -> None:
    """Activating a system with the owner's units discards the tokens and returns the card."""
    rules_hooks.bind_registry(pax_registry)
    state = _support_state()
    _support_tokens(state)
    assert state.players["p2"].victory_points == 2
    state.systems["101"].space_units["p1"] = {"cruiser": 1}
    triggers.fire(
        state,
        GameEvent.SYSTEM_ACTIVATED,
        Moment.AFTER,
        subject="p2",
        ctx={"player": "p2", "position": "101"},
    )
    assert state.promissory_tokens == {}
    assert state.players["p2"].victory_points == 0
    assert "red_sftt" in state.players["p1"].private.promissory_notes
    assert "red_sftt" not in state.players["p2"].promissory_notes_in_play
    note = state.ability_notes[-1]
    assert "discarded 2 control token(s)" in str(note.get("detail"))


@pax_ruling("C_promissory_notes/support-for-the-throne/9")
def test_pax_support_elimination_loses_the_tokens_and_returns_the_card(
    pax_registry: StaticDataRegistry,
) -> None:
    """The owner eliminated: the tokens are discarded with their VP and the card leaves."""
    from src.core import elimination

    rules_hooks.bind_registry(pax_registry)
    state = _support_state()
    _support_tokens(state)
    assert state.players["p2"].victory_points == 2
    elimination.eliminate(state, pax_registry, "p1")
    assert state.promissory_tokens == {}
    assert state.players["p2"].victory_points == 0
    assert "red_sftt" not in state.players["p2"].promissory_notes_in_play
    note = state.ability_notes[-1]
    assert "discarded 2 control token(s)" in str(note.get("detail"))


@pax_ruling("C_promissory_notes/support-for-the-throne/15")
def test_pax_support_placed_faceup_only_when_received_from_its_owner(
    pax_registry: StaticDataRegistry,
) -> None:
    """P18 text: the note is placed faceup only when received from the [color] player."""
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="arborec")
    state.seating_order = ["p1", "p2", "p3"]
    # p1 (red) gives red_sftt to p2: from its owner -> faceup in p2's play area.
    state.players["p1"].private.promissory_notes.append("red_sftt")
    promissory_notes.transfer(state, "p1", "p2", "red_sftt")
    assert "red_sftt" in state.players["p2"].promissory_notes_in_play
    # A non-owner holding the note in hand gives it to a third player: it stays in hand.
    state.players["p2"].promissory_notes_in_play.remove("red_sftt")
    state.players["p2"].private.promissory_notes.append("red_sftt")
    promissory_notes.transfer(state, "p2", "p3", "red_sftt")
    assert "red_sftt" in state.players["p3"].private.promissory_notes
    assert "red_sftt" not in state.players["p3"].promissory_notes_in_play


@pax_ruling("C_promissory_notes/support-for-the-throne/10")
def test_pax_support_mutual_exchange_gives_no_tokens(
    pax_registry: StaticDataRegistry,
) -> None:
    """A mutual exchange gives no tokens: each holder's own note sits in the other's play area."""
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.players["p1"].private.promissory_notes.append("red_sftt")
    state.players["p2"].private.promissory_notes.append("blue_sftt")
    promissory_notes.transfer(state, "p1", "p2", "red_sftt")
    promissory_notes.transfer(state, "p2", "p1", "blue_sftt")
    _support_tokens(state)
    assert state.promissory_tokens == {}
    assert state.players["p1"].victory_points == 0
    assert state.players["p2"].victory_points == 0


@pax_ruling("C_promissory_notes/support-for-the-throne/11")
def test_pax_support_agenda_vp_loss_never_touches_the_tokens(
    pax_registry: StaticDataRegistry,
) -> None:
    """An Absol-agenda VP loss leaves the tokens; a later return still costs VP equal to them."""
    from src.core import objectives

    rules_hooks.bind_registry(pax_registry)
    state = _support_state()
    _support_tokens(state)
    objectives.award_points(state, "p2", -1, source=objectives.SOURCE_SFTT)  # an external VP loss
    assert state.promissory_tokens["red_sftt"] == ["p2", "p2"]  # tokens untouched
    assert state.players["p2"].victory_points == 1
    state.systems["101"].space_units["p1"] = {"cruiser": 1}
    triggers.fire(
        state,
        GameEvent.SYSTEM_ACTIVATED,
        Moment.AFTER,
        subject="p2",
        ctx={"player": "p2", "position": "101"},
    )
    assert state.promissory_tokens == {}
    assert state.players["p2"].victory_points == -1  # still charged for both tokens (2 - 1 - 2)
    assert "red_sftt" in state.players["p1"].private.promissory_notes


@pax_ruling("C_promissory_notes/support-for-the-throne/12")
def test_pax_support_status_tokens_resolve_in_initiative_order(
    pax_registry: StaticDataRegistry,
) -> None:
    """Several placements in one status phase resolve in initiative order, reading the board."""
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="arborec")
    state.seating_order = ["p1", "p2", "p3"]
    state.phase = Phase.STATUS
    state.players["p3"].strategy_cards = [1]  # highest initiative resolves first
    state.players["p2"].strategy_cards = [8]
    state.players["p1"].private.promissory_notes.append("red_sftt")
    promissory_notes.transfer(state, "p1", "p3", "red_sftt")
    state.players["p3"].private.promissory_notes.append("green_sftt")
    promissory_notes.transfer(state, "p3", "p2", "green_sftt")
    _support_tokens(state)  # one status step for both holders
    assert state.promissory_tokens["red_sftt"] == ["p3", "p3"]  # first: the second token too
    assert state.promissory_tokens["green_sftt"] == ["p2"]  # second: p3's tokens already stand
    assert state.players["p3"].victory_points == 2
    assert state.players["p2"].victory_points == 1


# --- Alliance (official note, unchanged in PAX) ---------------------------------------------------


@pax_ruling("C_promissory_notes/alliance/1")
def test_pax_alliance_official_rulings_apply_unchanged(
    pax_registry: StaticDataRegistry, registry: StaticDataRegistry
) -> None:
    """All official Alliance rulings apply: faced up on receipt, the unlocked commander only,
    the PAX commander text in a PAX game, and return on activating the owner's units."""
    from src.core.hooks import promissory_generic

    rules_hooks.bind_registry(pax_registry)
    state = GameState(
        seating_order=["p1", "p2"],
        players={
            "p1": PlayerState(player_id="p1", color="red", faction="letnev"),
            "p2": PlayerState(player_id="p2", color="blue", faction="hacan"),
        },
        systems={
            "101": SystemState(position="101", system_id="19"),
            "102": SystemState(position="102", system_id="20"),
        },
    )
    assert "promissory_notes:<color>_an" not in pax_registry.variant_replaced  # official template
    state.players["p1"].private.promissory_notes.append("red_an")
    promissory_notes.transfer(state, "p1", "p2", "red_an")
    assert "red_an" in state.players["p2"].promissory_notes_in_play  # placed on receipt
    assert promissory_generic.alliance_commanders(state, "p2") == []  # locked: nothing granted
    state.players["p1"].leader_states = {"letnevcommander": "unlocked"}
    assert promissory_generic.alliance_commanders(state, "p2") == ["letnevcommander"]
    assert pax_registry.leaders["letnevcommander"].ability_text != (
        registry.leaders["letnevcommander"].ability_text
    )  # the granted commander is the PAX one
    triggers.fire(
        state,
        GameEvent.SYSTEM_ACTIVATED,
        Moment.AFTER,
        subject="p2",
        ctx={"player": "p2", "position": "102"},
    )
    assert "red_an" in state.players["p2"].promissory_notes_in_play  # no owner units: stays
    state.systems["101"].planet_units["primor"] = {"p1": {"pds": 1}}  # owner structure only
    triggers.fire(
        state,
        GameEvent.SYSTEM_ACTIVATED,
        Moment.AFTER,
        subject="p2",
        ctx={"player": "p2", "position": "101"},
    )
    assert "red_an" in state.players["p1"].private.promissory_notes  # returned to the owner


# --- Antivirus (PAX Nekro note) -------------------------------------------------------------------


@pax_ruling("C_promissory_notes/antivirus/1")
def test_pax_antivirus_only_at_the_start_of_a_combat_the_holder_fights(
    pax_registry: StaticDataRegistry,
) -> None:
    """Only at the start of a combat the holder is in; the Nekro owner need not be in it."""
    rules_hooks.bind_registry(pax_registry)
    at_start = _antivirus_state()  # p1 vs p3; the Nekro p2 is not in this combat
    assert _playable(at_start, pax_registry, "antivirus")
    late = _antivirus_state(step=CombatStep.ASSIGN)
    assert not _playable(late, pax_registry, "antivirus")  # the start-of-round window has closed
    spectator = _antivirus_state(defender="p3")
    spectator.active_combat = ActiveCombat(
        position="102", attacker="p2", defender="p3", kind="space", step=CombatStep.ROLL
    )
    rows = {
        row["note_id"]: row for row in promissory_play.playability(spectator, pax_registry, "p1")
    }
    assert not rows["antivirus"]["playable"]  # the holder is not in this combat
    defending = _antivirus_state(defender="p1")
    defending.active_combat = ActiveCombat(
        position="102", attacker="p3", defender="p1", kind="space", step=CombatStep.ROLL
    )
    assert _playable(defending, pax_registry, "antivirus")  # the defender may play it too


@pax_ruling("C_promissory_notes/antivirus/2")
def test_pax_antivirus_has_no_effect_while_in_a_hand(pax_registry: StaticDataRegistry) -> None:
    """It has no effect while it is in a hand."""
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    _faction(state, "nekro")
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="arborec")
    state.seating_order = ["p1", "p2", "p3"]
    _hold(state, "antivirus")  # held, never played
    assert not active_effects.has_effect(state, "p3", "promissory_notes:bsp_antivirus:ban")
    assert action_cards.forbidden_reason(state, "p3") is None
    assert action_cards.forbidden_reason(state, "p1") is None


@pax_ruling("C_promissory_notes/antivirus/3")
def test_pax_antivirus_combat_against_the_nekro_is_not_a_legal_window(
    pax_registry: StaticDataRegistry,
) -> None:
    """A combat against the Nekro player is not legal: the card reads 'other than the Nekro'."""
    rules_hooks.bind_registry(pax_registry)
    state = _antivirus_state(defender="p2")  # p1 (holder) vs p2 (the Nekro owner)
    rows = {row["note_id"]: row for row in promissory_play.playability(state, pax_registry, "p1")}
    assert not rows["antivirus"]["playable"]
    assert "other than the Nekro" in str(rows["antivirus"]["reason"])
    with pytest.raises(ValueError, match="other than the Nekro"):
        promissory_play.play(state, pax_registry, "p1", "antivirus")


@pax_ruling("C_promissory_notes/antivirus/4")
def test_pax_antivirus_ban_lasts_one_round_and_covers_only_the_opponent(
    pax_registry: StaticDataRegistry,
) -> None:
    """The ban lasts one combat round and covers only the opponent's action cards."""
    rules_hooks.bind_registry(pax_registry)
    state = _antivirus_state()
    new_state, _implemented = promissory_play.play(state, pax_registry, "p1", "antivirus")
    assert action_cards.forbidden_reason(new_state, "p3") is not None  # the opponent is banned
    assert action_cards.forbidden_reason(new_state, "p1") is None  # the holder's cards are fine
    active_effects.expire(new_state, Duration.COMBAT_ROUND)  # one combat round ends
    assert action_cards.forbidden_reason(new_state, "p3") is None


@pax_ruling("C_promissory_notes/antivirus/5")
def test_pax_antivirus_returns_right_after_the_ban_is_placed(
    pax_registry: StaticDataRegistry,
) -> None:
    """The card returns right after the ban is placed, not when a system is activated."""
    rules_hooks.bind_registry(pax_registry)
    state = _antivirus_state()
    new_state, _implemented = promissory_play.play(state, pax_registry, "p1", "antivirus")
    assert active_effects.has_effect(new_state, "p3", "promissory_notes:bsp_antivirus:ban")
    assert new_state.players["p2"].private.promissory_notes.count("antivirus") == 1
    assert "antivirus" not in new_state.players["p1"].promissory_notes_in_play
    new_state.systems["101"].space_units["p2"] = {"cruiser": 1}
    triggers.fire(
        new_state,
        GameEvent.SYSTEM_ACTIVATED,
        Moment.AFTER,
        subject="p1",
        ctx={"player": "p1", "position": "101"},
    )
    assert (
        new_state.players["p2"].private.promissory_notes.count("antivirus") == 1
    )  # no second return


@pax_ruling("C_promissory_notes/antivirus/6")
def test_pax_antivirus_ban_does_not_touch_the_nekros_faction_abilities(
    pax_registry: StaticDataRegistry,
) -> None:
    """The ban forbids action cards only; Nekro abilities (Galactic Threat) still fire."""
    rules_hooks.bind_registry(pax_registry)
    giver_planet = _planet_by_influence(pax_registry, 3, set())
    out = _agenda_state(pax_registry, card="minister_antiquities", owners={giver_planet: "p2"})
    out.players["p2"].faction = "nekro"
    state = agenda_phase.reveal_agenda(out, pax_registry, "p2")
    state.pending_offers = []
    active_effects.add_effect(
        state,
        "promissory_notes:bsp_antivirus:ban",
        Duration.COMBAT_ROUND,
        owner="p2",
        data={"by": "p1"},
    )
    assert action_cards.forbidden_reason(state, "p2") is not None  # the ban itself works...
    assert rules_hooks.permits(rules_hooks.POINT_AGENDA_CANNOT_VOTE, state, "p2")  # Galactic Threat
    assert state.agenda is not None
    triggers.fire(
        state,
        GameEvent.AGENDA_REVEALED,
        Moment.AFTER,
        subject="p2",
        ctx={"player": "p2", "params": {"outcome": state.agenda.outcomes[0]}},
    )
    galactic = [
        offer
        for offer in state.pending_offers
        if offer.player_id == "p2" and offer.label.startswith("Galactic Threat")
    ]
    assert galactic  # ...but the Nekro faction ability is offered as usual
