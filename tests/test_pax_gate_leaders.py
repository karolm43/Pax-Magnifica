"""The PAX gate outside the hook system (T-0095, R67 §67.8 point 7).

Leader unlocks, faction-component side registries (blockers, window uses, hold responses) and
cooperative pulls are gated by the same two functions in ``core.variants``:
``official_active`` (is the official version in play?) and ``entry_active`` (is a registration of
``variant`` in play?). An official game answers exactly as before; in PAX a replaced card with no
PAX registration is inert - no official logic runs and there is no manual fallback.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest

from src.core import (
    action_cards,
    active_effects,
    battle,
    capacity,
    cooperative,
    faction_components,
    invasion,
    leaders,
    production,
    rules_hooks,
    space_cannon,
    state_grid,
    timing,
    triggers,
    variants,
)
from src.core.game_events import Duration, GameEvent, Moment
from src.core.game_state import (
    ActiveCombat,
    CombatStep,
    GameState,
    InvasionPhase,
    PendingOffer,
    Phase,
    PlayerState,
    SystemState,
    TacticalStep,
    WindowType,
)
from src.core.hooks import reactions_invasion
from src.core.hooks.factions import argent as argent_hooks
from src.core.hooks.factions import winnu as winnu_hooks
from src.core.registry import StaticDataRegistry
from tests import boosts
from tests.test_pax_ruling_coverage import pax_ruling

SOURCE = "black_spectrum"

# Every category the PAX overlay can replace (``registry.variant_replaced``).
EXPECTED_CATEGORIES = {
    "action_cards",
    "agendas",
    "breakthroughs",
    "explores",
    "genericcards",
    "leaders",
    "promissory_notes",
    "public_objectives",
    "relics",
    "secret_objectives",
    "technologies",
    "units",
}


@pytest.fixture(scope="module")
def official() -> StaticDataRegistry:
    reg = StaticDataRegistry()
    rules_hooks.bind_registry(reg)
    return reg


@pytest.fixture(scope="module")
def pax() -> StaticDataRegistry:
    return StaticDataRegistry(content_set=variants.PAX)


@pytest.fixture(autouse=True)
def _bound(official: StaticDataRegistry) -> Any:
    """Each test starts on the official registry; a PAX test binds its own explicitly."""
    rules_hooks.bind_registry(official)
    yield
    rules_hooks.bind_registry(official)


def _state(
    faction: str,
    *,
    player_id: str = "p1",
    technologies: list[str] | None = None,
    leader_states: dict[str, str] | None = None,
) -> GameState:
    return GameState(
        phase=Phase.ACTION,
        active_player_id=player_id,
        players={
            player_id: PlayerState(
                player_id=player_id,
                color="red",
                faction=faction,
                technologies=list(technologies or []),
                leader_states=dict(leader_states or {}),
            )
        },
    )


# --- The one gate ------------------------------------------------------------------------------


def test_gate_answers_for_every_replaced_category(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    categories = {key.partition(":")[0] for key in pax.variant_replaced}
    assert categories >= EXPECTED_CATEGORIES
    assert len(pax.variant_replaced) > 100
    for key, source in sorted(pax.variant_replaced.items()):
        # ``inherit_official`` keeps the official version in play next to the PAX delta (T-0191).
        inherited = key in pax.variant_plan.inherit_official
        assert variants.official_active(pax, key) is inherited, key
        assert variants.entry_active(pax, key, source) is True, key
        # An official game never sees the PAX version, and keeps its own.
        assert variants.official_active(official, key) is True, key
        assert variants.entry_active(official, key, source) is False, key
        assert variants.entry_active(official, key, None) is True, key
    # A component PAX does not touch keeps the official version in PAX.
    assert variants.official_active(pax, "leaders:jolnaragent") is True


def test_inherit_official_keeps_the_official_entry_active(
    monkeypatch: pytest.MonkeyPatch, pax: StaticDataRegistry
) -> None:
    key = "leaders:ghostcommander"
    monkeypatch.setattr(
        pax,
        "variant_plan",
        replace(pax.variant_plan, inherit_official=frozenset({key})),
    )
    assert variants.official_active(pax, key) is True
    assert variants.entry_active(pax, key, None) is True
    assert variants.entry_active(pax, key, pax.variant_replaced[key]) is True


def test_variant_registration_is_active_only_in_pax(
    monkeypatch: pytest.MonkeyPatch,
    official: StaticDataRegistry,
    pax: StaticDataRegistry,
) -> None:
    key = "leaders:ghostcommander"
    seen: list[str] = []

    def variant_predicate(_state: GameState, _registry: Any, _player: str) -> bool:
        seen.append("variant")
        return True

    monkeypatch.setitem(leaders._VARIANT_UNLOCKS, (SOURCE, "ghostcommander"), variant_predicate)
    assert leaders.unlock_predicate(pax, "ghostcommander") is variant_predicate
    official_predicate = leaders.unlock_predicate(official, "ghostcommander")
    assert official_predicate is not None and official_predicate is not variant_predicate

    def variant_effect(_state: GameState, _registry: Any, _player: str, _params: Any) -> None:
        seen.append("effect")

    monkeypatch.setitem(rules_hooks._VARIANT_EFFECTS, (SOURCE, key), variant_effect)
    assert rules_hooks.variant_registered(key, SOURCE) is True
    rules_hooks.bind_registry(pax)
    assert rules_hooks.variant_delta_registered(key) is True
    rules_hooks.bind_registry(official)
    assert rules_hooks.variant_delta_registered(key) is False


def test_side_registry_takes_a_variant_registration(
    monkeypatch: pytest.MonkeyPatch,
    official: StaticDataRegistry,
    pax: StaticDataRegistry,
) -> None:
    key = "leaders:test_pax_gate_leader"

    def check(_state: GameState, _registry: StaticDataRegistry, _player: str) -> str | None:
        return None

    faction_components.window_use("leader", "test_pax_gate_leader", variant=SOURCE)(check)
    try:
        monkeypatch.setitem(pax.variant_replaced, key, SOURCE)
        assert faction_components._active(  # noqa: SLF001
            faction_components._WINDOW_USES,  # noqa: SLF001
            faction_components._VARIANT_WINDOW_USES,  # noqa: SLF001
            pax,
            key,
        ) is not None
        assert faction_components._active(  # noqa: SLF001
            faction_components._WINDOW_USES,  # noqa: SLF001
            faction_components._VARIANT_WINDOW_USES,  # noqa: SLF001
            official,
            key,
        ) is None
    finally:
        faction_components._VARIANT_WINDOW_USES.pop((SOURCE, key), None)  # noqa: SLF001


def test_register_unlock_variant_api(
    monkeypatch: pytest.MonkeyPatch,
    official: StaticDataRegistry,
    pax: StaticDataRegistry,
) -> None:
    leader_id = "test_pax_gate_leader"
    key = f"leaders:{leader_id}"

    def predicate(_state: GameState, _registry: Any, _player: str) -> bool:
        return True

    leaders.register_unlock(leader_id, variant=SOURCE)(predicate)
    try:
        with pytest.raises(ValueError, match="already registered"):
            leaders.register_unlock(leader_id, variant=SOURCE)(predicate)
        assert leaders.unlock_predicate(official, leader_id) is None
        monkeypatch.setitem(pax.variant_replaced, key, SOURCE)
        assert leaders.unlock_predicate(pax, leader_id) is predicate
    finally:
        leaders._VARIANT_UNLOCKS.pop((SOURCE, leader_id), None)  # noqa: SLF001


def test_inherit_keeps_the_official_unlock_beside_the_pax_one(
    monkeypatch: pytest.MonkeyPatch, pax: StaticDataRegistry
) -> None:
    leader_id = "ghostcommander"
    key = f"leaders:{leader_id}"
    monkeypatch.setattr(
        pax,
        "variant_plan",
        replace(pax.variant_plan, inherit_official=frozenset({key})),
    )
    assert leaders.unlock_predicate(pax, leader_id) is not None  # official still in play
    monkeypatch.setitem(
        leaders._VARIANT_UNLOCKS,  # noqa: SLF001
        (SOURCE, leader_id),
        lambda _state, _registry, _player: True,
    )
    combined = leaders.unlock_predicate(pax, leader_id)
    assert combined is not None
    # Official kept, PAX predicate runs beside it: either condition unlocks.
    assert combined(GameState(), pax, "p1") is True


def test_pax_event_unlock_hook_counts_for_the_replaced_leader(
    pax: StaticDataRegistry,
) -> None:
    with rules_hooks.temporary_hooks():
        @rules_hooks.on_event(
            GameEvent.UNITS_PRODUCED,
            Moment.AFTER,
            rules_hooks.HookSource(rules_hooks.SOURCE_FACTION, "muaat"),
            covers="unlocks:muaatcommander",
            variant=SOURCE,
        )
        def _unlock(_state: GameState, _player: str, _ctx: Any) -> None:
            return None

        rules_hooks.bind_registry(pax)
        assert leaders.has_event_unlock("muaatcommander", pax) is True


# --- L1: leader unlocks ------------------------------------------------------------------------


def test_l1z1x_commander_unlocks_on_its_pax_condition(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    """PAX 2RAM: dreadnoughts in 4 systems, not 4 dreadnoughts on the board (T-0117)."""
    state = _state("l1z1x")
    for position in ("101", "102"):
        system = SystemState(position=position, system_id=position)
        system.space_units = {"p1": {"dreadnought": 2}}
        state.systems[position] = system

    assert leaders.unlock_predicate(pax, "l1z1xcommander") is not None
    assert leaders.unlock_predicate(official, "l1z1xcommander") is not None
    rules_hooks.bind_registry(pax)
    assert leaders.refresh_unlocks(state, pax) == []
    assert leaders.state_of(state, pax, "p1", "l1z1xcommander") == leaders.LOCKED
    # The official condition (4 dreadnoughts anywhere) is met; the PAX one is not.
    rules_hooks.bind_registry(official)
    assert leaders.refresh_unlocks(state, official) == ["l1z1xcommander"]

    spread = _state("l1z1x")
    for position in ("201", "202", "203", "204"):
        system = SystemState(position=position, system_id=position)
        system.space_units = {"p1": {"dreadnought": 1}}
        spread.systems[position] = system
    rules_hooks.bind_registry(pax)
    assert leaders.refresh_unlocks(spread, pax) == ["l1z1xcommander"]


def test_ghost_commander_pax_predicate_differs_from_official(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    official_fn = leaders.unlock_predicate(official, "ghostcommander")
    pax_fn = leaders.unlock_predicate(pax, "ghostcommander")
    assert official_fn is not None and pax_fn is not None
    assert pax_fn is not official_fn


def test_muaat_commander_event_does_not_unlock_in_pax(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    state = _state("muaat")
    produced = {"player": "p1", "position": "101", "units": {"warsun": 1}}

    rules_hooks.bind_registry(pax)
    assert leaders.has_event_unlock("muaatcommander", pax) is False
    triggers.fire(
        state, GameEvent.UNITS_PRODUCED, Moment.AFTER, subject="p1", ctx=produced
    )
    assert leaders.state_of(state, pax, "p1", "muaatcommander") == leaders.LOCKED

    rules_hooks.bind_registry(official)
    assert leaders.has_event_unlock("muaatcommander", official) is True
    triggers.fire(
        state, GameEvent.UNITS_PRODUCED, Moment.AFTER, subject="p1", ctx=produced
    )
    assert leaders.state_of(state, official, "p1", "muaatcommander") == leaders.UNLOCKED


def test_event_unlock_hook_is_gated_by_its_covers(
    monkeypatch: pytest.MonkeyPatch,
    official: StaticDataRegistry,
    pax: StaticDataRegistry,
) -> None:
    """Ralnel's Watchful Ojz has ``covers`` now, so the gate sees the replaced leader."""
    state = _state("ralnel")
    passed = {"player": "p1"}
    monkeypatch.setitem(pax.variant_replaced, "leaders:ralnelcommander", SOURCE)

    rules_hooks.bind_registry(pax)
    triggers.fire(
        state, GameEvent.LAST_PLAYER_PASSED, Moment.AFTER, subject="p1", ctx=passed
    )
    assert leaders.state_of(state, pax, "p1", "ralnelcommander") == leaders.LOCKED

    rules_hooks.bind_registry(official)
    triggers.fire(
        state, GameEvent.LAST_PLAYER_PASSED, Moment.AFTER, subject="p1", ctx=passed
    )
    assert leaders.state_of(state, official, "p1", "ralnelcommander") == leaders.UNLOCKED


