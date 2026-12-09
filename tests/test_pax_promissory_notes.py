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
    initiative_zero,
    production,
    promissory_notes,
    promissory_play,
    rules_hooks,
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
    combat = ActiveCombat(
        position="102", attacker="p1", defender="p2", kind=kind, step=step
    )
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
        "antivirus", "iff", "fires", "gift", "malevolency", "ms", "favor", "pop", "ragh",
        "spynet", "ambuscade", "<color>_sftt", "tekklar", "convoys", "war_funding",
    ):
        assert variants.pax_component_status(
            pax_registry, KEY.format(note)
        ) == variants.PAX_STATUS_CODED, note


def test_official_game_has_no_pax_registration(registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(registry)
    for note in (
        "antivirus", "iff", "fires", "gift", "malevolency", "ms", "favor", "pop", "ragh",
        "spynet", "ambuscade", "<color>_sftt", "tekklar", "convoys", "war_funding",
    ):
        assert not variants.pax_registered(registry, KEY.format(note)), note


# --- Per-note kit cases -------------------------------------------------------------------------


def _run(note_id: str, setup: Callable[[GameState, StaticDataRegistry], None],
         params: Callable[[PaxGame], Mapping[str, Any]] | Mapping[str, Any] | None = None,
         outcome: Callable[[PaxRun], object] | None = None,
         label: str = "tactical:activate:102", same_in_both: bool = False) -> Any:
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
            component_key=KEY.format(note_id), setup=setup, act=act,
            expect_official=lambda run: None, expect_pax=lambda run: None,
            label=label, outcome=outcome or (lambda run: run.after.players["p1"].victory_points),
            mechanisms=("playability", "bot-legal-moves"), same_in_both=same_in_both,
        ),
        official=_official(), pax=_pax(),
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
            effect.key for effect in run.after.active_effects
            if effect.key.endswith("antivirus:ban")
        ]

    _run("antivirus", setup, lambda game: {"__owner": "p2", "__note": "antivirus"},
         outcome=outcome)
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
        "malevolency", setup,
        {"__owner": "p2", "__note": "malevolency", "player": "p2",
         "planets": ["alioprima"], "trade_goods": 0},
        outcome=outcome, same_in_both=True,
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
        "pop", setup,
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
            state, GameEvent.PLANET_CONTROL_GAINED, Moment.AFTER, subject="p1",
            ctx={"player": "p1", "planet": "planetA", "position": "102", "previous": "p2"},
        )

    def outcome(run: PaxRun) -> object:
        return (
            run.after.systems["102"].planet_units.get("planetA", {}).get("p1", {}).get(
                "spacedock", 0
            ),
            run.after.systems["101"].planet_units.get("planetB", {}).get("p1", {}).get(
                "spacedock", 0
            ),
        )

    _run(
        "ragh", setup,
        lambda game: {
            "dock": "planetB", "__owner": "p2", "__note": "ragh",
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
        return [
            effect.key for effect in run.after.active_effects if "spynet" in effect.key
        ]

    _run("spynet", setup, lambda game: {"__owner": "p2", "__note": "spynet"},
         outcome=outcome)


def test_ambuscade(pax_registry: StaticDataRegistry) -> None:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _faction(state, "argent")
        _hold(state, "ambuscade")

    def outcome(run: PaxRun) -> object:
        return [effect.key for effect in run.after.active_effects if "ambuscade" in effect.key]

    _run("ambuscade", setup, lambda game: {"__owner": "p2", "__note": "ambuscade"},
         outcome=outcome, same_in_both=True)


def test_tekklar(pax_registry: StaticDataRegistry) -> None:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _faction(state, "sardakk")
        _hold(state, "tekklar")
        _combat(state, kind="ground")

    def outcome(run: PaxRun) -> object:
        return len([e for e in run.after.active_effects if "tekklar:bonus" in e.key])

    _run("tekklar", setup, lambda game: {"__owner": "p2", "__note": "tekklar"},
         outcome=outcome)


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

    _run("convoys", setup, {"reduce": 2, "__owner": "p2", "__note": "convoys"},
         outcome=outcome)


def test_war_funding(pax_registry: StaticDataRegistry) -> None:
    def setup(state: GameState, _registry: StaticDataRegistry) -> None:
        _faction(state, "letnev")
        _hold(state, "war_funding")
        _combat(state, step=CombatStep.ASSIGN)

    def outcome(run: PaxRun) -> object:
        return [
            effect.key for effect in run.after.active_effects
            if "war_funding" in effect.key or "WAR_FUNDING" in effect.key
        ]

    _run("war_funding", setup, lambda game: {"__owner": "p2", "__note": "war_funding"},
         outcome=outcome, same_in_both=True)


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
        state, show.owner_id or show.player_id,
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
        state, "promissory_notes:bsp_favor:prediction", Duration.AGENDA, owner="p1",
        data={"outcome": "for"},
    )
    triggers.fire(
        state, GameEvent.AGENDA_OUTCOME_RESOLVED, Moment.DURING,
        ctx={"agenda": "x", "outcome": "for", "kind": "for_against"},
    )
    offer = next((o for o in state.pending_offers if "Political Favor" in o.label), None)
    assert offer is not None, [o.label for o in state.pending_offers]
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None
    hook.fn(
        state, offer.owner_id or offer.player_id,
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
    assert active_effects.has_effect(
        new_state, "p3", "promissory_notes:bsp_antivirus:ban"
    )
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
    new_state, _ = promissory_play.play(
        state, pax_registry, "p1", "convoys", {"reduce": 2}
    )
    reduced = before - 2
    assert production.production_limit(new_state, None, pax_registry, "p1") == reduced
    assert new_state.players["p1"].commodities == 2
    assert "convoys" in new_state.players["p2"].private.promissory_notes
    # A split order in the SAME production step: the capacity stays consumed, not refunded.
    for _ in range(2):
        new_state = production.produce(
            new_state, HexGrid(), pax_registry, "p1",
            [production.ProductionOrder("infantry", 1, planet.id)],
        )
        assert production.production_limit(
            new_state, None, pax_registry, "p1"
        ) == reduced
        assert active_effects.has_effect(
            new_state, "p1", "promissory_notes:bsp_convoys:reduce"
        )
    # The action ends: the reduction must not reach a later production.
    active_effects.expire(new_state, Duration.TACTICAL_ACTION)
    assert not active_effects.has_effect(
        new_state, "p1", "promissory_notes:bsp_convoys:reduce"
    )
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
    new_state, _ = promissory_play.play(
        state, pax_registry, "p1", "convoys", {"reduce": 1}
    )
    assert active_effects.has_effect(
        new_state, "p1", "promissory_notes:bsp_convoys:reduce"
    )
    finished = production.skip_grant(new_state)
    assert not active_effects.has_effect(
        finished, "p1", "promissory_notes:bsp_convoys:reduce"
    )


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
    new_state, _ = promissory_play.play(
        state, pax_registry, "p1", "convoys", {"reduce": 2}
    )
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
    assert rules_hooks.modify(
        rules_hooks.POINT_COMBAT_ROLL_MODIFIER, new_state, "p1", 0, {"kind": "ground"}
    ) == expected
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
    state.invasion = InvasionState(
        position="102", attacker="p1", phase=InvasionPhase.BOMBARDMENT
    )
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
    assert [item["key"] for item in official_inputs(state, registry, "p1")] == [
        "opponent", "dice"
    ]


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
        rules_hooks.POINT_TECHNOLOGY_FREE_IGNORES, state, "p1", 0,
        {"technology": "pws2", "unit_upgrade": "true"},
    )
    assert ignores == sum(missing.values())
    triggers.fire(
        state, GameEvent.TECHNOLOGY_RESEARCH, Moment.AFTER, subject="p1",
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


def test_support_for_the_throne_tokens_and_loss(pax_registry: StaticDataRegistry) -> None:
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.players["p1"].private.promissory_notes.append("red_sftt")
    promissory_notes.transfer(state, "p1", "p2", "red_sftt")
    assert state.players["p2"].victory_points == 0  # no VP on receipt (D1)
    triggers.fire(
        state, GameEvent.STATUS_STEP, Moment.WHEN,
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
        state, GameEvent.SYSTEM_ACTIVATED, Moment.AFTER, subject="p2",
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
        state, GameEvent.STATUS_STEP, Moment.WHEN,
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
        state, GameEvent.STATUS_STEP, Moment.WHEN,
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
        state, GameEvent.STATUS_STEP, Moment.WHEN,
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
    rows = {row["note_id"]: row for row in promissory_play.playability(
        state, pax_registry, "p1"
    )}
    assert not rows["pop"]["playable"]
    assert "cannot place a cruiser or destroyer" in str(rows["pop"]["reason"])

    state_missing = _pop_state(pax_registry)
    state_missing.systems["101"].space_units.pop("p2", None)
    rows = {row["note_id"]: row for row in promissory_play.playability(
        state_missing, pax_registry, "p1"
    )}
    assert "no cruiser or destroyer on the board" in str(rows["pop"]["reason"])


def test_promise_of_protection_refuses_an_illegal_board_source(
    pax_registry: StaticDataRegistry,
) -> None:
    state = _pop_state(pax_registry)
    with pytest.raises(ValueError, match="Do not place it"):
        _effect("pop")(state, pax_registry, "p1", {
            "ship": "101|space|cruiser", "source_cruiser": "999|space",
            "__owner": "p2", "__note": "pop",
        })


def test_promise_of_protection_takes_the_ship_from_the_board(
    pax_registry: StaticDataRegistry,
) -> None:
    """An empty cruiser pool: the holder moves one of their own cruisers from the board."""
    from src.core.unit_catalog import ASYNC_ID_BY_BASE_TYPE, UNIT_CAP_BY_ASYNC_ID

    state = _pop_state(pax_registry)
    cap = UNIT_CAP_BY_ASYNC_ID[ASYNC_ID_BY_BASE_TYPE["cruiser"]]
    assert _playable(state, pax_registry, "pop")
    _effect("pop")(state, pax_registry, "p1", {
        "ship": "101|space|cruiser", "source_cruiser": "103|space",
        "__owner": "p2", "__note": "pop",
    })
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
    new_state, _ = promissory_play.play(state, pax_registry, "p1", "pop", {
        "ship": "101|space|cruiser", "source_cruiser": "none",
    })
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
        str(o["value"]) for o in fields["ship"]["options"]
        if str(o["value"]).endswith("|cruiser")
    }
    assert set(fields["source_cruiser"]["when"]["in"]) == cruiser_values
    destroyer = next(
        str(o["value"]) for o in fields["ship"]["options"]
        if str(o["value"]).endswith("|destroyer")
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
        entry for entry in state.ability_notes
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


def test_support_extra_token_ignores_the_same_holders_other_copy(
    pax_registry: StaticDataRegistry,
) -> None:
    """The extra token asks for another PLAYER's token: two copies held by one player both get 2."""
    rules_hooks.bind_registry(pax_registry)
    state = _state()
    state.players["p3"] = PlayerState(player_id="p3", color="green", faction="arborec")
    state.seating_order = ["p1", "p2", "p3"]
    state.players["p1"].private.promissory_notes.append("red_sftt")
    state.players["p3"].private.promissory_notes.append("green_sftt")
    promissory_notes.transfer(state, "p1", "p2", "red_sftt")
    promissory_notes.transfer(state, "p3", "p2", "green_sftt")
    triggers.fire(
        state, GameEvent.STATUS_STEP, Moment.WHEN,
        ctx={"step": "reveal_public_objective", "number": 2},
    )
    assert state.promissory_tokens["red_sftt"] == ["p2", "p2"]
    assert state.promissory_tokens["green_sftt"] == ["p2", "p2"]
    assert state.players["p2"].victory_points == 4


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
        state, GameEvent.STATUS_STEP, Moment.WHEN,
        ctx={"step": "reveal_public_objective", "number": 2},
    )
    promissory_notes.transfer(state, "p3", "p2", "green_sftt")
    triggers.fire(
        state, GameEvent.STATUS_STEP, Moment.WHEN,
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


