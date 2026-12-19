"""Testy szkieletu wieloetapowego primary + kosztu secondary (E8-T5, RULES.md 30.5/30.6)."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from src.api.app import create_app
from src.core import (
    rules_hooks,
    save_migrations,
    strategic_action,
    technology,
    timing,
    triggers,
    turn_flow,
    variants,
)
from src.core.event_store import EventStore
from src.core.game_state import GameState, Phase, PlayerState, SystemState, WindowType
from src.core.registry import StaticDataRegistry
from src.core.state_grid import grid_from_state


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _state() -> GameState:
    """Trzech graczy; p1 aktywny z kartą Trade (5), p2/p3 mają commodity_value 3 i 2."""
    return GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3"],
        players={
            "p1": PlayerState(
                player_id="p1", color="red", strategy_cards=[5], commodity_value=4
            ),
            "p2": PlayerState(player_id="p2", color="green", commodity_value=3),
            "p3": PlayerState(player_id="p3", color="blue", commodity_value=2),
        },
    )


def test_trade_initiative_matches_registry(registry: StaticDataRegistry) -> None:
    cards = {c.name: c.initiative for c in registry.strategy_card_set()}
    assert cards["Trade"] == strategic_action._TRADE_INITIATIVE


def test_trade_play_waits_for_choice(registry: StaticDataRegistry) -> None:
    new = strategic_action.play_strategy_card(_state(), registry, "p1", 5)
    assert new.pending_strategy is not None
    assert new.pending_strategy.step == "choose_free_players"
    assert new.pending_window is None  # secondary dopiero po primary
    # Trade: +3 TG i uzupełnienie od razu (przed wyborem graczy z darmowym secondary).
    assert new.players["p1"].trade_goods == 3


def test_end_turn_blocked_while_primary_pending(registry: StaticDataRegistry) -> None:
    new = strategic_action.play_strategy_card(_state(), registry, "p1", 5)
    with pytest.raises(ValueError, match="primary ability"):
        turn_flow.end_turn(new, "p1")


def test_primary_step_only_by_owner(registry: StaticDataRegistry) -> None:
    new = strategic_action.play_strategy_card(_state(), registry, "p1", 5)
    with pytest.raises(ValueError, match="Only p1"):
        strategic_action.submit_primary_step(new, registry, "p2", {"players": []})


@pytest.mark.parametrize(
    "payload",
    [{"players": ["p1"]}, {"players": ["zz"]}, {"players": ["p2", "p2"]}, {"players": "p2"}],
)
def test_primary_step_rejects_bad_payload(
    registry: StaticDataRegistry, payload: dict[str, object]
) -> None:
    new = strategic_action.play_strategy_card(_state(), registry, "p1", 5)
    with pytest.raises(ValueError):
        strategic_action.submit_primary_step(new, registry, "p1", payload)
    assert new.pending_strategy is not None  # stan nietknięty


def test_trade_primary_applies_and_opens_window(registry: StaticDataRegistry) -> None:
    state = strategic_action.play_strategy_card(_state(), registry, "p1", 5)
    state = strategic_action.submit_primary_step(state, registry, "p1", {"players": ["p3"]})
    assert state.pending_strategy is None
    assert state.players["p1"].trade_goods == 3
    assert state.players["p1"].commodities == 4
    window = state.pending_window
    assert window is not None and window.window_type is WindowType.STRATEGY_SECONDARY
    assert window.queue == ["p2", "p3"]
    assert window.context == {"initiative": 5, "free": "p3", "cost": 1}


def _after_primary(registry: StaticDataRegistry, free: list[str]) -> GameState:
    state = strategic_action.play_strategy_card(_state(), registry, "p1", 5)
    return strategic_action.submit_primary_step(state, registry, "p1", {"players": free})


def test_follow_costs_strategy_token_and_replenishes(registry: StaticDataRegistry) -> None:
    state = _after_primary(registry, [])
    before = state.players["p2"]
    pool, reinf = before.strategic_cc, before.cc_reinf
    state = strategic_action.resolve_secondary(state, registry, "p2", execute=True)
    assert state.players["p2"].commodities == 3
    assert state.players["p2"].strategic_cc == pool - 1
    assert state.players["p2"].cc_reinf == reinf + 1


def test_follow_without_token_rejected_but_pass_allowed(registry: StaticDataRegistry) -> None:
    state = _after_primary(registry, [])
    state.players["p2"].strategic_cc = 0
    with pytest.raises(ValueError, match="strategy pool"):
        strategic_action.resolve_secondary(state, registry, "p2", execute=True)
    assert state.pending_window is not None and state.pending_window.cursor == 0
    state = strategic_action.resolve_secondary(state, registry, "p2", execute=False)
    assert state.pending_window is not None and state.pending_window.cursor == 1


def test_free_player_follows_without_token_and_cannot_pass(
    registry: StaticDataRegistry,
) -> None:
    base = _state()
    base.players["p2"].strategic_cc = 0
    state = strategic_action.play_strategy_card(base, registry, "p1", 5)
    state = strategic_action.submit_primary_step(state, registry, "p1", {"players": ["p2"]})
    # p2 rozstrzygnięty automatycznie (bez żetonu); teraz decyduje p3.
    assert state.players["p2"].commodities == 3
    assert state.players["p2"].strategic_cc == 0
    assert state.pending_window is not None
    assert state.pending_window.current_responder == "p3"
    # Ręczne wywołanie dla „free" gracza w jego kolejce wciąż odrzuca pas (wentyl API).
    state.pending_window.cursor = 0
    with pytest.raises(ValueError, match="must resolve"):
        strategic_action.resolve_secondary(state, registry, "p2", execute=False)


def test_passed_player_can_still_follow(registry: StaticDataRegistry) -> None:
    state = _after_primary(registry, [])
    state.players["p2"].passed = True
    state = strategic_action.resolve_secondary(state, registry, "p2", execute=True)
    assert state.players["p2"].commodities == 3


def test_leadership_secondary_costs_nothing(registry: StaticDataRegistry) -> None:
    state = _state()
    state.players["p1"].strategy_cards = [1]
    state = strategic_action.play_strategy_card(state, registry, "p1", 1)
    state = strategic_action.submit_primary_step(state, registry, "p1", {})
    state = strategic_action.submit_primary_step(state, registry, "p1", {"tactical": 3})
    pool = state.players["p2"].strategic_cc
    state = strategic_action.resolve_secondary(state, registry, "p2", execute=True)
    assert state.players["p2"].strategic_cc == pool


def test_leadership_secondary_options_flag_dead_end_follow(registry: StaticDataRegistry) -> None:
    """Follow bez 3 wpływu nic nie da: opcje niosą powód (UI blokuje „Follow”, plan U5/Z7)."""
    state = _state()
    state.players["p1"].strategy_cards = [1]
    state = strategic_action.play_strategy_card(state, registry, "p1", 1)
    state = strategic_action.submit_primary_step(state, registry, "p1", {})
    state = strategic_action.submit_primary_step(state, registry, "p1", {"tactical": 3})
    state.players["p2"].trade_goods = 2
    prompt = strategic_action.step_options(state, registry, "p2")
    assert prompt is not None and prompt["kind"] == "secondary"
    assert "at least 3 influence" in prompt["options"]["follow_blocked"]
    state.players["p2"].trade_goods = 3
    prompt = strategic_action.step_options(state, registry, "p2")
    assert prompt is not None and prompt["options"]["follow_blocked"] is None
    state.players["p2"].cc_reinf = 0
    prompt = strategic_action.step_options(state, registry, "p2")
    assert prompt is not None and "reinforcements" in prompt["options"]["follow_blocked"]


def test_trade_solo_without_respondents_opens_no_window(registry: StaticDataRegistry) -> None:
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1"],
        players={"p1": PlayerState(player_id="p1", color="red", strategy_cards=[5])},
    )
    state = strategic_action.play_strategy_card(state, registry, "p1", 5)
    state = strategic_action.submit_primary_step(state, registry, "p1", {"players": []})
    assert state.pending_window is None and state.pending_strategy is None
    assert state.players["p1"].trade_goods == 3


def test_api_primary_step_flow(registry: StaticDataRegistry) -> None:
    app = create_app(registry=registry, store=EventStore(":memory:"), initial_state=_state())
    client = TestClient(app)
    played = client.post("/strategy/play", json={"player_id": "p1", "initiative": 5})
    assert played.status_code == 200
    data = client.get("/api/public/game/g/web-data").json()["gameState"]
    assert data["pendingStrategy"]["step"] == "choose_free_players"
    assert data["pendingStrategy"]["ownerId"] == "p1"
    bad = client.post(
        "/strategy/primary-step", json={"player_id": "p2", "payload": {"players": []}}
    )
    assert bad.status_code == 422
    ok = client.post(
        "/strategy/primary-step", json={"player_id": "p1", "payload": {"players": ["p2"]}}
    )
    assert ok.status_code == 200
    data = client.get("/api/public/game/g/web-data").json()["gameState"]
    assert data["pendingStrategy"] is None
    assert data["pendingWindow"]["windowType"] == "STRATEGY_SECONDARY"
    assert data["pendingWindow"]["context"]["free"] == "p2"


def test_free_players_follow_automatically(registry: StaticDataRegistry) -> None:
    """Wskazani w Trade gracze rozstrzygają secondary sami - bez okna i bez żetonu."""
    state = _after_primary(registry, ["p2", "p3"])
    assert state.pending_window is None  # obaj obsłużeni automatycznie, okno zamknięte
    assert state.players["p2"].commodities == 3
    assert state.players["p3"].commodities == 2
    assert state.players["p2"].strategic_cc == 2  # żaden żeton nie został wydany


def test_free_player_after_a_regular_responder(registry: StaticDataRegistry) -> None:
    state = _after_primary(registry, ["p3"])
    assert state.pending_window is not None
    assert state.pending_window.current_responder == "p2"  # p2 decyduje normalnie
    state = strategic_action.resolve_secondary(state, registry, "p2", execute=False)
    assert state.pending_window is None  # p3 automatycznie, potem koniec
    assert state.players["p3"].commodities == 2


# --- T-0716: a payment-triggered reaction window defers the secondary window ----------------

_PAX_PLANET = "jord"


@pytest.fixture
def pax(pax_registry: StaticDataRegistry) -> Iterator[StaticDataRegistry]:
    """Bind the PAX registry for the test (Nano-Forge's offer hook is PAX-only)."""
    previous = rules_hooks.bound_registry()
    rules_hooks.bind_registry(pax_registry)
    try:
        yield pax_registry
    finally:
        rules_hooks.bind_registry(previous)


def _nano_state(initiative: int) -> GameState:
    """p1 (active, holder of ``initiative``) controls Jord with a ready attached Nano-Forge."""
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        seating_order=["p1", "p2", "p3"],
        systems={
            "101": SystemState(
                position="101", system_id="1", planet_owners={_PAX_PLANET: "p1"}
            )
        },
        players={
            "p1": PlayerState(
                player_id="p1", color="red", strategy_cards=[initiative], trade_goods=10
            ),
            "p2": PlayerState(player_id="p2", color="green"),
            "p3": PlayerState(player_id="p3", color="blue"),
        },
    )
    state.decks.content_set = variants.PAX
    state.players["p1"].relics = ["nanoforge"]
    state.planet_attachments[_PAX_PLANET] = ["nanoforge"]
    return state