def test_replaced_leader_has_no_manual_unlock(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    state = _state("xxcha")
    rules_hooks.bind_registry(pax)
    info = faction_components.form(state, pax, "p1", "leader", "xxchaagent")
    assert info["can_claim_unlock"] is False
    with pytest.raises(ValueError, match="replaced in this content set"):
        leaders.claim_unlock(state, pax, "p1", "xxchaagent")


def test_coded_pax_leader_ability_is_live(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    """T-0118 coded the Sardakk abilities: the PAX agent is no longer inert."""
    state = _state("sardakk", leader_states={"sardakkagent": leaders.UNLOCKED})
    rules_hooks.bind_registry(pax)
    rows = {
        row["component_id"]: row
        for row in faction_components.playability(state, pax, "p1")
    }
    assert rows["sardakkagent"]["playable"] is False  # an agent is passive
    assert "Replaced by the content set" not in str(rows["sardakkagent"]["reason"])
    assert variants.pax_registered(pax, "leaders:sardakkagent")


# --- L2/L3: faction-component side registries --------------------------------------------------


def test_xxcha_agent_blocker_is_not_reachable_in_pax(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    state = _state("xxcha", leader_states={"xxchaagent": leaders.UNLOCKED})
    reason = faction_components.block_reason(
        state, official, "p1", "leader", "xxchaagent"
    )
    assert reason == "There is no exhausted planet to ready."
    # Official blocker off, no PAX blocker: the PAX ACTION runs (T-0117).
    assert (
        faction_components.block_reason(state, pax, "p1", "leader", "xxchaagent") is None
    )
    rules_hooks.bind_registry(pax)
    rows = {row["component_id"]: row for row in faction_components.playability(state, pax, "p1")}
    assert "Replaced by the content set" not in str(rows["xxchaagent"]["reason"])


def test_xxcha_agent_cooperative_pull_is_not_reachable_in_pax(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    key = "leaders:xxchaagent"
    state = _state("xxcha", leader_states={"xxchaagent": leaders.UNLOCKED})

    assert cooperative.spec_for(key, component=True, registry=official) is not None
    assert cooperative.spec_for(key, component=True, registry=pax) is None
    assert cooperative.is_pull(key, pax) is False

    rules_hooks.bind_registry(official)
    listed = {row["source"] for row in cooperative.owned(state, official, "p1")}
    assert key in listed
    rules_hooks.bind_registry(pax)
    listed = {row["source"] for row in cooperative.owned(state, pax, "p1")}
    assert key not in listed


def test_instinct_training_window_use_and_hold_response_are_gated(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    key = faction_components.effect_key(faction_components.TECHNOLOGY, "it")
    state = _state("xxcha", technologies=["it"])

    rules_hooks.bind_registry(official)
    rows = {
        row["component_id"]: row
        for row in faction_components.playability(state, official, "p1")
    }
    assert rows["it"]["mode"] == "window"
    assert faction_components._flag(  # noqa: SLF001
        faction_components._HOLD_RESPONSES,  # noqa: SLF001
        faction_components._VARIANT_HOLD_RESPONSES,  # noqa: SLF001
        official,
        key,
    )
    # ``owned`` lists a technology only with a window use in play; T-0114 codes the PAX card as
    # its own window use (no strategy token), so PAX has that row too.
    rules_hooks.bind_registry(pax)
    pax_rows = {
        row["component_id"]: row
        for row in faction_components.playability(state, pax, "p1")
    }
    assert pax_rows["it"]["mode"] == "window"
    assert faction_components._flag(  # noqa: SLF001
        faction_components._HOLD_RESPONSES,  # noqa: SLF001
        faction_components._VARIANT_HOLD_RESPONSES,  # noqa: SLF001
        pax,
        key,
    )
    assert "Replaced by the content set" not in str(pax_rows["it"]["reason"])


def test_sardakk_hero_window_use_is_gated(
    official: StaticDataRegistry, pax: StaticDataRegistry
) -> None:
    state = _state("sardakk", leader_states={"sardakkhero": leaders.UNLOCKED})
    rules_hooks.bind_registry(official)
    assert (
        faction_components.form(state, official, "p1", "leader", "sardakkhero")["mode"]
        == "window"
    )
    rules_hooks.bind_registry(pax)
    # T-0118 codes the PAX hero as its own window use (after the Move Ships step).
    assert (
        faction_components.form(state, pax, "p1", "leader", "sardakkhero")["mode"]
        == "window"
    )
    rows = {row["component_id"]: row for row in faction_components.playability(state, pax, "p1")}
    assert "Replaced by the content set" not in str(rows["sardakkhero"]["reason"])


# --- T-0376: C_leaders mathis-mathinus ... trrakan-aun-zulok (PAX content set) -------------------

_TRO_SYSTEM = "102"
_TRO_PLANET = "primor"
_SHVAL_SYSTEM = "102"
_SHVAL_PLANET = "industrex"


def _two_players(faction: str, other: str = "sol") -> dict[str, PlayerState]:
    return {
        "p1": PlayerState(player_id="p1", color="red", faction=faction),
        "p2": PlayerState(player_id="p2", color="blue", faction=other),
    }


def _system_at(state: GameState, position: str, system_id: str) -> SystemState:
    system = SystemState(position=position, system_id=system_id)
    state.systems[position] = system
    return system


def _accept_offer(
    state: GameState, label_prefix: str, params: dict[str, Any] | None = None
) -> PendingOffer:
    offer = next(o for o in state.pending_offers if o.label.startswith(label_prefix))
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None
    hook.fn(
        state,
        offer.owner_id or offer.player_id,
        {**offer.ctx, "params": dict(params or {})},
    )
    state.pending_offers = [o for o in state.pending_offers if o.id != offer.id]
    return offer


def _offer_inputs(state: GameState, offer: PendingOffer) -> list[dict[str, Any]]:
    hook = rules_hooks.hook_by_seq(offer.hook_seq)
    assert hook is not None and hook.inputs is not None
    rows = hook.inputs(state, rules_hooks.bound_registry(), offer.player_id, offer.ctx)
    return list(rows)


# --- Mathis Mathinus (PAX hero) ------------------------------------------------------------------


def _mathis_pax_state(*, active: str = "p2") -> GameState:
    state = GameState(
        phase=Phase.ACTION,
        active_player_id=active,
        players=_two_players("winnu"),
        systems={},
        rng_seed=1,
    )
    state.players["p1"].leader_states = {"winnuhero": leaders.UNLOCKED}
    state.players["p2"].strategy_cards = [1]  # the other player's strategy card
    return state


def _open_mathis_secondary(
    state: GameState,
    *,
    responder: str = "p1",
    initiative: int = 1,
    extra: dict[str, str | int] | None = None,
) -> GameState:
    context: dict[str, str | int] = {"initiative": initiative, "free": "", "cost": 0}
    context.update(extra or {})
    return timing.open_window(
        state, WindowType.STRATEGY_SECONDARY, [responder], context=context
    )


def _fire_mathis(state: GameState, ability: str, *, subject: str = "p1") -> None:
    triggers.fire(
        state,
        GameEvent.STRATEGIC_ACTION,
        Moment.AFTER,
        subject=subject,
        ctx={"player": subject, "ability": ability, "initiative": 1},
    )


@pax_ruling("C_leaders/mathis-mathinus/1")
def test_pax_mathis_offered_after_secondary_performs_primary_alone(
    pax: StaticDataRegistry,
) -> None:
    """After a secondary the PAX hero is offered and performs that card's primary alone:
    no secondary window opens for other players, and a primary does not offer it."""
    rules_hooks.bind_registry(pax)
    primary_only = _mathis_pax_state()
    _fire_mathis(primary_only, "primary")
    assert not any(o.label.startswith("Mathis") for o in primary_only.pending_offers)

    state = _open_mathis_secondary(_mathis_pax_state())
    _fire_mathis(state, "secondary")
    _accept_offer(state, "Mathis Mathinus")
    assert state.players["p1"].leader_states["winnuhero"] == leaders.PURGED
    assert state.pending_window is None  # the hero primary replaced the secondary window
    pending = state.pending_strategy
    assert pending is not None and pending.initiative == 1  # that card's primary is performing
    assert pending.secondary_players == []  # nobody is offered its secondary


@pax_ruling("C_leaders/mathis-mathinus/1")
def test_pax_mathis_requires_the_other_players_strategy_secondary_in_that_action(
    pax: StaticDataRegistry,
) -> None:
    """P15: only after the secondary of ANOTHER player's strategy card during THAT player's
    strategic action - not your own, not a non-strategy window, not the official hero."""
    rules_hooks.bind_registry(pax)

    def offered(state: GameState) -> bool:
        return any(o.label.startswith("Mathis") for o in state.pending_offers)

    # Own secondary: the Winnu is the active player and owns the card.
    own = _mathis_pax_state(active="p1")
    own.players["p1"].strategy_cards = [1]
    own = _open_mathis_secondary(own)
    _fire_mathis(own, "secondary")
    assert not offered(own)

    # Another player is active but the card is not theirs.
    wrong_card = _mathis_pax_state()
    wrong_card.players["p2"].strategy_cards = []
    wrong_card = _open_mathis_secondary(wrong_card)
    _fire_mathis(wrong_card, "secondary")
    assert not offered(wrong_card)

    # No strategy-card secondary window is open (not during a strategic action).
    no_window = _mathis_pax_state()
    _fire_mathis(no_window, "secondary")
    assert not offered(no_window)

    # Official Mathis Mathinus' hero secondary window is not a strategic action.
    hero_window = _open_mathis_secondary(_mathis_pax_state(), extra={"hero": 1})
    _fire_mathis(hero_window, "secondary")
    assert not offered(hero_window)


@pax_ruling("C_leaders/mathis-mathinus/2")
def test_pax_mathis_has_no_component_action_button(pax: StaticDataRegistry) -> None:
    """The PAX card is not an ACTION: its row is passive, never a component-action button."""
    rules_hooks.bind_registry(pax)
    state = _mathis_pax_state()
    row = next(
        r for r in faction_components.playability(state, pax, "p1")
        if r["component_id"] == "winnuhero"
    )
    assert row["playable"] is False
    assert row["mode"] == "passive"
    form = faction_components.form(state, pax, "p1", "leader", "winnuhero")
    assert form["mode"] == "passive"
    with pytest.raises(ValueError, match="not an ACTION|passive|works on its own"):
        faction_components.play(state, pax, "p1", "leader", "winnuhero", {})


@pax_ruling("C_leaders/mathis-mathinus/3")
def test_pax_mathis_primary_is_not_a_strategic_action_for_acquiescence(
    pax: StaticDataRegistry,
) -> None:
    """Acquiescence triggers on a strategic action; the hero's primary is not one, so the
    note holder gets no window and cannot play it - unlike a normal secondary window."""
    rules_hooks.bind_registry(pax)
    state = _open_mathis_secondary(_mathis_pax_state())
    state.players["p2"].private.promissory_notes = ["acq"]
    _fire_mathis(state, "secondary")
    _accept_offer(state, "Mathis Mathinus")
    assert state.pending_window is None  # the hero primary replaced the secondary window
    assert state.pending_strategy is not None  # the hero's primary is performing
    assert winnu_hooks.acquiescence_window(state) == []
    assert winnu_hooks._acq_condition(state, pax, "p2", None) is not None  # type: ignore[arg-type]

    # Positive control: a normal Winnu secondary window does offer Acquiescence.
    control = _mathis_pax_state(active="p1")
    control.players["p2"].private.promissory_notes = ["acq"]
    control = timing.open_window(
        control,
        WindowType.STRATEGY_SECONDARY,
        ["p2"],
        context={"initiative": 1, "free": "", "cost": 0},
    )
    assert winnu_hooks.acquiescence_window(control) != []
    assert winnu_hooks._acq_condition(control, pax, "p2", None) is None  # type: ignore[arg-type]


# --- T'ro (PAX agent) ----------------------------------------------------------------------------


def _tro_pax_state(*, fleet_cc: int, holder_active: bool = True) -> GameState:
    """Sardakk p1 holds T'ro; the active player (p1, or p2 when not holder_active) has the
    command token, planet and infantry in system 102."""
    active = "p1" if holder_active else "p2"
    state = GameState(
        phase=Phase.ACTION,
        active_player_id=active,
        players=_two_players("sardakk"),
        systems={},
        rng_seed=1,
    )
    state.players["p1"].leader_states = {"sardakkagent": leaders.UNLOCKED}
    system = _system_at(state, _TRO_SYSTEM, "115")
    system.command_tokens = [active]
    system.planet_owners = {_TRO_PLANET: active}
    system.planet_units = {_TRO_PLANET: {active: {"infantry": 1}}}
    system.space_units = {active: {"infantry": 2}}
    state.players[active].fleet_cc = fleet_cc
    return state


def _tro_exhaust_offer(state: GameState) -> PendingOffer:
    active = state.active_player_id or "p1"
    triggers.fire(
        state,
        GameEvent.TACTICAL_ACTION,
        Moment.END,
        subject=active,
        ctx={"player": active, "position": _TRO_SYSTEM},
    )
    return next(o for o in state.pending_offers if o.label.startswith("T'ro"))


def _tro_after_exhaust(state: GameState) -> PendingOffer:
    _accept_offer(state, "T'ro")
    return next(o for o in state.pending_offers if o.label.startswith("T'ro"))


@pax_ruling("C_leaders/t-ro/1")
def test_pax_tro_places_two_infantry_for_any_active_player(pax: StaticDataRegistry) -> None:
    """At the end of any player's tactical action the Sardakk may exhaust T'ro and the
    active player places 2 infantry on a planet they control in the active system."""
    rules_hooks.bind_registry(pax)
    for holder_active in (True, False):
        state = _tro_pax_state(fleet_cc=2, holder_active=holder_active)
        active = state.active_player_id or "p1"
        if holder_active:
            _tro_exhaust_offer(state)
        else:
            # Another player's action: nothing is pushed; the active player requests the pull.
            triggers.fire(
                state,
                GameEvent.TACTICAL_ACTION,
                Moment.END,
                subject=active,
                ctx={"player": active, "position": _TRO_SYSTEM},
            )
            assert state.pending_offers == []
            state = boosts.request(state, pax, active, "T'ro")
        decision = _tro_after_exhaust(state)
        assert decision.player_id == active  # the active player makes the placement decision
        assert state.players["p1"].leader_states["sardakkagent"] == leaders.EXHAUSTED
        rows = _offer_inputs(state, decision)
        values = [option["value"] for row in rows for option in row.get("options", [])]
        assert f"place|{_TRO_PLANET}" in values
        _accept_offer(state, "T'ro", {"choice": f"place|{_TRO_PLANET}"})
        system = state.systems[_TRO_SYSTEM]
        assert system.planet_units[_TRO_PLANET][active]["infantry"] == 3  # 1 existing + 2 placed
        assert active in system.command_tokens  # placement path leaves the token


@pax_ruling("C_leaders/t-ro/2")
def test_pax_tro_remove_token_only_instead_of_placing(pax: StaticDataRegistry) -> None:
    """The token-removal alternative is instead of placing, and removes exactly as many
    infantry as the active player has fleet-pool tokens."""
    rules_hooks.bind_registry(pax)
    # Declining the placement with "none" keeps token and infantry.
    state = _tro_pax_state(fleet_cc=2)
    _tro_exhaust_offer(state)
    _tro_after_exhaust(state)
    _accept_offer(state, "T'ro", {"choice": "none"})
    system = state.systems[_TRO_SYSTEM]
    assert "p1" in system.command_tokens
    assert system.space_units["p1"]["infantry"] == 2

    # A short removal is refused; the exact fleet-pool count removes the token.
    state = _tro_pax_state(fleet_cc=2)
    _tro_exhaust_offer(state)
    decision = _tro_after_exhaust(state)
    hook = rules_hooks.hook_by_seq(decision.hook_seq)
    assert hook is not None
    with pytest.raises(ValueError, match="exactly 2 infantry"):
        hook.fn(state, "p1", {**decision.ctx, "params": {
            "choice": "remove", "remove": ["space|0"],
        }})
    _accept_offer(state, "T'ro", {"choice": "remove", "remove": ["space|0", "space|1"]})
    system = state.systems[_TRO_SYSTEM]
    assert "p1" not in system.command_tokens
    assert system.space_units.get("p1", {}).get("infantry", 0) == 0
    assert system.planet_units[_TRO_PLANET]["p1"]["infantry"] == 1  # untouched

    # Placing instead exhausts the one decision: no further T'ro offer can remove the token.
    state = _tro_pax_state(fleet_cc=2)
    _tro_exhaust_offer(state)
    _tro_after_exhaust(state)
    _accept_offer(state, "T'ro", {"choice": f"place|{_TRO_PLANET}"})
    assert state.players["p1"].leader_states["sardakkagent"] == leaders.EXHAUSTED
    assert "p1" in state.systems[_TRO_SYSTEM].command_tokens


@pax_ruling("C_leaders/t-ro/3")
def test_pax_tro_remove_token_with_no_fleet_tokens_removes_no_infantry(
    pax: StaticDataRegistry,
) -> None:
    """With no tokens in the fleet pool the removal removes no infantry and still removes
    the command token from the active system."""
    rules_hooks.bind_registry(pax)
    state = _tro_pax_state(fleet_cc=0)
    _tro_exhaust_offer(state)
    decision = _tro_after_exhaust(state)
    rows = _offer_inputs(state, decision)
    assert not any(row["key"] == "remove" for row in rows)  # nothing to pick
    labels = [
        option["label"] for row in rows for option in row.get("options", [])
    ]
    assert any("Remove 0 infantry" in label for label in labels)
    _accept_offer(state, "T'ro", {"choice": "remove"})
    system = state.systems[_TRO_SYSTEM]
    assert "p1" not in system.command_tokens
    assert system.space_units["p1"]["infantry"] == 2
    assert system.planet_units[_TRO_PLANET]["p1"]["infantry"] == 1


@pax_ruling("C_leaders/t-ro/4")
def test_pax_tro_removed_infantry_may_come_from_space_and_planets(
    pax: StaticDataRegistry,
) -> None:
    """The removed infantry may come from the space area or from planets of the active
    system - here one from each, offered as chips from both zones."""
    rules_hooks.bind_registry(pax)
    state = _tro_pax_state(fleet_cc=2)
    _tro_exhaust_offer(state)
    decision = _tro_after_exhaust(state)
    rows = _offer_inputs(state, decision)
    remove_row = next(row for row in rows if row["key"] == "remove")
    chips = {option["value"] for option in remove_row.get("options", [])}
    assert {"space|0", f"{_TRO_PLANET}|0"} <= chips
    _accept_offer(state, "T'ro", {
        "choice": "remove", "remove": ["space|0", f"{_TRO_PLANET}|0"],
    })
    system = state.systems[_TRO_SYSTEM]
    assert system.space_units["p1"]["infantry"] == 1
    assert system.planet_units[_TRO_PLANET].get("p1", {}).get("infantry", 0) == 0
    assert "p1" not in system.command_tokens


@pax_ruling("C_leaders/t-ro/5")
def test_pax_tro_places_two_infantry_and_takes_none_from_the_board(
    pax: StaticDataRegistry,
) -> None:
    """User decision 2026-12-12: infantry has no component limit, so T'ro always places
    2 infantry and never takes them from the board - even with other infantry standing
    in a tokenless system, those stay exactly where they are."""
    rules_hooks.bind_registry(pax)
    state = _tro_pax_state(fleet_cc=2)
    other = _system_at(state, "201", "101")
    other.space_units = {"p1": {"infantry": 2}}  # board infantry with no p1 token
    _tro_exhaust_offer(state)
    _tro_after_exhaust(state)
    _accept_offer(state, "T'ro", {"choice": f"place|{_TRO_PLANET}"})
    assert state.systems[_TRO_SYSTEM].planet_units[_TRO_PLANET]["p1"]["infantry"] == 3
    assert other.space_units.get("p1", {}).get("infantry", 0) == 2  # nothing taken


@pax_ruling("C_leaders/t-ro/6")
def test_pax_tro_places_two_infantry_on_one_planet(pax: StaticDataRegistry) -> None:
    """The 2 infantry come from reinforcements and go on one planet the active player controls
    in the active system; another planet they control in that system gets none."""
    rules_hooks.bind_registry(pax)
    state = _tro_pax_state(fleet_cc=2)
    system = state.systems[_TRO_SYSTEM]
    second = "industrex"
    system.planet_owners[second] = "p1"
    system.planet_units[second] = {"p1": {"infantry": 1}}
    _tro_exhaust_offer(state)
    decision = _tro_after_exhaust(state)
    rows = _offer_inputs(state, decision)
    choice_row = next(row for row in rows if row["key"] == "choice")
    choices = [option["value"] for option in choice_row.get("options", [])]
    assert f"place|{_TRO_PLANET}" in choices
    assert f"place|{second}" in choices
    _accept_offer(state, "T'ro", {"choice": f"place|{second}"})
    system = state.systems[_TRO_SYSTEM]
    assert system.planet_units[second]["p1"]["infantry"] == 3  # 1 existing + 2 placed
    assert system.planet_units[_TRO_PLANET]["p1"]["infantry"] == 1  # untouched


# --- Sh'val, Harbinger (PAX hero) -----------------------------------------------------------------


def _shval_pax_state() -> GameState:
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        players=_two_players("sardakk"),
        systems={},
        rng_seed=1,
    )
    state.players["p1"].leader_states = {"sardakkhero": leaders.UNLOCKED}
    state.active_system = _SHVAL_SYSTEM
    state.tactical_step = TacticalStep.MOVEMENT
    state.tactical_moved = True
    system = _system_at(state, _SHVAL_SYSTEM, "115")
    system.space_units = {"p1": {"carrier": 1, "infantry": 2}}
    system.planet_owners = {_SHVAL_PLANET: "p2"}
    system.planet_units = {_SHVAL_PLANET: {"p2": {"infantry": 2}}}
    return state


def _play_shval(state: GameState, pax: StaticDataRegistry) -> GameState:
    played, _ = faction_components.play(state, pax, "p1", "leader", "sardakkhero", {})
    return played


def _assign_shval_hit(state: GameState, planet: str = _SHVAL_PLANET) -> None:
    _accept_offer(state, "Sh'val", {f"destroy:{planet}:infantry": 1})


@pax_ruling("C_leaders/sh-val-harbinger/1")
def test_pax_shval_skips_space_cannon_space_combat_and_bombardment(
    pax: StaticDataRegistry,
) -> None:
    """The PAX hero jumps straight to Commit Ground Forces: no Space Cannon Offense, no
    Space Combat and no Bombardment step runs for this tactical action."""
    rules_hooks.bind_registry(pax)
    state = _play_shval(_shval_pax_state(), pax)
    assert state.tactical_step is TacticalStep.INVASION  # past SCOFF / SPACE_COMBAT / BOMBARDMENT
    assert state.active_combat is None
    assert rules_hooks.permits(
        rules_hooks.POINT_INVASION_SKIP_BOMBARDMENT, state, "p1",
    )
    _assign_shval_hit(state)
    grid = state_grid.grid_from_state(state, pax)
    started = invasion.begin_invasion(state, grid, pax)
    assert started.invasion is not None
    assert started.invasion.phase is InvasionPhase.COMMIT  # never BOMBARDMENT


@pax_ruling("C_leaders/sh-val-harbinger/2")
def test_pax_shval_ships_return_not_destroyed_and_move_offers_dropped(
    pax: StaticDataRegistry, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Ships return to reinforcements (not destroyed: no destruction hook fires) and
    pending after-move abilities are dropped with the Move Ships step."""
    rules_hooks.bind_registry(pax)
    from src.core import capture

    destroyed: list[str] = []
    real = capture.on_destroyed

    def spy(s: GameState, *args: Any) -> None:
        destroyed.append(str(args[3]))
        real(s, *args)

    monkeypatch.setattr(capture, "on_destroyed", spy)
    state = _shval_pax_state()
    before = production.reinforcements_left(state, "p1", "carrier")
    state.pending_offers.append(PendingOffer(
        id="probe-moved",
        player_id="p1",
        event=GameEvent.SHIPS_MOVED.value,
        moment=Moment.AFTER.value,
        hook_seq=0,
        label="probe: after ships moved",
    ))
    state = _play_shval(state, pax)
    assert state.systems[_SHVAL_SYSTEM].space_units.get("p1", {}).get("carrier", 0) == 0
    # One carrier was deployed before, so returning it raises the reserve by exactly one.
    assert before is not None
    assert production.reinforcements_left(state, "p1", "carrier") == before + 1
    assert destroyed == []  # returned, not destroyed - no destruction trigger fires
    assert not any(o.id == "probe-moved" for o in state.pending_offers)
    assert not any(o.event == GameEvent.UNIT_DESTROYED.value for o in state.pending_offers)


@pax_ruling("C_leaders/sh-val-harbinger/3")
def test_pax_shval_parley_puts_committed_forces_in_space_over_capacity(
    pax: StaticDataRegistry,
) -> None:
    """After Sh'val the committed ground forces land, Parley returns them to the space
    area, and with no ships left they are over capacity (39.6) and must be removed."""
    rules_hooks.bind_registry(pax)
    state = _play_shval(_shval_pax_state(), pax)
    _assign_shval_hit(state)  # the returned carrier's hit on the defender
    grid = state_grid.grid_from_state(state, pax)
    started = invasion.begin_invasion(state, grid, pax)
    landed = invasion.commit_ground_forces(
        started, pax, {_SHVAL_PLANET: {"infantry": 2}},
    )
    system = landed.systems[_SHVAL_SYSTEM]
    assert system.planet_units[_SHVAL_PLANET]["p1"]["infantry"] == 2
    reactions_invasion.parley(landed, pax, "p2", {"planet": _SHVAL_PLANET})
    system = landed.systems[_SHVAL_SYSTEM]
    assert system.planet_units[_SHVAL_PLANET].get("p1", {}).get("infantry", 0) == 0
    assert system.space_units["p1"] == {"infantry": 2}  # back in space, no carrier capacity
    assert capacity.players_with_excess(landed, pax, _SHVAL_SYSTEM) == ["p1"]


@pax_ruling("C_leaders/sh-val-harbinger/5")
def test_pax_shval_blocks_other_players_action_cards(pax: StaticDataRegistry) -> None:
    """Other players cannot play action cards during the Sh'val action; the owner's own
    cards stay playable."""
    rules_hooks.bind_registry(pax)
    state = _shval_pax_state()
    assert action_cards.forbidden_reason(state, "p2") is None
    played = _play_shval(state, pax)
    assert action_cards.forbidden_reason(played, "p2") is not None
    assert rules_hooks.forbidden(
        rules_hooks.POINT_ACTION_CARDS_FORBIDDEN, played, "p2",
    )
    assert action_cards.forbidden_reason(played, "p1") is None
    assert rules_hooks.forbidden(
        rules_hooks.POINT_ACTION_CARDS_FORBIDDEN, played, "p1",
    ) == set()


# --- Trrakan Aun Zulok (PAX commander) -----------------------------------------------------------


def _argent_pax_state() -> GameState:
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        players=_two_players("argent"),
        systems={},
        rng_seed=1,
    )
    state.players["p1"].leader_states = {"argentcommander": leaders.LOCKED}
    state.active_system = "102"
    system = _system_at(state, "102", "115")
    system.space_units = {"p1": {"destroyer": 3, "carrier": 3}}
    system.planet_owners = {"industrex": "p1"}
    system.planet_units = {"industrex": {"p1": {"spacedock": 1}}}
    _system_at(state, "103", "20")
    return state


@pax_ruling("C_leaders/trrakan-aun-zulok/1")
def test_pax_trrakan_blitz_counts_battlestation_dock_does_not(
    pax: StaticDataRegistry,
) -> None:
    """Unlock (same printed text in PAX): ships gaining BOMBARDMENT from Blitz count
    toward the 6, but a dock firing via Experimental Battlestation does not."""
    rules_hooks.bind_registry(pax)
    state = _argent_pax_state()
    assert argent_hooks._ability_units(state, pax, "p1") == 3  # the 3 destroyers (AFB)
    predicate = leaders.unlock_predicate(pax, "argentcommander")
    assert predicate is not None and predicate(state, pax, "p1") is False

    # The dock will use SPACE CANNON via Experimental Battlestation (p2 is active).
    state.active_player_id = "p2"
    reactions_invasion.experimental(
        state, pax, "p1", {"dock": {"position": "102", "zone": "industrex"}},
    )
    assert len(space_cannon.deferred_dock_shooters(state, pax, "p1")) == 1
    assert argent_hooks._ability_units(state, pax, "p1") == 3  # still does not count
    assert predicate(state, pax, "p1") is False

    # Blitz grants the 3 carriers BOMBARDMENT in the active system: 3 + 3 = 6 unlocks.
    state.active_player_id = "p1"
    active_effects.add_effect(
        state, "action_cards:blitz", Duration.TACTICAL_ACTION, owner="p1",
    )
    assert argent_hooks._ability_units(state, pax, "p1") == 6
    assert leaders.refresh_unlocks(state, pax) == ["argentcommander"]


@pax_ruling("C_leaders/trrakan-aun-zulok/2")
def test_pax_trrakan_extra_die_only_for_unit_ability_rolls(pax: StaticDataRegistry) -> None:
    """The extra die applies to AFB, SPACE CANNON and BOMBARDMENT rolls only, never to a
    combat roll ("Combat" is an attribute of the unit, not a unit ability)."""
    rules_hooks.bind_registry(pax)
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        players=_two_players("argent"),
        systems={},
        rng_seed=1,
    )
    state.players["p1"].leader_states = {"argentcommander": leaders.UNLOCKED}
    state.active_system = "102"
    system = _system_at(state, "102", "115")
    system.space_units = {"p1": {"destroyer": 2}, "p2": {"fighter": 3}}
    _system_at(state, "103", "20")
    for point in (
        rules_hooks.POINT_SPACE_CANNON_EXTRA_DICE,
        rules_hooks.POINT_BOMBARDMENT_EXTRA_DICE,
        rules_hooks.POINT_COMBAT_AFB_EXTRA_DICE,
    ):
        assert rules_hooks.modify(point, state, "p1", 0) == 1, point
    assert rules_hooks.modify(
        rules_hooks.POINT_COMBAT_EXTRA_DICE, state, "p1", 0,
        {"kind": "space", "base_type": "destroyer"},
    ) == 0
    # And it lands on the AFB roll itself: 2 destroyers roll 2x AFB dice + Trrakan's die.
    state.active_combat = ActiveCombat(
        kind="space", position="102", attacker="p1", defender="p2", step=CombatStep.AFB,
    )
    grid = state_grid.grid_from_state(state, pax)
    out = battle.resolve_afb(state, grid, pax)
    assert out.active_combat is not None
    entry = out.active_combat.log[-1]["rolls"]["p1"][0]
    assert entry["extraDice"] == 1 and len(entry["dice"]) == 2 * 2 + 1


def _trrakan_remote_state(remote: str, pax: StaticDataRegistry) -> tuple[GameState, Any]:
    state = GameState(
        phase=Phase.ACTION,
        active_player_id="p1",
        players=_two_players("argent"),
        systems={},
        rng_seed=1,
    )
    state.players["p1"].leader_states = {"argentcommander": leaders.UNLOCKED}
    center = _system_at(state, "102", "115")
    center.space_units = {"p1": {"cruiser": 1}, "p2": {"fighter": 4}}
    other = _system_at(state, remote, "20")
    other.command_tokens = ["p1"]
    other.space_units = {"p1": {"destroyer": 2}}
    state.active_system = "102"
    state.tactical_step = TacticalStep.SPACE_COMBAT
    return state, state_grid.grid_from_state(state, pax)


@pax_ruling("C_leaders/trrakan-aun-zulok/4")
def test_pax_trrakan_remote_needs_adjacency_and_a_map(pax: StaticDataRegistry) -> None:
    """Remote fire needs the token system adjacent to the active system; a non-adjacent
    system and a missing map both offer no remote fire."""
    rules_hooks.bind_registry(pax)
    # Adjacent ("103" next to "102"): remote AFB units exist and the permit fires.
    state, grid = _trrakan_remote_state("103", pax)
    assert battle.remote_afb_units(state, grid, pax, "p1", "102")
    ctx: dict[str, Any] = {"grid": grid, "active": "102", "position": "103"}
    assert rules_hooks.permits(rules_hooks.POINT_SPACE_CANNON_REMOTE, state, "p1", ctx)
    assert rules_hooks.permits(rules_hooks.POINT_UNIT_ABILITY_REMOTE, state, "p1", ctx)

    # Non-adjacent ("201" is not next to "102"): no remote units, no permit.
    far_state, far_grid = _trrakan_remote_state("201", pax)
    assert battle.remote_afb_units(far_state, far_grid, pax, "p1", "102") == []
    far_ctx: dict[str, Any] = {"grid": far_grid, "active": "102", "position": "201"}
    assert not rules_hooks.permits(rules_hooks.POINT_SPACE_CANNON_REMOTE, far_state, "p1", far_ctx)
    assert not rules_hooks.permits(rules_hooks.POINT_UNIT_ABILITY_REMOTE, far_state, "p1", far_ctx)

    # No map at all: never "everything adjacent" - the permit is False even for "103".
    no_map_ctx: dict[str, Any] = {"grid": None, "active": "102", "position": "103"}
    assert not rules_hooks.permits(rules_hooks.POINT_SPACE_CANNON_REMOTE, state, "p1", no_map_ctx)
    assert not rules_hooks.permits(rules_hooks.POINT_UNIT_ABILITY_REMOTE, state, "p1", no_map_ctx)
