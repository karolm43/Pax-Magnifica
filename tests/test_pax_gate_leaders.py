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
    cooperative,
    faction_components,
    leaders,
    rules_hooks,
    triggers,
    variants,
)
from src.core.game_events import GameEvent, Moment
from src.core.game_state import GameState, Phase, PlayerState, SystemState
from src.core.registry import StaticDataRegistry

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