def _assert_deferred_behind_nano_forge(state: GameState) -> None:
    """The primary finished; its planet payment opened the Nano-Forge offer window and the
    secondary waits parked behind that REACTION window (window invariant clean)."""
    assert state.pending_strategy is None
    assert timing.window_invariant_violations(state) == []
    window = state.pending_window
    assert window is not None and window.window_type is WindowType.REACTION
    parked = state.suspended_window
    assert parked is not None and parked.window_type is WindowType.STRATEGY_SECONDARY
    assert parked.queue == ["p2", "p3"]
    offers = [offer for offer in state.pending_offers if offer.player_id == "p1"]
    assert len(offers) == 1
    assert offers[0].event == "planet.exhausted"
    assert _PAX_PLANET in state.players["p1"].exhausted_planets


def _accept_nano_forge(state: GameState, initiative: int, cost: int) -> GameState:
    """Answer the Nano-Forge offer; closing the reaction restores the deferred secondary."""
    offer = next(offer for offer in state.pending_offers if offer.player_id == "p1")
    after = triggers.accept_offer(state, "p1", offer.id, {"planet": _PAX_PLANET})
    assert timing.window_invariant_violations(after) == []
    assert after.pending_offers == []
    assert after.suspended_window is None
    assert _PAX_PLANET not in after.players["p1"].exhausted_planets
    assert "nanoforge" in after.players["p1"].exhausted_relics
    window = after.pending_window
    assert window is not None and window.window_type is WindowType.STRATEGY_SECONDARY
    assert window.queue == ["p2", "p3"]
    assert window.current_responder == "p2"
    assert window.context == {"initiative": initiative, "free": "", "cost": cost}
    assert "deferred_behind_reaction" not in window.context
    return after


