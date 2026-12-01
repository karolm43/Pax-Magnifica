"""One unit-variant resolver and one set of combat dice (audit 2026-12-01, section 4)."""

from __future__ import annotations

import pytest

from src.api.web_player_units import _units_owned_for_faction
from src.core import battle_units, combat
from src.core.combat import resolve_unit_variant
from src.core.game_state import GameState, PlayerState, SystemState
from src.core.registry import StaticDataRegistry


@pytest.fixture(scope="module")
def registry() -> StaticDataRegistry:
    return StaticDataRegistry()


def _state() -> GameState:
    state = GameState(
        players={
            "p1": PlayerState(player_id="p1", faction="sol", color="red"),
            "p2": PlayerState(player_id="p2", faction="hacan", color="yellow"),
        }
    )
    state.systems["101"] = SystemState(
        position="101",
        system_id="27",
        space_units={"p1": {"cruiser": 2, "destroyer": 1}, "p2": {"dreadnought": 1, "fighter": 3}},
    )
    return state


def test_combat_help_shows_the_dice_of_the_real_fight(registry: StaticDataRegistry) -> None:
    state = _state()
    sides = {s.player_id: s for s in combat.space_combat_participants(registry, state, "101")}
    for pid in ("p1", "p2"):
        real = battle_units.combat_units(
            state, None, registry, kind="space", position="101", planet=None, player_id=pid,
        )
        assert sides[pid].total_dice == sum(g.total_dice for g in real)
        assert {u.unit_id: u.combat_hits_on for u in sides[pid].units} == {
            g.unit_id: g.hits_on for g in real
        }


def test_owned_units_follow_the_core_resolver(registry: StaticDataRegistry) -> None:
    """The panel's owned-unit list is exactly what ``resolve_unit_variant`` picks per type."""
    for faction, techs in (("sol", []), ("sol", ["ac2"]), ("hacan", ["ws"]), ("nekro", [])):
        owned = set(_units_owned_for_faction(faction, techs, registry))
        for base_type in ("carrier", "cruiser", "warsun", "mech"):
            unit = resolve_unit_variant(registry, faction, techs, base_type)
            if unit is not None and unit.id != "nowarsun":
                assert unit.id in owned, (faction, techs, base_type)
        assert "nowarsun" not in owned