def test_leadership_primary_waits_for_planet_exhaustion_offer(
    pax: StaticDataRegistry,
) -> None:
    """T-0716: paying the Leadership primary exhausts Jord -> the PAX Nano-Forge "when a planet
    is exhausted" offer opens a REACTION window; the secondary waits for it (no 422 stall)."""
    state = strategic_action.play_strategy_card(_nano_state(1), pax, "p1", 1)
    state = strategic_action.submit_primary_step(
        state, pax, "p1", {"planets": [_PAX_PLANET]}
    )
    assert state.pending_strategy is not None
    gain = int(state.pending_strategy.draft["gain"])
    # Before the fix this last step raised "Another timing window is already open".
    state = strategic_action.submit_primary_step(state, pax, "p1", {"tactical": gain})
    _assert_deferred_behind_nano_forge(state)
    state = _accept_nano_forge(state, initiative=1, cost=0)
    # The restored secondary resolves normally for the other players.
    state = strategic_action.resolve_secondary(state, pax, "p2", execute=False)
    state = strategic_action.resolve_secondary(state, pax, "p3", execute=False)
    assert state.pending_window is None


def _tech(registry: StaticDataRegistry, color: str, symbols: int) -> str:
    for tech in technology.generic_pool(registry).values():
        if technology.tech_color(tech) == color and sum(
            technology.prerequisites(tech).values()
        ) == symbols:
            return tech.id
    raise AssertionError((color, symbols))


def test_technology_primary_waits_for_planet_exhaustion_offer(
    pax: StaticDataRegistry,
) -> None:
    """T-0716 second card: the paid Technology research exhausts the planet during the step;
    the resulting Nano-Forge offer window defers the secondary instead of colliding with it."""
    free = _tech(pax, "BIOTIC", 0)
    paid = _tech(pax, "BIOTIC", 1)
    state = strategic_action.play_strategy_card(_nano_state(7), pax, "p1", 7)
    state = strategic_action.submit_primary_step(state, pax, "p1", {"tech": free})
    # The paid step never completes the second research (the old open_window crash).
    state = strategic_action.submit_primary_step(
        state, pax, "p1",
        {"tech": paid, "planets": [_PAX_PLANET], "trade_goods": 6},
    )
    assert free in state.players["p1"].technologies
    assert paid in state.players["p1"].technologies
    _assert_deferred_behind_nano_forge(state)
    state = _accept_nano_forge(state, initiative=7, cost=1)
    assert paid in state.players["p1"].technologies


# --- T-0765: deferred secondary edge cases --------------------------------------------------


def test_non_reaction_window_blocks_the_last_primary_step(
    registry: StaticDataRegistry,
) -> None:
    """At ``_finish_primary`` the only window a primary's own effects leave open is a REACTION
    window. The other window type that can be pending on a final step is a limit window
    (FLEET_POOL / CAPACITY); it must block the step through the shared limit gate instead of
    reaching the deferral and raising from ``park_deferred_secondary``."""
    for window_type in (WindowType.FLEET_POOL, WindowType.CAPACITY):
        base = _state()
        base.players["p1"].strategy_cards = [1]  # Leadership
        state = strategic_action.play_strategy_card(base, registry, "p1", 1)
        state = strategic_action.submit_primary_step(state, registry, "p1", {})
        limited = timing.open_window(
            state, window_type, ["p2"], context={"position": "101"}
        )
        assert limited.pending_window is not None
        with pytest.raises(ValueError, match="exceed the fleet pool|exceed capacity"):
            strategic_action.submit_primary_step(limited, registry, "p1", {"tactical": 3})
        assert limited.pending_window is not None
        assert limited.pending_window.window_type is window_type
        assert limited.suspended_window is None


def _imperial_payment_and_favour_state(pax: StaticDataRegistry) -> GameState:
    """PAX Imperial with two windows due from one step: p1 pays a public objective with
    Nano-Forge-attached Abyz (payment reaction) while p2 holds Custodia Vigilia (Favour)."""
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        speaker_id="p2",
        seating_order=["p1", "p2", "p3"],
        systems={
            "101": SystemState(
                position="101",
                system_id="26",
                planet_owners={
                    "lodor": "p1",
                    "abyz": "p1",
                    "centauri": "p1",
                    "custodiavigilia": "p2",
                },
            ),
            "000": SystemState(
                position="000", system_id="18", planet_owners={"mecatolrex": "p1"}
            ),
        },
        players={
            "p1": PlayerState(
                player_id="p1", color="red", strategy_cards=[8], trade_goods=8
            ),
            "p2": PlayerState(player_id="p2", color="green", strategic_cc=1),
            "p3": PlayerState(player_id="p3", color="blue"),
        },
    )
    state.decks.content_set = variants.PAX
    state.decks.secret_objective_deck = ["s1", "s2", "s3"]
    state.objectives.revealed = ["monument"]
    state.players["p2"].controlled_planets.append("custodiavigilia")
    state.players["p1"].relics = ["nanoforge"]
    state.planet_attachments["abyz"] = ["nanoforge"]
    return state


def test_step_offer_resolves_before_secondary_with_payment_reaction(
    pax: StaticDataRegistry,
) -> None:
    """T-0765 (b): Imperial's step scores a paid objective (Nano-Forge payment reaction opens a
    REACTION window) and then fires the Mecatol VP with ``open_window=False`` (Custodian's Favour
    offer). Both the payment reaction and the step offer resolve BEFORE the secondary window; the
    Favour opens its own REACTION window once the payment window closes."""
    state = _imperial_payment_and_favour_state(pax)
    grid = grid_from_state(state, pax)
    state = strategic_action.play_strategy_card(state, pax, "p1", 8, grid=grid)
    state = strategic_action.submit_primary_step(
        state,
        pax,
        "p1",
        {
            "objective": "monument",
            "payment": {"planets": ["abyz", "centauri"], "trade_goods": 8},
        },
        grid=grid,
    )
    assert timing.window_invariant_violations(state) == []
    assert state.pending_window is not None
    assert state.pending_window.window_type is WindowType.REACTION
    assert state.pending_window.context.get("event") == "planet.exhausted"
    assert state.suspended_window is not None
    assert state.suspended_window.window_type is WindowType.STRATEGY_SECONDARY
    nano = next(o for o in state.pending_offers if o.event == "planet.exhausted")
    [favour] = [o for o in state.pending_offers if o.player_id == "p2"]
    assert favour.label.startswith("Custodian's Favour")
    state = triggers.decline_offer(state, "p1", nano.id)
    assert timing.window_invariant_violations(state) == []
    # The step offer now owns the open REACTION window; the secondary is still parked behind it.
    assert state.pending_window is not None
    assert state.pending_window.window_type is WindowType.REACTION
    assert state.pending_window.context.get("event") == "strategy.imperial_victory_point"
    assert state.pending_window.current_responder == "p2"
    assert state.suspended_window is not None
    assert state.suspended_window.window_type is WindowType.STRATEGY_SECONDARY
    state = triggers.accept_offer(state, "p2", favour.id, {"pools": ["tactical", "fleet"]})
    assert timing.window_invariant_violations(state) == []
    assert state.suspended_window is None
    window = state.pending_window
    assert window is not None and window.window_type is WindowType.STRATEGY_SECONDARY
    assert window.queue == ["p2", "p3"]
    assert window.current_responder == "p2"
    assert "deferred_step_offers" not in window.context
    assert "deferred_behind_reaction" not in window.context


def test_deferred_secondary_skips_unpayable_first_responder_after_save_restore(
    pax: StaticDataRegistry,
) -> None:
    """T-0765 (c): a save taken while the payment reaction window holds a deferred secondary
    restores cleanly; once the reaction closes the tokenless first responder is skipped
    (RULES.md 30.1a) and the next payable respondent is asked."""
    free = _tech(pax, "BIOTIC", 0)
    paid = _tech(pax, "BIOTIC", 1)
    state = _nano_state(7)  # Technology secondary costs a strategy token
    state.players["p2"].strategic_cc = 0
    state = strategic_action.play_strategy_card(state, pax, "p1", 7)
    state = strategic_action.submit_primary_step(state, pax, "p1", {"tech": free})
    state = strategic_action.submit_primary_step(
        state, pax, "p1",
        {"tech": paid, "planets": [_PAX_PLANET], "trade_goods": 6},
    )
    _assert_deferred_behind_nano_forge(state)
    restored = save_migrations.load_state(
        state.model_dump_json(), save_migrations.CURRENT_SAVE_VERSION
    )
    assert timing.window_invariant_violations(restored) == []
    assert restored.pending_window is not None
    assert restored.pending_window.window_type is WindowType.REACTION
    offer = next(o for o in restored.pending_offers if o.player_id == "p1")
    after = triggers.decline_offer(restored, "p1", offer.id)
    assert timing.window_invariant_violations(after) == []
    window = after.pending_window
    assert window is not None and window.window_type is WindowType.STRATEGY_SECONDARY
    assert window.queue == ["p2", "p3"]
    assert "p2" in window.responded
    assert window.current_responder == "p3"
    skips = [e for e in after.ability_notes if e.get("secondary_skipped")]
    assert [s["player"] for s in skips] == ["p2"]
    assert skips[0]["detail"] == "cannot_pay:no_strategy_token"
